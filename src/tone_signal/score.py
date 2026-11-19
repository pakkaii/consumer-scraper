"""Scores reviews with Jev, under the spend controls. Always dry-run first.

  uv run python -m tone_signal.score --sample ten --dry-run     what would be sent, and the estimated cost
  uv run python -m tone_signal.score --sample one --show-raw    one review, printing the raw request and reply
  uv run python -m tone_signal.score --sample ten               the 10-review test
  uv run python -m tone_signal.score --limit 200                the next 200 unscored reviews

What it guarantees (see spend.py for the caps):
- the three caps are checked before every request, retries included, and the
  run stops cleanly with everything so far saved;
- every request that is sent gets a ledger row, written before the reply is interpreted;
- a review already scored with the same model and rubric version is skipped;
- a failed request is retried at most twice, after a pause; five failures in a row stop the run;
- a 401, 402, 403, 404 or "no providers available" reply stops the run with no retry;
- at most the first 4,000 characters of a review are sent, and cut reviews are marked;
- the run stops if Vercel's cost figures and ours drift apart by more than the configured share;
- only one run can be active at a time.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from tone_signal import jev, rubric
from tone_signal.historical import REVIEWS_PATH
from tone_signal.sample import read_plan
from tone_signal.settings import ROOT, SetupError, get_gateway_key, load_config
from tone_signal.spend import CapReached, RunLock, SpendGuard, cost_usd, has_paid_request

SCORES_PATH = ROOT / "data" / "scores.csv"
CALIBRATION_PATH = ROOT / "data" / "spend_calibration.json"
SCORE_FIELDS = [
    "review_key", "model", "rubric_version", "scored_at_utc", "tone_position", "tone", "tone_confidence",
    "reason", "reason_confidence", "seller_probability", "seller_or_shipping_only", "seller_confidence",
    "input_tokens", "cost_usd", "truncated", "refused", "answered_by", "generation_id",
]
# Starting guesses, replaced by measured values in data/spend_calibration.json after the first run of 5 or more.
DEFAULT_CALIBRATION = {"chars_per_token": 4.0, "overhead_tokens": 800, "vercel_ratio": 1.0}
LENGTH_BANDS = {"short": (0, 150), "medium": (150, 800), "long": (800, 10**9)}
# The 10-review test: every star rating twice, and short, medium and long text each at least three times.
TEN_PLAN = [(1, "short"), (1, "long"), (2, "medium"), (2, "short"), (3, "long"),
            (3, "medium"), (4, "short"), (4, "long"), (5, "medium"), (5, "long")]
RETRY_WAITS = (2.0, 8.0)          # seconds before the first and second retry
MAX_RETRY_AFTER = 60.0            # a rate limit asking for longer than this stops the run
MAX_REJECTED_IN_A_ROW = 3         # this many reviews rejected in a row means the rubric is the problem
GAP_CHECK_AFTER = 5               # compare Vercel's cost figures with ours once this many requests succeeded


def load_calibration(path: Path = CALIBRATION_PATH) -> dict:
    values = dict(DEFAULT_CALIBRATION)
    if path.exists():
        values.update(json.loads(path.read_text(encoding="utf-8")))
    return values


def estimate_tokens(text_input: str, calibration: dict) -> int:
    """Rough input tokens for one request: the review's characters plus the fixed rubric text."""
    return int(len(text_input) / calibration["chars_per_token"] + calibration["overhead_tokens"])


