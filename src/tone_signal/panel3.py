"""Third test (rules3.md): product lists, the review sample, the model check and the scoring runs.

  uv run python -m tone_signal.panel3 products           writes data/phase10_products.csv from titles and categories
  uv run python -m tone_signal.panel3 sample             writes the star averages and the sample plan
  uv run python -m tone_signal.panel3 check --dry-run    the 50-review check set: what it would cost
  uv run python -m tone_signal.panel3 check              scores the check set again and compares
  uv run python -m tone_signal.panel3 score --limit 10 --dry-run
  uv run python -m tone_signal.panel3 score --limit 10   the next 10 unscored reviews in the plan (--all for the rest)

Scoring goes through score.run, so the spending caps, the ledger, the retry limits and the single-run lock
are the same as for Logitech. The sampled review text stays in data/interim/, which is never committed.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import heapq
import json
import re
import statistics
import sys
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from datetime import date, datetime, timezone
from pathlib import Path

from tone_signal import backtest3 as b3
from tone_signal import rubric
from tone_signal.backtest2 import write_rows
from tone_signal.historical import clean_text, review_key
from tone_signal.settings import ROOT, SetupError, get_gateway_key, load_config

PER_QUARTER = 250                                      # fixed before scoring, never raised (rules3.md)
RAW = ROOT / "data" / "raw"
SAMPLE_TEXT_PATH = ROOT / "data" / "interim" / "phase10_sample_reviews.csv"
CHECK_SCORES_PATH = ROOT / "data" / "phase10_check_scores.csv"
CHECK_RESULT_PATH = ROOT / "data" / "phase10_check.json"
CATEGORIES = ["Electronics", "Video_Games", "Office_Products", "Cell_Phones_and_Accessories", "Musical_Instruments"]
STORES = {"turtle beach": "Turtle Beach", "roccat": "Turtle Beach", "gopro": "GoPro", "garmin": "Garmin",
          "nintendo": "Nintendo", "pilot": "Pilot", "brother": "Brother", "nikon": "Nikon", "spigen": "Spigen",
          "koss": "Koss", "roku": "Roku", "fitbit": "Fitbit", "arlo": "Arlo"}
COUNTS_FROM = {"roccat": "2019-06-01"}                 # the day after Turtle Beach bought it

# Garmin: families its 10-Ks for fiscal 2014 to 2022 list under Fitness, against those listed under another segment.
# A title naming a family of each kind (a strap that fits both, for example) is left out.
GARMIN_FITNESS = re.compile(
    r"forerunner|\bfr ?\d{2,3}\b|vivo ?(fit|smart|active|move|sport|ki)|\bvenu\b|\blily\b|\bswim\b|\bedge\b(?![- ]to[- ]edge)"
    r"|\bvaria\b|\bvector\b|\brally\b|\btacx\b|\bindex\b|smart scale|\bhrm\b|heart rate (monitor|strap|sensor)|chest strap"
    r"|cadence|speed sensor|foot pod|running dynamics")
GARMIN_OTHER = re.compile(
    r"f.?nix|\bepix\b|instinct|tactix|enduro|descent|\bmarq\b|approach|golf|etrex|oregon|montana|colorado|dakota|gpsmap"
    r"|inreach|foretrex|\brino\b|\bastro\b|\balpha\b|\bdelta\b|barklimiter|\bdog\b|quatix|\bd2\b|virb|n.?vi\b|drive|d.?zl\b"
    r"|z.?mo\b|dash ?cam|striker|\becho|chartplotter|fish ?finder|marine|backup camera|\brv\b|truck")
NIKON_OUT = re.compile(
    r"binocular|monocular|fieldscope|spotting|riflescope|\bscopes?\b|range ?finder|\blaser|reticle|microscope|\bscanner"
    r"|coolscan|film strip holder|slide feeder|\b\d{1,2} ?x ?\d{2}\b|aculon|prostaff|monarch|trailblazer|buckmaster|travelite")
# "Video Surveillance" is there because Amazon files a Dropcam security camera under the store name Nikon.
NIKON_OUT_CATEGORIES = {"Binoculars & Scopes", "Binocular Accessories", "Scanners & Accessories", "Video Surveillance"}
NIKON_IN = re.compile(r"nikon|nikkor|coolpix|camera|\blens")
BROTHER_CATEGORIES = {"Printers & Accessories", "Label Makers", "Labeling Tapes", "Labels & Stickers", "Scanners & Accessories"}
BROTHER_IN = re.compile(r"printer|\bmfc|\bdcp|\bhl-?\w?\d|label|p-?touch|\bpt-?\w?\d|\bql-?\d|toner|\bink\b|\bdrum\b|scanner|\btze|fuser|all-in-one")
BROTHER_OUT = re.compile(
    r"typewriter|correct|daisy|sewing|embroider|scanncut|intellifax|\bfax-?\d|fax machine|personal fax|laser fax"
    r"|powerpayless|compatible (with )?brother|replacement for brother")


def plain(text: str) -> str:
    """Lower case without accents, so fēnix and vívofit can be matched."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).lower()


