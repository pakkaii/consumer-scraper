"""Phase 0 check: does the AI Gateway key work, and can it reach Jev?

Run with:  uv run python -m tone_signal.check_gateway

It makes three read-only lookups and sends no scoring request, so the spend
controls (built in Phase 4) are not needed yet. Vercel's documentation lists no
charge for any of these lookups; the balance is printed so you can see it did
not move.

1. Public model catalogue (no key): is the configured Jev model listed, and
   does its live price match the price stored in config.toml?
2. Credit balance (needs the key): proves the key is valid and shows how much
   credit is left.
3. Model availability for this account (needs the key): is Jev usable by the
   team that owns the key?

The key is never printed. Error text from the network library is never printed
either, because it can contain the request headers.

Exit codes: 0 = all checks passed, 1 = a check failed, 2 = the check could not
run (missing key, broken config, no network).
"""

from __future__ import annotations

import argparse
import sys
from decimal import Decimal, InvalidOperation

import requests

from tone_signal.settings import (
    SetupError,
    anthropic_key_locations,
    get_gateway_key,
    load_config,
)

GATEWAY = "https://ai-gateway.vercel.sh/v1"
TIMEOUT_SECONDS = 30
REQUIRED_JEV_SETTINGS = ("model", "usd_per_million_input_tokens", "usd_per_million_output_tokens")


class UnexpectedReply(Exception):
    """Vercel answered, but not in the documented shape."""


def find_model(catalogue: dict, model_id: str) -> dict | None:
    """Return the catalogue entry for model_id, or None when it is not listed."""
    for entry in catalogue.get("data") or []:
        if isinstance(entry, dict) and entry.get("id") == model_id:
            return entry
    return None


def live_price_per_million(entry: dict) -> tuple[Decimal, Decimal]:
    """Convert the catalogue's per-token prices into (input, output) USD per million tokens."""
    pricing = entry.get("pricing")
    if not isinstance(pricing, dict):
        raise UnexpectedReply("no price listed")
    million = Decimal(1_000_000)
    try:
        return (
            Decimal(str(pricing.get("input", "0"))) * million,
            Decimal(str(pricing.get("output", "0"))) * million,
        )
    except InvalidOperation:
        raise UnexpectedReply("price is not a number") from None


def price_matches(entry: dict, jev_config: dict) -> bool:
    """True when the live catalogue price equals the price stored in config.toml."""
    live_in, live_out = live_price_per_million(entry)
    return live_in == Decimal(str(jev_config["usd_per_million_input_tokens"])) and live_out == Decimal(
        str(jev_config["usd_per_million_output_tokens"])
    )


def plain(number: Decimal) -> str:
    """Format a Decimal without scientific notation or trailing zeros (0.042, 10)."""
    return format(number.normalize(), "f")


def error_text(response: requests.Response, secret: str = "") -> str:
    """Pull a readable message out of a gateway error, with the key blanked out."""
    try:
        body = response.json()
    except ValueError:
        text = response.text[:300]
    else:
        text = str(body)[:300]
        if isinstance(body, dict):
            error = body.get("error")
            if isinstance(error, dict):
                text = f"{error.get('type', '')}: {error.get('message', '')}".strip(": ")
            elif "message" in body:
                text = f"{body.get('error_type', '')}: {body['message']}".strip(": ")
    return text.replace(secret, "[key hidden]") if secret else text


def read_json(response: requests.Response) -> dict:
    """Parse a 200 reply, or raise UnexpectedReply (for example a Wi-Fi sign-in page)."""
    try:
        body = response.json()
    except ValueError:
        raise UnexpectedReply("reply was not JSON") from None
    if not isinstance(body, dict):
        raise UnexpectedReply("reply was not a JSON object")
    return body


def check_catalogue(jev_config: dict) -> bool:
    """Step 1: public lookup, no key."""
    model_id = jev_config["model"]
    response = requests.get(f"{GATEWAY}/models", timeout=TIMEOUT_SECONDS)
    if response.status_code != 200:
        print(f"  FAIL  catalogue returned HTTP {response.status_code}: {error_text(response)}")
        return False
    entry = find_model(read_json(response), model_id)
    if entry is None:
        print(f"  FAIL  {model_id} is not in Vercel's model catalogue.")
        return False
    live_in, live_out = live_price_per_million(entry)
    print(f"  OK    {model_id} is listed (accepts up to {entry.get('context_window')} tokens of text per request).")
    if price_matches(entry, jev_config):
        print(f"  OK    live price ${plain(live_in)} per 1M input tokens matches config.toml.")
        return True
    print(
        f"  FAIL  live price is ${plain(live_in)} in / ${plain(live_out)} out per 1M tokens, "
        f"but config.toml says ${jev_config['usd_per_million_input_tokens']} / "
        f"${jev_config['usd_per_million_output_tokens']}. Update config.toml (and the "
        "price_confirmed_on date) before any scoring run."
    )
    return False