def fit_calibration(results: list[dict], previous: dict) -> dict | None:
    """Measured tokens = characters / chars_per_token + overhead, fitted by least squares."""
    points = [(r["chars"], r["row"]["input_tokens"]) for r in results if r["row"]["input_tokens"]]
    if len(points) < 5 or len({chars for chars, _ in points}) < 2:
        return None
    n = len(points)
    mean_x, mean_y = sum(x for x, _ in points) / n, sum(y for _, y in points) / n
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / sum((x - mean_x) ** 2 for x, _ in points)
    if slope <= 0:
        return None
    return {**previous, "chars_per_token": round(1 / slope, 3), "overhead_tokens": round(mean_y - slope * mean_x),
            "measured_on_reviews": n, "measured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def read_scored(model: str, version: str, path: Path = SCORES_PATH) -> set[str]:
    """Review keys already scored with this model and rubric version."""
    if not path.exists():
        return set()
    with path.open(encoding="utf-8", newline="") as handle:
        return {row["review_key"] for row in csv.DictReader(handle)
                if row["model"] == model and row["rubric_version"] == version}


def iter_reviews(path: Path = REVIEWS_PATH):
    csv.field_size_limit(10**8)
    with path.open(encoding="utf-8", newline="") as handle:
        yield from csv.DictReader(handle)


def pick_sample(kind: str, reviews) -> list[dict]:
    """The fixed 10-review test set (or one of them). Lowest review key wins each slot, so it never changes."""
    plan = TEN_PLAN if kind == "ten" else TEN_PLAN[2:3]
    best: dict[tuple[int, str], dict] = {}
    for review in reviews:
        length = len(review["text"])
        for star, band in set(plan):
            low, high = LENGTH_BANDS[band]
            if int(review["rating"]) == star and low <= length < high:
                current = best.get((star, band))
                if current is None or review["review_key"] < current["review_key"]:
                    best[(star, band)] = review
    return [best[slot] for slot in plan if slot in best]


def pick_next(limit: int | None, reviews, already: set[str], plan: list[str] | None = None) -> list[dict]:
    """The next unscored reviews, in sample-plan order (see sample.py). Without a plan: review-key order."""
    if plan is None:
        waiting = {review["review_key"]: review for review in reviews if review["review_key"] not in already}
        wanted = sorted(waiting)
    else:
        wanted = [key for key in dict.fromkeys(plan) if key not in already]
        if limit is not None:
            wanted = wanted[:limit]
        needed = set(wanted)
        waiting = {review["review_key"]: review for review in reviews if review["review_key"] in needed}
        wanted = [key for key in wanted if key in waiting]
    ordered = [waiting[key] for key in wanted]
    return ordered if limit is None else ordered[:limit]


def append_score(row: dict, path: Path = SCORES_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    is_new = not path.exists() or path.stat().st_size == 0
    with path.open("a", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SCORE_FIELDS)
        if is_new:
            writer.writeheader()
        writer.writerow(row)


def score_row(review_key: str, model: str, scored: jev.Scored, usage: jev.Usage, cost, truncated: bool) -> dict:
    probability = scored.seller_probability
    return {
        "review_key": review_key, "model": model, "rubric_version": rubric.RUBRIC_VERSION,
        "scored_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tone_position": scored.tone_position, "tone": scored.tone, "tone_confidence": scored.tone_confidence,
        "reason": scored.reason, "reason_confidence": scored.reason_confidence,
        "seller_probability": probability,
        "seller_or_shipping_only": "" if probability is None else ("true" if probability >= 0.5 else "false"),
        # The yes/no answer has no confidence of its own; distance from 50% stands in for it.
        "seller_confidence": "" if probability is None else round(abs(probability - 0.5) * 2, 4),
        "input_tokens": usage.input_tokens, "cost_usd": f"{cost:.9f}",
        "truncated": "true" if truncated else "false", "refused": " ".join(scored.refused),
        "answered_by": usage.answered_by, "generation_id": usage.generation_id,
    }


def dry_run(reviews: list[dict], config: dict, calibration: dict, skipped: int) -> None:
    jev_config, spend_config = config["jev"], config["spend"]
    inputs = [rubric.review_input(r["title"], r["text"], jev_config["max_review_chars"]) for r in reviews]
    tokens = [estimate_tokens(text, calibration) for text, _ in inputs]
    cut = sum(1 for _, was_cut in inputs if was_cut)
    total_cost = cost_usd(sum(tokens), 0, jev_config) * Decimal(str(calibration["vercel_ratio"]))
    guard = SpendGuard(spend_config, jev_config)
    measured = "measured" if "measured_on_reviews" in calibration else "a starting guess, not yet measured"
    print("DRY RUN: nothing is sent.")
    print(f"  model               {jev_config['model']}   rubric {rubric.RUBRIC_VERSION}")
    print(f"  reviews to score    {len(reviews):,}  (already scored and skipped: {skipped:,}; cut to {jev_config['max_review_chars']:,} characters: {cut:,})")
    print(f"  estimated tokens    {sum(tokens):,}  (about {sum(tokens) // max(len(tokens), 1):,} per review; {measured})")
    print(f"  estimated cost      ${total_cost:.6f}  (one request per review; retries would add to it)")
    print(f"  caps                {guard.max_calls:,} requests per run, ${guard.max_usd_run} per run, ${guard.max_usd_project} for the project")
    print(f"  spent so far        ${guard.usd_project:.6f} over {guard.calls_project:,} requests (from the ledger)")
    if len(reviews) > guard.max_calls:
        print(f"  NOTE  the run would stop at {guard.max_calls:,} requests (max_calls_per_run); the rest wait for the next run.")
    if total_cost > guard.max_usd_run:
        print(f"  NOTE  the run would stop when it reaches ${guard.max_usd_run} (max_usd_per_run).")
    if guard.usd_project + total_cost > guard.max_usd_project:
        print(f"  NOTE  the run would stop when project spend reaches ${guard.max_usd_project} (max_usd_project).")


def run(reviews: list[dict], config: dict, key: str, calibration: dict, show_raw: bool = False,
        guard: SpendGuard | None = None, scores_path: Path = SCORES_PATH) -> dict:
    """Score the given reviews. Returns a summary; everything is saved as it goes."""
    jev_config, spend_config = config["jev"], config["spend"]
    guard = guard or SpendGuard(spend_config, jev_config)
    max_attempts = 1 + int(spend_config["max_retries_per_request"])
    max_failures_in_a_row = int(spend_config["max_consecutive_failures"])
    max_gap = Decimal(str(spend_config.get("max_estimate_gap", 0.20)))
    model, version = jev_config["model"], rubric.RUBRIC_VERSION
    summary = {"requests_sent": 0, "requests_failed": 0, "scored": 0, "refused": 0, "rejected": 0,
               "stopped": "", "results": []}

    guard.check_writable()
    try:
        scores_path.parent.mkdir(parents=True, exist_ok=True)
        with scores_path.open("a", encoding="utf-8"):
            pass
    except OSError:
        raise SetupError(f"Cannot write to {scores_path.name}. Close it if it is open in another program.") from None

    failures_in_a_row = 0
    rejected_in_a_row = 0
    successes = 0

    def stop(reason: str) -> dict:
        summary["stopped"] = reason
        return summary

    for review in reviews:
        review_key = review["review_key"]
        text_input, truncated = rubric.review_input(review["title"], review["text"], jev_config["max_review_chars"])
        body = jev.build_request(model, text_input)
        estimate = estimate_tokens(text_input, calibration)
        for attempt in range(1, max_attempts + 1):
            try:
                guard.check(estimate)
            except CapReached as cap:
                return stop(f"cap reached: {cap}")
            summary["requests_sent"] += 1
            try:
                reply = jev.send(jev_config["endpoint"], key, body)
            except jev.StopRun as refusal:
                guard.record(review_key, model, version, attempt, "stopped", note=str(refusal),
                             estimated_input_tokens=estimate if refusal.maybe_billed else 0)
                summary["requests_failed"] += 1
                return stop(f"Jev refused: {refusal}")
            except jev.SkipReview as rejection:
                guard.record(review_key, model, version, attempt, "rejected", note=str(rejection))
                append_score(score_row(review_key, model, jev.Scored(refused=["input rejected"]), jev.Usage(), Decimal(0), truncated), scores_path)
                summary["rejected"] += 1
                rejected_in_a_row += 1
                if rejected_in_a_row >= MAX_REJECTED_IN_A_ROW:
                    return stop(f"{MAX_REJECTED_IN_A_ROW} reviews rejected in a row (last: {rejection})")
                break
            except jev.RequestFailed as failure:
                guard.record(review_key, model, version, attempt, "failed", note=str(failure),
                             estimated_input_tokens=estimate if failure.maybe_billed else 0)
                summary["requests_failed"] += 1
                failures_in_a_row += 1
                if failures_in_a_row >= max_failures_in_a_row:
                    return stop(f"{max_failures_in_a_row} failures in a row (last: {failure})")
                if failure.retry_after is not None and failure.retry_after > MAX_RETRY_AFTER:
                    return stop(f"Jev asked for a {failure.retry_after:.0f}-second pause (rate limit); try again later")
                if attempt < max_attempts:
                    time.sleep(failure.retry_after or RETRY_WAITS[min(attempt - 1, len(RETRY_WAITS) - 1)])
                continue

            # A reply came back. The ledger row is written first, from the cost fields only.
            usage = jev.read_usage(reply)
            if usage.input_tokens == 0:
                guard.record(review_key, model, version, attempt, "ok-no-token-count", estimated_input_tokens=estimate,
                             gateway_cost=usage.gateway_cost, generation_id=usage.generation_id,
                             note="reply reported no tokens, so cost cannot be tracked")
                return stop("a reply came back without a token count, so spend cannot be tracked")
            cost = guard.record(review_key, model, version, attempt, "ok", usage.input_tokens, usage.output_tokens,
                                usage.gateway_cost, usage.generation_id, estimated_input_tokens=estimate)
            if show_raw:
                print("REQUEST sent to", jev_config["endpoint"])
                print(json.dumps(body, indent=2, ensure_ascii=False))
                print("\nRESPONSE")
                print(json.dumps(reply, indent=2, ensure_ascii=False))
            try:
                scored = jev.parse_answers(reply)
            except jev.RequestFailed as unusable:
                summary["requests_failed"] += 1
                failures_in_a_row += 1
                if failures_in_a_row >= max_failures_in_a_row:
                    return stop(f"{max_failures_in_a_row} failures in a row (last: {unusable})")
                if attempt < max_attempts:
                    time.sleep(RETRY_WAITS[min(attempt - 1, len(RETRY_WAITS) - 1)])
                continue
            failures_in_a_row = 0
            rejected_in_a_row = 0
            successes += 1
            row = score_row(review_key, model, scored, usage, cost, truncated)
            append_score(row, scores_path)
            summary["scored"] += 1
            summary["refused"] += 1 if scored.refused else 0
            summary["results"].append({"review": review, "row": row, "chars": len(text_input)})
            gap = guard.gateway_gap()
            if successes >= GAP_CHECK_AFTER and gap is not None and gap > max_gap:
                return stop(f"Vercel's cost figures differ from ours by {gap:.0%}, more than the {max_gap:.0%} allowed "
                            f"(ours ${guard.computed_this_run:.6f}, Vercel's ${guard.gateway_this_run:.6f})")
            break
    return summary


def print_table(summary: dict) -> None:
    print(f"\n{'stars':>5} {'chars':>6} {'tone':>6} {'conf':>5}  {'reason':<24} {'conf':>5} {'seller?':<10} {'tokens':>6} {'cost $':>11}  excerpt")
    total_tokens, total_cost = 0, Decimal(0)

    def two(value) -> str:
        return "" if value is None else f"{value:.2f}"

    for result in summary["results"]:
        review, row = result["review"], result["row"]
        excerpt = " ".join((review["title"] + ": " + review["text"]).split())[:60]
        seller = row["seller_or_shipping_only"] + ("" if row["seller_probability"] is None else f" {row['seller_probability']:.2f}")
        tone = "refused" if row["tone"] is None else f"{row['tone']:+.2f}"
        print(f"{review['rating']:>5} {result['chars']:>6} {tone:>6} {two(row['tone_confidence']):>5}  {str(row['reason']):<24} "
              f"{two(row['reason_confidence']):>5} {seller:<10} {row['input_tokens']:>6} {row['cost_usd']:>11}  {excerpt}")
        total_tokens += row["input_tokens"]
        total_cost += Decimal(row["cost_usd"])
    print(f"{'TOTAL':>5} {'':>6} {'':>6} {'':>5}  {'':<24} {'':>5} {'':<10} {total_tokens:>6} {total_cost:>11.9f}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Score reviews with Jev under the spend controls.")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--sample", choices=["one", "ten"], help="the fixed test reviews")
    group.add_argument("--limit", type=int, help="score the next N unscored reviews in the sample plan")
    group.add_argument("--all", action="store_true", help="score every unscored review in the sample plan (still stops at the caps)")
    parser.add_argument("--dry-run", action="store_true", help="print counts and estimated cost; send nothing")
    parser.add_argument("--show-raw", action="store_true", help="print the raw request and reply for each review")
    parser.add_argument("--owner-confirmed-settings", action="store_true",
                        help="required until the first request has succeeded: the owner has confirmed "
                             "Auto-reload is off and the key budget is set")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        # Reviews contain emoji; a Windows console or log file may not be able to print them.
        sys.stdout.reconfigure(errors="replace")
    try:
        if args.limit is not None and args.limit < 1:
            raise SetupError("--limit must be 1 or more.")
        config = load_config()
        if not REVIEWS_PATH.exists():
            raise SetupError("data/reviews.csv is missing. Run: uv run python -m tone_signal.historical")
        calibration = load_calibration()
        already = read_scored(config["jev"]["model"], rubric.RUBRIC_VERSION)
        if args.sample:
            chosen = pick_sample(args.sample, iter_reviews())
            reviews = [review for review in chosen if review["review_key"] not in already]
            skipped = len(chosen) - len(reviews)
        else:
            plan = read_plan()
            reviews = pick_next(None if args.all else args.limit, iter_reviews(), already, plan)
            skipped = len(already & set(plan))
        dry_run(reviews, config, calibration, skipped)
        if args.dry_run or not reviews:
            return 0
        if not has_paid_request() and not args.owner_confirmed_settings:
            raise SetupError("No request has succeeded yet, so this counts as the first paid run. The owner must first "
                             "confirm that Auto-reload is off and the key budget is set; then add --owner-confirmed-settings.")
        key = get_gateway_key()
        print("\nSending...")
        with RunLock():
            summary = run(reviews, config, key, calibration, show_raw=args.show_raw)
    except SetupError as problem:
        print(f"\nSTOP: {problem}")
        return 2
    print_table(summary)
    fitted = fit_calibration(summary["results"], calibration)
    if fitted:
        CALIBRATION_PATH.write_text(json.dumps(fitted, indent=2) + "\n", encoding="utf-8")
        print(f"\nmeasured: {fitted['chars_per_token']} characters per token, plus {fitted['overhead_tokens']} tokens "
              f"of fixed rubric text per request (saved for future estimates)")
    print(f"\nrequests sent {summary['requests_sent']}, requests failed {summary['requests_failed']}, "
          f"reviews scored {summary['scored']} (of which Jev declined a question: {summary['refused']}), "
          f"reviews rejected {summary['rejected']}")
    if summary["stopped"]:
        print(f"STOPPED: {summary['stopped']}")
    return 1 if summary["stopped"] or summary["requests_failed"] or summary["refused"] or summary["rejected"] else 0


if __name__ == "__main__":
    sys.exit(main())
