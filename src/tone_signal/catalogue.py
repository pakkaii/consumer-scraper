"""Phase 1, step 4: decide which candidates are the company's products and write products.csv.

Run with:  uv run python -m tone_signal.catalogue

Inputs (all made by earlier steps, all in data/interim/):
  meta_candidates.jsonl        wide net of possibly-Logitech products from the dataset
  candidate_reviews.jsonl.gz   their reviews (for variant ASINs and review dates)
  storefront_products.csv      products seen on the live storefronts (optional)

Outputs:
  data/products.csv              one row per parent ASIN
  data/products_excluded.csv     near-misses that were left out, with the reason
  docs/phase1_catalogue.md       counts and the list of gaps

A product is kept when two things agree: the listing's store name (the "Visit
the X Store" link on Amazon) is one of the company's stores, and the title
names one of the company's brands. Neither alone is reliable: old listings
carry wrong store names, and third-party accessories name the brand in the title.
The brand shown in products.csv is the one named in the title.
"""

from __future__ import annotations

import csv
import gzip
import json
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone

from tone_signal.catalogue_scan import CANDIDATES_PATH, INTERIM_DIR
from tone_signal.review_scan import CANDIDATE_REVIEWS_PATH
from tone_signal.settings import ROOT, load_config

PRODUCTS_PATH = ROOT / "data" / "products.csv"
EXCLUDED_PATH = ROOT / "data" / "products_excluded.csv"
REPORT_PATH = ROOT / "docs" / "phase1_catalogue.md"
STOREFRONT_PATH = INTERIM_DIR / "storefront_products.csv"

PRODUCT_FIELDS = [
    "parent_asin", "variant_asins", "title", "category", "url",
    "first_review_date", "last_review_date", "found_in",
    "brand", "store", "dataset_file", "dataset_reviews",
]
EXCLUDED_FIELDS = ["parent_asin", "title", "store", "brand", "dataset_file", "reason"]

# Store names (lower-cased) -> the brand in config.toml they belong to.
STORE_TO_BRAND = {
    "logitech": "Logitech",
    "logitech, inc": "Logitech",
    "logitech inc": "Logitech",
    "logitech international": "Logitech",
    "logitech japan": "Logitech",
    "logitechkorea": "Logitech",
    "logitech ireland services ltd": "Logitech",
    "logicool": "Logitech",          # Logitech's name in Japan; imports sold on Amazon US
    "logitech g": "Logitech G",
    "logitechg": "Logitech G",
    "logitech for creators": "Logitech for Creators",
    "ultimate ears": "Ultimate Ears",
    "jaybird": "Jaybird",
    "saitek": "Saitek",
    "astro gaming": "ASTRO Gaming",
    "astro": "ASTRO Gaming",
    "blue microphones": "Blue Microphones",
    "blue": "Blue Microphones",
    "mevo": "Mevo",
    "loupedeck": "Loupedeck",
}
NOT_BLUE = re.compile(r"blue tiger|blue parrot|dash cam|car dvr|bluetooth headset", re.IGNORECASE)
RENEWED = re.compile(r"\(renewed\)|refurb|open box|pre-owned|\bused\b", re.IGNORECASE)
MENTIONS_COMPANY = re.compile(
    r"logitech|logicool|ultimate ears|\bue (mega)?boom|\bue wonderboom|jaybird|saitek|loupedeck|"
    r"blue yeti|blue snowball|astro gaming|astro a\d0|\bmevo\b",
    re.IGNORECASE,
)
ACCESSORY_FOR = re.compile(r"\b(for|compatible with|replacement for|fits|works with)\b[^,.;]{0,40}?(logitech|logicool|ultimate ears|\bue\b|jaybird|saitek|astro|blue yeti|blue snowball|mevo|loupedeck)", re.IGNORECASE)
GENUINE_PART = re.compile(r"^\s*(original|genuine|oem|logitech|logicool|ultimate ears|jaybird|saitek|astro|blue)\b", re.IGNORECASE)
AFTERMARKET = re.compile(r"compatible battery|\breplaces\b|khanka|ymdk|vintrons|corepad|mpf products|digital concepts|american international", re.IGNORECASE)
OTHER_MAKER = re.compile(r"creative labs|^creative|sega cd|famicom|digital concepts|ownhealer|pyle|canon|american idol|rivet|mr\. robot|e-more|antop|^hp |naki|sanag|comply|ultimate (ts|support)|\bstand\b|blue tiger|logtec|v3fx|hdmi", re.IGNORECASE)
NOT_ACQUIRED = re.compile(r"cyborg|r\.a\.t\.|mad ?catz", re.IGNORECASE)  # Mad Catz lines Logitech did not buy

