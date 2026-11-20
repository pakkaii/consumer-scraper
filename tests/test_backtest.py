"""The Phase 7 rule, its scoring and its guards."""

import subprocess

import pytest

from tone_signal import backtest
from tone_signal.backtest import (ABOVE, NOT_ABOVE, build_rows, chance_of_at_least, classify,
                                  documented_predictions, documented_rule, documented_thresholds, growth,
                                  quarter_range, read_holdout_revenue, read_revenue, score, shift,
                                  shuffle_chance, split_quarters, thresholds, two_year_growth,
                                  two_year_quarters, two_year_rows)
from tone_signal.settings import SetupError

RULE = ("```rule\nsignal_threshold = -0.09735\ngrowth_threshold = 0.0905624073\n"
        "two_year_growth_threshold = 0.2213155365\nholdout_first = FY2022Q1\nholdout_last = FY2023Q4\nsignal_commit = 141a825\n```\n")


def _signal_rows(first, signals):
    labels = quarter_range(first, shift(first, len(signals) - 1))
    return [{"fiscal_quarter": q, "signal": "" if s is None else str(s), "signal_se": "0.05"}
            for q, s in zip(labels, signals)]


def test_quarter_labels():
    assert shift("FY2021Q4", 1) == "FY2022Q1"
    assert shift("FY2022Q1", -4) == "FY2021Q1"
    assert quarter_range("FY2021Q3", "FY2022Q2") == ["FY2021Q3", "FY2021Q4", "FY2022Q1", "FY2022Q2"]
    with pytest.raises(SetupError):
        shift("2022Q1", 0)


def test_growth_uses_the_same_quarter_a_year_earlier_by_label():
    revenue = {"FY2021Q1": 100, "FY2022Q1": 125, "FY2021Q4": 999}
    assert growth(revenue, "FY2022Q1") == pytest.approx(0.25)
    assert growth(revenue, "FY2022Q2") is None


def test_two_year_growth_uses_the_same_quarter_two_years_earlier():
    revenue = {"FY2020Q1": 80, "FY2021Q1": 100, "FY2022Q1": 120, "FY2021Q4": 999}
    assert two_year_growth(revenue, "FY2022Q1") == pytest.approx(0.5)
    assert two_year_growth(revenue, "FY2021Q1") is None
    rows = _signal_rows("FY2022Q1", [0.0])
    [row] = two_year_rows(rows, {"FY2022Q1": 120}, revenue, ["FY2022Q1"])
    assert row["revenue_growth"] == pytest.approx(0.5)
    with pytest.raises(SetupError):
        two_year_rows(rows, {"FY2022Q1": 120}, {"FY2021Q1": 100}, ["FY2022Q1"])   # no base two years back


def test_two_year_training_quarters_start_where_the_base_exists():
    revenue = {q: 100 for q in quarter_range("FY2015Q1", "FY2021Q4")}
    train = quarter_range("FY2016Q1", "FY2021Q4")
    assert two_year_quarters(train, revenue) == quarter_range("FY2017Q1", "FY2021Q4")
    del revenue["FY2018Q2"]
    with pytest.raises(SetupError):
        two_year_quarters(train, revenue)


def test_split_is_pinned_to_the_quarters_named_in_rules_md():
    rows = _signal_rows("FY2020Q1", [0.1] * 12)     # FY2020Q1 to FY2022Q4
    train, held = split_quarters(rows, "FY2022Q1", "FY2022Q4", 4)
    assert train[0] == "FY2020Q1" and train[-1] == "FY2021Q4" and held == quarter_range("FY2022Q1", "FY2022Q4")
    later = rows + _signal_rows("FY2023Q1", [0.2] * 4)   # new later quarters do not move the split
    assert split_quarters(later, "FY2022Q1", "FY2022Q4", 4) == (train, held)
    with pytest.raises(SetupError):
        split_quarters(rows, "FY2022Q1", "FY2022Q4", 8)   # config disagrees
    gap = [r for r in rows if r["fiscal_quarter"] != "FY2021Q2"]
    with pytest.raises(SetupError):
        split_quarters(gap, "FY2022Q1", "FY2022Q4", 4)


