"""One ad on disk: ads/<name>/ad.json (the plan, written by Claude), script.txt (the approved script, never changed) and
state.json (what exists, what it cost, what is locked; written only by the tools)."""
import hashlib
import re
import threading
from collections import Counter

from . import ROOT, Stop, claims, read, say, write

ADS = ROOT / "ads"
PEOPLE, VIEWS, THINGS = "people", "views", "things"
MODEL_OPEN, CLAIMS_OPEN = "the video model is not agreed yet", "the health claims are not confirmed yet"


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def squash(text):
    return re.sub(r"\s+", " ", text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')).strip()


class Ad:
    def __init__(self, name):
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            raise Stop("An ad's name uses small letters, numbers and dashes, for example: green-dress")
        self.name, self.dir = name, ADS / name
        if not (self.dir / "ad.json").is_file():
            raise Stop(f"There is no ad called {name}. Start it with: studio new {name}")
        self.plan = read(self.dir / "ad.json")
        self.state = {"voices": {}, "voice_options": {}, "pictures": {}, "cast": None, "claims": None, "model": None, "music": None, "clips": {}, "jobs": {}, "uploads": {},
                      "feedback": [], "lessons": [], "learned": None, "fixed_before": []}
        if (self.dir / "state.json").is_file():
            self.state.update(read(self.dir / "state.json"))
        self.lock = threading.RLock()

    def save(self):
        with self.lock:
            write(self.dir / "state.json", self.state)

    # ---- what the plan talks about
    def people(self):
        return self.plan.get("people", {})

    def voice_owner(self, who):
        """A second look of one person (older, other clothes) says voice_of and shares that person's locked voice."""
        return self.people()[who].get("voice_of", who)

    def speakers(self):
        return sorted({self.voice_owner(x["who"]) for x in self.plan["script"]})

    def lines(self):
        return {x["id"]: x for x in self.plan["script"]}

    def clip(self, cid):
        for c in self.plan["clips"]:
            if c["id"] == cid:
                return c
        raise Stop(f"There is no clip {cid} in this ad")

    def pictures(self):
        """Every picture the plan needs: key -> (kind, name, entry)."""
        out = {}
        for who, p in self.people().items():
            if not p.get("voice_only"):
                out[f"person_{slug(who)}"] = (PEOPLE, who, p)
        for place, p in self.plan.get("places", {}).items():
            for view, v in p.get("views", {}).items():
                out[f"place_{slug(place)}_{slug(view)}"] = (VIEWS, f"{place}/{view}", v)
        for thing, t in self.plan.get("things", {}).items():
            out[f"thing_{slug(thing)}"] = (THINGS, thing, t)
        return out

    def picture(self, kind, name):
        for key, (k, n, _) in self.pictures().items():
            if (k, n) == (kind, name):
                return key
        raise Stop(f"The plan has no picture for {name}")

    def clip_people(self, c):
        return [w for w in c.get("people", []) if not self.people()[w].get("voice_only")]

    def clip_speakers(self, c):
        lines, out = self.lines(), []
        for s in c["shots"]:
            for lid, _ in s.get("say", []):
                w = self.voice_owner(lines[lid]["who"])
                if w not in out:
                    out.append(w)
        return out

    def clip_things(self, c):
        return [t for t in c.get("things", []) if t in self.plan.get("things", {})]

    def picture_file(self, key):
        return self.dir / self.state["pictures"][key]["file"]

    def clip_file(self, cid):
        c = self.state["clips"].get(cid)
        if not c:
            raise Stop(f"Clip {cid} has not been made yet")
        return self.dir / c["versions"][str(c["current"])]["file"]

    def spent(self):
        return round(sum(j.get("usd") or 0 for j in self.state["jobs"].values() if j["status"] != "failed"), 2)


# ------------------------------------------------------------------ checking the plan (free)
def problems(ad):
    """(errors, warnings). Clips can't be made while there is an error."""
    err, warn, p = [], [], ad.plan
    try:
        script = squash((ad.dir / "script.txt").read_text(encoding="utf-8"))
    except OSError:
        return ["script.txt is missing: save the approved script there, word for word"], []
    if not p.get("clips") or not p.get("script"):
        return ["the plan has no script lines or no clips yet"], []
    at = 0
    for x in p["script"]:
        if x["who"] not in ad.people():
            err.append(f"line {x['id']}: {x['who']} is not in people")
        found = script.find(squash(x["text"]), at)
        if found < 0:
            err.append(f"line {x['id']} is not in script.txt word for word, or is out of order: {x['text'][:60]!r}")
        else:
            at = found + len(squash(x["text"]))
    for who, x in ad.people().items():
        if x.get("voice_of") and x["voice_of"] not in ad.people():
            err.append(f"{who}: voice_of names somebody who is not in people")
    if err:
        return err, warn
    order = [x["id"] for x in p["script"]]
    if len(set(order)) != len(order):
        err.append("two script lines have the same id")
    used = [lid for c in p["clips"] for s in c["shots"] for lid, _ in s.get("say", [])]
    for lid in used:
        if lid not in order:
            return [*err, f"a shot says line {lid}, which is not in the script"], warn
    if used != order:
        missing = [i for i in order if i not in used]
        err.append(f"script lines never said: {missing}" if missing else "script lines are repeated or in the wrong order in the clips")
    ids = [c["id"] for c in p["clips"]]
    if len(set(ids)) != len(ids) or any(not re.fullmatch(r"\d\d[a-z]?", i) for i in ids):
        err.append("clip ids must be 01, 02, 03 ... and different")
    seen = Counter(t for c in p["clips"] for t in set(c.get("things", [])))
    for t, n in seen.items():
        if n > 1 and t not in p.get("things", {}):
            err.append(f"'{t}' is seen in {n} clips but has no picture: add it to things, or it will look different each time")
    lines = ad.lines()
    for c in p["clips"]:
        n = c["id"]
        if type(c.get("seconds")) is not int or not 4 <= c["seconds"] <= 30:
            err.append(f"clip {n}: seconds must be a whole number from 4 to 30")
            continue
        if not c.get("shots"):
            err.append(f"clip {n} has no shots")
        for w in c.get("people", []):
            if w not in ad.people():
                err.append(f"clip {n}: {w} is not in people")
        if not c.get("views") and not c.get("no_place"):
            err.append(f"clip {n} has no place picture (views). For a shot without a place say why in no_place")
        for v in c.get("views", []):
            if not any(k == VIEWS and name == v for k, name, _ in ad.pictures().values()):
                err.append(f"clip {n}: the view {v} is not in places")
        said = [lines[i]["text"] for s in c["shots"] for i, _ in s.get("say", [])]
        for s in c["shots"]:
            for lid, how in s.get("say", []):
                who = lines[lid]["who"]
                if who not in c.get("people", []) and lid not in s.get("off_screen", []) and not ad.people()[who].get("voice_only"):
                    err.append(f"clip {n}: {who} speaks {lid} but is not in the clip's people (or list the line in off_screen)")
                if len(how.split()) > 6:
                    warn.append(f"clip {n}: the acting note for {lid} is long; long notes can be spoken aloud")
        words = sum(len(say.plain(t)) for t in said)
        rate = words / c["seconds"]
        if rate > 3.2:
            err.append(f"clip {n}: {words} words in {c['seconds']} s is too fast to say; give it more time or split it")
        elif rate > 2.7:
            warn.append(f"clip {n}: {rate:.1f} words a second is quick")
        if c["seconds"] > 18 and len(c["shots"]) > 1:
            warn.append(f"clip {n} is {c['seconds']} s; 10 to 15 s is easier to fix")
        if len(c["shots"]) > 5:
            warn.append(f"clip {n} has {len(c['shots'])} shots; 2 to 4 is safer")
    for key, (kind, name, x) in ad.pictures().items():
        if not x.get("picture") and not x.get("file"):
            err.append(f"{name}: write what the picture shows (picture) or give a file")
        if not x.get("about"):
            err.append(f"{name}: about is missing (the words every clip uses to describe it)")
        if x.get("file") and not find(ad, x["file"]).is_file():
            err.append(f"{name}: the file {x['file']} does not exist")
    more = claims.problems(ad)
    return err + more[0], warn + more[1]


def find(ad, rel):
    """A file named in the plan: in the ad's folder, or else in the project (such as the product photo)."""
    inside = ad.dir / rel
    f = inside if inside.is_file() else ROOT / rel
    if ROOT not in f.resolve().parents:
        raise Stop(f"{rel} is outside the project folder")
    return f


def not_ready(ad):
    """Everything that must exist before clips are made. Voices come first: no locked voice, no clip."""
    out = problems(ad)[0]
    if out:
        return out
    for who in ad.speakers():
        v = ad.state["voices"].get(who)
        if not v:
            out.append(f"{who} has no chosen voice yet: studio voices {ad.name}, then studio choose-voice")
        elif not (ad.dir / v["file"]).is_file() or sha(ad.dir / v["file"]) != v["sha"]:
            out.append(f"{who}'s voice file changed after it was chosen; choose it again")
    for key, (_, name, _) in ad.pictures().items():
        x = ad.state["pictures"].get(key)
        if not x or not (ad.dir / x["file"]).is_file():
            out.append(f"no picture yet for {name}: studio pictures {ad.name}")
        elif sha(ad.dir / x["file"]) != x["sha"]:
            out.append(f"the picture of {name} changed outside the studio; make it again")
    if not out and (ad.state["cast"] or {}).get("fingerprint") != cast_fingerprint(ad):
        out.append("the person has not approved these characters and voices yet: show them the cast page, and after their yes "
                   f"run studio lock-cast {ad.name}")
    if not ad.state["model"]:
        out.append(f"{MODEL_OPEN}: suggest one, wait for the person's answer, then run studio model {ad.name} seedance (or muse)")
    if not claims.cleared(ad):
        out.append(f"{CLAIMS_OPEN}: the person runs this in their own command window: claims clear-all {ad.name}")
    return out


def cast_fingerprint(ad):
    faces = sorted(ad.state["pictures"][k]["sha"] for k, (kind, _, _) in ad.pictures().items() if kind == PEOPLE)
    voices = sorted(w + ad.state["voices"][w]["sha"] for w in ad.speakers())
    return hashlib.sha256("|".join(faces + voices).encode()).hexdigest()


# ------------------------------------------------------------------ the text the video model gets
def prompt(ad, c, only_shot=None):
    """The clip's prompt. Pictures and voices are numbered in the order `references` returns them."""
    shots = c["shots"] if only_shot is None else [c["shots"][only_shot - 1]]
    secs = c["seconds"] if only_shot is None else shot_seconds(ad, c, only_shot)
    people, speakers = ad.clip_people(c), ad.clip_speakers(c if only_shot is None else {**c, "shots": shots})
    lines, out, n = ad.lines(), [], 0
    count = "one single continuous shot with no cuts" if len(shots) == 1 else f"exactly {len(shots)} shots and hard cuts between them"
    out += [f"FORMAT: vertical 9:16, {secs} seconds, one generation with {count}. No captions, on-screen text, watermarks or logos.",
            f"STYLE: {ad.plan['style']} Same look in every shot.", "REFERENCES:"]
    for w in people:
        n += 1
        out.append(f"- Image {n} is {w}: match this face, hair and body exactly. {ad.people()[w]['about']} "
                   "Take the person only, never the plain studio backdrop.")
    for v in c.get("views", []):
        n += 1
        x = ad.pictures()[ad.picture(VIEWS, v)][2]
        out.append(f"- Image {n} is the place: {x['about']} Recreate exactly this place, its colours and its light. Take the place only.")
    for t in ad.clip_things(c):
        n += 1
        x = ad.plan["things"][t]
        out.append(f"- Image {n} is the {t}: {x['about']} It looks exactly like this in every shot that shows it. "
                   "Take the object only, not its background.")
    for i, w in enumerate(speakers, 1):
        out.append(f"- Audio {i} is {w}'S VOICE. {w} speaks every line in exactly that voice. Never speak the words of the sample.")
    if c.get("setup"):
        out.append(f"PLACE AND POSITIONS: {c['setup']}")
    out.append("SHOTS:")
    for i, s in enumerate(shots, 1):
        out.append(f"Shot {i}. {s['see']}")
        for lid, how in s.get("say", []):
            x = lines[lid]
            heard = lid in s.get("off_screen", []) or ad.people()[x["who"]].get("voice_only")
            where = ", heard but not seen speaking; every visible mouth stays closed" if heard else ""
            out.append(f"  {ad.voice_owner(x['who'])} ({how}){where}: \"{say.spoken(x['text'])}\"")
    rules = read(ROOT / "knowledge" / "pronunciation.json")["voice_directives"]
    out.append(f"SOUND: {c.get('sound', 'quiet natural room sound.')} No music.")
    out.append("RULES: only the quoted lines are spoken, once each, in this order, by the named person. Words in round brackets are "
               "acting directions, never spoken. When someone else speaks, a visible person's mouth stays closed. " + " ".join(rules) +
               " Each shot has a clearly different size or angle from the one before. The first frame is already in motion, never "
               "frozen. Nobody else is in the picture unless a shot says so. " + ad.plan.get("rules", ""))
    text = "\n".join(out).strip() + "\n"
    if len(text) > 30000:
        raise Stop(f"clip {c['id']}: the description is too long for the video model")
    return text


def shot_seconds(ad, c, shot):
    """Length of one shot made on its own: its words at an easy pace, never under the model's 4 seconds."""
    words = sum(len(say.plain(ad.lines()[i]["text"])) for i, _ in c["shots"][shot - 1].get("say", []))
    return max(4, min(30, round(words / 2.2 + 1.5)))


def references(ad, c, only_shot=None):
    """(picture files, voice owners) in the order the prompt numbers them."""
    keys = [ad.picture(PEOPLE, w) for w in ad.clip_people(c)] + [ad.picture(VIEWS, v) for v in c.get("views", [])] + \
           [ad.picture(THINGS, t) for t in ad.clip_things(c)]
    most = read(ROOT / "config" / "settings.json")["video"][ad.state["model"] or "seedance"]["most_pictures"]
    if len(keys) > most:
        raise Stop(f"clip {c['id']} uses {len(keys)} pictures; {most} is the most for this video model")
    part = c if only_shot is None else {**c, "shots": [c["shots"][only_shot - 1]]}
    return [ad.picture_file(k) for k in keys], ad.clip_speakers(part)
