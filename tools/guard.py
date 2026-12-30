"""Keeps keys and personal information out of this project on GitHub.

    guard.py staged     what is about to be saved (runs by itself before every commit)
    guard.py push       everything about to be uploaded, old versions too (runs by itself before every push)
    guard.py all        every file and every old version (GitHub runs this after every upload)

It looks for keys, email addresses, phone numbers, home folders, this computer's own names, the words in private-words.txt (that file
never leaves this computer), files that don't belong here, and commits that carry a real person's name. It prints where, never what.
"""
import getpass
import hashlib
import os
import platform
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NAME, EMAIL = "Fast Ad Studio", "studio@fast-ad-studio.local"
FILES = re.compile(r"(README|CLAUDE|EDITOR_SOP|GUIDE_[A-Z0-9_]+)\.md|studio\.(cmd|sh)|requirements\.txt|\.gitignore|\.gitattributes|"
                   r"tools/[\w/]+\.(py|sh)|tests/\w+\.py|config/[\w-]+\.json|knowledge/[\w/-]+\.(md|json)|memory/lessons\.md|ads/README\.md|"
                   r"\.mcp\.json|\.claude/agents/[\w-]+\.md|\.claude/skills/README\.md|\.claude/skills/[\w-]+/(SKILL\.md|LICENSE|reference/[\w-]+\.md)|"
                   r"\.claude/settings\.json|\.githooks/(pre-commit|pre-push)|\.github/workflows/[\w-]+\.yml")
PICTURES = {"knowledge/product/everwell_black_bag_front.webp": "7d56f68e5f7216c93d7312b3eaf2865a0f9078d8166f16715a49ebdcf89584b6"}
KEYS = re.compile(r"sk-[A-Za-z0-9_-]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_\w{20,}|AKIA[0-9A-Z]{16}|AIza[\w-]{30,}|xox[abprs]-[\w-]{10,}|"
                  r"-----BEGIN [A-Z ]*PRIVATE KEY|eyJ[\w-]{20,}\.eyJ[\w-]{20,}|Bearer +[A-Za-z0-9._-]{20,}|"
                  r"(?i:api[_-]?key|secret|token|password|passwd)[\"']?\s*[:=]\s*[\"']?(?=[A-Za-z0-9._/+-]*\d)[A-Za-z0-9._/+-]{16,}")
MAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)*\.[A-Za-z]{2,}")
MAIL_OK = re.compile(r"(?i)(noreply@anthropic\.com|studio@fast-ad-studio\.local|[\w.+-]+@example\.(com|org))")
PHONE = re.compile(r"(?<![\w.-])\+?\d{0,2}[ .-]?\(?\d{3}\)?[ .-]\d{3}[ .-]\d{4}(?![\w.-])")
HOME = re.compile(r"(?i)(?:[a-z]:[\\/]+users|/users|/home)[\\/]+(?!<|you\b|name\b|runner\b|\[)[\w.-]+")


def git(*a, text=True):
    r = subprocess.run(["git", *a], cwd=ROOT, capture_output=True)
    if r.returncode:
        raise SystemExit("guard: git " + a[0] + " failed, so nothing was let through: " + r.stderr.decode(errors="replace")[:200])
    return r.stdout.decode("utf-8", errors="replace") if text else r.stdout


def private_words():
    """Names that only this computer knows. They are read each time and never written into the project."""
    words, secrets = {getpass.getuser(), platform.node(), Path.home().name}, set()
    for key in ("user.name", "user.email"):
        got = subprocess.run(["git", "config", "--global", key], capture_output=True, text=True, cwd=ROOT).stdout.strip()
        words |= {got, got.split("@")[0]} if got else set()
    extra = ROOT / "private-words.txt"
    if extra.is_file():
        words |= {w.strip() for w in extra.read_text(encoding="utf-8").splitlines() if w.strip() and not w.startswith("#")}
    env = ROOT / ".env"
    if env.is_file():
        secrets = {line.split("=", 1)[1].strip().strip("\"'") for line in env.read_text(encoding="utf-8").splitlines() if "=" in line}
    common = {"laptop", "desktop", "computer", "macbook", "home", "work", "runner", "root", "user", "admin", "owner", "localhost", "fast ad studio", "ai ad studio", "studio"}
    return ({w for w in words if len(w) >= 3 and w.lower() not in common}, {s for s in secrets if len(s) >= 12})


