"""Hearing, all on this computer: what was said and when (Whisper), and whose voice it is (CAM++, part of the voice tool)."""
import difflib
import json
import os
import re
import subprocess
import tempfile
import threading
from pathlib import Path

from . import ROOT, Stop, media, say

MODEL = ROOT / "models" / "faster-whisper-small.en"
_model, _lock = None, threading.Lock()


def words(path, start=None, end=None):
    """[[start, end, word, sureness], ...]"""
    global _model
    with _lock:
        if _model is None:
            if not (MODEL / "model.bin").is_file():
                raise Stop("The listening model is not installed yet: see the setup checklist in EDITOR_SOP.md")
            os.environ["HF_HUB_OFFLINE"] = "1"
            from faster_whisper import WhisperModel
            _model = WhisperModel(str(MODEL), device="cpu", compute_type="int8", local_files_only=True,
                                  num_workers=3, cpu_threads=max(1, (os.cpu_count() or 4) // 3))
    snd = media.sound(path, start, end)
    if len(snd) < 1600:
        return []
    segs, _ = _model.transcribe(snd, language="en", word_timestamps=True, beam_size=5, condition_on_previous_text=False)
    off = start or 0
    return [[round(w.start + off, 2), round(w.end + off, 2), w.word.strip(), round(w.probability, 2)] for s in segs for w in s.words or []]


def compare(lines, heard):
    """Script lines against heard words. Returns (differences, {line id: (start, end)})."""
    want = [(lid, w) for lid, text in lines for w in say.plain(text)]
    got = [(h, w) for h in heard for w in say.plain(h[2])]
    m = difflib.SequenceMatcher(None, [w for _, w in want], [w for _, w in got], autojunk=False)
    diffs, times = [], {}
    for op, a0, a1, b0, b1 in m.get_opcodes():
        if op != "equal":
            at = got[b0][0][0] if b0 < len(got) else (got[-1][0][1] if got else 0.0)
            diffs.append({"at": at, "line": want[min(a0, len(want) - 1)][0] if want else None,
                          "script": " ".join(w for _, w in want[a0:a1]), "heard": " ".join(w for _, w in got[b0:b1]),
                          "sure": min((h[3] for h, _ in got[b0:b1]), default=None)})
        if op in ("equal", "replace"):
            for k in range(min(a1 - a0, b1 - b0)):
                lid, h = want[a0 + k][0], got[b0 + k][0]
                s, e = times.get(lid, (h[0], h[1]))
                times[lid] = (min(s, h[0]), max(e, h[1]))
    return diffs, times


SPEAKERS = r'''
import json, os, sys
import numpy as np, torch, torchaudio
spec = json.load(open(sys.argv[1], encoding="utf-8")); H = spec["home"]; sys.path.insert(0, H)
from modules.campplus.DTDNN import CAMPPlus
m = CAMPPlus(feat_dim=80, embedding_size=192)
m.load_state_dict(torch.load(os.path.join(H, "campplus_cn_common.bin"), map_location="cpu", weights_only=True)); m.eval()
def emb(f):
    f = torchaudio.compliance.kaldi.fbank(torch.from_numpy(np.load(f))[None], num_mel_bins=80, dither=0, sample_frequency=16000)
    with torch.no_grad(): e = m((f - f.mean(0, keepdim=True))[None])[0]
    return e / e.norm()
ref = {k: emb(f) for k, f in spec["voices"].items()}
out = []
for f in spec["pieces"]:
    e = emb(f); out.append({k: round(float(e @ v), 2) for k, v in ref.items()})
json.dump(out, open(spec["out"], "w"))
'''


def voice_home():
    return Path(os.environ.get("VOICE_TOOLS") or Path.home() / "voice-tools")


def voices_ready():
    return (voice_home() / "seed-vc" / "campplus_cn_common.bin").is_file() and voice_python().is_file()


def voice_python():
    return voice_home() / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def who_speaks(voices, pieces):
    """voices {name: file}, pieces [(file, start, end)] -> [{name: score}]. 1.0 is the same recording; the same person is
    mostly 0.45 to 0.85; short and shouted lines can drop to 0.36 (measured on about 20 lines)."""
    import numpy as np
    if not pieces:
        return []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp)
        spec = {"home": str(voice_home() / "seed-vc"), "voices": {}, "pieces": [], "out": str(tmp / "out.json")}
        for i, (name, f) in enumerate(voices.items()):
            np.save(tmp / f"v{i}.npy", media.sound(f))
            spec["voices"][name] = str(tmp / f"v{i}.npy")
        for i, (f, a, b) in enumerate(pieces):
            np.save(tmp / f"p{i}.npy", media.sound(f, a, b))
            spec["pieces"].append(str(tmp / f"p{i}.npy"))
        (tmp / "spec.json").write_text(json.dumps(spec), encoding="utf-8")
        (tmp / "score_voices.py").write_text(SPEAKERS, encoding="utf-8")
        r = subprocess.run([str(voice_python()), str(tmp / "score_voices.py"), str(tmp / "spec.json")], capture_output=True,
                           stdin=subprocess.DEVNULL)
        if r.returncode:
            raise Stop("the voice check failed: " + r.stderr.decode(errors="replace")[-300:])
        return json.loads((tmp / "out.json").read_text())


def tidy(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())
