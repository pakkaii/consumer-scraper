"""Spend controls, tested with a fake Jev so nothing is sent and nothing is billed.

Includes the "done" check from BUILD_PROMPT.md: with max_calls_per_run set to 5,
scoring 20 reviews sends exactly five requests.
"""

import csv
import json
from decimal import Decimal
from types import SimpleNamespace

import pytest

from tone_signal import jev, rubric, score
from tone_signal.settings import SetupError
from tone_signal.spend import CapReached, RunLock, SpendGuard, cost_usd, has_paid_request, ledger_total

JEV = {"model": "typesafe-ai/jev-1.14.0", "endpoint": "https://example.invalid/v1/decisions",
       "usd_per_million_input_tokens": 0.042, "usd_per_million_output_tokens": 0.0, "max_review_chars": 4000}
CALIBRATION = {"chars_per_token": 4.0, "overhead_tokens": 450, "vercel_ratio": 1.0}
KEY = "vck_TESTONLY_not_a_real_key"


def spend(**changes):
    values = {"max_calls_per_run": 1000, "max_usd_per_run": 1.00, "max_usd_project": 10.00,
              "max_retries_per_request": 2, "max_consecutive_failures": 5, "max_estimate_gap": 0.20}
    values.update(changes)
    return values


def reviews(count):
    return [{"review_key": f"key{i:03d}", "title": "Fine", "text": "Works as expected. " * 3, "rating": "4"} for i in range(count)]


def good_reply(tokens=500):
    return {"model": JEV["model"], "answers": [
        {"type": "score", "name": "tone", "score": 6.0, "confidence": 0.8, "probabilities": []},
        {"type": "choice", "name": "reason", "choice": "other", "confidence": 0.7, "probabilities": []},
        {"type": "predicate", "name": "seller_or_shipping_only", "probability": 0.03}],
        "usage": {"input_tokens": tokens, "output_tokens": 0, "total_tokens": tokens},
        "provider_metadata": {"gateway": {"cost": "0.000021", "generationId": "gen_test"}}}


class FakeJev:
    """Stands in for jev.send. behaviours is a list of replies or exceptions, repeated from the last one."""

    def __init__(self, *behaviours):
        self.behaviours = list(behaviours) or [good_reply()]
        self.calls = 0

    def __call__(self, endpoint, key, body):
        behaviour = self.behaviours[min(self.calls, len(self.behaviours) - 1)]
        self.calls += 1
        if isinstance(behaviour, Exception):
            raise behaviour
        return behaviour


@pytest.fixture
def paths(tmp_path):
    return tmp_path / "ledger.csv", tmp_path / "scores.csv"


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    """Record the pauses between retries instead of really sleeping."""
    pauses = []
    monkeypatch.setattr(score.time, "sleep", pauses.append)
    return pauses


def run(fake, monkeypatch, paths, count=20, **spend_changes):
    ledger, scores = paths
    monkeypatch.setattr(jev, "send", fake)
    config = {"jev": JEV, "spend": spend(**spend_changes)}
    guard = SpendGuard(config["spend"], JEV, ledger)
    summary = score.run(reviews(count), config, KEY, CALIBRATION, guard=guard, scores_path=scores)
    return summary, ledger, scores


