"""Second test (rules2.md): do free market series tell whether Logitech's growth speeds up or slows down?

  uv run python -m tone_signal.backtest2 predict   # after phase9-prereg; writes the 14 predictions
  uv run python -m tone_signal.backtest2 score     # after phase9-predictions and the held-out revenue

Predictors (data/predictors/):
  idc.csv              first-printed worldwide PC shipment growth per calendar quarter (IDC, Gartner fallback)
  trends/*.csv         the owner's three Google Trends downloads, unchanged (stored with -text in .gitattributes)
  trends_manifest.csv  file, download_date, sha256, kind (topic or term), notes ("change:YYYY-MM" for each
                       data-collection change Google showed)

Rule: for each predictor, signal = this quarter's predictor growth minus last quarter's; "faster" if the
signal is above zero, otherwise "slower". Actual: "faster" if Logitech's year-over-year revenue growth is
above last quarter's. Nothing is fitted. A predictor passes if the exact one-sided chance that dealing the
actual results to the quarters at random scores at least as well is below 2.5%. No predictor is dropped.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import itertools
import json
import math
import re
import statistics
import subprocess
import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from tone_signal.backtest import QUARTER, quarter_range, read_holdout_revenue, read_revenue, shift
from tone_signal.settings import ROOT, SetupError, load_config

PREREG_TAG, PREDICTIONS_TAG = "phase9-prereg", "phase9-predictions"
PRED_DIR = ROOT / "data" / "predictors"
IDC_PATH = PRED_DIR / "idc.csv"
TRENDS_DIR = PRED_DIR / "trends"
TRENDS_MANIFEST = PRED_DIR / "trends_manifest.csv"
REVENUE_PATH = ROOT / "data" / "financials" / "revenue.csv"
REVENUE_PHASE7_PATH = ROOT / "data" / "financials" / "revenue_holdout.csv"
HOLDOUT_PATH = ROOT / "data" / "financials" / "revenue_holdout2.csv"
PREDICTIONS_CSV = ROOT / "data" / "phase9_predictions.csv"
SIZE_MODEL_PATH = ROOT / "data" / "phase9_size_model.json"
PREDICTIONS_REPORT = ROOT / "docs" / "phase9_predictions.md"
RESULTS_CSV = ROOT / "data" / "phase9_results.csv"
RESULTS_REPORT = ROOT / "docs" / "phase9_results.md"
PINNED_AT_PREREG = ["rules2.md", "src/tone_signal/backtest2.py", "src/tone_signal/backtest.py",
                    "src/tone_signal/settings.py", "data/financials/revenue.csv",
                    "data/financials/revenue_holdout.csv", ".gitattributes", "config.toml"]
TRAIN_FIRST, TRAIN_LAST = "FY2016Q2", "FY2023Q4"
HOLD_FIRST, HOLD_LAST = "FY2024Q1", "FY2027Q2"
AFTER_KNOWLEDGE = ["FY2027Q1", "FY2027Q2"]       # after Claude's knowledge (rules2.md)
GAP_QUARTERS = ("2023Q1", "2026Q3")              # the 15 calendar quarters the held-out signals need
TRENDS_FIRST_MONTH, TRENDS_LAST_MONTH = "2004-01", "2026-10"
TRENDS_CHANGES = ["2016-01", "2022-01"]          # Google data-collection changes known in advance
LEVEL = 0.025
FASTER, SLOWER, NONE = "faster", "slower", "no prediction"
PREDICTORS = ("idc", "trends")


# ---------- quarters ----------

def calendar_quarter(fiscal: str) -> str:
    """FY2024Q1 (April-June 2023) -> 2023Q2. Logitech's fiscal year ends 31 March."""
    match = QUARTER.fullmatch(fiscal)
    if not match:
        raise SetupError(f"not a fiscal quarter label: {fiscal!r}")
    year, q = int(match[1]), int(match[2])
    return f"{year}Q1" if q == 4 else f"{year - 1}Q{q + 1}"


def months(fiscal: str) -> list[str]:
    year, q = map(int, calendar_quarter(fiscal).split("Q"))
    return [f"{year}-{m:02d}" for m in range(3 * q - 2, 3 * q + 1)]


def calendar_range(first: str, last: str) -> list[str]:
    out, (y, q) = [], map(int, first.split("Q"))
    while True:
        label = f"{y}Q{q}"
        out.append(label)
        if label == last:
            return out
        y, q = (y + 1, 1) if q == 4 else (y, q + 1)
        if y > 2100:
            raise SetupError(f"{last} does not come after {first}")


