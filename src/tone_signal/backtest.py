"""Phase 7: the prediction rule and the held-out test.

  uv run python -m tone_signal.backtest             # training quarters only (default)
  uv run python -m tone_signal.backtest --holdout   # only after the pre-registration (rules.md)

The target is year-over-year growth in total revenue (net sales) for the same fiscal
quarter as the signal. The rule (rules.md) says: when the quarter's signal is above the
training quarters' median signal, predict growth above the training quarters' median
growth; otherwise predict growth at or below it.

A second score, added at the owner's request to soften the pandemic base effect, checks the
same eight predictions against two-year growth (net sales over the same quarter two years
earlier, minus one) above the training quarters' median two-year growth. The first score
stays the main test.

rules.md fixes the thresholds, the held-out quarters and the eight predictions in two
machine-readable blocks. --holdout refuses to run unless:
  - the pre-registration tag exists, the copy of it on GitHub points to the same commit,
    and rules.md, this file, data/signal.csv and data/financials/revenue.csv are part of
    it and unchanged since;
  - data/signal.csv is unchanged since the Phase 6 commit named in rules.md;
  - data/financials/revenue_holdout.csv is committed, was first added in a commit made
    after the tag, has not been changed by a later commit and has no uncommitted edits;
  - the three thresholds recomputed from the training quarters equal the rule block;
  - the predictions worked out now equal the ones written in rules.md.
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import statistics
import subprocess
import sys
from pathlib import Path

from tone_signal.settings import ROOT, SetupError, load_config

SIGNAL_PATH = ROOT / "data" / "signal.csv"
REVENUE_PATH = ROOT / "data" / "financials" / "revenue.csv"
HOLDOUT_REVENUE_PATH = ROOT / "data" / "financials" / "revenue_holdout.csv"
RULES_PATH = ROOT / "rules.md"
TRAINING_CSV = ROOT / "data" / "backtest_training.csv"
RESULTS_CSV = ROOT / "data" / "backtest_results.csv"
TRAINING_TWO_YEAR_CSV = ROOT / "data" / "backtest_training_two_year.csv"
RESULTS_TWO_YEAR_CSV = ROOT / "data" / "backtest_results_two_year.csv"
TRAINING_REPORT = ROOT / "docs" / "phase7_training.md"
RESULTS_REPORT = ROOT / "docs" / "phase7_results.md"
PREREG_TAG = "phase7-prereg"
PINNED_FILES = ["rules.md", "src/tone_signal/backtest.py", "data/signal.csv", "data/financials/revenue.csv"]
ABOVE, NOT_ABOVE = "above", "not above"
THRESHOLD_KEYS = ("signal_threshold", "growth_threshold", "two_year_growth_threshold")
RULE_KEYS = {*THRESHOLD_KEYS, "holdout_first", "holdout_last", "signal_commit"}
HOLDOUT_COLUMNS = ["fiscal_quarter", "net_sales_usd_thousands", "prior_year_net_sales_usd_thousands",
                   "source", "quartr_document_ids",
                   "release_net_sales_usd_thousands", "release_prior_year_net_sales_usd_thousands"]
QUARTER = re.compile(r"FY(\d{4})Q([1-4])")


# ---------- quarter labels ----------

def shift(label: str, quarters: int) -> str:
    """The fiscal quarter `quarters` steps after (or before, if negative) `label`."""
    match = QUARTER.fullmatch(label)
    if not match:
        raise SetupError(f"not a fiscal quarter label: {label!r}")
    index = int(match[1]) * 4 + int(match[2]) - 1 + quarters
    return f"FY{index // 4}Q{index % 4 + 1}"


def quarter_range(first: str, last: str) -> list[str]:
    out = [first]
    while out[-1] != last:
        if len(out) > 400:
            raise SetupError(f"{last} does not come after {first}")
        out.append(shift(out[-1], 1))
    return out


# ---------- reading files ----------

def _int(value: str, where: str) -> int:
    try:
        number = int(value.strip())
    except (ValueError, AttributeError):
        raise SetupError(f"{where}: {value!r} is not a whole number (no commas or blanks)") from None
    if number <= 0:
        raise SetupError(f"{where}: {number} must be above zero")
    return number


def _read_rows(path: Path, required: list[str]) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        missing = [column for column in required if column not in (reader.fieldnames or [])]
        if missing:
            raise SetupError(f"{path.name} lacks the column(s) {', '.join(missing)}")
        rows = list(reader)
    seen = set()
    for row in rows:
        label = row["fiscal_quarter"]
        shift(label, 0)   # refuses a malformed label
        if label in seen:
            raise SetupError(f"{path.name} has more than one row for {label}")
        seen.add(label)
    return rows


def read_signal(path: Path = SIGNAL_PATH) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def read_revenue(path: Path) -> dict[str, int]:
    rows = _read_rows(path, ["fiscal_quarter", "net_sales_usd_thousands"])
    return {row["fiscal_quarter"]: _int(row["net_sales_usd_thousands"], f"{path.name} {row['fiscal_quarter']}")
            for row in rows}


def read_holdout_revenue(path: Path, expected: list[str]) -> list[dict]:
    """The held-out revenue file: exactly one complete row per held-out quarter."""
    rows = _read_rows(path, HOLDOUT_COLUMNS)
    labels = [row["fiscal_quarter"] for row in rows]
    if sorted(labels) != sorted(expected):
        raise SetupError(f"{path.name} must hold exactly {', '.join(expected)}; it holds {', '.join(labels)}")
    out = []
    for row in rows:
        where = f"{path.name} {row['fiscal_quarter']}"
        for column in ("source", "quartr_document_ids"):
            if not row[column].strip():
                raise SetupError(f"{where}: {column} is empty")
        clean = {
            "fiscal_quarter": row["fiscal_quarter"],
            "net_sales": _int(row["net_sales_usd_thousands"], where),
            "prior_year_net_sales": _int(row["prior_year_net_sales_usd_thousands"], where),
            "source": row["source"].strip(),
            "quartr_document_ids": row["quartr_document_ids"].strip(),
        }
        for column, key in (("release_net_sales_usd_thousands", "release_net_sales"),
                            ("release_prior_year_net_sales_usd_thousands", "release_prior_year_net_sales")):
            value = (row.get(column) or "").strip()
            clean[key] = _int(value, where) if value else None
        out.append(clean)
    return sorted(out, key=lambda r: expected.index(r["fiscal_quarter"]))


# ---------- rules.md ----------

def _block(text: str, name: str) -> str:
    match = re.search(rf"```{name}\n(.*?)```", text, re.S)
    if not match:
        raise SetupError(f"rules.md has no ```{name} block")
    return match.group(1)


def documented_rule(text: str) -> dict:
    """The ```rule block: thresholds (floats), held-out quarters and the Phase 6 commit (strings)."""
    values: dict[str, str] = {}
    for line in _block(text, "rule").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        match = re.fullmatch(r"\s*(\w+)\s*=\s*(\S+)\s*", line)
        if not match:
            raise SetupError(f"rules.md rule block: cannot read the line {line!r}")
        key, raw = match[1], match[2].replace("−", "-")
        if key not in RULE_KEYS:
            raise SetupError(f"rules.md rule block: unexpected key {key!r}")
        if key in values:
            raise SetupError(f"rules.md rule block: {key} is given twice")
        values[key] = raw
    missing = RULE_KEYS - set(values)
    if missing:
        raise SetupError(f"rules.md rule block lacks {', '.join(sorted(missing))}")
    rule: dict = dict(values)
    for key in THRESHOLD_KEYS:
        try:
            rule[key] = float(values[key])
        except ValueError:
            raise SetupError(f"rules.md rule block: {key} = {values[key]!r} is not a number") from None
    for key in ("holdout_first", "holdout_last"):
        shift(values[key], 0)
    return rule


def documented_thresholds(text: str) -> tuple[float, float]:
    rule = documented_rule(text)
    return rule["signal_threshold"], rule["growth_threshold"]


def documented_predictions(text: str) -> dict[str, tuple[float, str]]:
    """The ```predictions block: quarter -> (signal as stored, prediction)."""
    out = {}
    for line in _block(text, "predictions").splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"\s*(FY\d{4}Q[1-4])\s+(\S+)\s+(above|not above)\s*", line.replace("−", "-"))
        if not match:
            raise SetupError(f"rules.md predictions block: cannot read the line {line!r}")
        if match[1] in out:
            raise SetupError(f"rules.md predictions block: {match[1]} is given twice")
        out[match[1]] = (float(match[2]), match[3])
    return out


# ---------- the rule ----------

def split_quarters(signal_rows: list[dict], holdout_first: str, holdout_last: str,
                   holdout_count: int) -> tuple[list[str], list[str]]:
    """(training, held out). Training is every quarter with a signal before holdout_first."""
    by_label = {row["fiscal_quarter"]: row for row in signal_rows}
    held = quarter_range(holdout_first, holdout_last)
    if len(held) != holdout_count:
        raise SetupError(f"rules.md holds out {len(held)} quarters; config.toml says {holdout_count}")
    lacking = [q for q in held if by_label.get(q, {}).get("signal") in (None, "")]
    if lacking:
        raise SetupError(f"no signal for held-out quarter(s) {', '.join(lacking)}")
    first = shift(holdout_first, 0)
    training = [row["fiscal_quarter"] for row in signal_rows
                if row["signal"] not in ("", None) and row["fiscal_quarter"] < first
                and len(row["fiscal_quarter"]) == len(first)]
    if not training:
        raise SetupError("no training quarters before the held-out ones")
    if training != quarter_range(training[0], training[-1]):
        raise SetupError("the training quarters are not consecutive")
    if shift(training[-1], 1) != holdout_first:
        raise SetupError(f"the training quarters end at {training[-1]}, not just before {holdout_first}")
    return training, held


def growth(revenue: dict[str, int], quarter: str) -> float | None:
    """Net sales of the quarter over net sales of the same quarter a year earlier, minus one."""
    now, before = revenue.get(quarter), revenue.get(shift(quarter, -4))
    if now is None or before is None:
        return None
    return now / before - 1


def two_year_growth(revenue: dict[str, int], quarter: str) -> float | None:
    """Net sales of the quarter over net sales of the same quarter two years earlier, minus one."""
    now, before = revenue.get(quarter), revenue.get(shift(quarter, -8))
    if now is None or before is None:
        return None
    return now / before - 1


def two_year_quarters(training: list[str], revenue: dict[str, int]) -> list[str]:
    """The training quarters that have revenue two years earlier: the second score's training quarters."""
    quarters = [q for q in training if q in revenue and shift(q, -8) in revenue]
    if not quarters:
        raise SetupError("no training quarter has revenue from two years earlier")
    if quarters != quarter_range(quarters[0], training[-1]):
        raise SetupError("the two-year training quarters are not consecutive up to the last training quarter")
    return quarters


