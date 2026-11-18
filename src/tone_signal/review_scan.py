"""Phase 1, step 2: pull the reviews of every candidate product out of the dataset's review files.

Run with:  uv run python -m tone_signal.review_scan

Reads each review file once, line by line (they total about 12 GB compressed),
and keeps only reviews whose parent ASIN is in data/interim/meta_candidates.jsonl.
The kept rows go to data/interim/candidate_reviews.jsonl.gz. Both the catalogue
(variant ASINs, first and last review date) and Phase 2 (reviews.csv) are built
from that much smaller file, so the big files are read only once.
"""

from __future__ import annotations

import gzip
import json
import sys
import time

from tone_signal.catalogue_scan import CANDIDATES_PATH, INTERIM_DIR, stream_jsonl_gz
from tone_signal.download import raw_path
from tone_signal.settings import ROOT, load_config

CANDIDATE_REVIEWS_PATH = INTERIM_DIR / "candidate_reviews.jsonl.gz"


def load_candidate_parents() -> set[str]:
    with CANDIDATES_PATH.open(encoding="utf-8") as handle:
        return {json.loads(line)["parent_asin"] for line in handle if line.strip()}


def main() -> int:
    if not CANDIDATES_PATH.exists():
        print("STOP: run the metadata scan first: uv run python -m tone_signal.catalogue_scan")
        return 2
    parents = load_candidate_parents()
    categories = load_config()["dataset"]["categories"]
    missing = [raw_path("review", c).name for c in categories if not raw_path("review", c).exists()]
    if missing:
        print(f"STOP: missing {', '.join(missing)}. Run: uv run python -m tone_signal.download")
        return 2
    print(f"Looking for reviews of {len(parents):,} candidate products")
    total_kept = 0
    partial = CANDIDATE_REVIEWS_PATH.with_suffix(".part")
    with gzip.open(partial, "wt", encoding="utf-8") as out:
        for category in categories:
            started, seen, kept = time.time(), 0, 0
            for review in stream_jsonl_gz(raw_path("review", category)):
                seen += 1
                if review.get("parent_asin") in parents:
                    review.pop("images", None)  # not needed, and bulky
                    review["file_category"] = category
                    out.write(json.dumps(review, ensure_ascii=False) + "\n")
                    kept += 1
            total_kept += kept
            print(f"  {category}: {seen:,} reviews read, {kept:,} kept, {time.time() - started:.0f} s", flush=True)
    partial.replace(CANDIDATE_REVIEWS_PATH)
    print(f"Wrote {total_kept:,} reviews to {CANDIDATE_REVIEWS_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
