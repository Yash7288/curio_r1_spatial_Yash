# Agent setup

## Tools
- Agent and model: Claude Code with Claude Opus 5.6 wrote the code, working on my local folder. The
  Claude app with Claude Opus 5.6 helped with planning, reviews, Git and documents.
- Editor and extensions: none beyond the Claude app. I ran commands in the macOS Terminal.
- Python version: 3.10.18

## Recreate the environment
From a fresh clone:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt pytest
python smoke_test.py
python -m pytest tests -q
```
