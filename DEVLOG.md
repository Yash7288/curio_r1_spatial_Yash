# Development log

## 2026-12-26
- Did: set up the repo and pushed the kit. Read the task and reading list, and picked Spatial.
  Wrote down my first decisions, my AI use so far and the rules for my agent. No code yet.
- Broke / got stuck on: the push failed with a 403 because my Mac was signed in to a different
  GitHub account. Switching to SSH fixed it.
- Next: build rooms and doors, then objects.

## 2026-12-27
- Did: finished part 1 (rooms and doors), part 2 (objects) and part 3 (missing and moved objects).
  34 tests pass and 5 of the 8 demos run.
- Broke / got stuck on: after part 2 the map had 15 objects instead of 14, because the red cup was
  counted twice when it moved from R4 to R3. Part 3 fixed it by matching the new sighting to the
  missing cup. The match is marked inferred, because it could be a different red cup.
- Later the same day: finished part 4 (query functions). 54 tests pass and all 8 demos run. Planning it
  showed that connection_between(R2, R2) wrongly returned a door, so the agent fixed that.
- At night: drew the first and final maps, then ran 11 scenarios of my own. No matching errors on the
  supplied data (0/51), 5/53 on mine. Turning colour off raised that to 7/53. 65 tests pass.
- Next: write-up, README, setup file, logs and submission.

## 2026-12-28
- Did: finished the write-up, setup file and Claude Code logs.
- Broke / got stuck on: nothing new in the code. I left the known failures unfixed and reported them.
- Next: check a fresh clone, then submit.
