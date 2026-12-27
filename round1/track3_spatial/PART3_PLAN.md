# Part 3 plan: uncertainty

Status: waiting for approval. No Part 3 code has been written.

## Goal

Notice when an object is missing, recognise it if it turns up in another room, and keep
glimpsed rooms separate from visited ones. Nothing is ever deleted.

Not in this part: the query functions, routes and the map picture.

## Order of work for each observation

1. Match detections to objects in this room (Part 2, unchanged).
2. Try to match the leftover detections to objects missing from other rooms.
3. Give any detection still left a new ID.
4. Record the sightings and update relations.
5. Record a miss for each known object in this room that was not seen.

## 1. Missing objects

If a known object belongs to this room but was not detected:

- `status` changes from `known` to `contradicted`. This is how I mark the location uncertain,
  using the contract's four words: we believed it was here, and a later look disagreed.
- `location`, `offset` and `last_seen_step` stay as they were. They now mean "last seen here".
- A history entry is added: `{"step": 5, "event": "missed", "room": "A"}`.

Every observation that fails to see it adds another `missed` entry. If it is seen again in its
old place, it matches as normal and `status` returns to `known`.

A partially visible object is still detected, so it does not count as missed.

## 2. Objects that turn up in another room

A leftover detection takes over a missing object's ID only if all of these are true:

1. The object's status is `contradicted`, and its last room is a different room.
2. Same label.
3. Same colour. Two objects that both have no colour also count as the same.
4. The detection is fully visible, so a missing colour really means "no colour reported".
5. There is only one candidate each way: one missing object fits this detection, and one
   leftover detection fits that object.

Then the ID stays the same, `location` and `offset` are updated, and the earlier sightings stay
in the history. The new sighting's entry has the event `moved`, with `from_room`, `to_room`,
`status: "inferred"` and `confidence`.

The location and the identity are separate facts. We can see the object in the new room, so
`status` is `known`. That it is the same object is a guess, so the record also gets:

```python
"identity": {"status": "inferred", "confidence": 0.8, "source": 9}   # source = step
```

Before any move, `identity` is `{"status": "known", "confidence": 1.0, "source": <first step>}`.

| evidence | confidence |
|---|---|
| Label and a reported colour agree | 0.8 |
| Label agrees, neither has a colour | 0.5 |

These two numbers are my own choice, not measured. A second move multiplies them, so 0.8 becomes
0.64, because each guess depends on the one before.

If there is more than one candidate, we do not guess. The detection gets a new ID, and its record
lists the options in `possible_matches`, for example `["cup_1", "cup_2"]`.

## 3. Relations that are no longer true

- **Both objects seen:** the new relations replace the old ones, as now.
- **An object is missing:** its own relations are removed, and so is every relation in other
  records that points at it.
- **Partially visible object:** it keeps its relations, unless the target is missing.

Each removed relation is copied into that object's history with the step it ended:
`{"step": 5, "event": "relations_ended", "relations": [...]}`.

## 4. Glimpsed rooms

`EXPLORE` reports large objects seen through each doorway. If we have not visited the room behind
it, `get_map()["glimpsed_rooms"]` gets a record:

```python
{"id": "glimpse_1", "status": "inferred", "xy": [4.0, 0.0],   # estimated, one room away
 "seen_through": [["A", "E"]], "labels": ["sofa"], "visited_as": None,
 "history": [{"step": 2, "room": "A", "direction": "E", "labels": ["sofa"]}]}
```

- Visited rooms stay in `rooms`, and get `status: "known"`.
- An empty glimpse still makes a record. It means no large object was seen, not an empty room.
- Two glimpses whose estimated positions are within 1 m are one room, seen through two doorways.
- When the doorway record shows which room is behind it, `visited_as` is set to that room and
  `status` becomes `known`. The glimpse is kept.
- Glimpsed labels do not create objects, because a glimpse gives no colour or position.
- Glimpses into rooms already visited are ignored in this part.

## Code changes

`starter/world_model.py`:

| function | job |
|---|---|
| `_match_moved(room, detections, ids)` | Step 2, returns matches and ambiguous options |
| `_could_have_moved(record, room, detection)` | Rules 1 to 4 for a moved object |
| `_record_move(record, room, step)` | Updates the room and the identity confidence |
| `_record_misses(room, step)` | Step 5, for objects not seen at this step |
| `_end_relations(record, ended, step)` | Removes relations and logs them |
| `_update_glimpses(observation, step)` | Adds or updates glimpsed rooms |
| `_find_glimpse(xy)` | Finds a glimpsed room already recorded at that position |
| `_resolve_glimpses()` | Sets `visited_as` using the doorway records |

`_update_objects`, `_new_object`, `_record_sighting`, `_update_room` and `get_map` get small
changes. Sighting entries gain `"event": "seen"`. The Part 2 matching rule does not change.

## Tests

`tests/test_uncertainty.py`, with invented rooms and objects:

1. A missing object is kept, marked `contradicted`, and its miss is recorded.
2. An object seen again in its old place becomes `known`.
3. A missing object found in another room keeps its ID and its earlier sightings.
4. That match is `inferred`, with confidence 0.8 with a colour and 0.5 without.
5. An object that has not been missed is not treated as moved.
6. A different colour is not treated as moved.
7. Two missing candidates give a new ID and list `possible_matches`.
8. One missing object and two matching detections give two new IDs.
9. Relations of a missing object are removed on both sides and kept in history.
10. A partially visible object is not missed, and does not take over a missing object's ID.
11. A glimpsed room is `inferred` and is not in `rooms`.
12. Two glimpses of one room make one record.
13. Visiting a glimpsed room sets `visited_as` and keeps the glimpse.

The 21 existing tests must still pass.

## What I expect from the real observations

This is a check after the build. None of it goes in the code.

- The red cup is seen in R4 at steps 6 and 7, missed at step 15, and found in R3 at step 19. It
  should stay `cup_1`, so there are 14 objects instead of 15.
- After observation 9, only the room west of R1 should still be glimpsed and unvisited.

## Known limits

- **Moves within one room:** an object that moves more than 0.5 m in the same room is marked
  missing and also gets a new ID, because your rule covers moves to another room.
- **Order matters:** if the object is seen in its new room before we notice it is gone from the
  old one, it gets a new ID. The two records are not merged later.
- **Lookalikes:** a different red cup in another room would be accepted as the missing one. That
  is why the match is `inferred` and not `known`.
