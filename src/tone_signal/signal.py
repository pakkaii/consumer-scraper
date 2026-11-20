"""Phase 6: the quarterly tone signal and its charts.

  uv run python -m tone_signal.signal

For each fiscal quarter in the sample plan this works out the mean tone, the
review counts and the share of each reason tag, then the signal:

    signal = this quarter's mean tone - the mean of the previous four quarters' means

Only Jev's scores for the current model and rubric version are used, one per
review. Reviews that are only about the seller or delivery are counted but left
out of the tone mean and the tag shares. Every other review counts equally
(owner's decision, ASSUMPTIONS.md A2f).

Because each quarter's mean comes from a sample of reviews, it has a sampling
error. The "standard error" columns say how far the mean would typically move
if a different random sample of the same size had been drawn.

Writes data/signal.csv, docs/phase6_signal.md and three PNG charts in charts/.
No review text is written anywhere.
"""

from __future__ import annotations

import csv
import math
import statistics
import sys
from collections import Counter
from datetime import date
from pathlib import Path

from tone_signal import rubric
from tone_signal.compare import read_jev
from tone_signal.fiscal import FiscalCalendar
from tone_signal.sample import PLAN_PATH
from tone_signal.score import REVIEWS_PATH, SCORES_PATH, iter_reviews
from tone_signal.settings import ROOT, SetupError, load_config

SIGNAL_PATH = ROOT / "data" / "signal.csv"
COUNTS_PATH = ROOT / "data" / "review_counts_by_quarter.csv"
REPORT_PATH = ROOT / "docs" / "phase6_signal.md"
CHART_DIR = ROOT / "charts"
TAGS = [tag for tag, _ in rubric.REASON_TAGS]
# Titles Amazon filled in when a reviewer left the title blank (mid-2014 to late 2018).
AUTO_TITLES = {"Five Stars", "Four Stars", "Three Stars", "Two Stars", "One Star"}

# Colours from the reference palette (dataviz skill, references/palette.md), light mode.
INK, INK_2, MUTED = "#0b0b0b", "#52514e", "#898781"
GRID, AXIS, SURFACE = "#e1e0d9", "#c3c2b7", "#fcfcfb"
BLUE, RED, NEUTRAL = "#2a78d6", "#e34948", "#f0efec"
BLUE_LIGHT = "#cde2fb"


def tag_field(tag: str) -> str:
    return "share_" + tag.replace(" or ", "_or_").replace(" ", "_")


def quarter_rows(scores: dict[str, dict], plan_quarters: dict[str, str], labels: list[str],
                 dataset_counts: dict[str, int], sparse_threshold: int,
                 extras: dict[str, tuple[float, bool]] | None = None) -> list[dict]:
    """One row per quarter label, in order. Scores outside the plan are ignored.

    extras maps a review key to (star rating, title was filled in by Amazon). They are not
    part of the signal; they are there to compare with it.
    """
    extras = extras or {}
    by_quarter: dict[str, list[dict]] = {label: [] for label in labels}
    for key, row in scores.items():
        quarter = plan_quarters.get(key)
        if quarter in by_quarter:
            by_quarter[quarter].append(row)
    rows = []
    for label in labels:
        scored = by_quarter[label]
        kept = [row for row in scored if row["seller_or_shipping_only"] != "true"]
        tones = [float(row["tone"]) for row in kept]
        tags = Counter(row["reason"] for row in kept)
        out = {
            "fiscal_quarter": label,
            "reviews_in_dataset": dataset_counts.get(label, 0),
            "reviews_scored": len(scored),
            "seller_or_shipping_only": len(scored) - len(kept),
            "reviews_in_mean": len(kept),
            "mean_tone": statistics.mean(tones) if tones else None,
            "mean_tone_se": statistics.stdev(tones) / math.sqrt(len(tones)) if len(tones) > 1 else None,
            "sparse": len(scored) < sparse_threshold,
        }
        known = [extras[row["review_key"]] for row in kept if row["review_key"] in extras]
        out["mean_rating"] = statistics.mean(rating for rating, _ in known) if known else None
        out["auto_title_share"] = sum(auto for _, auto in known) / len(known) if known else None
        for tag in TAGS:
            out[tag_field(tag)] = tags[tag] / len(kept) if kept else None
        rows.append(out)
    return rows


