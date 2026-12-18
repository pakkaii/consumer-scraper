"""Exploration after the third test: other delays and other ways of reading the reviews.

  uv run python -m tone_signal.explore3

This is NOT a pre-registered test. It was written after the third test's results were seen, at the owner's
request, to look for patterns. Many versions are tried, so the best of them will look good by luck alone.
The report therefore gives, beside each version's own chance of luck, a corrected chance that asks how often
the BEST of all the versions tried would look at least this good if reviews and sales were unrelated.
Anything found here would need a fresh test on new data before it could be believed.

Uses the same scored reviews, star ratings, sales and exchange rates as the third test, and the same score:
within each quarter, rank the companies by review signal and by sales result; the weighted correlation of the
ranks, summed over quarters; whole review histories shuffled across companies to judge luck. Two-sided here,
because no direction was fixed in advance.
"""

from __future__ import annotations

import csv
import math
import sys

import numpy as np

from tone_signal import backtest3 as b3
from tone_signal.backtest2 import calendar_range
from tone_signal.settings import ROOT

SHUFFLES, SEED = 10_000, 20261218
OUT_CSV = ROOT / "data" / "exploration3.csv"
OUT_MD = ROOT / "docs" / "exploration3.md"
LAGS = [-1, 0, 1, 2, 3, 4]          # sales quarter = review quarter + lag
QUARTERS = calendar_range("2013Q1", "2024Q4")   # wide enough for every shift used


def _f(value: str) -> float | None:
    return float(value) if value.strip() else None


def review_levels() -> dict[str, dict[str, dict[str, float]]]:
    """measure -> company -> quarter -> quarterly level (mean tone of the sample, mean star rating of all reviews)."""
    out = {"tone": {}, "stars": {}}
    with b3.SIGNALS_PATH.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            tone = _f(row["mean_tone"]) if int(row["reviews_in_mean"] or 0) >= b3.MIN_REVIEWS else None
            stars = _f(row["mean_rating"]) if int(row["reviews_all"] or 0) >= b3.MIN_REVIEWS else None
            for name, value in (("tone", tone), ("stars", stars)):
                if value is not None:
                    out[name].setdefault(row["company"], {})[row["quarter"]] = value
    return out


def transforms(level: dict[str, float]) -> dict[str, dict[str, float]]:
    """Five ways to turn a company's quarterly levels into a signal."""
    s = b3.shift
    get = level.get
    out = {"vs previous 4 (the test's signal)": {}, "change on last quarter": {}, "change on a year earlier": {},
           "two quarters in a row (+1 up, -1 down, 0 mixed)": {}, "last 2 quarters vs 4 before": {}}
    for q, v in level.items():
        prev4 = [get(s(q, -k)) for k in range(1, 5)]
        if None not in prev4:
            out["vs previous 4 (the test's signal)"][q] = v - sum(prev4) / 4
        if get(s(q, -1)) is not None:
            out["change on last quarter"][q] = v - get(s(q, -1))
        if get(s(q, -4)) is not None:
            out["change on a year earlier"][q] = v - get(s(q, -4))
        a, b_, c = v, get(s(q, -1)), get(s(q, -2))
        if b_ is not None and c is not None:
            up, down = a > b_ and b_ > c, a < b_ and b_ < c
            out["two quarters in a row (+1 up, -1 down, 0 mixed)"][q] = 1.0 if up else -1.0 if down else 0.0
        before = [get(s(q, -k)) for k in range(2, 6)]
        if get(s(q, -1)) is not None and None not in before:
            out["last 2 quarters vs 4 before"][q] = (v + get(s(q, -1))) / 2 - sum(before) / 4
    return out


def sales_results() -> dict[str, dict[str, dict[str, float]]]:
    """target -> company -> quarter. Growth on a year earlier in US dollars, and its pick-up on last quarter."""
    readable = b3.read_readable()
    growth, _ = b3.growth_rates(b3._rows(b3.SALES_PATH), b3.read_fx(), readable)
    return {"pick-up in growth": {c: b3.pickups(g) for c, g in growth.items()},
            "growth on a year earlier": growth}


def shifted_grid(values: dict[str, dict[str, float]], companies: list[str], lag: int) -> np.ndarray:
    """Column t holds the value for quarter QUARTERS[t] + lag."""
    return np.array([[values.get(c, {}).get(b3.shift(q, lag), np.nan) for q in QUARTERS] for c in companies], float)


