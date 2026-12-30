"""The studio's commands. Claude runs them; the person only runs `studio set-key` and `studio claims clear-all`."""
import argparse
import getpass
import os
import re
import sys

from . import ROOT, Stop, check, claims, extras, finish, fix, learn, listen, make, media, plan, read, write
from .jobs import unfinished
from .plan import Ad
from .revana import KEY, Revana, load_key

EXAMPLE = ROOT / "config" / "example-ad.json"


def new(name):
    d = plan.ADS / name
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
        raise Stop("An ad's name uses small letters, numbers and dashes, for example: green-dress")
    if d.exists():
        raise Stop(f"The ad {name} already exists")
    d.mkdir(parents=True)
    ad = {**read(EXAMPLE), "people": {}, "places": {}, "things": {}, "script": [], "clips": []}
    del ad["claims"]                                     # Claude has to decide this for every script; an empty list would mean "none"
    write(d / "ad.json", ad)
    (d / "script.txt").write_text("", encoding="utf-8")
    print(f"Made ads/{name}. Next: save the approved script in script.txt word for word, and write ad.json like {EXAMPLE.name}.")
    print("Read first: memory/lessons.md" + (" and memory/my-style.md (what this editor likes)" if (learn.MEMORY / "my-style.md").is_file() else ""))
    for x in learn.repeated()[:10]:
        print("  keeps happening:", x)


def set_key():
    if not sys.stdin.isatty():
        raise Stop("The person runs this themselves in a command window (Guide 1, Step 5).")
    print("Paste your Revana key and press Enter. Nothing appears while you paste: that is normal.")
    a, b = getpass.getpass("Key: ").strip(), getpass.getpass("Once more: ").strip()
    if a != b:
        raise Stop("The two didn't match. Nothing was saved; run the command again.")
    if not re.fullmatch(r"[A-Za-z0-9._-]{16,200}", a):
        raise Stop("That doesn't look like a Revana key. Nothing was saved.")
    env = ROOT / ".env"
    rest = [x for x in (env.read_text(encoding="utf-8").splitlines() if env.is_file() else []) if not x.startswith(KEY + "=")]
    env.write_text("\n".join([*rest, f"{KEY}={a}"]) + "\n", encoding="utf-8")
    if os.name != "nt":
        env.chmod(0o600)
    print("The key was saved on this computer only.")


