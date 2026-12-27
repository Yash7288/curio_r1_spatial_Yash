"""Track 3 starter. Coordinate maths and replay are done. The world model is yours.

Keep update_world_model / get_spatial_context / get_map for Round 2.
Store each object with separate identity, location, state and relations, e.g.
    {"id": "cup_A", "label": "cup", "location": "R4", "xy": [4.1, 8.8],
     "state": {"partially_visible": False, "attributes": {"color": "red"}},
     "relations": [("next_to", "saucer_B")], "last_seen_step": 7,
     "status": "known", "history": [...]}
"""
import copy
import math

HEADING_DEG = {"N": 90.0, "E": 0.0, "S": -90.0, "W": 180.0}
OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}
OFFSET = {"N": (0, 1), "E": (1, 0), "S": (0, -1), "W": (-1, 0)}
ROOM_SIZE_M = 4.0  # every room is 4 m x 4 m (CELL_M in curio_env/env.py)
MATCH_TOLERANCE_M = 1.0  # how far noisy odometry may be from the expected spot
OBJECT_MATCH_M = 0.5  # how far apart two sightings of one object may be
MOVED_WITH_COLOUR = 0.8  # confidence that it is the same object: label and colour agree
MOVED_WITHOUT_COLOUR = 0.5  # only the label agrees, neither has a colour


def to_world_xy(pose, bearing_deg, distance_m):
    """Detection (relative to the agent) -> world x, y in metres. North = +y, bearing positive = left."""
    a = math.radians(HEADING_DEG[pose["heading"]] + bearing_deg)
    return pose["x"] + distance_m * math.cos(a), pose["y"] + distance_m * math.sin(a)


def step_of(observation):
    """The simulator calls the step number "step"; the Round 1 file calls it "t"."""
    return observation["step"] if "step" in observation else observation["t"]


def exit_directions(observation):
    """The simulator sends exits as dictionaries; the Round 1 file sends plain letters."""
    return [e["direction"] if isinstance(e, dict) else e for e in observation["exits"]]


def room_offset(pose, detection):
    """Metres from the room centre. The agent stands there, so pose noise is left out."""
    centre = {"x": 0.0, "y": 0.0, "heading": pose["heading"]}
    return list(to_world_xy(centre, detection["bearing_deg"], detection["distance_m"]))


