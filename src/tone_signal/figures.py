"""Every figure in the README and docs/REPORT.md, drawn from the project's own result files.

  uv run python -m tone_signal.figures

Writes PNGs to docs/figures/. Reads only committed results, plus one aggregate of the local (git-ignored) third-test
sample: the star rating of each scored review, used for the tone-by-stars figure. No review text is read or shown.
Colours follow a validated two-slot categorical palette (blue, orange) with direct labels, a single-hue sequential
ramp and a blue-grey-red diverging ramp.
"""

from __future__ import annotations

import csv
import math
import sys
from collections import defaultdict
from datetime import datetime

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap, LogNorm, TwoSlopeNorm

from tone_signal import backtest3 as b3
from tone_signal.backtest2 import calendar_range
from tone_signal.settings import ROOT

OUT = ROOT / "docs" / "figures"
DATA = ROOT / "data"

BLUE, ORANGE = "#257de0", "#f47230"
INK, INK2, GRID, AXIS, PALE = "#191919", "#666666", "#e7e7e7", "#c2c2c2", "#efefef"
SEQ = LinearSegmentedColormap.from_list("seq", ["#f5f9ff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
DIV = LinearSegmentedColormap.from_list("div", ["#0f4a96", "#519ced", "#efefef", "#f18a8b", "#b3262a"])

plt.rcParams.update({
    "font.family": ["Segoe UI", "Arial", "DejaVu Sans"], "font.size": 10.5, "text.color": INK,
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "axes.titlecolor": INK, "axes.titlesize": 12,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.titlepad": 12, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": False, "grid.color": GRID, "grid.linewidth": 0.8,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.labelcolor": INK2, "ytick.labelcolor": INK2,
    "legend.frameon": False, "figure.facecolor": "white", "axes.facecolor": "white", "savefig.dpi": 200,
})


def rows(path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def title(fig, text: str, sub: str) -> None:
    """Title and subtitle at fixed distances from the top, whatever the figure's height; the plot starts below them."""
    h = fig.get_figheight()
    lines = sub.count("\n") + 1
    fig.text(0.012, 1 - 0.12 / h, text, fontsize=15, fontweight="bold", color=INK, va="top")
    fig.text(0.012, 1 - 0.47 / h, sub, fontsize=10.5, color=INK2, va="top", linespacing=1.4)
    fig.subplots_adjust(top=1 - (0.95 + 0.38 * (lines - 1)) / h)


def save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / name, bbox_inches="tight", pad_inches=0.25)
    plt.close(fig)
    print(f"wrote docs/figures/{name}")


def pct(p: float) -> str:
    return f"{p:.1%}" if p < 0.995 else f"{p:.0%}"


# ---------- 1. the scoreboard ----------

SCOREBOARD = [  # label, chance of luck, pass mark, note  (sources in the README's table)
    ("Test 1  ·  Logitech: review tone → revenue growth", 0.750, 0.05, "3 of 8 quarters right"),
    ("Test 2  ·  Logitech: PC shipments (IDC) → growth speeding up", 0.0949, 0.025, "11 of 14 right"),
    ("Test 2  ·  Logitech: Google searches → growth speeding up", 0.500, 0.025, "8 of 14 right"),
    ("Test 3  ·  12 companies: review tone → sales pick-up", 0.422, 0.02, "correlation +0.009"),
    ("Test 3  ·  12 companies: star ratings → sales pick-up", 0.886, 0.02, "correlation −0.067"),
    ("Exploration  ·  best of 120 delays and readings (sales)", 0.068, 0.05, "after correcting for 120 tries"),
    ("Exploration  ·  best of 80 versions (share prices)", 0.790, 0.05, "after correcting for 80 tries"),
]


def scoreboard() -> None:
    fig, ax = plt.subplots(figsize=(11, 5.2))
    title(fig, "Nothing beat chance", "Chance that each result is luck (log scale). A result passes only if its dot "
          "lands left of its own pass mark.")
    n = len(SCOREBOARD)
    for i, (label, p, mark, note) in enumerate(SCOREBOARD):
        y = n - 1 - i
        ax.axhspan(y - 0.38, y + 0.38, xmin=0, xmax=1, color="#f6f6f6", lw=0, zorder=0)
        ax.fill_betweenx([y - 0.38, y + 0.38], 0.004, mark, color="#dfeefe", lw=0, zorder=1)
        ax.plot([mark, mark], [y - 0.38, y + 0.38], color=BLUE, lw=1.6, zorder=2)
        ax.plot([mark, p], [y, y], color=AXIS, lw=1.2, zorder=2)
        ax.scatter([p], [y], s=90, color=BLUE, edgecolor="white", linewidth=2, zorder=3)
        ax.text(p * 1.12, y + 0.02, f"{pct(p)}", va="center", fontsize=10.5, fontweight="bold", color=INK, zorder=4)
        ax.text(p * 1.12, y - 0.24, note, va="center", fontsize=8.5, color=INK2, zorder=4)
    ax.set_yticks(range(n))
    ax.set_yticklabels([s[0] for s in SCOREBOARD][::-1], fontsize=10, color=INK)
    ax.set_xscale("log")
    ax.set_xlim(0.004, 3.2)
    ax.set_xticks([0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1])
    ax.set_xticklabels(["1%", "2%", "5%", "10%", "20%", "50%", "100%"])
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_ylim(-0.6, n - 0.1)
    ax.text(0.0045, n - 0.55, "pass zone", color=BLUE, fontsize=8.5, va="bottom")
    ax.minorticks_off()
    ax.set_xlabel("Chance the result is luck (lower is stronger evidence)")
    save(fig, "01_scoreboard.png")


# ---------- 2. the review data ----------

def coverage() -> None:
    stars = rows(DATA / "phase10_stars.csv")
    companies = b3.COMPANIES
    quarters = calendar_range("2014Q2", "2023Q1")
    grid = np.full((len(companies), len(quarters)), np.nan)
    for r in stars:
        if r["quarter"] in quarters:
            grid[companies.index(r["company"]), quarters.index(r["quarter"])] = int(r["reviews"])
    tested = np.zeros_like(grid, dtype=bool)
    for c, (first, last) in b3.WINDOWS.items():
        for q in calendar_range(first, last):
            if q in quarters:
                tested[companies.index(c), quarters.index(q)] = True
    total = int(np.nansum(grid))
    fig, ax = plt.subplots(figsize=(12, 5))
    title(fig, f"{total:,} Amazon US reviews across 12 companies",
          "Reviews per company per quarter (colour, log scale). Dots mark the tested quarters; the four before each "
          "company's first one set its baseline.")
    im = ax.imshow(grid, aspect="auto", cmap=SEQ, norm=LogNorm(vmin=100, vmax=np.nanmax(grid)), interpolation="nearest")
    ys, xs = np.where(tested)
    ax.scatter(xs, ys, s=10, color=INK, alpha=0.45, lw=0)
    ax.set_yticks(range(len(companies)))
    ax.set_yticklabels(companies, color=INK)
    ticks = [i for i, q in enumerate(quarters) if q.endswith("Q1")]
    ax.set_xticks(ticks)
    ax.set_xticklabels([quarters[i][:4] for i in ticks])
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    bar = fig.colorbar(im, ax=ax, fraction=0.025, pad=0.01)
    bar.set_label("reviews in the quarter", color=INK2)
    bar.outline.set_visible(False)
    save(fig, "02_review_coverage.png")


def tone_by_stars() -> None:
    plan_stars = {}
    sample = DATA / "interim" / "phase10_sample_reviews.csv"
    if not sample.exists():
        print("skipped 03_tone_by_stars.png: needs the local (git-ignored) data/interim/phase10_sample_reviews.csv")
        return
    with open(sample, encoding="utf-8", newline="") as handle:
        for r in csv.DictReader(handle):
            plan_stars[r["review_key"]] = int(float(r["rating"]))
    bins = np.linspace(-5, 5, 21)
    counts = np.zeros((5, len(bins) - 1))
    means = defaultdict(list)
    for r in rows(DATA / "phase10_scores.csv"):
        if r["seller_or_shipping_only"] == "true":
            continue
        s, t = plan_stars[r["review_key"]], float(r["tone"])
        counts[s - 1, min(np.searchsorted(bins, t, side="right") - 1, len(bins) - 2)] += 1
        means[s].append(t)
    share = counts / counts.sum(1, keepdims=True)
    n = int(counts.sum())
    fig, ax = plt.subplots(figsize=(11, 4.6))
    title(fig, "The model's tone score tracks the star rating — but adds shades within each star",
          f"Share of each star rating's reviews by tone score ({n:,} scored reviews, third test). White ticks: mean tone.")
    ax.imshow(share, aspect="auto", cmap=SEQ, origin="lower", extent=[-5, 5, 0.5, 5.5], vmin=0, vmax=share.max())
    for s in range(1, 6):
        m = float(np.mean(means[s]))
        ax.plot([m, m], [s - 0.42, s + 0.42], color="white", lw=2.4)
        ax.text(5.15, s, f"mean {m:+.2f}   ({len(means[s]):,} reviews)", va="center", fontsize=9.5, color=INK)
    ax.set_yticks(range(1, 6))
    ax.set_yticklabels([f"{s} ★" for s in range(1, 6)], color=INK)
    ax.set_xlabel("Tone score from the language model (−5 very negative … +5 very positive)")
    ax.set_xticks(range(-5, 6))
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.set_xlim(-5, 5)
    save(fig, "03_tone_by_stars.png")


# ---------- 3. test 1: Logitech ----------

def fiscal_range(first: str, last: str) -> list[str]:
    y, q = int(first[2:6]), int(first[-1])
    out = []
    while True:
        label = f"FY{y}Q{q}"
        out.append(label)
        if label == last:
            return out
        q += 1
        if q == 5:
            y, q = y + 1, 1


def logitech() -> None:
    sig = {r["fiscal_quarter"]: r for r in rows(DATA / "signal.csv")}
    sales = {r["fiscal_quarter"]: int(r["net_sales_usd_thousands"]) for r in rows(DATA / "financials" / "revenue.csv")}
    growth = {}
    for q in sales:
        y, n = int(q[2:6]), q[-1]
        prev = f"FY{y - 1}Q{n}"
        if prev in sales and int(q[2:6]) <= 2021:
            growth[q] = sales[q] / sales[prev] - 1
    for name in ("revenue_holdout.csv", "revenue_holdout2.csv"):
        for r in rows(DATA / "financials" / name):
            growth[r["fiscal_quarter"]] = int(r["net_sales_usd_thousands"]) / int(r["prior_year_net_sales_usd_thousands"]) - 1
    quarters = fiscal_range("FY2016Q1", "FY2027Q2")
    x = np.arange(len(quarters))
    s = np.array([float(sig[q]["signal"]) if q in sig and sig[q]["signal"] else np.nan for q in quarters])
    se = np.array([float(sig[q]["signal_se"]) if q in sig and sig[q]["signal_se"] else np.nan for q in quarters])
    g = np.array([growth.get(q, np.nan) * 100 for q in quarters])
    held = [quarters.index("FY2022Q1") - 0.5, quarters.index("FY2023Q4") + 0.5]
    held2 = [quarters.index("FY2024Q1") - 0.5, quarters.index("FY2027Q2") + 0.5]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(12, 6.6), sharex=True, gridspec_kw={"hspace": 0.28})
    title(fig, "Test 1 — Logitech: the review signal did not foretell the post-pandemic slump",
          "Top: review-tone signal (this quarter's tone minus the previous four quarters'), with ±2 standard errors. "
          "Bottom: revenue growth on a year earlier.")
    for a in (a1, a2):
        a.axvspan(*held, color="#dfeefe", lw=0)
        a.axvspan(*held2, color="#f6f6f6", lw=0)
        a.grid(axis="y")
        a.set_axisbelow(True)
    a1.fill_between(x, s - 2 * se, s + 2 * se, color=BLUE, alpha=0.15, lw=0)
    a1.plot(x, s, color=BLUE, lw=2)
    a1.axhline(-0.09735, color=INK2, lw=1, ls=(0, (4, 3)))
    a1.text(len(x) - 0.3, -0.09735, "rule's threshold −0.097", ha="right", va="bottom", fontsize=8.5, color=INK2)
    a1.set_ylabel("tone signal")
    a1.text(held[0] + 0.2, a1.get_ylim()[1] * 0.92, "held out: 3 of 8 right (75% chance of luck)", fontsize=9,
            color=BLUE, va="top", fontweight="bold")
    a2.bar(x, g, color=[BLUE if v >= 0 else ORANGE for v in g], width=0.72)
    a2.axhline(9.056, color=INK2, lw=1, ls=(0, (4, 3)))
    a2.text(len(x) - 0.3, 9.056 + 1, "+9.06% (training median)", ha="right", va="bottom", fontsize=8.5, color=INK2)
    a2.axhline(0, color=AXIS, lw=1)
    a2.set_ylabel("revenue growth, %")
    a2.text(held2[0] + 0.2, a2.get_ylim()[1] * 0.92, "second test's held-out quarters", fontsize=9, color=INK2, va="top")
    ticks = [i for i, q in enumerate(quarters) if q.endswith("Q1")]
    a2.set_xticks(ticks)
    a2.set_xticklabels([f"FY{quarters[i][4:6]}" for i in ticks])
    save(fig, "04_test1_logitech.png")


# ---------- 4. test 2 scorecard ----------

def scorecard() -> None:
    r = rows(DATA / "phase9_results.csv")
    labels = [x["fiscal_quarter"] for x in r]
    lines = [("What happened", [x["actual"] for x in r], None),
             ("PC shipments (IDC)", [x["idc_prediction"] for x in r], [x["idc_hit"] == "True" for x in r]),
             ("Google searches", [x["trends_prediction"] for x in r], [x["trends_hit"] == "True" for x in r])]
    fig, ax = plt.subplots(figsize=(12.5, 3.9))
    title(fig, "Test 2 — Logitech: did growth speed up or slow down? 14 quarters held out",
          "Blue ▲ = faster than the quarter before, orange ▼ = slower. ✓ / ✗ = the predictor called it right or wrong.")
    fig.subplots_adjust(top=1 - 1.5 / fig.get_figheight())
    for row, (name, calls, hits) in enumerate(lines):
        y = 2 - row
        for i, call in enumerate(calls):
            colour = BLUE if call == "faster" else ORANGE
            ax.add_patch(plt.Rectangle((i + 0.06, y - 0.36), 0.88, 0.62, color=colour, lw=0,
                                       alpha=1 if hits is None or hits[i] else 0.35))
            ax.text(i + 0.5, y - 0.05, "▲" if call == "faster" else "▼", ha="center", va="center", color="white", fontsize=11)
            if hits is not None:
                ax.text(i + 0.5, y - 0.5, "✓" if hits[i] else "✗", ha="center", va="center",
                        color=INK if hits[i] else INK2, fontsize=10, fontweight="bold")
        if hits is not None:
            ax.text(len(calls) + 0.25, y - 0.05, f"{sum(hits)} of {len(hits)}", va="center", fontsize=11,
                    fontweight="bold", color=INK)
            ax.text(len(calls) + 0.25, y - 0.38, "9.5% chance of luck" if row == 1 else "50% chance of luck",
                    va="center", fontsize=8.5, color=INK2)
    ax.set_xlim(0, len(labels) + 2.2)
    ax.set_ylim(-0.75, 2.45)
    ax.set_yticks([2 - k for k in range(3)])
    ax.set_yticklabels([l[0] for l in lines], color=INK)
    ax.set_xticks([i + 0.5 for i in range(len(labels))])
    ax.set_xticklabels([f"FY{q[4:6]}\nQ{q[-1]}" for q in labels], fontsize=8.5)
    ax.xaxis.tick_top()
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.text(len(labels) - 2 + 0.06, -0.78, "↑ FY27 Q1–Q2: after Claude's knowledge cut-off", ha="left", fontsize=8, color=INK2)
    save(fig, "05_test2_scorecard.png")


# ---------- 5. test 3 ----------

def test3_parts():
    signals = rows(DATA / "phase10_signals.csv")
    readable = b3.read_readable()
    growth, _ = b3.growth_rates(b3._rows(b3.SALES_PATH), b3.read_fx(), readable)
    pick = {c: b3.pickups(g) for c, g in growth.items()}
    companies = b3.companies_in(readable)
    out = {}
    for name in ("tone", "stars"):
        sig = defaultdict(dict)
        for r in signals:
            v = r[f"{name}_signal" if name == "tone" else "stars_signal"]
            if r["tested"] == "true" and v:
                sig[r["company"]][r["quarter"]] = float(v)
        S = b3.grid(sig, companies, b3.QUARTERS)
        R = b3.grid(pick, companies, b3.QUARTERS)
        x, y = b3.contributions(S, R)
        orders = b3.shuffles(len(companies))
        total, size = x @ y.T, (x ** 2) @ (y ** 2).T
        idx = np.arange(len(companies))
        spread = np.sqrt(size[idx, orders].sum(1))
        shuffled = np.divide(total[idx, orders].sum(1), spread, out=np.zeros(len(orders)), where=spread > b3.CLOSE)
        real = b3.score_of(x, y)
        chance = (1 + int((shuffled >= real - b3.CLOSE).sum())) / (1 + len(orders))
        out[name] = {"S": S, "R": R, "real": real, "shuffled": shuffled, "chance": chance}
    return companies, out


def test3_null(companies, parts) -> None:
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3), sharey=True)
    fig.subplots_adjust(wspace=0.08)
    title(fig, "Test 3 — neither real score comes near the pass zone of 100,000 shuffles",
          "Each grey bar counts shuffled worlds where whole review histories were dealt to the wrong company's sales. "
          "To pass, the real score had to beat 98% of them.")
    for ax, (name, label) in zip(axes, (("tone", "Review tone"), ("stars", "Star rating"))):
        p = parts[name]
        cut = np.quantile(p["shuffled"], 0.98)
        ax.hist(p["shuffled"], bins=80, color="#cfcfcf", lw=0)
        ax.axvspan(cut, max(p["shuffled"].max(), 4.5), color="#dfeefe", lw=0, zorder=0)
        ax.text(cut + 0.1, ax.get_ylim()[1] * 0.95, "pass zone\n(top 2%)", color=BLUE, fontsize=8.5, va="top")
        ax.axvline(p["real"], color=BLUE, lw=2.2)
        ax.text(p["real"] + 0.12, ax.get_ylim()[1] * 0.62, f"real score\n{p['real']:+.2f}\n{pct(p['chance'])} chance\nof luck".replace("-", "−"),
                color=INK, fontsize=9, va="top", fontweight="bold")
        ax.set_title(label, fontsize=11)
        ax.set_xlabel("score (sum of within-quarter rank correlations, scaled)")
        ax.set_yticks([])
        ax.spines["left"].set_visible(False)
    save(fig, "06_test3_null.png")


