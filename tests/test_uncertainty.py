"""Part 3: uncertainty. All rooms and objects here are invented, not from observations.jsonl.

Rooms A (0, 0) and B (4, 0) are neighbours. D (4, 4) is north of B, C (0, 4) is north of A.
"""
from test_objects import objects_after, observe, thing
from world_model import WorldModel

POSITIONS = {"A": (0, 0), "B": (4, 0), "C": (0, 4), "D": (4, 4)}
EXITS = {"A": ["N", "E"], "B": ["W", "N"], "C": ["S", "E"], "D": ["S", "W"]}


def events(record):
    return [(entry["step"], entry["event"]) for entry in record["history"]]


def look(step, room, move=None, glimpses=None):
    """An observation with exits. Give a direction for a walk, or glimpses for an EXPLORE."""
    observation = observe(step, room=room, xy=POSITIONS[room])
    observation["exits"] = EXITS[room]
    if move:
        observation["last_action"] = {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": move}
        observation["last_outcome"] = {"status": "success"}
    if glimpses:
        observation["last_action"] = {"action": "EXPLORE"}
        observation["last_outcome"] = {"status": "success", "glimpses": glimpses}
    return observation


def map_after(*observations):
    wm = WorldModel()
    for observation in observations:
        wm.update_world_model(observation)
    return wm.get_map()


def test_missing_object_is_kept_and_contradicted():
    vase = objects_after(observe(0, thing("d0", "vase", 1, 1, "blue")), observe(1))["vase_1"]
    assert (vase["status"], vase["location"], vase["last_seen_step"]) == ("contradicted", "A", 0)
    assert events(vase) == [(0, "seen"), (1, "missed")]


def test_object_back_in_its_old_place_is_known():
    vase = thing("d0", "vase", 1, 1, "blue")
    objects = objects_after(observe(0, vase), observe(1), observe(2, vase))
    assert list(objects) == ["vase_1"]
    assert objects["vase_1"]["status"] == "known"
    assert events(objects["vase_1"]) == [(0, "seen"), (1, "missed"), (2, "seen")]


def test_moved_object_keeps_its_id_and_history():
    vase = thing("d0", "vase", 1, 1, "blue")
    objects = objects_after(observe(0, vase), observe(1), observe(2, vase, room="B"))
    assert list(objects) == ["vase_1"]
    record = objects["vase_1"]
    assert (record["location"], record["status"]) == ("B", "known")
    assert events(record) == [(0, "seen"), (1, "missed"), (2, "moved")]
    assert record["history"][0]["room"] == "A"
    assert (record["history"][2]["from_room"], record["history"][2]["to_room"]) == ("A", "B")


def test_moved_identity_is_inferred_with_confidence():
    for color, confidence in (("blue", 0.8), (None, 0.5)):
        vase = thing("d0", "vase", 1, 1, color)
        record = objects_after(observe(0, vase), observe(1), observe(2, vase, room="B"))["vase_1"]
        assert record["identity"] == {"status": "inferred", "confidence": confidence, "source": 2}
        assert record["history"][2]["status"] == "inferred"
        assert record["history"][2]["match_confidence"] == confidence


def test_object_not_missed_is_not_moved():
    vase = thing("d0", "vase", 1, 1, "blue")
    objects = objects_after(observe(0, vase), observe(1, vase, room="B"))
    assert sorted(objects) == ["vase_1", "vase_2"]


def test_different_colour_is_not_moved():
    objects = objects_after(observe(0, thing("d0", "vase", 1, 1, "blue")), observe(1),
                            observe(2, thing("d0", "vase", 1, 1, "green"), room="B"))
    assert sorted(objects) == ["vase_1", "vase_2"]
    assert objects["vase_1"]["status"] == "contradicted"


def test_two_missing_candidates_are_not_guessed():
    objects = objects_after(
        observe(0, thing("d0", "cup", 0, 1, "red"), thing("d1", "cup", 1, 1, "red")),
        observe(1), observe(2, thing("d0", "cup", 0, 1, "red"), room="B"))
    assert sorted(objects) == ["cup_1", "cup_2", "cup_3"]
    assert objects["cup_3"]["possible_matches"] == ["cup_1", "cup_2"]


def test_two_detections_for_one_missing_object_are_not_guessed():
    objects = objects_after(
        observe(0, thing("d0", "cup", 0, 1, "red")), observe(1),
        observe(2, thing("d0", "cup", 0, 1, "red"), thing("d1", "cup", 1, 1, "red"), room="B"))
    assert sorted(objects) == ["cup_1", "cup_2", "cup_3"]
    assert objects["cup_1"]["location"] == "A"
    assert [objects[i]["possible_matches"] for i in ("cup_2", "cup_3")] == [["cup_1"], ["cup_1"]]


def test_relations_of_a_missing_object_end_on_both_sides():
    cup = thing("d0", "cup", 0, 1, "red", on="d1")
    book = thing("d2", "book", 0.2, 1, "blue", on="d0")
    hidden_book = thing("d2", "book", 0.2, 1, hidden=True)  # reports no relations itself
    shelf = thing("d1", "shelf", 0, 1.2)
    objects = objects_after(observe(0, cup, shelf, book), observe(1, shelf, hidden_book))
    assert objects["cup_1"]["relations"] == objects["book_1"]["relations"] == []
    ended = {i: objects[i]["history"][-1] for i in ("cup_1", "book_1")}
    assert ended["cup_1"] == {"step": 1, "event": "relations_ended",
                              "relations": [{"type": "on", "target": "shelf_1"}]}
    assert ended["book_1"] == {"step": 1, "event": "relations_ended",
                               "relations": [{"type": "on", "target": "cup_1"}]}


def test_partially_visible_object_is_not_missed_or_moved():
    vase, hidden = thing("d0", "vase", 1, 1), thing("d0", "vase", 1, 1, hidden=True)
    assert objects_after(observe(0, vase), observe(1, hidden))["vase_1"]["status"] == "known"
    objects = objects_after(observe(0, vase), observe(1), observe(2, hidden, room="B"))
    assert sorted(objects) == ["vase_1", "vase_2"]


def test_glimpsed_room_is_inferred_and_separate():
    world = map_after(look(0, "A"), look(1, "A", glimpses={"E": ["sofa"]}))
    assert list(world["rooms"]) == ["A"] and world["rooms"]["A"]["status"] == "known"
    glimpse = world["glimpsed_rooms"]["glimpse_1"]
    assert (glimpse["status"], glimpse["visited_as"]) == ("inferred", None)
    assert (glimpse["xy"], glimpse["labels"]) == ([4.0, 0.0], ["sofa"])


def test_one_room_glimpsed_twice_is_one_record():
    world = map_after(look(0, "A"), look(1, "B", "E"), look(2, "B", glimpses={"N": ["bed"]}),
                      look(3, "A", "W"), look(4, "C", "N"), look(5, "C", glimpses={"E": ["bed"]}))
    assert list(world["glimpsed_rooms"]) == ["glimpse_1"]
    assert world["glimpsed_rooms"]["glimpse_1"]["seen_through"] == [["B", "N"], ["C", "E"]]


def test_visiting_a_glimpsed_room_keeps_the_glimpse():
    world = map_after(look(0, "A"), look(1, "A", glimpses={"E": ["sofa"]}), look(2, "B", "E"))
    glimpse = world["glimpsed_rooms"]["glimpse_1"]
    assert (glimpse["status"], glimpse["visited_as"]) == ("known", "B")
    assert glimpse["labels"] == ["sofa"]
    assert "B" in world["rooms"]
