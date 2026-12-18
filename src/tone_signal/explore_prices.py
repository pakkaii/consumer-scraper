"""Exploration: review tone and star ratings against share prices.

  uv run python -m tone_signal.explore_prices

NOT a pre-registered test: written after the third test, at the owner's request. Prices come from Yahoo Finance
through the unofficial yfinance library (tone_signal.prices; the owner approved this for personal research).

Each calendar quarter, the companies are ranked by a review signal and by their share return against their home
market (S&P 500 for US shares, Nikkei 225 for Tokyo, KOSDAQ for Spigen), and the ranks are correlated, as in the
third test. Delay +1 means this quarter's reviews against next quarter's share return, which is the version an
investor could actually have used, because a quarter's reviews are only complete when it ends.

Luck is judged by dealing whole review histories to other companies' share histories, re-ranking every time.
Many versions are tried, so the corrected chance (how often the BEST version in a shuffled world does at least
as well) is the figure that matters. Roku (Yahoo returned no data) and Fitbit (delisted, no data) are left out.
"""

from __future__ import annotations

import csv
import math
import sys

import numpy as np

from tone_signal import backtest3 as b3
from tone_signal.backtest2 import calendar_range
from tone_signal.explore3 import review_levels, transforms
from tone_signal.prices import OUT as PRICE_DIR, TICKERS
from tone_signal.settings import ROOT

SHUFFLES, SEED = 2_000, 20261218
LAGS = [-1, 0, 1, 2]
QUARTERS = calendar_range("2014Q1", "2023Q4")
OUT_CSV = ROOT / "data" / "exploration_prices.csv"
OUT_MD = ROOT / "docs" / "exploration_prices.md"
FLAGGED = {("Koss", "2021Q1")}          # the January 2021 meme-stock spike


def quarter_of(day: str) -> str:
    year, month = int(day[:4]), int(day[5:7])
    return f"{year}Q{(month - 1) // 3 + 1}"


def quarter_closes(ticker: str) -> dict[str, float]:
    path = PRICE_DIR / f"{ticker}.csv"
    if not path.exists():
        return {}
    out: dict[str, float] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            out[quarter_of(row["date"])] = float(row["Close"])     # rows are in date order: the last one wins
    return out


def quarter_returns(closes: dict[str, float]) -> dict[str, float]:
    return {q: closes[q] / closes[b3.shift(q, -1)] - 1 for q in closes if b3.shift(q, -1) in closes}


def share_results(companies: list[str]) -> dict[str, dict[str, dict[str, float]]]:
    """target -> company -> quarter. The first full quarter after a listing is the first return."""
    excess, raw = {}, {}
    for c in companies:
        ticker, index = TICKERS[c]
        stock, market = quarter_returns(quarter_closes(ticker)), quarter_returns(quarter_closes(index))
        # a return needs the close at the end of the quarter before, so the listing quarter itself never has one
        raw[c] = stock
        excess[c] = {q: (1 + r) / (1 + market[q]) - 1 for q, r in stock.items() if q in market}
    return {"share return vs home market": excess, "share return": raw}