def two_year_rows(signal_rows: list[dict], current: dict[str, int], base: dict[str, int],
                  quarters: list[str]) -> list[dict]:
    """Rows whose revenue_growth is two-year growth: current[q] over base[q two years earlier], minus one."""
    missing = [q for q in quarters if q not in current or shift(q, -8) not in base]
    if missing:
        raise SetupError(f"no two-year revenue growth for {', '.join(missing)}: "
                         "revenue for it or two years earlier is missing")
    by_label = {row["fiscal_quarter"]: row for row in signal_rows}
    return [{
        "fiscal_quarter": q,
        "signal": float(by_label[q]["signal"]),
        "signal_se": float(by_label[q]["signal_se"]),
        "revenue_growth": current[q] / base[shift(q, -8)] - 1,
        "two_years_earlier_net_sales": base[shift(q, -8)],
    } for q in quarters]


def two_year_base(revenue: dict[str, int], held_rows: list[dict]) -> dict[str, int]:
    """Two-years-earlier figures for the held-out quarters (rules.md, second score).

    A quarter whose figure is printed as the year-earlier column of a held-out quarter's own
    filings (FY2021, printed in the FY2022 filings) uses that printed figure; earlier quarters
    (FY2020) use revenue.csv, which comes from the 10-K quarterly tables.
    """
    base = dict(revenue)
    for row in held_rows:
        base[shift(row["fiscal_quarter"], -4)] = row["prior_year_net_sales"]
    return base


