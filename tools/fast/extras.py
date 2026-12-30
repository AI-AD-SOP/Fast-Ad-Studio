"""Extra tools: music, splitting voice from music, one spoken line, a frame as a reference picture, the sound check, the dashboard page."""
import html
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import Stop, check, claims, fix, learn, make, media, plan, say
from .jobs import Shop, settings

SOUND_MODELS = {"music": "suno-v6", "split": "suno-vocal-split"}


def free_name(ad, stem, ext):
    """sound/<stem>-v1.<ext>, -v2 ... Nothing is ever written over."""
    used = {j["file"] for j in ad.state["jobs"].values()}
    n = 1
    while f"sound/{stem}-v{n}{ext}" in used or (ad.dir / f"sound/{stem}-v{n}{ext}").exists():
        n += 1
    return f"sound/{stem}-v{n}{ext}"


def music(ad, title, style, seconds=None, avoid="", api=None, dry=False):
    """Instrumental background music. Revana makes two tracks for one price."""
    if not style.strip() or len(style) > 1000 or not title.strip() or len(title) > 80:
        raise Stop("Music needs a title (up to 80 letters) and a style (up to 1000), for example: warm piano, slow, hopeful")
    if seconds is not None and not 10 <= seconds <= 360:
        raise Stop("Music is 10 to 360 seconds long")
    inp = {"instrumental": True, "title": title, "style": style}
    inp.update({"duration": seconds} if seconds else {}, **({"negative_tags": avoid[:200]} if avoid else {}))
    r = {"kind": "music", "what": f"music {title}", "target": {"sound": title}, "file": free_name(ad, "music-" + plan.slug(title), ".mp3"),
         "body": {"model": SOUND_MODELS["music"], "input": inp}}
    return Shop(ad, api).run([r], lambda j: None, dry)


def split(ad, source, api=None, dry=False):
    """The voice and the music of a clip or file as two files. Sound effects are not a third file: they stay in one of the two."""
    src = ad.clip_file(source) if source in ad.state["clips"] else plan.find(ad, source)
    if not src.is_file():
        raise Stop(f"{source} is not a clip and not a file")
    seconds = media.probe(src)["seconds"]
    if not 2 <= seconds <= 480:
        raise Stop("Only sound of 2 seconds to 8 minutes can be split")
    name = free_name(ad, "split-" + plan.slug(src.stem), ".mp3")
    shop, body = Shop(ad, api), {"model": SOUND_MODELS["split"], "input": {"audio_url": ""}}
    if not dry:
        shop.video()
    wav = ad.dir / "sound" / f"source-{plan.sha(src)[:10]}.wav"
    wav.parent.mkdir(exist_ok=True)
    if not wav.is_file():
        media.ff("-i", src, "-vn", "-ac", "2", "-ar", "44100", wav)
    body["input"]["audio_url"] = shop.link(wav)
    return shop.run([{"kind": "split", "what": f"voice and music of {src.name}", "target": {"sound": src.name}, "file": name, "body": body}],
                    lambda j: None, dry)


def speak(ad, line, words=None, base=None, api=None, dry=False):
    """One script line, or a few words of it, in the person's locked voice. Never other words than the script's."""
    x = ad.lines().get(line)
    if not x:
        raise Stop(f"There is no script line {line}")
    text = words or x["text"]
    part, whole = say.plain(text), say.plain(x["text"])
    if not part or not any(whole[i:i + len(part)] == part for i in range(len(whole))):
        raise Stop(f"Those words are not in line {line}: {x['text']!r}")
    owner = ad.voice_owner(x["who"])
    locked = ad.state["voices"].get(owner)
    if not locked:
        raise Stop(f"{owner} has no locked voice yet")
    known = {v for y in plan.read(plan.ROOT / "knowledge" / "voices.json")["voices"] for v in (y["name"], y["id"])}
    if not base and locked["choice"] not in known:
        raise Stop(f"{owner}'s voice is a recording. Name a voice that is close with --base; the result is then changed into the locked voice.")
    r = {"kind": "speech", "what": f"line {line} by {owner}", "target": {"sound": line}, "file": free_name(ad, plan.slug(line), ".mp3"),
         "body": {"model": settings()["speech"]["model"], "input": {"text": say.spoken(text), "voice": make.voice_id(base or locked["choice"])}}}
    done = Shop(ad, api).run([r], lambda j: None, dry)
    if not done:
        return None
    out = ad.dir / done[0]["file"]
    if base and base != locked["choice"]:
        wav = out.with_suffix(".wav")
        fix.convert(out, ad.dir / locked["file"], wav, keep_intonation=False)
        out = wav
    return out


def frame(ad, source, second, name):
    """A sharp picture out of a good clip, to use as the picture (file) of a place or thing."""
    src = ad.clip_file(source) if source in ad.state["clips"] else plan.find(ad, source)
    length = media.probe(src)["seconds"]
    if not 0 <= second < length:
        raise Stop(f"That video is {length:.1f} s long")
    out = ad.dir / "inputs" / "frames" / f"{plan.slug(name)}.png"
    if out.exists():
        raise Stop(f"{out.name} exists already; choose another name")
    out.parent.mkdir(parents=True, exist_ok=True)
    media.ff("-ss", f"{second:.3f}", "-i", src, "-frames:v", "1", out)
    return out