def test_ties_count_as_not_above():
    assert classify(0.1, 0.1) == NOT_ABOVE
    assert classify(0.1000001, 0.1) == ABOVE


def test_thresholds_are_training_medians():
    training = [{"signal": s, "revenue_growth": g} for s, g in [(-0.2, 0.05), (0.0, 0.10), (0.1, 0.30), (0.3, 0.02)]]
    assert thresholds(training) == (pytest.approx(0.05), pytest.approx(0.075))


def test_score_marks_hits_close_calls_and_the_last_quarter_comparison():
    rows = [{"fiscal_quarter": "FY2022Q1", "signal": 0.2, "signal_se": 0.05, "revenue_growth": 0.2},
            {"fiscal_quarter": "FY2022Q2", "signal": 0.05, "signal_se": 0.05, "revenue_growth": 0.0},
            {"fiscal_quarter": "FY2022Q3", "signal": 0.1, "signal_se": 0.05, "revenue_growth": 0.0}]
    out = score(rows, signal_threshold=0.0, growth_threshold=0.1, previous_growth=0.0)
    assert [r["prediction"] for r in out] == [ABOVE, ABOVE, ABOVE]
    assert [r["hit"] for r in out] == [True, False, False]
    assert [r["close_call"] for r in out] == [False, True, False]   # exactly 2 SE away is not a close call
    assert [r["last_quarter_prediction"] for r in out] == [NOT_ABOVE, ABOVE, NOT_ABOVE]
    with pytest.raises(SetupError):
        score([rows[0], rows[2]], 0.0, 0.1, None)


def test_held_out_growth_uses_the_year_earlier_figure_from_its_own_filing():
    rows = _signal_rows("FY2021Q1", [0.0] * 5)
    revenue = {"FY2021Q1": 100, "FY2022Q1": 120}
    [stored] = build_rows(rows, revenue, ["FY2022Q1"])
    [printed] = build_rows(rows, revenue, ["FY2022Q1"], prior_year={"FY2022Q1": 96})
    assert stored["revenue_growth"] == pytest.approx(0.20)
    assert printed["revenue_growth"] == pytest.approx(0.25)
    with pytest.raises(SetupError):
        build_rows(rows, {"FY2022Q1": 120}, ["FY2022Q1"])


def test_rule_block_is_read_strictly():
    rule = documented_rule(RULE)
    assert rule["signal_threshold"] == -0.09735 and rule["holdout_first"] == "FY2022Q1"
    assert documented_thresholds(RULE.replace("-0.09735", "−0.09735")) == (-0.09735, 0.0905624073)
    for bad in ("no block here", RULE.replace("signal_commit = 141a825\n", ""),
                RULE.replace("= -0.09735", "= -0.09.735"), RULE.replace("holdout_last", "holdout_end"),
                RULE.replace("signal_commit", "signal_commit = 1\nsignal_commit")):
        with pytest.raises(SetupError):
            documented_rule(bad)


def test_predictions_block():
    text = "```predictions\nFY2022Q1  0.3067 above\nFY2023Q1 -0.2640 not above\n```"
    assert documented_predictions(text) == {"FY2022Q1": (0.3067, ABOVE), "FY2023Q1": (-0.264, NOT_ABOVE)}
    with pytest.raises(SetupError):
        documented_predictions("```predictions\nFY2022Q1 0.3 maybe\n```")


def test_chance_of_at_least():
    assert chance_of_at_least(8, 8) == pytest.approx(1 / 256)
    assert chance_of_at_least(7, 8) == pytest.approx(9 / 256)
    assert chance_of_at_least(0, 8) == pytest.approx(1.0)


def test_shuffle_chance_keeps_the_rules_split():
    # 6 "above" calls, 6 actual "above": all 8 right only if the six calls land on the six results
    assert shuffle_chance(8, 8, 6, 6) == pytest.approx(1 / 28)
    assert shuffle_chance(6, 8, 6, 6) == pytest.approx(13 / 28)
    # with one actual "above", hits can only be 1 or 3
    assert shuffle_chance(3, 8, 6, 1) == pytest.approx(0.75)
    assert shuffle_chance(0, 8, 6, 1) == pytest.approx(1.0)


