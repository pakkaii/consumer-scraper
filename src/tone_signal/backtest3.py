"""Third test (rules3.md): do the companies whose reviews improved most also see sales growth pick up most?

  uv run python -m tone_signal.backtest3 signals   builds data/phase10_signals.csv (no sales figures used)
  uv run python -m tone_signal.backtest3 score     scores them, once every order check passes

This file is fixed at the tag phase10-prereg. `score` refuses to run unless the plan tag and the signals
tag are both on GitHub, nothing pinned at either has changed, and the sales file was first committed
after the signals tag. Nothing is fitted to the sales figures.
"""

from __future__ import annotations

import csv
import math
import statistics
import sys
from pathlib import Path

import numpy as np

from tone_signal.backtest2 import _git, _pinned_unchanged, calendar_range, check_tag_pushed, push_times, tag_commit, write_rows
from tone_signal.settings import ROOT, SetupError

PREREG_TAG, SIGNALS_TAG = "phase10-prereg", "phase10-signals"
DATA = ROOT / "data"
PRODUCTS_PATH = DATA / "phase10_products.csv"          # which Amazon products count for which company
PLAN_PATH = DATA / "phase10_sample_plan.csv"           # order, review_key, company, quarter
STARS_PATH = DATA / "phase10_stars.csv"                # company, quarter, reviews, mean_rating (all reviews)
SCORES_PATH = DATA / "phase10_scores.csv"              # Jev's answers for the sample
READABLE_PATH = DATA / "phase10_readable.csv"          # company, quarter, readable, measure, document, note
SIGNALS_PATH = DATA / "phase10_signals.csv"
SALES_PATH = DATA / "financials" / "sales12.csv"       # company, quarter, currency, sales, sales_year_earlier, source, note
FX_PATH = DATA / "financials" / "fx12.csv"             # quarter, currency, units_per_usd (ECB quarterly averages)
RESULTS_PATH = DATA / "phase10_results.csv"
REPORT_PATH = ROOT / "docs" / "phase10_results.md"
PINNED_AT_PREREG = ["rules3.md", "rubric.md", "src/tone_signal/backtest3.py", "src/tone_signal/backtest2.py",
                    "src/tone_signal/rubric.py", "docs/third_test_simulation.py"]
PINNED_AT_SIGNALS = [p.relative_to(ROOT).as_posix() for p in
                     (PRODUCTS_PATH, PLAN_PATH, STARS_PATH, SCORES_PATH, READABLE_PATH, SIGNALS_PATH)]

# Company -> first and last quarter tested. The order is fixed because the shuffles depend on it.
WINDOWS = {
    "Turtle Beach": ("2015Q2", "2023Q1"), "GoPro": ("2015Q2", "2023Q1"), "Garmin": ("2015Q2", "2023Q1"),
    "Nintendo": ("2015Q2", "2023Q1"), "Pilot": ("2015Q2", "2023Q1"), "Brother": ("2015Q2", "2023Q1"),
    "Nikon": ("2015Q2", "2023Q1"), "Spigen": ("2015Q2", "2023Q1"), "Koss": ("2015Q2", "2023Q1"),
    "Roku": ("2017Q4", "2022Q3"), "Fitbit": ("2015Q3", "2020Q3"), "Arlo": ("2018Q3", "2023Q1"),
}
COMPANIES = list(WINDOWS)
QUARTERS = calendar_range("2015Q2", "2023Q1")
FLAGGED = {
    "Turtle Beach": set(calendar_range("2018Q1", "2020Q3")),
    "Garmin": set(calendar_range("2019Q2", "2020Q2")) | {"2016Q4", "2017Q1", "2017Q4", "2018Q1", "2022Q4", "2023Q1"},
    "Nikon": set(calendar_range("2016Q2", "2017Q2")) | {"2021Q2"},
}
PERIODS = {"to 2019 Q4": ("2015Q2", "2019Q4"), "2020 Q1 to 2021 Q4": ("2020Q1", "2021Q4"), "from 2022 Q1": ("2022Q1", "2023Q1")}
SIGNALS = ("tone", "stars")
BASELINE, MIN_REVIEWS, MIN_QUARTERS = 4, 100, 12
SHUFFLES, SEED, MARK = 100_000, 20261216, 0.02
CLOSE = 1e-9                                           # scores this close count as equal


