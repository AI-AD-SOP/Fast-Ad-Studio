"""Fast Ad Studio: plan once, lock the voices and pictures, render every clip at the same time, then check and fix."""
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Stop(Exception):
    """Something the person or Claude has to deal with. The message says what, in plain words."""


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def swap(tmp, path):
    """Put a finished file in its place. On Windows a virus scanner can hold a file for a moment, so try for about 5 seconds."""
    for wait in (0.05, 0.1, 0.2, 0.4, 0.8, 1.5, 2, None):
        try:
            return os.replace(tmp, path)
        except PermissionError:
            if wait is None:
                raise
            time.sleep(wait)


def write(path, data):
    """Write through a temporary file, so a crash never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    swap(tmp, path)
