"""The lowest-confidence list and the fixed check set."""

from tone_signal.checks import (CHECK_SET_FIELDS, lowest_confidence, pick_check_set, quantile, read_check_set,
                                write_check_set_once)


def _row(confidence="0.9", truncated="false", seller="false"):
    return {"tone_confidence": confidence, "truncated": truncated, "seller_or_shipping_only": seller}


def test_lowest_confidence_is_least_sure_first_with_ties_by_key():
    scores = {"c": _row("0.2"), "a": _row("0.5"), "b": _row("0.2"), "d": _row("0.95")}
    assert lowest_confidence(scores, count=3) == ["b", "c", "a"]


def test_check_set_takes_the_same_number_from_each_star_rating_by_lowest_key():
    scores = {f"{star}{letter}": _row() for star in "12345" for letter in "abc"}
    ratings = {key: int(key[0]) for key in scores}
    chosen = pick_check_set(scores, ratings, size=10)
    assert chosen == ["1a", "1b", "2a", "2b", "3a", "3b", "4a", "4b", "5a", "5b"]


def test_check_set_leaves_out_cut_and_seller_only_reviews_and_unknown_ratings():
    scores = {"1a": _row(truncated="true"), "1b": _row(seller="true"), "1c": _row(), "1d": _row(), "9z": _row()}
    ratings = {"1a": 1, "1b": 1, "1c": 1, "1d": 1}
    assert pick_check_set(scores, ratings, size=5) == ["1c"]


def test_check_set_does_not_change_when_more_reviews_with_higher_keys_are_scored():
    scores = {f"{star}{letter}": _row() for star in "12345" for letter in "ab"}
    ratings = {key: int(key[0]) for key in scores}
    before = pick_check_set(scores, ratings, size=5)
    scores.update({f"{star}z": _row() for star in "12345"})
    ratings.update({f"{star}z": int(star) for star in "12345"})
    assert pick_check_set(scores, ratings, size=5) == before


def test_quantile_picks_from_the_sorted_values():
    assert quantile([5, 1, 3, 2, 4], 0.0) == 1
    assert quantile([5, 1, 3, 2, 4], 0.5) == 3
    assert quantile([5, 1, 3, 2, 4], 1.0) == 5


def _check_row(key):
    return dict.fromkeys(CHECK_SET_FIELDS, "x") | {"review_key": key}


def test_check_set_file_is_written_once_and_then_left_alone(tmp_path):
    path = tmp_path / "check_set.csv"
    assert write_check_set_once([_check_row("a"), _check_row("b")], path) is True
    before = path.read_bytes()
    assert write_check_set_once([_check_row("z")], path) is False
    assert path.read_bytes() == before
    assert [row["review_key"] for row in read_check_set(path)] == ["a", "b"]


def test_check_set_file_is_replaced_only_when_asked(tmp_path):
    path = tmp_path / "check_set.csv"
    write_check_set_once([_check_row("a")], path)
    assert write_check_set_once([_check_row("z")], path, rebuild=True) is True
    assert [row["review_key"] for row in read_check_set(path)] == ["z"]
