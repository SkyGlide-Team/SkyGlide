#!/bin/bash
set -eu
cd "$(dirname "$0")"
umask 077
if [ ! -f .venv/.ready ]; then
    python3.11 -m venv .venv
    env -u GEMINI_API_KEY -u GOOGLE_API_KEY .venv/bin/python -I -m pip install -r c/integration/track_c_review/mac-requirements.txt
    touch .venv/.ready
fi
exec .venv/bin/python -I -B start.py
