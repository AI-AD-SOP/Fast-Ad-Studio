"""Everything that protects money, the script and the voices. No internet, no credits: python -m unittest discover -s tests"""
import copy
import os
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fake import FakeRevana, ff  # noqa: E402
from fast import ROOT, Stop, check, claims, cli, extras, finish, fix, jobs, learn, listen, make, media, plan, read, revana, say, write  # noqa: E402


class Case(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        for p in (mock.patch.object(plan, "ADS", self.tmp), mock.patch("builtins.print")):
            p.start()
            self.addCleanup(p.stop)
        d = self.tmp / "demo"
        d.mkdir()
        self.plan = read(ROOT / "config" / "example-ad.json")
        write(d / "ad.json", self.plan)
        (d / "script.txt").write_text("ANNA: You’re home early.\nDAN: We need to talk.\n\nANNA: That was a year ago. Look at us now.", encoding="utf-8")
        self.api = FakeRevana()

    def ad(self, change=None):
        if change:
            p = copy.deepcopy(self.plan)
            change(p)
            write(self.tmp / "demo" / "ad.json", p)
        return plan.Ad("demo")

    def cast(self, ad=None):
        ad = ad or self.ad()
        make.choose_model(ad, "seedance")
        make.voices(ad, self.api)
        make.choose_voice(ad, "ANNA", "Bella")
        make.choose_voice(ad, "DAN", "Brian")
        make.pictures(ad, self.api)
        make.lock_cast(ad)
        return ad

    def errors(self, change):
        return " | ".join(plan.problems(self.ad(change))[0])


class Plan(Case):
    def test_example_is_good(self):
        self.assertEqual(plan.problems(self.ad())[0], [])

    def test_script_is_protected(self):
        self.assertIn("word for word", self.errors(lambda p: p["script"][1].update(text="We have to talk.")))
        self.assertIn("never said", self.errors(lambda p: p["clips"][0]["shots"][1].update(say=[])))
        self.assertIn("wrong order", self.errors(lambda p: p["clips"].reverse()))
        self.assertIn("out of order", self.errors(lambda p: p["script"].reverse()))

    def test_things_seen_twice_need_a_picture(self):
        def twice(p):
            for c in p["clips"]:
                c["things"].append("red mug")
        self.assertIn("red mug", self.errors(twice))

    def test_other_mistakes(self):
        def fast(p):
            p["clips"][0]["shots"][1]["say"] = [["L2", "low"], ["L3", "warm"]]
            p["clips"] = [{**p["clips"][0], "seconds": 4, "people": ["ANNA", "DAN", "ANNA LATER"]}]
        self.assertIn("too fast", self.errors(fast))
        self.assertIn("from 4 to 30", self.errors(lambda p: p["clips"][0].update(seconds=31)))
        self.assertIn("not in the clip's people", self.errors(lambda p: p["clips"][0].update(people=["ANNA"])))
        self.assertIn("no place picture", self.errors(lambda p: p["clips"][0].update(views=[])))

    def test_file_outside_the_project_is_refused(self):
        with self.assertRaises(Stop):
            plan.find(self.ad(), "../../../../somewhere.png")

    def test_prompt_numbers_match_the_files(self):
        ad = self.cast()
        c = ad.clip("01")
        text, (pics, voices) = plan.prompt(ad, c), plan.references(ad, c)
        self.assertEqual([p.stem.split("-v")[0] for p in pics], ["person_anna", "person_dan", "place_kitchen-night_stove-side",
                                                                 "place_kitchen-night_door-side", "thing_reading-glasses"])
        self.assertEqual(voices, ["ANNA", "DAN"])
        for piece in ("Image 1 is ANNA", "Image 5 is the reading glasses", "Audio 2 is DAN'S VOICE", 'ANNA (warm): "You\'re home early."',
                      "exactly 3 shots", "never the plain studio backdrop"):
            self.assertIn(piece, text)
        self.assertIn('ANNA (warm, sure): "That was', plan.prompt(ad, ad.clip("02")))      # the older look keeps ANNA's voice


class Words(unittest.TestCase):
    def test_spoken(self):
        self.assertEqual(say.spoken("1,200 mg for $49.99"), "one thousand two hundred milligrams for forty-nine dollars and ninety-nine cents")
        self.assertEqual(say.spoken("It was 128/84 in 2019."), "It was one twenty-eight over eighty-four in twenty nineteen.")
        self.assertIn("ess-alley-sis-teen", say.spoken("S-allylcysteine"))

    def test_differences_are_found(self):
        heard = [[0, .3, "We", .9], [.3, .5, "need", .9], [.5, .6, "a", .9], [.6, .9, "talk.", .9]]
        d, t = listen.compare([("L2", "We need to talk.")], heard)
        self.assertEqual((d[0]["script"], d[0]["heard"], t["L2"]), ("to", "a", (0, .9)))
        self.assertEqual(listen.compare([("a", "90 days")], [[0, 1, "ninety", 1], [1, 2, "days", 1]])[0], [])


class Frozen(unittest.TestCase):
    def test_a_frozen_program_is_stopped(self):
        with mock.patch.object(media, "LIMIT", 1), self.assertRaisesRegex(Stop, "froze"):
            media.run([sys.executable, "-c", "import time; time.sleep(30)"])


class VoicesFirst(Case):
    def test_no_clip_without_a_locked_voice(self):
        ad = self.ad()
        with self.assertRaisesRegex(Stop, "suggest a video model"):       # nothing at all is paid for before that answer
            make.pictures(ad, self.api)
        self.assertEqual(self.api.creates, [])
        make.choose_model(ad, "seedance")
        make.pictures(ad, self.api)
        n = len(self.api.creates)
        with self.assertRaisesRegex(Stop, "ANNA has no chosen voice"):
            make.clips(ad, self.api)
        make.voices(ad, self.api)
        make.choose_voice(ad, "ANNA", "Bella")
        with self.assertRaisesRegex(Stop, "DAN has no chosen voice"):
            make.clips(ad, self.api)
        make.choose_voice(ad, "DAN", "Jeff")
        with self.assertRaisesRegex(Stop, "not approved"):
            make.clips(ad, self.api)
        self.assertFalse([b for _, b in self.api.creates[n:] if b["model"] == "seedance-2.5"])

    def test_a_changed_voice_file_or_choice_needs_a_new_yes(self):
        ad = self.cast()
        make.choose_voice(ad, "DAN", "Jeff")
        with mock.patch.object(plan, "sha", lambda p, real=plan.sha: real(p)):
            f = ad.dir / ad.state["voices"]["DAN"]["file"]
            f.write_bytes(f.read_bytes() + b"x")
        with self.assertRaisesRegex(Stop, "voice file changed"):
            make.clips(ad, self.api)
        ad.state["voices"]["DAN"]["sha"] = plan.sha(f)
        with self.assertRaisesRegex(Stop, "not approved"):
            make.clips(ad, self.api)

    def test_every_clip_gets_the_locked_voices(self):
        ad = self.cast()
        make.clips(ad, self.api)
        name = {f"https://api.revana.si/v1/uploads/{n}": Path(p).name for n, (p, _) in enumerate(self.api.uploads, 1)}
        sent = [[name[u] for u in b["input"]["audio_urls"]] for _, b in self.api.creates if b["model"] == "seedance-2.5"]
        self.assertEqual(sorted(sent), [["anna-LOCKED.wav"], ["anna-LOCKED.wav", "dan-LOCKED.wav"]])     # clip 02 is ANNA LATER
        self.assertLess(media.probe(ad.dir / "voices" / "anna-LOCKED.wav")["seconds"], 15.01)

    def test_a_wrong_voice_is_flagged(self):
        ad = self.cast()
        found = [{"clip": "01", "version": 1, "lines": {"L1": [0, 2], "L2": [2, 4]}, "look_at": []}]
        ad.state["clips"]["01"] = {"versions": {"1": {"file": "x.mp4", "sha": ""}}, "current": 1}
        with mock.patch.object(listen, "voices_ready", lambda: True), \
             mock.patch.object(listen, "who_speaks", lambda v, p: [{"ANNA": .8, "DAN": .3}, {"ANNA": .6, "DAN": .4}]):
            check.voices(ad, found)
        self.assertEqual(len(found[0]["look_at"]), 1)
        self.assertIn("L2 sounds more like ANNA", found[0]["look_at"][0])


class Claims(Case):
    CLAIM = [{"id": "C1", "line": "L3", "about": "a year of progress"}]

    def confirm(self, answer=lambda text: text.split()[1]):
        with mock.patch.object(sys, "stdin", mock.Mock(isatty=lambda: True)):
            claims.clear_all(plan.Ad("demo"), ask=answer)

    def test_no_clip_before_the_person_confirms(self):
        self.ad(lambda p: p.update(claims=self.CLAIM))
        self.cast(plan.Ad("demo"))
        with self.assertRaisesRegex(Stop, "claims are not confirmed"):
            make.clips(plan.Ad("demo"), self.api)
        with mock.patch.object(sys, "stdin", mock.Mock(isatty=lambda: False)), self.assertRaisesRegex(Stop, "themselves"):
            claims.clear_all(plan.Ad("demo"), ask=lambda t: t.split()[1])
        with self.assertRaisesRegex(Stop, "didn't match"):
            self.confirm(lambda t: "yes")
        self.confirm()
        self.assertEqual(plan.not_ready(plan.Ad("demo")), [])
        note = (self.tmp / "demo" / "claims-confirmation.md").read_text(encoding="utf-8")
        self.assertIn("That was a year ago. Look at us now.", note)
        (self.tmp / "demo" / "script.txt").write_text("ANNA: You're home early. DAN: We need to talk. ANNA: That was a year ago. Look at us now. The end.", encoding="utf-8")
        self.assertIn("not confirmed", plan.not_ready(plan.Ad("demo"))[0])       # a changed script needs a new yes

    def test_a_change_while_the_window_waits_confirms_nothing(self):
        self.ad(lambda p: p.update(claims=self.CLAIM))

        def slow(text):
            self.ad(lambda p: p.update(claims=[{**self.CLAIM[0], "about": "something else"}]))
            return text.split()[1]
        with self.assertRaisesRegex(Stop, "changed while"):
            self.confirm(slow)
        self.assertIsNone(plan.Ad("demo").state["claims"])

    def test_the_list_itself(self):
        self.assertIn("claims is missing", self.errors(lambda p: p.pop("claims")))
        self.assertIn("nothing can clear it", self.errors(lambda p: p.update(claims=[{**self.CLAIM[0], "prohibited": True}])))
        self.assertIn("id of its script line", self.errors(lambda p: p.update(claims=[{"id": "C1", "line": "L9", "about": "x"}])))
        (self.tmp / "demo" / "script.txt").write_text("You're home early. It lowers blood pressure. That was a year ago. Look at us now.", encoding="utf-8")
        ad = self.ad(lambda p: p["script"][1].update(text="It lowers blood pressure."))
        self.assertIn("line L2 sounds like a health claim", " ".join(plan.problems(ad)[1]))


class Model(Case):
    def test_the_person_picks_the_model_first(self):
        ad = self.cast()
        ad.state["model"] = None
        with self.assertRaisesRegex(Stop, "model is not agreed"):
            make.clips(ad, self.api)
        make.choose_model(ad, "muse")
        make.clips(ad, self.api)
        sent = [b for _, b in self.api.creates if b["model"] == "muse-video-2.0"]
        self.assertEqual([b["input"]["resolution"] for b in sent], ["720p", "720p"])
        fix.edit(ad, "01", 1.0, 2.0, "make the mug red", [], self.api)
        last = self.api.creates[-1][1]
        self.assertEqual((last["model"], last["task"], "aspect_ratio" in last["input"]), ("muse-video-2.0", "video_edit", False))
        with self.assertRaisesRegex(Stop, "already has clips"):
            make.choose_model(ad, "seedance")
        with mock.patch.object(ad, "clip_things", lambda c: ["reading glasses"] * 9), self.assertRaisesRegex(Stop, "10 is the most"):
            plan.references(ad, ad.clip("01"))


class Money(Case):
    def test_all_clips_at_once_and_nothing_twice(self):
        ad = self.cast()
        make.clips(ad, self.api)
        n = len(self.api.creates)
        make.clips(ad, self.api)
        make.pictures(ad, self.api)
        self.assertEqual(len(self.api.creates), n)
        self.assertAlmostEqual(ad.spent(), sum(self.api.price(b) for _, b in self.api.creates), 2)

    def test_limit_and_balance_stop_before_sending(self):
        ad = self.cast()
        n = len(self.api.creates)
        with mock.patch.object(jobs, "settings", lambda: {**read(ROOT / "config" / "settings.json"), "limit_usd_per_ad": 1}):
            with self.assertRaisesRegex(Stop, "over its"):
                make.clips(ad, self.api)
        self.api.money = 0.5
        with self.assertRaisesRegex(Stop, "account has"):
            make.clips(ad, self.api)
        self.assertEqual(len(self.api.creates), n)

    def test_a_lost_connection_never_pays_twice(self):
        ad = self.cast()
        self.api.lose_answer = 1
        with self.assertRaisesRegex(Stop, "1 ready, 1 not"):
            make.clips(ad, self.api)
        ad = self.ad()                                       # a new chat, everything read from disk
        with self.assertRaisesRegex(Stop, "resume"):
            make.clips(ad, self.api)
        made = len(self.api.jobs)
        make.resume(ad, self.api)
        self.assertEqual(len(self.api.jobs), made)
        self.assertEqual(sorted(ad.state["clips"]), ["01", "02"])

    def test_a_crash_after_the_download_loses_nothing(self):
        ad = self.cast()
        with mock.patch.object(make, "placed", side_effect=OSError("disk")), self.assertRaises(Stop):
            make.clips(ad, self.api)
        made, ad = len(self.api.jobs), self.ad()
        self.assertEqual(ad.state["clips"], {})
        make.resume(ad, self.api)
        self.assertEqual((len(self.api.jobs), sorted(ad.state["clips"])), (made, ["01", "02"]))

    def test_a_failed_clip_costs_nothing_and_the_others_are_kept(self):
        ad = self.cast()
        self.api.fail = {"calm and proud"}
        with self.assertRaisesRegex(Stop, "1 ready, 1 not"):
            make.clips(ad, self.api)
        self.assertEqual(list(ad.state["clips"]), ["01"])
        self.api.fail = set()
        make.clips(ad, self.api)
        self.assertEqual(sorted(ad.state["clips"]), ["01", "02"])

    def test_price_check_sends_nothing(self):
        ad = self.cast()
        n = len(self.api.creates)
        make.clips(ad, self.api, dry=True)
        self.assertEqual((len(self.api.creates), ad.state["clips"]), (n, {}))


class Net(unittest.TestCase):
    def test_key_only_goes_to_revana(self):
        self.assertTrue(revana.trusted("https://api.revana.si/v1/x") and revana.trusted("https://a.r2.cloudflarestorage.com/x"))
        for bad in ("http://api.revana.si/x", "https://api.revana.si.evil.com/x", "https://evil.com/api.revana.si", "https://xr2.cloudflarestorage.com"):
            self.assertFalse(revana.trusted(bad), bad)

    def test_retry_uses_the_same_request_and_errors_hide_the_key(self):
        r, seen = revana.Revana("SECRETKEY123", sleep=lambda s: None), []
        answers = [OSError("x"), (503, b"{}", {"Retry-After": "1"}), (200, b'{"id": "g"}', {})]

        def once(*a):
            seen.append(a)
            x = answers.pop(0)
            if isinstance(x, Exception):
                raise x
            return x
        with mock.patch.object(r, "_once", once):
            self.assertEqual(r.create({"a": 1}, "k1"), "g")
        self.assertEqual({(a[3], json.dumps(a[2])) for a in seen}, {("k1", '{"a": 1}')})
        with mock.patch.object(r, "_once", lambda *a: (401, b'{"error":{"message":"bad SECRETKEY123","code":"x"}}', {})):
            with self.assertRaises(Stop) as e:
                r.balance()
        self.assertNotIn("SECRETKEY123", str(e.exception))
        with self.assertRaises(Stop):
            r.call("POST", "/v1/generations", {})


class Finishing(Case):
    def heard(self, lines):
        return lambda *a, **k: lines

    def ready(self):
        ad = self.cast()
        make.clips(ad, self.api)
        with mock.patch.object(listen, "words", self.heard([])), mock.patch.object(listen, "voices_ready", lambda: False):
            check.clips(ad)
        return ad

    def test_only_checked_clips_are_assembled(self):
        ad = self.ready()
        with self.assertRaisesRegex(Stop, "Not checked and passed yet: 01, 02"):
            finish.assemble(ad)
        with self.assertRaises(Stop):
            check.mark_passed(ad, "01", "ok")
        for c in ("01", "02"):
            check.mark_passed(ad, c, "faces, hands, glasses, room, words and voices all fine")
        tune = ad.dir / "inputs" / "tune.wav"                           # shorter than the ad, so it has to repeat
        tune.parent.mkdir(exist_ok=True)
        ff("-f", "lavfi", "-i", "sine=f=500:d=4", tune)
        with mock.patch.object(plan, "ROOT", self.tmp.resolve()):                  # the throwaway ad lives outside the project folder
            out = finish.assemble(ad, "inputs/tune.wav")
        quiet = media.sound(out, media.probe(out)["seconds"] - 3, media.probe(out)["seconds"] - 2)
        self.assertGreater(float(abs(quiet).max()), 0)
        want = sum(media.probe(ad.clip_file(c))["seconds"] for c in ("01", "02"))
        self.assertAlmostEqual(media.probe(out)["seconds"], want, delta=0.15)
        fix.trim(ad, "01", 0, 5)
        with self.assertRaisesRegex(Stop, "passed yet: 01"):
            finish.assemble(ad)

    def test_fixes_change_only_their_part(self):
        ad = self.ready()
        with mock.patch.object(listen, "words", self.heard([[0.5, 2.0, "talk.", .9]])):
            fix.new_shot(ad, "01", 2, "slower", 3.0, 6.0, self.api)
        shot = ad.state["jobs"][list(ad.state["jobs"])[-1]]["body"]["input"]
        self.assertIn("one single continuous shot", shot["prompt"])
        self.assertEqual(len(shot["audio_urls"]), 1)                    # only Dan speaks in that shot
        self.assertEqual(ad.state["clips"]["01"]["current"], 2)
        before = media.probe(ad.clip_file("01"))["seconds"]
        fix.edit(ad, "01", 1.0, 2.0, "make the mug red", ["reading glasses"], self.api)
        body = ad.state["jobs"][list(ad.state["jobs"])[-1]]["body"]
        self.assertEqual((body["task"], len(body["input"]["image_urls"])), ("video_edit", 1))
        self.assertAlmostEqual(media.probe(ad.clip_file("01"))["seconds"], before, delta=0.1)
        wav = ad.dir / "new.wav"
        ff("-f", "lavfi", "-i", "sine=f=900:d=1", wav)
        frames = lambda: media.run(["ffmpeg", "-v", "error", "-i", ad.clip_file("01"), "-map", "0:v", "-f", "md5", "-"])
        same = frames()
        fix.sound(ad, "01", wav, 1.0, 2.0)
        self.assertEqual(frames(), same)                                # a sound fix never touches the picture
        self.assertAlmostEqual(media.probe(ad.clip_file("01"))["seconds"], before, delta=0.1)
        self.assertEqual(ad.state["clips"]["01"]["current"], 4)
        fix.back(ad, "01", 1)
        self.assertEqual(ad.clip_file("01").name, "01-v1.mp4")
        with self.assertRaises(Stop):
            fix.back(ad, "01", 9)

    def test_captions_use_the_script_words(self):
        ad = self.ready()
        src = finish.final_file(ad)
        src.parent.mkdir()
        shutil.copyfile(ad.clip_file("01"), src)
        said = "You're home early We need to walk That was a year Look at us now".split()
        with mock.patch.object(listen, "words", self.heard([[i * .4, i * .4 + .3, w, .9] for i, w in enumerate(said)])), \
             mock.patch.object(jobs, "settings", lambda: read(ROOT / "config" / "settings.json")):
            out, guessed = finish.captions(ad)
        text = (src.parent / "captions.ass").read_text(encoding="utf-8")
        self.assertIn("We need to talk.", text)
        self.assertNotIn("walk", text)
        self.assertEqual(len(guessed), 1)
        self.assertIn("ago.", guessed[0])
        self.assertTrue(out.is_file())

    def test_cleaning_keeps_what_matters(self):
        ad = self.ready()
        fix.trim(ad, "01", 0, 5)
        mine = ad.dir / "my notes.txt"
        mine.write_text("x", encoding="utf-8")
        with self.assertRaisesRegex(Stop, "comes last"):
            finish.clean(ad, really=True)
        final = finish.final_file(ad)
        final.parent.mkdir()
        shutil.copyfile(ad.clip_file("01"), final)
        listed, _ = finish.clean(ad)
        with self.assertRaisesRegex(Stop, "what this ad taught"):
            finish.clean(ad, really=True)
        learn.close(ad, "only a trim at the start, nothing new")
        self.assertTrue((ad.dir / "clips/01-v1.mp4").is_file())
        finish.clean(ad, really=True)
        self.assertFalse(any(f.exists() for f in listed))
        for f in ("ad.json", "script.txt", "state.json", "my notes.txt", "clips/01-v2.mp4", "clips/02-v1.mp4", "voices/anna-LOCKED.wav", "final/demo.mp4"):
            self.assertTrue((ad.dir / f).is_file(), f)
        self.assertEqual(plan.not_ready(self.ad()), [])
        self.assertEqual(len(learn.fixes(self.ad())), 1)                 # what was fixed stays known


class Learning(Case):
    def setUp(self):
        super().setUp()
        mem = self.tmp / "memory"
        mem.mkdir()
        shutil.copyfile(ROOT / "memory" / "lessons.md", mem / "lessons.md")
        p = mock.patch.object(learn, "MEMORY", mem)
        p.start()
        self.addCleanup(p.stop)

    def test_feedback_has_to_be_answered_and_learned_from(self):
        ad = self.ad()
        words = "Clip 02: the jacket turns blue; it has to stay red."
        with self.assertRaisesRegex(Stop, "Never copy"):
            learn.feedback(ad, "so I was watching it and " * 10)
        self.assertEqual(learn.feedback(ad, words), "F1")
        ad = plan.Ad("demo")                                              # another chat, another day
        self.assertEqual(learn.open_feedback(ad)[0]["text"], words)
        with self.assertRaisesRegex(Stop, "Not answered yet"):
            learn.close(ad)
        learn.answer(ad, "F1", "picture edit from 12 to 14")
        with self.assertRaisesRegex(Stop, "no lesson was saved"):
            learn.close(ad)
        learn.lesson(ad, "A jacket changes colour after a cut: name its colour in every shot that shows it.", "Writing the shots")
        learn.close(ad)
        self.assertTrue(learn.closed(ad))
        learn.feedback(ad, "Clip 01 needs a slower start")
        self.assertFalse(learn.closed(ad))

    def test_lessons_go_to_the_right_place_and_repeats_are_counted(self):
        ad, f = self.ad(), learn.MEMORY / "lessons.md"
        before = len(learn.bullets(f.read_text(encoding="utf-8")))
        text = "A jacket changes colour after a cut: name its colour in every shot that shows it."
        self.assertEqual(learn.lesson(ad, text, "Fixing"), "saved")
        part = f.read_text(encoding="utf-8").split("## Fixing")[1].split("\n## ")[0]
        self.assertIn(text, part)
        self.assertIn("2 times", learn.lesson(ad, "The jacket changes colour after a cut: name its colour in every shot that shows it", "Fixing"))
        self.assertIn("3 times", learn.lesson(ad, text, "Fixing"))
        self.assertEqual(len(learn.bullets(f.read_text(encoding="utf-8"))), before + 1)
        self.assertIn("A jacket changes", learn.repeated()[0])
        learn.lesson(ad, "Wants faster cuts in the first five seconds of every ad.", "my style")
        self.assertTrue((learn.MEMORY / "my-style.md").is_file())
        self.assertNotIn("faster cuts in the first five", f.read_text(encoding="utf-8"))
        with self.assertRaisesRegex(Stop, "The parts are"):
            learn.lesson(ad, "Something quite different that belongs to no known part.", "Nonsense")
        with self.assertRaisesRegex(Stop, "neutral words"):
            learn.lesson(ad, "Ask somebody.real" + "@" + "mail-example.net about the colour of the jacket first.", "Fixing")

    def test_fixes_are_remembered_with_their_reason(self):
        ad = self.cast()
        make.clips(ad, self.api)
        make.clips(ad, self.api, only=["02"], again=True, note="the pouch was missing")
        self.assertEqual(learn.fixes(ad), ["clip 02: made again: the pouch was missing"])


class Extras(Case):
    def test_music_split_and_a_spoken_line(self):
        ad = self.cast()
        with self.assertRaisesRegex(Stop, "10 to 360"):
            extras.music(ad, "hope", "warm piano", 5, api=self.api)
        extras.music(ad, "Hope", "warm piano", 60, api=self.api)
        extras.music(ad, "Hope", "warm piano", 60, api=self.api)
        self.assertEqual(sorted(f.name for f in (ad.dir / "sound").iterdir()),
                         ["music-hope-v1-2.mp3", "music-hope-v1.mp3", "music-hope-v2-2.mp3", "music-hope-v2.mp3"])
        make.clips(ad, self.api)
        extras.split(ad, "01", api=self.api)
        self.assertTrue(self.api.creates[-1][1]["input"]["audio_url"].startswith("https://api.revana.si/"))
        self.assertTrue((ad.dir / "sound" / "split-01-v1-v1-2.mp3").is_file())
        with self.assertRaisesRegex(Stop, "not in line L2"):
            extras.speak(ad, "L2", "need to walk", api=self.api)
        with self.assertRaisesRegex(Stop, "not in line L2"):
            extras.speak(ad, "L2", "need to tal", api=self.api)
        out = extras.speak(ad, "L2", "need to talk", api=self.api)
        self.assertEqual(self.api.creates[-1][1]["input"]["voice"], make.voice_id("Brian"))
        self.assertTrue(out.is_file())
        kept = finish.leftovers(ad)
        self.assertIn(ad.dir / "sound" / "music-hope-v1.mp3", kept)
        ad.state["music"] = "sound/music-hope-v1.mp3"                    # the music in the ad is not a leftover
        self.assertNotIn(ad.dir / "sound" / "music-hope-v1.mp3", finish.leftovers(ad))

    def test_an_interrupted_piece_without_a_clip_can_be_finished(self):
        ad = self.cast()
        extras.music(ad, "Hope", "warm piano", api=self.api)
        job = list(ad.state["jobs"].values())[-1]
        job.update(status="running", placed=False)
        n = len(self.api.creates)
        make.resume(ad, self.api)
        self.assertEqual((job["placed"], len(self.api.creates)), (True, n))

    def test_a_frame_becomes_a_reference(self):
        ad = self.cast()
        make.clips(ad, self.api)
        f = extras.frame(ad, "01", 2.0, "Kitchen, stove side")
        self.assertEqual(f.relative_to(ad.dir).as_posix(), "inputs/frames/kitchen-stove-side.png")
        for second, name in ((99, "x"), (1, "Kitchen, stove side")):
            with self.assertRaises(Stop):
                extras.frame(ad, "01", second, name)
        self.assertNotIn(f, finish.leftovers(ad))

    def test_dashboard_shows_the_whole_ad(self):
        first = extras.dashboard(self.ad()).read_text(encoding="utf-8")      # nothing made yet
        self.assertIn("not agreed yet", first)
        ad = self.cast()
        make.clips(ad, self.api, only=["01"])
        page = extras.dashboard(ad).read_text(encoding="utf-8")
        for x in ("clips/01-v1.mp4", "not made yet", "voices/anna-LOCKED.wav", "approved", "seedance"):
            self.assertIn(x, page)

    def test_the_sound_check_leaves_speech_out(self):
        text = ("SECTIONS\n  0:00.00-0:13.15  voice: narration\n\nTRANSCRIPT   time  kind\n== 0:00.00-0:13.15  voice (+5)\n 0:01.51  VOICE  spoken word\n"
                " 0:02.00  VOICE? breath\n 0:03.00  GAP    drop\n 0:04.67  -      high onset\n 0:17.18  HIT    dog bark\n 0:20.71  CUT  no onset\n\nNOTES  x\n 0:01.00  HIT no\n")
        self.assertEqual(extras.heard(text), ["0:00.00-0:13.15  voice: narration", "0:17.18  HIT    dog bark"])
        with mock.patch.object(extras, "sound_checker", lambda: self.tmp / "nothing"), self.assertRaisesRegex(Stop, "not checked"):
            extras.sounds(self.ad())


class Saving(Case):
    def test_a_file_held_for_a_moment_is_saved_anyway(self):
        real, tries = os.replace, []

        def held(a, b):
            tries.append(1)
            if len(tries) < 3:
                raise PermissionError("Access is denied")
            real(a, b)
        with mock.patch("fast.os.replace", held):
            write(self.tmp / "x.json", {"a": 1})
        self.assertEqual(read(self.tmp / "x.json"), {"a": 1})
        with mock.patch("fast.os.replace", side_effect=PermissionError("Access is denied")), mock.patch("fast.time.sleep"), self.assertRaises(PermissionError):
            write(self.tmp / "x.json", {"a": 2})                 # held for good: says so, and the old file is whole
        self.assertEqual(read(self.tmp / "x.json"), {"a": 1})


class Commands(Case):
    def test_new_and_status(self):
        self.assertEqual([cli.main(a) for a in (["new", "green-dress"], ["status", "green-dress"], ["new", "Green Dress"], ["new", "../x"],
                                                ["status", "nothing"])], [0, 0, 1, 1, 1])
        self.assertIn("no ad called nothing", str(print.call_args))


if __name__ == "__main__":
    unittest.main()