def run() -> int:
    companies = b3.COMPANIES
    levels, results = review_levels(), sales_results()
    variants = []
    for measure in ("tone", "stars"):
        per_company = {c: transforms(levels[measure].get(c, {})) for c in companies}
        for kind in next(iter(per_company.values())):
            signal = b3.grid({c: per_company[c][kind] for c in companies}, companies, QUARTERS)
            for target, values in results.items():
                for lag in LAGS:
                    result = shifted_grid(values, companies, lag)
                    x, y = b3.contributions(signal, result)
                    have = ~np.isnan(signal) & ~np.isnan(result)
                    variants.append({"measure": measure, "signal": kind, "target": target, "lag": lag, "x": x, "y": y,
                                     "have": have})

    rng = np.random.default_rng(SEED)
    orders = np.array([rng.permutation(len(companies)) for _ in range(SHUFFLES)])
    company = np.arange(len(companies))
    real = np.zeros(len(variants))
    shuffled = np.zeros((len(variants), SHUFFLES))
    for i, v in enumerate(variants):
        x, y = v["x"], v["y"]
        real[i] = b3.score_of(x, y)
        total, size = x @ y.T, (x ** 2) @ (y ** 2).T
        spread = np.sqrt(size[company, orders].sum(1))
        shuffled[i] = np.divide(total[company, orders].sum(1), spread, out=np.zeros(SHUFFLES), where=spread > b3.CLOSE)
        filled = v["have"].sum(0)
        weights = np.where(filled >= 2, np.sqrt(np.maximum(filled - 1, 0)), 0.0)
        v["mean_correlation"] = float((x * y).sum() / weights.sum()) if weights.any() else 0.0
        v["cells"] = int(v["have"][:, filled >= 2].sum())
    best_shuffled = np.abs(shuffled).max(0)                      # the best version in each shuffled world
    rows = []
    for i, v in enumerate(variants):
        own = (1 + int((np.abs(shuffled[i]) >= abs(real[i]) - b3.CLOSE).sum())) / (1 + SHUFFLES)
        corrected = (1 + int((best_shuffled >= abs(real[i]) - b3.CLOSE).sum())) / (1 + SHUFFLES)
        rows.append({"measure": v["measure"], "signal": v["signal"], "target": v["target"], "lag": v["lag"],
                     "company_quarters": v["cells"], "mean_correlation": round(v["mean_correlation"], 4),
                     "score": round(float(real[i]), 4), "chance_own": round(own, 4), "chance_corrected": round(corrected, 4)})

    streak = streak_table(levels["tone"], results["pick-up in growth"], companies)
    write(rows, streak)
    best = min(rows, key=lambda r: r["chance_own"])
    print(f"{len(rows)} versions tried. Best: {best['measure']}, {best['signal']}, {best['target']}, lag {best['lag']}: "
          f"correlation {best['mean_correlation']:+.3f}, own chance {best['chance_own']:.1%}, corrected {best['chance_corrected']:.1%}")
    print(f"Wrote {OUT_CSV.relative_to(ROOT)} and {OUT_MD.relative_to(ROOT)}.")
    return 0


def streak_table(tone: dict, pickup: dict, companies: list[str]) -> list[dict]:
    """After two quarters of falling (or rising) tone, how did the NEXT quarter's growth pick-up compare with the
    other companies that quarter? Pick-ups are measured against that quarter's average over the companies with one,
    so shocks that hit everyone (the pandemic) cancel."""
    s = b3.shift
    quarter_mean: dict[str, float] = {}
    quarter_median: dict[str, float] = {}
    for q in QUARTERS:
        vals = [pickup[c][q] for c in companies if q in pickup.get(c, {})]
        if len(vals) >= 2:
            quarter_mean[q] = sum(vals) / len(vals)
            quarter_median[q] = float(np.median(vals))
    groups = {"tone fell two quarters in a row": [], "mixed": [], "tone rose two quarters in a row": []}
    for c in companies:
        t = tone.get(c, {})
        for q in QUARTERS:
            a, b_, cc = t.get(q), t.get(s(q, -1)), t.get(s(q, -2))
            nxt = s(q, 1)
            if None in (a, b_, cc) or nxt not in pickup.get(c, {}) or nxt not in quarter_mean:
                continue
            rel = pickup[c][nxt] - quarter_mean[nxt]
            rel_med = pickup[c][nxt] - quarter_median[nxt]
            key = ("tone fell two quarters in a row" if a < b_ < cc else
                   "tone rose two quarters in a row" if a > b_ > cc else "mixed")
            groups[key].append((rel, rel_med))
    out = []
    for key, pairs in groups.items():
        n = len(pairs)
        vals, meds = [a for a, _ in pairs], [m for _, m in pairs]
        out.append({"group": key, "n": n,
                    "mean_relative_pickup_pp": round(100 * sum(vals) / n, 2) if n else None,
                    "median_vs_quarter_median_pp": round(100 * float(np.median(meds)), 2) if n else None,
                    "share_below_quarter_median": round(sum(v < 0 for v in meds) / n, 3) if n else None})
    return out


