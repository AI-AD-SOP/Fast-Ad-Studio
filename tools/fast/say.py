"""How a scripted line is written for the voice: hard words respelled, numbers as words. The script itself never changes."""
import re

from . import ROOT, read

ONES = ("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
        "seventeen eighteen nineteen").split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()


def number(n):
    n = int(n)
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10] + ("-" + ONES[n % 10] if n % 10 else "")
    if n < 1000:
        return ONES[n // 100] + " hundred" + (" " + number(n % 100) if n % 100 else "")
    if n < 1_000_000:
        return number(n // 1000) + " thousand" + (" " + number(n % 1000) if n % 1000 else "")
    return " ".join(ONES[int(c)] for c in str(n))


def reading(n):
    """Blood pressure and lab values: 128 -> one twenty-eight."""
    n = int(n)
    if 100 <= n < 1000 and n % 100:
        return ONES[n // 100] + " " + ("oh-" + ONES[n % 100] if n % 100 < 10 else number(n % 100))
    return number(n)


def year(n):
    n = int(n)
    if 2000 <= n < 2010:
        return number(n)
    hi, lo = divmod(n, 100)
    return number(hi) + (" hundred" if not lo else " oh-" + ONES[lo] if lo < 10 else " " + number(lo))


NUMBERS = [
    (r"(?<=\d),(?=\d{3}\b)", lambda m: ""),               # 1,200 -> 1200 before anything else reads it
    (r"\$(\d+)\.(\d\d)\b", lambda m: f"{number(m[1])} dollars and {number(m[2])} cents" if int(m[2]) else f"{number(m[1])} dollars"),
    (r"\$(\d+)\b", lambda m: f"{number(m[1])} dollars"),
    (r"\b(\d+)\s?mg\b", lambda m: f"{number(m[1])} milligrams"),
    (r"\b(\d+)\s?%", lambda m: f"{number(m[1])} percent"),
    (r"\b(\d{2,3})/(\d{2,3})\b", lambda m: f"{reading(m[1])} over {reading(m[2])}"),
    (r"\b(\d{3}) to (\d{3})\b", lambda m: f"{reading(m[1])} to {reading(m[2])}"),
    (r"\b(\d+)-(?=[a-z])", lambda m: number(m[1]) + "-"),
    (r"\b(1[89]\d\d|20\d\d)\b", lambda m: year(m[1])),
    (r"(?<![\w.])(\d{1,6})(?![\w.,]?\d)", lambda m: number(m[1])),
]


def terms():
    out = []
    for t in read(ROOT / "knowledge" / "pronunciation.json")["terms"]:
        if t.get("apply") == "only_if_wrong":
            continue
        for name in [t["term"], *t.get("aliases", [])]:
            out.append((name, (t.get("alias_prompts") or {}).get(name, t["prompt"]), 0 if t.get("case_sensitive") else re.I))
    return sorted(out, key=lambda x: -len(x[0]))


def spoken(text):
    """The line as the voice should read it. Finished pieces are parked, so nothing is replaced twice."""
    parked = []

    def park(say, m):
        if say.endswith(".") and m.string[m.end():m.end() + 1] == ".":
            say = say[:-1]
        parked.append(say)
        return chr(0xE000 + len(parked) - 1)
    for name, say, flags in terms():
        text = re.sub(rf"(?<![\w-]){re.escape(name)}(?![\w-])", lambda m, s=say: park(s, m), text, flags=flags)
    for rx, fn in NUMBERS:
        text = re.sub(rx, (lambda m, f=fn: f(m) and park(f(m), m)), text)
    return re.sub("[\ue000-\uf8ff]", lambda m: parked[ord(m[0]) - 0xE000], text)


def plain(text):
    """Words for comparing what was heard with the script: lower case, numbers as words, no punctuation."""
    for rx, fn in NUMBERS:
        text = re.sub(rx, fn, text)
    return re.sub(r"[^a-z' ]", " ", text.lower().replace("’", "'").replace("-", " ")).split()


def hard_words(text):
    return [name for name, _, flags in terms() if re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", text, flags)]
