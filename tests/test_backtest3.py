"""Third test (rules3.md): signals, growth in dollars, the score, the shuffle and the order guards."""

import subprocess

import numpy as np
import pytest

from tone_signal import backtest3 as b3
from tone_signal.settings import SetupError

NAN = np.nan


def test_windows_match_the_rules():
    counts = {c: len(b3.calendar_range(*w)) for c, w in b3.WINDOWS.items()}
    assert sum(counts.values()) == 348 and counts["Roku"] == 20 and counts["Fitbit"] == 21 and counts["Arlo"] == 19
    assert sum(len(b3.needed_review_quarters(c)) for c in b3.COMPANIES) == 396
    assert b3.needed_review_quarters("Garmin")[0] == "2014Q2" and b3.needed_sales_quarters("Garmin")[0] == "2015Q1"
    assert b3.shift("2016Q1", -1) == "2015Q4" and b3.shift("2015Q4", 5) == "2017Q1"


def test_signal_needs_five_averages():
    averages = dict(zip(b3.calendar_range("2014Q2", "2015Q3"), [1, 2, 3, 4, 5, None]))
    assert b3.deviations(averages) == {"2015Q2": 2.5}


def test_build_signals_drops_seller_reviews_and_thin_cells():
    plan, scores = [], {}
    for q in b3.needed_review_quarters("Koss"):
        for i in range(101 if q != "2016Q1" else 100):
            key = f"{q}-{i}"
            plan.append({"company": "Koss", "quarter": q, "review_key": key})
            scores[key] = {"tone": "5" if i == 0 else "1", "seller_or_shipping_only": "true" if i == 0 else "false"}
    stars = [{"company": "Koss", "quarter": q, "reviews": "500", "mean_rating": "4.0"} for q in b3.needed_review_quarters("Koss")]
    rows = {r["quarter"]: r for r in b3.build_signals(plan, scores, stars) if r["company"] == "Koss"}
    assert float(rows["2015Q2"]["mean_tone"]) == 1 and rows["2015Q2"]["reviews_in_mean"] == 100
    assert rows["2016Q1"]["mean_tone"] == "" and rows["2016Q2"]["tone_signal"] == "" and rows["2017Q2"]["tone_signal"] != ""
    assert float(rows["2016Q2"]["stars_signal"]) == 0 and rows["2015Q1"]["tested"] == "false"


def _readable(**extra):
    return {c: extra.get(c, []) for c in b3.COMPANIES}


def test_growth_uses_each_quarters_own_rate():
    fx = {("JPY", "2016Q1"): 100.0, ("JPY", "2015Q1"): 125.0}
    row = {"company": "Nikon", "quarter": "2016Q1", "currency": "JPY", "sales": "100", "sales_year_earlier": "100"}
    readable = _readable(Nikon=["2016Q1", "2016Q2"])
    growth, left_out = b3.growth_rates([row], fx, readable)
    assert growth["Nikon"]["2016Q1"] == pytest.approx(0.25) and left_out == [("Nikon", "2016Q2")]
    with pytest.raises(SetupError):
        b3.growth_rates([row, row], fx, readable)
    with pytest.raises(SetupError):
        b3.growth_rates([row | {"quarter": "2016Q3"}], fx, readable)
    with pytest.raises(SetupError):
        b3.growth_rates([row | {"currency": "KRW"}], fx, readable)
    with pytest.raises(SetupError):
        b3.growth_rates([row | {"sales": "-1"}], fx, readable)
    blank, left_out = b3.growth_rates([row | {"sales": ""}], fx, readable)
    assert blank["Nikon"] == {} and len(left_out) == 2


def test_usable_quarters_and_dropping():
    quarters = b3.needed_sales_quarters("Koss")
    assert b3.usable_quarters([q for q in quarters if q != "2016Q1"], "Koss")[2:4] == ["2015Q4", "2016Q3"]
    readable = _readable(Koss=quarters[:13], Nikon=quarters[:12])
    assert b3.companies_in(readable) == ["Koss"]


def test_one_quarter_score_is_the_rank_correlation():
    signal, result = np.array([[1.0], [2.0], [3.0], [NAN]]), np.array([[10.0], [30.0], [20.0], [5.0]])
    x, y = b3.contributions(signal, result)
    assert (x * y).sum() == pytest.approx(0.5 * np.sqrt(2)) and x[3, 0] == y[3, 0] == 0
    judged = b3.judge(signal, result)
    assert judged["mean_correlation"] == pytest.approx(0.5) and judged["cells"] == 3
    assert list(b3.average_ranks(np.array([5.0, 1.0, 5.0]))) == [2.5, 1, 2.5]