def test3_companies(companies, parts) -> None:
    res = defaultdict(lambda: {"tone": ([], []), "stars": ([], [])})
    for r in rows(DATA / "phase10_results.csv"):
        if not r["pickup_in_growth"]:
            continue
        for name in ("tone", "stars"):
            v = r[f"{name}_signal"]
            if v:
                res[r["company"]][name][0].append(float(v))
                res[r["company"]][name][1].append(float(r["pickup_in_growth"]))
    table = []
    for c in companies:
        t, s = res[c]["tone"], res[c]["stars"]
        table.append((c, len(t[0]), b3.spearman(*t), b3.spearman(*s)))
    table.sort(key=lambda z: z[2])
    logi = None
    for line in open(ROOT / "docs" / "phase10_results.md", encoding="utf-8"):
        if line.startswith("| Logitech"):
            cells = [x.strip() for x in line.strip("|\n").split("|")]
            logi = ("Logitech (not counted)", int(cells[1]), float(cells[2]), float(cells[3]))
    rows_ = table + ([None, logi] if logi else [])
    fig, ax = plt.subplots(figsize=(10.5, 6.6))
    title(fig, "Company by company, the links scatter around zero the way chance does",
          "Rank correlation between each company's review signal and its sales pick-up, quarter by quarter. "
          "Grey band: 95% of what pure luck gives with that many quarters.\nOnly Turtle Beach's stars and Logitech (not counted) fall just outside, all on the negative side. Roku's and Arlo's two dots coincide.")
    for i, r in enumerate(rows_):
        if r is None:
            continue
        y = len(rows_) - 1 - i
        band = 1.96 / math.sqrt(r[1] - 1)
        ax.add_patch(plt.Rectangle((-band, y - 0.3), 2 * band, 0.6, color="#ececec", lw=0))
        ax.plot([r[2], r[3]], [y, y], color=AXIS, lw=1)
        ax.scatter([r[2]], [y], s=60, color=BLUE, edgecolor="white", lw=1.5, zorder=3)
        ax.scatter([r[3]], [y], s=60, color=ORANGE, edgecolor="white", lw=1.5, zorder=3, marker="D")
    ax.axvline(0, color=AXIS, lw=1)
    ax.set_yticks([len(rows_) - 1 - i for i, r in enumerate(rows_) if r])
    ax.set_yticklabels([f"{r[0]}  ({r[1]} q)" for r in rows_ if r], color=INK)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlim(-0.75, 0.75)
    ax.set_xlabel("correlation between review signal and pick-up in sales growth")
    top = len(rows_) - 1
    ax.scatter([0.47], [top + 0.9], s=60, color=BLUE, edgecolor="white", lw=1.5, clip_on=False)
    ax.text(0.5, top + 0.9, "review tone", va="center", fontsize=9.5, color=INK)
    ax.scatter([0.47], [top + 0.4], s=60, color=ORANGE, edgecolor="white", lw=1.5, marker="D", clip_on=False)
    ax.text(0.5, top + 0.4, "star rating", va="center", fontsize=9.5, color=INK)
    ax.set_ylim(-0.6, top + 1.2)
    save(fig, "07_test3_companies.png")


