#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x .venv/bin/python ]; then exec .venv/bin/python run.py "$@"; fi
if command -v uv >/dev/null; then exec uv run --no-project --python 3.12 run.py "$@"; fi
exec python3 run.py "$@"