# ---------- quarters and signals ----------

def shift(quarter: str, by: int) -> str:
    year, q = map(int, quarter.split("Q"))
    index = year * 4 + q - 1 + by
    return f"{index // 4}Q{index % 4 + 1}"


def needed_review_quarters(company: str) -> list[str]:
    """The tested quarters plus the four before the first one."""
    first, last = WINDOWS[company]
    return calendar_range(shift(first, -BASELINE), last)


def needed_sales_quarters(company: str) -> list[str]:
    """The tested quarters plus the one before, which the first change in growth needs."""
    first, last = WINDOWS[company]
    return calendar_range(shift(first, -1), last)


def deviations(averages: dict[str, float | None]) -> dict[str, float]:
    """This quarter's average minus the mean of the previous four; only where all five exist."""
    out = {}
    for quarter, value in averages.items():
        before = [averages.get(shift(quarter, -k)) for k in range(1, BASELINE + 1)]
        if value is not None and None not in before:
            out[quarter] = value - sum(before) / BASELINE
    return out


def _rows(path: Path) -> list[dict]:
    if not path.exists():
        raise SetupError(f"{path.name} is missing.")
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def build_signals(plan: list[dict], scores: dict[str, dict], stars: list[dict]) -> list[dict]:
    """One row per company and review quarter. An average needs at least 100 usable reviews."""
    tones: dict[tuple[str, str], list[float]] = {}
    sampled: dict[tuple[str, str], int] = {}
    for row in plan:
        cell, score = (row["company"], row["quarter"]), scores.get(row["review_key"])
        sampled[cell] = sampled.get(cell, 0) + 1
        if score is not None and score["seller_or_shipping_only"] != "true":
            tones.setdefault(cell, []).append(float(score["tone"]))
    all_stars = {(row["company"], row["quarter"]): row for row in stars}
    out = []
    for company in COMPANIES:
        quarters = needed_review_quarters(company)
        tone, star = {}, {}
        for q in quarters:
            values, counted = tones.get((company, q), []), all_stars.get((company, q))
            tone[q] = statistics.fmean(values) if len(values) >= MIN_REVIEWS else None
            star[q] = float(counted["mean_rating"]) if counted and int(counted["reviews"]) >= MIN_REVIEWS else None
        tone_signal, star_signal = deviations(tone), deviations(star)
        for q in quarters:
            out.append({
                "company": company, "quarter": q, "tested": "true" if q >= WINDOWS[company][0] else "false",
                "reviews_sampled": sampled.get((company, q), 0), "reviews_in_mean": len(tones.get((company, q), [])),
                "mean_tone": _cell(tone[q]), "tone_signal": _cell(tone_signal.get(q)),
                "reviews_all": int(all_stars[company, q]["reviews"]) if (company, q) in all_stars else 0,
                "mean_rating": _cell(star[q]), "stars_signal": _cell(star_signal.get(q)),
            })
    return out


def _cell(value: float | None) -> str:
    return "" if value is None else f"{value:.8f}"


# ---------- sales ----------

def read_readable(path: Path | None = None) -> dict[str, list[str]]:
    """Company -> quarters whose documents could be read. Every needed quarter must have a row."""
    out: dict[str, list[str]] = {company: [] for company in COMPANIES}
    seen = set()
    for row in _rows(path or READABLE_PATH):
        cell = (row["company"], row["quarter"])
        if row["company"] not in WINDOWS or row["quarter"] not in needed_sales_quarters(row["company"]) or cell in seen:
            raise SetupError(f"unexpected or repeated row in the readable list: {cell}")
        if row["readable"] not in ("true", "false"):
            raise SetupError(f"readable must be true or false: {cell}")
        seen.add(cell)
        if row["readable"] == "true":
            out[row["company"]].append(row["quarter"])
    missing = [(c, q) for c in COMPANIES for q in needed_sales_quarters(c) if (c, q) not in seen]
    if missing:
        raise SetupError(f"the readable list has no row for {len(missing)} company-quarters, first {missing[0]}")
    return out


