"""Unscored Phase 7 charts: release windows and guidance changes (rules.md)."""

from datetime import date, datetime, time

import pytest

from tone_signal.events import (HELD, LOWERED, NEW, NEW_YORK, NONE, NOT_COMPARABLE, RAISED, compare,
                                guidance_changes, news_time, outlook_value, window)
from tone_signal.settings import SetupError

DAYS = [date(2021, 10, d) for d in (21, 22, 25, 26, 27)]   # Thu, Fri, Mon, Tue, Wed


def _at(day, hour, minute=0):
    return datetime.combine(day, time(hour, minute), NEW_YORK)


def test_window_follows_the_time_of_the_news():
    assert window(_at(date(2021, 10, 26), 6), DAYS) == (date(2021, 10, 25), date(2021, 10, 26))    # before the open
    assert window(_at(date(2021, 10, 26), 11), DAYS) == (date(2021, 10, 25), date(2021, 10, 26))   # during trading
    assert window(_at(date(2021, 10, 26), 16), DAYS) == (date(2021, 10, 26), date(2021, 10, 27))   # at the close
    assert window(_at(date(2021, 10, 25), 20), DAYS) == (date(2021, 10, 25), date(2021, 10, 26))   # evening before
    assert window(_at(date(2021, 10, 23), 12), DAYS) == (date(2021, 10, 22), date(2021, 10, 25))   # a Saturday


def test_early_close_day_counts_one_pm_as_the_close():
    days = [date(2019, 11, 27), date(2019, 11, 29), date(2019, 12, 2)]
    assert window(_at(date(2019, 11, 29), 13, 30), days) == (date(2019, 11, 29), date(2019, 12, 2))
    assert window(_at(date(2019, 11, 29), 12, 30), days) == (date(2019, 11, 27), date(2019, 11, 29))


def test_news_time_prefers_the_release_then_quartr():
    release = {"release_time_et": "", "us_date": "2021-10-25", "quartr_event_time_utc": "2021-10-26T00:00:00Z",
               "call_time_et": "2021-10-26 08:30"}
    moment, source = news_time(release)        # 8 p.m. the evening before the call (summer time)
    assert source == "Quartr event time" and moment.strftime("%Y-%m-%d %H:%M") == "2021-10-25 20:00"
    winter = news_time({**release, "quartr_event_time_utc": "2022-01-24T13:30:00Z", "call_time_et": "2022-01-24 08:30"})
    assert winter[0].strftime("%H:%M") == "08:30"                                     # UTC-5 in January
    moment, source = news_time({**release, "release_time_et": "06:00"})
    assert source == "release" and moment.strftime("%Y-%m-%d %H:%M") == "2021-10-25 06:00"


def test_a_quartr_time_after_the_printed_call_is_not_used():
    release = {"release_time_et": "", "us_date": "2021-04-28", "quartr_event_time_utc": "2021-04-29T21:26:41Z",
               "call_time_et": "2021-04-29 08:30"}
    moment, source = news_time(release)
    assert moment.strftime("%Y-%m-%d %H:%M") == "2021-04-29 08:30" and source.startswith("call time")


def test_build_events_end_to_end(tmp_path, monkeypatch):
    import json
    from tone_signal import events
    days = [date(2021, 4, d) for d in (27, 28, 29, 30)]
    stamps = [int(datetime.combine(d, time(16, 0), NEW_YORK).timestamp()) for d in days]
    def chart(closes):
        return {"chart": {"result": [{"meta": {"exchangeTimezoneName": "America/New_York"}, "timestamp": stamps,
                                      "indicators": {"quote": [{"close": closes}], "adjclose": [{"adjclose": closes}]}}]}}
    (tmp_path / "LOGI.json").write_text(json.dumps(chart([100, 100, 110, 99])), encoding="utf-8")
    (tmp_path / "GSPC.json").write_text(json.dumps(chart([10, 10, 10.1, 10.1])), encoding="utf-8")
    releases = tmp_path / "releases.csv"
    releases.write_text("release_quarter,document_id,us_date,release_time_et,call_time_et,quartr_event_time_utc,outlook_status\n"
                        "FY2021Q4,1,2021-04-28,,2021-04-29 08:30,2021-04-29T21:26:41Z,given\n", encoding="utf-8")
    guidance = tmp_path / "guidance.csv"
    guidance.write_text("release_quarter,fiscal_year,measure,form,low,high,unit,wording\n"
                        "FY2021Q4,FY2022,cc_sales_growth,range,-5,5,percent,\n", encoding="utf-8")
    for name, value in (("PRICE_DIR", tmp_path), ("RELEASES_PATH", releases), ("GUIDANCE_PATH", guidance)):
        monkeypatch.setattr(events, name, value)
    [event] = events.build_events()
    assert (event["window_start_close"], event["window_end_close"]) == ("2021-04-28", "2021-04-29")
    assert event["excess_return"] == pytest.approx(0.10 - 0.01)
    assert event["guidance_change"] == NEW and "after the call" in event["notes"]