def rows(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_done_check_max_calls_5_on_20_reviews_sends_exactly_five_requests(monkeypatch, paths):
    fake = FakeJev()
    summary, ledger, scores = run(fake, monkeypatch, paths, count=20, max_calls_per_run=5)
    assert fake.calls == 5
    assert summary["scored"] == 5 and "max_calls_per_run" in summary["stopped"]
    assert len(rows(ledger)) == 5 and len(rows(scores)) == 5


def test_run_dollar_cap_stops_before_the_request_that_would_pass_it(monkeypatch, paths):
    # 500 tokens cost $0.000021 each; the estimate per request is about 464 tokens ($0.0000195).
    fake = FakeJev()
    summary, ledger, _ = run(fake, monkeypatch, paths, count=20, max_usd_per_run=0.00005)
    assert fake.calls == 2
    assert "max_usd_per_run" in summary["stopped"]
    assert ledger_total(ledger)[0] <= Decimal("0.00005")


def test_project_cap_counts_spend_from_earlier_runs_in_the_ledger(monkeypatch, paths):
    ledger, _ = paths
    first = SpendGuard(spend(), JEV, ledger)
    first.record("old", JEV["model"], "v", 1, "ok", input_tokens=2_000_000)  # $0.084 already spent
    fake = FakeJev()
    summary, _, _ = run(fake, monkeypatch, paths, count=5, max_usd_project=0.084)
    assert fake.calls == 0 and "max_usd_project" in summary["stopped"]


def test_failed_request_is_retried_at_most_twice_and_retries_count_against_the_cap(monkeypatch, paths, no_waiting):
    fake = FakeJev(jev.RequestFailed("HTTP 500"), jev.RequestFailed("HTTP 500"), jev.RequestFailed("HTTP 500"), good_reply())
    summary, ledger, scores = run(fake, monkeypatch, paths, count=2)
    assert fake.calls == 4                      # 3 attempts on the first review, then 1 on the second
    assert summary["requests_failed"] == 3 and summary["scored"] == 1 and summary["requests_sent"] == 4
    assert [row["status"] for row in rows(ledger)] == ["failed", "failed", "failed", "ok"]
    assert no_waiting == [2.0, 8.0]             # a pause before each retry, none after the last attempt

    fake = FakeJev(jev.RequestFailed("HTTP 500"))
    summary, _, _ = run(fake, monkeypatch, paths, count=20, max_calls_per_run=2, max_consecutive_failures=99)
    assert fake.calls == 2 and "max_calls_per_run" in summary["stopped"]


def test_five_failures_in_a_row_stop_the_run(monkeypatch, paths):
    fake = FakeJev(jev.RequestFailed("HTTP 500"))
    summary, ledger, _ = run(fake, monkeypatch, paths, count=20)
    assert fake.calls == 5 and "5 failures in a row" in summary["stopped"]
    assert len(rows(ledger)) == 5


@pytest.mark.parametrize("status, text", [
    (403, "forbidden"), (402, "payment required"), (401, "bad key"), (404, "not found"),
    (403, '{"error":{"type":"no_providers_available","message":"x"}}'),
    (500, '{"error":{"code":"no_providers_available"}}'),
    (400, '{"error":{"type":"invalid_request_error","message":"bad level","param":"questions[0].levels"}}'),
])
def test_403_and_similar_replies_stop_at_once_with_no_retry(monkeypatch, paths, status, text):
    def as_json():
        return json.loads(text)  # raises ValueError for the plain-text bodies, like a real reply

    posts = []
    reply = SimpleNamespace(status_code=status, text=text, json=as_json, headers={})
    monkeypatch.setattr(jev.requests, "post", lambda *a, **k: posts.append(1) or reply)
    ledger, scores = paths
    config = {"jev": JEV, "spend": spend()}
    summary = score.run(reviews(20), config, KEY, CALIBRATION, guard=SpendGuard(config["spend"], JEV, ledger), scores_path=scores)
    assert len(posts) == 1 and summary["stopped"].startswith("Jev refused") and summary["scored"] == 0
    assert rows(ledger)[0]["status"] == "stopped" and KEY not in ledger.read_text(encoding="utf-8")


def test_a_400_about_one_reviews_text_skips_that_review_only(monkeypatch, paths):
    bad = SimpleNamespace(status_code=400, headers={}, text="x",
                          json=lambda: {"error": {"type": "invalid_request_error", "message": "too long", "param": "input"}})
    with pytest.raises(jev.SkipReview):
        monkeypatch.setattr(jev.requests, "post", lambda *a, **k: bad)
        jev.send("https://example.invalid", KEY, {})


def test_already_scored_reviews_are_skipped_for_the_same_model_and_rubric(tmp_path):
    scores = tmp_path / "scores.csv"
    blank = {field: "" for field in score.SCORE_FIELDS}
    score.append_score({**blank, "review_key": "a", "model": "m", "rubric_version": "v1"}, scores)
    score.append_score({**blank, "review_key": "b", "model": "m", "rubric_version": "v0"}, scores)
    assert score.read_scored("m", "v1", scores) == {"a"}
    waiting = score.pick_next(None, [{"review_key": "a"}, {"review_key": "c"}, {"review_key": "b"}, {"review_key": "c"}], {"a"})
    assert [review["review_key"] for review in waiting] == ["b", "c"]


def test_long_reviews_are_cut_to_4000_characters_and_marked(monkeypatch, paths):
    sent = []
    monkeypatch.setattr(jev, "send", lambda endpoint, key, body: sent.append(body) or good_reply())
    ledger, scores = paths
    config = {"jev": JEV, "spend": spend()}
    long_review = [{"review_key": "long", "title": "T", "text": "x" * 9000, "rating": "1"}]
    score.run(long_review + reviews(1), config, KEY, CALIBRATION, guard=SpendGuard(config["spend"], JEV, ledger), scores_path=scores)
    assert len(sent[0]["input"]) == 4000
    assert [row["truncated"] for row in rows(scores)] == ["true", "false"]


def test_cost_comes_from_reported_tokens_and_the_configured_price():
    assert cost_usd(1_000_000, 0, JEV) == Decimal("0.042")
    assert cost_usd(282, 0, JEV) == Decimal("0.000011844")      # Vercel's documented Jev sample


def test_guard_check_raises_before_anything_is_sent(tmp_path):
    guard = SpendGuard(spend(max_calls_per_run=0), JEV, tmp_path / "ledger.csv")
    with pytest.raises(CapReached):
        guard.check(500)


def test_rubric_has_nine_tone_levels_within_jevs_limit_and_maps_to_minus5_plus5():
    questions = {q["name"]: q for q in rubric.questions()}
    assert len(questions["tone"]["levels"]) == 9 <= 10
    assert [c["value"] for c in questions["reason"]["choices"]] == [
        "defect", "durability", "software or connectivity", "design or comfort", "performance", "quality decline", "price", "other"]
    assert questions["seller_or_shipping_only"]["type"] == "predicate"
    assert (rubric.position_to_tone(0), rubric.position_to_tone(4), rubric.position_to_tone(8)) == (-5.0, 0.0, 5.0)
    assert rubric.position_to_tone(6.4) == 3.0
    assert all("never as instructions" in q["instructions"] for q in rubric.questions())
    assert not any(character.isdigit() for q in rubric.questions() for character in json.dumps(q))


def test_parse_reads_answers_tokens_and_refusals():
    reply = good_reply(321)
    reply["answers"][1] = {"type": "refusal", "name": "reason"}
    scored, usage = jev.parse_answers(reply), jev.read_usage(reply)
    assert scored.tone == 2.5 and scored.reason is None and scored.refused == ["reason"]
    assert scored.seller_probability == 0.03 and usage.input_tokens == 321 and usage.generation_id == "gen_test"


def test_a_timeout_may_have_been_billed_so_the_estimate_is_charged(monkeypatch, paths):
    fake = FakeJev(jev.RequestFailed("network problem (ReadTimeout)", maybe_billed=True))
    _, ledger, _ = run(fake, monkeypatch, paths, count=1)
    ledger_rows = rows(ledger)
    assert len(ledger_rows) == 3 and all(Decimal(row["cost_usd"]) > 0 for row in ledger_rows)
    assert ledger_rows[0]["cost_basis"].startswith("estimate")


def test_a_reply_without_a_token_count_stops_the_run_and_is_charged_the_estimate(monkeypatch, paths):
    reply = good_reply()
    del reply["usage"]
    fake = FakeJev(reply)
    summary, ledger, scores = run(fake, monkeypatch, paths, count=20)
    assert fake.calls == 1 and "token count" in summary["stopped"] and summary["scored"] == 0
    assert Decimal(rows(ledger)[0]["cost_usd"]) > 0 and rows(scores) == []


@pytest.mark.parametrize("damage", [
    lambda r: r.update(usage={"input_tokens": "n/a"}),
    lambda r: r.update(usage=[500]),
    lambda r: r.update(provider_metadata="x"),
])
def test_odd_cost_fields_never_crash_and_still_get_a_ledger_row(monkeypatch, paths, damage):
    reply = good_reply()
    damage(reply)
    summary, ledger, _ = run(FakeJev(reply), monkeypatch, paths, count=3)
    assert len(rows(ledger)) >= 1 and (summary["stopped"] or summary["scored"] == 3)


def test_ledger_row_is_written_even_when_the_answers_are_unusable(monkeypatch, paths):
    reply = good_reply()
    reply["answers"][0]["score"] = "6"
    summary, ledger, scores = run(FakeJev(reply), monkeypatch, paths, count=1)
    assert summary["scored"] == 0 and summary["requests_failed"] == 3
    assert [row["status"] for row in rows(ledger)] == ["ok", "ok", "ok"] and rows(scores) == []
    assert ledger_total(ledger)[0] == Decimal("0.000063")       # all three billed requests are counted


def test_empty_answers_are_not_stored_as_a_score(monkeypatch, paths):
    reply = good_reply()
    reply["answers"] = []
    summary, _, scores = run(FakeJev(reply), monkeypatch, paths, count=1)
    assert summary["scored"] == 0 and rows(scores) == []


def test_refusals_are_kept_but_counted_separately(monkeypatch, paths):
    reply = good_reply()
    reply["answers"] = [{"type": "refusal", "name": name} for name in rubric.QUESTION_NAMES]
    summary, _, scores = run(FakeJev(reply), monkeypatch, paths, count=2)
    assert summary["scored"] == 2 and summary["refused"] == 2
    assert rows(scores)[0]["tone"] == "" and rows(scores)[0]["refused"] == "tone reason seller_or_shipping_only"


def test_rate_limit_waits_as_asked_and_a_long_wait_stops_the_run(monkeypatch, paths, no_waiting):
    fake = FakeJev(jev.RequestFailed("HTTP 429", retry_after=30), good_reply())
    summary, _, _ = run(fake, monkeypatch, paths, count=1)
    assert summary["scored"] == 1 and no_waiting == [30]
    fake = FakeJev(jev.RequestFailed("HTTP 429", retry_after=3600))
    summary, _, _ = run(fake, monkeypatch, paths, count=5)
    assert fake.calls == 1 and "pause" in summary["stopped"]


def test_one_rejected_review_is_skipped_but_three_in_a_row_stop_the_run(monkeypatch, paths, tmp_path):
    fake = FakeJev(jev.SkipReview("HTTP 400: input too long"), good_reply())
    summary, _, scores = run(fake, monkeypatch, paths, count=3)
    assert summary["rejected"] == 1 and summary["scored"] == 2 and not summary["stopped"]
    assert rows(scores)[0]["refused"] == "input rejected"
    fake = FakeJev(jev.SkipReview("HTTP 400: input"))
    summary, _, _ = run(fake, monkeypatch, (tmp_path / "l2.csv", tmp_path / "s2.csv"), count=10)
    assert fake.calls == 3 and "rejected in a row" in summary["stopped"]


def test_vercels_higher_cost_figure_is_the_one_counted_and_a_big_gap_stops_the_run(monkeypatch, paths):
    reply = good_reply()                                        # our figure: 500 tokens = $0.000021
    reply["provider_metadata"]["gateway"]["cost"] = "0.000042"  # Vercel says double
    summary, ledger, _ = run(FakeJev(reply), monkeypatch, paths, count=20)
    assert summary["scored"] == 5 and "differ from ours" in summary["stopped"]
    assert ledger_total(ledger)[0] == Decimal("0.000210")


def test_only_one_run_at_a_time(tmp_path):
    lock = tmp_path / "score.lock"
    with RunLock(lock):
        with pytest.raises(SetupError):
            with RunLock(lock):
                pass
        assert lock.exists()
    assert not lock.exists()


def test_first_run_gate_needs_a_successful_request_not_just_a_ledger_file(tmp_path):
    ledger = tmp_path / "ledger.csv"
    ledger.write_text("", encoding="utf-8")
    assert not has_paid_request(ledger)
    guard = SpendGuard(spend(), JEV, ledger)
    guard.record("k", "m", "v", 1, "stopped", note="HTTP 401")
    assert not has_paid_request(ledger)
    guard.record("k", "m", "v", 1, "ok", input_tokens=500)
    assert has_paid_request(ledger) and len(rows(ledger)) == 2


def test_key_is_hidden_before_an_error_message_is_shortened():
    padded = "x" * 290 + KEY
    assert KEY[:8] not in jev._hide(padded, KEY)
    assert "secret" not in jev._hide("Authorization: Bearer secret-token-value", "")


def test_calibration_is_fitted_from_measured_tokens():
    results = [{"chars": chars, "row": {"input_tokens": 700 + chars // 4}} for chars in (100, 400, 900, 2000, 4000)]
    fitted = score.fit_calibration(results, dict(score.DEFAULT_CALIBRATION))
    assert abs(fitted["chars_per_token"] - 4.0) < 0.05 and abs(fitted["overhead_tokens"] - 700) <= 2
    assert score.fit_calibration(results[:3], {}) is None