def test3_cloud(companies, parts) -> None:
    S, R = parts["tone"]["S"], parts["tone"]["R"]
    xs, ys = [], []
    for t in range(S.shape[1]):
        k = ~np.isnan(S[:, t]) & ~np.isnan(R[:, t])
        n = int(k.sum())
        if n < 2:
            continue
        xs += list((b3.average_ranks(S[k, t]) - 1) / (n - 1))
        ys += list((b3.average_ranks(R[k, t]) - 1) / (n - 1))
    xs, ys = np.array(xs), np.array(ys)
    fig, ax = plt.subplots(figsize=(7.2, 6.4))
    title(fig, "Better reviews than usual, better sales? A shapeless cloud",
          f"Each dot is one company in one quarter ({len(xs)}), placed by its rank among that\nquarter's companies. "
          "Line: average sales rank within each fifth of review rank.")
    jitter = np.random.default_rng(1).uniform(-0.012, 0.012, (2, len(xs)))
    ax.scatter(xs + jitter[0], ys + jitter[1], s=16, color=BLUE, alpha=0.35, lw=0)
    edges = np.linspace(0, 1, 6)
    mids, means = [], []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (xs >= lo) & (xs <= hi if hi == 1 else xs < hi)
        mids.append((lo + hi) / 2)
        means.append(ys[m].mean())
    ax.plot(mids, means, color=INK, lw=2, marker="o", ms=7, mec="white", mew=1.5)
    ax.axhline(0.5, color=AXIS, lw=1, ls=(0, (4, 3)))
    ax.set_xlabel("review-tone rank in the quarter (0 = worst, 1 = best)")
    ax.set_ylabel("sales pick-up rank in the quarter")
    ax.set_xlim(-0.04, 1.04)
    ax.set_ylim(-0.04, 1.04)
    ax.text(1.02, 0.06, "average within-quarter\ncorrelation +0.009", ha="right", fontsize=9.5, color=INK,
            fontweight="bold", bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 2})
    save(fig, "08_test3_rank_cloud.png")


