"""Putting the ad together, checking the whole of it, captions, the 1080p version, and cleaning up."""
import re
import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

from . import Stop, check, learn, listen, media, plan, write
from .jobs import Shop, settings, unfinished

LOUD = -15.0            # every clip is brought to this level (LUFS), so no clip is louder than the next


def final_file(ad, kind=""):
    return ad.dir / "final" / f"{ad.name}{' - ' + kind if kind else ''}.mp4"


def assemble(ad, music=None):
    ids = [c["id"] for c in ad.plan["clips"]]
    left = [i for i in ids if not check.passed(ad, i)]
    if left:
        raise Stop(f"Not checked and passed yet: {', '.join(left)}. Run studio check, look at the pictures, fix, then studio pass.")
    files = [ad.clip_file(i) for i in ids]
    first, g, joins, at = media.probe(files[0]), [], [], 0.0
    w, h, fps = first["width"], first["height"], round(first["fps"]) or 24
    for n, f in enumerate(files):
        p = media.probe(f)
        loud = media.loudness(f)
        gain = 0.0 if loud is None or loud < -45 else max(-12.0, min(12.0, LOUD - loud))
        secs = p["seconds"]
        g.append(f"[{n}:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},setsar=1,"
                 f"tpad=stop_mode=clone:stop_duration=0.1,trim=0:{secs:.4f},setpts=PTS-STARTPTS[v{n}]")
        src = f"[{n}:a]" if p["sound"] else f"anullsrc=r=48000:cl=stereo:d={secs + 0.1:.4f},"
        g.append(f"{src}aformat=sample_rates=48000:channel_layouts=stereo,volume={gain:.2f}dB,apad=whole_dur={secs + 0.1:.4f},atrim=0:{secs:.4f},"
                 f"asetpts=PTS-STARTPTS,afade=t=in:d=0.01,afade=t=out:st={secs - 0.015:.4f}:d=0.015[a{n}]")
        joins.append({"clip": ids[n], "start": round(at, 3), "seconds": round(secs, 3)})
        at += secs
    g.append("".join(f"[v{n}][a{n}]" for n in range(len(files))) + f"concat=n={len(files)}:v=1:a=1[v][voice]")
    inputs = [x for f in files for x in ("-i", f)]
    if music:
        tune = plan.find(ad, music)                 # repeated just often enough to cover the ad
        inputs += ["-stream_loop", int(at / max(media.probe(tune)["seconds"], 1)), "-i", tune]
        g.append(f"[{len(files)}:a]aformat=sample_rates=48000:channel_layouts=stereo,loudnorm=I={LOUD - 20}:TP=-3,aresample=48000,"
                 f"atrim=0:{at:.4f},afade=t=out:st={max(at - 1.5, 0):.3f}:d=1.5[m];[voice][m]amix=inputs=2:duration=first:normalize=0,"
                 "alimiter=limit=0.89:level=0[a]")
    else:
        g.append("[voice]alimiter=limit=0.89:level=0[a]")
    out = final_file(ad)
    out.parent.mkdir(exist_ok=True)
    media.ff(*inputs, "-filter_complex", ";".join(g), "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "14", "-preset", "medium",
             "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", out)
    write(ad.dir / "final" / "joins.json", joins)
    ad.state["music"] = music or None
    ad.save()
    for old in (final_file(ad, "captions"), final_file(ad, "1080p")):       # made from the previous version, so out of date
        old.unlink(missing_ok=True)
    return out


