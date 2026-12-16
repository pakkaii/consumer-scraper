"""Third test: which products count, how the sample is drawn, and the stops before scoring."""

import argparse
import gzip
import json

import pytest

from tone_signal import backtest3 as b3
from tone_signal import panel3 as p3
from tone_signal.settings import SetupError


def _company(store, title, *categories, main="All Electronics"):
    match = p3.company_of({"store": store, "title": title, "categories": ["Electronics", *categories], "main_category": main})
    return match[0] if match else None


def test_store_must_be_the_brand_itself():
    assert _company("PILOT", "Pilot G2 pens") == _company("Pilot", "x") == "Pilot"
    assert _company("Pilot Automotive", "x") is None and _company("for Nintendo", "x") is None
    assert _company("Koss", "Koss Porta Pro (Renewed)") is None and _company("Amazon Renewed", "Koss") is None
    assert p3.company_of({"store": "ROCCAT", "title": "Kone", "categories": []}) == ("Turtle Beach", "2019-06-01")


@pytest.mark.parametrize("title,counts", [
    ("Garmin vívofit Fitness Band", True), ("Garmin Forerunner 235", True), ("Garmin 010-12883-00 HRM-Dual Heart Rate Monitor", True),
    ("Garmin Edge 530 GPS Cycling Computer", True), ("Garmin RV 890 with Edge-to-Edge 8 inch Display", False),
    ("Garmin fēnix 6S Premium Multisport GPS Watch", False), ("Garmin Instinct, Heart Rate Monitoring", False),
    ("Band for Forerunner 935 and fenix 5", False), ("Garmin nüvi 52LM", False), ("Garmin USB Cable", False),
    ("Garmin Approach S20 Golf Watch", False), ("Garmin Venu Sq", True)])
def test_garmin_fitness_only(title, counts):
    assert (_company("Garmin", title) == "Garmin") == counts


def test_nikon_and_brother():
    photo = "Camera & Photo"
    assert _company("Nikon", "Nikon D3300 with 18-55mm lens", photo) == "Nikon"
    assert _company("Nikon", "Nikon DK-21M Magnifying Eyepiece", photo) == "Nikon"
    assert _company("Nikon", "PROSTAFF 3S 10x42", photo) is None and _company("Nikon", "Travel optic", photo, "Binoculars & Scopes") is None
    assert _company("Nikon", "Dropcam Pro", photo, "Video Surveillance") is None
    assert _company("Brother", "Brother MFC-J480DW Printer with Fax") == "Brother"
    assert _company("Brother", "LC203M", "Printers & Accessories") == "Brother"
    assert _company("Brother", "Brother GX-6750 Typewriter") is None and _company("Brother", "Brother FAX-575 Personal Fax") is None


def _review(user, asin="A", stamp=1500000000000, **extra):
    return {"user_id": user, "parent_asin": asin, "asin": asin, "timestamp": stamp, "rating": 4.0, "title": "t", "text": "x", **extra}


def test_read_review():
    products, wanted = {"A": ("Koss", ""), "R": ("Turtle Beach", "2019-06-01")}, p3.wanted_cells()
    row = p3.read_review(_review("u"), products, wanted)
    assert (row["company"], row["quarter"], row["rating"]) == ("Koss", "2017Q3", 4)
    assert p3.read_review(_review("u", asin="R"), products, wanted) is None             # before ROCCAT was bought
    assert p3.read_review(_review("u", asin="R", stamp=1559347200000), products, wanted)["quarter"] == "2019Q2"
    for bad in ({"asin": "Z", "parent_asin": "Z"}, {"rating": None}, {"title": "", "text": ""}, {"timestamp": 1000000000000}):
        assert p3.read_review(_review("u", **bad), products, wanted) is None


