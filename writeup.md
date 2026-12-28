# Write-up: a map that knows what it doesn't know

Track 3, Spatial. Yash Maheshwari.

At any moment the robot can see only the room it is in. Its position readings contain noise, and
things in the house move while it explores. My world model processes the 23 observations in order
and maintains a map that records its beliefs, the evidence behind them, and what has changed.

## 1. Design

**Representation.** I store the map as a graph built from ordinary Python dictionaries. The house
has only six rooms, so a grid or a graph library would mean extra work and no extra answers.

- **Rooms** keep the mean of all their position readings, since any single reading may be wrong.
- **Doorways** are one record that both rooms share. Each is `unknown` (seen but not tried), `open`
  (the robot went through) or `blocked` (it was locked), and every change is logged.
- **Objects** carry a permanent ID, their room, position, relations and history.
- **Glimpsed rooms**, which the robot has only seen through a doorway, are stored separately as
  `inferred` until it enters them.

**Matching objects.** The `det_id` is different in every frame, so it plays no part in recognition.
I treat two sightings as one object when the label and room are the same, the colours do not
conflict, and the positions are no more than 0.5 m apart. Because positions are relative to the room
centre, errors in the robot's own location do not matter here.

**When things change.** If an object is missing from its expected place, I mark it `contradicted`
and keep the record. When a matching object appears in a different room, it inherits the old ID only
if the original was already missing and no other candidate exists. The match is labelled `inferred`,
with confidence 0.8 when the colours agree and 0.5 when neither sighting has a colour. Both values
were picked by hand.

**Routes** come from a breadth-first search over doors that are currently open. By the end, R4 is
three moves from R0 through either R2 or R5. Since the R4-R5 door is locked, the route returned is
R0, R1, R2, R4.

| After observation 9 | After all 23 |
|---|---|
| ![First map](round1/track3_spatial/outputs/map_first_10.png) | ![Final map](round1/track3_spatial/outputs/map_final.png) |

The map picks up two contradictions: the red cup disappears from R4 and is later seen in R3, and the
R4-R5 door changes from open to locked. In both cases the older evidence is kept.

## 2. Results

To go beyond the kit, I wrote 11 extra scenarios. They include noisy positions, missed detections,
two red cups, and a door that changes state three times. I committed the correct answers before
running the model on any of them. Every number below comes from `python tests/evaluate.py`.

| measure | supplied data | my scenarios |
|---|---|---|
| Object-matching error rate | 0/51 (0%) | 5/53 (9.4%) |
| Door status accuracy | 33/33 (100%) | 55/55 (100%) |
| Query accuracy | 18/18 (100%) | 28/32 (87.5%) |

**How I counted.** Every detection counts as one decision: known objects should keep their ID and
new objects should receive a fresh one. Doors are checked each time their status should change, and
once more at the end. A query passes only when all of its expected fields are correct. I left one
detection unscored because the evidence does not show which cup it is.

**What the numbers hide**

- I designed the scenarios to make the model fail, so 9.4% says little about real-world error.
- A query can pass even when an ID is wrong, since my expected answers cover rooms and steps only.
- Door accuracy overlooked a bug. Scenario 1 stored one doorway twice, but both records said
  `unknown`, so all the door checks passed. It took a query to reveal the problem.
- I already knew the contents of the supplied data, so its 0/51 is not a blind result.

## 3. Ablation: no colour matching

I disabled colour in both matching rules and repeated the full evaluation.

| | with colour | without colour |
|---|---|---|
| Supplied data, matching errors | 0/51 | 0/51 |
| My scenarios, matching errors | 5/53 | 7/53 |
| My scenarios, query accuracy | 28/32 | 28/32 |

The two extra errors both come from scenario 9, in which a blue cup sits where a red one used to be.
With colour off, the blue cup takes over the red cup's identity, and the true red cup is then given a
new ID. Results on the supplied data stayed the same because none of its labels occurs in two
colours, so that data cannot tell us whether colour is useful.

## 4. Three failures

The model failed in five of my 11 scenarios. Three of the causes are described here, and none of them
has been fixed yet.

**1. A move inside one room (scenario 7).**
- *Input:* a blue book is shifted 1.5 m but stays in room A.
- *Output:* a second book, `book_2`. *Expected:* it remains `book_1`.
- *Why:* the shift exceeds the 0.5 m limit, and the moved-object rule only searches other rooms.

**2. Found before it was missed (scenario 8).**
- *Input:* the robot sees a red cup in room B before returning to room A, its previous location.
- *Output:* `cup_2`, leaving two cups on the map. *Expected:* a single cup.
- *Why:* an object can be matched as moved only once it is marked missing, and the model never
  merges two records afterwards.

**3. A lookalike takes over (scenario 3).** Of the three, this is the most dangerous mistake.
- *Input:* a blue vase goes undetected for one frame, and the robot then sees another blue vase in a
  different room.
- *Output:* the other vase is given the ID `vase_1`. *Expected:* a new ID.
- *Why:* the model takes a single missed frame as proof that the vase is gone. The red cup in the
  supplied data carries the same risk, because a different red cup in R3 would look exactly alike.
  For that reason the match is recorded as `inferred` and not `known`.

## 5. What I would try next

1. Count an object as gone only after two missed sightings, to address failure 3.
2. Allow a missing object to be matched within its own room, to address failure 1.
3. Combine two records once later evidence shows they are the same object, to address failure 2.
4. Include object IDs in query scoring, and add a check for duplicate doorways.
5. Learn the 0.5 m limit and the confidence values from data and stop setting them by hand.