"""Compares Jev's scores with Claude's on the same reviews (Phase 5 check).

  uv run python -m tone_signal.compare

Reads data/scores.csv (Jev) and data/claude_scores.csv (Claude, scored in a
Claude Code session on the owner's plan, without sight of Jev's answers or the
star ratings). Claude scored every review twice, independently, so the report
can also say how often Claude agrees with itself: that is the realistic ceiling
for Jev, because some reviews honestly fit two tags.

Writes docs/phase5_agreement.md (numbers only) and
data/interim/phase5_disagreements.md (with review excerpts, so git-ignored).
"""

from __future__ import annotations

import csv
import sys
from collections import Counter
from pathlib import Path

from tone_signal import rubric
from tone_signal.score import SCORES_PATH, iter_reviews
from tone_signal.settings import ROOT, SetupError, load_config

CLAUDE_PATH = ROOT / "data" / "claude_scores.csv"
CLAUDE_FIELDS = ["review_key", "model", "rubric_version", "scored_on", "pass", "tone_level", "tone",
                 "tone_confidence", "reason", "reason_confidence", "seller_or_shipping_only"]
REPORT_PATH = ROOT / "docs" / "phase5_agreement.md"
DETAIL_PATH = ROOT / "data" / "interim" / "phase5_disagreements.md"
ONE_LEVEL = 1.25   # the distance between two neighbouring tone levels on the -5..+5 scale


def read_jev(model: str, version: str, path: Path = SCORES_PATH) -> dict[str, dict]:
    """One usable Jev row per review key, for the current model and rubric version only."""
    rows: dict[str, dict] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["model"] == model and row["rubric_version"] == version and not row["refused"] and row["tone"]:
                rows[row["review_key"]] = row
    return rows


def read_claude(version: str, path: Path = CLAUDE_PATH) -> dict[int, dict[str, dict]]:
    """{pass number: {review key: row}} for the current rubric version."""
    if not path.exists():
        raise SetupError("data/claude_scores.csv is missing.")
    passes: dict[int, dict[str, dict]] = {}
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row["rubric_version"] == version:
                passes.setdefault(int(row["pass"]), {})[row["review_key"]] = row
    return passes


def pearson(xs: list[float], ys: list[float]) -> float:
    n = len(xs)
    mean_x, mean_y = sum(xs) / n, sum(ys) / n
    top = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    bottom = (sum((x - mean_x) ** 2 for x in xs) * sum((y - mean_y) ** 2 for y in ys)) ** 0.5
    return top / bottom if bottom else float("nan")


def agreement(a: dict[str, dict], b: dict[str, dict]) -> dict:
    """Agreement between two sets of scores on the reviews both contain."""
    keys = sorted(set(a) & set(b))
    tone_a, tone_b = [float(a[k]["tone"]) for k in keys], [float(b[k]["tone"]) for k in keys]
    gaps = [x - y for x, y in zip(tone_a, tone_b)]
    return {
        "n": len(keys),
        "reason": sum(a[k]["reason"] == b[k]["reason"] for k in keys) / len(keys),
        "seller": sum(a[k]["seller_or_shipping_only"] == b[k]["seller_or_shipping_only"] for k in keys) / len(keys),
        "tone_within_one": sum(abs(g) <= ONE_LEVEL for g in gaps) / len(keys),
        "tone_same_side": sum((x > 0) == (y > 0) or abs(x) < 0.625 or abs(y) < 0.625 for x, y in zip(tone_a, tone_b)) / len(keys),
        "tone_mean_gap": sum(abs(g) for g in gaps) / len(keys),
        "tone_bias": sum(gaps) / len(keys),
        "tone_correlation": pearson(tone_a, tone_b),
        "confusions": Counter((a[k]["reason"], b[k]["reason"]) for k in keys if a[k]["reason"] != b[k]["reason"]),
        "keys": keys,
    }


