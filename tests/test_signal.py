"""The quarterly signal arithmetic."""

import math

import pytest

from tone_signal.signal import TAGS, add_signal, quarter_rows, tag_field


def _score(tone, reason="price", seller="false"):
    return {"tone": str(tone), "reason": reason, "seller_or_shipping_only": seller, "review_key": ""}


def _keyed(scores):
    for key, row in scores.items():
        row["review_key"] = key
    return scores


def test_quarter_rows_leave_seller_reviews_out_of_the_mean_and_shares_but_count_them():
    scores = _keyed({"a": _score(2), "b": _score(4, "defect"), "c": _score(-5, "other", seller="true"), "x": _score(1)})
    plan = {"a": "Q1", "b": "Q1", "c": "Q1"}           # "x" is not in the plan and is ignored
    extras = {"a": (5.0, True), "b": (3.0, False), "c": (1.0, False)}
    [row] = quarter_rows(scores, plan, ["Q1"], {"Q1": 50}, sparse_threshold=2, extras=extras)
    assert row["mean_rating"] == 4.0             # seller-only "c" is left out here too
    assert row["auto_title_share"] == 0.5
    assert row["reviews_scored"] == 3
    assert row["seller_or_shipping_only"] == 1
    assert row["reviews_in_mean"] == 2
    assert row["mean_tone"] == 3
    assert row["mean_tone_se"] == pytest.approx(math.sqrt(2) / math.sqrt(2))   # stdev of (2, 4) is sqrt(2)
    assert row[tag_field("price")] == 0.5 and row[tag_field("defect")] == 0.5 and row[tag_field("other")] == 0
    assert row["reviews_in_dataset"] == 50
    assert row["sparse"] is False


def test_sparse_counts_scored_reviews_including_seller_only_ones():
    scores = _keyed({"a": _score(1), "b": _score(2, seller="true"), "c": _score(3)})
    plan = {"a": "Q1", "b": "Q1", "c": "Q2"}
    q1, q2, q3 = quarter_rows(scores, plan, ["Q1", "Q2", "Q3"], {}, sparse_threshold=2)
    assert q1["sparse"] is False      # two scored, though only one in the mean
    assert q2["sparse"] is True       # one scored
    assert q3["sparse"] is True       # none scored


def test_signal_is_mean_minus_mean_of_previous_four():
    rows = [{"mean_tone": tone, "mean_tone_se": 0.1} for tone in (1.0, 2.0, 3.0, 4.0, 5.0, 2.0)]
    add_signal(rows, baseline_quarters=4)
    assert all(row["signal"] is None for row in rows[:4])
    assert rows[4]["baseline"] == pytest.approx(2.5)
    assert rows[4]["signal"] == pytest.approx(2.5)
    assert rows[5]["signal"] == pytest.approx(2.0 - 3.5)
    # one quarter's error plus a quarter of the error of a four-quarter mean
    assert rows[4]["signal_se"] == pytest.approx(math.sqrt(0.01 + 4 * 0.01 / 16))


def test_signal_needs_every_baseline_quarter():
    rows = [{"mean_tone": tone, "mean_tone_se": 0.1} for tone in (1.0, None, 3.0, 4.0, 5.0)]
    rows[1]["mean_tone_se"] = None
    add_signal(rows, baseline_quarters=4)
    assert rows[4]["signal"] is None


def test_tag_fields_are_unique_and_cover_every_tag():
    fields = [tag_field(tag) for tag in TAGS]
    assert len(set(fields)) == len(TAGS) == 8
    assert tag_field("software or connectivity") == "share_software_or_connectivity"
