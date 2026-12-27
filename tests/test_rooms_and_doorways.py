"""Part 1: rooms and doorways. All rooms here are invented, not taken from observations.jsonl."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "round1/track3_spatial/starter"))
from world_model import WorldModel  # noqa: E402

POSITIONS = {"A": (0, 0), "B": (0, 4), "C": (4, 0), "D": (4, 4)}
EXITS = {"A": ["N", "E"], "B": ["S", "E"], "C": ["W", "N"], "D": ["W", "S"]}


def observe(step, room, direction=None, reason=None, xy=None):
    """Build one observation. Give a direction for a move, and a reason if it failed."""
    x, y = xy or POSITIONS[room]
    action = outcome = None
    if direction:
        action = {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": direction}
        outcome = {"status": "failed", "reason": reason} if reason else {"status": "success"}
    return {"t": step, "location_id": room, "pose": {"x": x, "y": y, "heading": "N"},
            "exits": EXITS[room], "last_action": action, "last_outcome": outcome, "detections": []}


def replay(*observations):
    wm = WorldModel()
    for observation in observations:
        wm.update_world_model(observation)
    return wm


def test_seen_doorway_starts_unknown():
    wm = replay(observe(0, "A"))
    assert [d["status"] for d in wm.get_map()["doorways"].values()] == ["unknown", "unknown"]
    assert len(wm.unverified_connections()) == 2


def test_walk_opens_one_shared_record():
    wm = replay(observe(0, "A"), observe(1, "B", "N"))
    door = wm.connection_between("A", "B")
    assert door == wm.connection_between("B", "A")
    assert (door["status"], door["link"]) == ("open", "known")
    assert door["sides"] == {"A": "N", "B": "S"}
    assert len(wm.get_map()["doorways"]) == 3  # A-B, A's east, B's east


def test_locked_after_open_keeps_history():
    wm = replay(observe(0, "A"), observe(1, "B", "N"), observe(2, "B", "S", "door_locked"))
    door = wm.connection_between("A", "B")
    assert door["status"] == "blocked"
    assert [(h["step"], h["status"]) for h in door["history"]] == [
        (0, "unknown"), (1, "open"), (2, "blocked")]


def test_blocked_door_can_open_again():
    wm = replay(observe(0, "A"), observe(1, "A", "N", "door_locked"), observe(2, "B", "N"))
    door = wm.connection_between("A", "B")
    assert [h["status"] for h in door["history"]] == ["unknown", "blocked", "open"]


def test_other_failures_do_not_block():
    wm = replay(observe(0, "A"), observe(1, "A", "N", "some_other_reason"),
                observe(2, "A", "W", "no_doorway"))
    assert {d["status"] for d in wm.get_map()["doorways"].values()} == {"unknown"}
    assert len(wm.get_map()["doorways"]) == 2


def test_facing_doorways_are_inferred_but_not_open():
    wm = replay(observe(0, "A"), observe(1, "B", "N"), observe(2, "D", "E"), observe(3, "C", "S"))
    door = wm.connection_between("A", "C")  # never walked, but the two doorways face each other
    assert (door["status"], door["link"]) == ("unknown", "inferred")
    assert [d["id"] for d in wm.unverified_connections()] == [door["id"]]


def test_walk_joins_records_that_odometry_missed():
    wm = replay(observe(0, "A"), observe(1, "B", "N"), observe(2, "D", "E"),
                observe(3, "C", "S", xy=(4, -2)))
    assert wm.connection_between("A", "C")["link"] == "unknown"
    wm.update_world_model(observe(4, "A", "W"))
    assert wm.connection_between("A", "C")["status"] == "open"
    assert len(wm.get_map()["doorways"]) == 4


def test_room_position_is_averaged():
    wm = replay(observe(0, "A", xy=(0.2, 0.0)), observe(1, "A", xy=(-0.2, 0.4)))
    x, y = wm.get_map()["rooms"]["A"]["xy"]
    assert abs(x) < 1e-9 and abs(y - 0.2) < 1e-9


def test_reads_simulator_format():
    observation = observe(0, "A")
    observation["step"] = observation.pop("t")
    observation["exits"] = [{"direction": "N", "doorway": True}]
    assert list(replay(observation).get_map()["doorways"]) == ["A:N"]


def test_get_map_is_a_copy():
    wm = replay(observe(0, "A"))
    wm.get_map()["doorways"].clear()
    assert len(wm.get_map()["doorways"]) == 2
