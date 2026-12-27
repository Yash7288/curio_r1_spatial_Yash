"""Part 4: queries. Four invented rooms in a square, not taken from observations.jsonl.

    C - D
    |   |
    A - B
"""
from test_objects import detect, thing
from test_uncertainty import look
from world_model import WorldModel

TABLE = thing("d1", "table", 0, 1.2)
CUP = thing("d0", "cup", 0, 1, "red", on="d1")


def see(step, room, *things, move=None, locked=None, glimpses=None):
    """One observation. move = direction walked, locked = direction that turned out locked."""
    observation = look(step, room, move=move, glimpses=glimpses)
    observation["detections"] = [detect(item, "N") for item in things]
    if locked:
        observation["last_action"] = {"action": "MOVE_TO_ADJACENT_LOCATION", "direction": locked}
        observation["last_outcome"] = {"status": "failed", "reason": "door_locked"}
    return observation


def model(*observations):
    wm = WorldModel()
    for observation in observations:
        wm.update_world_model(observation)
    return wm


def three_sides():
    """Walk A, B, D, C. The doorway between A and C is seen from both sides but never used."""
    return [see(0, "A"), see(1, "B", move="E"), see(2, "D", move="N"), see(3, "C", move="W")]


# ---------------------------------------------------------- routes
def test_shortest_of_two_routes():
    wm = model(*three_sides(), see(4, "A", move="S"))
    assert wm.shortest_known_route("A", "C") == {
        "status": "known", "route": ["A", "C"], "doorways": ["A:N"], "moves": 1}


def test_route_never_uses_an_unknown_doorway():
    wm = model(*three_sides())
    assert wm.connection_between("A", "C")["link"] == "inferred"
    assert wm.shortest_known_route("A", "C")["route"] == ["A", "B", "D", "C"]


def test_route_goes_round_a_door_that_became_blocked():
    wm = model(*three_sides(), see(4, "A", move="S"), see(5, "A", locked="N"))
    assert wm.shortest_known_route("A", "C")["route"] == ["A", "B", "D", "C"]


def test_no_open_route_is_unknown():
    wm = model(see(0, "A"), see(1, "B", move="E"), see(2, "B", locked="W"))
    for room in ("B", "D"):  # B is behind a locked door, D has not been visited
        answer = wm.shortest_known_route("A", room)
        assert (answer["status"], answer["route"], answer["moves"]) == ("unknown", None, None)
        assert answer["reason"]


def test_route_to_the_same_room_has_no_moves():
    answer = model(see(0, "A")).shortest_known_route("A", "A")
    assert (answer["status"], answer["route"], answer["moves"]) == ("known", ["A"], 0)


def test_reachable_rooms_use_only_open_doorways():
    wm = model(*three_sides(), see(4, "C", locked="E"))
    assert wm.reachable_rooms("A")["rooms"] == ["B", "D"]
    assert wm.reachable_rooms("C")["rooms"] == []
    assert wm.reachable_rooms("Z")["status"] == "unknown"


# ---------------------------------------------------------- relations
def test_relation_by_label_or_id_in_either_order():
    wm = model(see(0, "A", CUP, TABLE))
    answer = wm.relation_between("cup", "table")
    assert answer["relations"] == [
        {"subject": "cup_1", "type": "on", "target": "table_1", "when": "current",
         "first_seen_step": 0, "last_seen_step": 0, "ended_step": None}]
    assert answer == wm.relation_between("table_1", "cup_1") == wm.relation_between("table", "cup_1")


def test_relation_becomes_past():
    wm = model(see(0, "A", CUP, TABLE), see(1, "A", CUP, TABLE), see(2, "A", TABLE))
    relation = wm.relation_between("cup", "table")["relations"][0]
    assert relation["when"] == "past"
    assert [relation[k] for k in ("first_seen_step", "last_seen_step", "ended_step")] == [0, 1, 2]


def test_relation_not_seen_is_unknown():
    wm = model(see(0, "A", CUP, TABLE, thing("d2", "vase", -1, -1)))
    for other in ("vase", "piano"):
        answer = wm.relation_between("cup", other)
        assert (answer["status"], answer["relations"]) == ("unknown", [])
        assert answer["reason"]


def test_label_that_fits_two_objects_reports_both():
    second = thing("d2", "cup", 0.4, 1, "blue", on="d1")
    relations = model(see(0, "A", CUP, TABLE, second)).relation_between("cup", "table")["relations"]
    assert [r["subject"] for r in relations] == ["cup_1", "cup_2"]


# ---------------------------------------------------------- last seen
def test_last_seen_uses_the_colour_filter():
    wm = model(see(0, "A", CUP, TABLE), see(1, "B", thing("d0", "cup", 0, 1, "blue"), move="E"))
    red, newest = wm.last_seen("cup", color="red"), wm.last_seen("cup")
    assert (red["room"], red["step"], red["confidence"]) == ("A", 0, 0.9)
    assert (newest["id"], [m["id"] for m in newest["other_matches"]]) == ("cup_2", ["cup_1"])


