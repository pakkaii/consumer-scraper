"""Picks the reviews to score: the same number from every fiscal quarter.

  uv run python -m tone_signal.sample

Writes data/sample_plan.csv (order, review_key, fiscal_quarter). Scoring runs
take reviews from this file in order.

How the pick works:
- A review key is a hash, so sorting keys is as good as shuffling. Within each
  quarter the reviews with the lowest keys are taken. Nothing about the review
  (stars, length, product) affects whether it is picked.
- The order goes round the quarters: every quarter's 1st pick, then every
  quarter's 2nd pick, and so on. Any run that stops part-way (the 10, 200 and
  1,000 stages, or a cap) has therefore covered all quarters equally.
- Raising per_quarter in config.toml later only ADDS reviews to the end of the
  plan. Reviews already scored stay in it, so the study can grow in batches.
"""

from __future__ import annotations

import csv
import sys
from collections import defaultdict
from pathlib import Path

from tone_signal.historical import REVIEWS_PATH
from tone_signal.settings import ROOT, SetupError, load_config

PLAN_PATH = ROOT / "data" / "sample_plan.csv"
PLAN_FIELDS = ["order", "review_key", "fiscal_quarter"]


def build_plan(keys_and_quarters, per_quarter: int, first_quarter: str, last_quarter: str) -> list[tuple[str, str]]:
    """(review_key, fiscal_quarter) pairs in scoring order. Quarter labels sort correctly as text."""
    by_quarter: dict[str, list[str]] = defaultdict(list)
    for key, quarter in keys_and_quarters:
        if first_quarter <= quarter <= last_quarter:
            by_quarter[quarter].append(key)
    picked = {quarter: sorted(set(keys))[:per_quarter] for quarter, keys in by_quarter.items()}
    plan = []
    for rank in range(per_quarter):
        for quarter in sorted(picked):
            if rank < len(picked[quarter]):
                plan.append((picked[quarter][rank], quarter))
    return plan


def read_plan(path: Path = PLAN_PATH) -> list[str]:
    """Review keys in scoring order."""
    if not path.exists():
        raise SetupError("data/sample_plan.csv is missing. Run: uv run python -m tone_signal.sample")
    with path.open(encoding="utf-8", newline="") as handle:
        return [row["review_key"] for row in csv.DictReader(handle)]


def main() -> int:
    try:
        config = load_config()["sample"]
        if not REVIEWS_PATH.exists():
            raise SetupError("data/reviews.csv is missing. Run: uv run python -m tone_signal.historical")
        csv.field_size_limit(10**8)
        with REVIEWS_PATH.open(encoding="utf-8", newline="") as handle:
            pairs = [(row["review_key"], row["fiscal_quarter"]) for row in csv.DictReader(handle)]
        plan = build_plan(pairs, int(config["per_quarter"]), config["first_quarter"], config["last_quarter"])
    except SetupError as problem:
        print(f"STOP: {problem}")
        return 2
    with PLAN_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(PLAN_FIELDS)
        writer.writerows((order, key, quarter) for order, (key, quarter) in enumerate(plan, 1))
    counts: dict[str, int] = defaultdict(int)
    for _, quarter in plan:
        counts[quarter] += 1
    print(f"wrote {PLAN_PATH.name}: {len(plan):,} reviews from {len(counts)} quarters "
          f"({min(counts.values()):,} to {max(counts.values()):,} per quarter)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
