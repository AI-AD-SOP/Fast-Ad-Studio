"""The privacy check has to catch planted keys, names and addresses. All of them are made up here, in pieces."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import guard  # noqa: E402

BAD = {
    "a key": "key: s" + "k-" + "a1B2" * 8,
    "a GitHub token": "gh" + "p_" + "a1B2" * 9,
    "a named key": "REVANA_API_" + "KEY=" + "abcd1234" * 4,
    "a header": "Authorization: Bear" + "er " + "abcd1234" * 4,
    "an address": "write to some.body@" + "gmail.com",
    "a phone": "call +1 (555) " + "867-5309",
    "a Windows folder": "C:\\Us" + "ers\\somebody\\Downloads",
    "a Mac folder": "/Us" + "ers/somebody/ads",
    "a private word": "made by Zebulon Quux",
    "this computer's key": "xx plainlookingsecret99 xx",
}


class Guard(unittest.TestCase):
    def test_catches_and_never_repeats(self):
        for name, text in BAD.items():
            bad = guard.look("f", "fine\n" + text, {"Zebulon Quux"}, {"plainlookingsecret99"})
            self.assertTrue(bad, name)
            self.assertIn("line 2", bad[0])
            self.assertNotIn(text[-8:], " ".join(bad))

    def test_normal_text_is_fine(self):
        ok = "Co-Authored-By: Claude <noreply@anthropic.com>\nC:\\AI-Ads\nadd REVANA_API_KEY yourself\n1080x1920 0.012 2026-12-30\nload_key(token)"
        self.assertEqual(guard.look("f", ok, {"Zebulon"}, set()), [])

    def test_files(self):
        for path in (".env", "ads/x/ad.json", "ads/x/script.txt", "knowledge/face.png", "private-words.txt", "tools/x.exe", "notes.txt",
                     ".claude/settings.local.json", ".claude/skills/earshot/voice.wav", ".claude/skills/x/notes.txt", ".claude/agents/run.py"):
            self.assertTrue(guard.one_file(path, b"x", set(), set()), path)
        self.assertTrue(guard.one_file(next(iter(guard.PICTURES)), b"another picture", set(), set()))
        for path in ("tools/fast/plan.py", ".mcp.json", ".claude/agents/qc-reviewer.md", ".claude/skills/earshot/LICENSE", ".claude/skills/seedance-2-5/reference/techniques.md"):
            self.assertEqual(guard.one_file(path, b"x = 1", set(), set()), [], path)

    def test_real_commits_are_blocked(self):
        """In a throwaway project: the hooks stop a key, a real name and an old version that had an address in it."""
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            tmp = Path(tmp)
            (tmp / "tools").mkdir()
            (tmp / "tools" / "guard.py").write_bytes((ROOT / "tools" / "guard.py").read_bytes())
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}

            def git(*a):
                return subprocess.run(["git", *a], cwd=tmp, capture_output=True, text=True, env=env)

            def check(mode, given=""):
                return subprocess.run([sys.executable, "tools/guard.py", mode], cwd=tmp, capture_output=True, text=True, input=given, env=env)
            git("init", "-q", "-b", "main")
            git("config", "commit.gpgsign", "false")
            git("config", "core.hooksPath", "none")
            git("config", "user.name", "Some Body")
            git("config", "user.email", "x@example.com")
            git("add", "-A")
            self.assertIn("real name", check("staged").stderr)
            git("config", "user.name", guard.NAME)
            git("config", "user.email", guard.EMAIL)
            self.assertEqual(check("staged").returncode, 0, check("staged").stderr)
            git("commit", "-qm", "one")
            self.assertEqual(check("all").returncode, 0)
            (tmp / "README.md").write_text(BAD["an address"], encoding="utf-8")
            git("add", "-A")
            self.assertEqual(check("staged").returncode, 1)
            git("commit", "-qm", "two")
            (tmp / "README.md").write_text("clean now", encoding="utf-8")
            git("commit", "-qam", "three")
            head = git("rev-parse", "HEAD").stdout.strip()
            old = check("push", f"refs/heads/main {head} refs/heads/main {'0' * 40}\n")
            self.assertEqual(old.returncode, 1)                 # the newest version is clean, but the old one would go along
            self.assertIn("email address", old.stderr)

    def test_private_words_come_from_this_computer(self):
        with mock.patch.object(guard.getpass, "getuser", lambda: "zebulonq"):
            self.assertIn("zebulonq", guard.private_words()[0])


if __name__ == "__main__":
    unittest.main()