def test_last_seen_after_a_miss_and_after_a_move():
    wm = model(see(0, "A", CUP, TABLE), see(1, "A", TABLE))
    answer = wm.last_seen("cup")
    assert (answer["status"], answer["room"], answer["step"]) == ("contradicted", "A", 0)
    wm.update_world_model(see(2, "B", CUP, TABLE, move="E"))
    answer = wm.last_seen("cup")
    assert (answer["status"], answer["room"], answer["step"]) == ("known", "B", 2)
    assert answer["identity"] == {"status": "inferred", "confidence": 0.8, "source": 2}


def test_last_seen_does_not_guess_a_colour():
    wm = model(see(0, "A", thing("d0", "cup", 0, 1, hidden=True)))
    answer = wm.last_seen("cup", color="red")
    assert (answer["status"], answer["room"], answer["confidence"]) == ("unknown", None, None)
    assert "cup_1" in answer["reason"]
    assert "cup_1" not in wm.last_seen("piano")["reason"]


# ---------------------------------------------------------- room context
def test_context_separates_doorways_and_objects():
    wm = model(see(0, "A", CUP, TABLE), see(1, "A", TABLE, glimpses={"N": ["bed"], "E": []}),
               see(2, "B", move="E"), see(3, "B", locked="N"))
    a, b = wm.get_spatial_context("A"), wm.get_spatial_context("B")
    doors = {n["direction"]: (n["room"], n["status"], n["glimpsed"]) for n in a["neighbours"]}
    assert doors == {"N": (None, "unknown", ["bed"]), "E": ("B", "open", [])}
    assert (a["unknown_exits"], b["unknown_exits"]) == (["N"], [])
    assert {n["direction"]: n["status"] for n in b["neighbours"]} == {"W": "open", "N": "blocked"}
    assert [o["id"] for o in a["objects"]] == ["table_1"]
    assert [o["id"] for o in a["missing_objects"]] == ["cup_1"]
    assert a["relations"] == []
    first_look = model(see(0, "A", CUP, TABLE)).get_spatial_context("A")
    assert first_look["relations"] == [{"subject": "cup_1", "type": "on", "target": "table_1"}]


def test_context_of_an_unvisited_room_is_unknown():
    answer = model(see(0, "A")).get_spatial_context("B")
    assert (answer["status"], answer["neighbours"], answer["objects"]) == ("unknown", [], [])
    assert answer["reason"]


# ---------------------------------------------------------- exploring
def test_promising_places_have_reasons_and_glimpsed_objects_first():
    places = model(see(0, "A"), see(1, "A", glimpses={"N": [], "E": ["sofa"]})
                   ).promising_unexplored()["places"]
    assert [(p["glimpsed"], p["moves"]) for p in places] == [(["sofa"], 1), ([], 1)]
    assert places[0]["reason"] == ("Not visited. Saw sofa through the east doorway of A at step 1.")
    unseen = model(see(0, "A"), see(1, "B", move="E")).promising_unexplored()["places"]
    assert [(p["id"], p["moves"]) for p in unseen] == [("B:N", 1), ("A:N", 2)]
    assert all("not looked through" in p["reason"] for p in unseen)


def test_empty_promising_list_is_explained():
    assert model().promising_unexplored()["status"] == "unknown"
    everything = model(*three_sides()).promising_unexplored()
    assert (everything["places"], everything["blocked"]) == ([], [])
    assert "already visited" in everything["reason"]
    locked = model(see(0, "A"), see(1, "A", locked="N"), see(2, "B", move="E"),
                   see(3, "B", locked="N")).promising_unexplored()
    assert (locked["places"], [p["id"] for p in locked["blocked"]]) == ([], ["A:N", "B:N"])
    assert "blocked" in locked["reason"]


# ---------------------------------------------------------- existing queries
def test_connection_between_a_room_and_itself_is_unknown():
    wm = model(see(0, "A"), see(1, "B", move="E"))
    assert wm.connection_between("A", "B")["status"] == "open"
    answer = wm.connection_between("A", "A")
    assert answer["status"] == "unknown" and answer["reason"]


def test_unverified_still_includes_locked_doorways():
    wm = model(see(0, "A"), see(1, "A", locked="N"), see(2, "B", move="E"))
    assert {d["id"]: d["status"] for d in wm.unverified_connections()} == {
        "A:N": "blocked", "B:N": "unknown"}


def test_answers_are_copies():
    wm = model(see(0, "A", CUP, TABLE), see(1, "A", CUP, TABLE, glimpses={"N": ["bed"], "E": []}))
    before = wm.get_map()
    context = wm.get_spatial_context("A")
    context["objects"][0]["attributes"]["color"] = "green"
    context["relations"][0]["type"] = context["neighbours"][0]["status"] = "changed"
    for neighbour in context["neighbours"]:
        neighbour["glimpsed"].append("changed")
    wm.last_seen("cup")["identity"]["status"] = "changed"
    wm.relation_between("cup", "table")["relations"][0]["type"] = "changed"
    wm.promising_unexplored()["places"][0]["glimpsed"].append("changed")
    wm.shortest_known_route("A", "A")["route"].append("changed")
    assert wm.get_map() == before