def usable_quarters(readable: list[str], company: str) -> list[str]:
    """Tested quarters whose own documents and the quarter before's can both be read."""
    return [q for q in calendar_range(*WINDOWS[company]) if q in readable and shift(q, -1) in readable]


def companies_in(readable: dict[str, list[str]]) -> list[str]:
    """Companies with at least 12 usable quarters, in the fixed order."""
    return [c for c in COMPANIES if len(usable_quarters(readable[c], c)) >= MIN_QUARTERS]


def read_fx(path: Path | None = None) -> dict[tuple[str, str], float]:
    out = {}
    for row in _rows(path or FX_PATH):
        rate = float(row["units_per_usd"])
        if not (math.isfinite(rate) and rate > 0) or (row["currency"], row["quarter"]) in out:
            raise SetupError(f"bad or repeated exchange rate: {row}")
        out[row["currency"], row["quarter"]] = rate
    return out


def growth_rates(sales: list[dict], fx: dict[tuple[str, str], float], readable: dict[str, list[str]]) -> tuple[dict, list]:
    """Growth on a year earlier in US dollars, each quarter at its own rate. Also lists readable quarters left out."""
    growth: dict[str, dict[str, float]] = {c: {} for c in COMPANIES}
    seen: set[tuple[str, str]] = set()
    currencies: dict[str, str] = {}

    def per_usd(currency: str, quarter: str) -> float:
        if currency == "USD":
            return 1.0
        if (currency, quarter) not in fx:
            raise SetupError(f"no exchange rate for {currency} in {quarter}")
        return fx[currency, quarter]

    for row in sales:
        company, q, currency = row["company"], row["quarter"], row["currency"]
        if company not in WINDOWS or q not in readable[company] or (company, q) in seen:
            raise SetupError(f"sales row is repeated or not on the readable list: {company} {q}")
        if currencies.setdefault(company, currency) != currency:
            raise SetupError(f"{company} has sales in more than one currency")
        seen.add((company, q))
        if not row["sales"].strip() or not row["sales_year_earlier"].strip():
            seen.discard((company, q))
            continue
        now, before = float(row["sales"]), float(row["sales_year_earlier"])
        if not (math.isfinite(now) and math.isfinite(before) and now > 0 and before > 0):
            raise SetupError(f"sales must be above zero: {company} {q}")
        growth[company][q] = (now / per_usd(currency, q)) / (before / per_usd(currency, shift(q, -4))) - 1
    left_out = [(c, q) for c in COMPANIES for q in readable[c] if (c, q) not in seen]
    return growth, left_out


def pickups(growth: dict[str, float]) -> dict[str, float]:
    """This quarter's growth minus last quarter's."""
    return {q: g - growth[shift(q, -1)] for q, g in growth.items() if shift(q, -1) in growth}


# ---------- the score ----------

def grid(values: dict[str, dict[str, float]], companies: list[str], quarters: list[str]) -> np.ndarray:
    return np.array([[values.get(c, {}).get(q, np.nan) for q in quarters] for c in companies], float)


def average_ranks(values: np.ndarray) -> np.ndarray:
    """1 for the lowest; tied values share the average rank."""
    return np.array([(values < v).sum() + ((values == v).sum() + 1) / 2 for v in values])


def unit(values: np.ndarray) -> np.ndarray:
    """Centred and scaled to length one, or all zeros when there is nothing to rank."""
    centred = values - values.mean()
    length = math.sqrt(float((centred ** 2).sum()))
    return centred / length if length > CLOSE else np.zeros_like(centred)