def add_signal(rows: list[dict], baseline_quarters: int) -> None:
    """Adds baseline, signal and signal_se. A quarter needs a mean for itself and for each
    of the previous baseline_quarters quarters; otherwise its signal stays empty."""
    for index, row in enumerate(rows):
        row["baseline"] = row["signal"] = row["signal_se"] = None
        previous = rows[index - baseline_quarters:index] if index >= baseline_quarters else []
        if row["mean_tone"] is None or len(previous) < baseline_quarters or any(p["mean_tone"] is None for p in previous):
            continue
        row["baseline"] = statistics.mean(p["mean_tone"] for p in previous)
        row["signal"] = row["mean_tone"] - row["baseline"]
        # The samples in different quarters are independent, so their variances add.
        variance = row["mean_tone_se"] ** 2 + sum(p["mean_tone_se"] ** 2 for p in previous) / baseline_quarters ** 2
        row["signal_se"] = math.sqrt(variance)


TRANSITION_QUARTERS = ("FY2015Q1", "FY2015Q2", "FY2015Q3", "FY2018Q4", "FY2019Q1", "FY2019Q2", "FY2019Q3", "FY2019Q4")


def short_label(label: str) -> str:
    return f"FY{label[4:6]} Q{label[-1]}"


def _fmt(value, places: int = 4) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, float):
        return f"{value:.{places}f}"
    return str(value)


def write_csv(rows: list[dict], path: Path = SIGNAL_PATH) -> None:
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({field: _fmt(row[field]) for field in fields})


# ---------------------------------------------------------------- charts

