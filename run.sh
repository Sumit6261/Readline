#!/usr/bin/env bash
# One-click start for macOS / Linux: creates a virtual environment, installs packages, loads demo data, starts the server.
cd "$(dirname "$0")"
[ -d venv ] || python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python seed_demo.py
python app.py
