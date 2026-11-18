"""Phase 2: write data/reviews.csv from the dataset, and count reviews by fiscal quarter.

Run with:  uv run python -m tone_signal.historical

Reads data/interim/candidate_reviews.jsonl.gz (made by review_scan) and keeps a
review when:
  - its product is in data/products.csv;
  - its date is inside the fiscal calendar in config.toml;
  - the product's brand belonged to the company on that date.

The dataset has no review ID, so the review key is a fingerprint (SHA-256 hash)
of user ID, ASIN and timestamp. The raw user ID is not written anywhere.
Rows that repeat a key are the same review stored twice and are written once.

Outputs:
  data/reviews.csv                     one row per review (git-ignored: large, and not ours to share)
  data/review_counts_by_quarter.csv    counts per fiscal quarter
  docs/phase2_reviews.md               the report
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import html
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timezone

from tone_signal.catalogue import PRODUCTS_PATH
from tone_signal.fiscal import FiscalCalendar
from tone_signal.review_scan import CANDIDATE_REVIEWS_PATH
from tone_signal.settings import ROOT, load_config

REVIEWS_PATH = ROOT / "data" / "reviews.csv"
COUNTS_PATH = ROOT / "data" / "review_counts_by_quarter.csv"
REPORT_PATH = ROOT / "docs" / "phase2_reviews.md"
REVIEW_FIELDS = [
    "review_key", "parent_asin", "asin", "date", "rating", "title", "text",
    "verified_purchase", "source", "source_url", "fiscal_quarter", "brand",
]
LINE_BREAK_TAG = re.compile(r"<br\s*/?>", re.IGNORECASE)
# Amazon's stand-ins for an embedded video or product link, e.g. [[VIDEOID:abc123]]
PLACEHOLDER = re.compile(r"\[\[(VIDEOID|ASIN):[^\]]*\]\]")
DUPLICATE = "repeat of a review already written (same reviewer, product and time)"


def review_key(user_id: str, asin: str, timestamp: int) -> str:
    """A stable fingerprint of one review that does not reveal the reviewer's ID."""
    return hashlib.sha256(f"{user_id}|{asin}|{timestamp}".encode()).hexdigest()[:24]


def clean_text(value: object) -> str:
    """Review text as a person would read it.

    HTML line-break tags become real line breaks, HTML codes such as &#34;
    become the character they stand for, and Amazon's video and product
    placeholders are removed.
    """
    if not isinstance(value, str):
        return ""
    text = html.unescape(LINE_BREAK_TAG.sub("\n", value))
    return PLACEHOLDER.sub("", text).replace("\x00", "").strip()


def ownership_windows(config: dict) -> dict[str, tuple[date, date]]:
    """Brand -> (first day, last day) that the brand's sales count as the company's."""
    windows = {}
    for brand in config["catalogue"]["brands"]:
        start = date.fromisoformat(brand["owned_from"])
        end = date.fromisoformat(brand["owned_to"]) if "owned_to" in brand else date.max
        windows[brand["name"]] = (start, end)
    return windows


def load_products() -> dict[str, str]:
    """parent ASIN -> brand, for dataset products."""
    with PRODUCTS_PATH.open(encoding="utf-8", newline="") as handle:
        return {row["parent_asin"]: row["brand"] for row in csv.DictReader(handle) if row["found_in"] != "storefront"}


