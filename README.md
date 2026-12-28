# Curio Round 1: Spatial World Model

**Track:** 03 / Spatial
**Author:** Yash Maheshwari

A world model for a simulated house robot. It replays 23 partial observations and builds a map of
rooms, doorways and objects. It keeps what is known, unknown, inferred and contradicted separate,
and keeps the old evidence when something changes.

![Final map](round1/track3_spatial/outputs/map_final.png)

The rooms look slightly crooked because the robot's position readings are noisy.

## Setup

Built with Python 3.10.18. Needs Python 3.10 or newer. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pytest
python smoke_test.py
```

## Run

Demos, from the track folder:

```bash
cd round1/track3_spatial
python starter/run_demos.py    # writes outputs/demo_*.json
python draw_map.py             # writes outputs/map_first_10.png and map_final.png
cd ../..
```

Tests and numbers, from the repository root:

```bash
python -m pytest tests -q
python tests/evaluate.py       # accuracy, ablation and every failure
```

## Results

All 8 required demos run.

| measure | supplied data | my 11 scenarios | mine, colour matching off |
|---|---|---|---|
| Object-matching error rate | 0/51 | 5/53 (9.4%) | 7/53 (13.2%) |
| Door status accuracy | 33/33 | 55/55 | 55/55 |
| Query accuracy | 18/18 | 28/32 (87.5%) | 28/32 (87.5%) |

I built my scenarios to break the model, so these are not real-world error rates.

## Where things are

| path | what it is |
|---|---|
| `round1/track3_spatial/starter/world_model.py` | The world model |
| `round1/track3_spatial/draw_map.py` | Draws the map pictures |
| `round1/track3_spatial/outputs/` | Demo files and maps |
| `round1/track3_spatial/*_PLAN.md` | The agent's plans, approved before building |
| `tests/` | Tests, my scenarios and `evaluate.py` |
| `writeup.md` | Design, results, ablation and failures |
| `DECISIONS.md`, `DEVLOG.md`, `AI_USE.md` | Decisions, daily log and AI use |
| `CLAUDE.md`, `agent/` | Agent rules, setup and raw logs |
| `docs/KIT_README.md` | The kit's original README |

The Memory and Decision folders are the supplied kit files, unchanged.

## Interface changes

Nothing was renamed or removed. I added fields:

- `get_map()` returns `rooms`, `doorways`, `objects` and `glimpsed_rooms`.
- Objects also have `identity` (is it the same object as before?) and `possible_matches`.

## Known limits

- An object that moves more than 0.5 m inside one room is counted as a new object.
- An object seen in its new room before it is missed from the old one is counted twice.
- A lookalike can take the ID of an object the camera skipped for one frame.
- `RETURN` moves are not recorded as evidence that a door is open.

## Not included

- Screen recording, and the Claude app chat log. The Claude Code logs are in `agent/logs/`, with
  personal details replaced by `[REDACTED]`.