# The brand named in the title, checked in this order. The store field is wrong
# on some old listings (Logitech mice filed under "Jaybird"), so the title wins.
TITLE_BRANDS = [
    ("Jaybird", re.compile(r"jay ?bird", re.IGNORECASE)),
    ("Ultimate Ears", re.compile(r"ultimate ears|\bUE[ -]?(mega|wonder|hyper|epic)?(boom|blast|roll|fits|drops|air|smart radio|mobile boombox|\d{3,4})|wonderboom|megaboom|super\.?fi|triple\.?fi", re.IGNORECASE)),
    ("ASTRO Gaming", re.compile(r"astro gaming|\bastro\b.{0,12}\bA\d0\b|mixamp", re.IGNORECASE)),
    ("Saitek", re.compile(r"saitek", re.IGNORECASE)),
    ("Mevo", re.compile(r"\bmevo\b", re.IGNORECASE)),
    ("Loupedeck", re.compile(r"loupedeck", re.IGNORECASE)),
    ("Blue Microphones", re.compile(r"blue micro?phones?|\bblue\b.{0,30}(yeti|snowball|snowflake|mikey|microphone|\bmic\b|condenser|xlr|baby bottle|spark|ember|bluebird|encore|headphones|pop filter)|\byeti\b|snowball", re.IGNORECASE)),
    ("Logitech G", re.compile(r"logi(tech|cool) ?g\b|logi(tech|cool) g\d|\bG\d{2,3}s?\b|logitech g ", re.IGNORECASE)),
    ("Logitech", re.compile(r"logitech|logicool|labtec|\bharmony\b|squeezebox|wilife", re.IGNORECASE)),
]


def brand_in_title(title: str) -> str | None:
    for brand, pattern in TITLE_BRANDS:
        if pattern.search(title):
            return brand
    return None


def classify(candidate: dict, exclude_stores: set[str]) -> tuple[str | None, str]:
    """Return (brand, '') for a product to keep, or (None, reason) for one to leave out."""
    store = candidate["store"].strip()
    brand_field = candidate["brand"].strip()
    title = candidate["title"]
    store_key = store.lower()
    title_brand = brand_in_title(title)
    accessory = bool(ACCESSORY_FOR.search(title)) and not GENUINE_PART.search(title)

    if store_key in exclude_stores or RENEWED.search(title):
        if title_brand or brand_field.lower() in STORE_TO_BRAND:
            return None, "renewed, refurbished or used unit resold by others"
        return None, "unrelated product"

    if store_key in STORE_TO_BRAND:
        if title_brand is None:
            # Many genuine listings omit the brand ("K750 Thin Solar Wireless Keyboard").
            # Keep them when the brand field agrees with the store and the title
            # does not name another maker.
            if brand_field.lower() not in STORE_TO_BRAND or OTHER_MAKER.search(title):
                return None, "company store name, but the title names another maker or no brand can be confirmed"
            title_brand = STORE_TO_BRAND[store_key]
        if accessory or AFTERMARKET.search(title):
            return None, "third-party accessory filed under a company store name"
        if store_key == "blue" and NOT_BLUE.search(title):
            return None, "unrelated product sold under a 'Blue' store name"
        if (title_brand == "Saitek" or store_key == "saitek") and NOT_ACQUIRED.search(title):
            return None, "Mad Catz product line that Logitech did not acquire"
        return title_brand, ""

    # Saitek belonged to Mad Catz until September 2016, so older Saitek listings sit in the Mad Catz store.
    if store_key == "mad catz" and title.lower().startswith("saitek") and not accessory and not NOT_ACQUIRED.search(title):
        return "Saitek", ""
    if brand_field.lower() in STORE_TO_BRAND and brand_field.lower() not in ("blue", "astro"):
        return None, "brand field names the company but the listing belongs to another store"
    if accessory:
        return None, "third-party accessory made for the company's products"
    if MENTIONS_COMPANY.search(title):
        return None, "title mentions the company but the listing belongs to another store"
    return None, "unrelated product"