def check_ad(ad):
    """The whole ad once more: every word in order, silences, black pictures, and a picture of every join."""
    out = final_file(ad)
    if not out.is_file():
        raise Stop("Assemble the ad first")
    heard = listen.words(out)
    diffs, _ = listen.compare([(x["id"], x["text"]) for x in ad.plan["script"]], heard)
    look = [f"{d['at']:.1f}s words: script {d['script']!r}, heard {d['heard']!r}" for d in diffs]
    look += [f"{a[1]:.1f}s: {b[0] - a[1]:.1f} s without speech" for a, b in zip(heard, heard[1:]) if b[0] - a[1] > 2.0]
    r = media.call(["ffmpeg", "-hide_banner", "-nostdin", "-i", out, "-vf", "blackdetect=d=0.1:pix_th=0.06,freezedetect=n=0.001:d=0.7",
                    "-an", "-f", "null", "-"])
    err = r.stderr.decode(errors="replace")
    look += [f"{float(x):.1f}s: black picture" for x in re.findall(r"black_start:([\d.]+)", err)]
    look += [f"{float(x):.1f}s: the picture stands still" for x in re.findall(r"freeze_start: ([\d.]+)", err)]
    starts = [j["start"] for j in plan.read(ad.dir / "final" / "joins.json")][1:]
    pic = ad.dir / "checks" / "joins.jpg"
    if starts:                                              # the last picture before each join beside the first one after it
        with tempfile.TemporaryDirectory() as tmp:
            for n, t in enumerate(x for s in starts for x in (s - 0.08, s + 0.05)):
                media.ff("-ss", f"{t:.3f}", "-i", out, "-frames:v", "1", "-vf", f"scale=300:-2,{media.label(f'{t:.2f}')}", Path(tmp) / f"{n:03d}.png")
            media.ff("-framerate", "1", "-i", Path(tmp) / "%03d.png", "-vf", f"tile=6x{-(-len(starts) * 2 // 6)}", "-frames:v", "1", "-q:v", "3", pic)
    media.sheet(out, ad.dir / "checks" / "whole-ad.jpg", every=1.0, columns=10, width=200)
    write(ad.dir / "checks" / "whole-ad.json", {"look_at": look, "loudness": media.loudness(out), "seconds": media.probe(out)["seconds"]})
    return look


# ------------------------------------------------------------------ captions
WEAK = set("a an the to of my your in on and i for at that with from is was be he she you his her but so or it this every no than as".split())
STYLE = {"size": 78, "from_bottom": 365, "box": True, "max_letters": 32, "capitals": False, "colour": "FFFFFF"}


def times(words, heard):
    """A time for every script word: from the words heard, or evenly between its neighbours when one was not heard."""
    import difflib
    a, b = [listen.tidy(w) for _, w in words], [listen.tidy(h[2]) for h in heard]
    t = [None] * len(words)
    for op, a0, a1, b0, b1 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal" or (op == "replace" and a1 - a0 == b1 - b0):
            for k in range(a1 - a0):
                t[a0 + k] = (heard[b0 + k][0], heard[b0 + k][1])
    guessed, i = [], 0
    while i < len(t):
        if t[i]:
            i += 1
            continue
        j = i
        while j < len(t) and not t[j]:
            j += 1
        lo = t[i - 1][1] if i else 0.0
        hi = t[j][0] if j < len(t) else lo + 0.3 * (j - i)
        new_line = i and words[i - 1][0] != words[i][0]
        if new_line and j < len(t) and words[j][0] == words[i][0]:
            lo = max(lo, hi - 0.3 * (j - i))                # the start of a line belongs next to the rest of that line
        step = max(min((hi - lo) / (j - i), 0.45), 0.03)
        for k in range(i, j):
            t[k] = (lo + (k - i) * step, lo + (k - i + 1) * step)
            guessed.append(f"{words[k][1]} ({t[k][0]:.1f}s)")
        i = j
    return t, guessed


def cards(words, most):
    """Short phrases: a new card at each line and sentence; long sentences split where it reads best."""
    def text(c):
        return " ".join(words[i][1] for i in c)

    def split(c):
        if len(text(c)) <= most or len(c) < 2:
            return [c]

        def cost(k):
            last = words[c[k - 1]][1]
            return abs(len(text(c[:k])) - len(text(c[k:]))) - (15 if last[-1] in ",;:—" else 0) + (25 if listen.tidy(last) in WEAK else 0)
        k = min(range(1, len(c)), key=cost)
        return split(c[:k]) + split(c[k:])
    out, cur = [], []
    for i, (lid, w) in enumerate(words):
        if cur and (words[cur[-1]][0] != lid or re.search(r"[.?!][\"']?$", words[cur[-1]][1])):
            out.append(cur)
            cur = []
        cur.append(i)
    out.append(cur)
    return [c for s in out for c in split(s)]


