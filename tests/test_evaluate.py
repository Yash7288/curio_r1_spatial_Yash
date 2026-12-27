"""Checks the scoring itself, with small made-up results. It runs none of the scenarios."""
from evaluate import ColourBlindModel, door_status, matches, score, score_matching
from test_objects import observe, thing
from world_model import WorldModel


def decisions(*pairs):
    """Each pair is (the real object, the ID the model gave it)."""
    return [{"step": i, "det_id": "d0", "true": true, "assigned": assigned}
            for i, (true, assigned) in enumerate(pairs)]


def kinds(*pairs):
    return [result["kind"] for result in score_matching(decisions(*pairs))]


def test_a_split_is_counted_once():
    assert kinds(("cup", "cup_1"), ("cup", "cup_2"), ("cup", "cup_2")) == [
        "correct", "split", "correct"]


def test_a_mix_up_is_told_apart_from_a_split():
    assert kinds(("red", "cup_1"), ("blue", "cup_1")) == ["correct", "mix-up"]
    assert kinds(("red", "cup_1"), ("blue", "cup_2"), ("red", "cup_2")) == [
        "correct", "correct", "mix-up"]


def test_wrong_and_missing_doorways_count_as_wrong():
    world = {"doorways": {"A:N": {"sides": {"A": "N"}, "status": "open"}}}
    assert door_status(world, "A", "N") == "open"
    assert door_status(world, "B", "S") == "no doorway recorded"
    checks = [{"step": 0, "room": "A", "direction": "N", "status": "open", "actual": actual}
              for actual in ("open", "blocked", "no doorway recorded")]
    result = score({"decisions": [], "doors": checks, "queries": []})
    assert result["counts"]["doors"] == [1, 3] and len(result["failures"]) == 2


def test_query_needs_every_expected_field():
    answer = {"room": "A", "step": 3, "route": ["A", "B"], "rooms": ["B", "C"], "reason": "Saw a bed."}
    assert matches({"room": "A", "step": 3}, answer)
    assert not matches({"room": "A", "step": 4}, answer)
    assert not matches({"colour": None}, answer)
    assert matches({"rooms": ["C", "B"]}, answer) and not matches({"rooms": ["B"]}, answer)
    assert not matches({"route": ["B", "A"]}, answer)
    assert matches({"reason": {"contains": ["bed"]}}, answer)


def test_unscored_detections_are_left_out():
    result = score({"decisions": decisions(("cup", "cup_1"), (None, "cup_2")), "doors": [], "queries": []})
    assert result["counts"]["matching"] == [0, 1] and result["extra"]["not_scored"] == 1


def test_colour_blind_model_ignores_colour_but_stores_it():
    found = {}
    for model_class in (WorldModel, ColourBlindModel):
        wm = model_class()
        wm.update_world_model(observe(0, thing("d0", "hat", 1, 0, "red")))
        wm.update_world_model(observe(1, thing("d0", "hat", 1, 0, "blue")))
        found[model_class] = wm.get_map()["objects"]
    assert sorted(found[WorldModel]) == ["hat_1", "hat_2"]
    assert list(found[ColourBlindModel]) == ["hat_1"]
    assert found[ColourBlindModel]["hat_1"]["state"]["attributes"] == {"color": "blue"}
