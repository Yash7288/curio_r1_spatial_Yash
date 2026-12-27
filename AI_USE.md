# AI use

Track: 03 / Spatial. Last updated: 2026-12-27.

| agent and model | what I used it for | which files / parts |
|---|---|---|
| Claude Code (Opus 5.6) | Planning and writing the code, one part at a time | `starter/world_model.py`, `draw_map.py`, `PART*_PLAN.md` |
| Claude Code (Opus 5.6) | Writing the tests, my 11 scenarios with their answers, the scoring and the ablation | `tests/`, `EVALUATION_PLAN.md` |
| Claude app (Opus 5.6) | Explaining the task, the reading list and the results | None |
| Claude app (Opus 5.6) | Drafting most of the prompts I gave Claude Code, and reviewing its plans | Part 1 to 4, map and evaluation prompts |
| Claude app (Opus 5.6) | Testing my pushed code in a separate copy | Read only |
| Claude app (Opus 5.6) | Git help, and drafting documents from what I told it | `CLAUDE.md`, `DECISIONS.md`, `DEVLOG.md`, this file |

## How I split the work before handing it to the agent

I chose Spatial, although the agent recommended Memory, because I like mapping things. The build
followed the four steps in the task PDF: rooms and doors, objects, uncertainty, then queries. After
that came the map pictures and the evaluation.

For parts 2 to 4 and the evaluation, the agent wrote a plan first and stopped. After each part I ran
the tests and compared the output with what the observations should give. I made every commit myself.

## One thing the agent got wrong, and how I caught it

- The Claude app gave me a commit command that left out the `tests/` folder, so the map tests were
  not pushed. I noticed the file was missing and asked about it.
- Claude Code's evaluation plan said the door status score would catch a doorway stored twice. It
  did not: scenario 1 stored one twice and still scored 100%. The agent reported this itself.

## One part I wrote or rewrote fully myself, and why

None so far. The agents wrote the code. I made the choices, ran the checks and did the commits.

## Mock model

Not applicable. The Spatial track needs no model.
