"""The Jev-against-Claude comparison arithmetic."""

from tone_signal.compare import agreement, pick_disagreements


def _row(tone, reason, seller="false", confidence="0.9"):
    return {"tone": str(tone), "reason": reason, "seller_or_shipping_only": seller, "reason_confidence": confidence}


def test_agreement_counts_only_shared_reviews():
    jev = {"a": _row(3.0, "price"), "b": _row(-4.0, "defect"), "c": _row(0.2, "other"), "only-jev": _row(1, "other")}
    claude = {"a": _row(2.5, "price"), "b": _row(-1.25, "durability"), "c": _row(0.0, "other", seller="true")}
    result = agreement(jev, claude)
    assert result["n"] == 3
    assert round(result["reason"], 3) == 0.667
    assert round(result["seller"], 3) == 0.667
    assert round(result["tone_within_one"], 3) == 0.667      # b is 2.75 apart
    assert result["confusions"][("defect", "durability")] == 1


def test_disagreements_put_tag_mismatches_first_then_tone_gaps():
    jev = {"a": _row(3.0, "price"), "b": _row(-4.0, "defect"), "c": _row(2.0, "other")}
    claude = {"a": _row(2.5, "price"), "b": _row(-4.0, "durability"), "c": _row(-2.0, "other")}
    chosen = pick_disagreements(jev, claude, claude, count=2)
    assert chosen == [("b", "tag"), ("c", "tone")]
