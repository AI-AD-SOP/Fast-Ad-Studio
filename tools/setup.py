"""Installs what the studio needs, on Windows and Mac. Safe to run again: finished parts are skipped.

    py -3.12 tools/setup.py        (Windows)        python3.12 tools/setup.py        (Mac)

First come Python 3.12, Git, FFmpeg and Node.js (EDITOR_SOP.md, setup checklist). About 5 GB in all, plus about 3 GB more the first time a voice is fixed.
"""
import hashlib
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "models" / "faster-whisper-small.en"
EARSHOT = "earshot[listen,images] @ git+https://github.com/Leonxlnx/earshot@613c86743cc912c1dbbbf7a8c54ac472184b5b05"
MODEL_SHA = "62b2a45b05ee59acb4a5341b33ee35e041395d378d418a18acfe4c9e768ee37a"


def model_ok():
    f = MODEL / "model.bin"
    if not f.is_file():
        return False
    with open(f, "rb") as h:
        return hashlib.file_digest(h, "sha256").hexdigest() == MODEL_SHA


def main():
    if sys.version_info[:2] != (3, 12):
        sys.exit("Run this with Python 3.12 (Windows: py -3.12 tools/setup.py, Mac: python3.12 tools/setup.py)")
    win = os.name == "nt"
    bin_ = ROOT / ".venv" / ("Scripts" if win else "bin")
    python = bin_ / ("python.exe" if win else "python")
    if not python.is_file():
        print("1 of 5: making the studio's own Python")
        subprocess.run([sys.executable, "-m", "venv", str(ROOT / ".venv")], check=True)
    print("2 of 5: installing the listening tool")
    subprocess.run([str(python), "-m", "pip", "install", "-q", "-r", str(ROOT / "requirements.txt")], check=True)
    if not model_ok():
        print("3 of 5: downloading the listening model (about 500 MB)")
        subprocess.run([str(bin_ / ("hf.exe" if win else "hf")), "download", "Systran/faster-whisper-small.en", "--local-dir", str(MODEL)],
                       check=True, env={**os.environ, "HF_HUB_DISABLE_TELEMETRY": "1"})
        if not model_ok():
            sys.exit("The listening model did not arrive correctly. Delete the models folder and run this again.")
    print("4 of 5: installing the voice tool (about 1.5 GB)")
    subprocess.run([str(python), str(ROOT / "tools" / "voice_convert.py"), "setup"], check=True)
    ears = Path.home() / ".earshot-venv" / ("Scripts" if win else "bin")
    tool = ears / ("earshot.exe" if win else "earshot")
    if not tool.is_file():
        print("5 of 5: installing the sound checker (about 2.6 GB)")
        if not (ears / python.name).is_file():
            subprocess.run([sys.executable, "-m", "venv", str(ears.parent)], check=True)
        pip = [str(ears / python.name), "-m", "pip", "install", "-q"]
        subprocess.run([*pip, "torch", *(["--index-url", "https://download.pytorch.org/whl/cpu"] if win else [])], check=True)
        subprocess.run([*pip, EARSHOT], check=True)
    subprocess.run([str(tool), "doctor", "--fetch"], check=True, stdout=subprocess.DEVNULL)      # its models; quick when they are there
    if (ROOT / ".git").exists():                  # only for whoever maintains the project: the privacy check before every save and upload
        for k, v in (("core.hooksPath", ".githooks"), ("user.name", "Fast Ad Studio"), ("user.email", "studio@fast-ad-studio.local")):
            subprocess.run(["git", "config", k, v], cwd=ROOT, check=True)
    print("Installed. Next: save the Revana key (Guide 1, Step 5), then run: studio ready")


if __name__ == "__main__":
    main()
