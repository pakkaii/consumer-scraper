"""Second test (rules2.md): quarter mapping, predictors, the exact test and the order guards."""

import hashlib
import subprocess
from decimal import Decimal as D

import pytest

from tone_signal import backtest2 as b2
from tone_signal.backtest import shuffle_chance
from tone_signal.settings import SetupError

F, S, N = b2.FASTER, b2.SLOWER, b2.NONE


def test_calendar_mapping():
    assert b2.calendar_quarter("FY2024Q1") == "2023Q2"
    assert b2.calendar_quarter("FY2024Q3") == "2023Q4"
    assert b2.calendar_quarter("FY2024Q4") == "2024Q1"
    assert b2.months("FY2024Q4") == ["2024-01", "2024-02", "2024-03"]
    assert b2.months("FY2027Q2") == ["2026-07", "2026-08", "2026-09"]


def test_idc_signal_uses_one_firm_for_both_quarters():
    idc = {"2023Q1": {"IDC": D("-29.0")}, "2023Q2": {"IDC": D("-13.4"), "Gartner": D("-16.6")},
           "2023Q3": {"Gartner": D("-9.0")}, "2023Q4": {"IDC": D("-2.7"), "Gartner": D("0.3")}}
    out = b2.idc_signals(idc, ["FY2024Q1", "FY2024Q2", "FY2024Q3"])
    assert out["FY2024Q1"]["source"] == "IDC" and out["FY2024Q1"]["signal"] == pytest.approx(15.6)
    assert out["FY2024Q2"]["source"] == "Gartner" and out["FY2024Q2"]["signal"] == pytest.approx(7.6)
    assert out["FY2024Q3"]["source"] == "Gartner"                      # IDC has no 2023Q3, so Gartner for both
    assert b2.idc_signals({"2023Q2": {"IDC": D("1.0")}, "2023Q1": {"Gartner": D("1.0")}}, ["FY2024Q1"])["FY2024Q1"]["signal"] is None
    tie = b2.idc_signals({"2023Q2": {"IDC": D("1.0")}, "2023Q1": {"IDC": D("1.0")}}, ["FY2024Q1"])["FY2024Q1"]
    assert tie["signal"] == 0 and tie["close_call"] and b2.predict(tie["signal"]) == S


NL = chr(10)


def _trends_csv(value=lambda month: 50, header="Category: All categories" + NL + NL + "Month,Logitech: (Worldwide)" + NL):
    rows = [f"{m},{value(m)}" for m in b2.month_range("2004-01", "2026-10")]
    return header + NL.join(rows) + NL


def test_trends_file_and_growth(tmp_path):
    path = tmp_path / "t.csv"
    special = {"2022-04": 10, "2022-05": 10, "2022-06": "<1", "2023-04": 20, "2023-05": 20, "2023-06": 20}
    path.write_text(_trends_csv(lambda m: special.get(m, 50)), encoding="utf-8")
    values = b2.read_trends_file(path)
    assert values["2022-06"] == 0.5
    assert b2.trends_growth(values, "FY2024Q1") == pytest.approx(60 / 20.5 - 1)
    # text months, quoted cells and a BOM are read; a missing month, a weekly file or a bad value are refused
    from datetime import datetime
    text = chr(0xFEFF) + 'Time,"Logitech"' + NL + NL.join(
        f'"{datetime.strptime(m, "%Y-%m"):%b %Y}",5' for m in b2.month_range("2004-01", "2026-10")) + NL
    path.write_text(text, encoding="utf-8")
    assert len(b2.read_trends_file(path)) == 274
    for bad in (_trends_csv().replace("2025-05,50" + NL, ""), _trends_csv(header="Week,Logitech" + NL),
                _trends_csv().replace("2025-05,50", "2025-05,nan"), _trends_csv() + "2026-11,3" + NL):
        path.write_text(bad, encoding="utf-8")
        with pytest.raises(b2.SetupError):
            b2.read_trends_file(path)


