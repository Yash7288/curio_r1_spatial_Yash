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
DIRECTION_NAME = {"N": "north", "E": "east", "S": "south", "W": "west"}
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
        context = {"status": "unknown", "location": location, "neighbours": [], "objects": [],
                   "missing_objects": [], "relations": [], "unknown_exits": []}
        if location not in self.rooms:
            context["reason"] = f"{location} has not been visited."
            return context
        context["status"] = "known"
        context["neighbours"] = [self._neighbour(location, doorway)
                                 for doorway in self.doorways.values()
                                 if location in doorway["sides"]]
        context["unknown_exits"] = [n["direction"] for n in context["neighbours"]
                                    if n["status"] == "unknown"]
        for record in self.objects.values():
            if record["location"] == location:
                missing = record["status"] == "contradicted"
                context["missing_objects" if missing else "objects"].append(
                    {"id": record["id"], "label": record["label"],
                     "attributes": dict(record["state"]["attributes"]),
                     "last_seen_step": record["last_seen_step"],
                     "confidence": record["confidence"]})
                context["relations"] += [{"subject": record["id"], **relation}
                                         for relation in record["relations"]]
        return context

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
        """Current and past relations between two objects, given as IDs or labels."""
        for name in (obj_a, obj_b):
            if not self._find_objects(name):
                return {"status": "unknown", "relations": [], "reason": f"{name} is not on the map."}
        found = {}
        for a in self._find_objects(obj_a):
            for b in self._find_objects(obj_b):
                for relation in self._relations_from(a, b) + self._relations_from(b, a):
                    ends = (relation["subject"], relation["target"])
                    if relation["type"] == "next_to":
                        ends = tuple(sorted(ends))  # the same both ways, so list it once
                    key = (relation["type"], ends)
                    if key not in found or relation["when"] == "current":
                        found[key] = relation
        if not found:
            return {"status": "unknown", "relations": [],
                    "reason": f"No relation between {obj_a} and {obj_b} has been seen."}
        return {"status": "known", "relations": list(found.values())}

    def connection_between(self, room_a, room_b):
        """The doorway joining two rooms, or "unknown" if we have not found one."""
        for doorway in self.doorways.values():
            if room_a != room_b and room_a in doorway["sides"] and room_b in doorway["sides"]:
                return copy.deepcopy(doorway)
        return {"status": "unknown", "link": "unknown", "history": [],
                "reason": f"No doorway joining {room_a} and {room_b} has been seen."}

    def reachable_rooms(self, start):
        """Rooms reachable using connections known to be open."""
        if start not in self.rooms:
            return {"status": "unknown", "start": start, "rooms": [],
                    "reason": f"{start} has not been visited."}
        rooms = [room for room in self._open_routes(start) if room != start]
        return {"status": "known", "start": start, "rooms": rooms}

    def shortest_known_route(self, room_a, room_b):
        """The route with the fewest doorways, using only doorways known to be open."""
        answer = {"status": "unknown", "route": None, "doorways": [], "moves": None}
        for room in (room_a, room_b):
            if room not in self.rooms:
                return {**answer, "reason": f"{room} has not been visited."}
        route = self._open_routes(room_a).get(room_b)
        if route is None:
            return {**answer, "reason": f"No route from {room_a} to {room_b} uses only "
                                        "doorways known to be open."}
        doorways = [self.connection_between(a, b)["id"] for a, b in zip(route, route[1:])]
        return {"status": "known", "route": route, "doorways": doorways, "moves": len(doorways)}

    def unverified_connections(self):
        """Doorways seen but never walked through."""
        return [copy.deepcopy(doorway) for doorway in self.doorways.values()
                if not any(entry["event"] == "walked" for entry in doorway["history"])]

    def last_seen(self, label, **attributes):
        """-> where an object was last observed, when, and with what confidence"""
        matches, unsure = [], []
        for record in self._find_objects(label):
            known = record["state"]["attributes"]
            if all(known.get(name) == value for name, value in attributes.items()):
                matches.append(record)
            elif all(known.get(name) in (None, value) for name, value in attributes.items()):
                unsure.append(record["id"])
        if matches:
            matches.sort(key=lambda record: record["last_seen_step"], reverse=True)
            answers = [self._sighting(record) for record in matches]
            return {**answers[0], "other_matches": answers[1:]}
        reason = f"No matching {label} has been seen."
        if unsure:
            reason += f" Not enough is known about {', '.join(unsure)} to say."
        return {"status": "unknown", "id": None, "room": None, "step": None, "confidence": None,
                "identity": None, "other_matches": [], "reason": reason}

    def promising_unexplored(self):
        """Unexplored places worth a visit, each with a reason (curiosity hook)."""
        if self.current_room is None:
            return {"status": "unknown", "places": [], "blocked": [],
                    "reason": "Nothing has been observed yet."}
        places, blocked = [], []
        for place in self._unexplored_places():
            all_blocked = all(d["status"] == "blocked" for d in place["doorways"])
            (blocked if all_blocked else places).append(self._describe_place(place))
        places.sort(key=lambda p: (not p["glimpsed"], p["moves"] is None, p["moves"] or 0))
        reason = None
        if not places and blocked:
            reason = "The only unexplored places are behind blocked doorways."
        elif not places:
            reason = "Every doorway seen leads to a room already visited."
        return {"status": "known", "places": places, "blocked": blocked, "reason": reason}

    # ---------------------------------------------------------- query helpers
    def _open_routes(self, start):
        """Breadth-first search. Returns room -> shortest route to it through open doorways."""
        routes = {start: [start]}
        queue = [start]
        while queue:
            room = queue.pop(0)
            for doorway in self.doorways.values():
                if doorway["status"] != "open" or room not in doorway["sides"]:
                    continue
                for other in doorway["sides"]:
                    if other not in routes:
                        routes[other] = routes[room] + [other]
                        queue.append(other)
        return routes

    def _find_objects(self, name):
        """The object with this ID, or every object with this label."""
        if name in self.objects:
            return [self.objects[name]]
        return [record for record in self.objects.values() if record["label"] == name]

    def _relations_from(self, subject, target):
        """Every relation the subject has had to the target, now or in the past."""
        seen, ended = {}, {}  # relation type -> steps
        for entry in subject["history"]:
            steps = ended if entry["event"] == "relations_ended" else seen
            for relation in entry.get("relations", []):
                if relation["target"] == target["id"]:
                    steps.setdefault(relation["type"], []).append(entry["step"])
        answers = []
        for kind, steps in seen.items():
            current = {"type": kind, "target": target["id"]} in subject["relations"]
            answers.append({"subject": subject["id"], "type": kind, "target": target["id"],
                            "when": "current" if current else "past",
                            "first_seen_step": steps[0], "last_seen_step": steps[-1],
                            "ended_step": None if current else ended.get(kind, [None])[-1]})
        return answers

    def _sighting(self, record):
        """Where and when one object was last seen, and how sure we are."""
        return {"status": record["status"], "id": record["id"], "room": record["location"],
                "step": record["last_seen_step"], "confidence": record["confidence"],
                "identity": dict(record["identity"])}

    def _glimpse_through(self, room, direction):
        """The glimpse seen through this doorway, or None."""
        for glimpse in self.glimpsed_rooms.values():
            if [room, direction] in glimpse["seen_through"]:
                return glimpse
        return None

    def _neighbour(self, room, doorway):
        """What we know about the other side of one doorway."""
        direction = doorway["sides"][room]
        behind = [other for other in doorway["sides"] if other != room]
        glimpse = self._glimpse_through(room, direction)
        return {"direction": direction, "room": behind[0] if behind else None,
                "status": doorway["status"], "link": doorway["link"], "doorway": doorway["id"],
                "glimpsed": list(glimpse["labels"]) if glimpse else []}

    def _unexplored_places(self):
        """Unvisited rooms, each with the doorways that lead to it."""
        places = {}
        for doorway in self.doorways.values():
            if len(doorway["sides"]) == 2:
                continue  # we have visited both sides
            room, direction = next(iter(doorway["sides"].items()))
            glimpse = self._glimpse_through(room, direction)
            if glimpse and glimpse["visited_as"]:
                continue
            place_id = glimpse["id"] if glimpse else doorway["id"]
            place = places.setdefault(place_id, {"id": place_id, "doorways": [],
                                                 "glimpse": glimpse})
            place["doorways"].append(doorway)
        return list(places.values())

    def _describe_place(self, place):
        """Add how far away the place is and why it is worth a visit."""
        glimpse = place["glimpse"]
        labels = list(glimpse["labels"]) if glimpse else []
        if glimpse:
            look = glimpse["history"][-1]
            reason = (f"Not visited. Saw {', '.join(labels) or 'no large objects'} through the "
                      f"{DIRECTION_NAME[look['direction']]} doorway of {look['room']} "
                      f"at step {look['step']}.")
        else:
            room, direction = next(iter(place["doorways"][0]["sides"].items()))
            reason = (f"Not visited. We have not looked through the "
                      f"{DIRECTION_NAME[direction]} doorway of {room}.")
        routes = self._open_routes(self.current_room)
        usable = [d for d in place["doorways"] if d["status"] != "blocked"]
        distances = [len(routes[room]) for d in usable for room in d["sides"] if room in routes]
        if not usable:
            reason += " Every doorway to it is blocked."
        elif not distances:
            reason += " No open route to it is known."
        return {"id": place["id"], "doorways": [d["id"] for d in place["doorways"]],
                "glimpsed": labels, "moves": min(distances) if distances else None,
                "reason": reason}
