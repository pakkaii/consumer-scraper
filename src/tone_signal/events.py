"""Phase 7, unscored: guidance changes and share-price moves at each earnings release.

  uv run python -m tone_signal.events

Reads data/financials/releases.csv, data/financials/guidance.csv (both read from Logitech's
earnings releases in Quartr) and the Yahoo Finance price files in data/prices/. Writes
data/release_events.csv and two charts. The rules (rules.md, "Unscored charts drawn beside
the signal") were fixed before the held-out results were loaded. Nothing here is scored.
"""

from __future__ import annotations

import csv
import json
import sys
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from tone_signal.backtest import QUARTER, RULES_PATH, documented_rule, shift
from tone_signal.settings import ROOT, SetupError

RELEASES_PATH = ROOT / "data" / "financials" / "releases.csv"
GUIDANCE_PATH = ROOT / "data" / "financials" / "guidance.csv"
PRICE_DIR = ROOT / "data" / "prices"
SIGNAL_PATH = ROOT / "data" / "signal.csv"
RESULTS_CSV = ROOT / "data" / "backtest_results.csv"
TRAINING_CSV = ROOT / "data" / "backtest_training.csv"
EVENTS_CSV = ROOT / "data" / "release_events.csv"
CHART_DIR = ROOT / "charts"
NEW_YORK = ZoneInfo("America/New_York")
OPEN, CLOSE, EARLY_CLOSE = time(9, 30), time(16, 0), time(13, 0)
# Scheduled 1 p.m. closes on US exchanges, July 2017 to June 2023.
EARLY_CLOSE_DAYS = {date(2017, 7, 3), date(2017, 11, 24), date(2018, 7, 3), date(2018, 11, 23), date(2018, 12, 24),
                    date(2019, 7, 3), date(2019, 11, 29), date(2019, 12, 24), date(2020, 11, 27), date(2020, 12, 24),
                    date(2021, 11, 26), date(2022, 11, 25), date(2023, 7, 3)}
# Wording ranked in order (rules.md: "high single digits" is above "mid single digits").
WORDING_RANK = {"low single digits": 1, "low-to-mid single digits": 1.5, "mid single digits": 2,
                "mid-to-high single digits": 2.5, "high single digits": 3, "low double digits": 4,
                "low-to-mid double digits": 4.5, "mid double digits": 5, "mid-to-high double digits": 5.5,
                "high double digits": 6}
# rules.md order of preference for the measure compared.
MEASURES = [("constant-currency sales growth", {"cc_sales_growth"}),
            ("US-dollar sales growth", {"usd_sales_growth"}),
            ("US-dollar sales", {"usd_sales"}),
            ("non-GAAP operating income", {"nongaap_operating_income"})]
NEW, HELD, RAISED, LOWERED, NONE, NOT_COMPARABLE = "new", "held", "raised", "lowered", "none", "not comparable"


# ---------- prices ----------

def read_prices(path: Path, adjusted: bool) -> dict[date, float]:
    """Daily closes from a Yahoo Finance chart file, keyed by New York trading date."""
    result = json.loads(path.read_text(encoding="utf-8"))["chart"]["result"][0]
    zone = ZoneInfo(result["meta"]["exchangeTimezoneName"])
    closes = (result["indicators"]["adjclose"][0]["adjclose"] if adjusted
              else result["indicators"]["quote"][0]["close"])
    out = {}
    for stamp, value in zip(result["timestamp"], closes):
        if value is None:
            raise SetupError(f"{path.name}: no close on {datetime.fromtimestamp(stamp, zone).date()}")
        out[datetime.fromtimestamp(stamp, zone).date()] = float(value)
    return out