def build_rows(signal_rows: list[dict], revenue: dict[str, int], quarters: list[str],
               prior_year: dict[str, int] | None = None) -> list[dict]:
    """prior_year, when it has a quarter, replaces the stored year-earlier figure for that quarter
    (rules.md: a held-out quarter's growth uses the year-earlier figure from its own filings)."""
    by_label = {row["fiscal_quarter"]: row for row in signal_rows}
    prior_year = prior_year or {}
    rows = []
    for quarter in quarters:
        if quarter in prior_year and quarter in revenue:
            value = revenue[quarter] / prior_year[quarter] - 1
        else:
            value = growth(revenue, quarter)
        if value is None:
            raise SetupError(f"no year-over-year revenue growth for {quarter}: revenue for it or a year earlier is missing")
        rows.append({
            "fiscal_quarter": quarter,
            "signal": float(by_label[quarter]["signal"]),
            "signal_se": float(by_label[quarter]["signal_se"]),
            "revenue_growth": value,
        })
    return rows


def thresholds(training: list[dict]) -> tuple[float, float]:
    """(median signal, median revenue growth) over the training quarters."""
    return (statistics.median(row["signal"] for row in training),
            statistics.median(row["revenue_growth"] for row in training))


def classify(value: float, threshold: float) -> str:
    return ABOVE if value > threshold else NOT_ABOVE


