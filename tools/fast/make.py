"""The making steps, in order: voices, pictures, the cast approval, then every clip at the same time."""
import html
import shutil
import time

from . import ROOT, Stop, media, plan, say
from .jobs import Shop, settings, short, unfinished
from .plan import PEOPLE, THINGS, VIEWS, sha

BACKDROP = {
    PEOPLE: "Photoreal character sheet of ONE person on a plain light grey studio backdrop, soft even light, no text, no logos. Left: "
            "head-and-shoulders portrait facing the camera, neutral relaxed face. Right: the same person full body, standing, same "
            "clothes. Natural skin with pores and small flaws, not a model. The person: ",
    VIEWS: "Photoreal still of an empty place, no people, no text, no logos, vertical. Taken at eye level the way a drama is filmed. ",
    THINGS: "Photoreal picture of one object on a plain light grey background, soft even light, sharp, no hands, no people, no extra "
            "text. The object: ",
}
SHAPE = {PEOPLE: "4:3", VIEWS: "9:16", THINGS: "3:4"}
SAMPLE_WORDS = ("I never thought it would happen to me. But one morning, I looked in the mirror, and I knew something had to change. "
                "So I made a promise, right there. And I kept it.")


# ------------------------------------------------------------------ voices
def voices(ad, api=None, only=None, dry=False):
    """Two or three voice options per speaking person, all reading the same words, so they are easy to compare."""
    cfg, wanted = settings(), []
    for who in ad.speakers():
        if (only and who != only) or (not only and ad.state["voices"].get(who)):
            continue
        options = ad.people()[who].get("voice_options") or []
        if not options and not ad.people()[who].get("voice_file"):
            raise Stop(f"{who} has no voice_options in the plan. Pick 2 or 3 fitting voices from knowledge/voices.json")
        for v in options:
            if v in ad.state["voice_options"].get(who, {}):
                continue
            wanted.append({"kind": "voice sample", "what": f"voice {v} for {who}", "target": {"who": who, "voice": v},
                           "file": f"voices/{plan.slug(who)}-{plan.slug(v)}.mp3",
                           "body": {"model": cfg["speech"]["model"], "input": {"text": ad.plan.get("sample_words") or SAMPLE_WORDS,
                                                                              "voice": voice_id(v)}}})
    return Shop(ad, api).run(wanted, lambda j: placed(ad, j), dry)


def voice_id(name):
    for v in plan.read(ROOT / "knowledge" / "voices.json")["voices"]:
        if name in (v["name"], v["id"]):
            return v["id"]
    raise Stop(f"There is no voice called {name} in knowledge/voices.json")


def choose_voice(ad, who, choice):
    """Lock one voice for a person: one of the options, or a clean recording (5 to 15 seconds) in the ad's folder."""
    if who not in ad.speakers():
        raise Stop(f"{who} is not a speaking person in this ad (they are: {', '.join(ad.speakers())})")
    got = ad.state["voice_options"].get(who, {}).get(choice)
    source = ad.dir / got["file"] if got else plan.find(ad, choice)
    if not source.is_file():
        raise Stop(f"{choice} is not one of {who}'s voice options and not a file")
    length = media.probe(source)["seconds"]
    if length < 4:
        raise Stop(f"That recording is only {length:.1f} s. A voice sample needs 5 to 15 seconds of clean speech.")
    out = ad.dir / "voices" / f"{plan.slug(who)}-LOCKED.wav"
    out.parent.mkdir(exist_ok=True)
    most = min(12.0, 28.0 / most_voices(ad))            # Revana takes 30 s of voices per clip in all
    media.ff("-i", source, "-t", f"{most:.2f}", "-vn", "-ac", "1", "-ar", "44100", "-af", "loudnorm=I=-18:TP=-2", "-ar", "44100", out)
    ad.state["voices"][who] = {"file": f"voices/{out.name}", "sha": sha(out), "choice": choice}
    ad.save()
    return out


def most_voices(ad):
    return max([len(ad.clip_speakers(c)) for c in ad.plan["clips"]] + [1])


