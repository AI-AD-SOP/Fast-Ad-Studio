#!/bin/bash
# The studio commands on a Mac (Windows uses studio.cmd). Usage:  bash studio.sh ready
ROOT="$(cd "$(dirname "$0")" && pwd)"
[ -x /opt/homebrew/bin/brew ] && eval "$(/opt/homebrew/bin/brew shellenv)"
PYTHONPATH="$ROOT/tools" exec "$ROOT/.venv/bin/python" -m fast "$@"
