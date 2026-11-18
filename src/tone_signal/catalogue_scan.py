"""Phase 1, step 1: pull every possibly-Logitech product out of the dataset's metadata files.

Run with:  uv run python -m tone_signal.catalogue_scan

This is deliberately a wide net. It keeps any product whose store, brand or
title mentions one of Logitech's brand names, and writes them to
data/interim/meta_candidates.jsonl. The narrower decision of what counts as a
Logitech product (and what is a lookalike) is made afterwards in catalogue.py,
so the rules can be changed without re-reading several gigabytes.
"""

from __future__ import annotations

import gzip
import json
import re
import sys
import time
from collections.abc import Iterator
from pathlib import Path

from tone_signal.download import raw_path
from tone_signal.settings import ROOT, load_config

INTERIM_DIR = ROOT / "data" / "interim"
CANDIDATES_PATH = INTERIM_DIR / "meta_candidates.jsonl"

# Words that may appear anywhere in a store or brand name.
STORE_WORDS = re.compile(
    r"logitech|logicool|logitec\b|ultimate ears|\bue\b|jaybird|saitek|astro|blue microphones|^blue$|"
    r"mevo|loupedeck|streamlabs|slim devices|squeezebox|harmony|lifesize",
    re.IGNORECASE,
)
# Words that are specific enough to trust in a product title.
TITLE_WORDS = re.compile(
    r"logitech|logicool|ultimate ears|jaybird|saitek|loupedeck|blue yeti|blue snowball|"
    r"astro a\d\d|astro gaming|\bmevo\b|squeezebox|ue boom|ue megaboom|ue wonderboom",
    re.IGNORECASE,
)


def stream_jsonl_gz(path: Path) -> Iterator[dict]:
    """Yield one record at a time from a .jsonl.gz file without loading it all."""
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def brand_of(record: dict) -> str:
    """The Brand entry of the nested details field, or '' when absent."""
    details = record.get("details")
    if isinstance(details, dict):
        for key in ("Brand", "Brand Name", "Manufacturer"):
            value = details.get(key)
            if isinstance(value, str) and value.strip():
                return value.strip()
    return ""


def is_candidate(record: dict) -> bool:
    store = record.get("store") or ""
    brand = brand_of(record)
    title = record.get("title") or ""
    return bool(STORE_WORDS.search(store) or STORE_WORDS.search(brand) or TITLE_WORDS.search(title))


def slim(record: dict, file_category: str) -> dict:
    """Keep only the fields the catalogue needs."""
    details = record.get("details") if isinstance(record.get("details"), dict) else {}
    return {
        "parent_asin": record.get("parent_asin"),
        "title": record.get("title") or "",
        "store": record.get("store") or "",
        "brand": brand_of(record),
        "manufacturer": details.get("Manufacturer", ""),
        "main_category": record.get("main_category") or "",
        "categories": record.get("categories") or [],
        "rating_number": record.get("rating_number"),
        "date_first_available": details.get("Date First Available", ""),
        "file_category": file_category,
    }


def main() -> int:
    categories = load_config()["dataset"]["categories"]
    INTERIM_DIR.mkdir(parents=True, exist_ok=True)
    total_kept = 0
    with CANDIDATES_PATH.open("w", encoding="utf-8") as out:
        for category in categories:
            path = raw_path("meta", category)
            if not path.exists():
                print(f"STOP: {path.name} is missing. Run: uv run python -m tone_signal.download --only meta")
                return 2
            started, seen, kept = time.time(), 0, 0
            for record in stream_jsonl_gz(path):
                seen += 1
                if is_candidate(record):
                    out.write(json.dumps(slim(record, category), ensure_ascii=False) + "\n")
                    kept += 1
            total_kept += kept
            print(f"  {category}: {seen:,} products read, {kept:,} kept, {time.time() - started:.0f} s", flush=True)
    print(f"Wrote {total_kept:,} candidates to {CANDIDATES_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