# ------------------------------------------------------------------ pictures
def pictures(ad, api=None, only=None, dry=False):
    """All sheets at once: every person, every side of every place, every returning thing. A second wave makes the ones that
    copy another picture (the other side of a room, an older version of a person)."""
    errors, _ = plan.problems(ad)
    if errors:
        raise Stop("Fix the plan first:\n  " + "\n  ".join(errors))
    all_, wave = ad.pictures(), []
    todo = [k for k in all_ if (k in only if only else not fresh(ad, k))]
    if only and set(only) - set(all_):
        raise Stop(f"No such picture: {sorted(set(only) - set(all_))}. The names are: {', '.join(all_)}")
    for k in list(todo):                               # a file that is already there costs nothing
        kind, name, x = all_[k]
        if x.get("file"):
            src = plan.find(ad, x["file"])
            dest = ad.dir / "pictures" / (k + src.suffix.lower())
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(src, dest)
            ad.state["pictures"][k] = {"file": f"pictures/{dest.name}", "sha": sha(dest), "recipe": recipe(x)}
            todo.remove(k)
    ad.save()
    made = []
    while todo:
        wave = [k for k in todo if like(ad, all_[k][2], all_) not in todo]
        if not wave:
            raise Stop("These pictures copy each other in a circle: " + ", ".join(todo))
        made += Shop(ad, api).run([picture_request(ad, api, k, all_, dry) for k in wave], lambda j: placed(ad, j), dry)
        if dry:
            if len(wave) < len(todo):
                print(f"  and {len(todo) - len(wave)} more that copy one of these")
            break
        todo = [k for k in todo if k not in wave]
    return made


def recipe(x):
    return short(repr([x.get("picture"), x.get("like"), x.get("file")]))


def fresh(ad, key):
    got = ad.state["pictures"].get(key)
    return bool(got) and (ad.dir / got["file"]).is_file() and got["recipe"] == recipe(ad.pictures()[key][2])


def like(ad, x, all_):
    if not x.get("like"):
        return None
    for k, (_, name, _) in all_.items():
        if name == x["like"]:
            return k
    raise Stop(f"like: {x['like']} is not a picture in the plan")


def picture_request(ad, api, key, all_, dry):
    cfg, (kind, name, x) = settings()["picture"], all_[key]
    inp = {"prompt": BACKDROP[kind] + x["picture"], "aspect_ratio": SHAPE[kind], "resolution": cfg["resolution"], "output_format": "png"}
    base = like(ad, x, all_)
    if base:
        if base not in ad.state["pictures"]:
            raise Stop(f"{name} copies {x['like']}, which has no picture yet. Make that one first.")
        what = {PEOPLE: "Image 1 is the same person. Keep the face, bone structure and skin exactly; change only what is described. ",
                VIEWS: "Image 1 shows another side of the SAME place. Keep its materials, colours, furniture, light and time of day. "
                       "Turn the camera as described. ",
                THINGS: "Image 1 is the same object. Keep its shape, colours and size. "}[kind]
        inp["prompt"] = what + inp["prompt"]
        inp["image_urls"] = [Shop(ad, api).link(ad.picture_file(base))]
    n = 1 + sum(1 for j in ad.state["jobs"].values() if j["target"].get("picture") == key)
    return {"kind": "picture", "what": f"picture of {name}", "target": {"picture": key, "recipe": recipe(x)},
            "file": f"pictures/{key}-v{n}.png", "body": {"model": cfg["model"], "input": inp}}


def cast_page(ad):
    """cast.html: every face with its voice, for the person's one approval."""
    e, cards = html.escape, []
    faces = {name: k for k, (kind, name, _) in ad.pictures().items() if kind == PEOPLE}
    for who in dict.fromkeys([*ad.people()]):
        img = f'<img src="{e(ad.state["pictures"][faces[who]]["file"])}" alt="{e(who)}">' if faces.get(who) in ad.state["pictures"] else ""
        owner, snd = ad.voice_owner(who), ""
        if owner in ad.speakers():
            v = ad.state["voices"].get(owner)
            snd = (f'<p>Voice: {e(v["choice"])}</p><audio controls src="{e(v["file"])}"></audio>' if v else "".join(
                f'<p>Voice option: <b>{e(n)}</b></p><audio controls src="{e(o["file"])}"></audio>'
                for n, o in ad.state["voice_options"].get(owner, {}).items()) or "<p>No voice yet</p>")
        cards.append(f"<section><h2>{e(who)}</h2>{img}{snd}</section>")
    out = ad.dir / "cast.html"
    out.write_text("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width'>"
                   f"<title>Cast: {e(ad.name)}</title><style>body{{font:17px/1.5 system-ui;margin:2rem;max-width:1100px}}"
                   "main{display:grid;gap:1.5rem;grid-template-columns:repeat(auto-fit,minmax(320px,1fr))}section{border:1px solid #bbb;"
                   "border-radius:10px;padding:1rem}img,audio{width:100%}</style>"
                   f"<h1>The people in {e(ad.name)}</h1><p>Look at each face and play each voice. Every clip copies them.</p><main>"
                   + "".join(cards) + "</main></html>", encoding="utf-8")
    return out