def test_shuffle_matches_a_slow_version():
    rng = np.random.default_rng(1)
    signal, result = rng.normal(size=(5, 8)), rng.normal(size=(5, 8))
    result[4, :3] = NAN
    x, y = b3.contributions(signal, result)
    orders = np.array([rng.permutation(5) for _ in range(300)])
    real, chance = b3.chance_of_luck(x, y, orders)
    slow = [b3.score_of(x, y[order]) for order in orders]
    assert real == pytest.approx(b3.score_of(x, y))
    assert chance == (1 + sum(s >= real - b3.CLOSE for s in slow)) / 301


def test_strong_link_passes_and_reversed_link_does_not():
    rng = np.random.default_rng(2)
    result = rng.normal(size=(12, 32))
    signal = result + rng.normal(size=(12, 32))
    assert b3.judge(signal, result)["chance"] < b3.MARK
    assert b3.judge(-signal, result)["chance"] > 0.9
    assert b3.judge(signal, np.full((12, 32), NAN))["chance"] == 1


def test_signal_that_only_repeats_a_free_forecast_gets_the_label():
    rng = np.random.default_rng(3)
    last, year = rng.normal(size=(12, 32)), rng.normal(size=(12, 32))
    result = -last + 0.3 * rng.normal(size=(12, 32))
    main, added = b3.judge(-last, result), b3.judge(-last, result, (last, year))
    assert main["chance"] < b3.MARK and added["chance"] >= b3.MARK
    assert b3.verdict(main, added) == "passes, but not shown to add to free forecasts"
    assert b3.verdict({"chance": 0.02}, {"chance": 0.001}) == "does not pass"


def test_analyse_and_report(tmp_path, monkeypatch):
    rng = np.random.default_rng(4)
    readable = {c: b3.needed_sales_quarters(c) for c in b3.COMPANIES}
    growth = {c: {q: float(rng.normal()) for q in readable[c]} for c in b3.COMPANIES}
    rows = [{"company": c, "quarter": q, "tested": "true", "tone_signal": str(v), "stars_signal": str(rng.normal())}
            for c in b3.COMPANIES for q, v in b3.pickups(growth[c]).items()]
    monkeypatch.setattr(b3, "SHUFFLES", 999)
    found = b3.analyse(rows, growth, b3.COMPANIES, readable)
    tone = found["signals"]["tone"]
    assert tone["main"]["cells"] == 348 and tone["main"]["mean_correlation"] == pytest.approx(1)
    assert tone["verdict"].startswith("passes") and tone["direction"]["right"] == 348
    monkeypatch.setattr(b3, "REPORT_PATH", tmp_path / "r.md")
    b3.write_report(found, b3.COMPANIES, [("Koss", "2016Q1")], {"Plan tagged": "x"}, {"tone": (32, 0.1), "stars": (32, None)})
    assert "Verdict" in (tmp_path / "r.md").read_text(encoding="utf-8")


def test_order_guard(tmp_path, monkeypatch):
    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=tmp_path, check=True, capture_output=True)

    def put(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    from tone_signal import backtest2 as b2
    monkeypatch.setattr(b2, "ROOT", tmp_path)
    monkeypatch.setattr(b3, "ROOT", tmp_path)
    monkeypatch.setattr(b3, "SALES_PATH", tmp_path / "data" / "sales.csv")
    monkeypatch.setattr(b3, "FX_PATH", tmp_path / "data" / "fx.csv")
    monkeypatch.setattr(b3, "PINNED_AT_PREREG", ["rules.md"])
    monkeypatch.setattr(b3, "PINNED_AT_SIGNALS", ["signals.csv"])
    origin = tmp_path.parent / (tmp_path.name + "-origin")
    subprocess.run(["git", "init", "--bare", str(origin)], check=True, capture_output=True)
    git("init")
    git("remote", "add", "origin", str(origin))
    put(tmp_path / "rules.md", "a")
    git("add", "."), git("commit", "-m", "1"), git("tag", b3.PREREG_TAG)
    put(tmp_path / "signals.csv", "a")
    git("add", "."), git("commit", "-m", "2"), git("tag", b3.SIGNALS_TAG)
    with pytest.raises(SetupError, match="not committed"):
        b3.check_order()
    put(b3.SALES_PATH, "a"), put(b3.FX_PATH, "a")
    git("add", "."), git("commit", "-m", "3")
    with pytest.raises(SetupError, match="Push it first"):
        b3.check_order()
    git("push", "origin", "--tags")
    assert len(b3.check_order()) == 4
    put(tmp_path / "rules.md", "b")
    with pytest.raises(SetupError, match="has changed since"):
        b3.check_order()
    put(tmp_path / "rules.md", "a"), put(b3.SALES_PATH, "b")
    git("add", "."), git("commit", "-m", "4")
    with pytest.raises(SetupError, match="changed after"):
        b3.check_order()