class WorldModel:
    def __init__(self):
        self.rooms = {}  # room id -> {"xy", "times_observed", "first_seen_step", "last_seen_step"}
        self.doorways = {}  # doorway id -> one record, shared by the rooms on both sides
        self.objects = {}  # object id -> one record per real object
        self.glimpsed_rooms = {}  # glimpse id -> a room seen through a doorway
        self.current_room = None
        self.snapshots = {}  # step -> copy of get_map(), handy for before/after demos

    # ---------------------------------------------------------- Round 2 API
    def update_world_model(self, observation):
        step = step_of(observation)
        room = observation["location_id"]
        self._update_room(room, observation["pose"], step)
        self._update_from_move(observation, step)
        for direction in exit_directions(observation):
            self._see_doorway(room, direction, step)
        self._update_objects(observation, step)
        self._update_glimpses(observation, step)
        self._resolve_glimpses()
        self.current_room = room

    def get_spatial_context(self, location):
        """-> neighbours (with status), objects here, relations, unknown exits"""
        raise NotImplementedError

    def get_map(self):
        """A copy, so callers cannot change our beliefs by accident."""
        world = copy.deepcopy({"rooms": self.rooms, "doorways": self.doorways,
                               "objects": self.objects, "glimpsed_rooms": self.glimpsed_rooms})
        for record in world["objects"].values():
            room_x, room_y = self.rooms[record["location"]]["xy"]
            record["xy"] = [room_x + record["offset"][0], room_y + record["offset"][1]]
        return world

    # ---------------------------------------------------------- rooms and doorways
    def _update_room(self, room, pose, step):
        """Remember the room and average its position, because odometry is noisy."""
        if room not in self.rooms:
            self.rooms[room] = {"xy": [0.0, 0.0], "times_observed": 0, "first_seen_step": step,
                                "status": "known"}
        record = self.rooms[room]
        record["times_observed"] += 1
        record["last_seen_step"] = step
        n = record["times_observed"]
        x, y = record["xy"]
        record["xy"] = [x + (pose["x"] - x) / n, y + (pose["y"] - y) / n]

    def _update_from_move(self, observation, step):
        """A walk proves a doorway open. A lock proves it blocked. Nothing else changes it."""
        action = observation["last_action"] or {}
        outcome = observation["last_outcome"] or {}
        if action.get("action") != "MOVE_TO_ADJACENT_LOCATION" or self.current_room is None:
            return
        room, direction = self.current_room, action.get("direction")
        if outcome.get("status") == "success":
            self._record_walk(room, direction, observation["location_id"], step)
        elif outcome.get("reason") == "door_locked":
            doorway = self._see_doorway(room, direction, step)
            self._set_status(doorway, "blocked", "door_locked", room, step)

    def _record_walk(self, from_room, direction, to_room, step):
        """Walking through also proves which two rooms the doorway joins."""
        doorway = self._see_doorway(from_room, direction, step)
        duplicate = self._find_doorway(to_room, OPPOSITE[direction])
        if duplicate is not None and duplicate is not doorway:
            doorway["history"] = sorted(doorway["history"] + duplicate["history"],
                                        key=lambda entry: entry["step"])
            del self.doorways[duplicate["id"]]
        doorway["sides"] = {from_room: direction, to_room: OPPOSITE[direction]}
        doorway["link"] = "known"
        self._set_status(doorway, "open", "walked", from_room, step)

    def _see_doorway(self, room, direction, step):
        """Return the record for this doorway, making one only if it is new."""
        doorway = self._find_doorway(room, direction)
        if doorway is not None:
            return doorway
        doorway = self._find_facing_doorway(room, direction)
        if doorway is not None:
            doorway["sides"][room] = direction
            doorway["link"] = "inferred"
        else:
            doorway = {"id": f"{room}:{direction}", "sides": {room: direction},
                       "link": "unknown", "status": "unknown", "history": []}
            self.doorways[doorway["id"]] = doorway
        self._set_status(doorway, doorway["status"], "seen", room, step)
        return doorway

    def _find_doorway(self, room, direction):
        for doorway in self.doorways.values():
            if doorway["sides"].get(room) == direction:
                return doorway
        return None

    def _find_facing_doorway(self, room, direction):
        """An unlinked doorway, one room away, that points back at this one."""
        x, y = self.rooms[room]["xy"]
        dx, dy = OFFSET[direction]
        expected = (x + dx * ROOM_SIZE_M, y + dy * ROOM_SIZE_M)
        for doorway in self.doorways.values():
            if doorway["link"] != "unknown":
                continue
            other, other_direction = next(iter(doorway["sides"].items()))
            close = math.dist(expected, self.rooms[other]["xy"]) <= MATCH_TOLERANCE_M
            if close and other_direction == OPPOSITE[direction]:
                return doorway
        return None

    def _set_status(self, doorway, status, event, room, step):
        """Change the current belief and keep every earlier one in the history."""
        doorway["status"] = status
        doorway["history"].append({"step": step, "status": status, "event": event, "room": room})

    # ---------------------------------------------------------- objects
    def _update_objects(self, observation, step):
        """Give every detection a permanent ID, record what was seen, then what was missed."""
        room = observation["location_id"]
        detections = observation.get("detections", [])
        offsets = {d["det_id"]: room_offset(observation["pose"], d) for d in detections}
        ids = self._match_detections(room, detections, offsets)
        moved, unsure = self._match_moved(room, detections, ids)
        ids.update(moved)
        for detection in detections:
            det_id = detection["det_id"]
            if det_id not in ids:
                ids[det_id] = self._new_object(room, detection, offsets[det_id], step)
                self.objects[ids[det_id]]["possible_matches"] = unsure.get(det_id, [])
        for detection in detections:
            det_id = detection["det_id"]
            relations = self._translate_relations(detection, ids)
            self._record_sighting(self.objects[ids[det_id]], room, detection,
                                  offsets[det_id], relations, step)
        self._record_misses(room, step)

    def _match_detections(self, room, detections, offsets):
        """Pair detections with known objects, closest first. Returns det_id -> object id."""
        pairs = []
        for detection in detections:
            offset = offsets[detection["det_id"]]
            for record in self.objects.values():
                if self._could_match(record, room, detection, offset):
                    distance = math.dist(offset, record["offset"])
                    pairs.append((distance, detection["det_id"], record["id"]))
        ids = {}
        for _, det_id, object_id in sorted(pairs):
            if det_id not in ids and object_id not in ids.values():
                ids[det_id] = object_id
        return ids

    def _could_match(self, record, room, detection, offset):
        """Same label, same room, no colour conflict, and close enough."""
        old_colour = record["state"]["attributes"].get("color")
        new_colour = detection["attributes"].get("color")
        colours_agree = old_colour is None or new_colour is None or old_colour == new_colour
        return (record["label"] == detection["label"] and record["location"] == room
                and colours_agree and math.dist(offset, record["offset"]) <= OBJECT_MATCH_M)

    def _new_object(self, room, detection, offset, step):
        """Make an empty record. _record_sighting fills in what was seen."""
        label = detection["label"]
        number = 1 + sum(record["label"] == label for record in self.objects.values())
        object_id = f"{label}_{number}"
        self.objects[object_id] = {
            "id": object_id, "label": label, "location": room, "offset": offset,
            "state": {"partially_visible": False, "attributes": {}}, "relations": [],
            "confidence": 0.0, "first_seen_step": step, "last_seen_step": step,
            "status": "known", "possible_matches": [],
            "identity": {"status": "known", "confidence": 1.0, "source": step}, "history": []}
        return object_id

    def _translate_relations(self, detection, ids):
        """Swap each det_id target for a permanent ID. Skip targets we did not detect."""
        return [{"type": relation["type"], "target": ids[relation["target"]]}
                for relation in detection["relations"] if relation["target"] in ids]

    def _record_sighting(self, record, room, detection, offset, relations, step):
        """Update the belief. A hidden object keeps the colour and relations we already knew."""
        hidden = detection["partially_visible"]
        move = self._record_move(record, room, step) if record["location"] != room else {}
        record["status"] = "known"
        record["offset"] = offset
        record["state"]["partially_visible"] = hidden
        record["state"]["attributes"].update(detection["attributes"])
        if not hidden:
            ended = [old for old in record["relations"] if old not in relations]
            self._end_relations(record, ended, step)
            record["relations"] = relations
        record["confidence"] = detection["confidence"]
        record["last_seen_step"] = step
        record["history"].append({
            "step": step, "event": "seen", "room": room, "offset": offset,
            "partially_visible": hidden, "attributes": dict(detection["attributes"]),
            "relations": relations, "confidence": detection["confidence"], **move})

    # ---------------------------------------------------------- missing and moved objects
    def _match_moved(self, room, detections, ids):
        """Match leftover detections to missing objects, but only when there is one choice.

        Returns (det_id -> object id, det_id -> object ids we could not choose between).
        """
        options = {}
        for detection in detections:
            fits = [record["id"] for record in self.objects.values()
                    if self._could_have_moved(record, room, detection)]
            if detection["det_id"] not in ids and fits:
                options[detection["det_id"]] = fits
        wanted = [object_id for fits in options.values() for object_id in fits]
        moved = {det_id: fits[0] for det_id, fits in options.items()
                 if len(fits) == 1 and wanted.count(fits[0]) == 1}
        unsure = {det_id: fits for det_id, fits in options.items() if det_id not in moved}
        return moved, unsure

    def _could_have_moved(self, record, room, detection):
        """Missing from another room, fully visible here, same label and same colour."""
        same_colour = (record["state"]["attributes"].get("color")
                       == detection["attributes"].get("color"))
        return (record["status"] == "contradicted" and record["location"] != room
                and not detection["partially_visible"]
                and record["label"] == detection["label"] and same_colour)

    def _record_move(self, record, room, step):
        """Change the room. We see the object, but that it is the same one is a guess."""
        has_colour = "color" in record["state"]["attributes"]
        confidence = MOVED_WITH_COLOUR if has_colour else MOVED_WITHOUT_COLOUR
        old_room = record["location"]
        record["location"] = room
        record["identity"] = {"status": "inferred", "source": step,
                              "confidence": record["identity"]["confidence"] * confidence}
        return {"event": "moved", "from_room": old_room, "to_room": room,
                "status": "inferred", "match_confidence": confidence}

    def _record_misses(self, room, step):
        """Known objects of this room that were not seen: keep them, but doubt their place."""
        for record in self.objects.values():
            if record["location"] != room or record["last_seen_step"] == step:
                continue
            record["status"] = "contradicted"
            record["history"].append({"step": step, "event": "missed", "room": room})
            self._end_relations(record, record["relations"], step)
            for other in self.objects.values():
                ended = [r for r in other["relations"] if r["target"] == record["id"]]
                self._end_relations(other, ended, step)

    def _end_relations(self, record, ended, step):
        """Take relations out of the current belief and log when they ended."""
        if ended:
            record["relations"] = [r for r in record["relations"] if r not in ended]
            record["history"].append({"step": step, "event": "relations_ended",
                                      "relations": ended})

    # ---------------------------------------------------------- glimpsed rooms
    def _update_glimpses(self, observation, step):
        """Remember rooms seen through a doorway that we have not visited."""
        room = observation["location_id"]
        glimpses = (observation["last_outcome"] or {}).get("glimpses", {})
        for direction, labels in glimpses.items():
            if len(self._see_doorway(room, direction, step)["sides"]) == 2:
                continue  # we have already visited the room behind it
            x, y = self.rooms[room]["xy"]
            dx, dy = OFFSET[direction]
            glimpse = self._find_glimpse([x + dx * ROOM_SIZE_M, y + dy * ROOM_SIZE_M])
            glimpse["labels"] = labels
            if [room, direction] not in glimpse["seen_through"]:
                glimpse["seen_through"].append([room, direction])
            glimpse["history"].append({"step": step, "room": room, "direction": direction,
                                       "labels": labels})

    def _find_glimpse(self, xy):
        """The glimpsed room at this estimated position, or a new record for it."""
        for glimpse in self.glimpsed_rooms.values():
            if math.dist(xy, glimpse["xy"]) <= MATCH_TOLERANCE_M:
                return glimpse
        glimpse = {"id": f"glimpse_{len(self.glimpsed_rooms) + 1}", "status": "inferred",
                   "xy": xy, "seen_through": [], "labels": [], "visited_as": None, "history": []}
        self.glimpsed_rooms[glimpse["id"]] = glimpse
        return glimpse

    def _resolve_glimpses(self):
        """Once a doorway shows which room is behind it, link the glimpse to that room."""
        for glimpse in self.glimpsed_rooms.values():
            for room, direction in glimpse["seen_through"]:
                doorway = self._find_doorway(room, direction)
                behind = [r for r in doorway["sides"] if r != room] if doorway else []
                if behind:
                    glimpse["visited_as"] = behind[0]
                    glimpse["status"] = "known"

    # ---------------------------------------------------------- reasoning queries
    def relation_between(self, obj_a, obj_b):
        raise NotImplementedError

    def connection_between(self, room_a, room_b):
        """The doorway joining two rooms, or "unknown" if we have not found one."""
        for doorway in self.doorways.values():
            if room_a in doorway["sides"] and room_b in doorway["sides"]:
                return copy.deepcopy(doorway)
        return {"status": "unknown", "link": "unknown", "history": []}

    def reachable_rooms(self, start):
        """Rooms reachable using connections known to be open."""
        raise NotImplementedError

    def shortest_known_route(self, room_a, room_b):
        raise NotImplementedError

    def unverified_connections(self):
        """Doorways seen but never walked through."""
        return [copy.deepcopy(doorway) for doorway in self.doorways.values()
                if not any(entry["event"] == "walked" for entry in doorway["history"])]

    def last_seen(self, label, **attributes):
        """-> where an object was last observed, when, and with what confidence"""
        raise NotImplementedError

    def promising_unexplored(self):
        """Unexplored places worth a visit, each with a reason (curiosity hook)."""
        raise NotImplementedError
