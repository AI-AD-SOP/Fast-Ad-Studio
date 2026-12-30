"""Checking every clip side by side: words, voices, cuts, loudness, and pictures for Claude to look at. The computer finds what
it can measure; faces, hands, rooms and acting are for Claude's eyes, so a clip counts as checked only after `studio pass`."""
import time
from concurrent.futures import ThreadPoolExecutor

from . import Stop, listen, media, plan, read, write
from .jobs import settings


def clip_lines(ad, c):
    lines = ad.lines()
    return [(lid, lines[lid]["text"]) for s in c["shots"] for lid, _ in s.get("say", [])]


def one(ad, c):
    f, cid = ad.clip_file(c["id"]), c["id"]
    v = ad.state["clips"][cid]["current"]
    info, heard = media.probe(f), listen.words(f)
    lines = clip_lines(ad, c)
    diffs, times = listen.compare(lines, heard)
    cuts, loud = media.cuts(f), media.loudness(f)
    pic = ad.dir / "checks" / f"{cid}-v{v}.jpg"
    pic.parent.mkdir(exist_ok=True)
    media.sheet(f, pic)
    look = []
    for d in diffs:
        sure = "" if d["sure"] is None or d["sure"] >= 0.6 else " (not sure: listen again there)"
        look.append(f"{d['at']:.1f}s words: script {d['script']!r}, heard {d['heard']!r}{sure}")
    if len(cuts) != len(c["shots"]) - 1:
        look.append(f"{len(cuts)} cuts seen at {cuts}, {len(c['shots']) - 1} planned (soft cuts can be missed, flashes can count)")
    if not info["sound"]:
        look.append("the clip has no sound")
    elif loud is not None and lines and not -24 <= loud <= -9:
        look.append(f"loudness {loud} LUFS is unusual")
    if times and max(e for _, e in times.values()) > info["seconds"] - 0.08:
        look.append("the last word may be cut off at the end")
    return {"clip": cid, "version": v, "sha": ad.state["clips"][cid]["versions"][str(v)]["sha"], "seconds": round(info["seconds"], 2),
            "heard": " ".join(h[2] for h in heard), "lines": {k: list(t) for k, t in times.items()}, "cuts": cuts, "loudness": loud,
            "look_at": look, "picture": f"checks/{pic.name}"}


def clips(ad, only=None):
    todo = [c for c in ad.plan["clips"] if c["id"] in ad.state["clips"] and (not only or c["id"] in only)]
    if only and len(todo) != len(only):
        raise Stop("Some of those clips have not been made yet")
    if not todo:
        raise Stop("There are no clips to check yet")
    with ThreadPoolExecutor(3) as pool:
        found = list(pool.map(lambda c: one(ad, c), todo))
    voices(ad, found)
    for r in found:
        write(report_file(ad, r["clip"], r["version"]), r)
    wall(ad)
    return found


def voices(ad, found):
    """Every spoken line against every locked voice."""
    locked = {w: ad.dir / v["file"] for w, v in ad.state["voices"].items()}
    lines, need, pieces, rows = ad.lines(), settings()["same_voice_score"], [], []
    for r in found:
        r["voices"] = {}
        for lid, (a, b) in r["lines"].items():
            if b - a >= 0.6:
                pieces.append((ad.clip_file(r["clip"]), max(a - 0.1, 0), min(b + 0.1, r.get("seconds", b + 0.1))))
                rows.append((r, lid, b - a))
    if not listen.voices_ready():
        for r in found:
            if r["lines"]:
                r["look_at"].append("VOICES NOT CHECKED: the voice tool is not installed (EDITOR_SOP.md, setup checklist)")
        return
    for (r, lid, secs), score in zip(rows, listen.who_speaks(locked, pieces)):
        who = ad.voice_owner(lines[lid]["who"])
        best = max(score, key=score.get)
        r["voices"][lid] = {"who": who, "score": score[who], "best": best}
        weak = " (a short line: listen before you decide)" if secs < 1.5 else ""
        if best != who:
            r["look_at"].append(f"{r['lines'][lid][0]:.1f}s voice: {lid} sounds more like {best} ({score[best]}) than {who} ({score[who]}){weak}")
        elif score[who] < need:
            r["look_at"].append(f"{r['lines'][lid][0]:.1f}s voice: {lid} is not close to {who}'s locked voice ({score[who]}){weak}")


def report_file(ad, cid, v):
    return ad.dir / "checks" / f"{cid}-v{v}.json"


def wall(ad):
    """One frame from the middle of every shot of every clip, in order: differences between clips jump out."""
    import tempfile
    from pathlib import Path
    with tempfile.TemporaryDirectory() as tmp:
        n = 0
        for c in ad.plan["clips"]:
            x = ad.state["clips"].get(c["id"])
            rep = x and report_file(ad, c["id"], x["current"])
            if not rep or not rep.is_file():
                continue
            r = read(rep)
            edges = [0.0, *r["cuts"], r["seconds"]]
            for i in range(len(edges) - 1):
                media.ff("-ss", f"{(edges[i] + edges[i + 1]) / 2:.2f}", "-i", ad.clip_file(c["id"]), "-frames:v", "1", "-vf",
                         f"scale=240:426:force_original_aspect_ratio=decrease,pad=240:426:-1:-1,{media.label(f'{c['id']}.{i + 1}')}",
                         Path(tmp) / f"{n:04d}.png")
                n += 1
        if n:
            media.ff("-framerate", "1", "-i", Path(tmp) / "%04d.png", "-vf", f"tile=8x{-(-n // 8)}", "-frames:v", "1", "-q:v", "3",
                     ad.dir / "checks" / "all-shots.jpg")


def passed(ad, cid):
    """Is the current version checked by the computer AND looked at by Claude?"""
    x = ad.state["clips"].get(cid)
    if not x:
        return False
    v = str(x["current"])
    return (x.get("passed") or {}).get("sha") == x["versions"][v]["sha"] == plan.sha(ad.clip_file(cid))


def mark_passed(ad, cid, saw):
    x = ad.state["clips"].get(cid) or {}
    if not x:
        raise Stop(f"Clip {cid} has not been made yet")
    rep = report_file(ad, cid, x["current"])
    now = plan.sha(ad.clip_file(cid))
    if not rep.is_file() or read(rep)["sha"] != now:
        raise Stop(f"Check clip {cid} first: studio check {ad.name} {cid}")
    if len(saw.split()) < 6:
        raise Stop("Say what you looked at and what about every point in the check (faces, hands, things, place, words, voices)")
    x["passed"] = {"sha": now, "saw": saw, "at": time.strftime("%Y-%m-%d %H:%M")}
    ad.save()