def check_credits(key: str) -> bool | None:
    """Step 2: balance lookup. Returns True/False, or None when the key itself was rejected."""
    response = requests.get(
        f"{GATEWAY}/credits", headers={"Authorization": f"Bearer {key}"}, timeout=TIMEOUT_SECONDS
    )
    if response.status_code == 401:
        print("  FAIL  Vercel rejected the key (HTTP 401). Re-copy it into .env; the value is shown only once,")
        print("        so create a new key if you no longer have it.")
        return None
    if response.status_code != 200:
        print(f"  FAIL  credits lookup returned HTTP {response.status_code}: {error_text(response, key)}")
        return False
    body = read_json(response)
    try:
        balance = Decimal(str(body.get("balance")))
    except InvalidOperation:
        raise UnexpectedReply("balance is not a number") from None
    print(f"  OK    key accepted. Credit balance ${balance}, total used so far ${body.get('total_used', '?')}.")
    if balance <= 0:
        print("  FAIL  balance is zero. Jev is not covered by Vercel's free credit, so buy US$5 of")
        print("        AI Gateway credits (see docs/phase0_setup.md, section 4, step 2).")
        return False
    if balance > 10:
        print("  NOTE  balance is above US$10. With auto-reload off the balance is close to a hard")
        print("        spending ceiling, so a smaller balance is safer for this project.")
    return True


def check_availability(key: str, model_id: str) -> bool:
    """Step 3: is the model usable by the team that owns this key?"""
    response = requests.get(
        f"{GATEWAY}/models",
        params={"include_availability": "true"},
        headers={"Authorization": f"Bearer {key}"},
        timeout=TIMEOUT_SECONDS,
    )
    if response.status_code != 200:
        print(f"  NOTE  availability lookup returned HTTP {response.status_code}: {error_text(response, key)}")
        print("        This lookup is optional; the first Jev request in Phase 4 is the real test.")
        return True
    entry = find_model(read_json(response), model_id)
    eligibility = (entry or {}).get("model_eligibility")
    if not isinstance(eligibility, dict):
        eligibility = {}
    status = eligibility.get("status", "unknown")
    if status == "eligible":
        print(f"  OK    {model_id} is available to this account.")
        return True
    if status == "ineligible":
        print(
            f"  FAIL  {model_id} is not available to this account "
            f"({eligibility.get('category', '?')}: {eligibility.get('reason', 'no reason given')})."
        )
        return False
    print(f"  NOTE  Vercel did not report availability for {model_id} (status: {status}).")
    return True


def load_jev_settings() -> dict:
    """Read the [jev] section of config.toml and make sure the needed values are there."""
    jev_config = load_config().get("jev")
    if not isinstance(jev_config, dict):
        raise SetupError("config.toml has no [jev] section.")
    for name in REQUIRED_JEV_SETTINGS:
        if name not in jev_config:
            raise SetupError(f"config.toml [jev] is missing '{name}'.")
    return jev_config


def run_checks(public_only: bool) -> int:
    jev_config = load_jev_settings()

    print("Claude billing guard")
    found = anthropic_key_locations()
    if found:
        print("  FAIL  ANTHROPIC_API_KEY is set in: " + "; ".join(found))
        print("        Remove it before any Claude scoring, or Claude Code bills that key, not your Max plan.")
    else:
        print("  OK    no ANTHROPIC_API_KEY found, so Claude Code uses your Max plan.")
    ok = not found

    print("1. Public model catalogue (no key)")
    ok = check_catalogue(jev_config) and ok
    if public_only:
        print("\nPublic check passed." if ok else "\nPublic check FAILED; see above.")
        return 0 if ok else 1

    key = get_gateway_key()

    print("2. Credit balance (uses your key; Vercel lists no charge for this lookup)")
    credits_ok = check_credits(key)
    ok = bool(credits_ok) and ok
    if credits_ok is None:
        print("3. Jev availability: skipped, because the key was rejected.")
    else:
        print("3. Jev availability for your account (uses your key; no charge listed)")
        ok = check_availability(key, jev_config["model"]) and ok

    print("\nAll checks passed. No scoring request was sent." if ok else "\nSome checks FAILED; see above.")
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check the AI Gateway key and Jev availability without scoring anything.")
    parser.add_argument(
        "--public-only", action="store_true", help="only check the public catalogue (no key needed)"
    )
    args = parser.parse_args(argv)
    try:
        return run_checks(args.public_only)
    except SetupError as problem:
        print(f"\nSTOP: {problem}")
    except requests.RequestException as problem:
        # Only the error's type is shown: its full text can include request headers.
        print(f"\nSTOP: could not reach ai-gateway.vercel.sh ({type(problem).__name__}).")
        print("      Check your internet connection and run the check again. Nothing was scored or billed.")
    except UnexpectedReply as problem:
        print(f"\nSTOP: unexpected reply from Vercel ({problem}). Nothing was scored or billed.")
        print("      If you are on public Wi-Fi, sign in to the network first, then run the check again.")
    return 2


if __name__ == "__main__":
    sys.exit(main())