def write(rows: list[dict], streak: list[dict]) -> None:
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    pct = lambda p: "under 0.1%" if p < 0.001 else f"{p:.1%}"
    top = sorted(rows, key=lambda r: r["chance_own"])[:15]
    lines = [
        "# Exploration after the third test: delays and other ways of reading the reviews",
        "",
        "Written by `uv run python -m tone_signal.explore3`. **This is exploration, not a test.** It was written after",
        "the third test's results were seen, at the owner's request. Nothing here can change any test's verdict.",
        "",
        "## In short (checked independently on 18 Dec 2026)",
        "",
        f"- **Nothing survives the correction for trying {len(rows)} versions.** The best corrected chance of luck is "
        f"{min(r['chance_corrected'] for r in rows):.1%}; below 5% would have been worth a fresh test.",
        "- **The owner's idea, two quarters of falling tone followed by a worse quarter, shows nothing.** After two falls,",
        "  the next quarter's pick-up in growth was about the same as the other companies' (table at the end).",
        "- **After two quarters of rising tone, the next quarter looked better** (about 37% below the quarter's median",
        "  against about 48% expected). A separate shuffle test, run by the checker, gives a one-sided chance of luck of",
        "  about 3-4%, but this pattern was picked after looking and is outside the correction, and the ranked version",
        "  of the same idea shows nothing (correlation +0.01). At most a lead for a fresh test on new data.",
        "- **The strongest pattern runs the other way:** better tone or stars go with LOWER year-on-year sales growth, at",
        "  delays -1, 0 and +1 (about -0.13 to -0.21). It appears just as much when the reviews come after the sales, so it",
        "  looks like reviews reacting to sales booms (new buyers, stock-outs, launch problems), not forecasting them. It",
        "  stays negative when any one company is left out, but is roughly halved without Turtle Beach or Fitbit and",
        "  weakens a lot without 2020-2021. The delay-0 version was already in the third test's report.",
        "- **Why chances differ from the test's:** the test was one-sided with 100,000 shuffles; here they are two-sided",
        "  with 10,000. Each version's own chance also reuses the real pairing's ranks in every shuffle, as the test",
        "  did; re-ranking each time makes the top rows' own chances about 0.6-1.0% instead of 0.3-0.7%. The corrected",
        "  chances are the figures that matter.",
        "",
        f"- **Versions tried:** {len(rows)} = 2 review measures (tone, stars) x 5 ways of reading them x 2 sales targets x {len(LAGS)} delays.",
        "- **Delay:** the sales quarter compared is the review quarter plus the delay. Delay 1 means this quarter's",
        "  reviews against next quarter's sales. Delay -1 means reviews that come after the sales quarter.",
        "- **Score:** the same within-quarter ranking as the third test (correlation from -1 to +1), two-sided.",
        f"- **Own chance of luck:** how often shuffling whole review histories across companies scores at least as far",
        f"  from zero, {SHUFFLES:,} shuffles.",
        f"- **Corrected chance of luck:** how often the BEST of all {len(rows)} versions in a shuffled world does at least",
        "  as well. This is the honest figure when picking the best of many tries. Below 5% would be worth a fresh test.",
        "",
        "## The 15 versions with the smallest own chance of luck",
        "",
        "| Measure | Reading | Sales target | Delay | Company-quarters | Correlation | Own chance | Corrected chance |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    lines += [f"| {r['measure']} | {r['signal']} | {r['target']} | {r['lag']:+d} | {r['company_quarters']} | "
              f"{r['mean_correlation']:+.3f} | {pct(r['chance_own'])} | {pct(r['chance_corrected'])} |" for r in top]
    lines += ["", "## Tone, the test's own reading, at each delay", "",
              "| Sales target | " + " | ".join(f"delay {lag:+d}" for lag in LAGS) + " |",
              "|---|" + "---:|" * len(LAGS)]
    for target in ("pick-up in growth", "growth on a year earlier"):
        cells = {r["lag"]: r for r in rows if r["measure"] == "tone" and r["target"] == target
                 and r["signal"] == "vs previous 4 (the test's signal)"}
        lines.append(f"| {target} | " + " | ".join(f"{cells[lag]['mean_correlation']:+.3f} ({pct(cells[lag]['chance_own'])})"
                                                   for lag in LAGS) + " |")
    lines += ["", "Correlation, with the own chance of luck in brackets.", "",
              "## After two quarters of falling tone, was the next quarter worse?", "",
              "Next quarter's pick-up in growth, measured against that quarter's figures for all companies, so shocks that hit",
              "everyone cancel. Percentage points. The mean is pulled around by a few huge quarters (pick-ups run from about -48",
              "to +42 pp), so the median is the better guide. About 50% below the median is what chance gives.", "",
              "| Before | Cases | Mean vs quarter mean | Median vs quarter median | Share below quarter median |",
              "|---|---:|---:|---:|---:|"]
    lines += [f"| {s['group']} | {s['n']} | {s['mean_relative_pickup_pp']:+.2f} pp | {s['median_vs_quarter_median_pp']:+.2f} pp | "
              f"{s['share_below_quarter_median']:.0%} |" for s in streak if s["n"]]
    lines += ["", "Cases overlap (a three-quarter rise counts twice), so they are not independent. Checker's shuffle test of the",
              "share below the median: rose twice, one-sided chance about 4%; fell twice, about 41% (no effect)."]
    lines += ["", f"Every version is in [data/exploration3.csv](../data/exploration3.csv)."]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(run())
