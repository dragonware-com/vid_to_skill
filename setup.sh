#!/usr/bin/env bash
# Create the virtual environment and install dependencies.
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
"$PY" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
echo
echo "Done. Activate with:  source .venv/bin/activate"
echo "Then run:             python -m vid_to_doc path/to/video.mp4"