def score(rows: list[dict], signal_threshold: float, growth_threshold: float,
          previous_growth: float | None) -> list[dict]:
    """Adds the rule's prediction, the actual class, hit or miss, and the comparison rule.

    The comparison rule ("same as last quarter") predicts the class of the previous
    quarter's growth, which is public before the quarter being predicted ends.
    previous_growth is the growth of the quarter just before rows[0]; rows must be
    consecutive quarters.
    """
    out = []
    for i, row in enumerate(rows):
        if i and shift(rows[i - 1]["fiscal_quarter"], 1) != row["fiscal_quarter"]:
            raise SetupError("score() needs consecutive quarters")
        prediction = classify(row["signal"], signal_threshold)
        actual = classify(row["revenue_growth"], growth_threshold)
        naive = classify(previous_growth, growth_threshold) if previous_growth is not None else None
        out.append({
            **row,
            "prediction": prediction,
            "actual": actual,
            "hit": prediction == actual,
            "close_call": abs(row["signal"] - signal_threshold) < 2 * row["signal_se"],
            "last_quarter_prediction": naive,
            "last_quarter_hit": None if naive is None else naive == actual,
        })
        previous_growth = row["revenue_growth"]
    return out


def chance_of_at_least(hits: int, trials: int, p: float = 0.5) -> float:
    """Probability of at least `hits` hits in `trials` coin flips with hit chance p."""
    return sum(math.comb(trials, k) * p ** k * (1 - p) ** (trials - k) for k in range(hits, trials + 1))


def shuffle_chance(hits: int, trials: int, predicted_above: int, actual_above: int) -> float:
    """Chance of at least `hits` hits if the actual results were dealt to the quarters at random.

    Keeps the rule's own split (predicted_above "above" calls) and the real number of
    "above" results (actual_above). If x of the "above" calls land on "above" results,
    hits = 2x + trials - predicted_above - actual_above.
    """
    total = math.comb(trials, predicted_above)
    chance = 0.0
    for x in range(0, min(predicted_above, actual_above) + 1):
        ways = math.comb(actual_above, x) * math.comb(trials - actual_above, predicted_above - x)
        if ways and 2 * x + trials - predicted_above - actual_above >= hits:
            chance += ways / total
    return chance


# ---------- git guards ----------

def _git(*args: str) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    except FileNotFoundError:
        raise SetupError("git is not on PATH") from None


def tag_commit(tag: str = PREREG_TAG) -> str | None:
    result = _git("rev-parse", "-q", "--verify", f"refs/tags/{tag}^{{commit}}")
    return result.stdout.strip() or None


def check_tag_pushed(tag: str) -> None:
    """The pushed copy on GitHub is the outside evidence of when rules.md was fixed."""
    result = _git("ls-remote", "origin", f"refs/tags/{PREREG_TAG}", f"refs/tags/{PREREG_TAG}^{{}}")
    if result.returncode != 0:
        raise SetupError("cannot reach the GitHub copy (origin) to check the pre-registration tag.")
    remote = {line.split()[1]: line.split()[0] for line in result.stdout.splitlines() if line.strip()}
    pushed = remote.get(f"refs/tags/{PREREG_TAG}^{{}}") or remote.get(f"refs/tags/{PREREG_TAG}")
    if pushed != tag:
        raise SetupError(f"the tag {PREREG_TAG} on GitHub is missing or points elsewhere. Push it first.")


def check_preregistration(holdout_path: Path, signal_commit: str) -> dict:
    """Refuses unless the pre-registration came first and nothing pinned changed. Returns the commits."""
    tag = tag_commit()
    if not tag:
        raise SetupError(f"the pre-registration tag {PREREG_TAG} does not exist. Approve and tag rules.md first.")
    for path in PINNED_FILES:
        if _git("cat-file", "-e", f"{tag}:{path}").returncode != 0:
            raise SetupError(f"{path} is not part of the pre-registration commit ({PREREG_TAG}).")
        if _git("ls-files", "--error-unmatch", path).returncode != 0:
            raise SetupError(f"{path} is no longer tracked by git.")
    changed = _git("diff", "--quiet", tag, "--", *PINNED_FILES)
    if changed.returncode != 0:
        raise SetupError(f"one of {', '.join(PINNED_FILES)} differs from the pre-registration ({PREREG_TAG}).")
    if _git("diff", "--quiet", signal_commit, "--", "data/signal.csv").returncode != 0:
        raise SetupError(f"data/signal.csv differs from the Phase 6 commit {signal_commit} named in rules.md.")
    relative = holdout_path.relative_to(ROOT).as_posix()
    if _git("ls-files", "--error-unmatch", relative).returncode != 0:
        raise SetupError(f"{relative} is not committed. Commit it (after the tag) before scoring.")
    if _git("diff", "--quiet", "HEAD", "--", relative).returncode != 0:
        raise SetupError(f"{relative} has uncommitted changes.")
    added = _git("log", "--diff-filter=A", "--format=%H", "--", relative).stdout.split()
    if not added:
        raise SetupError(f"cannot find the commit that added {relative}")
    first_added = added[-1]
    if first_added == tag or _git("merge-base", "--is-ancestor", tag, first_added).returncode != 0:
        raise SetupError(f"{relative} was added before or together with the pre-registration, not after it.")
    later = _git("log", "--format=%h", f"{first_added}..HEAD", "--", relative).stdout.split()
    if later:
        raise SetupError(f"{relative} was changed after it was first committed (in {', '.join(later)}). "
                         "The first committed version is the one that counts; restore it.")
    check_tag_pushed(tag)
    def when(commit: str) -> str:
        return _git("show", "-s", "--format=%h %cI", commit).stdout.strip()
    return {"prereg": when(tag), "holdout_added": when(first_added)}


