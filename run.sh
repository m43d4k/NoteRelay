#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHON="$SCRIPT_DIR/.venv/bin/python"

if [ ! -x "$PYTHON" ]; then
    echo "ERR .venv/bin/python is missing or not executable" >&2
    exit 1
fi

cd "$SCRIPT_DIR"
exec "$PYTHON" -m noterelay "$@"

