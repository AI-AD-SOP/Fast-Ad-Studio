"""FFmpeg helpers: length, sound, frames, cutting."""
import json
import subprocess
from pathlib import Path

from . import Stop

FONTS = ("C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf")


LIMIT = 1200       # seconds; the longest real step (captions on a long 1080p ad) takes a few minutes


def call(args, **more):
    """Run a program; one that freezes is stopped, so the studio never waits forever."""
    try:
        return subprocess.run([str(a) for a in args], capture_output=True, stdin=subprocess.DEVNULL, timeout=LIMIT, **more)
    except subprocess.TimeoutExpired:
        raise Stop(f"{args[0]} froze and was stopped after {LIMIT // 60} minutes. Nothing was lost: run the same command again.") from None


def run(args, binary=False):
    r = call(args)
    if r.returncode:
        raise Stop(f"{args[0]} failed: {r.stderr.decode(errors='replace')[-400:]}")
    return r.stdout if binary else r.stdout.decode(errors="replace")


def ff(*args):
    run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", *args])


def probe(path):
    d = json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]))
    v = next((s for s in d["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in d["streams"] if s["codec_type"] == "audio"), None)
    out = {"seconds": float(d["format"].get("duration") or 0), "sound": a is not None, "picture": v is not None}
    if v:
        n, m = v["avg_frame_rate"].split("/")
        out |= {"width": v["width"], "height": v["height"], "fps": float(n) / float(m or 1) if float(m or 1) else 0.0}
    return out


def sound(path, start=None, end=None, rate=16000):
    """The sound as a list of numbers from -1 to 1 (numpy), one channel."""
    import numpy as np
    cut = [] if start is None else ["-ss", f"{max(start, 0):.3f}", "-to", f"{end:.3f}"]
    raw = run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", *cut, "-i", path, "-vn", "-ac", "1", "-ar", rate,
               "-f", "s16le", "-"], binary=True)
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def cuts(path, threshold=0.25):
    """Seconds where the picture changes hard (a new shot)."""
    import re
    r = call(["ffmpeg", "-hide_banner", "-nostdin", "-i", path, "-vf", f"select='gt(scene,{threshold})',showinfo", "-an", "-f", "null", "-"])
    return [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", r.stderr.decode(errors="replace"))]


def loudness(path):
    import re
    r = call(["ffmpeg", "-hide_banner", "-nostdin", "-i", path, "-vn", "-af", "ebur128", "-f", "null", "-"])
    got = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr.decode(errors="replace"))
    return float(got[-1]) if got else None


def label(text):
    """An FFmpeg filter that writes a small yellow label in the corner."""
    font = next((f for f in FONTS if Path(f).is_file()), None)
    where = "fontfile='" + font.replace(":", "\\:") + "':" if font else ""
    return f"drawtext={where}text='{text}':x=6:y=6:fontsize=22:fontcolor=yellow:box=1:boxcolor=black@0.6"


def sheet(path, out, every=0.5, columns=6, width=300):
    """One picture with a frame every half second, the time written on each, for Claude to look through."""
    import math
    rows = max(1, math.ceil(round(probe(path)["seconds"] / every) / columns))
    ff("-i", path, "-vf", f"fps=1/{every}:start_time=0,scale={width}:-2,{label('%{pts}')},tile={columns}x{rows}",
       "-frames:v", "1", "-q:v", "3", out)
