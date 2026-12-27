# Decisions

## 1. Taking on the Curio task (2026-12-26)
- Chose: to do the Curio Round 1 task.
- Why: curiosity. I wanted to see how a machine can learn from what it experiences.
- Considered and rejected: nothing specific. This was a personal choice, not a technical one.

## 2. Track: Spatial (2026-12-26)
- Chose: Track 3, Spatial world modelling.
- Why: I like mapping things. A map is also something I can draw and check by eye against the
  observations, so I can see when it is wrong. The track needs no AI model.
- Considered and rejected:
  - Memory: my AI agent recommended it as the safer choice for the time left, because it has no
    geometry. I accepted the extra risk because mapping interests me more.
  - Decision: it is about choosing the robot's next action, and I would rather build the map.
## 3. Object matching (2026-12-27)
- Chose: same label, same room, no colour clash, and within 0.5 m of the last position in the room.
- Why: detection IDs change every frame, so I can't use them to recognise an object.
- Considered and rejected: matching by label alone, because it would merge two different cups.

## 4. Objects that move between rooms (2026-12-27)
- Chose: keep the same ID only if the object is already missing and there is one candidate. Mark the
  match as inferred, with confidence 0.8 (colour agrees) or 0.5 (no colour). I set these by hand.
- Why: a wrong guess is worse than admitting I am not sure.
- Considered and rejected: always giving a new ID, because the moved cup was counted twice.