def _g(measure, form, low="", high="", wording="", fy="FY2022", quarter="FY2022Q1"):
    return {"release_quarter": quarter, "fiscal_year": fy, "measure": measure, "form": form,
            "low": str(low), "high": str(high), "wording": wording}


def test_outlook_values():
    assert outlook_value(_g("cc_sales_growth", "range", 6, 9))[1] == pytest.approx(7.5)
    assert outlook_value(_g("cc_sales_growth", "at_least", 10))[1] == 10
    assert outlook_value(_g("cc_sales_growth", "wording", wording="high single digits")) == ("wording", 3)
    assert outlook_value(_g("cc_sales_growth", "wording", wording="mid-to-high single digits")) == ("wording", 2.5)
    with pytest.raises(SetupError):
        outlook_value(_g("cc_sales_growth", "wording", wording="strong"))


def test_compare_uses_the_preferred_measure_and_the_middle():
    cc = lambda lo, hi: _g("cc_sales_growth", "range", lo, hi)
    income = lambda lo, hi: _g("nongaap_operating_income", "range", lo, hi)
    assert compare([cc(6, 9)], [cc(7, 8), income(1, 2)])[0] == HELD          # narrowed range, same middle
    assert compare([cc(6, 9)], [cc(8, 10)])[0] == RAISED
    assert compare([cc(6, 9), income(5, 6)], [income(6, 7)])[0] == RAISED     # falls back to income when cc is missing
    assert compare([cc(6, 9)], [cc(-12, -8)])[0] == LOWERED
    assert compare([], [cc(6, 9)])[0] == NEW
    assert compare([cc(6, 9)], [])[0] == NONE
    assert compare([cc(6, 9)], [_g("usd_sales", "range", 5000, 5200)])[0] == NOT_COMPARABLE
    wording = _g("cc_sales_growth", "wording", wording="mid single digits")
    assert compare([wording], [_g("cc_sales_growth", "wording", wording="high single digits")])[0] == RAISED
    assert compare([wording], [cc(4, 6)])[0] == NOT_COMPARABLE


def test_q4_releases_count_only_as_new_for_the_next_year():
    releases = [{"release_quarter": q, "outlook_status": s} for q, s in
                (("FY2021Q3", "given"), ("FY2021Q4", "given"), ("FY2022Q1", "given"), ("FY2022Q2", "withdrawn"),
                 ("FY2022Q3", "given"))]
    guidance = [_g("cc_sales_growth", "range", 3, 5, fy="FY2021", quarter="FY2021Q3"),
                _g("cc_sales_growth", "range", 6, 9, fy="FY2022", quarter="FY2021Q4"),
                _g("cc_sales_growth", "range", 8, 10, fy="FY2022", quarter="FY2022Q1"),
                _g("cc_sales_growth", "range", 8, 10, fy="FY2022", quarter="FY2022Q3")]
    out = guidance_changes(releases, guidance)
    assert out["FY2021Q4"]["change"] == NEW and out["FY2021Q4"]["fiscal_year"] == "FY2022"
    assert out["FY2022Q1"]["change"] == RAISED
    assert out["FY2022Q2"]["change"] == NONE
    assert out["FY2022Q3"]["change"] == NEW                                     # the next outlook after "none"