def contributions(signal: np.ndarray, result: np.ndarray, controls: tuple[np.ndarray, ...] = ()) -> tuple[np.ndarray, np.ndarray]:
    """Per company and quarter: the weighted signal rank and the result rank. Empty cells are zero.

    Within a quarter the product of the two, added over companies, is that quarter's rank correlation
    times the square root of (companies - 1). With controls, the result ranks are first regressed on the
    controls' ranks within the quarter and what is left over is used instead.
    """
    have = ~np.isnan(signal) & ~np.isnan(result)
    for control in controls:
        have &= ~np.isnan(control)
    x, y = np.zeros_like(signal), np.zeros_like(result)
    for t in range(signal.shape[1]):
        k = have[:, t]
        n = int(k.sum())
        if n < 2:
            continue
        x[k, t] = unit(average_ranks(signal[k, t])) * math.sqrt(n - 1)
        target = average_ranks(result[k, t])
        if controls:
            design = np.column_stack([np.ones(n)] + [average_ranks(c[k, t]) for c in controls])
            target = target - design @ np.linalg.lstsq(design, target, rcond=None)[0]
        y[k, t] = unit(target)
    return x, y


def score_of(x: np.ndarray, y: np.ndarray) -> float:
    cells = x * y
    size = math.sqrt(float((cells ** 2).sum()))
    return float(cells.sum()) / size if size > CLOSE else 0.0


def shuffles(count: int) -> np.ndarray:
    rng = np.random.default_rng(SEED)
    return np.array([rng.permutation(count) for _ in range(SHUFFLES)])


def chance_of_luck(x: np.ndarray, y: np.ndarray, orders: np.ndarray) -> tuple[float, float]:
    """(score, share of shuffles scoring at least as high). Whole review histories are dealt to whole sales histories."""
    total, size = x @ y.T, (x ** 2) @ (y ** 2).T       # [i, j]: company i's reviews against company j's sales
    real = score_of(x, y)
    company = np.arange(len(x))
    spread = np.sqrt(size[company, orders].sum(1))
    shuffled = np.divide(total[company, orders].sum(1), spread, out=np.zeros(len(orders)), where=spread > CLOSE)
    return real, (1 + int((shuffled >= real - CLOSE).sum())) / (1 + len(orders))


def judge(signal: np.ndarray, result: np.ndarray, controls: tuple[np.ndarray, ...] = (), orders: np.ndarray | None = None) -> dict:
    x, y = contributions(signal, result, controls)
    if orders is None:
        orders = shuffles(len(signal))
    score, chance = chance_of_luck(x, y, orders)
    used = ~np.isnan(signal) & ~np.isnan(result)
    for control in controls:
        used &= ~np.isnan(control)
    filled = used.sum(0)
    weights = np.where(filled >= 2, np.sqrt(np.maximum(filled - 1, 0)), 0.0)
    mean = float((x * y).sum() / weights.sum()) if weights.any() else 0.0
    return {"score": score, "chance": chance, "cells": int(used.sum()), "quarters": int((filled >= 2).sum()),
            "mean_correlation": mean}


def verdict(main: dict, added: dict) -> str:
    if main["chance"] >= MARK:
        return "does not pass"
    return "passes" if added["chance"] < MARK else "passes, but not shown to add to free forecasts"


def direction(signal: np.ndarray, result: np.ndarray) -> dict:
    """How often the sign was right, beside always guessing the more common direction."""
    have = ~np.isnan(signal) & ~np.isnan(result)
    up, guess = result[have] > 0, signal[have] > 0
    n = len(up)
    return {"n": n, "right": int((up == guess).sum()), "common": int(max(up.sum(), n - up.sum()))}


def spearman(a: list[float], b: list[float]) -> float:
    return float((unit(average_ranks(np.array(a, float))) * unit(average_ranks(np.array(b, float)))).sum())


# ---------- the order checks ----------

