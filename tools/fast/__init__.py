"""Fast Ad Studio: plan once, lock the voices and pictures, render every clip at the same time, then check and fix."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


class Stop(Exception):
    """Something the person or Claude has to deal with. The message says what, in plain words."""


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write(path, data):
    """Write through a temporary file, so a crash never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)
