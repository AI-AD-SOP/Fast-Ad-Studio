"""How the studio gets better with every ad. What the person wants changed is saved in short, neutral words (never as a quote), every
fix is remembered by itself, and an ad can't be cleaned up before its lessons are written. A lesson that comes up again is counted and shown first when the next ad starts.
    memory/lessons.md     for every ad; shared on GitHub by the maintainer, so neutral words and no names
    memory/my-style.md    this editor's own wishes; never leaves this computer
    ads/<ad>/lessons.md   only for that ad; never leaves this computer"""
import difflib
import re
import time

from . import ROOT, Stop, swap

MEMORY = ROOT / "memory"
AGAIN = re.compile(r" \(came up (\d+) times\)$")


def now():
    return time.strftime("%Y-%m-%d %H:%M")


# ---- what the person wants changed
def feedback(ad, text):
    if not 2 <= len(text.split()) <= 40:
        raise Stop("Save only the important point, in your own neutral words: what must change, and where. Never copy the person's message")
    n = f"F{len(ad.state['feedback']) + 1}"
    ad.state["feedback"].append({"id": n, "text": text, "at": now(), "answer": None})
    ad.save()
    return n


def answer(ad, fid, how):
    for f in ad.state["feedback"]:
        if f["id"] == fid:
            if len(how.split()) < 3:
                raise Stop("Say in a few words what was done about it")
            f["answer"] = how
            return ad.save()
    raise Stop(f"There is no feedback {fid}")


def open_feedback(ad):
    return [f for f in ad.state["feedback"] if not f["answer"]]


# ---- what went wrong in this ad, remembered without anybody writing it down
def fixes(ad):
    return [f"clip {cid}: {v['why']}" for cid, x in sorted(ad.state["clips"].items()) for n, v in sorted(x["versions"].items(), key=lambda i: int(i[0]))
            if int(n) > 1] + ad.state["fixed_before"]


# ---- lessons
def bullets(text):
    """[(start, end, words)] of every lesson in a file; a lesson can run over several lines."""
    return [(m.start(), m.end(), re.sub(r"\s+", " ", m.group()[2:]).strip()) for m in re.finditer(r"^- .*(?:\n  +\S.*)*", text, re.M)]


def repeated():
    out = []
    for f in (MEMORY / "lessons.md", MEMORY / "my-style.md"):
        if f.is_file():
            out += [(int(m.group(1)), w) for _, _, w in bullets(f.read_text(encoding="utf-8")) if (m := AGAIN.search(w))]
    return [w for _, w in sorted(out, reverse=True)]


def lesson(ad, text, part):
    """Save one lesson. The same lesson again is counted, not written twice. Returns what happened, in words."""
    import guard
    text = re.sub(r"\s+", " ", text).strip()
    if not 5 <= len(text.split()) <= 70:
        raise Stop("A lesson is one or two sentences: what goes wrong and what works")
    f = {"this ad": ad.dir / "lessons.md", "my style": MEMORY / "my-style.md"}.get(part.lower(), MEMORY / "lessons.md")
    shared = f == MEMORY / "lessons.md"
    if shared and guard.look("lesson", text, *guard.private_words()):
        raise Stop("This lesson has a name, address or key in it. Write it in neutral words.")
    old = f.read_text(encoding="utf-8") if f.is_file() else {"my style": "# This editor's own wishes\n", "this ad": f"# Lessons for {ad.name} only\n"}[part.lower()]
    plain = lambda x: re.findall(r"\w+", AGAIN.sub("", x).lower())
    said = "saved"
    for a, b, w in bullets(old):
        if difflib.SequenceMatcher(None, plain(w), plain(text), False).ratio() > 0.8:
            times = int(m.group(1)) + 1 if (m := AGAIN.search(w)) else 2
            new = old[:a] + "- " + AGAIN.sub("", w) + f" (came up {times} times)" + old[b:]
            said = f"known already, now counted {times} times: {AGAIN.sub('', w)}"
            break
    else:
        if shared:
            heads = [h.group(1) for h in re.finditer(r"^## (.+)$", old, re.M)]
            if part not in heads:
                raise Stop(f"The parts are: {', '.join(heads)}, my style, this ad")
            at = old.index(f"## {part}\n") + 3
            end = old.find("\n## ", at)
            end = len(old) if end < 0 else end
            new = old[:end].rstrip("\n") + f"\n- {text}\n" + old[end:]
        else:
            new = old.rstrip("\n") + f"\n- {text}\n"
    tmp = f.with_name(f.name + ".tmp")
    tmp.write_text(new, encoding="utf-8", newline="\n")
    swap(tmp, f)
    ad.state["lessons"].append(text)
    ad.save()
    return said


# ---- closing an ad
def close(ad, nothing=""):
    left = open_feedback(ad)
    if left:
        raise Stop("Not answered yet:\n  " + "\n  ".join(f"{f['id']}: {f['text']}" for f in left))
    if (fixes(ad) or ad.state["feedback"]) and not ad.state["lessons"] and len(nothing.split()) < 5:
        raise Stop("This ad needed fixes or got feedback, but no lesson was saved. Save the lessons, or say with --nothing-new why there is none.")
    ad.state["learned"] = {"at": now(), "mark": mark(ad), "nothing_new": nothing}
    ad.save()


def mark(ad):
    return [len(fixes(ad)), len(ad.state["feedback"])]


def closed(ad):
    return (ad.state["learned"] or {}).get("mark") == mark(ad)