def pick_disagreements(jev: dict, claude: dict, second: dict, count: int = 20) -> list[tuple[str, str]]:
    """Half tag disagreements (the ones Jev was surest of first), half the largest tone gaps."""
    keys = sorted(set(jev) & set(claude))
    tag = [k for k in keys if jev[k]["reason"] != claude[k]["reason"]]
    # Disagreements where Claude's two passes agreed with each other are the informative ones.
    tag.sort(key=lambda k: (second.get(k, {}).get("reason") != claude[k]["reason"], -float(jev[k]["reason_confidence"] or 0), k))
    chosen = [(k, "tag") for k in tag[: count // 2]]
    taken = {k for k, _ in chosen}
    tone = sorted((k for k in keys if k not in taken), key=lambda k: (-abs(float(jev[k]["tone"]) - float(claude[k]["tone"])), k))
    chosen += [(k, "tone") for k in tone[: count - len(chosen)]]
    return chosen


def percent(value: float) -> str:
    return f"{value * 100:.0f}%"


def main() -> int:
    try:
        config = load_config()
        version = rubric.RUBRIC_VERSION
        jev = read_jev(config["jev"]["model"], version)
        passes = read_claude(version)
        if 1 not in passes:
            raise SetupError("data/claude_scores.csv has no rows for the current rubric version.")
    except SetupError as problem:
        print(f"STOP: {problem}")
        return 2
    first, second = passes[1], passes.get(2, {})
    jev_vs_claude = agreement(jev, first)
    rows = [("Jev against Claude", jev_vs_claude)]
    if second:
        rows += [("Jev against Claude's second pass", agreement(jev, second)), ("Claude against itself", agreement(first, second))]

    lines = [
        "# Phase 5: Jev against Claude on the same reviews", "",
        f"Rubric `{version}`. Written by `uv run python -m tone_signal.compare`.", "",
        "Claude scored each review twice, independently, without seeing Jev's answers or the star ratings. "
        "\"Claude against itself\" is the realistic ceiling: where two careful readings of the same rubric differ, "
        "the review honestly fits two answers.", "",
        "| Comparison | Reviews | Same reason tag | Same seller-only answer | Tone within one level | Tone on the same side | Mean tone gap | Tone correlation |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for label, result in rows:
        lines.append(f"| {label} | {result['n']} | {percent(result['reason'])} | {percent(result['seller'])} | "
                     f"{percent(result['tone_within_one'])} | {percent(result['tone_same_side'])} | "
                     f"{result['tone_mean_gap']:.2f} | {result['tone_correlation']:.2f} |")
    lines += ["", f"Tone is on the -5 to +5 scale; one level is {ONE_LEVEL}. \"Same side\" means both positive, both negative, "
              "or either one within half a level of neutral.",
              f"Jev's tone is on average {jev_vs_claude['tone_bias']:+.2f} against Claude's (plus means Jev reads reviews as happier).", "",
              "## Reason tags each one chose", "", "| Tag | Jev | Claude | Claude, second pass |", "|---|---|---|---|"]
    keys = jev_vs_claude["keys"]
    counts = [Counter(source[k]["reason"] for k in keys if k in source) for source in (jev, first, second)]
    for tag, _ in rubric.REASON_TAGS:
        lines.append(f"| {tag} | {counts[0][tag]} | {counts[1][tag]} | {counts[2][tag] if second else ''} |")
    lines += ["", "## Most common tag disagreements (Jev's tag, then Claude's)", "", "| Jev | Claude | Reviews |", "|---|---|---|"]
    for (jev_tag, claude_tag), number in jev_vs_claude["confusions"].most_common(10):
        lines.append(f"| {jev_tag} | {claude_tag} | {number} |")
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")

    chosen = pick_disagreements(jev, first, second)
    wanted = {key for key, _ in chosen}
    reviews = {r["review_key"]: r for r in iter_reviews() if r["review_key"] in wanted}
    detail = ["# 20 disagreements between Jev and Claude", "",
              "Contains review text: this file is git-ignored. Ten tag disagreements (Jev's most confident first, "
              "where Claude's two passes agreed), then the ten largest tone gaps.", "",
              "| # | Kind | Stars | Jev tone | Claude tone | Jev tag (conf.) | Claude tag | Claude 2nd | Review |", "|---|---|---|---|---|---|---|---|---|"]
    for number, (key, kind) in enumerate(chosen, 1):
        review = reviews[key]
        excerpt = " ".join((review["title"] + ": " + review["text"]).split())[:220].replace("|", "/")
        detail.append(f"| {number} | {kind} | {review['rating'][0]} | {float(jev[key]['tone']):+.2f} | {float(first[key]['tone']):+.2f} | "
                      f"{jev[key]['reason']} ({float(jev[key]['reason_confidence'] or 0):.2f}) | {first[key]['reason']} | "
                      f"{second.get(key, {}).get('reason', '')} | {excerpt} |")
    DETAIL_PATH.parent.mkdir(parents=True, exist_ok=True)
    DETAIL_PATH.write_text("\n".join(detail) + "\n", encoding="utf-8")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    print("\n".join(lines[6:]))
    print(f"\nwrote {REPORT_PATH.name} and {DETAIL_PATH.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