def first_commit_after(path: Path, tag: str, commit: str) -> str:
    """The commit that first added the file. Refuses if it came before the tag or was changed later."""
    relative = path.relative_to(ROOT).as_posix()
    if _git("ls-files", "--error-unmatch", relative).returncode != 0:
        raise SetupError(f"{relative} is not committed.")
    if _git("diff", "--quiet", "HEAD", "--", relative).returncode != 0:
        raise SetupError(f"{relative} has uncommitted changes.")
    if _git("log", "--full-history", "--format=%H", commit, "--", relative).stdout.strip():
        raise SetupError(f"{relative} appears in the history before {tag}.")
    added = _git("log", "--full-history", "--diff-filter=A", "--format=%H", "--", relative).stdout.split()
    if not added or added[-1] == commit or _git("merge-base", "--is-ancestor", commit, added[-1]).returncode != 0:
        raise SetupError(f"{relative} was not first committed after {tag}.")
    later = _git("log", "--full-history", "--format=%h", f"{added[-1]}..HEAD", "--", relative).stdout.split()
    if later:
        raise SetupError(f"{relative} was changed after it was first committed ({', '.join(later)}).")
    return added[-1]


def check_order() -> dict[str, str]:
    prereg, signals = tag_commit(PREREG_TAG), tag_commit(SIGNALS_TAG)
    if not prereg or not signals:
        raise SetupError(f"both tags {PREREG_TAG} and {SIGNALS_TAG} must exist before scoring.")
    if prereg == signals or _git("merge-base", "--is-ancestor", prereg, signals).returncode != 0:
        raise SetupError(f"{SIGNALS_TAG} must come after {PREREG_TAG}.")
    _pinned_unchanged(PREREG_TAG, prereg, PINNED_AT_PREREG)
    _pinned_unchanged(SIGNALS_TAG, signals, PINNED_AT_SIGNALS)
    added = {path.name: first_commit_after(path, SIGNALS_TAG, signals) for path in (SALES_PATH, FX_PATH)}
    check_tag_pushed(PREREG_TAG, prereg)
    check_tag_pushed(SIGNALS_TAG, signals)
    when = lambda c: _git("show", "-s", "--format=%h, commit date %cI", c).stdout.strip()
    return {"Plan tagged": when(prereg), "Signals tagged": when(signals), **{f"{n} added": when(c) for n, c in added.items()}}


# ---------- commands ----------

def run_signals() -> int:
    from tone_signal import rubric
    from tone_signal.compare import read_jev
    from tone_signal.settings import load_config
    plan = _rows(PLAN_PATH)
    scores = read_jev(load_config()["jev"]["model"], rubric.RUBRIC_VERSION, SCORES_PATH)
    answered = {row["review_key"] for row in _rows(SCORES_PATH) if row["rubric_version"] == rubric.RUBRIC_VERSION}
    waiting = sum(row["review_key"] not in answered for row in plan)
    if waiting:
        raise SetupError(f"{waiting:,} reviews in the sample have not been scored yet.")
    rows = build_signals(plan, scores, _rows(STARS_PATH))
    write_rows(rows, SIGNALS_PATH)
    tested = [r for r in rows if r["tested"] == "true"]
    print(f"wrote {SIGNALS_PATH.name}: {len(tested)} tested company-quarters, "
          f"{sum(bool(r['tone_signal']) for r in tested)} with a tone signal, {sum(bool(r['stars_signal']) for r in tested)} with a star signal")
    return 0