def read_candidates() -> list[dict]:
    with CANDIDATES_PATH.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def review_facts(parents: set[str]) -> dict[str, dict]:
    """Variant ASINs, first and last review time and review count per parent ASIN."""
    facts: dict[str, dict] = defaultdict(lambda: {"asins": set(), "first": None, "last": None, "count": 0})
    if not CANDIDATE_REVIEWS_PATH.exists():
        return facts
    with gzip.open(CANDIDATE_REVIEWS_PATH, "rt", encoding="utf-8") as handle:
        for line in handle:
            review = json.loads(line)
            parent = review.get("parent_asin")
            if parent not in parents:
                continue
            entry = facts[parent]
            entry["asins"].add(review.get("asin") or parent)
            entry["count"] += 1
            stamp = review.get("timestamp")
            if isinstance(stamp, (int, float)) and stamp > 0:
                entry["first"] = stamp if entry["first"] is None else min(entry["first"], stamp)
                entry["last"] = stamp if entry["last"] is None else max(entry["last"], stamp)
    return facts


def as_date(milliseconds: float | None) -> str:
    if milliseconds is None:
        return ""
    return datetime.fromtimestamp(milliseconds / 1000, tz=timezone.utc).date().isoformat()


def read_storefront() -> dict[str, dict]:
    """ASIN -> {title, stores} for products seen on the live storefronts."""
    seen: dict[str, dict] = {}
    if not STOREFRONT_PATH.exists():
        return seen
    with STOREFRONT_PATH.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            entry = seen.setdefault(row["asin"], {"title": "", "stores": set()})
            if len(row["title"]) > len(entry["title"]):
                entry["title"] = row["title"]
            entry["stores"].add(row["store_url"])
    return seen


def build() -> dict:
    config = load_config()
    exclude_stores = {name.lower() for name in config["catalogue"].get("exclude_stores", [])}
    candidates = read_candidates()

    kept: dict[str, dict] = {}
    excluded: list[dict] = []
    for candidate in candidates:
        brand, reason = classify(candidate, exclude_stores)
        if brand:
            kept[candidate["parent_asin"]] = {**candidate, "brand_family": brand}
        elif reason != "unrelated product":
            excluded.append({**{k: candidate[k] for k in ("parent_asin", "title", "store", "brand")},
                             "dataset_file": candidate["file_category"], "reason": reason})

    facts = review_facts(set(kept))
    asin_to_parent = {asin: parent for parent, entry in facts.items() for asin in entry["asins"]}
    asin_to_parent.update({parent: parent for parent in kept})

    storefront = read_storefront()
    storefront_parents: dict[str, set[str]] = defaultdict(set)   # parent -> storefront ASINs
    storefront_only: dict[str, dict] = {}
    for asin, entry in storefront.items():
        parent = asin_to_parent.get(asin)
        if parent:
            storefront_parents[parent].add(asin)
        else:
            storefront_only[asin] = entry

    rows = []
    for parent, candidate in kept.items():
        entry = facts.get(parent, {"asins": set(), "first": None, "last": None, "count": 0})
        variants = sorted((entry["asins"] | storefront_parents.get(parent, set())) - {parent})
        rows.append({
            "parent_asin": parent,
            "variant_asins": " ".join(variants),
            "title": " ".join(candidate["title"].split()),
            "category": candidate["main_category"] or candidate["file_category"],
            "url": f"https://www.amazon.com/dp/{parent}",
            "first_review_date": as_date(entry["first"]),
            "last_review_date": as_date(entry["last"]),
            "found_in": "dataset+storefront" if parent in storefront_parents else "dataset",
            "brand": candidate["brand_family"],
            "store": candidate["store"],
            "dataset_file": candidate["file_category"],
            "dataset_reviews": entry["count"],
        })
    for asin, entry in storefront_only.items():
        rows.append({
            "parent_asin": asin, "variant_asins": "", "title": entry["title"], "category": "",
            "url": f"https://www.amazon.com/dp/{asin}", "first_review_date": "", "last_review_date": "",
            "found_in": "storefront", "brand": "", "store": "", "dataset_file": "", "dataset_reviews": 0,
        })
    rows.sort(key=lambda row: (-row["dataset_reviews"], row["parent_asin"]))

    parents = [row["parent_asin"] for row in rows]
    if len(parents) != len(set(parents)):
        raise RuntimeError("products.csv would repeat a parent ASIN; this is a bug")

    PRODUCTS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with PRODUCTS_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=PRODUCT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    excluded.sort(key=lambda row: (row["reason"], row["store"], row["parent_asin"]))
    with EXCLUDED_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=EXCLUDED_FIELDS)
        writer.writeheader()
        writer.writerows(excluded)

    return {
        "candidates": len(candidates), "rows": rows, "excluded": excluded,
        "storefront_seen": len(storefront), "storefront_run": STOREFRONT_PATH.exists(),
        "reviews_scanned": CANDIDATE_REVIEWS_PATH.exists(),
    }