# ---------- 6. explorations ----------

def explorations() -> None:
    e3, ep = rows(DATA / "exploration3.csv"), rows(DATA / "exploration_prices.csv")
    readings = ["vs previous 4 (the test's signal)", "change on last quarter", "change on a year earlier",
                "two quarters in a row (+1 up, -1 down, 0 mixed)", "last 2 quarters vs 4 before"]
    short = {"vs previous 4 (the test's signal)": "vs previous 4 quarters", "change on last quarter": "vs last quarter",
             "change on a year earlier": "vs a year earlier", "two quarters in a row (+1 up, -1 down, 0 mixed)":
             "2 quarters in a row", "last 2 quarters vs 4 before": "last 2 vs 4 before"}
    panels = [("Sales: pick-up in growth", e3, "pick-up in growth", [-1, 0, 1, 2, 3, 4]),
              ("Sales: growth on a year earlier", e3, "growth on a year earlier", [-1, 0, 1, 2, 3, 4]),
              ("Share return vs home market", ep, "share return vs home market", [-1, 0, 1, 2])]
    fig, axes = plt.subplots(1, 3, figsize=(15, 6.2), gridspec_kw={"width_ratios": [6, 6, 4], "wspace": 0.06})
    title(fig, "200 more ways to look — none survives the correction for trying so many versions",
          "Correlation for every reading of the reviews (rows) and delay (columns: +1 = reviews one quarter before). "
          "Blue = better reviews with better results; red = the reverse.\nShare prices: the 40 market-relative versions shown; the 40 raw-return versions are in docs/exploration_prices.md.")
    norm = TwoSlopeNorm(vmin=-0.25, vcenter=0, vmax=0.25)
    for k, (name, data, target, lags) in enumerate(panels):
        ax = axes[k]
        grid = np.full((10, len(lags)), np.nan)
        labels = []
        for i, (measure, reading) in enumerate([(m, r) for m in ("tone", "stars") for r in readings]):
            labels.append(f"{'Tone' if measure == 'tone' else 'Stars'} · {short[reading]}")
            for j, lag in enumerate(lags):
                for r in data:
                    if r["measure"] == measure and r["signal"] == reading and r["target"] == target and int(r["lag"]) == lag:
                        grid[i, j] = float(r["mean_correlation"])
        ax.imshow(-grid, cmap=DIV, norm=norm, aspect="auto")
        for i in range(grid.shape[0]):
            for j in range(grid.shape[1]):
                v = grid[i, j]
                ax.text(j, i, f"{v:+.2f}".replace("+0.00", "0.00").replace("-0.00", "0.00"), ha="center", va="center",
                        fontsize=8.5, color="white" if abs(v) > 0.17 else INK)
        ax.axhline(4.5, color="white", lw=3)
        ax.set_xticks(range(len(lags)))
        ax.set_xticklabels([f"{l:+d}" for l in lags])
        ax.set_xlabel("delay (quarters)")
        ax.set_title(name, fontsize=11)
        ax.tick_params(length=0)
        for side in ax.spines.values():
            side.set_visible(False)
        if k == 0:
            ax.set_yticks(range(10))
            ax.set_yticklabels(labels, color=INK)
        else:
            ax.set_yticks([])
    fig.text(0.012, 0.02, "Best corrected chance of luck: 6.8% for sales (120 versions), 79% for share prices (80 versions). "
             "Below 5% would have earned a fresh test.", fontsize=9.5, color=INK2)
    save(fig, "09_explorations.png")


