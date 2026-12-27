# Part 4 plan: query functions

Status: waiting for approval. No Part 4 code has been written.

## Goal

Answer questions from the map built in Parts 1 to 3. Queries only read the map. They never change it.

Not in this part: the map picture, and the known limits of Part 3.

## Rules for every query

- The answer is a plain dictionary with a `status`, and a `reason` when something is unknown.
- If the map cannot support an answer, `status` is `unknown`. Nothing is guessed.
- Answers are copies, so changing one does not change the map.

## Routes: breadth-first search

One helper, `_open_routes(start)`, does the search for both route functions. It starts at one room,
visits neighbours level by level, and returns the first route it finds to each room. The first one
found is always the one with the fewest doorways.

It only passes through a doorway whose current status is `open`. A doorway that was open and is
now `blocked` is not used, and neither is an `unknown` one, even if its link is inferred.

**`reachable_rooms(start)`**

```python
{"status": "known", "start": "A", "rooms": ["B", "D"]}      # start itself is not listed
```

**`shortest_known_route(room_a, room_b)`**

```python
{"status": "known", "route": ["A", "B", "D"], "doorways": ["A:E", "B:N"], "moves": 2}
{"status": "unknown", "route": None, "doorways": [], "moves": None, "reason": "..."}
```

If there is no open route, the reason says so. It does not claim that no route exists, because an
unverified doorway might be open. A room we have not visited gives `unknown`. A route from a room
to itself is that room, with 0 moves.

## `relation_between(obj_a, obj_b)`

Each argument can be an ID (`cup_1`) or a label (`cup`). A label means every object with that
label, so the answer names the exact objects:

```python
{"status": "known", "relations": [
    {"subject": "cup_1", "type": "next_to", "target": "saucer_1",
     "when": "past", "first_seen_step": 3, "last_seen_step": 5, "ended_step": 8}]}
```

- `current`: the relation is in the object's record now. `ended_step` is `None`.
- `past`: it is only in the history. `ended_step` is the step it was last removed.
- Both directions are checked, so `relation_between("table", "cup")` finds the cup on the table.
- `next_to` means the same both ways, so it is listed once.
- If nothing was recorded, or an object is not on the map, `status` is `unknown` with a reason.

"Current" means nothing has contradicted it since `last_seen_step`. It may not be in view now.

## `last_seen(label, **attributes)`

```python
{"status": "known", "id": "cup_1", "room": "B", "step": 9, "confidence": 0.97,
 "identity": {"status": "inferred", "confidence": 0.8, "source": 9}, "other_matches": []}
```

- `label` can also be an ID.
- `confidence` is the camera's confidence at that last sighting. Whether it is the same object as
  before is a separate question, answered by `identity`.
- If the object has since been missed, `status` is `contradicted`. `room` and `step` still say
  where and when it was last seen.
- If several objects match, the most recent sighting comes first and the rest are in
  `other_matches`, in the same format.
- If an object's colour was never seen, it is not counted as a match for `color="red"`. When there
  is no match, the reason names any objects like this.
- With no match, `room`, `step` and `confidence` are `None`.

## `get_spatial_context(location)`

```python
{"status": "known", "location": "A",
 "neighbours": [{"direction": "E", "room": "B", "status": "open", "link": "known",
                 "doorway": "A:E", "glimpsed": []}],
 "objects": [...],            # last seen here and not contradicted
 "missing_objects": [...],    # last seen here, but missed since
 "relations": [{"subject": "cup_1", "type": "on", "target": "table_1"}],
 "unknown_exits": ["N"]}
```

- There is one `neighbours` entry per doorway. `room` is `None` if we do not know what is behind it,
  and `glimpsed` lists any large objects seen through it.
- `unknown_exits` holds directions whose doorway status is `unknown`. A blocked doorway is not
  unknown, so it only appears in `neighbours`.
- Each object has its ID, label, attributes, last seen step and confidence.
- A room we have not visited gives `status: "unknown"`, a reason and empty lists.

## `promising_unexplored()`