# ---------- output ----------

def write_csv(rows: list[dict], path: Path) -> None:
    fields = list(rows[0])
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({key: (f"{value:.6f}" if isinstance(value, float) else value) for key, value in row.items()})


def pct(value: float) -> str:
    return f"{value * 100:+.2f}%"


def _table(rows: list[dict], growth_name: str = "Revenue growth") -> list[str]:
    lines = [f"| Quarter | Signal | {growth_name} | Rule says | Actual | Hit | Close call | Same as last quarter says |",
             "|---|---:|---:|---|---|---|---|---|"]
    for row in rows:
        lines.append(
            f"| {row['fiscal_quarter']} | {row['signal']:+.4f} | {pct(row['revenue_growth'])} | {row['prediction']} | "
            f"{row['actual']} | {'hit' if row['hit'] else 'miss'} | {'yes' if row['close_call'] else ''} | "
            f"{row['last_quarter_prediction'] or 'n/a'} |")
    return lines


CLOSE_CALL_NOTE = ("\"Close call\": the signal is within two standard errors of the threshold, "
                   "so sampling noise alone could flip the prediction.")


def _training_lines(rows: list[dict], growth_name: str, growth_threshold: float) -> list[str]:
    hits = sum(row["hit"] for row in rows)
    naive = [row for row in rows if row["last_quarter_hit"] is not None]
    return [
        f"- Training quarters: {len(rows)} ({rows[0]['fiscal_quarter']} to {rows[-1]['fiscal_quarter']}).",
        f"- Median {growth_name}: {pct(growth_threshold)} ({growth_threshold:.10f}).",
        f"- The rule's record on these quarters: {hits} of {len(rows)} "
        f"(a coin would get at least that many {chance_of_at_least(hits, len(rows)):.0%} of the time).",
        f"- \"Same as last quarter\" record: {sum(r['last_quarter_hit'] for r in naive)} of {len(naive)}.",
        f"- Close calls: {sum(r['close_call'] for r in rows)} of {len(rows)}.",
    ]


def training_report(rows: list[dict], signal_threshold: float, growth_threshold: float, holdout: list[str],
                    two_year_rows: list[dict], two_year_threshold: float) -> str:
    lines = [
        "# Phase 7: the rule on the training quarters",
        "",
        "Written by `uv run python -m tone_signal.backtest`. Revenue comes from `data/financials/revenue.csv`. "
        f"The held-out quarters ({holdout[0]} to {holdout[-1]}) are not loaded.",
        "",
        "## Main score: year-over-year growth",
        "",
        f"- Median signal: {signal_threshold:+.5f}.",
        *_training_lines(rows, "revenue growth", growth_threshold),
        "",
        "The thresholds are the medians of these same quarters. They split each series half and half but were "
        "not tuned to get hits, so this describes the training years. It is not a test.",
        "",
        *_table(rows),
        "",
        CLOSE_CALL_NOTE,
        "",
        "## Second score: two-year growth",
        "",
        "The same signal and the same signal threshold, checked against growth over the same quarter two years "
        "earlier. The first training quarters are missing because revenue starts in FY2015.",
        "",
        *_training_lines(two_year_rows, "two-year growth", two_year_threshold),
        "",
        "Neighbouring quarters share a year of revenue here, so \"same as last quarter\" looks stronger than it is.",
        "",
        *_table(two_year_rows, "Two-year growth"),
        "",
    ]
    return "\n".join(lines)


def _shuffle(rows: list[dict]) -> float:
    return shuffle_chance(sum(row["hit"] for row in rows), len(rows),
                          sum(row["prediction"] == ABOVE for row in rows), sum(row["actual"] == ABOVE for row in rows))


