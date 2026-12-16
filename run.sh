#!/usr/bin/env bash
# One command: ./run.sh   (or: make run / docker compose up)
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
.venv/bin/pip install -q -r requirements.txt
[ -f data/gold_labels.csv ] || .venv/bin/python data/generate_test_data.py
echo "LLM: $([ -n "$ANTHROPIC_API_KEY" ] && echo on || echo 'off (offline heuristics) - set ANTHROPIC_API_KEY to enable')"
echo "Open http://localhost:8000"
.venv/bin/python -m uvicorn app.api:app --port 8000
