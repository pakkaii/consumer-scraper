"""Fiscal-quarter lookup and review-key rules used to build reviews.csv."""

from datetime import date

from tone_signal import historical
from tone_signal.fiscal import FiscalCalendar
from tone_signal.settings import load_config


def calendar():
    return FiscalCalendar(load_config()["fiscal_calendar"]["quarter_ends"])


def test_quarter_boundaries_follow_the_real_friday_ends():
    cal = calendar()
    assert cal.quarter_of(date(2014, 3, 31)) is None            # before the study
    assert cal.quarter_of(date(2014, 4, 1)) == "FY2015Q1"
    assert cal.quarter_of(date(2014, 6, 27)) == "FY2015Q1"      # the Friday itself is the last day
    assert cal.quarter_of(date(2014, 6, 28)) == "FY2015Q2"
    assert cal.quarter_of(date(2021, 10, 1)) == "FY2022Q2"      # 53-week year: quarter ends in October
    assert cal.quarter_of(date(2021, 10, 2)) == "FY2022Q3"
    assert cal.quarter_of(date(2023, 3, 31)) == "FY2023Q4"
    assert cal.quarter_of(date(2023, 4, 1)) == "FY2024Q1"
    assert cal.quarter_of(date(2030, 1, 1)) is None             # after the table


def test_every_day_of_the_table_belongs_to_exactly_one_quarter():
    cal = calendar()
    previous_end = None
    for label in cal.labels:
        start, end = cal.span(label)
        assert start <= end
        if previous_end is not None:
            assert (start - previous_end).days == 1
        assert cal.quarter_of(start) == label and cal.quarter_of(end) == label
        previous_end = end


def test_review_key_is_stable_and_hides_the_user_id():
    key = historical.review_key("AE1234USERID", "B00N1YPXW2", 1602133857705)
    assert key == historical.review_key("AE1234USERID", "B00N1YPXW2", 1602133857705)
    assert key != historical.review_key("AE1234USERID", "B00N1YPXW2", 1602133857706)
    assert "AE1234USERID" not in key and len(key) == 24


def test_clean_text_turns_html_breaks_into_line_breaks():
    assert historical.clean_text("Great<br />mouse<BR>really ") == "Great\nmouse\nreally"
    assert historical.clean_text(None) == ""


def test_clean_text_decodes_html_codes_and_drops_amazon_placeholders():
    assert historical.clean_text("It&#39;s &quot;great&quot; &amp; cheap [[VIDEOID:abc123]]") == "It's \"great\" & cheap"


def ms(year, month, day, hour=12, minute=0, second=0, milli=0):
    from datetime import datetime, timezone

    return int(datetime(year, month, day, hour, minute, second, tzinfo=timezone.utc).timestamp() * 1000) + milli


def decide(**changes):
    review = {"parent_asin": "P1", "asin": "A1", "user_id": "U1", "timestamp": ms(2020, 5, 1), "rating": 4.0,
              "title": "Good", "text": "Works well", "verified_purchase": True}
    review.update(changes)
    windows = {"Logitech": (date(1981, 1, 1), date.max), "ASTRO Gaming": (date(2017, 8, 11), date.max)}
    products = {"P1": "Logitech", "P2": "ASTRO Gaming"}
    return historical.decide(review, products, calendar(), windows, date(2023, 9, 13))


def test_a_normal_review_becomes_a_row():
    row, reason = decide()
    assert reason == "" and row["fiscal_quarter"] == "FY2021Q1" and row["rating"] == 4
    assert row["date"] == "2020-05-01" and row["verified_purchase"] == "true" and "U1" not in str(row)


def test_the_utc_midnight_decides_the_quarter():
    last_moment, _ = decide(timestamp=ms(2020, 6, 26, 23, 59, 59, 999))
    first_moment, _ = decide(timestamp=ms(2020, 6, 27, 0, 0, 0))
    assert last_moment["fiscal_quarter"] == "FY2021Q1" and first_moment["fiscal_quarter"] == "FY2021Q2"


def test_reviews_are_left_out_with_the_right_reason():
    assert decide(parent_asin="UNKNOWN")[1].startswith("product not in products.csv")
    assert decide(timestamp=ms(2014, 3, 31))[1].startswith("dated before the study starts")
    assert decide(timestamp=ms(2023, 9, 14))[1].startswith("dated after the dataset")
    assert decide(timestamp=None)[1] == "no usable timestamp"
    assert decide(rating=0.0)[1].startswith("star rating") and decide(rating=None)[1].startswith("star rating")
    assert decide(title="", text=" ")[1] == "no title and no text"
    assert decide(title="", text="fine")[0] is not None


def test_brand_ownership_window_is_applied_to_the_day():
    assert decide(parent_asin="P2", timestamp=ms(2017, 8, 10))[1].startswith("brand not yet owned")
    assert decide(parent_asin="P2", timestamp=ms(2017, 8, 11))[0] is not None


def test_a_brand_missing_from_config_is_an_error_not_a_silent_keep():
    import pytest

    with pytest.raises(RuntimeError):
        historical.decide({"parent_asin": "P9", "timestamp": ms(2020, 5, 1)}, {"P9": "Mystery"}, calendar(), {}, date(2023, 9, 13))


def test_quarter_notes_flag_thin_and_partial_quarters():
    cal = calendar()
    counts = {label: {"reviews": 12000} for label in cal.labels[:36]}
    counts["FY2024Q1"] = {"reviews": 4247}
    counts["FY2024Q2"] = {"reviews": 1078}
    notes = historical.quarter_notes(cal, counts, date(2023, 9, 13), 100)
    assert notes["FY2023Q4"] == ""
    assert notes["FY2024Q1"].startswith("thin")
    assert notes["FY2024Q2"].startswith("partial")
    assert notes["FY2024Q3"].startswith("no data")


def test_ownership_windows_come_from_config():
    windows = historical.ownership_windows(load_config())
    assert windows["ASTRO Gaming"][0] == date(2017, 8, 11)
    assert windows["Logitech"][0] < date(2014, 4, 1)