# ---------- 7. the cost ----------

def spend() -> None:
    times, cum, total = [], [], 0.0
    for r in rows(DATA / "ledger.csv"):
        total += float(r["cost_usd"])
        times.append(datetime.strptime(r["time_utc"], "%Y-%m-%dT%H:%M:%SZ"))
        cum.append(total)
    fig, ax = plt.subplots(figsize=(10.5, 4.2))
    title(fig, f"{len(times):,} model calls for ${total:.2f}",
          "Cumulative spend on the review-scoring model, against the project's hard $10 cap.")
    ax.plot(times, cum, color=BLUE, lw=2)
    ax.fill_between(times, cum, color=BLUE, alpha=0.08, lw=0)
    ax.axhline(10, color=INK2, lw=1, ls=(0, (4, 3)))
    ax.text(times[0], 10.15, "project cap $10.00", fontsize=8.5, color=INK2, va="bottom")
    ax.set_ylim(0, 11)
    ax.set_ylabel("US dollars")
    ax.grid(axis="y")
    ax.set_axisbelow(True)
    ax.annotate("Logitech: 72,000 reviews", xy=(times[len(times) // 5], cum[len(times) // 5]), xytext=(0.12, 0.62),
                textcoords="axes fraction", fontsize=9, color=INK, arrowprops={"arrowstyle": "-", "color": AXIS})
    ax.annotate("12 companies: 99,000 reviews", xy=(times[-1], cum[-1]), xytext=(0.50, 0.78),
                textcoords="axes fraction", fontsize=9, color=INK, arrowprops={"arrowstyle": "-", "color": AXIS})
    import matplotlib.dates as mdates
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=4))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d %b"))
    save(fig, "10_spend.png")


def run() -> int:
    scoreboard()
    coverage()
    tone_by_stars()
    logitech()
    scorecard()
    companies, parts = test3_parts()
    print(f"check: tone chance {parts['tone']['chance']:.4f} (report 0.422), stars {parts['stars']['chance']:.4f} (report 0.886)")
    test3_null(companies, parts)
    test3_companies(companies, parts)
    test3_cloud(companies, parts)
    explorations()
    spend()
    return 0


if __name__ == "__main__":
    sys.exit(run())
