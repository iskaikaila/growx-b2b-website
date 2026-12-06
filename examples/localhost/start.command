#!/bin/sh
set -eu
runtime=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
python="$runtime/.venv/bin/python"
if [ ! -x "$python" ]; then python3 -m venv "$runtime/.venv"; fi
if ! "$python" -c 'import jsonschema' 2>/dev/null; then
    "$python" -m pip install -r "$runtime/requirements.txt"
fi
exec "$python" "$runtime/start.py" "$@"