def verdict_lines(main_rows: list[dict], two_year: list[dict]) -> list[str]:
    """The verdict rests on the main score alone (rules.md)."""
    main_passes, second_below = _shuffle(main_rows) < 0.05, _shuffle(two_year) < 0.05
    lines = [f"**Verdict (main score only, the pre-registered test): "
             f"{'passes' if main_passes else 'does not pass'} the 5% line.**"]
    if second_below and not main_passes:
        lines.append("The second score alone is below the 5% line. Under rules.md this does not count as a pass.")
    else:
        lines.append("The second score never changes the verdict, whatever its result.")
    return lines


def _result_lines(rows: list[dict], growth_name: str, growth_threshold: float, label: str) -> list[str]:
    n = len(rows)
    hits = sum(row["hit"] for row in rows)
    predicted_above = sum(row["prediction"] == ABOVE for row in rows)
    actual_above = sum(row["actual"] == ABOVE for row in rows)
    naive_hits = sum(bool(row["last_quarter_hit"]) for row in rows)
    shuffle = _shuffle(rows)
    return [
        f"- **{label}: {hits} of {n}.**",
        f"- Held-out quarters with {growth_name} above {pct(growth_threshold)}: {actual_above} of {n}. "
        f"The rule said \"above\" for {predicted_above}.",
        f"- With no information, a rule with this split would score "
        f"{(n - predicted_above - actual_above) + 2 * predicted_above * actual_above / n:.1f} of {n} on average.",
        f"- Chance of at least {hits} hits if the results were dealt to the quarters at random: "
        f"{shuffle:.1%}. {'Below' if shuffle < 0.05 else 'Not below'} the 5% line.",
        f"- Chance of at least {hits} hits by coin flips: {chance_of_at_least(hits, n):.1%}.",
        f"- Comparisons: \"same as last quarter\" {naive_hits} of {n}; always \"above\" {actual_above} of {n}; "
        f"always \"not above\" {n - actual_above} of {n}.",
        f"- Close calls: {sum(r['close_call'] for r in rows)} of {n}.",
    ]


