# Part 2 plan: objects

Status: waiting for approval. No Part 2 code has been written.

## Goal

Give every real object one permanent ID, and recognise it when it is seen again.

Not in this part: missing objects, moved objects, glimpses, and the query functions.

## Object record

A plain dictionary, stored in `self.objects` under its ID:

```python
{"id": "cup_1", "label": "cup", "location": "A",
 "offset": [0.5, 1.0],            # metres from the room centre, used for matching
 "state": {"partially_visible": False, "attributes": {"color": "red"}},
 "relations": [{"type": "on", "target": "table_1"}],
 "confidence": 0.9, "first_seen_step": 3, "last_seen_step": 5, "status": "known",
 "history": [...]}                # one entry per sighting
```

- IDs are the label plus a counter: `cup_1`, `cup_2`. They are never reused or renamed.
- Each history entry has the step, room, offset, attributes, relations, confidence and
  `partially_visible`.
- `get_map()` gains an `objects` section. It also adds `xy`, the world position, worked out as
  the room's averaged position plus the offset.

## Matching rule

A detection matches a stored object only if all four are true:

1. Same label.
2. Same room.
3. Colours do not conflict. A missing colour is allowed, because hidden objects have no colour yet.
4. The two offsets are at most 0.5 m apart.

The closest pair is matched first, and each object and detection is used once per observation.
So two identical cups in view stay two objects. A detection with no match gets a new ID.
`det_id` is never used to match.

### Why distance is measured from the room centre

The agent always observes from the room centre (`curio_env/env.py`), so an object's offset does
not depend on odometry. World positions do, because the pose is noisy. In the 23 observations,
the same unmoved object varied by up to 0.60 m in world position and 0.00 m in offset.

0.5 m is my choice, not a value from the kit. It leaves room for small errors in Round 2.

## Relations

Two passes per observation:

1. Match every detection, building a temporary table such as `{"d0": "table_1", "d1": "cup_1"}`.
2. Use that table to replace each relation's `det_id` target with a permanent ID.

The table is thrown away after each observation, because `det_id` means nothing in the next one.
A target that is not in the table is skipped.

If an object is partially visible, its colour and relations are missing, not false. The record
keeps what was known before, and the history entry shows what was actually seen.

## Code changes

`starter/world_model.py`:

| function | job |
|---|---|
| `room_offset(pose, detection)` | Detection to metres from the room centre, reusing `to_world_xy` |
| `_update_objects(observation, step)` | Runs the two passes |
| `_match_detections(room, detections, offsets)` | Closest pairs first, returns `det_id` to object ID |
| `_could_match(record, room, detection, offset)` | The four rules above |
| `_new_object(room, detection, offset, step)` | Makes the ID and the empty record |
| `_record_sighting(record, ...)` | Updates the record and adds to its history |
| `_translate_relations(detection, ids)` | `det_id` targets to permanent IDs |

`update_world_model` gets one new call, and `get_map` gets the `objects` section.
Doorway code does not change. An observation without `detections` is treated as having none.

## Tests

`tests/test_objects.py`, with invented rooms and objects:

1. The same object seen twice keeps one ID and has two history entries.
2. It still matches when `det_id` and the order of detections change.
3. It still matches when the agent faces another way.
4. It still matches when the pose is noisy.
5. Two identical cups in one room keep separate IDs.
6. Different colours do not match.
7. The same label in different rooms does not match.
8. More than 0.5 m apart does not match.
9. A hidden object matches, and its colour is filled in once it is seen.
10. A hidden sighting does not erase known colour or relations.
11. Relation targets are permanent IDs, even when the `det_id`s change.

The 10 Part 1 tests must still pass. I will also replay the 23 observations and check the result.

## Known limits until Part 3

- The red cup is seen in R4, and later a red cup is seen in R3. The rule needs the same room, so
  they become `cup_1` and `cup_2`. Part 3 decides whether they are the same cup.
- `cup_1` still says it is in R4 after it stops being seen there.
- An object that moves more than 0.5 m within its room also gets a new ID.
