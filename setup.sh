#!/bin/sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
cd "$SCRIPT_DIR"

if command -v uv >/dev/null 2>&1; then
    echo "Using uv"
    uv sync --locked --no-dev --no-python-downloads
else
    PYTHON=""
    for candidate in python3.14 python3.13 python3.12 python3; do
        if command -v "$candidate" >/dev/null 2>&1 &&
            "$candidate" -c 'import sys; raise SystemExit(sys.version_info < (3, 12))'
        then
            PYTHON=$candidate
            break
        fi
    done

    if [ -z "$PYTHON" ]; then
        echo "ERR Python 3.12 or later is required" >&2
        exit 1
    fi

    echo "Using $PYTHON and pip3"
    "$PYTHON" -m venv .venv
    .venv/bin/python -c '
import pathlib
import subprocess
import tomllib

with pathlib.Path("pyproject.toml").open("rb") as file:
    dependencies = tomllib.load(file)["project"]["dependencies"]

subprocess.run(
    [str(pathlib.Path(".venv/bin/pip3")), "install", *dependencies],
    check=True,
)
'
fi

echo "OK setup completed"
