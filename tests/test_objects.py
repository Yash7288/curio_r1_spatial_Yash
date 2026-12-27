"""Part 2: objects. All rooms and objects here are invented, not taken from observations.jsonl."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "round1/track3_spatial/starter"))
from world_model import HEADING_DEG, WorldModel  # noqa: E402


def thing(det_id, label, x, y, color=None, on=None, hidden=False):
    """An object x, y metres from the room centre."""
    return {"det_id": det_id, "label": label, "x": x, "y": y, "color": color, "on": on,
            "hidden": hidden}


def detect(item, heading):
    """What the camera reports for that object when the agent faces this way."""
    bearing = math.degrees(math.atan2(item["y"], item["x"])) - HEADING_DEG[heading]
    return {"det_id": item["det_id"], "label": item["label"], "confidence": 0.9,
            "bearing_deg": bearing, "distance_m": math.hypot(item["x"], item["y"]),
            "partially_visible": item["hidden"],
            "attributes": {"color": item["color"]} if item["color"] else {},
            "relations": [{"type": "on", "target": item["on"]}] if item["on"] else []}


def observe(step, *things, room="A", heading="N", xy=(0, 0)):
    return {"t": step, "location_id": room, "pose": {"x": xy[0], "y": xy[1], "heading": heading},
            "exits": [], "last_action": None, "last_outcome": None,
            "detections": [detect(item, heading) for item in things]}


def objects_after(*observations):
    wm = WorldModel()
    for observation in observations:
        wm.update_world_model(observation)
    return wm.get_map()["objects"]


def test_same_object_keeps_one_id_and_a_history():
    objects = objects_after(observe(0, thing("d0", "vase", 1, 1, "blue")),
                            observe(1, thing("d0", "vase", 1, 1, "blue")))
    assert list(objects) == ["vase_1"]
    assert [h["step"] for h in objects["vase_1"]["history"]] == [0, 1]


def test_det_id_and_order_do_not_matter():
    objects = objects_after(
        observe(0, thing("d0", "vase", 1, 1), thing("d1", "clock", -1, 1)),
        observe(1, thing("d0", "clock", -1, 1), thing("d1", "vase", 1, 1)))
    assert sorted(objects) == ["clock_1", "vase_1"]
    assert objects["vase_1"]["last_seen_step"] == 1


def test_matches_when_facing_another_way():
    objects = objects_after(*[observe(step, thing("d0", "vase", 1, 0.5), heading=heading)
                              for step, heading in enumerate("NESW")])
    assert list(objects) == ["vase_1"]


def test_matches_when_pose_is_noisy():
    objects = objects_after(observe(0, thing("d0", "vase", 1, 1), xy=(0.4, 0.4)),
                            observe(1, thing("d0", "vase", 1, 1), xy=(-0.4, -0.4)))
    assert list(objects) == ["vase_1"]
    assert math.dist(objects["vase_1"]["xy"], (1, 1)) < 1e-9


def test_identical_cups_stay_separate():
    # They are closer together than the match limit, and swap det_ids.
    objects = objects_after(
        observe(0, thing("d0", "cup", 0, 1, "red"), thing("d1", "cup", 0.3, 1, "red")),
        observe(1, thing("d0", "cup", 0.3, 1, "red"), thing("d1", "cup", 0, 1, "red")))
    assert sorted(objects) == ["cup_1", "cup_2"]
    assert math.dist(objects["cup_1"]["offset"], (0, 1)) < 1e-9
    assert math.dist(objects["cup_2"]["offset"], (0.3, 1)) < 1e-9


def test_different_colours_do_not_match():
    objects = objects_after(observe(0, thing("d0", "cup", 0, 1, "red")),
                            observe(1, thing("d0", "cup", 0, 1, "blue")))
    assert sorted(objects) == ["cup_1", "cup_2"]


def test_different_rooms_do_not_match():
    objects = objects_after(observe(0, thing("d0", "cup", 0, 1, "red")),
                            observe(1, thing("d0", "cup", 0, 1, "red"), room="B"))
    assert [objects[i]["location"] for i in ("cup_1", "cup_2")] == ["A", "B"]


def test_far_apart_does_not_match():
    near = objects_after(observe(0, thing("d0", "cup", 0, 1)), observe(1, thing("d0", "cup", 0.4, 1)))
    far = objects_after(observe(0, thing("d0", "cup", 0, 1)), observe(1, thing("d0", "cup", 0.6, 1)))
    assert (len(near), len(far)) == (1, 2)


def test_hidden_object_gets_its_colour_later():
    objects = objects_after(observe(0, thing("d0", "cup", 0, 1, hidden=True)),
                            observe(1, thing("d0", "cup", 0, 1, "red")))
    assert list(objects) == ["cup_1"]
    assert objects["cup_1"]["state"] == {"partially_visible": False, "attributes": {"color": "red"}}


def test_hidden_sighting_does_not_erase_facts():
    objects = objects_after(
        observe(0, thing("d0", "cup", 0, 1, "red", on="d1"), thing("d1", "shelf", 0, 1.2)),
        observe(1, thing("d0", "cup", 0, 1, hidden=True), thing("d1", "shelf", 0, 1.2)))
    cup = objects["cup_1"]
    assert cup["state"] == {"partially_visible": True, "attributes": {"color": "red"}}
    assert cup["relations"] == [{"type": "on", "target": "shelf_1"}]
    assert (cup["history"][1]["attributes"], cup["history"][1]["relations"]) == ({}, [])


def test_relations_use_permanent_ids():
    objects = objects_after(
        observe(0, thing("d0", "cup", 0, 1, "red", on="d1"), thing("d1", "shelf", 0, 1.2)),
        observe(1, thing("d0", "shelf", 0, 1.2), thing("d1", "cup", 0, 1, "red", on="d0")))
    expected = [{"type": "on", "target": "shelf_1"}]
    assert objects["cup_1"]["relations"] == expected
    assert [h["relations"] for h in objects["cup_1"]["history"]] == [expected, expected]