def decide(
    review: dict,
    products: dict[str, str],
    calendar: FiscalCalendar,
    windows: dict[str, tuple[date, date]],
    dataset_end: date,
) -> tuple[dict | None, str]:
    """Turn one raw dataset review into a reviews.csv row, or say why it is left out.

    Returns (row, "") or (None, reason). The row has no source_url yet.
    """
    parent = review.get("parent_asin")
    brand = products.get(parent)
    if brand is None:
        return None, "product not in products.csv (lookalike or near-miss)"
    stamp = review.get("timestamp")
    if not isinstance(stamp, (int, float)) or stamp <= 0:
        return None, "no usable timestamp"
    day = datetime.fromtimestamp(stamp / 1000, tz=timezone.utc).date()
    if day < calendar.first_day:
        return None, f"dated before the study starts ({calendar.first_day.isoformat()})"
    quarter = calendar.quarter_of(day)
    if quarter is None or day > dataset_end:
        return None, "dated after the dataset or the fiscal calendar ends"
    if brand not in windows:
        raise RuntimeError(f"Brand '{brand}' is in products.csv but has no entry in config.toml [[catalogue.brands]]")
    start, end = windows[brand]
    if day < start:
        return None, f"brand not yet owned by the company on the review date ({brand})"
    if day > end:
        return None, f"brand no longer counted on the review date ({brand})"
    rating = review.get("rating")
    if not isinstance(rating, (int, float)) or not 1 <= rating <= 5:
        return None, "star rating missing or outside 1 to 5"
    title, text = clean_text(review.get("title")), clean_text(review.get("text"))
    if not title and not text:
        return None, "no title and no text"
    asin = review.get("asin") or parent
    return {
        "review_key": review_key(str(review.get("user_id", "")), asin, int(stamp)),
        "parent_asin": parent,
        "asin": asin,
        "date": day.isoformat(),
        "rating": int(rating),
        "title": title,
        "text": text,
        "verified_purchase": "true" if review.get("verified_purchase") else "false",
        "source": "dataset",
        "fiscal_quarter": quarter,
        "brand": brand,
    }, ""


def build() -> dict:
    config = load_config()
    calendar = FiscalCalendar(config["fiscal_calendar"]["quarter_ends"])
    windows = ownership_windows(config)
    products = load_products()
    source_url_pattern = config["dataset"]["review_url"]
    dataset_end = date.fromisoformat(config["date_range"]["dataset_end"])

    dropped = Counter()
    early_by_year = Counter()
    seen_keys: set[str] = set()
    kept_products: set[str] = set()
    per_quarter: dict[str, Counter] = defaultdict(Counter)
    written = 0
    last_day = ""
    partial = REVIEWS_PATH.with_name(REVIEWS_PATH.name + ".part")
    with gzip.open(CANDIDATE_REVIEWS_PATH, "rt", encoding="utf-8") as source, partial.open(
        "w", encoding="utf-8", newline=""
    ) as target:
        writer = csv.DictWriter(target, fieldnames=REVIEW_FIELDS)
        writer.writeheader()
        for line in source:
            review = json.loads(line)
            row, reason = decide(review, products, calendar, windows, dataset_end)
            if row is None:
                dropped[reason] += 1
                if reason.startswith("dated before"):
                    early_by_year[datetime.fromtimestamp(review["timestamp"] / 1000, tz=timezone.utc).year] += 1
                continue
            if row["review_key"] in seen_keys:
                dropped[DUPLICATE] += 1
                continue
            seen_keys.add(row["review_key"])
            row["source_url"] = source_url_pattern.format(category=review.get("file_category", ""))
            writer.writerow(row)
            written += 1
            kept_products.add(row["parent_asin"])
            last_day = max(last_day, row["date"])
            stats = per_quarter[row["fiscal_quarter"]]
            stats["reviews"] += 1
            stats["rating_sum"] += row["rating"]
            stats["verified"] += 1 if row["verified_purchase"] == "true" else 0
            stats["chars"] += len(row["title"]) + len(row["text"])
            stats[f"brand:{row['brand']}"] += 1
    partial.replace(REVIEWS_PATH)

    notes = quarter_notes(calendar, per_quarter, dataset_end, config["signal"]["sparse_quarter_threshold"])
    with COUNTS_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["fiscal_quarter", "start", "end", "reviews", "mean_rating", "verified_share", "mean_chars", "note"])
        for label in calendar.labels:
            stats = per_quarter.get(label)
            start, end = calendar.span(label)
            if not stats:
                writer.writerow([label, start, end, 0, "", "", "", notes[label]])
                continue
            n = stats["reviews"]
            writer.writerow([label, start, end, n, f"{stats['rating_sum'] / n:.3f}",
                             f"{stats['verified'] / n:.3f}", f"{stats['chars'] / n:.0f}", notes[label]])
    return {
        "written": written, "dropped": dropped, "early_by_year": early_by_year, "last_day": last_day,
        "kept_products": len(kept_products), "per_quarter": per_quarter, "calendar": calendar,
        "products": len(products), "notes": notes,
    }