def _style(ax, plt) -> None:
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(AXIS)
    ax.tick_params(colors=MUTED, labelcolor=INK_2, labelsize=9, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def _quarter_axis(ax, labels: list[str]) -> None:
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels([f"FY{label[4:6]}" if label.endswith("Q1") else "" for label in labels])
    ax.set_xlim(-0.7, len(labels) - 0.3)


def _holdout(ax, start: int, end: int, top: float, text: str) -> None:
    ax.axvspan(start - 0.5, end + 0.5, color=NEUTRAL, zorder=0, linewidth=0)
    ax.text((start + end) / 2, top, text, ha="center", va="top", fontsize=8.5, color=INK_2)


def draw_charts(rows: list[dict], all_counts: list[dict], holdout: int, dataset_end: date,
                scrape_start: date, scrape_start_quarter: str) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "figure.facecolor": SURFACE,
                         "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlecolor": INK,
                         "axes.titlelocation": "left", "axes.labelcolor": INK_2, "axes.labelsize": 9})
    CHART_DIR.mkdir(exist_ok=True)
    labels = [row["fiscal_quarter"] for row in rows]
    hold_start = len(labels) - holdout
    written = []
    note = (f"Jev scores, rubric {rubric.RUBRIC_VERSION}; 2,000 sampled reviews a quarter, seller-or-delivery reviews left out. "
            f"Dataset ends {dataset_end:%d %b %Y}; no scraped reviews yet.")

    # 1. Mean tone and the signal: two panels, each on its own scale (no second y-axis).
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(10, 6.6), sharex=True, gridspec_kw={"height_ratios": [1, 1.15], "hspace": 0.28})
    x = list(range(len(labels)))
    means = [row["mean_tone"] for row in rows]
    ses = [row["mean_tone_se"] for row in rows]
    for ax in (top, bottom):
        _style(ax, plt)
    span = max(means) - min(means)
    top.set_ylim(min(means) - span * 0.35, max(means) + span * 0.55)
    _holdout(top, hold_start, len(labels) - 1, top.get_ylim()[1] - span * 0.04, "Held out for the Phase 7 test")
    top.fill_between(x, [m - 2 * s for m, s in zip(means, ses)], [m + 2 * s for m, s in zip(means, ses)],
                     color=BLUE_LIGHT, linewidth=0, zorder=1)
    top.plot(x, means, color=BLUE, linewidth=2, zorder=3)
    top.set_title("Mean review tone by fiscal quarter", pad=20)
    top.text(0, 1.03, "Shaded band: plus or minus two standard errors (the sampling error).", transform=top.transAxes,
             fontsize=8.5, color=INK_2, va="bottom")
    top.set_ylabel("Tone (-5 to +5)")

    signal = [row["signal"] for row in rows]
    bars_x = [i for i, s in enumerate(signal) if s is not None]
    bars = [signal[i] for i in bars_x]
    errs = [2 * rows[i]["signal_se"] for i in bars_x]
    limit = max(abs(b) + e for b, e in zip(bars, errs)) * 1.15
    bottom.set_ylim(-limit, limit * 1.18)
    _holdout(bottom, hold_start, len(labels) - 1, limit * 1.14, "")
    bottom.bar(bars_x, bars, width=0.72, color=[BLUE if b >= 0 else RED for b in bars], zorder=3, linewidth=0)
    bottom.errorbar(bars_x, bars, yerr=errs, fmt="none", ecolor=INK_2, elinewidth=1, capsize=0, zorder=4)
    bottom.axhline(0, color=AXIS, linewidth=1, zorder=2)
    first = bars_x[0]
    bottom.text((first - 1) / 2, 0.04 * limit, "No signal:\nneeds four\nearlier quarters", fontsize=8, color=INK_2,
                ha="center", va="bottom")
    bottom.set_title("Signal: quarter's mean tone minus the mean of the previous four", pad=20)
    bottom.text(0, 1.03, "Blue: happier than the year before; red: less happy. Thin lines: plus or minus two standard errors.",
                transform=bottom.transAxes, fontsize=8.5, color=INK_2, va="bottom")
    bottom.set_ylabel("Tone points")
    _quarter_axis(bottom, labels)
    fig.text(0.125, 0.04, note, fontsize=7.5, color=MUTED)
    path = CHART_DIR / "signal.png"
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    written.append(path)

    # 2. Review counts: every quarter with dataset reviews, and how many were scored.
    shown = [row for row in all_counts if row["reviews"] > 0]
    labels_2 = [row["fiscal_quarter"] for row in shown]
    scored = {row["fiscal_quarter"]: row["reviews_scored"] for row in rows}
    fig, ax = plt.subplots(figsize=(10, 4.6))
    _style(ax, plt)
    x2 = list(range(len(labels_2)))
    totals = [row["reviews"] for row in shown]
    ax.bar(x2, totals, width=0.72, color=BLUE_LIGHT, zorder=2, linewidth=0, label="Reviews in the dataset")
    ax.bar(x2, [scored.get(label, 0) for label in labels_2], width=0.72, color=BLUE, zorder=3, linewidth=0, label="Scored")
    ax.axhline(100, color=RED, linewidth=1, linestyle=(0, (4, 3)), zorder=4, label="Sparse below 100 scored")
    # The scraper would cover reviews from scrape_start on, overlapping the dataset's last months.
    start_index = labels_2.index(scrape_start_quarter) if scrape_start_quarter in labels_2 else len(labels_2)
    ax.axvline(start_index - 0.5, color=INK_2, linewidth=1, linestyle=(0, (2, 2)), zorder=4)
    ax.text(start_index - 0.7, max(totals) * 1.0,
            f"Scraped reviews would start\n{scrape_start.day} {scrape_start:%b %Y} (Phase 3, on hold).\nThe dataset ends {dataset_end.day} {dataset_end:%b %Y}.",
            fontsize=8, color=INK_2, ha="right", va="top")
    ax.set_ylabel("Reviews")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
    _quarter_axis(ax, labels_2)
    ax.set_ylim(0, max(totals) * 1.08)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=3, frameon=False, fontsize=8.5, labelcolor=INK_2)
    ax.set_title("Reviews per fiscal quarter", pad=26)
    fig.text(0.125, -0.02, "FY24 Q1 and Q2 are not scored: Q2 is cut short by the dataset end and both are outside the sample plan.",
             fontsize=7.5, color=MUTED)
    path = CHART_DIR / "review_counts.png"
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    written.append(path)

    # 3. Reason-tag shares: one small panel per tag, each on its own scale.
    fig, axes = plt.subplots(2, 4, figsize=(12, 5.4), sharex=True)
    for ax, tag in zip(axes.flat, TAGS):
        _style(ax, plt)
        shares = [row[tag_field(tag)] * 100 for row in rows]
        ax.axvspan(hold_start - 0.5, len(labels) - 0.5, color=NEUTRAL, zorder=0, linewidth=0)
        ax.plot(x, shares, color=BLUE, linewidth=2, zorder=3)
        ax.set_title(tag, fontsize=10)
        ax.set_ylim(0, max(shares) * 1.25)
        places = 1 if max(shares) < 3 else 0
        ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _, places=places: f"{v:.{places}f}%"))
        ax.set_xticks([i for i, label in enumerate(labels) if label.endswith("Q1") and int(label[4:6]) % 2 == 0])
        ax.set_xticklabels([f"FY{labels[i][4:6]}" for i in ax.get_xticks()])
        ax.set_xlim(-0.7, len(labels) - 0.3)
    fig.suptitle("Share of reviews by main reason, per fiscal quarter", x=0.065, ha="left", fontsize=11, fontweight="semibold", color=INK)
    fig.text(0.065, 0.005, "Each panel has its own scale. Grey: quarters held out for the Phase 7 test. "
             "Shares are of reviews in the tone mean (seller-or-delivery reviews left out). The FY15 Q2 step in 'other' and "
             "'performance' comes from Amazon's automatic \"Five Stars\" titles (mid-2014 to late 2018).", fontsize=7.5, color=MUTED)
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    path = CHART_DIR / "reason_shares.png"
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    written.append(path)
    return written