def captions(ad, source=None):
    """Burn in the script's own words, in the style of the reference video (ad.json, captions)."""
    st = STYLE | ad.plan.get("captions", {})
    src = plan.find(ad, source) if source else (final_file(ad, "1080p") if final_file(ad, "1080p").is_file() else final_file(ad))
    if not src.is_file():
        raise Stop("There is no finished video to caption yet")
    if src.stem.endswith("captions"):
        raise Stop("That video already has captions; use the one without")
    words = [(x["id"], w) for x in ad.plan["script"] for w in x["text"].split() if listen.tidy(w)]
    t, guessed = times(words, listen.words(src))
    rows = [[t[c[0]][0], t[c[-1]][1] + 0.25, " ".join(words[i][1] for i in c)] for c in cards(words, st["max_letters"])]
    for r, nxt in zip(rows, [*rows[1:], None]):
        r[1] = max(r[1], r[0] + 0.7)
        if nxt:
            r[1] = max(min(r[1], nxt[0] - 0.02), r[0] + 0.1)

    def stamp(x):
        cs = round(max(x, 0) * 100)
        return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"

    def show(s):
        s = s.replace("\\", "").replace("{", "(").replace("}", ")")
        s = s.upper() if st["capitals"] else s
        w = s.split()
        if len(s) <= 24 or len(w) < 2:
            return s
        k = min(range(1, len(w)), key=lambda k: abs(len(" ".join(w[:k])) - len(" ".join(w[k:]))) + (30 if listen.tidy(w[k - 1]) in WEAK else 0))
        return " ".join(w[:k]) + r"\N" + " ".join(w[k:])
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", st["colour"]):
        raise Stop("captions colour is six letters and numbers, such as FFFFFF")
    c = st["colour"]
    font = settings()["caption_font"]["windows" if sys.platform == "win32" else "mac"]
    box = "3,18,0" if st["box"] else "1,6,2"
    ass = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
           "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, "
           "ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
           f"Style: Cap,{font},{int(st['size'])},&H00{c[4:6]}{c[2:4]}{c[0:2]},&H00FFFFFF,&H{'90' if st['box'] else '00'}000000,&H60000000,-1,0,0,0,"
           f"100,100,0,0,{box},2,80,80,{int(st['from_bottom'])},1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
           "Effect, Text\n" + "".join(f"Dialogue: 0,{stamp(a)},{stamp(b)},Cap,,0,0,0,,{show(x)}\n" for a, b, x in rows))
    work = ad.dir / "final"
    (work / "captions.ass").write_text(ass, encoding="utf-8")
    out = src.with_name(src.stem + " - captions.mp4") if source else final_file(ad, "captions")
    # run inside the folder: FFmpeg can't take C:\ paths in this filter
    r = media.call(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-i", src.resolve(), "-vf", "ass=captions.ass",
                    "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags",
                    "+faststart", out.resolve()], cwd=work)
    if r.returncode:
        raise Stop("captions failed: " + r.stderr.decode(errors="replace")[-300:])
    return out, guessed


