#!/bin/zsh
# Arranca a app em http://localhost:8765 (cria o ambiente Python na primeira vez).
set -e
cd "$(dirname "$0")"
if [[ ! -x .venv/bin/python ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -q -r requirements.txt
fi
( sleep 1.5 && open "http://localhost:${PCB_PORT:-8765}" ) &
exec .venv/bin/python -m pcbuilder.app
