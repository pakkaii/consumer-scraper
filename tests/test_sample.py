"""The sample plan: equal picks per quarter, round-robin order, and growth that only adds."""

from tone_signal import score
from tone_signal.sample import build_plan


def _pairs():
    pairs = [(f"k{quarter}{index:03d}", f"FY2015Q{quarter}") for quarter in (1, 2, 3) for index in range(10)]
    pairs += [("thin1", "FY2024Q1"), ("old1", "FY2014Q4")]
    return pairs


def test_equal_picks_and_window():
    plan = build_plan(_pairs(), 4, "FY2015Q1", "FY2015Q3")
    assert len(plan) == 12
    assert {quarter for _, quarter in plan} == {"FY2015Q1", "FY2015Q2", "FY2015Q3"}
    assert all(key.endswith(("000", "001", "002", "003")) for key, _ in plan)


def test_order_goes_round_the_quarters():
    plan = build_plan(_pairs(), 4, "FY2015Q1", "FY2015Q3")
    assert [quarter for _, quarter in plan[:6]] == ["FY2015Q1", "FY2015Q2", "FY2015Q3"] * 2


def test_growing_the_sample_only_adds():
    small = build_plan(_pairs(), 3, "FY2015Q1", "FY2015Q3")
    large = build_plan(_pairs(), 6, "FY2015Q1", "FY2015Q3")
    assert large[: len(small)] == small


def test_short_quarter_gives_what_it_has():
    plan = build_plan(_pairs() + [("only", "FY2015Q4")], 4, "FY2015Q1", "FY2015Q4")
    assert sum(1 for _, quarter in plan if quarter == "FY2015Q4") == 1


def test_pick_next_follows_the_plan_and_skips_scored():
    reviews = [{"review_key": key} for key in ("a", "b", "c", "d", "not-in-plan")]
    picked = score.pick_next(2, reviews, {"c"}, plan=["d", "c", "b", "a"])
    assert [review["review_key"] for review in picked] == ["d", "b"]