def test_trends_manifest_is_checked(tmp_path):
    folder = tmp_path / "trends"
    folder.mkdir()
    rows = []
    for i, day in enumerate(["2026-11-21", "2026-11-22", "2026-11-23"]):
        f = folder / f"pull_{i}.csv"
        f.write_text(_trends_csv(), encoding="utf-8")
        rows.append(f"pull_{i}.csv,{day},{hashlib.sha256(f.read_bytes()).hexdigest()},topic,")
    manifest = tmp_path / "m.csv"
    manifest.write_text("file,download_date,sha256,kind,notes" + NL + NL.join(rows) + NL, encoding="utf-8")
    assert len(b2.read_trends(manifest, folder)) == 3
    same_day = manifest.read_text(encoding="utf-8").replace("2026-11-22", "2026-11-21")
    (tmp_path / "m2.csv").write_text(same_day, encoding="utf-8")
    with pytest.raises(SetupError, match="different days"):
        b2.read_trends(tmp_path / "m2.csv", folder)
    (folder / "pull_0.csv").write_text(_trends_csv(lambda m: 51), encoding="utf-8")
    with pytest.raises(SetupError, match="SHA-256"):
        b2.read_trends(manifest, folder)


def test_change_flags():
    assert b2.crosses_change("FY2022Q4", ["2022-01"])          # Jan-Mar 2022 against 2021
    assert not b2.crosses_change("FY2024Q1", ["2022-01"])
    assert b2.trends_change_months([{"notes": "change:2024-01 shown"}]) == ["2016-01", "2022-01", "2024-01"]


def test_idc_file_is_read_strictly(tmp_path):
    path = tmp_path / "idc.csv"
    head = "calendar_quarter,firm,growth_pct,release_date,url,quote" + NL
    path.write_text(head + '2023Q2,IDC,-13.4,2023-07-10,https://x,"text, with comma"' + NL, encoding="utf-8")
    assert b2.read_idc(path) == {"2023Q2": {"IDC": D("-13.4")}}
    for bad in ("2023 Q2,IDC,-13.4,d,u,q", "2023Q2,IDC,-13.45,d,u,q", "2023Q2,IDC,-13.4,d,u", "2023Q2,Canalys,1,d,u,q"):
        path.write_text(head + bad + NL, encoding="utf-8")
        with pytest.raises(SetupError):
            b2.read_idc(path)


def test_exact_p_matches_the_hypergeometric_formula_and_handles_no_prediction():
    preds = [F] * 7 + [S] * 7
    for acts in ([F] * 7 + [S] * 7, [F] * 6 + [S] * 8, [S, F] * 7):
        k = sum(a == F for a in acts)
        h = b2.hits(preds, acts)
        assert b2.exact_p(preds, acts) == pytest.approx(shuffle_chance(h, 14, 7, k))
    assert b2.exact_p(preds, [F] * 7 + [S] * 7) == pytest.approx(1 / 3432)
    # a quarter without a prediction can never hit, so the same score is harder to reach
    with_gap = [N] + preds[1:]
    assert b2.hits(with_gap, preds) == 13
    assert b2.exact_p(with_gap, preds) == pytest.approx(1 / 3432 + 0)     # only the perfect deal reaches 13


def test_pass_table_for_an_even_split():
    table = {row["actual_faster"]: row["hits_needed"] for row in b2.pass_table([F] * 7 + [S] * 7)}
    assert table[7] == 12                 # 11 cannot happen with a 7/7 split
    assert table[6] == 13 and table[8] == 13
    assert table[0] is None and table[14] is None


def test_baselines_and_slope():
    growth = {"FY2022Q4": 0.0, "FY2023Q1": 1.0, "FY2023Q2": 0.5, "FY2023Q3": 2.0, "FY2023Q4": 1.0,
              "FY2024Q1": 3.0, "FY2024Q2": 2.0}
    base = b2.baselines(growth, ["FY2024Q1", "FY2024Q2"])
    assert base["same change as last quarter"] == [S, F]
    assert base["comps"] == [S, F]                 # a year earlier: FY2023Q1 sped up, FY2023Q2 slowed
    assert b2.slope([1.0, 2.0], [2.0, 4.0]) == pytest.approx(2.0)


def _fake_trends(root):
    rows = []
    for name, day in (("a.csv", "2026-11-21"), ("b.csv", "2026-11-22"), ("c.csv", "2026-11-23")):
        (root / "data/predictors/trends" / name).write_text("x" + NL, encoding="utf-8")
        rows.append(f"{name},{day},h,topic,")
    (root / "data/predictors/trends_manifest.csv").write_text(
        "file,download_date,sha256,kind,notes" + NL + NL.join(rows) + NL, encoding="utf-8")


