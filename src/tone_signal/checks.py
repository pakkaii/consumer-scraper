"""After the full scoring run: a summary, the lowest-confidence reviews and the fixed check set.

  uv run python -m tone_signal.checks

Reads data/scores.csv (current model and rubric version only) and data/reviews.csv.

Writes:
- docs/phase5_scoring.md             numbers only, committed
- data/check_set.csv                 the fixed 50-review check set, with Jev's scores as the baseline.
                                     Written once and never changed afterwards (--rebuild-check-set overrides).
- data/interim/phase5_low_confidence.md      the lowest-confidence reviews with excerpts (git-ignored)
- data/interim/phase5_low_confidence.jsonl   the same reviews as {"id", "review_key", "input"} lines, with
                                             no scores, so Claude can score them without seeing Jev's answers

It stops without writing anything if a scored review is missing from data/reviews.csv, and it
will not write the check set until every review in the sample plan is scored: scoring a review
with a lower key later would otherwise have changed the pick.

If data/claude_low_confidence.csv exists (Claude's scores for those reviews), the summary also
says how far Jev and Claude agree on them.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
from collections import Counter
from pathlib import Path

from tone_signal import rubric
from tone_signal.compare import agreement, percent, read_claude, read_jev
from tone_signal.sample import PLAN_PATH
from tone_signal.score import REVIEWS_PATH, SCORES_PATH, iter_reviews
from tone_signal.settings import ROOT, SetupError, load_config

REPORT_PATH = ROOT / "docs" / "phase5_scoring.md"
CHECK_SET_PATH = ROOT / "data" / "check_set.csv"
CHECK_SET_FIELDS = ["review_key", "fiscal_quarter", "rating", "model", "rubric_version", "baseline_scored_at_utc",
                    "baseline_tone", "baseline_reason", "baseline_seller_or_shipping_only"]
LOW_DETAIL_PATH = ROOT / "data" / "interim" / "phase5_low_confidence.md"
LOW_INPUT_PATH = ROOT / "data" / "interim" / "phase5_low_confidence.jsonl"
CLAUDE_LOW_PATH = ROOT / "data" / "claude_low_confidence.csv"
LOW_COUNT = 100
STARS = (1, 2, 3, 4, 5)


def lowest_confidence(scores: dict[str, dict], count: int = LOW_COUNT) -> list[str]:
    """Review keys Jev was least sure of on tone, least sure first. Ties go to the lower key."""
    return sorted(scores, key=lambda key: (float(scores[key]["tone_confidence"]), key))[:count]


def pick_check_set(scores: dict[str, dict], ratings: dict[str, int], size: int) -> list[str]:
    """The same number of reviews from each star rating, lowest review keys first.

    Review keys are hashes, so "lowest key" is a fixed random pick. Equal numbers per star
    rating spread the set over the whole tone scale. Reviews that were cut to fit, or that
    are only about the seller or delivery, are left out.
    """
    eligible = [key for key in sorted(scores)
                if key in ratings and scores[key]["truncated"] != "true" and scores[key]["seller_or_shipping_only"] != "true"]
    per_star = size // len(STARS)
    chosen: list[str] = []
    for star in STARS:
        chosen += [key for key in eligible if ratings[key] == star][:per_star]
    return sorted(chosen)


def write_check_set_once(rows: list[dict], path: Path = CHECK_SET_PATH, rebuild: bool = False) -> bool:
    """Writes the check set unless the file is already there. Returns True if it wrote."""
    if path.exists() and not rebuild:
        return False
    temporary = path.with_suffix(".part")
    with temporary.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CHECK_SET_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)
    return True


def read_check_set(path: Path = CHECK_SET_PATH) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def quantile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int(fraction * len(ordered)))]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--rebuild-check-set", action="store_true",
                        help="replace data/check_set.csv (breaks the week-to-week comparison; avoid)")
    args = parser.parse_args(argv)
    try:
        config = load_config()
        model, version = config["jev"]["model"], rubric.RUBRIC_VERSION
        for path in (SCORES_PATH, PLAN_PATH, REVIEWS_PATH):
            if not path.exists():
                raise SetupError(f"data/{path.name} is missing.")
        scores = read_jev(model, version)
        if not scores:
            raise SetupError("data/scores.csv has no rows for the current model and rubric version.")
        with PLAN_PATH.open(encoding="utf-8", newline="") as handle:
            quarters = {row["review_key"]: row["fiscal_quarter"] for row in csv.DictReader(handle)}
        low = lowest_confidence(scores)
        low_set = set(low)
        ratings: dict[str, int] = {}
        texts: dict[str, dict] = {}
        for review in iter_reviews():
            key = review["review_key"]
            if key in scores:
                ratings[key] = int(float(review["rating"]))
                if key in low_set:
                    texts[key] = review
        missing = len(scores) - len(ratings)
        if missing:
            raise SetupError(f"{missing:,} scored reviews are not in data/reviews.csv. Rebuild it with tone_signal.historical first.")
        unscored = len(set(quarters) - set(scores))
        if unscored and (args.rebuild_check_set or not CHECK_SET_PATH.exists()):
            raise SetupError(f"{unscored:,} reviews in the sample plan are not scored yet. "
                             "The check set is fixed once written, so finish the scoring run first.")
    except SetupError as problem:
        print(f"STOP: {problem}")
        return 2

    # ---- the check set: written once
    chosen = pick_check_set(scores, ratings, config["signal"]["check_set_size"])
    wrote = write_check_set_once([{
        "review_key": key, "fiscal_quarter": quarters.get(key, ""), "rating": ratings[key],
        "model": scores[key]["model"], "rubric_version": scores[key]["rubric_version"],
        "baseline_scored_at_utc": scores[key]["scored_at_utc"], "baseline_tone": scores[key]["tone"],
        "baseline_reason": scores[key]["reason"],
        "baseline_seller_or_shipping_only": scores[key]["seller_or_shipping_only"],
    } for key in chosen], rebuild=args.rebuild_check_set)
    check_rows = read_check_set()
    check_note = f"{'written' if wrote else 'kept as it was'} ({len(check_rows)} reviews)"
    check_tones = [float(row["baseline_tone"]) for row in check_rows]
    check_stars = Counter(row["rating"] for row in check_rows)
    stale = sorted({(row["model"], row["rubric_version"]) for row in check_rows} - {(model, version)})

    # ---- the lowest-confidence reviews
    max_chars = config["jev"]["max_review_chars"]
    LOW_DETAIL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOW_INPUT_PATH.open("w", encoding="utf-8") as handle:
        for number, key in enumerate(low, 1):
            text_input, _ = rubric.review_input(texts[key]["title"], texts[key]["text"], max_chars)
            handle.write(json.dumps({"id": number, "review_key": key, "input": text_input}, ensure_ascii=False) + "\n")
    claude_passes = read_claude(version, CLAUDE_LOW_PATH) if CLAUDE_LOW_PATH.exists() else {}
    claude, claude_second = claude_passes.get(1, {}), claude_passes.get(2, {})
    detail = [f"# The {len(low)} reviews Jev was least sure of on tone", "",
              "Contains review text: this file is git-ignored. Least sure first.", "",
              "| # | Stars | Jev tone | Tone conf. | Claude tone | Jev tag | Claude tag | Seller only | Review |", "|---|---|---|---|---|---|---|---|---|"]
    for number, key in enumerate(low, 1):
        row, review = scores[key], texts[key]
        excerpt = " ".join((review["title"] + ": " + review["text"]).split())[:220].replace("|", "/")
        claude_tone = f"{float(claude[key]['tone']):+.2f}" if key in claude else ""
        detail.append(f"| {number} | {ratings[key]} | {float(row['tone']):+.2f} | {float(row['tone_confidence']):.2f} | {claude_tone} | "
                      f"{row['reason']} | {claude.get(key, {}).get('reason', '')} | {row['seller_or_shipping_only']} | {excerpt} |")
    LOW_DETAIL_PATH.write_text("\n".join(detail) + "\n", encoding="utf-8")

    # ---- the summary
    rows = list(scores.values())
    in_average = [row for row in rows if row["seller_or_shipping_only"] != "true"]
    tone_conf = [float(row["tone_confidence"]) for row in rows]
    reason_conf = [float(row["reason_confidence"]) for row in rows]
    per_quarter = Counter(quarters[key] for key in scores if key in quarters)
    outside = len(scores) - sum(per_quarter.values())
    lines = [
        "# Phase 5: the full scoring run", "",
        f"Model `{model}`, rubric `{version}`. Written by `uv run python -m tone_signal.checks`.", "",
        f"- Reviews scored: {len(rows):,}, across {len(per_quarter)} fiscal quarters "
        f"({min(per_quarter.values()):,} to {max(per_quarter.values()):,} a quarter)"
        + (f", plus {outside:,} outside the sample plan." if outside else "."),
        f"- Only about the seller or delivery, so left out of the averages: {len(rows) - len(in_average):,} "
        f"({(len(rows) - len(in_average)) / len(rows) * 100:.1f}%).",
        f"- Cut to {max_chars:,} characters before scoring: {sum(row['truncated'] == 'true' for row in rows):,}.",
        f"- Mean tone of the rest, on the -5 to +5 scale: {statistics.mean(float(row['tone']) for row in in_average):+.2f}.", "",
        "## Tone against the star rating", "",
        "Jev never sees the stars, so this is an independent check that tone means what it should. "
        "This table and the next leave out the seller-or-delivery reviews, as the averages do.", "",
        "| Stars | Reviews | Mean tone | Share with tone above zero |", "|---|---|---|---|",
    ]
    for star in STARS:
        tones = [float(row["tone"]) for row in in_average if ratings[row["review_key"]] == star]
        if tones:
            lines.append(f"| {star} | {len(tones):,} | {statistics.mean(tones):+.2f} | {percent(sum(t > 0 for t in tones) / len(tones))} |")
    lines += ["", "## Reason tags", "", "| Tag | Reviews | Share | Mean tone |", "|---|---|---|---|"]
    tags = Counter(row["reason"] for row in in_average)
    for tag, _ in rubric.REASON_TAGS:
        tones = [float(row["tone"]) for row in in_average if row["reason"] == tag]
        mean = f"{statistics.mean(tones):+.2f}" if tones else ""
        lines.append(f"| {tag} | {tags[tag]:,} | {tags[tag] / len(in_average) * 100:.1f}% | {mean} |")
    lines += ["", "## How sure Jev was", "",
              "Confidence runs from 0 to 1. Jev reports it for each answer.", "",
              "| Answer | Lowest | Lowest 1% below | Lowest 5% below | Median | Below 0.5 |", "|---|---|---|---|---|---|"]
    for label, values in (("Tone", tone_conf), ("Reason tag", reason_conf)):
        lines.append(f"| {label} | {min(values):.2f} | {quantile(values, 0.01):.2f} | {quantile(values, 0.05):.2f} | "
                     f"{statistics.median(values):.2f} | {sum(v < 0.5 for v in values):,} ({sum(v < 0.5 for v in values) / len(values) * 100:.1f}%) |")
    low_conf = [float(scores[key]["tone_confidence"]) for key in low]
    low_tones = [float(scores[key]["tone"]) for key in low]
    lines += ["", f"## The {len(low)} reviews Jev was least sure of on tone", "",
              f"Tone confidence from {min(low_conf):.2f} to {max(low_conf):.2f}. "
              f"{sum(abs(t) < 1.25 for t in low_tones)} of them were scored within one level of neutral, "
              f"and their star ratings are: " + ", ".join(f"{Counter(ratings[k] for k in low)[star]} with {star}" for star in STARS) + ".",
              f"{sum(scores[key]['seller_or_shipping_only'] == 'true' for key in low)} are seller-or-delivery reviews, which never enter an average.",
              "The list ranks on tone confidence only, because tone is what the quarterly signal is built from. "
              "Reason tags are the less certain answer (see the table above) and were checked on the 200 ordinary reviews instead.",
              "The list with excerpts is in `data/interim/phase5_low_confidence.md` (git-ignored because it holds review text)."]
    shared = {key: scores[key] for key in low if key in claude}
    if shared:
        result = agreement(shared, claude)
        lines += ["", f"Claude scored {result['n']} of them without seeing Jev's answers or the star ratings:", "",
                  "| Same reason tag | Same seller-only answer | Tone within one level | Tone on the same side | Mean tone gap | Tone correlation |",
                  "|---|---|---|---|---|---|",
                  f"| {percent(result['reason'])} | {percent(result['seller'])} | {percent(result['tone_within_one'])} | "
                  f"{percent(result['tone_same_side'])} | {result['tone_mean_gap']:.2f} | {result['tone_correlation']:.2f} |", "",
                  f"Jev's tone is on average {result['tone_bias']:+.2f} against Claude's on these reviews. "
                  "For comparison, on 200 ordinary reviews the two agreed within one level 96% of the time "
                  "(see [phase5_agreement.md](phase5_agreement.md))."]
        again = {key: claude_second[key] for key in shared if key in claude_second}
        if again:
            twice = agreement(claude, again)
            lines += [f"Claude's own two readings of these reviews agreed within one level {percent(twice['tone_within_one'])} of the time "
                      f"(mean gap {twice['tone_mean_gap']:.2f}), so the reviews can be read consistently: "
                      "where Jev reports low confidence, its tone is unreliable, not the review."]
        typical = {star: statistics.mean(float(row["tone"]) for row in in_average if ratings[row["review_key"]] == star) for star in STARS}
        lines += ["Mean tone on these reviews: Jev "
                  f"{statistics.mean(float(row['tone']) for row in shared.values()):+.2f}, Claude "
                  f"{statistics.mean(float(claude[key]['tone']) for key in shared):+.2f}, and "
                  f"{statistics.mean(typical[ratings[key]] for key in shared):+.2f} if each review had the typical tone for its star rating. "
                  "Jev pulls its uncertain answers towards the middle of the scale."]
    lines += ["", "## The check set", "",
              f"`data/check_set.csv` holds {len(check_rows)} reviews ("
              + ", ".join(f"{check_stars[str(star)]} with {star} stars" for star in STARS) + "), each with Jev's tone and tag "
              "as the baseline. It is fixed: the weekly update re-scores these reviews and compares the answers.",
              f"Baseline mean tone {statistics.mean(check_tones):+.3f}; the alarm is a move of more than "
              f"{config['signal']['check_set_drift_alarm']} either way.",
              "A move in the mean catches the model reading every review as happier or unhappier. It does not catch the scale "
              "stretching or squeezing, because the set is balanced across star ratings and the two ends cancel. "
              "The weekly comparison should therefore also report the mean change per review, ignoring direction."]
    if stale:
        lines += ["", "**Warning:** the baseline in `data/check_set.csv` was scored with "
                  + ", ".join(f"`{m}` / `{v}`" for m, v in stale) + ", not the current model and rubric. "
                  "A re-score would mix that change with any drift."]
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print("\n".join(lines[4:]))
    print(f"\ncheck set {check_note}; wrote {REPORT_PATH.name}, {LOW_DETAIL_PATH.name} and {LOW_INPUT_PATH.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
