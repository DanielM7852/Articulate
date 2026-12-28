#!/usr/bin/env bash
# Full ARCTIC benchmark, in order. About 1 hour on an M4 (the live replay of the generalist dominates).
set -euo pipefail
cd "$(dirname "$0")"
PY=.venv/bin/python
$PY -m fricatives.run manifest
$PY -m fricatives.run generalist      # offline + live replay through Articulate's StreamSession (~55 min)
$PY -m fricatives.run acoustic
$PY -m fricatives.run inspect
$PY -m fricatives.run specialist      # leave-one-speaker-out
$PY -m fricatives.run evaluate
$PY -m fricatives.run timing
$PY -m fricatives.run plot
