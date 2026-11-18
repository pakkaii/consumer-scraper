"""Spend controls for every Jev request: caps, ledger, cost arithmetic.

Nothing in this project sends a Jev request except through SpendGuard:

    guard.check(estimated_tokens)     # raises CapReached before the request if any cap would be passed
    ... send the request ...
    guard.record(...)                 # writes one ledger row, success or failure

Caps come from config.toml [spend] and are never changed by code:
  max_calls_per_run   requests in one run of a command (retries count)
  max_usd_per_run     dollars in one run
  max_usd_project     dollars over the whole project, read from the ledger file

Cost is worked out from the tokens Jev reports and the price in config.toml.
Two cautious rules sit on top of that:
- if a request was sent but no token count came back (a timeout, an unreadable
  reply), it may still have been billed, so the estimate is charged instead of
  zero and the ledger row says so;
- if Vercel's own cost figure for a request is higher than ours, the higher
  figure is the one counted against the caps.

The ledger (data/ledger.csv) has one row per request and is the project's
record of spend. Only one scoring run may be active at a time (a lock file
enforces this), so two runs can never share the same budget.
"""

from __future__ import annotations

import csv
import os
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from tone_signal.settings import ROOT, SetupError

LEDGER_PATH = ROOT / "data" / "ledger.csv"
LOCK_PATH = ROOT / "data" / "score.lock"
LEDGER_FIELDS = [
    "time_utc", "review_key", "model", "rubric_version", "attempt", "status",
    "input_tokens", "output_tokens", "cost_usd", "gateway_cost_usd", "cost_basis", "generation_id", "note",
]
MILLION = Decimal(1_000_000)


class CapReached(Exception):
    """The next request would pass a spending cap. Progress is already saved."""


def cost_usd(input_tokens: int, output_tokens: int, jev_config: dict) -> Decimal:
    """Dollars for one request, from token counts and the configured price."""
    return (
        Decimal(input_tokens) * Decimal(str(jev_config["usd_per_million_input_tokens"]))
        + Decimal(output_tokens) * Decimal(str(jev_config["usd_per_million_output_tokens"]))
    ) / MILLION


def _decimal(value: object) -> Decimal | None:
    try:
        number = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    return number if number.is_finite() and number >= 0 else None


def read_ledger(path: Path = LEDGER_PATH) -> list[dict]:
    if not path.exists() or path.stat().st_size == 0:
        return []
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != LEDGER_FIELDS:
            raise SetupError(f"{path.name} does not have the expected column headings. Do not edit the ledger by hand.")
        return list(reader)


def ledger_total(path: Path = LEDGER_PATH) -> tuple[Decimal, int]:
    """(dollars, requests) recorded so far across the whole project."""
    rows = read_ledger(path)
    return sum((Decimal(row["cost_usd"] or "0") for row in rows), Decimal(0)), len(rows)


def has_paid_request(path: Path = LEDGER_PATH) -> bool:
    """True once at least one request has succeeded, which is when the first-run confirmation stops being asked."""
    return any(row["status"] == "ok" for row in read_ledger(path))


class RunLock:
    """Makes sure only one scoring run is active. Use as: with RunLock(): ..."""

    def __init__(self, path: Path = LOCK_PATH):
        self.path = path

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.path.open("x", encoding="utf-8") as handle:
                handle.write(f"pid {os.getpid()} started {datetime.now(timezone.utc).isoformat()}\n")
        except FileExistsError:
            raise SetupError(
                f"Another scoring run seems to be active ({self.path} exists). If you are sure "
                "none is running (for example after a crash), delete that file and try again."
            ) from None
        return self

    def __exit__(self, *exc_info):
        self.path.unlink(missing_ok=True)


class SpendGuard:
    """Counts requests and dollars for one run and refuses to pass a cap."""

    def __init__(self, spend_config: dict, jev_config: dict, ledger_path: Path = LEDGER_PATH):
        self.max_calls = int(spend_config["max_calls_per_run"])
        self.max_usd_run = Decimal(str(spend_config["max_usd_per_run"]))
        self.max_usd_project = Decimal(str(spend_config["max_usd_project"]))
        self.jev_config = jev_config
        self.ledger_path = ledger_path
        self.calls_this_run = 0
        self.usd_this_run = Decimal(0)
        self.computed_this_run = Decimal(0)   # from reported tokens x configured price
        self.gateway_this_run = Decimal(0)    # Vercel's own figure, where it gave one
        self.usd_project, self.calls_project = ledger_total(ledger_path)

    def check_writable(self) -> None:
        """Prove the ledger can be written before anything is sent (it cannot if open in Excel)."""
        self.ledger_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with self.ledger_path.open("a", encoding="utf-8"):
                pass
        except OSError:
            raise SetupError(f"Cannot write to {self.ledger_path.name}. Close it if it is open in another program.") from None

    def check(self, estimated_input_tokens: int) -> None:
        """Call before EVERY request, retries included. Raises CapReached instead of overspending."""
        next_cost = cost_usd(estimated_input_tokens, 0, self.jev_config)
        if self.calls_this_run + 1 > self.max_calls:
            raise CapReached(f"max_calls_per_run ({self.max_calls}) reached")
        if self.usd_this_run + next_cost > self.max_usd_run:
            raise CapReached(f"max_usd_per_run (${self.max_usd_run}) would be passed: ${self.usd_this_run:.6f} spent this run")
        if self.usd_project + next_cost > self.max_usd_project:
            raise CapReached(f"max_usd_project (${self.max_usd_project}) would be passed: ${self.usd_project:.6f} spent so far")

    def record(self, review_key: str, model: str, rubric_version: str, attempt: int, status: str,
               input_tokens: int = 0, output_tokens: int = 0, gateway_cost: object = "",
               generation_id: str = "", note: str = "", estimated_input_tokens: int = 0) -> Decimal:
        """Count one request that was sent, and append it to the ledger. Returns the cost charged."""
        computed = cost_usd(input_tokens, output_tokens, self.jev_config)
        gateway = _decimal(gateway_cost)
        basis = "reported tokens"
        cost = computed
        if input_tokens <= 0:
            # Sent, but no token count came back: it may still have been billed.
            cost = cost_usd(estimated_input_tokens, 0, self.jev_config)
            basis = "estimate (no tokens reported)"
        if gateway is not None and gateway > cost:
            cost, basis = gateway, "Vercel's figure (higher than ours)"
        if input_tokens > 0:
            self.computed_this_run += computed
            if gateway is not None:
                self.gateway_this_run += gateway
        self.calls_this_run += 1
        self.calls_project += 1
        self.usd_this_run += cost
        self.usd_project += cost
        is_new = not self.ledger_path.exists() or self.ledger_path.stat().st_size == 0
        with self.ledger_path.open("a", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=LEDGER_FIELDS)
            if is_new:
                writer.writeheader()
            writer.writerow({
                "time_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "review_key": review_key, "model": model, "rubric_version": rubric_version,
                "attempt": attempt, "status": status, "input_tokens": input_tokens,
                "output_tokens": output_tokens, "cost_usd": f"{cost:.9f}",
                "gateway_cost_usd": "" if gateway is None else f"{gateway:.9f}",
                "cost_basis": basis, "generation_id": generation_id, "note": note[:200],
            })
        return cost

    def gateway_gap(self) -> Decimal | None:
        """How far Vercel's cost figures are from ours this run, as a share (0.05 = 5%). None if not comparable."""
        if self.computed_this_run <= 0 or self.gateway_this_run <= 0:
            return None
        return abs(self.gateway_this_run - self.computed_this_run) / self.computed_this_run
