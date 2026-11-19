"""Phase 0 tests: config is complete and consistent, secrets parsing is safe."""

from datetime import date, timedelta

from tone_signal import check_gateway, settings


def test_config_has_the_three_spend_caps():
    # The defaults were 1000 / 1.00 / 10.00. The owner raised the two run caps on 2026-11-19 for the 72,000 sample.
    spend = settings.load_config()["spend"]
    assert spend["max_calls_per_run"] >= 1
    assert 0 < spend["max_usd_per_run"] <= spend["max_usd_project"]
    assert spend["max_usd_project"] == 10.00


def test_fiscal_quarters_are_fridays_13_weeks_apart_and_year_ends_31_march():
    quarter_ends = settings.load_config()["fiscal_calendar"]["quarter_ends"]
    for fiscal_year, ends in quarter_ends.items():
        dates = [date.fromisoformat(day) for day in ends]
        for interim in dates[:3]:
            assert interim.weekday() == 4, f"{fiscal_year} {interim} is not a Friday"
        for earlier, later in zip(dates[:3], dates[1:3]):
            assert later - earlier == timedelta(days=91), f"{fiscal_year} {earlier} -> {later}"
        if len(dates) == 4:
            assert (dates[3].month, dates[3].day) == (3, 31)
            assert dates[3].year == int(fiscal_year[2:])


def test_fiscal_quarters_are_in_order_without_overlap():
    quarter_ends = settings.load_config()["fiscal_calendar"]["quarter_ends"]
    flat = [date.fromisoformat(day) for year in sorted(quarter_ends) for day in quarter_ends[year]]
    assert flat == sorted(flat)
    assert len(flat) == len(set(flat))


def test_env_file_parsing_ignores_comments_and_strips_quotes(tmp_path):
    env = tmp_path / ".env"
    env.write_text('# comment\n\nAI_GATEWAY_API_KEY = "abc123"\nOTHER=x=y\n', encoding="utf-8-sig")
    assert settings.read_env_file(env) == {"AI_GATEWAY_API_KEY": "abc123", "OTHER": "x=y"}


def test_missing_env_file_gives_no_values(tmp_path):
    assert settings.read_env_file(tmp_path / "absent.env") == {}


def test_price_check_compares_live_catalogue_with_config():
    jev = {"usd_per_million_input_tokens": 0.042, "usd_per_million_output_tokens": 0.0}
    live = {"id": "typesafe-ai/jev-1.14.0", "pricing": {"input": "0.000000042", "output": "0"}}
    assert check_gateway.price_matches(live, jev)
    dearer = {"id": "typesafe-ai/jev-1.14.0", "pricing": {"input": "0.00000005", "output": "0"}}
    assert not check_gateway.price_matches(dearer, jev)


def test_find_model_returns_none_when_not_listed():
    catalogue = {"data": [{"id": "typesafe-ai/jev"}]}
    assert check_gateway.find_model(catalogue, "typesafe-ai/jev-1.14.0") is None
    assert check_gateway.find_model(catalogue, "typesafe-ai/jev") == {"id": "typesafe-ai/jev"}