def ready():
    """Is this computer set up? Costs nothing."""
    import shutil
    import subprocess
    rows = [("Python 3.12 or newer", sys.version_info >= (3, 12)), ("FFmpeg", bool(shutil.which("ffmpeg") and shutil.which("ffprobe")))]
    if rows[1][1]:
        have = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True).stdout.decode(errors="replace")
        rows.append(("FFmpeg can write captions", " ass " in have and " drawtext " in have))
    try:
        import faster_whisper  # noqa: F401
        ok = True
    except ImportError:
        ok = False
    rows += [("Listening tool", ok and (listen.MODEL / "model.bin").is_file()), ("Voice tool", listen.voices_ready()),
             ("Sound checker", extras.sound_checker().is_file()), ("Node.js (for the video viewer and finding skills)", bool(shutil.which("npx")))]
    if (ROOT / ".git").exists():                         # a downloaded copy has no .git and can't upload anything
        hooks = subprocess.run(["git", "config", "core.hooksPath"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        rows.append(("Privacy check before every save", hooks == ".githooks"))
    try:
        load_key()
        rows.append(("Revana key is set", True))
        rows.append((f"Revana answers (balance ${Revana().balance():.2f})", True))
    except Stop as e:
        rows.append((f"Revana key: {e}", False))
    for what, good in rows:
        print(("[ok]      " if good else "[MISSING] ") + what)
    if not all(g for _, g in rows):
        raise Stop("This computer is not ready yet. Guide 1 and the setup checklist in EDITOR_SOP.md have the missing steps.")
    print("This computer is ready to make ads.")


def status(ad):
    errors, warnings = plan.problems(ad)
    for f in learn.open_feedback(ad):
        print(f"  STILL TO CHANGE ({f['id']}): {f['text']}")
    print(f"{ad.name}: ${ad.spent():.2f} spent; video model: {ad.state['model'] or 'not agreed yet'}")
    for x in errors:
        print("  FIX IN THE PLAN:", x)
    for x in warnings:
        print("  consider:", x)
    if errors:
        return
    left, made = plan.not_ready(ad), ad.state["clips"]
    ids = [c["id"] for c in ad.plan["clips"]]
    waiting = [ad.state["jobs"][k]["what"] for k in unfinished(ad)]
    todo, unpassed = [i for i in ids if i not in made], [i for i in ids if i in made and not check.passed(ad, i)]
    print(f"  voices locked: {len(ad.state['voices'])} of {len(ad.speakers())}; pictures: "
          f"{sum(k in ad.state['pictures'] for k in ad.pictures())} of {len(ad.pictures())}; clips made: {len(ids) - len(todo)} of {len(ids)}; "
          f"passed: {len(ids) - len(todo) - len(unpassed)}")
    if waiting:
        print(f"  next: studio resume {ad.name}   (unfinished: {', '.join(waiting)})")
    elif todo:
        print("  next: " + ("\n        ".join(left) if left else f"studio clips {ad.name}"))
    elif unpassed:
        print(f"  next: studio check {ad.name}, look, fix, then studio pass for: {', '.join(unpassed)}")
    elif not finish.final_file(ad).is_file():
        print(f"  next: studio assemble {ad.name}")
    elif not learn.closed(ad):
        print(f"  the ad is assembled: check it, show it to the person, then captions.\n  when they say it is finished and saved: studio learned {ad.name}")
    elif finish.leftovers(ad):
        print(f"  last step, the cleanup: studio clean {ad.name}   (show the list, ask, then add --yes)")
    else:
        print("  finished and cleaned up")


def show(found):
    for r in found:
        print(f"clip {r['clip']} (version {r['version']}, {r['seconds']} s)  picture: {r['picture']}")
        if r.get("voices"):
            print("   voices: " + ", ".join(f"{k} {v['who']} {v['score']}" for k, v in r["voices"].items()))
        for x in r["look_at"] or ["nothing measured is wrong; now look at the picture"]:
            print("   -", x)


def build():
    ap = argparse.ArgumentParser(prog="studio", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="command")

    def cmd(name, text, *args):
        p = sub.add_parser(name, help=text, description=text)
        for a in args:
            flags, kw = (a, {}) if isinstance(a, str) else a
            p.add_argument(*([flags] if isinstance(flags, str) else flags), **kw)
    price = ("--price", {"action": "store_true", "help": "only show the price"})
    note = ("--note", {"default": "", "help": "what must be different this time"})
    a, b = ("--from", {"dest": "start", "type": float}), ("--to", {"dest": "end", "type": float})
    a_, b_ = ("--from", {"dest": "start", "type": float, "required": True}), ("--to", {"dest": "end", "type": float, "required": True})
    ids = ("clips", {"nargs": "*"})
    cmd("ready", "is this computer set up? (free)")
    cmd("set-key", "save your Revana key (you run this yourself)")
    cmd("new", "start an ad", "ad")
    cmd("status", "where the ad is and what comes next (free)", "ad")
    cmd("model", "lock the video model the person agreed to (free)", "ad", ("model", {"choices": list(read(ROOT / "config" / "settings.json")["video"])}))
    cmd("claims", "status: list the health claims. clear-all: confirm them (you run this yourself)", ("what", {"choices": ["status", "clear-all"]}), "ad")
    cmd("prompt", "show exactly what the video model will be told (free)", "ad", "clip")
    cmd("voices", "make voice options for every speaking person", "ad", ("--who", {}), price)
    cmd("choose-voice", "lock one voice for a person (free)", "ad", "who", "voice")
    cmd("pictures", "make every person, place and thing picture at once", "ad", ("--again", {"nargs": "+", "metavar": "PICTURE"}), price)
    cmd("cast", "write cast.html: the faces and voices to approve (free)", "ad")
    cmd("lock-cast", "after the person approved the faces and voices", "ad")
    cmd("clips", "make every clip that does not exist yet, all at once", "ad", ids, price)
    cmd("resume", "finish requests that were interrupted, without paying twice", "ad")
    cmd("check", "check clips side by side (free)", "ad", ids)
    cmd("look", "frames of a clip or any video file, close together (free)", "ad", "clip", a, b, ("--every", {"type": float, "default": 0.1}))
    cmd("hear", "what is said between two moments, when, and in whose voice (free)", "ad", "clip", a, b)
    cmd("pass", "Claude looked at the clip and it has no known flaw", "ad", "clip", ("--saw", {"required": True}))
    cmd("again", "make whole clips again", "ad", ("clips", {"nargs": "+"}), note, price)
    cmd("fix-shot", "make one shot again and put it in the clip", "ad", "clip", ("shot", {"type": int}), note, a, b, price)
    cmd("edit", "change something in the picture between two moments", "ad", "clip", a_, b_, ("--change", {"required": True}),
        ("--thing", {"action": "append", "default": []}), price)
    cmd("fix-voice", "the same words in the locked voice (free, slow)", "ad", "clip", "who", a_, b_, ("--flat", {"action": "store_true"}))
    cmd("sound", "replace the sound between two moments (free)", "ad", "clip", "file", a_, b_)
    cmd("trim", "keep only a part of a clip (free)", "ad", "clip", a, b)
    cmd("back", "go back to an earlier version of a clip (free)", "ad", "clip", "version")
    cmd("sounds", "what is heard besides speech, clip by clip (free, about a minute each)", "ad", ids)
    cmd("speak", "one script line, or some of its words, in the locked voice", "ad", "line", ("--words", {}), ("--base", {}), price)
    cmd("music", "make background music (two tracks)", "ad", "title", ("--style", {"required": True}), ("--seconds", {"type": int}),
        ("--avoid", {"default": ""}), price)
    cmd("split", "separate the voice from the music of a clip or file", "ad", "source", price)
    cmd("frame", "save a picture out of a clip, to use as a reference (free)", "ad", "source", ("second", {"type": float}), "name")
    cmd("dashboard", "write dashboard.html: the whole ad on one page (free)", "ad")
    cmd("assemble", "put the ad together (free)", "ad", ("--music", {}))
    cmd("check-ad", "check the whole ad (free)", "ad")
    cmd("captions", "burn in the captions (free)", "ad", ("--video", {}))
    cmd("upscale", "make the 1080p version", "ad", price)
    cmd("feedback", "save what must change, in short neutral words, before fixing it (free)", "ad", "point")
    cmd("answered", "what was done about one piece of feedback (free)", "ad", "id", "how")
    cmd("lesson", "save a lesson; one that is known already is counted (free)", "ad", "text",
        ("--part", {"required": True, "help": "a heading of memory/lessons.md, or: my style, this ad"}))
    cmd("learned", "every fix and all feedback of this ad; closes the learning when lessons are saved (free)", "ad", ("--nothing-new", {"default": ""}))
    cmd("clean", "list the leftover files; with --yes delete them", "ad", ("--yes", {"action": "store_true"}))
    return ap


def main(argv=None):
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    o = build().parse_args(argv)
    try:
        run(o)
        return 0
    except Stop as e:
        print(f"STOP: {e}", file=sys.stderr)
        return 1


def run(o):
    c = o.cmd
    if c in ("ready", "set-key"):
        return ready() if c == "ready" else set_key()
    if c == "new":
        return new(o.ad)
    ad = Ad(o.ad)
    if c == "status":
        status(ad)
    elif c == "model":
        make.choose_model(ad, o.model)
        print(f"{o.model} makes every clip of {ad.name}.")
    elif c == "claims" and o.what == "clear-all":
        claims.clear_all(ad)
    elif c == "claims":
        errors, warnings = claims.problems(ad)
        for x in [*errors, *warnings, *([] if errors else claims.listing(ad))]:
            print("  " + x)
        errors or print("cleared" if claims.cleared(ad) else "NOT cleared: the person runs claims clear-all " + ad.name)
    elif c == "prompt":
        print(plan.prompt(ad, ad.clip(o.clip)))
    elif c == "voices":
        make.voices(ad, only=o.who, dry=o.price)
        o.price or print(f"Listen on this page: {make.cast_page(ad)}")
    elif c == "choose-voice":
        print(f"Locked: {o.who} = {o.voice} ({make.choose_voice(ad, o.who, o.voice).name})")
        make.cast_page(ad)
    elif c == "pictures":
        make.pictures(ad, only=o.again, dry=o.price)
        o.price or print(f"Look at each picture in {ad.dir / 'pictures'}")
    elif c == "cast":
        print(make.cast_page(ad))
    elif c == "lock-cast":
        make.lock_cast(ad)
        print("The cast is locked.")
    elif c == "clips":
        make.clips(ad, only=o.clips, dry=o.price)
    elif c == "resume":
        make.resume(ad)
    elif c == "check":
        show(check.clips(ad, o.clips))
        print(f"All shots side by side: {ad.dir / 'checks' / 'all-shots.jpg'}")
    elif c == "look":
        f = ad.clip_file(o.clip) if o.clip in ad.state["clips"] else plan.find(ad, o.clip)
        a, b = o.start or 0.0, o.end or media.probe(f)["seconds"]
        cut, out = ad.dir / "checks" / "look.mp4", ad.dir / "checks" / "look.jpg"
        cut.parent.mkdir(exist_ok=True)
        media.ff("-ss", f"{a:.3f}", "-t", f"{b - a:.3f}", "-i", f, "-an", "-crf", "12", cut)
        every = max(o.every, (b - a) / 60)
        media.sheet(cut, out, every=every)
        cut.unlink()
        print(f"{out}  (a frame every {every:.2f} s; the first is at {a:.2f} s of the video; cuts: {media.cuts(f)})")
        if o.clip not in ad.state["clips"]:
            print("said: " + " ".join(w[2] for w in listen.words(f)))
    elif c == "hear":
        f = ad.clip_file(o.clip) if o.clip in ad.state["clips"] else plan.find(ad, o.clip)
        a, b = o.start or 0.0, o.end or media.probe(f)["seconds"]
        for w in listen.words(f, a, b):
            print(f"  {w[0]:6.2f} to {w[1]:6.2f}  {w[2]}" + ("" if w[3] >= 0.6 else f"   (sure for {w[3]:.0%} only)"))
        locked = {w: ad.dir / v["file"] for w, v in ad.state["voices"].items()}
        if locked and listen.voices_ready():
            print("  sounds like:", listen.who_speaks(locked, [(f, a, b)])[0])
    elif c == "pass":
        check.mark_passed(ad, o.clip, o.saw)
        print(f"Clip {o.clip} is passed")
    elif c == "again":
        make.clips(ad, only=o.clips, again=True, note=o.note, dry=o.price)
    elif c == "fix-shot":
        fix.new_shot(ad, o.clip, o.shot, o.note, o.start, o.end, dry=o.price)
    elif c == "edit":
        fix.edit(ad, o.clip, o.start, o.end, o.change, o.thing, dry=o.price)
    elif c == "fix-voice":
        fix.voice(ad, o.clip, o.who, o.start, o.end, not o.flat)
    elif c == "sound":
        fix.sound(ad, o.clip, plan.find(ad, o.file), o.start, o.end)
    elif c == "trim":
        fix.trim(ad, o.clip, o.start or 0.0, o.end)
    elif c == "back":
        fix.back(ad, o.clip, o.version)
    elif c == "sounds":
        for cid, found in extras.sounds(ad, o.clips):
            print(f"clip {cid}: " + ("NOT checked, the sound checker had a problem" if found is None else ""))
            for x in found or []:
                print("   ", x)
        print("These are hints. Look and listen at that moment before calling it a flaw.")
    elif c == "speak":
        f = extras.speak(ad, o.line, o.words, o.base, dry=o.price)
        f and print(f"{f}\nLay it over the clip: studio sound {ad.name} <clip> {f.relative_to(ad.dir).as_posix()} --from ... --to ...")
    elif c in ("music", "split"):
        done = extras.music(ad, o.title, o.style, o.seconds, o.avoid, dry=o.price) if c == "music" else extras.split(ad, o.source, dry=o.price)
        for j in done:
            f = ad.dir / j["file"]
            print("\n".join(str(x) for x in (f, f.with_name(f"{f.stem}-2{f.suffix}")) if x.is_file()))
    elif c == "frame":
        f = extras.frame(ad, o.source, o.second, o.name)
        print(f"{f}\nIn the plan: \"file\": \"{f.relative_to(ad.dir).as_posix()}\"")
    elif c == "dashboard":
        print(extras.dashboard(ad))
    elif c == "assemble":
        print(finish.assemble(ad, o.music))
    elif c == "check-ad":
        for x in finish.check_ad(ad) or ["nothing measured is wrong"]:
            print(" -", x)
        print(f"Look at: {ad.dir / 'checks'}: whole-ad.jpg and joins.jpg")
    elif c == "captions":
        out, guessed = finish.captions(ad, o.video)
        print(out)
        if guessed:
            print("Not heard, so their time is a guess; look there: " + ", ".join(guessed))
    elif c == "upscale":
        print(finish.upscale(ad, dry=o.price) or "")
    elif c == "feedback":
        print(f"Saved as {learn.feedback(ad, o.point)}. After fixing it: studio answered {ad.name} {ad.state['feedback'][-1]['id']} \"what was done\"")
    elif c == "answered":
        learn.answer(ad, o.id, o.how)
        print(f"{o.id} is answered. Is it true for more than this moment? Then save it: studio lesson")
    elif c == "lesson":
        print(learn.lesson(ad, o.text, o.part))
    elif c == "learned":
        for x in learn.fixes(ad):
            print("  fixed:", x)
        for f in ad.state["feedback"]:
            print(f"  {f['id']}: {f['text']}  ->  {f['answer'] or 'NOT ANSWERED'}")
        learn.close(ad, o.nothing_new)
        print(f"The learning of {ad.name} is closed: {len(ad.state['lessons'])} lessons.")
    elif c == "clean":
        files, size = finish.clean(ad, o.yes)
        for f in files:
            print("  " + f.relative_to(ad.dir).as_posix())
        print(f"{len(files)} files, {size:.0f} MB " + ("deleted" if o.yes else "would be deleted. Ask the person, then add --yes"))
    if c in ("again", "fix-shot", "edit", "fix-voice", "sound", "trim", "back") and not getattr(o, "price", False):
        print(f"Now check it again: studio check {ad.name} " + " ".join(o.clips if c == "again" else [o.clip]))
