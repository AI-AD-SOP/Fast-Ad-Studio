"""Fixing only what is wrong. A finished fix is a new version of the clip; the older ones stay until the ad is cleaned up."""
import subprocess
import sys
import tempfile
from pathlib import Path

from . import ROOT, Stop, listen, make, media, plan
from .jobs import Shop
from .plan import THINGS

ENCODE = ["-c:v", "libx264", "-crf", "11", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
          "-movflags", "+faststart"]


def splice(base, part, out, start, end, part_start=0.0, part_end=None, picture=True, sound=True):
    """Put a piece of `part` in place of base[start:end]. With only the picture or only the sound, the length stays the same.
    shortcut: when the picture changes, the whole clip is encoded again at very high quality; cut on keyframes if many fixes on one clip ever show."""
    b, p = media.probe(base), media.probe(part)
    part_end = p["seconds"] if part_end is None else min(part_end, p["seconds"])
    if not 0 <= start < end <= b["seconds"] + 0.05 or part_end <= part_start:
        raise Stop(f"That part ({start:.2f} to {end:.2f} s) does not fit a clip of {b['seconds']:.2f} s")
    if picture and not sound:
        part_end = min(part_end, part_start + (end - start))
        if part_end - part_start < end - start - 0.15:
            raise Stop("The new picture is shorter than the part it replaces")
    fps, size = b.get("fps") or 24, f"scale={b.get('width')}:{b.get('height')}:force_original_aspect_ratio=increase,crop={b.get('width')}:{b.get('height')}"
    last = end < b["seconds"] - 0.03
    g, v, a = [], [], []
    if picture:
        if start > 0.01:
            g.append(f"[0:v]trim=0:{start:.4f},setpts=PTS-STARTPTS,fps={fps},setsar=1[v0]"); v.append("[v0]")
        hold = f",tpad=stop_mode=clone:stop_duration=0.2,trim=0:{end - start:.4f}" if not sound else ""
        g.append(f"[1:v]trim={part_start:.4f}:{part_end:.4f},setpts=PTS-STARTPTS,{size},fps={fps},setsar=1{hold}[v1]"); v.append("[v1]")
        if last:
            g.append(f"[0:v]trim={end:.4f},setpts=PTS-STARTPTS,fps={fps},setsar=1[v2]"); v.append("[v2]")
        g.append("".join(v) + f"concat=n={len(v)}:v=1:a=0[v]")
    if sound:
        form = "aformat=sample_rates=48000:channel_layouts=stereo"
        long = (part_end - part_start) if picture else (end - start)
        if start > 0.01:
            g.append(f"[0:a]atrim=0:{start:.4f},asetpts=PTS-STARTPTS,{form},afade=t=out:st={max(start - 0.012, 0):.4f}:d=0.012[a0]"); a.append("[a0]")
        g.append(f"[1:a]atrim={part_start:.4f}:{part_end:.4f},asetpts=PTS-STARTPTS,{form},apad=whole_dur={long + 0.1:.4f},atrim=0:{long:.4f},"
                 f"afade=t=in:d=0.012,afade=t=out:st={max(long - 0.012, 0):.4f}:d=0.012[a1]"); a.append("[a1]")
        if last:
            g.append(f"[0:a]atrim={end:.4f},asetpts=PTS-STARTPTS,{form},afade=t=in:d=0.012[a2]"); a.append("[a2]")
        g.append("".join(a) + f"concat=n={len(a)}:v=0:a=1[a]")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    if not picture:                                     # two steps: in one, FFmpeg 8.0 freezes; and the picture stays untouched
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "sound.wav"
            media.ff("-i", base, "-i", part, "-filter_complex", ";".join(g), "-map", "[a]", "-c:a", "pcm_s16le", wav)
            media.ff("-i", base, "-i", wav, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out)
        return
    keep_sound = [] if sound else (["-map", "0:a"] if b["sound"] else [])
    media.ff("-i", base, "-i", part, "-filter_complex", ";".join(g), "-map", "[v]",
             *(["-map", "[a]"] if sound else keep_sound), *ENCODE, *(["-c:a", "copy"] if not sound and b["sound"] else []), out)