# ------------------------------------------------------------------ the sound check (earshot, on this computer, free)
def sound_checker():
    home = Path.home() / ".earshot-venv"
    return home / ("Scripts/earshot.exe" if os.name == "nt" else "bin/earshot")


def sounds(ad, only=None):
    """What else is heard in each clip besides speech. The labels are hints: look and listen at that moment."""
    tool = sound_checker()
    if not tool.is_file():
        raise Stop("The sound checker is not installed (EDITOR_SOP.md, setup checklist). Say that the sounds were not checked.")
    ids = only or [c["id"] for c in ad.plan["clips"] if c["id"] in ad.state["clips"]]
    folder = ad.dir / "checks"
    folder.mkdir(exist_ok=True)

    def one(cid):
        r = media.call([tool, "timeline", ad.clip_file(cid), "--threads", "2"])
        text = r.stdout.decode("utf-8", errors="replace")
        if r.returncode or "TRANSCRIPT" not in text:
            return cid, None
        (folder / f"sounds-{cid}.txt").write_text(text, encoding="utf-8")
        return cid, heard(text)
    with ThreadPoolExecutor(2) as pool:                     # each one needs about 2 GB of memory
        return list(pool.map(one, ids))


def heard(text):
    """The lines about other things than speech, gaps and cuts, plus the short description of each part."""
    parts, _, rows = text.partition("TRANSCRIPT")
    out = [x.strip() for x in parts.partition("SECTIONS")[2].splitlines() if x.strip()]
    for x in rows.partition("NOTES")[0].splitlines()[1:]:
        p = x.split()
        if len(p) > 2 and p[0][:1].isdigit() and p[1].rstrip("?") not in ("VOICE", "GAP", "CUT", "-"):
            out.append(x.strip())
    return out


# ------------------------------------------------------------------ the dashboard page
def dashboard(ad):
    """dashboard.html: the whole ad on one page, to look at. Approvals still happen in the chat."""
    e, st = html.escape, ad.state

    def tile(title, inside):
        return f"<section><h3>{e(title)}</h3>{inside}</section>"

    def video(rel):
        return f'<video controls preload="metadata" src="{e(rel)}"></video>'
    names = {k: n for k, (_, n, _) in ad.pictures().items()}
    pics = [tile(names[k], f'<img src="{e(p["file"])}" alt="{e(names[k])}">') for k, p in st["pictures"].items() if k in names]
    voices = [tile(w, f'<p>{e(v["choice"])}</p><audio controls src="{e(v["file"])}"></audio>') for w, v in st["voices"].items()]
    clips = [tile(f"Clip {c['id']}", video(ad.clip_file(c["id"]).relative_to(ad.dir).as_posix()) +
                  f"<p>{'checked and passed' if check.passed(ad, c['id']) else 'not passed yet'}, version {st['clips'][c['id']]['current']}</p>")
             if c["id"] in st["clips"] else tile(f"Clip {c['id']}", "<p>not made yet</p>") for c in ad.plan["clips"]]
    final = [tile(f.name, video("final/" + f.name)) for f in sorted((ad.dir / "final").glob("*.mp4"))]
    fine = not claims.problems(ad)[0]
    rows = [("Spent", f"${ad.spent():.2f} of ${settings()['limit_usd_per_ad']}"), ("Video model", st["model"] or "not agreed yet"),
            ("Health claims", ("none in the script" if not ad.plan["claims"] else "confirmed" if claims.cleared(ad) else "not confirmed yet") if fine else "not listed yet"),
            ("Faces and voices", "approved" if st["cast"] else "not approved yet"), ("Still to change", str(len(learn.open_feedback(ad)))),
            ("Lessons saved", str(len(st["lessons"])))]
    parts = [("Finished video", final), ("Clips", clips), ("Voices", voices), ("Pictures", pics)]
    out = ad.dir / "dashboard.html"
    out.write_text("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                   f"<title>{e(ad.name)}</title><style>body{{font:17px/1.5 system-ui;margin:2rem;max-width:1200px}}"
                   ".g{display:grid;gap:1rem;grid-template-columns:repeat(auto-fill,minmax(230px,1fr))}section{border:1px solid #bbb;"
                   "border-radius:10px;padding:1rem}img,video,audio{width:100%}td{padding:.2rem 1.5rem .2rem 0}</style>"
                   f"<h1>{e(ad.name)}</h1><table>" + "".join(f"<tr><td>{e(a)}</td><td><b>{e(b)}</b></td></tr>" for a, b in rows) + "</table>"
                   + "".join(f"<h2>{t}</h2><div class=g>{''.join(x)}</div>" for t, x in parts if x) + "</html>", encoding="utf-8")
    return out