def month_range(first: str, last: str) -> list[str]:
    out, (y, m) = [], map(int, first.split("-"))
    while True:
        label = f"{y}-{m:02d}"
        out.append(label)
        if label == last:
            return out
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


# ---------- predictors ----------

def _rows(path: Path) -> list[dict]:
    if not path.exists():
        raise SetupError(f"{path.relative_to(ROOT)} is missing")
    with open(path, newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        if None in row or None in row.values():
            raise SetupError(f"{path.name}: a row has too many or too few cells: {row}")
    return rows


def read_idc(path: Path | None = None) -> dict[str, dict[str, Decimal]]:
    """calendar quarter -> {firm: first-printed growth in %, one decimal}. Firms: IDC, Gartner."""
    out: dict[str, dict[str, Decimal]] = {}
    for row in _rows(path or IDC_PATH):
        row = {k: v.strip() for k, v in row.items()}
        quarter, firm = row["calendar_quarter"], row["firm"]
        if not re.fullmatch(r"\d{4}Q[1-4]", quarter):
            raise SetupError(f"idc.csv: calendar_quarter {quarter!r} is not like 2023Q2")
        if firm not in ("IDC", "Gartner"):
            raise SetupError(f"idc.csv {quarter}: unknown firm {firm!r}")
        if not re.fullmatch(r"-?\d+(\.\d)?", row["growth_pct"]):
            raise SetupError(f"idc.csv {quarter} {firm}: growth_pct {row['growth_pct']!r} must have at most one decimal")
        for column in ("url", "release_date", "quote"):
            if not row[column]:
                raise SetupError(f"idc.csv {quarter} {firm}: {column} is empty")
        if firm in out.get(quarter, {}):
            raise SetupError(f"idc.csv: two {firm} rows for {quarter}")
        out.setdefault(quarter, {})[firm] = Decimal(row["growth_pct"])
    return out


def idc_signals(idc: dict[str, dict[str, Decimal]], quarters: list[str]) -> dict[str, dict]:
    """Per fiscal quarter: signal (percentage points) with one firm for both quarters, IDC first."""
    out = {}
    for q in quarters:
        now, before = idc.get(calendar_quarter(q), {}), idc.get(calendar_quarter(shift(q, -1)), {})
        for firm in ("IDC", "Gartner"):
            if firm in now and firm in before:
                signal = now[firm] - before[firm]                      # exact: both printed to one decimal
                out[q] = {"signal": float(signal), "source": firm, "close_call": signal == 0, "spread": None,
                          "growth": float(now[firm]), "crosses_change": False}
                break
        else:
            out[q] = {"signal": None, "source": "", "close_call": False, "spread": None, "growth": None,
                      "crosses_change": False}
    return out


def idc_gaps(idc: dict[str, dict[str, Decimal]], first: str, last: str) -> dict[str, list[str]]:
    span = calendar_range(first, last)
    return {"no IDC release": [q for q in span if "IDC" not in idc.get(q, {})],
            "neither firm": [q for q in span if not idc.get(q)]}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


MONTH_FORMATS = ("%Y-%m", "%Y-%m-%d", "%Y-%m-%dT%H:%M:%S", "%b %Y", "%B %Y", "%b %d, %Y", "%B %d, %Y")


def _month(cell: str) -> str | None:
    for fmt in MONTH_FORMATS:
        try:
            return datetime.strptime(cell, fmt).strftime("%Y-%m")
        except ValueError:
            continue
    return None


def read_trends_file(path: Path) -> dict[str, float]:
    """Monthly values from a Google Trends CSV export, 2004-01 to 2026-10 exactly. '<1' counts as 0.5."""
    if not path.exists():
        raise SetupError(f"{path.name} is missing")
    try:
        text = path.read_text(encoding="utf-8-sig")
    except UnicodeError:
        raise SetupError(f"{path.name} is not UTF-8 text") from None
    values: dict[str, float] = {}
    header = None
    for cells in csv.reader(text.splitlines()):
        cells = [c.strip() for c in cells]
        if header is None:
            if cells and cells[0].lower() in ("month", "time", "date", "week"):
                header = cells[0].lower()
                if header == "week":
                    raise SetupError(f"{path.name} has weekly rows; the download must be monthly (2004 to 2026-10)")
            continue
        if not cells or not cells[0]:
            continue
        month = _month(cells[0])
        if month is None or len(cells) < 2:
            raise SetupError(f"{path.name}: cannot read the row {cells}")
        if month in values:
            raise SetupError(f"{path.name}: {month} appears twice (weekly or daily rows are not allowed)")
        raw = cells[1]
        if raw == "<1":
            values[month] = 0.5
        elif re.fullmatch(r"\d{1,3}", raw) and int(raw) <= 100:
            values[month] = float(raw)
        else:
            raise SetupError(f"{path.name} {month}: value {raw!r} is not a whole number from 0 to 100 or '<1'")
    expected = month_range(TRENDS_FIRST_MONTH, TRENDS_LAST_MONTH)
    if sorted(values) != expected:
        raise SetupError(f"{path.name} must hold every month from {TRENDS_FIRST_MONTH} to {TRENDS_LAST_MONTH} "
                         f"and nothing else (it holds {len(values)} months)")
    return values


def read_manifest(manifest: Path | None = None) -> list[dict]:
    rows = [{k: v.strip() for k, v in row.items()} for row in _rows(manifest or TRENDS_MANIFEST)]
    if len(rows) != 3 or len({r["file"] for r in rows}) != 3:
        raise SetupError("trends_manifest.csv must list exactly three different files (the binding downloads)")
    try:
        days = {date.fromisoformat(r["download_date"]) for r in rows}
    except ValueError:
        raise SetupError("trends_manifest.csv: download_date must be YYYY-MM-DD") from None
    if len(days) != 3:
        raise SetupError("the three Trends downloads must be from three different days")
    if {r["kind"] for r in rows} not in ({"topic"}, {"term"}):
        raise SetupError("trends_manifest.csv: kind must be 'topic' for all three files or 'term' for all three")
    return rows


def trends_change_months(rows: list[dict]) -> list[str]:
    noted = [m for r in rows for m in re.findall(r"change:(\d{4}-\d{2})", r.get("notes", ""))]
    return sorted(set(TRENDS_CHANGES + noted))


def read_trends(manifest: Path | None = None, folder: Path | None = None) -> list[dict[str, float]]:
    files = []
    for row in read_manifest(manifest):
        path = (folder or TRENDS_DIR) / row["file"]
        if not path.exists():
            raise SetupError(f"{row['file']} is missing")
        if sha256(path) != row["sha256"].lower():
            raise SetupError(f"{row['file']} does not match the SHA-256 recorded in trends_manifest.csv")
        files.append(read_trends_file(path))
    return files


def trends_growth(file: dict[str, float], q: str) -> float | None:
    now = [file.get(m) for m in months(q)]
    before = [file.get(m) for m in months(shift(q, -4))]
    if None in now or None in before or sum(before) == 0:
        return None
    return (sum(now) / 3) / (sum(before) / 3) - 1


def crosses_change(q: str, changes: list[str]) -> bool:
    """True if a data-collection change falls inside the months behind the quarter's signal."""
    first, last = months(shift(q, -5))[0], months(q)[-1]
    return any(first < c <= last for c in changes)


def trends_signals(files: list[dict[str, float]], quarters: list[str], changes: list[str]) -> dict[str, dict]:
    out = {}
    for q in quarters:
        per_file = []
        for file in files:
            a, b = trends_growth(file, q), trends_growth(file, shift(q, -1))
            per_file.append(None if a is None or b is None else (a - b) * 100)
        if None in per_file:
            out[q] = {"signal": None, "source": "", "close_call": False, "spread": None, "growth": None,
                      "crosses_change": crosses_change(q, changes)}
            continue
        signal = statistics.mean(per_file)
        spread = max(per_file) - min(per_file)
        out[q] = {"signal": signal, "source": "Trends", "close_call": abs(signal) < spread, "spread": spread,
                  "growth": statistics.mean(trends_growth(f, q) for f in files) * 100,
                  "crosses_change": crosses_change(q, changes)}
    return out


def predict(signal: float | None) -> str:
    if signal is None or math.isnan(signal):
        return NONE
    return FASTER if signal > 0 else SLOWER


# ---------- Logitech revenue ----------

def growth_series(holdout: list[dict] | None = None) -> dict[str, float]:
    """Year-over-year growth in % for FY2016 Q1 on. FY2022-FY2023 and the new held-out quarters use the
    year-earlier figure printed in each quarter's own filings (rules.md, rules2.md)."""
    revenue = read_revenue(REVENUE_PATH)
    out = {q: (revenue[q] / revenue[shift(q, -4)] - 1) * 100 for q in quarter_range("FY2016Q1", "FY2021Q4")}
    phase7 = read_holdout_revenue(REVENUE_PHASE7_PATH, quarter_range("FY2022Q1", "FY2023Q4"))
    for row in phase7 + (holdout or []):
        out[row["fiscal_quarter"]] = (row["net_sales"] / row["prior_year_net_sales"] - 1) * 100
    return out


def per_day_growth(holdout: list[dict]) -> dict[str, float]:
    """Year-over-year growth of sales per day, for FY2023 Q4 and the held-out quarters (unscored)."""
    phase7 = {r["fiscal_quarter"]: r for r in read_holdout_revenue(REVENUE_PHASE7_PATH,
                                                                    quarter_range("FY2022Q1", "FY2023Q4"))}
    rows = {**{"FY2023Q4": phase7["FY2023Q4"]}, **{r["fiscal_quarter"]: r for r in holdout}}
    return {q: ((r["net_sales"] / quarter_days(q)) / (r["prior_year_net_sales"] / quarter_days(shift(q, -4))) - 1) * 100
            for q, r in rows.items()}


def actual(growth: dict[str, float], q: str) -> str | None:
    if q not in growth or shift(q, -1) not in growth:
        return None
    return FASTER if growth[q] > growth[shift(q, -1)] else SLOWER


def quarter_days(fiscal: str) -> int:
    """Days in a fiscal quarter, from the quarter-end dates in config.toml (sourced from filings in Phase 0)."""
    ends = {}
    for year, values in load_config()["fiscal_calendar"]["quarter_ends"].items():
        for i, value in enumerate(values):
            ends[f"{year}Q{i + 1}"] = date.fromisoformat(value)
    if fiscal not in ends or shift(fiscal, -1) not in ends:
        raise SetupError(f"no quarter end dates for {fiscal} in config.toml")
    return (ends[fiscal] - ends[shift(fiscal, -1)]).days


# ---------- the exact test ----------

def hits(predictions: list[str], actuals: list[str]) -> int:
    return sum(p == a for p, a in zip(predictions, actuals) if p != NONE)


def _hit_counts(predictions: list[str], k: int) -> dict[int, int]:
    n, counts = len(predictions), {}
    for faster_at in itertools.combinations(range(n), k):
        dealt = [SLOWER] * n
        for i in faster_at:
            dealt[i] = FASTER
        h = hits(predictions, dealt)
        counts[h] = counts.get(h, 0) + 1
    return counts


def exact_p(predictions: list[str], actuals: list[str]) -> float:
    """Chance that the actual results, dealt to the quarters at random, score at least as many hits.
    Exact: every placement of the 'faster' results is counted. 'No prediction' never hits."""
    counts = _hit_counts(predictions, sum(a == FASTER for a in actuals))
    observed = hits(predictions, actuals)
    return sum(c for h, c in counts.items() if h >= observed) / sum(counts.values())


def pass_table(predictions: list[str]) -> list[dict]:
    """For every possible number of 'faster' quarters: the fewest hits that can occur and pass, or none."""
    table = []
    for k in range(len(predictions) + 1):
        counts = _hit_counts(predictions, k)
        total = sum(counts.values())
        needed = next((h for h in sorted(counts) if sum(c for g, c in counts.items() if g >= h) / total < LEVEL), None)
        table.append({"actual_faster": k, "hits_needed": needed})
    return table


def baselines(growth: dict[str, float], quarters: list[str]) -> dict[str, list[str]]:
    """Free forecasts of the direction, from Logitech's own revenue only."""
    out = {"same change as last quarter": [], "comps": [], "always slower": [], "always faster": []}
    for q in quarters:
        last, year_ago = actual(growth, shift(q, -1)), actual(growth, shift(q, -4))
        out["same change as last quarter"].append(last or NONE)
        out["comps"].append(NONE if year_ago is None else (FASTER if year_ago == SLOWER else SLOWER))
        out["always slower"].append(SLOWER)
        out["always faster"].append(FASTER)
    return out


def slope(signals: list[float], changes: list[float]) -> float | None:
    """b in: change in Logitech's growth = b x change in the predictor's growth (least squares, no constant)."""
    denominator = sum(s * s for s in signals)
    return None if denominator == 0 else sum(s * c for s, c in zip(signals, changes)) / denominator


def mae(errors: list[float]) -> float:
    return statistics.mean(abs(e) for e in errors) if errors else float("nan")


# ---------- git guards ----------

def _git(*args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    except FileNotFoundError:
        raise SetupError("git is not on PATH") from None


def tag_commit(tag: str) -> str | None:
    return _git("rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}").stdout.strip() or None


def check_tag_pushed(tag: str, commit: str) -> None:
    result = _git("ls-remote", "origin", f"refs/tags/{tag}", f"refs/tags/{tag}^{{}}")
    if result.returncode != 0:
        raise SetupError(f"cannot reach the GitHub copy (origin) to check the tag {tag}.")
    remote = {line.split()[1]: line.split()[0] for line in result.stdout.splitlines() if line.strip()}
    if (remote.get(f"refs/tags/{tag}^{{}}") or remote.get(f"refs/tags/{tag}")) != commit:
        raise SetupError(f"the tag {tag} on GitHub is missing or points elsewhere. Push it first.")


def _github_events(owner: str, repo: str) -> list:
    """GitHub's event log for the repository: through the gh CLI, else the API with GITHUB_TOKEN, else nothing."""
    import os
    import urllib.request
    path = f"repos/{owner}/{repo}/events?per_page=100"
    try:
        result = subprocess.run(["gh", "api", path], cwd=ROOT, capture_output=True, text=True, timeout=60)
        if result.returncode == 0:
            return json.loads(result.stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        pass
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return []
    request = urllib.request.Request(f"https://api.github.com/{path}",
                                     headers={"Authorization": f"Bearer {token}", "User-Agent": "tone-signal"})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            return json.loads(response.read().decode("utf-8"))
    except (OSError, ValueError):
        return []


def push_times(tags: list[str]) -> dict[str, str]:
    """Every time GitHub recorded each tag being created, from its event log (kept about 90 days)."""
    found: dict[str, list[str]] = {tag: [] for tag in tags}
    match = re.search(r"github\.com[:/]([^/]+)/(.+?)(?:\.git)?$", _git("remote", "get-url", "origin").stdout.strip())
    events = _github_events(match[1], match[2]) if match else []
    for event in events if isinstance(events, list) else []:
        if not isinstance(event, dict):
            continue
        payload = event.get("payload") or {}
        if event.get("type") == "CreateEvent" and payload.get("ref_type") == "tag" and payload.get("ref") in found:
            found[payload["ref"]].append(str(event.get("created_at")))
    out = {}
    for tag, times in found.items():
        if not times:
            out[tag] = "not available from GitHub's event log (needs the gh CLI or GITHUB_TOKEN; kept about 90 days)"
        else:
            out[tag] = ", ".join(sorted(times)) + (" (created more than once)" if len(times) > 1 else "") + " (GitHub event log)"
    return out


def _pinned_unchanged(tag: str, commit: str, paths: list[str]) -> None:
    for path in paths:
        if _git("cat-file", "-e", f"{commit}:{path}").returncode != 0:
            raise SetupError(f"{path} is not part of the {tag} commit.")
        if _git("ls-files", "--error-unmatch", path).returncode != 0:
            raise SetupError(f"{path} is no longer tracked by git.")
    if _git("diff", "--quiet", commit, "--", *paths).returncode != 0:
        raise SetupError(f"a file pinned at {tag} has changed since: {', '.join(paths)}")


def predictor_paths() -> list[str]:
    paths = [IDC_PATH, TRENDS_MANIFEST, PREDICTIONS_CSV, SIZE_MODEL_PATH]
    paths += [TRENDS_DIR / row["file"] for row in read_manifest()]
    return [p.relative_to(ROOT).as_posix() for p in paths]


def check_order() -> dict:
    """Refuses unless: plan tag, then predictions tag, then the held-out revenue, nothing pinned changed."""
    prereg, predictions = tag_commit(PREREG_TAG), tag_commit(PREDICTIONS_TAG)
    if not prereg or not predictions:
        raise SetupError(f"both tags {PREREG_TAG} and {PREDICTIONS_TAG} must exist before scoring.")
    if prereg == predictions or _git("merge-base", "--is-ancestor", prereg, predictions).returncode != 0:
        raise SetupError(f"{PREDICTIONS_TAG} must come after {PREREG_TAG}.")
    _pinned_unchanged(PREREG_TAG, prereg, PINNED_AT_PREREG)
    _pinned_unchanged(PREDICTIONS_TAG, predictions, predictor_paths())
    relative = HOLDOUT_PATH.relative_to(ROOT).as_posix()
    if _git("ls-files", "--error-unmatch", relative).returncode != 0:
        raise SetupError(f"{relative} is not committed.")
    if _git("diff", "--quiet", "HEAD", "--", relative).returncode != 0:
        raise SetupError(f"{relative} has uncommitted changes.")
    if _git("log", "--full-history", "--format=%H", predictions, "--", relative).stdout.strip():
        raise SetupError(f"{relative} appears in the history before {PREDICTIONS_TAG}.")
    added = _git("log", "--full-history", "--diff-filter=A", "--format=%H", "--", relative).stdout.split()
    if not added:
        raise SetupError(f"cannot find the commit that added {relative}")
    first = added[-1]
    if first == predictions or _git("merge-base", "--is-ancestor", predictions, first).returncode != 0:
        raise SetupError(f"{relative} was added before or together with {PREDICTIONS_TAG}, not after it.")
    later = _git("log", "--full-history", "--format=%h", f"{first}..HEAD", "--", relative).stdout.split()
    if later:
        raise SetupError(f"{relative} was changed after it was first committed ({', '.join(later)}).")
    check_tag_pushed(PREREG_TAG, prereg)
    check_tag_pushed(PREDICTIONS_TAG, predictions)
    when = lambda c: _git("show", "-s", "--format=%h, commit date %cI", c).stdout.strip()
    return {"prereg": when(prereg), "predictions": when(predictions), "holdout_added": when(first)}


# ---------- building the predictions ----------

def all_signals(quarters: list[str]) -> dict[str, dict[str, dict]]:
    return {"idc": idc_signals(read_idc(), quarters),
            "trends": trends_signals(read_trends(), quarters, trends_change_months(read_manifest()))}


def prediction_rows(signals: dict[str, dict[str, dict]], quarters: list[str]) -> list[dict]:
    rows = []
    for q in quarters:
        row = {"fiscal_quarter": q, "calendar_quarter": calendar_quarter(q)}
        for name in PREDICTORS:
            s = signals[name][q]
            row[f"{name}_source"] = s["source"]
            row[f"{name}_growth"] = "" if s["growth"] is None else f"{s['growth']:.4f}"
            row[f"{name}_signal"] = "" if s["signal"] is None else f"{s['signal'] + 0.0:.4f}"
            row[f"{name}_spread"] = "" if s["spread"] is None else f"{s['spread']:.4f}"
            row[f"{name}_prediction"] = predict(s["signal"])
            row[f"{name}_close_call"] = "yes" if s["close_call"] else ""
            row[f"{name}_crosses_change"] = "yes" if s["crosses_change"] else ""
        rows.append(row)
    return rows


def write_rows(rows: list[dict], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows({k: (f"{v:.6f}" if isinstance(v, float) else v) for k, v in r.items()} for r in rows)


def training(signals: dict[str, dict[str, dict]], growth: dict[str, float]) -> tuple[list[str], dict]:
    quarters = quarter_range(TRAIN_FIRST, TRAIN_LAST)
    lines = ["## Training quarters (description only; nothing here can change the test)", ""]
    model = {}
    for name in PREDICTORS:
        pairs = [(signals[name][q]["signal"], actual(growth, q), growth[q] - growth[shift(q, -1)]) for q in quarters]
        scored = [(s, a, c) for s, a, c in pairs if s is not None]
        record = sum(predict(s) == a for s, a, _ in scored)
        b = slope([s for s, _, _ in scored], [c for _, _, c in scored]) if scored else None
        model[name] = b
        fit = (f"b = {b:.4f}; mean absolute error {mae([c - b * s for s, _, c in scored]):.2f} pp against "
               f"{mae([c for _, _, c in scored]):.2f} pp for 'no change'") if b is not None else "b not computable"
        lines.append(f"- {name}: {record} of {len(scored)} directions right ({len(pairs) - len(scored)} quarters "
                     f"without a signal). Size model (unscored): {fit}.")
    agree = [q for q in quarters if NONE != predict(signals["idc"][q]["signal"]) == predict(signals["trends"][q]["signal"])]
    lines.append(f"- The two predictors agree on {len(agree)} of {len(quarters)}; when they agree they are right "
                 f"{sum(predict(signals['idc'][q]['signal']) == actual(growth, q) for q in agree)} times.")
    gaps = idc_gaps(read_idc(), calendar_quarter("FY2016Q1"), calendar_quarter("FY2023Q3"))
    lines.append(f"- IDC gaps in training (calendar {calendar_quarter('FY2016Q1')}-{calendar_quarter('FY2023Q3')}): "
                 f"no IDC release for {', '.join(gaps['no IDC release']) or 'none'}; neither firm for "
                 f"{', '.join(gaps['neither firm']) or 'none'}.")
    acts = [actual(growth, q) for q in quarter_range("FY2016Q3", TRAIN_LAST)]
    for name, preds in baselines(growth, quarter_range("FY2016Q3", TRAIN_LAST)).items():
        usable = [(p, a) for p, a in zip(preds, acts) if p != NONE]
        lines.append(f"- Free forecast, {name}: {sum(p == a for p, a in usable)} of {len(usable)}")
    return lines + [""], model


def run_predict() -> int:
    if HOLDOUT_PATH.exists():
        raise SetupError(f"{HOLDOUT_PATH.relative_to(ROOT)} already exists; predictions must come before it.")
    prereg = tag_commit(PREREG_TAG)
    if not prereg:
        raise SetupError(f"tag {PREREG_TAG} does not exist. Approve, commit and tag rules2.md first.")
    _pinned_unchanged(PREREG_TAG, prereg, PINNED_AT_PREREG)
    held = quarter_range(HOLD_FIRST, HOLD_LAST)
    signals = all_signals(quarter_range(TRAIN_FIRST, HOLD_LAST))
    rows = prediction_rows(signals, held)
    write_rows(rows, PREDICTIONS_CSV)
    train_lines, model = training(signals, growth_series())
    SIZE_MODEL_PATH.write_text(json.dumps(model, indent=1) + "\n", encoding="utf-8", newline="\n")
    manifest = read_manifest()
    gaps = idc_gaps(read_idc(), *GAP_QUARTERS)
    lines = ["# Second test: the 14 predictions", "",
             "Written by `uv run python -m tone_signal.backtest2 predict` before any held-out revenue was loaded.", "",
             "| Quarter | Calendar | IDC signal | IDC says | Trends signal | Trends says |", "|---|---|---:|---|---:|---|"]
    for row in rows:
        lines.append(f"| {row['fiscal_quarter']} | {row['calendar_quarter']} | {row['idc_signal'] or 'n/a'} "
                     f"({row['idc_source'] or 'none'}) | {row['idc_prediction']}{' (close)' if row['idc_close_call'] else ''} | "
                     f"{row['trends_signal'] or 'n/a'} | {row['trends_prediction']}"
                     f"{' (close)' if row['trends_close_call'] else ''}{' (crosses a Google change)' if row['trends_crosses_change'] else ''} |")
    zero = sum(r["idc_signal"] != "" and float(r["idc_signal"]) == 0 for r in rows)
    agree = sum(NONE != r["idc_prediction"] == r["trends_prediction"] for r in rows)
    lines += ["",
              f"- IDC signals exactly zero (counted as 'slower', close calls): {zero}.",
              f"- IDC gaps over calendar {GAP_QUARTERS[0]}-{GAP_QUARTERS[1]}: no IDC release for "
              f"{', '.join(gaps['no IDC release']) or 'none'}; neither firm for {', '.join(gaps['neither firm']) or 'none'}. "
              "No predictor is ever dropped; a quarter with no prediction counts as a miss.",
              f"- The two predictors agree on {agree} of 14 held-out quarters.",
              f"- Trends downloads: " + "; ".join(f"{m['file']} on {m['download_date']} ({m['kind']}) {m['notes']}".strip()
                                                  for m in manifest),
              f"- Google data-collection changes used for flags: {', '.join(trends_change_months(manifest))}.", "",
              f"## Score needed to pass (below {LEVEL:.1%}), for each possible number of 'faster' quarters", "",
              "| 'Faster' quarters | IDC needs | Trends needs |", "|---:|---:|---:|"]
    tables = {name: pass_table([r[f"{name}_prediction"] for r in rows]) for name in PREDICTORS}
    fmt = lambda t: "cannot pass" if t["hits_needed"] is None else f"{t['hits_needed']} of 14"
    lines += [f"| {a['actual_faster']} | {fmt(a)} | {fmt(b)} |" for a, b in zip(tables["idc"], tables["trends"])]
    lines += [""] + train_lines
    PREDICTIONS_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"Wrote {PREDICTIONS_CSV.relative_to(ROOT)}, {SIZE_MODEL_PATH.relative_to(ROOT)} and "
          f"{PREDICTIONS_REPORT.relative_to(ROOT)}.")
    return 0


def run_score() -> int:
    commits = check_order()
    held = quarter_range(HOLD_FIRST, HOLD_LAST)
    committed = _rows(PREDICTIONS_CSV)
    signals = all_signals(quarter_range(TRAIN_FIRST, HOLD_LAST))
    if prediction_rows(signals, held) != committed:
        raise SetupError("the predictions recomputed from the pinned files differ from data/phase9_predictions.csv")
    model = json.loads(SIZE_MODEL_PATH.read_text(encoding="utf-8"))
    holdout = read_holdout_revenue(HOLDOUT_PATH, held)
    growth = growth_series(holdout)
    per_day = per_day_growth(holdout)
    acts = [actual(growth, q) for q in held]
    preds = {name: [r[f"{name}_prediction"] for r in committed] for name in PREDICTORS}
    base = baselines(growth, held)
    best_free = max(hits(p, acts) for p in base.values())
    verdict = {name: (hits(preds[name], acts), exact_p(preds[name], acts)) for name in PREDICTORS}
    passed = [n for n in PREDICTORS if verdict[n][1] < LEVEL]
    if passed:
        parts = [f"{n} passes" + ("" if verdict[n][0] > best_free else
                                  " the shuffle test but adds nothing over free forecasts") for n in passed]
        head = f"**Verdict: passes (below {LEVEL:.1%}): {'; '.join(parts)}.**"
    else:
        head = f"**Verdict: does not pass (no predictor below {LEVEL:.1%}).**"
    lines = ["# Second test: results", "", head, ""]
    lines += [f"- {n}: {verdict[n][0]} of 14; exact chance of at least that by random dealing {verdict[n][1]:.2%}."
              for n in PREDICTORS]
    lines += [f"- Free forecast, {n}: {hits(p, acts)} of 14 (exact chance {exact_p(p, acts):.2%})." for n, p in base.items()]
    lines.append(f"- A coin: expected 7 of 14 (spread ±{math.sqrt(14 * 0.25):.1f}).")
    idx = [held.index(q) for q in AFTER_KNOWLEDGE]
    lines.append("- FY2027 Q1-Q2, after Claude's knowledge (reported, not scored separately): " +
                 "; ".join(f"{n} {sum(preds[n][i] == acts[i] for i in idx)} of 2" for n in PREDICTORS) + ".")
    for n in PREDICTORS:
        b = model.get(n)
        if b is None:
            continue
        sig = [(float(r[f"{n}_signal"]), growth[q] - growth[shift(q, -1)]) for q, r in zip(held, committed) if r[f"{n}_signal"]]
        lines.append(f"- Size model, {n} (unscored): mean absolute error {mae([c - b * s for s, c in sig]):.2f} pp "
                     f"against {mae([c for _, c in sig]):.2f} pp for 'no change'.")
    agree = [i for i in range(14) if NONE != preds["idc"][i] == preds["trends"][i]]
    lines.append(f"- Both predictors agree on {len(agree)} of 14; right on {sum(preds['idc'][i] == acts[i] for i in agree)} "
                 "of those (unscored).")
    pushes = push_times([PREREG_TAG, PREDICTIONS_TAG])
    lines += ["", f"- `{PREREG_TAG}`: {commits['prereg']}; pushed {pushes[PREREG_TAG]}.",
              f"- `{PREDICTIONS_TAG}`: {commits['predictions']}; pushed {pushes[PREDICTIONS_TAG]}.",
              f"- Held-out revenue first committed: {commits['holdout_added']}.", "",
              "| Quarter | Growth | Change (pp) | Actual | Per-day actual | IDC | Trends | Day-count close call |",
              "|---|---:|---:|---|---|---|---|---|"]
    rows = []
    for i, (q, r) in enumerate(zip(held, committed)):
        change = growth[q] - growth[shift(q, -1)]
        day_actual = FASTER if per_day[q] > per_day[shift(q, -1)] else SLOWER
        row = {"fiscal_quarter": q, "revenue_growth_pct": growth[q], "change_pp": change, "actual": acts[i],
               "per_day_growth_pct": per_day[q], "per_day_actual": day_actual,
               "idc_prediction": preds["idc"][i], "idc_hit": preds["idc"][i] == acts[i],
               "trends_prediction": preds["trends"][i], "trends_hit": preds["trends"][i] == acts[i],
               "day_count_close_call": day_actual != acts[i],
               "trends_crosses_change": r["trends_crosses_change"]}
        rows.append(row)
        mark = lambda p, a: f"{p} ({'hit' if p == a else 'miss'})"
        lines.append(f"| {q} | {growth[q]:+.2f}% | {change:+.2f} | {acts[i]} | {day_actual} | "
                     f"{mark(preds['idc'][i], acts[i])} | {mark(preds['trends'][i], acts[i])} | "
                     f"{'yes' if row['day_count_close_call'] else ''} |")
    write_rows(rows, RESULTS_CSV)
    RESULTS_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join([head] + lines[4:6]))
    print(f"Wrote {RESULTS_CSV.relative_to(ROOT)} and {RESULTS_REPORT.relative_to(ROOT)}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Second test (rules2.md).")
    parser.add_argument("step", choices=["predict", "score"])
    args = parser.parse_args(argv)
    try:
        return run_predict() if args.step == "predict" else run_score()
    except (SetupError, ValueError, KeyError, OSError, AttributeError, UnicodeError, ZeroDivisionError,
            TypeError, IndexError, csv.Error) as error:
        print(f"Stopped: {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