def current(ad, cid):
    return ad.clip_file(cid), make.next_version(ad, cid)


def shot_range(ad, cid, shot, start=None, end=None):
    c, f = ad.clip(cid), ad.clip_file(cid)
    if not 1 <= shot <= len(c["shots"]):
        raise Stop(f"Clip {cid} has {len(c['shots'])} shots")
    if start is not None and end is not None:
        return start, end
    edges = [0.0, *media.cuts(f), media.probe(f)["seconds"]]
    if len(edges) - 1 != len(c["shots"]):
        raise Stop(f"Clip {cid}: the shot's edges are not certain (cuts at {edges[1:-1]}). Look at the frames and give --from and --to")
    return edges[shot - 1], edges[shot]


# ------------------------------------------------------------------ paid fixes
def new_shot(ad, cid, shot, note="", start=None, end=None, api=None, dry=False):
    """Make one shot again on its own and put it in the clip. The other shots stay as they are."""
    left = plan.not_ready(ad)
    if left:
        raise Stop("\n".join(left))
    a, b = shot_range(ad, cid, shot, start, end)
    shop, c = Shop(ad, api), ad.clip(cid)
    r = make.clip_request(ad, shop, c, only_shot=shot, note=note)
    r["target"]["swap"] = {"base": ad.clip_file(cid).relative_to(ad.dir).as_posix(), "start": a, "end": b, "how": "shot",
                           "lines": [i for i, _ in c["shots"][shot - 1].get("say", [])]}
    return shop.run([r], lambda j: make.placed(ad, j), dry)


def edit(ad, cid, start, end, change, things=(), api=None, dry=False):
    """Change something in the picture between two moments (a colour, a prop, a background). Sound and lips' timing stay."""
    f, n = current(ad, cid)
    total = media.probe(f)["seconds"]
    if not 0 <= start < end <= total + 0.05:
        raise Stop(f"The clip is {total:.1f} s long")
    a, b = start, min(end, total)
    if b - a < 4.05:                                    # the model needs at least 4 seconds; only start..end is used afterwards
        a = max(0.0, min(a - (4.05 - (b - a)) / 2, total - 4.05))
        b = min(total, a + 4.05)
    piece = ad.dir / "clips" / "parts" / f"{cid}-v{n}-before.mp4"
    piece.parent.mkdir(parents=True, exist_ok=True)
    if b - a < 4:
        raise Stop("The clip is too short to edit; make it again instead")
    media.ff("-ss", f"{a:.3f}", "-i", f, "-t", f"{b - a:.3f}", "-an", *ENCODE[:8], piece)
    shop = Shop(ad, api)
    prompt = (f"Edit this video. Change only this: {change} Everything else stays exactly the same: faces, hair, clothes, bodies, lip "
              "movement, other objects, place, light, colours, framing, camera movement, cuts and timing. No text, no captions.")
    inp = {"video_url": shop.link(piece), "resolution": shop.video()["resolution"]}
    if ad.state["model"] == "seedance":
        inp["aspect_ratio"] = "adaptive"                # Muse doesn't know this value and keeps the clip's shape by itself
    for i, t in enumerate(things, 1):
        prompt += f" Image {i} shows exactly how the {t} must look."
    if things:
        inp["image_urls"] = shop.links([ad.picture_file(ad.picture(THINGS, t)) for t in things])
    r = {"kind": "edit", "what": f"edit of clip {cid} ({start:.1f} to {end:.1f} s)", "file": f"clips/parts/{cid}-v{n}-edit.mp4",
         "target": {"clip": cid, "version": n, "shot": 0, "note": change,
                    "swap": {"base": f.relative_to(ad.dir).as_posix(), "start": start, "end": min(end, total), "how": "picture",
                             "from": round(start - a, 3)}},
         "body": {"model": shop.video()["model"], "task": "video_edit", "input": {"prompt": prompt, **inp}}}
    return shop.run([r], lambda j: make.placed(ad, j), dry)