# ------------------------------------------------------------------ 1080p
def upscale(ad, api=None, dry=False):
    """A sharper 1080p version of the finished ad without captions; captions are burned in afterwards. The sound stays."""
    src = final_file(ad)
    if not src.is_file():
        raise Stop("Assemble the ad first")
    pieces, cur = [], None
    for j in plan.read(ad.dir / "final" / "joins.json"):    # cut only where clips meet, in pieces of at most 50 s
        if cur and cur[1] + j["seconds"] <= 50:
            cur[1] += j["seconds"]
        else:
            cur = [j["start"], j["seconds"]]
            pieces.append(cur)
    shop, wanted, stamp = Shop(ad, api), [], plan.sha(src)[:8]
    for n, (a, secs) in enumerate(pieces, 1):
        f, up = ad.dir / "final" / "parts" / f"{stamp}-{n:02d}.mp4", f"final/parts/{stamp}-{n:02d}-1080p.mp4"
        f.parent.mkdir(exist_ok=True)
        if (ad.dir / up).is_file():
            continue
        media.ff("-i", src, "-ss", f"{a:.4f}", "-t", f"{secs:.4f}", "-an", "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p", f)
        wanted.append({"kind": "1080p piece", "what": f"1080p piece {n} of {len(pieces)}", "target": {"upscale": n}, "file": up,
                       "body": {"model": "video-upscaler", "input": {"video_url": shop.link(f), "resolution": "1080p"}}})
    shop.run(wanted, lambda j: None, dry)
    if dry:
        return None
    g, ins, fps = [], [], round(media.probe(src)["fps"]) or 24
    for n, (_, secs) in enumerate(pieces, 1):
        ins += ["-i", ad.dir / f"final/parts/{stamp}-{n:02d}-1080p.mp4"]
        g.append(f"[{n - 1}:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps={fps},setsar=1,"
                 f"tpad=stop_mode=clone:stop_duration=0.5,trim=0:{secs:.4f},setpts=PTS-STARTPTS[v{n}]")
    g.append("".join(f"[v{n}]" for n in range(1, len(pieces) + 1)) + f"concat=n={len(pieces)}:v=1:a=0[v]")
    out = final_file(ad, "1080p")
    media.ff(*ins, "-i", src, "-filter_complex", ";".join(g), "-map", "[v]", "-map", f"{len(pieces)}:a", "-c:v", "libx264", "-crf", "15",
             "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out)
    return out


# ------------------------------------------------------------------ cleaning up
def leftovers(ad):
    """Everything in the ad's folder that is not needed any more. Kept: the plan, the script, the record, the finished videos,
    the clips that are in the ad, the pictures and the locked voices."""
    keep = {ad.dir / n for n in ("ad.json", "script.txt", "state.json", "cast.html", "lessons.md", "claims-confirmation.md")}
    keep |= {ad.dir / v["file"] for v in ad.state["voices"].values()} | {ad.dir / p["file"] for p in ad.state["pictures"].values()}
    keep |= {ad.dir / x["versions"][str(x["current"])]["file"] for x in ad.state["clips"].values()}
    keep |= {ad.dir / ad.state["music"], plan.ROOT / ad.state["music"]} if ad.state["music"] else set()
    keep |= {f for f in (ad.dir / "final").glob("*") if f.suffix == ".mp4"}
    made = [ad.dir / d for d in ("clips", "voices", "pictures", "checks", "final", "sound")]     # files the person put elsewhere are never touched
    return sorted(f for d in made if d.is_dir() for f in d.rglob("*") if f.is_file() and f not in keep)


def clean(ad, really=False):
    files = leftovers(ad)
    size = sum(f.stat().st_size for f in files) / 1e6
    if really:
        if unfinished(ad):
            raise Stop(f"Some requests are not finished. First run: studio resume {ad.name}")
        if not final_file(ad).is_file():
            raise Stop("There is no finished ad yet; cleaning up comes last")
        if not learn.closed(ad):
            raise Stop(f"First save what this ad taught: studio learned {ad.name}")
        learned = learn.fixes(ad)
        for f in files:
            f.unlink()
        for x in ad.state["clips"].values():
            x["versions"] = {str(x["current"]): x["versions"][str(x["current"])]}
        for d in sorted((d for d in ad.dir.rglob("*") if d.is_dir()), key=lambda d: -len(d.parts)):
            if not any(d.iterdir()):
                shutil.rmtree(d)
        ad.state["fixed_before"] = []                      # the old versions go; what was fixed stays known, each fix once
        ad.state["fixed_before"] = list((Counter(learned) - Counter(learn.fixes(ad))).elements())
        ad.save()
    return files, size