def write_report(result: dict) -> None:
    rows, excluded = result["rows"], result["excluded"]
    in_dataset = [row for row in rows if row["found_in"] != "storefront"]
    both = [row for row in rows if row["found_in"] == "dataset+storefront"]
    store_only = [row for row in rows if row["found_in"] == "storefront"]
    with_reviews = [row for row in in_dataset if row["dataset_reviews"]]
    total_reviews = sum(row["dataset_reviews"] for row in rows)
    by_brand = Counter(row["brand"] or "(storefront only)" for row in rows)
    reviews_by_brand = Counter()
    for row in rows:
        reviews_by_brand[row["brand"] or "(storefront only)"] += row["dataset_reviews"]
    by_file = Counter(row["dataset_file"] or "(storefront only)" for row in rows)
    reasons = Counter(row["reason"] for row in excluded)

    lines = [
        "# Phase 1: product catalogue",
        "",
        "Written by `uv run python -m tone_signal.catalogue`. Re-run it to refresh this file.",
        "",
        "## How to read the files",
        "",
        "- A **parent ASIN** is Amazon's ID for a product; a **variant ASIN** is the ID of one colour or size of it. Variants listed are only those seen in the dataset's reviews, so a blank cell means none was seen.",
        "- **found_in** says which source listed the product. **brand** is the brand named in the title and can differ from **store**, which is wrong on some old listings.",
        "- **dataset_reviews** and the first and last review dates cover the whole dataset back to 1999, before the study window is applied.",
        "- The **url** is built from the parent ASIN and has not been opened.",
        "- A **near-miss** is a listing that mentions the company but was left out, for example a third-party case.",
        "",
        "## Counts",
        "",
        f"- Products in `data/products.csv`: **{len(rows):,}** (one row per parent ASIN, no repeats)",
        f"- Found in the dataset: {len(in_dataset):,}, of which {len(with_reviews):,} have at least one dataset review",
        f"- Dataset reviews attached to these products: {total_reviews:,}",
        f"- Candidates examined: {result['candidates']:,}; near-misses left out: {len(excluded):,} (listed in `data/products_excluded.csv`)",
        "",
        "| Brand | Products | Dataset reviews |",
        "|---|---|---|",
        *[f"| {brand} | {count:,} | {reviews_by_brand[brand]:,} |" for brand, count in by_brand.most_common()],
        "",
        "| Dataset file | Products |",
        "|---|---|",
        *[f"| {name} | {count:,} |" for name, count in by_file.most_common()],
        "",
        "## Gaps",
        "",
        "### Products found in only one source",
        "",
    ]
    if result["storefront_run"]:
        lines += [
            f"- Live storefront products seen: {result['storefront_seen']:,}",
            f"- In both the dataset and the storefront: {len(both):,}",
            f"- In the dataset only: {len(in_dataset) - len(both):,}. Expected to be large: the dataset reaches back to the 1990s and most old products are no longer on the storefront.",
            f"- On the storefront only: {len(store_only):,}. These are products the dataset does not have, mostly launched after its September 2023 cut-off. Their parent ASIN is not known yet, so the ASIN shown on the storefront stands in for it until Phase 3 opens the product page.",
        ]
    else:
        lines += [
            "- **The live storefront could not be collected.** Amazon refused the browser the collector uses (ASSUMPTIONS.md A3), so every product is \"dataset only\".",
            "- Missing as a result: products launched after about September 2023, and products the dataset never saw a review for.",
        ]
    lines += [
        "",
        "### Lookalike and near-miss products left out",
        "",
        "| Reason | Products |",
        "|---|---|",
        *[f"| {reason} | {count:,} |" for reason, count in reasons.most_common()],
        "",
        "### Limits of the dataset that cannot be fixed here",
        "",
        "- About a quarter of reviewed products in the dataset have no description record. A Logitech product in that group cannot be recognised, because the review rows carry no title or brand.",
        "- Products are matched by the listing's store name. A genuine product listed under an unusual store name is missed unless the name is in `STORE_TO_BRAND` in `catalogue.py`.",
    ]
    if not result["reviews_scanned"]:
        lines += ["- **The review files have not been scanned yet**, so variant ASINs and review dates are empty."]
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    if not CANDIDATES_PATH.exists():
        print("STOP: run the metadata scan first: uv run python -m tone_signal.catalogue_scan")
        return 2
    result = build()
    write_report(result)
    rows = result["rows"]
    print(f"products.csv: {len(rows):,} products, {sum(r['dataset_reviews'] for r in rows):,} dataset reviews")
    print(f"products_excluded.csv: {len(result['excluded']):,} near-misses")
    print(f"report: {REPORT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