def quarter_notes(calendar: FiscalCalendar, per_quarter: dict, dataset_end: date, sparse: int) -> dict[str, str]:
    """A plain-language warning for each quarter whose review count should not be trusted."""
    notes = {}
    for index, label in enumerate(calendar.labels):
        count = per_quarter[label]["reviews"] if label in per_quarter else 0
        start, end = calendar.span(label)
        earlier = sorted(per_quarter[l]["reviews"] for l in calendar.labels[max(0, index - 4):index] if l in per_quarter)
        if start > dataset_end:
            notes[label] = "no data: after the dataset ends"
        elif end > dataset_end:
            notes[label] = "partial: the dataset ends before the quarter does"
        elif earlier and count < 0.5 * earlier[len(earlier) // 2]:
            notes[label] = "thin: under half the usual volume, dataset tailing off"
        elif count < sparse:
            notes[label] = f"sparse (under {sparse})"
        else:
            notes[label] = ""
    return notes


def write_report(result: dict) -> None:
    calendar, per_quarter, notes = result["calendar"], result["per_quarter"], result["notes"]
    usable = [label for label in calendar.labels if label in per_quarter and not notes[label]]
    lines = [
        "# Phase 2: historical reviews",
        "",
        "Written by `uv run python -m tone_signal.historical`. Re-run it to refresh this file.",
        "",
        f"- Reviews in `data/reviews.csv`: **{result['written']:,}**, all from the dataset",
        f"- Quarters with full data: **{len(usable)}**, from {usable[0]} to {usable[-1]}",
        f"- Products with at least one kept review: {result['kept_products']:,} of the {result['products']:,} in `data/products.csv`. The rest have reviews only before the study starts or before their brand joined the company.",
        f"- Last review date: {result['last_day']}. Later quarters are empty because the dataset ends there.",
        "- Review dates are the UTC calendar date of the dataset's timestamp. A review posted on a US evening is dated the next day.",
        "- `data/reviews.csv` is about 250 MB, is not stored in git, and has cells that span several lines. Open it with code, not Notepad or Excel.",
        "",
        "## Reviews by fiscal quarter",
        "",
        "| Quarter | Dates | Reviews | Mean stars | Verified | Note |",
        "|---|---|---|---|---|---|",
    ]
    for label in calendar.labels:
        stats = per_quarter.get(label)
        start, end = calendar.span(label)
        if not stats:
            lines.append(f"| {label} | {start} to {end} | 0 | | | {notes[label]} |")
            continue
        n = stats["reviews"]
        lines.append(f"| {label} | {start} to {end} | {n:,} | {stats['rating_sum'] / n:.2f} | {100 * stats['verified'] / n:.0f}% | {notes[label]} |")
    jaybird = [(l, per_quarter[l]["brand:Jaybird"]) for l in calendar.labels if l in per_quarter and per_quarter[l]["brand:Jaybird"]]
    lines += [
        "",
        "## Reviews left out, and why",
        "",
        "| Reason | Reviews |",
        "|---|---|",
        *[f"| {reason} | {count:,} |" for reason, count in result["dropped"].most_common()],
        "",
        "## Reviews before the study starts, by calendar year",
        "",
        "Left out because the fiscal calendar in `config.toml` starts in April 2014 (ASSUMPTIONS.md A10).",
        "",
        "| Year | Reviews |",
        "|---|---|",
        *[f"| {year} | {count:,} |" for year, count in sorted(result["early_by_year"].items()) if year >= 2008],
        "",
        "## Jaybird reviews by quarter",
        "",
        "Logitech decided to discontinue Jaybird in late 2021 (ASSUMPTIONS.md A12). No cut-off is applied.",
        "",
        "| Quarter | Reviews |",
        "|---|---|",
        *[f"| {label} | {count:,} |" for label, count in jaybird],
    ]
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    for path, command in ((PRODUCTS_PATH, "catalogue"), (CANDIDATE_REVIEWS_PATH, "review_scan")):
        if not path.exists():
            print(f"STOP: {path.name} is missing. Run: uv run python -m tone_signal.{command}")
            return 2
    result = build()
    write_report(result)
    print(f"reviews.csv: {result['written']:,} reviews")
    for reason, count in result["dropped"].most_common():
        print(f"  left out {count:>8,}  {reason}")
    print(f"report: {REPORT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