def look(where, data, words, secrets):
    """What is wrong with one file or message. Never repeats the found text."""
    text, bad = data.decode("utf-8", errors="replace") if isinstance(data, bytes) else data, []
    for n, line in enumerate(text.splitlines(), 1):
        at = f"{where}, line {n}: "
        if KEYS.search(line) or any(s in line for s in secrets):
            bad.append(at + "looks like a key or password")
        if any(not MAIL_OK.fullmatch(m) for m in MAIL.findall(line)):
            bad.append(at + "an email address")
        if PHONE.search(line):
            bad.append(at + "looks like a phone number")
        if HOME.search(line):
            bad.append(at + "a home folder with somebody's name")
        if any(re.search(rf"(?<![A-Za-z0-9]){re.escape(w)}(?![A-Za-z0-9])", line, re.I) for w in words):
            bad.append(at + "a private name or word")
    return bad


def one_file(path, data, words, secrets):
    if path in PICTURES:
        ok = hashlib.sha256(data).hexdigest() == PICTURES[path]
        return [] if ok else [f"{path}: this picture is not the approved product photo"]
    if not FILES.fullmatch(path):
        return [f"{path}: this kind of file does not belong in the project on GitHub"]
    if len(data) > 400_000 or b"\0" in data:
        return [f"{path}: not a normal text file"]
    return look(path, data, words, secrets) + look("the name of " + path, path, words, secrets)


def commits(revs):
    """Every version of every file in these commits, their messages and their authors."""
    words, secrets = private_words()
    bad, seen = [], set()
    for c in git("rev-list", *revs).split():
        who, message = git("show", "-s", "--format=%an <%ae>|%cn <%ce>", c).strip(), git("show", "-s", "--format=%B", c)
        if who != f"{NAME} <{EMAIL}>|{NAME} <{EMAIL}>":
            bad.append(f"commit {c[:8]}: made under another name than {NAME!r}")
        bad += look(f"the message of commit {c[:8]}", message, words, secrets)
        for row in git("ls-tree", "-r", "-z", c).split("\0"):
            if row:
                (mode, kind, blob), path = row.split("\t")[0].split(), row.split("\t", 1)[1]
                if (blob, path) not in seen:
                    seen.add((blob, path))
                    if kind != "blob" or mode == "120000":
                        bad.append(f"{path}: links are not allowed")
                    else:
                        bad += [f"{b} (commit {c[:8]})" for b in one_file(path, git("cat-file", "blob", blob, text=False), words, secrets)]
    return bad


def staged():
    words, secrets = private_words()
    bad = []
    who = git("config", "user.name").strip(), git("config", "user.email").strip()
    env = [os.environ.get(k) for k in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL")]
    if who != (NAME, EMAIL) or any(e and e not in (NAME, EMAIL) for e in env):
        bad.append(f'the commit would carry a real name. Run: git config user.name "{NAME}" and: git config user.email {EMAIL}')
    for path in git("diff", "--cached", "--name-only", "--diff-filter=d", "-z").split("\0"):
        if path:
            bad += one_file(path, git("show", ":" + path, text=False), words, secrets)
    return bad


def main(argv):
    mode = argv[0] if argv else "all"
    if mode == "staged":
        bad = staged()
    elif mode == "push":
        news = [line.split() for line in sys.stdin.read().splitlines() if line.strip()]
        revs = [n[1] for n in news if set(n[1]) != {"0"}]
        bad = commits(revs) if revs else []                  # the whole history each time: slower, but nothing old slips through
        for n in news:
            bad += look("the name of the branch", n[0] + " " + n[2], *private_words())
    elif mode == "all":
        bad = commits(["--all"])
    else:
        raise SystemExit(__doc__)
    if bad:
        print("STOPPED: this must not go to GitHub.\n  " + "\n  ".join(bad[:60]), file=sys.stderr)
        print("Remove it, then try again. Never skip this check.", file=sys.stderr)
        return 1
    print("Privacy check passed: no keys, no personal information.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