def test_sample_takes_lowest_keys_once(tmp_path, monkeypatch):
    for name in ("RAW", "PER_QUARTER", "CATEGORIES"):
        monkeypatch.setattr(p3, name, {"RAW": tmp_path, "PER_QUARTER": 5, "CATEGORIES": ["One", "Two"]}[name])
    for name in ("One", "Two"):                        # the same reviews appear in both category files
        with gzip.open(tmp_path / f"{name}.jsonl.gz", "wt", encoding="utf-8") as handle:
            for n in range(20):
                handle.write(json.dumps(_review(f"u{n}", rating=5.0 if n < 10 else 3.0)) + "\n")
    for name in ("PRODUCTS_PATH", "STARS_PATH", "PLAN_PATH"):
        monkeypatch.setattr(b3, name, tmp_path / f"{name}.csv")
    monkeypatch.setattr(p3, "SAMPLE_TEXT_PATH", tmp_path / "text.csv")
    b3.write_rows([{"parent_asin": "A", "company": "Koss", "counts_from": ""}], b3.PRODUCTS_PATH)

    class Here:
        def __init__(self, *_): pass
        def __enter__(self): return self
        def __exit__(self, *_): return False
        map = staticmethod(lambda f, items: [f(i) for i in items])
    monkeypatch.setattr(p3, "ProcessPoolExecutor", Here)
    assert p3.build_sample() == 0
    star = [r for r in b3._rows(b3.STARS_PATH) if r["reviews"] != "0"]
    assert len(star) == 1 and star[0]["reviews"] == "20" and float(star[0]["mean_rating"]) == 4
    keys = sorted(p3.review_key(f"u{n}", "A", 1500000000000) for n in range(20))
    assert [r["review_key"] for r in b3._rows(b3.PLAN_PATH)] == keys[:5] == [r["review_key"] for r in b3._rows(tmp_path / "text.csv")]


def test_check_set_comparison_and_gate(tmp_path, monkeypatch):
    baseline = [{"review_key": k, "baseline_tone": "1.0"} for k in "ab"]
    assert p3.compare_check(baseline, {"a": {"tone": "1.2"}, "b": {"tone": "1.2"}}, 0.3)["passed"]
    moved = p3.compare_check(baseline, {"a": {"tone": "0.5"}, "b": {"tone": "0.7"}}, 0.3)
    assert not moved["passed"] and moved["mean_tone_moved_by"] == -0.4
    with pytest.raises(SetupError):
        p3.compare_check(baseline, {"a": {"tone": "1"}}, 0.3)
    monkeypatch.setattr(p3, "CHECK_RESULT_PATH", tmp_path / "c.json")
    with pytest.raises(SetupError, match="check first"):
        p3.require_check("m", "v")
    for passed, version in ((False, "v"), (True, "other")):
        p3.CHECK_RESULT_PATH.write_text(json.dumps({"passed": passed, "model": "m", "rubric_version": version}), encoding="utf-8")
        with pytest.raises(SetupError, match="did not pass"):
            p3.require_check("m", "v")
    p3.CHECK_RESULT_PATH.write_text(json.dumps({"passed": True, "model": "m", "rubric_version": "v"}), encoding="utf-8")
    p3.require_check("m", "v")


def test_nothing_is_sent_before_the_lists_are_committed(tmp_path, monkeypatch):
    from tone_signal import score
    monkeypatch.setattr(b3, "PLAN_PATH", tmp_path / "plan.csv")
    b3.write_rows([{"review_key": "a"}], b3.PLAN_PATH)
    monkeypatch.setattr(p3, "SAMPLE_TEXT_PATH", tmp_path / "text.csv")
    b3.write_rows([{"review_key": "a", "title": "t", "text": "x"}], p3.SAMPLE_TEXT_PATH)
    monkeypatch.setattr(b3, "SCORES_PATH", tmp_path / "scores.csv")
    monkeypatch.setattr(score, "run", lambda *a, **k: pytest.fail("sent"))
    monkeypatch.setattr(p3, "require_check", lambda *a: None)

    def refuse(paths):
        raise SetupError("must be committed")
    monkeypatch.setattr(p3, "require_committed", refuse)
    args = argparse.Namespace(command="score", limit=1, all=False, dry_run=False)
    with pytest.raises(SetupError, match="must be committed"):
        p3.score_reviews(args)
    args.dry_run = True
    assert p3.score_reviews(args) == 0
