# Decisions

## 1. Taking on the Curio task (2026-12-26)
- Chose: the Curio Round 1 task.
- Why: mostly curiosity. How does a machine learn from what it has been through? I wanted to try
  building that myself.
- Considered and rejected: nothing really. It was a personal call, I wasn't comparing options.

## 2. Track: Spatial (2026-12-26)
- Chose: Track 3, Spatial world modelling.
- Why: I like mapping things. I can also draw a map and compare it with the observations myself, so
  mistakes are easy to spot. And this track doesn't need an AI model.
- Considered and rejected:
  - Memory: my AI agent suggested this one. There's no geometry in it, so it was safer with the time
    I had left. I went with mapping anyway because it interests me more, and accepted the risk.
  - Decision: that track is about picking the robot's next action. I'd rather build the map.

## 3. Object matching (2026-12-27)
- Chose: two sightings are the same object if the label and room match, the colours don't clash, and
  it is within 0.5 m of where it last was in that room.
- Why: detection IDs are new in every frame, so they're no use for recognising anything.
- Considered and rejected: going by label only. Two different cups would become one.

## 4. Objects that move between rooms (2026-12-27)
- Chose: the object keeps its ID only if it was already missing and there's just one candidate. I
  mark the match as inferred, 0.8 confidence if the colour agrees and 0.5 if there's no colour.
  Those numbers are my own guess, set by hand.
- Why: I'd rather the map say "not sure" than guess wrong.
- Considered and rejected: a new ID every time. That counted the moved cup twice.

## 5. Map storage (2026-12-27)
- Chose: plain Python dictionaries, and breadth-first search for routes.
- Why: it's six rooms. I can read all of it and explain each step.
- Considered and rejected: NetworkX. One more thing to install, and I'd barely use it.