def analyse(signal_rows: list[dict], growth: dict[str, dict[str, float]], companies: list[str],
            readable: dict[str, list[str]]) -> dict:
    """Every number in the report. Only `main` decides the verdict."""
    change = {c: pickups(growth[c]) for c in companies}
    usable = {c: set(usable_quarters(readable[c], c)) for c in companies}
    tested = {c: {q: v for q, v in change[c].items() if q in usable[c]} for c in companies}
    result = grid(tested, companies, QUARTERS)
    plain = grid({c: {q: v for q, v in growth[c].items() if q in usable[c]} for c in companies}, companies, QUARTERS)
    last = grid({c: {shift(q, 1): v for q, v in change[c].items()} for c in companies}, companies, QUARTERS)
    year = grid({c: {shift(q, 4): v for q, v in change[c].items()} for c in companies}, companies, QUARTERS)
    flagged = np.array([[q in FLAGGED.get(c, ()) for q in QUARTERS] for c in companies])
    orders = shuffles(len(companies))
    out: dict = {"result": result, "signals": {}, "free": {
        "minus last quarter's change": judge(-last, result, orders=orders),
        "minus the change a year earlier": judge(-year, result, orders=orders)}}
    for name in SIGNALS:
        values: dict[str, dict[str, float]] = {c: {} for c in companies}
        for row in signal_rows:
            if row["company"] in values and row["tested"] == "true" and row[f"{name}_signal"]:
                values[row["company"]][row["quarter"]] = float(row[f"{name}_signal"])
        signal = grid(values, companies, QUARTERS)
        main = judge(signal, result, orders=orders)
        added = judge(signal, result, (last, year), orders)
        item = {"grid": signal, "main": main, "added": added, "verdict": verdict(main, added),
                "growth": judge(signal, plain, orders=orders), "direction": direction(signal, result),
                "without flagged": judge(np.where(flagged, np.nan, signal), result, orders=orders), "periods": {}, "without": {}, "alone": {}}
        for label, (first, end) in PERIODS.items():
            inside = np.array([first <= q <= end for q in QUARTERS])
            item["periods"][label] = judge(np.where(inside, signal, np.nan), result, orders=orders)
        fewer = shuffles(len(companies) - 1)
        for i, company in enumerate(companies):
            keep = [j for j in range(len(companies)) if j != i]
            item["without"][company] = judge(signal[keep], result[keep], orders=fewer)
            both = ~np.isnan(signal[i]) & ~np.isnan(result[i])
            item["alone"][company] = (int(both.sum()), spearman(signal[i][both], result[i][both]) if both.sum() > 2 else None)
        out["signals"][name] = item
    return out


def logitech() -> dict[str, tuple[int, float]]:
    """Logitech on its own, from the first test's data. Shown only; already seen before this test."""
    from tone_signal.backtest2 import calendar_quarter, growth_series
    growth = {calendar_quarter(q): g for q, g in growth_series().items()}
    rows = [r for r in _rows(DATA / "signal.csv") if r["fiscal_quarter"] <= "FY2023Q4"]
    change = pickups(growth)
    out = {}
    for name, column in (("tone", "mean_tone"), ("stars", "mean_rating")):
        signal = deviations({calendar_quarter(r["fiscal_quarter"]): float(r[column]) if r[column] else None for r in rows})
        shared = sorted(set(signal) & set(change))
        out[name] = (len(shared), spearman([signal[q] for q in shared], [change[q] for q in shared]))
    return out


def _chance(value: float) -> str:
    return "under 0.1%" if value < 0.001 else f"{value:.1%}"