def news_time(release: dict) -> tuple[datetime, str]:
    """(time of the news in New York, which source gave it). rules.md: the release's own time,
    otherwise Quartr's event time, which rules.md takes to be the start of the call. If Quartr's time
    is later than the call time printed in the release, it cannot be the call start, so the printed
    call time is used instead (ASSUMPTIONS.md A21)."""
    if release["release_time_et"]:
        hour, minute = map(int, release["release_time_et"].split(":"))
        moment = datetime.combine(date.fromisoformat(release["us_date"]), time(hour, minute), NEW_YORK)
        return moment, "release"
    stamp = datetime.fromisoformat(release["quartr_event_time_utc"].replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    stamp = stamp.astimezone(NEW_YORK)
    if release.get("call_time_et"):
        call = datetime.strptime(release["call_time_et"], "%Y-%m-%d %H:%M").replace(tzinfo=NEW_YORK)
        if stamp > call:
            return call, "call time printed in the release (Quartr's time is after the call)"
    return stamp, "Quartr event time"


def window(moment: datetime, trading_days: list[date]) -> tuple[date, date]:
    """(start close, end close). Before the close: previous trading day's close to that day's close.
    At or after the close: that day's close to the next trading day's close."""
    day = moment.date()
    close = EARLY_CLOSE if day in EARLY_CLOSE_DAYS else CLOSE
    after_close = day in trading_days and moment.timetz().replace(tzinfo=None) >= close
    if after_close:
        start = day
    else:
        before = [d for d in trading_days if d < day]
        if not before:
            raise SetupError(f"no trading day before {day} in the price files")
        start = before[-1]
    later = [d for d in trading_days if d > start]
    if not later:
        raise SetupError(f"no trading day after {start} in the price files")
    return start, later[0]


# ---------- guidance ----------

def _number(text: str) -> Decimal | None:
    return Decimal(text) if text.strip() else None


def outlook_value(row: dict) -> tuple[str, Decimal | float]:
    """('number' or 'wording', value). Ranges count by their middle; "at least X" counts as X."""
    form, low, high = row["form"], _number(row["low"]), _number(row["high"])
    if form == "range":
        return "number", (low + high) / 2
    if form in ("point", "at_least"):
        return "number", low
    if form == "at_most":
        return "number", high
    if form == "wording":
        text = (row["wording"].lower().replace("–", "-").replace("single-digit", "single digits")
                .replace("double-digit", "double digits").replace(" to ", "-to-").strip())
        found = [words for words in WORDING_RANK if words in text]
        found = [w for w in found if not any(w != other and w in other for other in found)]   # keep the longest
        if len(found) != 1:
            raise SetupError(f"guidance wording not ranked unambiguously: {row['wording']!r}")
        if any(word in text for word in ("decline", "decrease", "down", "lower")):
            raise SetupError(f"guidance wording with a decline needs a rule: {row['wording']!r}")
        return "wording", WORDING_RANK[found[0]]
    raise SetupError(f"unknown guidance form {form!r}")


def compare(previous: list[dict], current: list[dict]) -> tuple[str, str, str, str, str]:
    """(change, measure compared, previous value, current value, note) for one fiscal year's outlook.

    rules.md does not say what to do when both releases give the preferred measure but one in
    words and the other in numbers. Then the next measure both give is used, and the note says so
    (decided after the held-out results were loaded; these charts are not scored).
    """
    if not current:
        return NONE, "", "", "", ""
    if not previous:
        return NEW, "", "", "", ""
    skipped = []
    for name, kinds in MEASURES:
        before = [row for row in previous if row["measure"] in kinds]
        now = [row for row in current if row["measure"] in kinds]
        if not (before and now):
            continue
        if {row["measure"] for row in before} != {row["measure"] for row in now}:
            skipped.append(f"{name} given in different forms")
            continue
        (kind_a, a), (kind_b, b) = outlook_value(before[0]), outlook_value(now[0])
        if kind_a != kind_b:
            skipped.append(f"{name} given in words in one release and numbers in the other")
            continue
        change = HELD if a == b else RAISED if b > a else LOWERED
        show = (lambda row, v: f"{row['wording']} (rank {v})") if kind_a == "wording" else (lambda row, v: str(v))
        return change, name, show(before[0], a), show(now[0], b), "; ".join(skipped)
    return NOT_COMPARABLE, "", "", "", "; ".join(skipped)


def guidance_changes(releases: list[dict], guidance: list[dict]) -> dict[str, dict]:
    """release quarter -> {fiscal_year, change, measure, previous, current}.

    A Q1 to Q3 release is compared with the previous release's outlook for the same fiscal year.
    A Q4 release is charted only as "new" (or "none") for the next fiscal year.
    """
    by_release: dict[str, list[dict]] = {}
    for row in guidance:
        by_release.setdefault(row["release_quarter"], []).append(row)
    out = {}
    previous_release = None
    for release in releases:
        quarter = release["release_quarter"]
        match = QUARTER.fullmatch(quarter)
        fiscal_year = f"FY{int(match[1]) + (1 if match[2] == '4' else 0)}"
        current = [] if release["outlook_status"] != "given" else \
            [row for row in by_release.get(quarter, []) if row["fiscal_year"] == fiscal_year]
        if match[2] == "4":
            change = (NEW, "", "", "", "") if current else (NONE, "", "", "", "")
        elif previous_release is None:
            change = (NOT_COMPARABLE, "", "", "", "the previous release is not in the file (Quartr's releases start here)")
        else:
            earlier = [] if previous_release is None or previous_release["outlook_status"] != "given" else \
                [row for row in by_release.get(previous_release["release_quarter"], []) if row["fiscal_year"] == fiscal_year]
            change = compare(earlier, current)
        out[quarter] = dict(zip(("change", "measure", "previous", "current", "note"), change), fiscal_year=fiscal_year)
        previous_release = release
    return out


# ---------- files ----------

def _rows(path: Path) -> list[dict]:
    if not path.exists():
        raise SetupError(f"{path.relative_to(ROOT)} is missing")
    with open(path, newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def build_events() -> list[dict]:
    releases = _rows(RELEASES_PATH)
    quarters = [r["release_quarter"] for r in releases]
    if quarters != sorted(quarters, key=lambda q: shift(q, 0)) or any(
            shift(a, 1) != b for a, b in zip(quarters, quarters[1:])):
        raise SetupError("releases.csv must list consecutive quarters in order")
    logi = read_prices(PRICE_DIR / "LOGI.json", adjusted=True)
    index = read_prices(PRICE_DIR / "GSPC.json", adjusted=False)
    if set(logi) != set(index):
        raise SetupError("the LOGI and S&P 500 price files cover different trading days")
    days = sorted(logi)
    changes = guidance_changes(releases, _rows(GUIDANCE_PATH))
    events = []
    for release in releases:
        moment, source = news_time(release)
        start, end = window(moment, days)
        logi_return = logi[end] / logi[start] - 1
        index_return = index[end] / index[start] - 1
        dated = date.fromisoformat(release["us_date"])
        flags = []
        if dated < start:
            flags.append(f"release dated {dated} (US date), before the window starts")
        if source != "Quartr event time" and source != "release":
            flags.append(f"Quartr's event time ({release['quartr_event_time_utc']}) is after the call, so not used")
        # Cross-check, not used: the window the call time printed in the release would give.
        call_window = ("", "")
        if release.get("call_time_et"):
            call = datetime.strptime(release["call_time_et"], "%Y-%m-%d %H:%M").replace(tzinfo=NEW_YORK)
            call_window = window(call, days)
            if call_window != (start, end):
                flags.append(f"the call time printed in the release ({release['call_time_et']} New York) would give "
                             f"the window {call_window[0]} to {call_window[1]}")
        change = changes[release["release_quarter"]]
        if change["note"]:
            flags.append(f"guidance: {change['note']}")
        events.append({
            "release_quarter": release["release_quarter"], "document_id": release["document_id"],
            "release_date_us": release["us_date"], "news_time_new_york": moment.strftime("%Y-%m-%d %H:%M"),
            "time_source": source, "call_time_new_york": release.get("call_time_et", ""),
            "window_start_close": start.isoformat(), "window_end_close": end.isoformat(),
            "logi_return": logi_return, "sp500_return": index_return, "excess_return": logi_return - index_return,
            "outlook_fiscal_year": change["fiscal_year"], "guidance_change": change["change"],
            "measure_compared": change["measure"], "previous_middle": change["previous"],
            "current_middle": change["current"], "notes": "; ".join(flags),
        })
    return events


def write_events(events: list[dict], path: Path = EVENTS_CSV) -> None:
    with open(path, "w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(events[0]), lineterminator="\n")
        writer.writeheader()
        for row in events:
            writer.writerow({k: (f"{v:.6f}" if isinstance(v, float) else v) for k, v in row.items()})


# ---------- charts ----------

def draw(events: list[dict]) -> list[Path]:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from tone_signal.signal import (AXIS, BLUE, BLUE_LIGHT, GRID, INK, INK_2, MUTED, NEUTRAL, RED, SURFACE,
                                    _quarter_axis, _style)

    plt.rcParams.update({"font.family": ["Segoe UI", "DejaVu Sans"], "figure.facecolor": SURFACE,
                         "axes.titlesize": 11, "axes.titleweight": "bold", "axes.titlecolor": INK,
                         "axes.titlelocation": "left", "axes.labelcolor": INK_2, "axes.labelsize": 9})
    CHART_DIR.mkdir(exist_ok=True)
    signal = [r for r in _rows(SIGNAL_PATH) if r["signal"]]
    labels = [r["fiscal_quarter"] for r in signal]
    x = {q: i for i, q in enumerate(labels)}
    values = [float(r["signal"]) for r in signal]
    errs = [2 * float(r["signal_se"]) for r in signal]
    scored = {r["fiscal_quarter"]: r for r in _rows(TRAINING_CSV) + _rows(RESULTS_CSV)}
    rule = documented_rule(RULES_PATH.read_text(encoding="utf-8"))
    threshold, growth_line = rule["signal_threshold"], rule["growth_threshold"] * 100
    held_rows = _rows(RESULTS_CSV)
    hits = sum(r["hit"] == "True" for r in held_rows)
    hold = [q for q in labels if q >= "FY2022Q1"]
    hold_span = (x[hold[0]] - 0.5, x[hold[-1]] + 0.5)
    written = []

    def signal_panel(ax, title):
        _style(ax, plt)
        ax.axvspan(*hold_span, color=NEUTRAL, zorder=0, linewidth=0)
        ax.bar(range(len(values)), values, width=0.72, linewidth=0, zorder=3,
               color=[BLUE if v > threshold else BLUE_LIGHT for v in values])
        ax.errorbar(range(len(values)), values, yerr=errs, fmt="none", ecolor=INK_2, elinewidth=0.8, zorder=4)
        ax.axhline(threshold, color=INK_2, linewidth=1, linestyle=(0, (4, 3)), zorder=5)
        ax.axhline(0, color=AXIS, linewidth=1, zorder=2)
        ax.text(len(values) - 0.4, threshold, f" rule's line\n {threshold:+.3f}".replace("-", "−"), fontsize=7.5,
                color=INK_2, va="center", ha="left")
        ax.set_title(title, pad=20)
        ax.set_ylabel("Tone points")

    # 1. Signal and year-over-year revenue growth, with the held-out hits and misses.
    fig, (top, bottom) = plt.subplots(2, 1, figsize=(10, 6.8), sharex=True, gridspec_kw={"hspace": 0.32})
    signal_panel(top, "Signal: quarter's mean tone minus the mean of the previous four")
    top.text(0, 1.03, f"Dark bars: above the rule's line (rule says growth above {growth_line:.2f}%). Grey area: the "
             f"{len(held_rows)} held-out quarters. Thin lines: ±2 standard errors.", transform=top.transAxes,
             fontsize=8.5, color=INK_2)
    _style(bottom, plt)
    bottom.axvspan(*hold_span, color=NEUTRAL, zorder=0, linewidth=0)
    growth = [(x[q], float(scored[q]["revenue_growth"]) * 100) for q in labels if q in scored]
    bottom.plot([g[0] for g in growth], [g[1] for g in growth], color=INK_2, linewidth=1.5, zorder=3)
    bottom.axhline(growth_line, color=INK_2, linewidth=1, linestyle=(0, (4, 3)), zorder=2)
    for q in hold:
        row = scored[q]
        hit = row["hit"] == "True"
        bottom.scatter([x[q]], [float(row["revenue_growth"]) * 100], s=46, zorder=5, linewidths=1.5,
                       color=BLUE if hit else SURFACE, edgecolors=BLUE if hit else RED)
        bottom.text(x[q], float(row["revenue_growth"]) * 100 + 7, "hit" if hit else "miss", ha="center",
                    fontsize=7.5, color=INK_2)
    bottom.set_ylabel("Growth on a year earlier (%)")
    bottom.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0f}%"))
    bottom.set_title("Revenue growth on the same quarter a year earlier", pad=20)
    bottom.text(0, 1.03, f"Dashed line: {growth_line:.2f}%, the training median. Held-out quarters: filled dot = hit, "
                f"open dot = miss. Main score: {hits} of {len(held_rows)}.", transform=bottom.transAxes, fontsize=8.5,
                color=INK_2)
    _quarter_axis(bottom, labels)
    fig.text(0.125, 0.03, "Revenue: Logitech's 10-Q and 10-K filings via Quartr. Signal: 2,000 sampled Amazon US reviews a "
             "quarter, scored by Jev.", fontsize=7.5, color=MUTED)
    path = CHART_DIR / "phase7_results.png"
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    written.append(path)

    # 2. Unscored: guidance change and excess share-price move at each release, beside the signal.
    fig, (top, middle, bottom) = plt.subplots(3, 1, figsize=(10, 8.6), sharex=True,
                                              gridspec_kw={"hspace": 0.42, "height_ratios": [1.1, 0.6, 1]})
    signal_panel(top, "Signal: quarter's mean tone minus the mean of the previous four")
    top.text(0, 1.03, "Dark bars: above the rule's line. Grey area: the held-out quarters. Thin lines: ±2 standard errors.",
             transform=top.transAxes, fontsize=8.5, color=INK_2)
    _style(middle, plt)
    middle.axvspan(*hold_span, color=NEUTRAL, zorder=0, linewidth=0)
    marks = {RAISED: ("^", BLUE, BLUE), LOWERED: ("v", RED, RED), HELD: ("o", INK_2, INK_2),
             NEW: ("o", SURFACE, INK_2), NONE: ("x", MUTED, MUTED), NOT_COMPARABLE: ("s", SURFACE, MUTED)}
    for kind, (marker, face, edge) in marks.items():
        pts = [x[e["release_quarter"]] for e in events if e["guidance_change"] == kind and e["release_quarter"] in x]
        if pts:
            style = {"color": edge} if marker == "x" else {"color": face, "edgecolors": edge}
            middle.scatter(pts, [0] * len(pts), marker=marker, s=60, linewidths=1.3, zorder=4, label=kind, **style)
    middle.set_yticks([])
    middle.yaxis.grid(False)
    middle.set_ylim(-1, 1)
    middle.legend(loc="lower left", bbox_to_anchor=(0, 1.0), ncol=6, frameon=False, fontsize=8, labelcolor=INK_2)
    middle.set_title("Fiscal-year outlook at each earnings release, against the previous release", pad=26)
    middle.text(0.005, 0.06, "A Q4 release is always shown as \"new\" (the next year's outlook), even when it changes an "
                "outlook given earlier:\nFY21 Q4 raised and FY22 Q4 cut the coming year's.", transform=middle.transAxes,
                fontsize=8, color=INK_2, va="bottom")
    _style(bottom, plt)
    bottom.axvspan(*hold_span, color=NEUTRAL, zorder=0, linewidth=0)
    pts = [(x[e["release_quarter"]], e["excess_return"] * 100) for e in events if e["release_quarter"] in x]
    bottom.bar([p[0] for p in pts], [p[1] for p in pts], width=0.72, linewidth=0, zorder=3,
               color=[BLUE if p[1] >= 0 else RED for p in pts])
    bottom.axhline(0, color=AXIS, linewidth=1, zorder=2)
    bottom.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:+.0f}%"))
    bottom.set_ylabel("LOGI minus S&P 500")
    bottom.set_title("Share-price move at each earnings release, less the S&P 500", pad=20)
    bottom.text(0, 1.03, "Close before the news to the close after it (rules.md). Adjusted LOGI closes; the S&P 500 is a "
                "price index.", transform=bottom.transAxes, fontsize=8.5, color=INK_2)
    _quarter_axis(bottom, labels)
    fig.text(0.125, 0.04, "Not scored. Releases are in Quartr from FY2018 Q1. Prices: Yahoo Finance. Each mark sits at the "
             "quarter the release reports on.", fontsize=7.5, color=MUTED)
    path = CHART_DIR / "phase7_guidance_and_price.png"
    fig.savefig(path, dpi=160, bbox_inches="tight")
    plt.close(fig)
    written.append(path)
    return written


def main(argv: list[str] | None = None) -> int:
    try:
        events = build_events()
        write_events(events)
        for path in draw(events):
            print(f"Wrote {path.relative_to(ROOT)}")
        print(f"Wrote {EVENTS_CSV.relative_to(ROOT)} ({len(events)} releases).")
        return 0
    except (SetupError, KeyError, ValueError) as error:
        print(f"Stopped: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