# ---------------------------------------------------------------- report

def write_report(rows: list[dict], holdout: int, config: dict, model: str) -> None:
    with_signal = [row for row in rows if row["signal"] is not None]
    signals = [row["signal"] for row in with_signal]
    clear = [row for row in with_signal if abs(row["signal"]) > 2 * row["signal_se"]]
    hold = rows[-holdout:]
    lines = [
        "# Phase 6: the quarterly tone signal", "",
        f"Model `{model}`, rubric `{rubric.RUBRIC_VERSION}`. Written by `uv run python -m tone_signal.signal`; "
        "the numbers are also in `data/signal.csv`.", "",
        "**Signal** = the quarter's mean tone minus the mean of the previous four quarters' mean tones. "
        "Tone runs from -5 to +5. Seller-or-delivery reviews are left out of the means and the tag shares.", "",
        f"- Quarters: {len(rows)} ({rows[0]['fiscal_quarter']} to {rows[-1]['fiscal_quarter']}); "
        f"{len(with_signal)} have a signal (the first {len(rows) - len(with_signal)} have no four earlier quarters).",
        f"- Sparse quarters (fewer than {config['signal']['sparse_quarter_threshold']} scored reviews): "
        f"{sum(row['sparse'] for row in rows)}.",
        f"- Mean tone ranges from {min(row['mean_tone'] for row in rows):+.2f} to {max(row['mean_tone'] for row in rows):+.2f}.",
        f"- The signal ranges from {min(signals):+.2f} to {max(signals):+.2f}, with a standard deviation of {statistics.stdev(signals):.2f}.",
        f"- Typical sampling error of the signal: {statistics.median(row['signal_se'] for row in with_signal):.2f} "
        f"(one standard error). {len(clear)} of the {len(with_signal)} signals are more than two standard errors from zero, "
        "so the rest could be sampling noise.",
        f"- The last {holdout} quarters ({hold[0]['fiscal_quarter']} to {hold[-1]['fiscal_quarter']}) are held out for the Phase 7 test. "
        "Their signals are computed here, but no financial results have been loaded for any quarter.", "",
        "## Amazon's automatic titles change the mix of reviews", "",
        "From mid-2014 to late 2018 Amazon gave a review the title \"Five Stars\" (or Four, Three...) when the reviewer left it blank. "
        "Those reviews are short and happier than the rest. Share of each quarter's reviews with such a title:", "",
        "| Quarter | Auto-titled share | Mean star rating | Mean tone |", "|---|---|---|---|",
        *[f"| {row['fiscal_quarter']} | {row['auto_title_share'] * 100:.0f}% | {row['mean_rating']:.2f} | {row['mean_tone']:+.2f} |"
          for row in rows if row["fiscal_quarter"] in TRANSITION_QUARTERS],
        "", "Between FY2015Q2 and FY2019Q1 the share stays at about 25% to 30%; from FY2019Q4 on it is zero or close to it. "
        "So the mix of reviews changes twice, without any change in how customers feel. "
        "The start (FY2015Q2) falls inside the baseline of only the first signal, FY2016Q1. "
        "The stop (FY2019Q2 to FY2019Q3) can move the signals from about FY2019Q2 to FY2020Q2, inside the period used to build the Phase 7 rule. "
        "The held-out quarters (FY2022 and FY2023) all come after it.",
        "The change shows most in the reason tags: auto-titled reviews rarely give a reason, so the \"other\" share jumps "
        f"from {rows[0][tag_field('other')] * 100:.0f}% in FY2015Q1 to {rows[1][tag_field('other')] * 100:.0f}% in FY2015Q2 "
        f"and \"performance\" falls from {rows[0][tag_field('performance')] * 100:.0f}% to {rows[1][tag_field('performance')] * 100:.0f}%. "
        "A rule built on tag shares would need to allow for that.",
        "`data/signal.csv` also carries each quarter's mean star rating and auto-titled share. The star rating does not "
        "depend on the title, so it is a check on whether a tone move is real.", "",
        "## Charts", "",
        "- `charts/signal.png`: mean tone and the signal.",
        "- `charts/review_counts.png`: reviews per quarter in the dataset and how many were scored, with the dataset end marked. "
        "No scraped reviews exist yet (Phase 3 is on hold), so there is no switch from dataset to scraper to show; "
        "the chart marks where it would be.",
        "- `charts/reason_shares.png`: the share of each reason tag over time.", "",
        "## By quarter", "",
        "| Quarter | In dataset | Scored | Seller only | Mean tone | Std. error | Signal | Signal std. error | Defect | Durability | Quality decline | Price |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        signal = f"{row['signal']:+.2f}" if row["signal"] is not None else ""
        signal_se = f"{row['signal_se']:.2f}" if row["signal_se"] is not None else ""
        held = " (held out)" if row in hold else ""
        lines.append(
            f"| {row['fiscal_quarter']}{held} | {row['reviews_in_dataset']:,} | {row['reviews_scored']:,} | {row['seller_or_shipping_only']} | "
            f"{row['mean_tone']:+.2f} | {row['mean_tone_se']:.2f} | {signal} | {signal_se} | "
            + " | ".join(f"{row[tag_field(tag)] * 100:.1f}%" for tag in ("defect", "durability", "quality decline", "price")) + " |")
    lines += ["", "All eight tag shares are in `data/signal.csv`.", ""]
    REPORT_PATH.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    try:
        config = load_config()
        model, version = config["jev"]["model"], rubric.RUBRIC_VERSION
        for path in (SCORES_PATH, PLAN_PATH, COUNTS_PATH, REVIEWS_PATH):
            if not path.exists():
                raise SetupError(f"data/{path.name} is missing.")
        scores = read_jev(model, version)
        if not scores:
            raise SetupError("data/scores.csv has no rows for the current model and rubric version.")
        with PLAN_PATH.open(encoding="utf-8", newline="") as handle:
            plan_quarters = {row["review_key"]: row["fiscal_quarter"] for row in csv.DictReader(handle)}
        with COUNTS_PATH.open(encoding="utf-8", newline="") as handle:
            all_counts = [{"fiscal_quarter": row["fiscal_quarter"], "reviews": int(row["reviews"])} for row in csv.DictReader(handle)]
        calendar = FiscalCalendar(config["fiscal_calendar"]["quarter_ends"])
        sample = config["sample"]
        first, last = calendar.labels.index(sample["first_quarter"]), calendar.labels.index(sample["last_quarter"])
        labels = calendar.labels[first:last + 1]
        missing = len(set(plan_quarters) - set(scores))
        if missing:
            raise SetupError(f"{missing:,} reviews in the sample plan are not scored yet. Finish the scoring run first.")
    except SetupError as problem:
        print(f"STOP: {problem}")
        return 2

    dataset_counts = {row["fiscal_quarter"]: row["reviews"] for row in all_counts}
    extras = {review["review_key"]: (float(review["rating"]), review["title"].strip() in AUTO_TITLES)
              for review in iter_reviews() if review["review_key"] in plan_quarters}
    rows = quarter_rows(scores, plan_quarters, labels, dataset_counts, config["signal"]["sparse_quarter_threshold"], extras)
    add_signal(rows, config["signal"]["baseline_quarters"])
    write_csv(rows)
    holdout = config["financials"]["holdout_quarters"]
    dataset_end = date.fromisoformat(config["date_range"]["dataset_end"])
    scrape_start = date.fromisoformat(config["date_range"]["scrape_start"])
    written = draw_charts(rows, all_counts, holdout, dataset_end, scrape_start, calendar.quarter_of(scrape_start))
    write_report(rows, holdout, config, model)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print(REPORT_PATH.read_text(encoding="utf-8").split("## Charts")[0])
    print("wrote", SIGNAL_PATH.name, REPORT_PATH.name, *[path.name for path in written])
    return 0


if __name__ == "__main__":
    sys.exit(main())