def write_report(found: dict, companies: list[str], left_out: list, order: dict[str, str], logi: dict) -> None:
    title = {"tone": "Tone", "stars": "Star rating"}
    lines = ["# Third test: results", "", "Written by `uv run python -m tone_signal.backtest3 score`. The rules are in [rules3.md](../rules3.md).", "",
             "## Verdict", "", "| Signal | Verdict | Average quarterly correlation | Chance of luck | Pass mark |", "|---|---|---:|---:|---:|"]
    for name in SIGNALS:
        item = found["signals"][name]
        lines.append(f"| {title[name]} | **{item['verdict']}** | {item['main']['mean_correlation']:+.3f} | {_chance(item['main']['chance'])} | below {MARK:.0%} |")
    lines += ["", f"Companies scored: {len(companies)} of {len(COMPANIES)}. Company-quarters: "
              + ", ".join(f"{found['signals'][n]['main']['cells']} for {title[n].lower()}" for n in SIGNALS) + ".",
              "This is the third test in the project. The first (Logitech, tone) did not pass. The second (Logitech, PC shipments and Google searches) is reported separately.", ""]
    dropped = [c for c in COMPANIES if c not in companies]
    if dropped:
        lines += [f"Dropped for having fewer than {MIN_QUARTERS} usable quarters: {', '.join(dropped)}.", ""]
    if left_out:
        lines += ["Listed as readable but left out because no figure could be read: " + ", ".join(f"{c} {q}" for c, q in left_out) + ".", ""]
    lines += ["## Shown for information; none of this decides the verdict", "",
              "| Check | Tone: correlation | Tone: chance of luck | Stars: correlation | Stars: chance of luck |", "|---|---:|---:|---:|---:|"]

    def row(label: str, pick) -> str:
        cells = [f"{pick(found['signals'][n])['mean_correlation']:+.3f} | {_chance(pick(found['signals'][n])['chance'])}" for n in SIGNALS]
        return f"| {label} | " + " | ".join(cells) + " |"

    lines.append(row("The main test", lambda s: s["main"]))
    lines.append(row("After removing the two free forecasts", lambda s: s["added"]))
    lines.append(row("Against plain sales growth", lambda s: s["growth"]))
    lines.append(row("Without the flagged quarters", lambda s: s["without flagged"]))
    lines += [row(f"Only {label}", lambda s, label=label: s["periods"][label]) for label in PERIODS]
    lines += [row(f"Leaving out {c}", lambda s, c=c: s["without"][c]) for c in companies]
    lines += ["", "| Free forecast, scored alone | Correlation | Chance of luck |", "|---|---:|---:|"]
    lines += [f"| {k} | {v['mean_correlation']:+.3f} | {_chance(v['chance'])} |" for k, v in found["free"].items()]
    lines += ["", "| Direction of the change in growth | Right | Always guessing the more common direction |", "|---|---:|---:|"]
    for name in SIGNALS:
        d = found["signals"][name]["direction"]
        lines.append(f"| {title[name]} | {d['right']} of {d['n']} | {d['common']} of {d['n']} |")
    lines += ["", "| Company on its own (correlation over time) | Quarters | Tone | Stars |", "|---|---:|---:|---:|"]
    show = lambda v: "" if v is None else f"{v:+.2f}"
    for c in companies:
        (n, tone), (_, star) = (found["signals"][s]["alone"][c] for s in SIGNALS)
        lines.append(f"| {c} | {n} | {show(tone)} | {show(star)} |")
    lines.append(f"| Logitech (not counted) | {logi['tone'][0]} | {show(logi['tone'][1])} | {show(logi['stars'][1])} |")
    lines += ["", "Every company and quarter is in [data/phase10_results.csv](../data/phase10_results.csv).", "", "## Order of events", ""]
    lines += [f"- {k}: {v}" for k, v in order.items()]
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def run_score() -> int:
    order = check_order()
    readable = read_readable()
    companies = companies_in(readable)
    if len(companies) < 4:
        raise SetupError("fewer than four companies can be scored.")
    growth, left_out = growth_rates(_rows(SALES_PATH), read_fx(), readable)
    found = analyse(_rows(SIGNALS_PATH), growth, companies, readable)
    rows = []
    for i, company in enumerate(companies):
        for t, q in enumerate(QUARTERS):
            if WINDOWS[company][0] <= q <= WINDOWS[company][1]:
                number = lambda v: "" if np.isnan(v) else f"{v:.6f}"
                rows.append({"company": company, "quarter": q, "tone_signal": number(found["signals"]["tone"]["grid"][i, t]),
                             "stars_signal": number(found["signals"]["stars"]["grid"][i, t]),
                             "growth": _cell(growth[company].get(q)), "pickup_in_growth": number(found["result"][i, t]),
                             "flagged": "true" if q in FLAGGED.get(company, ()) else "false"})
    write_rows(rows, RESULTS_PATH)
    order |= {f"{tag} first seen by GitHub": when for tag, when in push_times([PREREG_TAG, SIGNALS_TAG]).items()}
    write_report(found, companies, left_out, order, logitech())
    for name in SIGNALS:
        item = found["signals"][name]
        print(f"{name}: {item['verdict']} (chance of luck {_chance(item['main']['chance'])})")
    print(f"wrote {RESULTS_PATH.name} and {REPORT_PATH.name}")
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv not in (["signals"], ["score"]):
        print("Usage: python -m tone_signal.backtest3 signals | score")
        return 2
    try:
        return run_signals() if argv == ["signals"] else run_score()
    except SetupError as problem:
        print(f"STOP: {problem}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