def test_readers_refuse_bad_files(tmp_path):
    path = tmp_path / "revenue.csv"
    path.write_text("fiscal_quarter,net_sales_usd_thousands\nFY2021Q1,\"1,234\"\n", encoding="utf-8")
    with pytest.raises(SetupError):
        read_revenue(path)
    path.write_text("fiscal_quarter,net_sales_usd_thousands\nFY2021Q1,1\nFY2021Q1,2\n", encoding="utf-8")
    with pytest.raises(SetupError):
        read_revenue(path)
    holdout = tmp_path / "revenue_holdout.csv"
    header = ("fiscal_quarter,net_sales_usd_thousands,prior_year_net_sales_usd_thousands,source,quartr_document_ids,"
              "release_net_sales_usd_thousands,release_prior_year_net_sales_usd_thousands\n")
    holdout.write_text(header + "FY2022Q1,10,8,10-Q,1,,9\n", encoding="utf-8")
    [row] = read_holdout_revenue(holdout, ["FY2022Q1"])
    assert row["net_sales"] == 10 and row["prior_year_net_sales"] == 8
    assert row["release_net_sales"] is None and row["release_prior_year_net_sales"] == 9
    with pytest.raises(SetupError):
        read_holdout_revenue(holdout, ["FY2022Q1", "FY2022Q2"])        # a quarter is missing
    holdout.write_text(header.replace(",release_prior_year_net_sales_usd_thousands", "") + "FY2022Q1,10,8,10-Q,1,\n",
                       encoding="utf-8")
    with pytest.raises(SetupError):
        read_holdout_revenue(holdout, ["FY2022Q1"])                    # release column missing
    holdout.write_text(header + "FY2022Q1,10,8,,1,,\n", encoding="utf-8")
    with pytest.raises(SetupError):
        read_holdout_revenue(holdout, ["FY2022Q1"])                    # no source
    holdout.write_text(header + "FY2022Q1,10,0,10-Q,1,,\n", encoding="utf-8")
    with pytest.raises(SetupError):
        read_holdout_revenue(holdout, ["FY2022Q1"])                    # zero year-earlier figure


def _git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@example.invalid", "PATH": __import__("os").environ["PATH"],
                        "SYSTEMROOT": __import__("os").environ.get("SYSTEMROOT", "")})


@pytest.fixture
def repo(tmp_path, monkeypatch):
    root = tmp_path / "a folder with spaces"
    (root / "data" / "financials").mkdir(parents=True)
    (root / "src" / "tone_signal").mkdir(parents=True)
    for name in backtest.PINNED_FILES:
        (root / name).write_text("v1\n", encoding="utf-8")
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "phase 6")
    monkeypatch.setattr(backtest, "ROOT", root)
    monkeypatch.setattr(backtest, "check_tag_pushed", lambda tag: None)   # no GitHub copy in a scratch repo
    return root


def _head(repo):
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True).stdout.strip()