```python
{"status": "known", "places": [
    {"id": "glimpse_1", "doorways": ["A:N"], "glimpsed": ["bed"], "moves": 2,
     "reason": "Not visited. Saw bed through the north doorway of A at step 4."}],
 "blocked": [], "reason": None}
```

- A place is an unvisited room behind a doorway we have seen. Two doorways to one glimpsed room
  make one place.
- `moves` counts from the current room, through open doors, plus the last step into the place. That
  last doorway is untested, so the reason does not promise it is open. If there is no open route to
  it, `moves` is `None` and the reason says so.
- Order: places where large objects were glimpsed first, then fewest moves.
- A place whose doorways are all blocked goes in `blocked`, not in `places`.
- If `places` is empty, `reason` explains why: every doorway seen leads to a visited room, or the
  only unexplored places are behind blocked doorways.
- Before any observation, `status` is `unknown`.

## The two existing queries

- **`connection_between()` needs one fix.** Asking for a room and itself returns one of that room's
  doorways. I ran `connection_between("R2", "R2")` and it returned `R1:E`. It will return `unknown`.
  I will also add a `reason` to its unknown answers. The other fields stay the same.
- **`unverified_connections()` fits as it is.** It lists every doorway never walked through, with
  its status. That includes locked ones, and ones between two visited rooms, which are not
  unexplored places. It stays a list.

## Code changes

All in `starter/world_model.py`. The update code from Parts 1 to 3 does not change.

| helper | job |
|---|---|
| `_open_routes(start)` | Breadth-first search, returns a route to each reachable room |
| `_find_objects(name)` | Objects with this ID or label |
| `_relations_from(subject, target)` | Current and past relations in one direction |
| `_sighting(record)` | Last sighting of one object, for `last_seen` |
| `_neighbour(room, doorway)` | One `neighbours` entry |
| `_unexplored_places()` | Groups doorways into unvisited places |
| `_describe_place(place)` | Adds `moves` and the reason |

## Tests

`tests/test_queries.py`, with invented rooms and objects:

1. The shortest route is chosen when there are two open routes.
2. A route never uses an unknown doorway, even one with an inferred link.
3. A doorway that was open and is now blocked is not used, and the route goes round it.
4. No open route gives `unknown` with a reason, and an unvisited room does too.
5. A route from a room to itself has 0 moves.
6. `reachable_rooms` lists only rooms behind open doorways.
7. `relation_between` gives the same answer for labels and IDs, in either order.
8. A relation is `current`, then `past` with its `ended_step` after the object goes missing.
9. Unrelated objects, and objects not on the map, give `unknown`.
10. A label that fits two objects reports each one by ID.
11. `last_seen` gives room, step and confidence, and uses the colour filter.
12. `last_seen` says `contradicted` for a missed object, and `inferred` identity after a move.
13. `last_seen` does not match an object whose colour is unknown, and says so.
14. `get_spatial_context` separates open, blocked and unknown doorways, and present and missing objects.
15. `get_spatial_context` gives `unknown` for a room not visited.
16. `promising_unexplored` gives a reason for each place and puts glimpsed objects first.
17. `promising_unexplored` explains an empty list, both when all is visited and when the rest is blocked.
18. `connection_between` gives `unknown` for a room and itself.
19. `unverified_connections` still includes locked doorways that were never walked through.
20. Changing an answer does not change the map.

The 34 existing tests must still pass.

## What I expect from the real observations

This is a check after the build. None of it goes in the code.

- All demos should say `ok`.
- After observation 9, the cup and saucer are `next_to` each other, `current`, last seen at step 7.
- At the end, the route from R0 to R4 is R0, R1, R2, R4, because R4 to R5 is blocked.
- At the end, the red cup was last seen in R3 at step 19, with confidence 0.97.
- At the end, nothing is left to explore, and the reason says every doorway leads to a visited room.

## Known limits

- **Open means last known to be open.** A door can lock without us seeing it.
- **Doors work both ways.** Walking through a doorway once counts as open in both directions.
- **Unglimpsed rooms can appear twice.** An unvisited room seen as an exit from two rooms, but
  never glimpsed, is listed once per doorway.