def lock_cast(ad):
    """Run only after the person said yes in the chat to the faces AND the voices."""
    ad.state["cast"] = None
    left = [x for x in plan.not_ready(ad) if not any(y in x for y in ("has not approved", plan.MODEL_OPEN, plan.CLAIMS_OPEN))]
    if left:
        raise Stop("Not ready to approve yet:\n  " + "\n  ".join(left))
    ad.state["cast"] = {"fingerprint": plan.cast_fingerprint(ad), "at": time.strftime("%Y-%m-%d %H:%M")}
    ad.save()


def choose_model(ad, name):
    """Run only after the person agreed to this video model in the chat, or named it themselves."""
    known = settings()["video"]
    if name not in known:
        raise Stop(f"The video models are: {', '.join(known)}")
    if ad.state["model"] not in (None, name) and any(j["kind"] in ("clip", "shot", "edit") and j["status"] != "failed" for j in ad.state["jobs"].values()):
        raise Stop(f"This ad already has clips made with {ad.state['model']}; two models in one ad look different. Start a new ad to use {name}.")
    ad.state["model"] = name
    ad.save()


# ------------------------------------------------------------------ clips
def clip_request(ad, shop, c, only_shot=None, note=""):
    cfg = shop.video()
    pics, speakers = plan.references(ad, c, only_shot)
    inp = {"prompt": plan.prompt(ad, c, only_shot) + (f"IMPORTANT: {note}\n" if note else ""), "resolution": cfg["resolution"],
           "duration": c["seconds"] if only_shot is None else plan.shot_seconds(ad, c, only_shot),
           "aspect_ratio": cfg["aspect_ratio"], "audio": True}
    if pics:
        inp["image_urls"] = shop.links(pics)
    if speakers:
        inp["audio_urls"] = shop.links([ad.dir / ad.state["voices"][w]["file"] for w in speakers])
    n = next_version(ad, c["id"])
    part = "" if only_shot is None else f" shot {only_shot}"
    name = f"clips/{c['id']}-v{n}.mp4" if only_shot is None else f"clips/parts/{c['id']}-v{n}-shot{only_shot}.mp4"
    return {"kind": "clip" if only_shot is None else "shot", "what": f"clip {c['id']}{part}", "file": name,
            "target": {"clip": c["id"], "version": n, "shot": only_shot, "note": note}, "body": {"model": cfg["model"], "input": inp}}


def next_version(ad, cid):
    """The next free number: versions that exist and versions that are still being made both count."""
    used = [int(v) for v in ad.state["clips"].get(cid, {}).get("versions", {})]
    used += [j["target"]["version"] for j in ad.state["jobs"].values() if j["target"].get("clip") == cid]
    return max(used, default=0) + 1


def clips(ad, api=None, only=None, again=False, note="", dry=False):
    """Every clip at the same time. Refuses until each speaking person has a locked voice and the cast is approved."""
    left = plan.not_ready(ad)
    if left:
        raise Stop("Clips can't be made yet:\n  " + "\n  ".join(left))
    todo = [ad.clip(i) for i in only] if only else ad.plan["clips"]
    if not again:
        todo = [c for c in todo if c["id"] not in ad.state["clips"]]
    shop = Shop(ad, api)
    return shop.run([clip_request(ad, shop, c, note=note) for c in todo], lambda j: placed(ad, j), dry)


def placed(ad, job):
    """A finished request takes its place in the ad."""
    t = job["target"]
    if "voice" in t:
        ad.state["voice_options"].setdefault(t["who"], {})[t["voice"]] = {"file": job["file"], "sha": job["sha"]}
    elif "picture" in t:
        ad.state["pictures"][t["picture"]] = {"file": job["file"], "sha": job["sha"], "recipe": t["recipe"]}
    elif "swap" in t:
        from . import fix
        fix.place(ad, job)
    elif "clip" not in t:
        return                                          # music, a spoken line, a split or a 1080p piece: the file itself is the result
    else:
        add_version(ad, t["clip"], t["version"], job["file"], ("made again" + (f": {t['note']}" if t.get("note") else "")) if t["version"] > 1 else "first take")


def add_version(ad, cid, n, file, why):
    x = ad.state["clips"].setdefault(cid, {"versions": {}, "current": None})
    x["versions"][str(n)] = {"file": file, "sha": sha(ad.dir / file), "why": why}
    x["current"] = n


def resume(ad, api=None):
    keys = unfinished(ad)
    shop = Shop(ad, api)
    if not keys:
        print("Nothing was left unfinished.")
        return []
    print(f"Finishing {len(keys)} earlier requests. They are not paid for twice.")
    return shop.finish(keys, lambda j: placed(ad, j))