def test_preregistration_guard(repo):
    holdout = repo / "data" / "financials" / "revenue_holdout.csv"
    phase6 = _head(repo)
    with pytest.raises(SetupError, match="tag"):
        backtest.check_preregistration(holdout, phase6)
    _git(repo, "tag", backtest.PREREG_TAG)
    with pytest.raises(SetupError, match="not committed"):
        backtest.check_preregistration(holdout, phase6)
    holdout.write_text("x\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "held-out revenue")
    assert set(backtest.check_preregistration(holdout, phase6)) == {"prereg", "holdout_added"}
    holdout.write_text("y\n", encoding="utf-8")
    with pytest.raises(SetupError, match="uncommitted"):
        backtest.check_preregistration(holdout, phase6)
    _git(repo, "checkout", "-q", "--", "data/financials/revenue_holdout.csv")
    # a later commit that changes the held-out figures is caught
    holdout.write_text("y\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "change held-out figures")
    with pytest.raises(SetupError, match="changed after"):
        backtest.check_preregistration(holdout, phase6)
    _git(repo, "revert", "--no-edit", "HEAD")
    with pytest.raises(SetupError, match="changed after"):     # reverting is still a later change
        backtest.check_preregistration(holdout, phase6)
    # editing and re-committing rules.md after the tag is caught
    (repo / "rules.md").write_text("v2\n", encoding="utf-8")
    _git(repo, "commit", "-qam", "edit rules")
    with pytest.raises(SetupError, match="pre-registration"):
        backtest.check_preregistration(holdout, phase6)


def test_a_pinned_file_missing_from_the_tag_is_refused(repo):
    _git(repo, "rm", "-q", "--cached", "src/tone_signal/backtest.py")
    _git(repo, "commit", "-qm", "untrack code")
    _git(repo, "tag", backtest.PREREG_TAG)
    with pytest.raises(SetupError, match="not part of the pre-registration"):
        backtest.check_preregistration(repo / "data" / "financials" / "revenue_holdout.csv", _head(repo))


def test_holdout_file_added_with_or_before_the_tag_is_refused(repo):
    holdout = repo / "data" / "financials" / "revenue_holdout.csv"
    holdout.write_text("x\n", encoding="utf-8")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "too early")
    _git(repo, "tag", backtest.PREREG_TAG)
    with pytest.raises(SetupError, match="before or together"):
        backtest.check_preregistration(holdout, _head(repo))


def test_rules_md_matches_the_training_data(tmp_path, monkeypatch):
    """rules.md's numbers and predictions must be what the training quarters and signals give."""
    if not backtest.RULES_PATH.exists() or not backtest.REVENUE_PATH.exists():
        pytest.skip("project data not present")
    monkeypatch.setattr(backtest, "TRAINING_CSV", tmp_path / "training.csv")
    monkeypatch.setattr(backtest, "TRAINING_TWO_YEAR_CSV", tmp_path / "training_two_year.csv")
    monkeypatch.setattr(backtest, "TRAINING_REPORT", tmp_path / "training.md")
    monkeypatch.setattr(backtest, "HOLDOUT_REVENUE_PATH", tmp_path / "not_loaded.csv")   # as before the tag
    monkeypatch.setattr(backtest, "ROOT", tmp_path.parent)
    assert backtest.main([]) == 0
    text = (tmp_path / "training.md").read_text(encoding="utf-8")
    assert "10 of 24" in text and "20 of 23" in text and "Close calls: 14 of 24" in text
    assert "8 of 20" in text and "16 of 19" in text and "Close calls: 11 of 20" in text


def test_holdout_run_scores_both_ways_with_invented_figures(tmp_path, monkeypatch, capsys):
    """End to end with made-up held-out figures (not Logitech's): the git guards are stubbed out here
    because test_preregistration_guard covers them."""
    if not backtest.RULES_PATH.exists() or not backtest.REVENUE_PATH.exists():
        pytest.skip("project data not present")
    held = quarter_range("FY2022Q1", "FY2023Q4")
    sales = {q: 1_000_000 + 1000 * i for i, q in enumerate(held)}
    printed = {q: 900_000 + 7 * i for i, q in enumerate(held)}    # year-earlier figures "printed" in each filing
    holdout = tmp_path / "revenue_holdout.csv"
    rows = [f"{q},{sales[q]},{printed[q]},invented,0,," for q in held]
    holdout.write_text(",".join(backtest.HOLDOUT_COLUMNS) + "\n" + "\n".join(rows) + "\n", encoding="utf-8")
    stored = read_revenue(backtest.REVENUE_PATH)
    for name, path in (("HOLDOUT_REVENUE_PATH", holdout), ("RESULTS_CSV", tmp_path / "results.csv"),
                       ("RESULTS_TWO_YEAR_CSV", tmp_path / "results_two_year.csv"),
                       ("RESULTS_REPORT", tmp_path / "results.md"), ("ROOT", tmp_path.parent)):
        monkeypatch.setattr(backtest, name, path)
    monkeypatch.setattr(backtest, "tag_commit", lambda tag=backtest.PREREG_TAG: "abc")
    monkeypatch.setattr(backtest, "check_preregistration",
                        lambda path, commit: {"prereg": "abc then", "holdout_added": "def later"})
    seeds, real_score = [], backtest.score
    monkeypatch.setattr(backtest, "score", lambda rows, s, g, previous: (seeds.append((rows[0]["fiscal_quarter"], g, previous))
                                                                         or real_score(rows, s, g, previous)))
    assert backtest.main(["--holdout"]) == 0, capsys.readouterr().err
    # the held-out second score is seeded with FY2021 Q4's two-year growth, not its one-year growth
    [(_, _, seed)] = [c for c in seeds if c[0] == "FY2022Q1" and c[1] == pytest.approx(0.2213155365)]
    assert seed == pytest.approx(two_year_growth(stored, "FY2021Q4"))
    text = (tmp_path / "results.md").read_text(encoding="utf-8")
    # one-year growth is about +11% everywhere, so all eight are "above": the six "above" calls hit
    assert "**The rule: 6 of 8.**" in text
    assert "does not pass the 5% line" in text
    # two-year bases: FY2020 from revenue.csv; FY2021 as printed in the FY2022 rows
    import csv
    with open(tmp_path / "results_two_year.csv", encoding="utf-8") as handle:
        out = list(csv.DictReader(handle))
    assert [r["fiscal_quarter"] for r in out] == held
    for r in out:
        q = r["fiscal_quarter"]
        base = stored[shift(q, -8)] if q < "FY2023Q1" else printed[shift(q, -4)]
        assert int(r["two_years_earlier_net_sales"]) == base
        assert int(r["stored_two_years_earlier_net_sales"]) == stored[shift(q, -8)]
        assert float(r["revenue_growth"]) == pytest.approx(sales[q] / base - 1, abs=1e-6)
    # above, above, not, above, then about +11% (not above) for FY2023: hits FY2022 Q1, Q2, Q4, FY2023 Q1, Q2
    assert "**The same predictions: 5 of 8.**" in text
    assert out[0]["last_quarter_prediction"] == ABOVE                 # FY2021 Q4 two-year growth was +146%
    # FY2023 Q1 with the stored (release) FY2021 Q1 figure would be +26.8%, so the note flags the flip
    assert "FY2023Q1 (second score)" in text and "\"above\" instead of \"not above\"" in text
    assert f"| FY2023Q1 | {sales['FY2023Q1']:,} | {printed['FY2023Q1']:,} | {sales['FY2022Q1']:,} | " \
           f"{printed['FY2022Q1']:,} | {stored['FY2021Q1']:,} |" in text


def _rows(predictions, actuals):
    return [{"prediction": p, "actual": a, "hit": p == a} for p, a in zip(predictions, actuals)]


def test_the_verdict_rests_on_the_main_score_only():
    calls = [ABOVE] * 6 + [NOT_ABOVE] * 2
    perfect = _rows(calls, calls)                                    # 8 of 8 with six "above": 1 in 28
    poor = _rows(calls, [NOT_ABOVE] * 6 + [ABOVE] * 2)
    assert "passes the 5% line" in backtest.verdict_lines(perfect, poor)[0]
    lines = backtest.verdict_lines(poor, perfect)
    assert "does not pass" in lines[0] and "does not count as a pass" in lines[1]


def test_held_out_quarters_in_the_training_file_are_refused(tmp_path, monkeypatch, capsys):
    if not backtest.REVENUE_PATH.exists():
        pytest.skip("project data not present")
    leaked = tmp_path / "revenue.csv"
    leaked.write_text(backtest.REVENUE_PATH.read_text(encoding="utf-8") + "FY2022Q1,1,x,1,,\n", encoding="utf-8")
    monkeypatch.setattr(backtest, "REVENUE_PATH", leaked)
    monkeypatch.setattr(backtest, "ROOT", tmp_path.parent)
    assert backtest.main([]) == 2
    assert "held-out quarters" in capsys.readouterr().err