def company_of(product: dict) -> tuple[str, str] | None:
    """(company, first day its reviews count) for a product that counts, else None. Uses store, title and categories only."""
    store = (product.get("store") or "").strip().lower()
    company = STORES.get(store)
    title, categories = plain(product.get("title") or ""), product.get("categories") or []
    if company is None or "(renewed" in title or "amazon renewed" in title:
        return None
    if company == "Garmin" and (not GARMIN_FITNESS.search(title) or GARMIN_OTHER.search(title)):
        return None
    if company == "Nikon":
        if NIKON_OUT.search(title) or NIKON_OUT_CATEGORIES & set(categories):
            return None
        if "Camera & Photo" not in categories and product.get("main_category") != "Camera & Photo" and not NIKON_IN.search(title):
            return None
    if company == "Brother":
        if BROTHER_OUT.search(title) or "Fax Machines" in categories or "Typewriters" in categories:
            return None
        if not BROTHER_CATEGORIES & set(categories) and not BROTHER_IN.search(title):
            return None
    return company, COUNTS_FROM.get(store, "")


# ---------- the product list ----------

def _scan_products(category: str) -> list[dict]:
    names = [f'"{s}"' for s in STORES]
    found = []
    with gzip.open(RAW / f"meta_{category}.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            if not any(name in line.lower() for name in names):
                continue
            product = json.loads(line)
            match = company_of(product)
            if match:
                found.append({"parent_asin": product["parent_asin"], "company": match[0], "counts_from": match[1],
                              "store": (product.get("store") or "").strip(), "title": " ".join((product.get("title") or "").split())[:150],
                              "category": " > ".join((product.get("categories") or [])[1:]), "category_file": category})
    return found


def build_products() -> int:
    with ProcessPoolExecutor(len(CATEGORIES)) as pool:
        found = [row for rows in pool.map(_scan_products, CATEGORIES) for row in rows]
    unique: dict[str, dict] = {}
    for row in found:
        if unique.setdefault(row["parent_asin"], row)["company"] != row["company"]:
            raise SetupError(f"product {row['parent_asin']} matches two companies")
    rows = sorted(unique.values(), key=lambda r: (b3.COMPANIES.index(r["company"]), r["parent_asin"]))
    write_rows(rows, b3.PRODUCTS_PATH)
    for company in b3.COMPANIES:
        print(f"{company}: {sum(r['company'] == company for r in rows):,} products")
    return 0


# ---------- the reviews ----------

def quarter_of(day: date) -> str:
    return f"{day.year}Q{(day.month - 1) // 3 + 1}"


def read_review(review: dict, products: dict[str, tuple[str, str]], wanted: set[tuple[str, str]]) -> dict | None:
    """The review as a row, or None. The same basic checks as the first test: a date, 1 to 5 stars, some text."""
    product, stamp, rating = products.get(review.get("parent_asin")), review.get("timestamp"), review.get("rating")
    if product is None or not isinstance(stamp, (int, float)) or stamp <= 0:
        return None
    day = datetime.fromtimestamp(stamp / 1000, tz=timezone.utc).date()
    cell = (product[0], quarter_of(day))
    if cell not in wanted or day.isoformat() < product[1] or not isinstance(rating, (int, float)) or not 1 <= rating <= 5:
        return None
    title, text = clean_text(review.get("title")), clean_text(review.get("text"))
    if not title and not text:
        return None
    key = review_key(str(review.get("user_id", "")), review.get("asin") or review["parent_asin"], int(stamp))
    return {"review_key": key, "company": cell[0], "quarter": cell[1], "rating": int(rating), "title": title, "text": text}


def wanted_cells() -> set[tuple[str, str]]:
    return {(c, q) for c in b3.COMPANIES for q in b3.needed_review_quarters(c)}


PARENT = re.compile(r'"parent_asin": ?"([^"]+)"')


def _scan_reviews(args: tuple[str, dict]) -> tuple[list[tuple], list[dict]]:
    """Every counted review as (key, company, quarter, stars), and the lowest keys of each cell with their text."""
    category, products = args
    wanted, seen, light, lowest = wanted_cells(), set(), [], {}
    with gzip.open(RAW / f"{category}.jsonl.gz", "rt", encoding="utf-8") as handle:
        for line in handle:
            match = PARENT.search(line)
            if match and match[1] not in products:
                continue
            row = read_review(json.loads(line), products, wanted)
            if row is None or row["review_key"] in seen:
                continue
            seen.add(row["review_key"])
            light.append((row["review_key"], row["company"], row["quarter"], row["rating"]))
            heap = lowest.setdefault((row["company"], row["quarter"]), [])
            item = (-int(row["review_key"], 16), row["review_key"], row)
            if len(heap) < PER_QUARTER:
                heapq.heappush(heap, item)
            elif item[0] > heap[0][0]:
                heapq.heapreplace(heap, item)
    return light, [item[2] for heap in lowest.values() for item in heap]


def build_sample() -> int:
    products = {r["parent_asin"]: (r["company"], r["counts_from"]) for r in b3._rows(b3.PRODUCTS_PATH)}
    with ProcessPoolExecutor(len(CATEGORIES)) as pool:
        parts = list(pool.map(_scan_reviews, [(c, products) for c in CATEGORIES]))
    everyone: dict[str, tuple] = {}
    texts: dict[str, dict] = {}
    for light, kept in parts:
        for item in light:
            everyone.setdefault(item[0], item)
        for row in kept:
            texts.setdefault(row["review_key"], row)
    cells: dict[tuple[str, str], list[tuple]] = {cell: [] for cell in wanted_cells()}
    for key, company, quarter, rating in everyone.values():
        cells[company, quarter].append((key, rating))
    stars, rounds = [], []
    for company in b3.COMPANIES:
        for quarter in b3.needed_review_quarters(company):
            reviews = sorted(cells[company, quarter])
            stars.append({"company": company, "quarter": quarter, "reviews": len(reviews),
                          "mean_rating": f"{statistics.fmean(r for _, r in reviews):.8f}" if reviews else ""})
            rounds += [(place, key, company, quarter) for place, (key, _) in enumerate(reviews[:PER_QUARTER])]
    # Round by round: every company-quarter's 1st pick, then every 2nd pick. Any early stop covers all of them evenly.
    rounds.sort()
    plan = [{"order": n, "review_key": key, "company": company, "quarter": quarter}
            for n, (_, key, company, quarter) in enumerate(rounds, 1)]
    write_rows(stars, b3.STARS_PATH)
    write_rows(plan, b3.PLAN_PATH)
    SAMPLE_TEXT_PATH.parent.mkdir(parents=True, exist_ok=True)
    write_rows([{"quarter_order": row["order"], **texts[row["review_key"]]} for row in plan], SAMPLE_TEXT_PATH)
    print(f"{len(everyone):,} reviews counted; {len(plan):,} sampled from {len(stars)} company-quarters")
    for company in b3.COMPANIES:
        counts = [r["reviews"] for r in stars if r["company"] == company]
        print(f"{company}: {sum(counts):,} reviews, smallest quarter {min(counts):,}, median {statistics.median(counts):,.0f}")
    return 0


# ---------- the model check and scoring ----------

def compare_check(baseline: list[dict], scores: dict[str, dict], alarm: float) -> dict:
    missing = [row["review_key"] for row in baseline if row["review_key"] not in scores]
    if missing:
        raise SetupError(f"{len(missing)} of the {len(baseline)} check reviews have no usable new score. Run the check again.")
    moves = [float(scores[row["review_key"]]["tone"]) - float(row["baseline_tone"]) for row in baseline]
    moved = statistics.fmean(moves)
    return {"reviews": len(moves), "mean_tone_moved_by": round(moved, 4),
            "mean_move_ignoring_direction": round(statistics.fmean(abs(m) for m in moves), 4),
            "alarm": alarm, "passed": abs(moved) <= alarm}


def require_check(model: str, version: str) -> None:
    if not CHECK_RESULT_PATH.exists():
        raise SetupError("run the 50-review check first: python -m tone_signal.panel3 check")
    result = json.loads(CHECK_RESULT_PATH.read_text(encoding="utf-8"))
    if not result["passed"] or (result["model"], result["rubric_version"]) != (model, version):
        raise SetupError("the 50-review check did not pass for this model and rubric, so nothing more is scored.")


def require_committed(paths: list[Path]) -> None:
    from tone_signal.backtest2 import _git
    for path in paths:
        relative = path.relative_to(ROOT).as_posix()
        if _git("ls-files", "--error-unmatch", relative).returncode != 0 or _git("diff", "--quiet", "HEAD", "--", relative).returncode != 0:
            raise SetupError(f"{relative} must be committed before any review is scored.")


def score_reviews(args: argparse.Namespace) -> int:
    from tone_signal import score
    from tone_signal.checks import read_check_set
    from tone_signal.compare import read_jev
    from tone_signal.spend import RunLock
    config, calibration = load_config(), score.load_calibration()
    model, version = config["jev"]["model"], rubric.RUBRIC_VERSION
    checking = args.command == "check"
    if checking:
        baseline = read_check_set()
        if {(r["model"], r["rubric_version"]) for r in baseline} != {(model, version)}:
            raise SetupError("the check set was scored with another model or rubric.")
        keys, path, source = [r["review_key"] for r in baseline], CHECK_SCORES_PATH, score.REVIEWS_PATH
    else:
        keys, path, source = [r["review_key"] for r in b3._rows(b3.PLAN_PATH)], b3.SCORES_PATH, SAMPLE_TEXT_PATH
    already = score.read_scored(model, version, path)
    reviews = score.pick_next(None if checking or args.all else args.limit, score.iter_reviews(source), already, keys)
    score.dry_run(reviews, config, calibration, len(already & set(keys)))
    if args.dry_run:
        return 0
    if not checking:
        require_check(model, version)
        require_committed([ROOT / "rules3.md", b3.PRODUCTS_PATH, b3.PLAN_PATH, b3.STARS_PATH, b3.READABLE_PATH])
    stopped = ""
    if reviews:
        key = get_gateway_key()
        print("\nSending...", flush=True)
        with RunLock():
            summary = score.run(reviews, config, key, calibration, scores_path=path)
        if len(reviews) <= 10:
            score.print_table(summary)
        stopped = summary["stopped"]
        print(f"\nrequests sent {summary['requests_sent']:,}, failed {summary['requests_failed']:,}, reviews scored {summary['scored']:,}, "
              f"declined {summary['refused']:,}, rejected {summary['rejected']:,}" + (f"\nSTOPPED: {stopped}" if stopped else ""))
    if checking and not stopped:
        result = compare_check(baseline, read_jev(model, version, path), config["signal"]["check_set_drift_alarm"])
        result |= {"model": model, "rubric_version": version, "checked_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
        CHECK_RESULT_PATH.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(result, indent=2))
    return 1 if stopped else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("products")
    commands.add_parser("sample")
    commands.add_parser("check").add_argument("--dry-run", action="store_true")
    scoring = commands.add_parser("score")
    scoring.add_argument("--dry-run", action="store_true")
    amount = scoring.add_mutually_exclusive_group(required=True)
    amount.add_argument("--limit", type=int)
    amount.add_argument("--all", action="store_true")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        if args.command == "products":
            return build_products()
        if args.command == "sample":
            return build_sample()
        if args.command == "score" and args.limit is not None and args.limit < 1:
            raise SetupError("--limit must be 1 or more.")
        return score_reviews(args)
    except SetupError as problem:
        print(f"\nSTOP: {problem}")
        return 2


if __name__ == "__main__":
    sys.exit(main())
