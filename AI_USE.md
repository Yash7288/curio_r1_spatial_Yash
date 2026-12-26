git commit -m "Record AI use so far"# AI use

Track: 03 / Spatial. Last updated: 2026-12-26. No world model code has been written yet, so this
covers planning and setup only.

| agent and model | what I used it for | which files / parts |
|---|---|---|
| Claude (Opus 5.6), Claude app | Explaining the task PDF, the reading list and the three tracks | None (understanding only) |
| Claude (Opus 5.6), Claude app | Git and GitHub help: first commit, repo rename, fixing a push rejected because my Mac was signed in to a different GitHub account | `.gitignore`, repo setup |
| Claude (Opus 5.6), Claude app | Running the smoke test and unfinished demos on its own copy, and reading the 23 observations to list what changes | `round1/track3_spatial/observations.jsonl` (read only) |
| Claude (Opus 5.6), Claude app | Drafting a project README, not used yet | `README.md` (unchanged so far) |
| Claude (Opus 5.6), Claude app | Drafting this file | `AI_USE.md` |

## How I split the work before handing it to the agent

So far I have used the agent to understand the task before any code is written. It recommended the
Memory track. I chose Spatial instead because: TODO (my reason).

Build order proposed by the agent, which I have not confirmed yet:

1. Rooms and connections
2. Object matching
3. Uncertainty and contradictions
4. Queries and the map picture

## One thing the agent got wrong, and how I caught it

Nothing in code yet, because there is no code. TODO: replace this with a real example from the build.

## One part I wrote or rewrote fully myself, and why

None yet. TODO

## Mock model

Not applicable. I am doing the Spatial track, which needs no model.