def results_report(rows: list[dict], two_year: list[dict], rule: dict, commits: dict, notes: list[str]) -> str:
    lines = [
        "# Phase 7: the held-out test",
        "",
        "Written by `uv run python -m tone_signal.backtest --holdout`.",
        "",
        f"- Pre-registration (`{PREREG_TAG}`): {commits['prereg']}. Held-out revenue first committed: {commits['holdout_added']}.",
        f"- Thresholds as written in rules.md: signal {rule['signal_threshold']:+.5f}, growth {pct(rule['growth_threshold'])} "
        f"({rule['growth_threshold']:.10f}), two-year growth {pct(rule['two_year_growth_threshold'])} "
        f"({rule['two_year_growth_threshold']:.10f}).",
        "",
        *verdict_lines(rows, two_year),
        "",
        "## Main score: year-over-year growth (the pre-registered test)",
        "",
        *_result_lines(rows, "growth", rule["growth_threshold"], "The rule"),
        "",
        *_table(rows),
        "",
        CLOSE_CALL_NOTE,
        "",
        "## Second score: two-year growth (reported beside the main test, not instead of it)",
        "",
        "The same eight predictions, checked against growth over the same quarter two years earlier. "
        "FY2022 quarters are compared with the FY2020 figures in data/financials/revenue.csv (10-K quarterly "
        "tables). FY2023 quarters are compared with the FY2021 figures printed as the year-earlier column of "
        "the FY2022 filings. This score never counts as a pass.",
        "",
        *_result_lines(two_year, "two-year growth", rule["two_year_growth_threshold"], "The same predictions"),
        "",
        *_table(two_year, "Two-year growth"),
        "",
        "## Revenue used",
        "",
        "\"Elsewhere\" columns: the same quarter's figure from revenue.csv, or from another held-out quarter's own "
        "filing row. They are cross-checks only.",
        "",
        "| Quarter | Net sales (US$ thousands) | Year earlier, as printed | Year earlier, elsewhere | "
        "Two years earlier, used | Two years earlier, in revenue.csv | Source |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    second_by_label = {row["fiscal_quarter"]: row for row in two_year}
    if list(second_by_label) != [row["fiscal_quarter"] for row in rows]:
        raise SetupError("the two scores cover different quarters")
    for row in rows:
        second = second_by_label[row["fiscal_quarter"]]
        stored, stored_two = row["stored_prior_year_net_sales"], second["stored_two_years_earlier_net_sales"]
        lines.append(f"| {row['fiscal_quarter']} | {row['net_sales']:,} | {row['prior_year_net_sales']:,} | "
                     f"{'' if stored is None else f'{stored:,}'} | {second['two_years_earlier_net_sales']:,} | "
                     f"{'' if stored_two is None else f'{stored_two:,}'} | {row['source']} |")
    lines += ["", "## Differences found while loading", ""]
    lines += [f"- {note}" for note in notes] if notes else ["- None."]
    lines.append("")
    return "\n".join(lines)


# ---------- main ----------

def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Phase 7 prediction rule and held-out test.")
    parser.add_argument("--holdout", action="store_true", help="score the held-out quarters (after the pre-registration)")
    args = parser.parse_args(argv)
    try:
        config = load_config()
        holdout_count = int(config["financials"]["holdout_quarters"])
        for path in (SIGNAL_PATH, REVENUE_PATH, RULES_PATH):
            if not path.exists():
                raise SetupError(f"{path.relative_to(ROOT)} is missing")
        rules_text = RULES_PATH.read_text(encoding="utf-8")
        rule = documented_rule(rules_text)
        signal_rows = read_signal()
        train_q, hold_q = split_quarters(signal_rows, rule["holdout_first"], rule["holdout_last"], holdout_count)
        revenue = read_revenue(REVENUE_PATH)
        leaked = sorted(set(revenue) & set(hold_q))
        if leaked:
            raise SetupError(f"{REVENUE_PATH.relative_to(ROOT)} holds held-out quarters ({', '.join(leaked)}). "
                             "They belong in revenue_holdout.csv, loaded after the pre-registration.")
        if HOLDOUT_REVENUE_PATH.exists() and not tag_commit():
            raise SetupError(f"{HOLDOUT_REVENUE_PATH.relative_to(ROOT)} exists but rules.md has not been "
                             f"pre-registered ({PREREG_TAG}). Held-out revenue must not be loaded before that.")
        training = build_rows(signal_rows, revenue, train_q)
        signal_threshold, growth_threshold = thresholds(training)
        scored_training = score(training, signal_threshold, growth_threshold, growth(revenue, shift(train_q[0], -1)))
        two_year_q = two_year_quarters(train_q, revenue)
        training_two_year = two_year_rows(signal_rows, revenue, revenue, two_year_q)
        two_year_threshold = statistics.median(row["revenue_growth"] for row in training_two_year)
        scored_two_year = score(training_two_year, signal_threshold, two_year_threshold,
                                two_year_growth(revenue, shift(two_year_q[0], -1)))
        documented_values = tuple(rule[key] for key in THRESHOLD_KEYS)
        computed_values = (signal_threshold, growth_threshold, two_year_threshold)
        if any(abs(a - b) > 1e-10 for a, b in zip(documented_values, computed_values)):
            raise SetupError(f"rules.md's thresholds {documented_values} differ from what the training quarters give "
                             f"({signal_threshold:.6f}, {growth_threshold:.10f}, {two_year_threshold:.10f}).")
        documented = documented_predictions(rules_text)
        by_label = {row["fiscal_quarter"]: row for row in signal_rows}
        computed = {q: (float(by_label[q]["signal"]), classify(float(by_label[q]["signal"]), rule["signal_threshold"]))
                    for q in hold_q}
        if documented != computed:
            raise SetupError("the predictions written in rules.md differ from those the rule gives now: "
                             f"written {documented}, now {computed}")

        if not args.holdout:
            write_csv(scored_training, TRAINING_CSV)
            write_csv(scored_two_year, TRAINING_TWO_YEAR_CSV)
            TRAINING_REPORT.write_text(training_report(scored_training, signal_threshold, growth_threshold, hold_q,
                                                       scored_two_year, two_year_threshold),
                                       encoding="utf-8", newline="\n")
            print(f"Training quarters: {len(training)}. Median signal {signal_threshold:.10f}, "
                  f"median growth {growth_threshold:.10f}.")
            print(f"Rule record on training quarters: {sum(r['hit'] for r in scored_training)} of {len(training)}.")
            print(f"Second score (two-year growth): {len(training_two_year)} training quarters, median "
                  f"{two_year_threshold:.10f}, record {sum(r['hit'] for r in scored_two_year)} of {len(training_two_year)}.")
            print("Held-out predictions (as in rules.md): "
                  + ", ".join(f"{q} {p}" for q, (_, p) in computed.items()))
            print(f"Wrote {TRAINING_CSV.relative_to(ROOT)}, {TRAINING_TWO_YEAR_CSV.relative_to(ROOT)} and "
                  f"{TRAINING_REPORT.relative_to(ROOT)}.")
            return 0

        if not tag_commit():
            raise SetupError(f"the pre-registration tag {PREREG_TAG} does not exist. Approve and tag rules.md first.")
        if not HOLDOUT_REVENUE_PATH.exists():
            raise SetupError(f"{HOLDOUT_REVENUE_PATH.relative_to(ROOT)} is missing")
        commits = check_preregistration(HOLDOUT_REVENUE_PATH, rule["signal_commit"])
        held_rows = read_holdout_revenue(HOLDOUT_REVENUE_PATH, hold_q)
        current = {r["fiscal_quarter"]: r["net_sales"] for r in held_rows}
        stored_all = {**revenue, **current}
        notes = []
        for r in held_rows:
            q = r["fiscal_quarter"]
            stored = stored_all.get(shift(q, -4))
            r["stored_prior_year_net_sales"] = stored
            if stored is not None and stored != r["prior_year_net_sales"]:
                notes.append(f"{q}: the year-earlier figure printed in its filings is {r['prior_year_net_sales']:,}; "
                             f"the figure for {shift(q, -4)} "
                             f"{'in revenue.csv' if shift(q, -4) in revenue else 'in its own held-out row'} "
                             f"is {stored:,}. The printed figure is used.")
            for key, label in (("release_net_sales", "net sales"), ("release_prior_year_net_sales", "year-earlier net sales")):
                filed = r["net_sales"] if key == "release_net_sales" else r["prior_year_net_sales"]
                if r[key] is None:
                    notes.append(f"{q}: the earnings release's {label} was not recorded, so it was not cross-checked.")
                elif r[key] != filed:
                    notes.append(f"{q}: the earnings release says {label} {r[key]:,}; the filings say {filed:,}. "
                                 "The filings are used.")
        held = build_rows(signal_rows, current, hold_q, {r["fiscal_quarter"]: r["prior_year_net_sales"] for r in held_rows})
        results = score(held, rule["signal_threshold"], rule["growth_threshold"], scored_training[-1]["revenue_growth"])
        for row, source in zip(results, held_rows):
            row.update({key: source[key] for key in ("net_sales", "prior_year_net_sales", "stored_prior_year_net_sales",
                                                     "source", "quartr_document_ids")})
            row["always_above_hit"] = row["actual"] == ABOVE
        # Second score: two-years-earlier figures as printed in filings (rules.md), with the
        # figures stored in revenue.csv as a cross-check.
        base = two_year_base(revenue, held_rows)
        held_two_year = two_year_rows(signal_rows, current, base, hold_q)
        results_two_year = score(held_two_year, rule["signal_threshold"], rule["two_year_growth_threshold"],
                                 scored_two_year[-1]["revenue_growth"])
        if [r["prediction"] for r in results_two_year] != [r["prediction"] for r in results]:
            raise SetupError("the second score's predictions differ from the main score's")
        for row in results_two_year:
            q, before = row["fiscal_quarter"], shift(row["fiscal_quarter"], -8)
            row["net_sales"] = current[q]
            row["stored_two_years_earlier_net_sales"] = revenue.get(before)
            row["always_above_hit"] = row["actual"] == ABOVE
            stored = revenue.get(before)
            if stored is not None and stored != row["two_years_earlier_net_sales"]:
                other = classify(current[q] / stored - 1, rule["two_year_growth_threshold"])
                effect = ("the same" if other == row["actual"]
                          else f"\"{other}\" instead of \"{row['actual']}\"")
                notes.append(f"{q} (second score): the figure for {before} printed in the filings is "
                             f"{row['two_years_earlier_net_sales']:,}; revenue.csv stores {stored:,}. The printed "
                             f"figure is used. With the stored one the result would be {effect}.")
        report = results_report(results, results_two_year, rule, commits, notes)   # may refuse; write nothing first
        write_csv(results, RESULTS_CSV)
        write_csv(results_two_year, RESULTS_TWO_YEAR_CSV)
        RESULTS_REPORT.write_text(report, encoding="utf-8", newline="\n")
        hits = sum(row["hit"] for row in results)
        print(f"Pre-registration: {commits['prereg']}; held-out revenue added: {commits['holdout_added']}.")
        print(f"Held-out record: {hits} of {len(results)}.")
        print(f"Second score (two-year growth, never counts as a pass): "
              f"{sum(r['hit'] for r in results_two_year)} of {len(results_two_year)}.")
        print(verdict_lines(results, results_two_year)[0].strip("*"))
        for note in notes:
            print("Note:", note)
        print(f"Wrote {RESULTS_CSV.relative_to(ROOT)}, {RESULTS_TWO_YEAR_CSV.relative_to(ROOT)} and "
              f"{RESULTS_REPORT.relative_to(ROOT)}.")
        return 0
    except SetupError as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 2
    except (ValueError, KeyError) as error:
        print(f"Stopped: a file or setting could not be read ({type(error).__name__}: {error})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
