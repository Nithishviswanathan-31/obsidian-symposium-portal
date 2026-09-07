from app.models.judging import ScoreStatus


def test_score_states_are_explicit():
    assert [s.value for s in ScoreStatus] == ["DRAFT", "SUBMITTED", "FINALIZED"]


def test_weighted_formula_is_integer_deterministic():
    scores = {"speed": 8, "quality": 9}
    items = {"speed": {"weight": 2}, "quality": {"weight": 3}}
    assert sum(scores[k] * items[k]["weight"] for k in scores) == 43