def place(ad, job):
    """Put a finished shot or edit into its clip."""
    t = job["target"]
    s, part, out = t["swap"], ad.dir / job["file"], f"clips/{t['clip']}-v{t['version']}.mp4"
    if s["how"] == "picture":
        splice(ad.dir / s["base"], part, ad.dir / out, s["start"], s["end"], s["from"], s["from"] + s["end"] - s["start"], sound=False)
        why = f"{job['what']}: {t['note']}"
    else:
        stop = None
        if s["lines"]:                                  # end the new shot shortly after its last word
            heard = listen.words(part)
            stop = heard[-1][1] + 0.35 if heard else None
        splice(ad.dir / s["base"], part, ad.dir / out, s["start"], s["end"], 0.0, stop)
        why = f"shot {t['shot']} made again" + (f": {t['note']}" if t.get("note") else "")
    make.add_version(ad, t["clip"], t["version"], out, why)


# ------------------------------------------------------------------ free fixes
def trim(ad, cid, start=0.0, end=None):
    f, n = current(ad, cid)
    total = media.probe(f)["seconds"]
    end = total if end is None else end
    if not 0 <= start < end <= total + 0.05:
        raise Stop(f"The clip is {total:.1f} s long")
    out = f"clips/{cid}-v{n}.mp4"
    media.ff("-i", f, "-ss", f"{start:.3f}", "-to", f"{end:.3f}", *ENCODE, ad.dir / out)
    make.add_version(ad, cid, n, out, f"trimmed to {start:.2f}-{end:.2f} s")
    ad.save()


def sound(ad, cid, wav, start, end, why="sound replaced"):
    """Replace the sound between two moments; the picture stays."""
    f, n = current(ad, cid)
    out = f"clips/{cid}-v{n}.mp4"
    splice(f, wav, ad.dir / out, start, end, picture=False)
    make.add_version(ad, cid, n, out, why)
    ad.save()


def convert(src, voice_file, out, keep_intonation=True):
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "voice_convert.py"), "convert", str(src), str(voice_file), str(out),
                        *(["--keep-intonation"] if keep_intonation else [])], stdin=subprocess.DEVNULL)
    if r.returncode or not out.is_file():
        raise Stop("The voice tool did not finish; is it installed? (EDITOR_SOP.md, setup checklist)")


def voice(ad, cid, who, start, end, keep_intonation=True):
    """Same words, same timing, but in the person's locked voice (free; about 15-30 s of work per second of speech)."""
    if who not in ad.state["voices"]:
        raise Stop(f"{who} has no locked voice")
    f, locked = ad.clip_file(cid), ad.dir / ad.state["voices"][who]["file"]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        src, out = Path(tmp) / "in.wav", Path(tmp) / "out.wav"
        media.ff("-ss", f"{start:.3f}", "-to", f"{end:.3f}", "-i", f, "-vn", "-ac", "1", "-ar", "44100", src)
        convert(src, locked, out, keep_intonation)
        a, b = media.loudness(src), media.loudness(out)
        if a is not None and b is not None and min(a, b) > -60:         # as loud as it was
            level = Path(tmp) / "level.wav"
            media.ff("-i", out, "-af", f"volume={a - b:.2f}dB", level)
            out = level
        sound(ad, cid, out, start, end, f"{who}'s locked voice at {start:.1f}-{end:.1f} s")


def back(ad, cid, version):
    x = ad.state["clips"].get(cid) or {"versions": {}}
    if str(version) not in x["versions"]:
        raise Stop(f"Clip {cid} has versions {', '.join(x['versions']) or 'none'}")
    x["current"] = int(version)
    ad.save()