def _git(repo, *args):
    import os
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True,
                   env={"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
                        "GIT_COMMITTER_EMAIL": "t@example.invalid", "PATH": os.environ["PATH"],
                        "SYSTEMROOT": os.environ.get("SYSTEMROOT", "")})


def test_order_guard(tmp_path, monkeypatch):
    root = tmp_path / "repo with spaces"
    for path in b2.PINNED_AT_PREREG:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("v1\n", encoding="utf-8")
    monkeypatch.setattr(b2, "ROOT", root)
    monkeypatch.setattr(b2, "IDC_PATH", root / "data/predictors/idc.csv")
    monkeypatch.setattr(b2, "TRENDS_DIR", root / "data/predictors/trends")
    monkeypatch.setattr(b2, "SIZE_MODEL_PATH", root / "data/phase9_size_model.json")
    monkeypatch.setattr(b2, "TRENDS_MANIFEST", root / "data/predictors/trends_manifest.csv")
    monkeypatch.setattr(b2, "PREDICTIONS_CSV", root / "data/phase9_predictions.csv")
    monkeypatch.setattr(b2, "HOLDOUT_PATH", root / "data/financials/revenue_holdout2.csv")
    monkeypatch.setattr(b2, "check_tag_pushed", lambda tag, commit: None)
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "plan")
    _git(root, "tag", b2.PREREG_TAG)
    with pytest.raises(SetupError, match="both tags"):
        b2.check_order()
    (root / "data/predictors/trends").mkdir(parents=True)
    _fake_trends(root)
    (root / "data/predictors/idc.csv").write_text("x\n", encoding="utf-8")
    (root / "data/phase9_predictions.csv").write_text("x\n", encoding="utf-8")
    (root / "data/phase9_size_model.json").write_text("{}\n", encoding="utf-8")
    holdout = root / "data/financials/revenue_holdout2.csv"
    holdout.write_text("too early\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "predictors and revenue together")
    _git(root, "tag", b2.PREDICTIONS_TAG)
    with pytest.raises(SetupError, match="before"):
        b2.check_order()
    _git(root, "rm", "-q", "data/financials/revenue_holdout2.csv")
    _git(root, "commit", "-qm", "remove")
    _git(root, "tag", "-f", b2.PREDICTIONS_TAG)
    holdout.write_text("revenue\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "revenue after the tag")
    with pytest.raises(SetupError, match="before"):     # first add is still the early one
        b2.check_order()


def test_order_guard_passes_and_catches_later_edits(tmp_path, monkeypatch):
    root = tmp_path / "r"
    for path in b2.PINNED_AT_PREREG:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("v1\n", encoding="utf-8")
    for name, rel in (("IDC_PATH", "data/predictors/idc.csv"), ("TRENDS_MANIFEST", "data/predictors/trends_manifest.csv"),
                      ("PREDICTIONS_CSV", "data/phase9_predictions.csv"),
                      ("HOLDOUT_PATH", "data/financials/revenue_holdout2.csv")):
        monkeypatch.setattr(b2, name, root / rel)
    monkeypatch.setattr(b2, "TRENDS_DIR", root / "data/predictors/trends")
    monkeypatch.setattr(b2, "SIZE_MODEL_PATH", root / "data/phase9_size_model.json")
    monkeypatch.setattr(b2, "ROOT", root)
    monkeypatch.setattr(b2, "check_tag_pushed", lambda tag, commit: None)
    _git(root, "init", "-q")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "plan")
    _git(root, "tag", b2.PREREG_TAG)
    (root / "data/predictors/trends").mkdir(parents=True)
    _fake_trends(root)
    (root / "data/predictors/idc.csv").write_text("x\n", encoding="utf-8")
    (root / "data/phase9_predictions.csv").write_text("x\n", encoding="utf-8")
    (root / "data/phase9_size_model.json").write_text("{}\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "predictors")
    _git(root, "tag", b2.PREDICTIONS_TAG)
    holdout = root / "data/financials/revenue_holdout2.csv"
    holdout.write_text("revenue\n", encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "revenue")
    assert set(b2.check_order()) == {"prereg", "predictions", "holdout_added"}
    (root / "data/predictors/idc.csv").write_text("changed\n", encoding="utf-8")
    _git(root, "commit", "-qam", "edit a predictor")
    with pytest.raises(SetupError, match="pinned at phase9-predictions"):
        b2.check_order()