def ranked(signal: np.ndarray, result: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    return b3.contributions(signal, result)


def run() -> int:
    companies = [c for c in b3.COMPANIES if quarter_closes(TICKERS[c][0])]
    left_out = [c for c in b3.COMPANIES if c not in companies]
    levels, results = review_levels(), share_results(companies)
    versions = []
    for measure in ("tone", "stars"):
        per_company = {c: transforms(levels[measure].get(c, {})) for c in companies}
        for kind in next(iter(per_company.values())):
            signal = b3.grid({c: per_company[c][kind] for c in companies}, companies, QUARTERS)
            for target, values in results.items():
                for lag in LAGS:
                    result = np.array([[values[c].get(b3.shift(q, lag), np.nan)
                                        if (c, b3.shift(q, lag)) not in FLAGGED else np.nan
                                        for q in QUARTERS] for c in companies], float)
                    versions.append({"measure": measure, "signal": kind, "target": target, "lag": lag,
                                     "S": signal, "R": result})

    rng = np.random.default_rng(SEED)
    orders = [rng.permutation(len(companies)) for _ in range(SHUFFLES)]
    shuffled = np.zeros((len(versions), SHUFFLES))
    rows = []
    for i, v in enumerate(versions):
        x, y = ranked(v["S"], v["R"])
        real = b3.score_of(x, y)
        have = ~np.isnan(v["S"]) & ~np.isnan(v["R"])
        filled = have.sum(0)
        weights = np.where(filled >= 2, np.sqrt(np.maximum(filled - 1, 0)), 0.0)
        mean = float((x * y).sum() / weights.sum()) if weights.any() else 0.0
        for k, order in enumerate(orders):                         # full re-ranking in every shuffled world
            xs, ys = ranked(v["S"][order], v["R"])
            shuffled[i, k] = b3.score_of(xs, ys)
        v.update(real=real, mean=mean, cells=int(have[:, filled >= 2].sum()))
    best = np.abs(shuffled).max(0)
    for i, v in enumerate(versions):
        own = (1 + int((np.abs(shuffled[i]) >= abs(v["real"]) - b3.CLOSE).sum())) / (1 + SHUFFLES)
        corrected = (1 + int((best >= abs(v["real"]) - b3.CLOSE).sum())) / (1 + SHUFFLES)
        rows.append({"measure": v["measure"], "signal": v["signal"], "target": v["target"], "lag": v["lag"],
                     "company_quarters": v["cells"], "mean_correlation": round(v["mean"], 4),
                     "chance_own": round(own, 4), "chance_corrected": round(corrected, 4)})

    per_company = company_table(levels, results, companies)
    write(rows, per_company, companies, left_out)
    top = min(rows, key=lambda r: r["chance_own"])
    print(f"{len(rows)} versions, {len(companies)} companies. Best: {top['measure']}, {top['signal']}, {top['target']}, "
          f"delay {top['lag']:+d}: {top['mean_correlation']:+.3f}, own {top['chance_own']:.1%}, corrected {top['chance_corrected']:.1%}")
    return 0


def company_table(levels, results, companies) -> list[dict]:
    """Each company on its own: the test's tone signal against next quarter's return vs the home market."""
    out = []
    excess = results["share return vs home market"]
    for c in companies:
        sig = transforms(levels["tone"].get(c, {}))["vs previous 4 (the test's signal)"]
        pairs = [(s, excess[c][b3.shift(q, 1)]) for q, s in sig.items()
                 if b3.shift(q, 1) in excess[c] and (c, b3.shift(q, 1)) not in FLAGGED]
        if len(pairs) >= 8:
            out.append({"company": c, "quarters": len(pairs), "correlation": b3.spearman([a for a, _ in pairs], [b for _, b in pairs])})
    return out


def write(rows, per_company, companies, left_out) -> None:
    with OUT_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    pct = lambda p: "under 0.1%" if p < 0.001 else f"{p:.1%}"
    lines = [
        "# Exploration: review tone and star ratings against share prices",
        "",
        "Written by `uv run python -m tone_signal.explore_prices`. **Exploration, not a test**, run after the third test at",
        "the owner's request. Prices: Yahoo Finance via the unofficial yfinance library, adjusted for splits and dividends,",
        "approved by the owner for personal research.",
        "",
        f"- **Companies:** {len(companies)} ({', '.join(companies)}). Left out: {', '.join(left_out)} (no usable price data).",
        "- **Share result:** the calendar-quarter share return, both raw and against the home market (S&P 500, Nikkei 225,",
        "  KOSDAQ). Koss 2021 Q1 (the meme-stock spike) is left out.",
        "- **Delay:** share quarter = review quarter + delay. **Delay +1 is the usable version:** reviews known at the end of",
        "  a quarter against the next quarter's share return.",
        f"- **Versions tried:** {len(rows)} (tone and stars x 5 readings x 2 share results x {len(LAGS)} delays).",
        f"- **Chances of luck:** whole review histories dealt to other companies' share histories, re-ranked each time,",
        f"  {SHUFFLES:,} shuffles, two-sided. The corrected chance asks how often the best of all {len(rows)} versions in a",
        "  shuffled world does at least as well; below 5% would be worth a fresh test.",
        "",
        f"**Best corrected chance of luck: {pct(min(r['chance_corrected'] for r in rows))}.**",
        "",
        "## In short (checked independently on 18 Dec 2026)",
        "",
        "- **Nothing here.** No version comes close to a corrected 5%. The version an investor could have used (this",
        "  quarter's tone against next quarter's return against the home market) is about zero.",
        "- **The top row is not a lead:** its own chance is about 5% (5.1% with 20,000 shuffles), it uses raw returns, which",
        "  rank yen, won and dollar returns together and so partly measure market differences, and at delay -1 the reviews",
        "  come after the share moves.",
        "- **Brother on its own (+0.46)** would be unusual for one company chosen in advance (about 1%), but with 10 companies",
        "  looked at, the most extreme reaching that far happens about 12% of the time. Not evidence on its own.",
        "- **Caveats:** the indices are price indices (no dividends) while the shares include dividends, which flatters",
        "  every dividend payer's return against its market by roughly its quarterly yield; ranks make this matter little.",
        "  Roku is out because two requests to Yahoo returned no usable data and no more were made (it may well be",
        "  available); Fitbit is out because it was delisted in 2021 and Yahoo has no data.",
        "",
        "## The 12 versions with the smallest own chance of luck",
        "",
        "| Measure | Reading | Share result | Delay | Company-quarters | Correlation | Own chance | Corrected chance |",
        "|---|---|---|---:|---:|---:|---:|---:|",
    ]
    lines += [f"| {r['measure']} | {r['signal']} | {r['target']} | {r['lag']:+d} | {r['company_quarters']} | "
              f"{r['mean_correlation']:+.3f} | {pct(r['chance_own'])} | {pct(r['chance_corrected'])} |"
              for r in sorted(rows, key=lambda r: r["chance_own"])[:12]]
    lines += ["", "## The test's tone signal at each delay", "",
              "| Share result | " + " | ".join(f"delay {lag:+d}" for lag in LAGS) + " |", "|---|" + "---:|" * len(LAGS)]
    for target in ("share return vs home market", "share return"):
        for measure in ("tone", "stars"):
            cells = {r["lag"]: r for r in rows if r["measure"] == measure and r["target"] == target
                     and r["signal"] == "vs previous 4 (the test's signal)"}
            lines.append(f"| {measure}, {target} | " + " | ".join(
                f"{cells[lag]['mean_correlation']:+.3f} ({pct(cells[lag]['chance_own'])})" for lag in LAGS) + " |")
    lines += ["", "Correlation, with the own chance of luck in brackets.", "",
              "## Each company on its own: tone signal against next quarter's return vs its home market", "",
              "With 32 quarters, correlations between about -0.35 and +0.35 are within chance (about -0.46 to +0.46 for Arlo's 19).",
              "Brother is outside that band, but with 10 companies one doing so happens about 12% of the time.", "",
              "| Company | Quarters | Correlation |", "|---|---:|---:|"]
    lines += [f"| {r['company']} | {r['quarters']} | {r['correlation']:+.2f} |" for r in per_company]
    lines += ["", "Every version is in [data/exploration_prices.csv](../data/exploration_prices.csv)."]
    OUT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(run())
