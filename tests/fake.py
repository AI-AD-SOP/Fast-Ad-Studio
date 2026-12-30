"""A pretend Revana for the tests: same answers, no internet, no money. Videos are drawn by FFmpeg."""
import json
import shutil
import zlib
import subprocess
import threading

VIDEO = ("seedance-2.5", "muse-video-2.0")


def ff(*a):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, a)], check=True)


class FakeRevana:
    def __init__(self, money=100.0, clips=None):
        self.money, self.clips = money, clips or {}       # clips: {"clip 01": real file to hand out}
        self.jobs, self.by_key, self.creates, self.uploads = {}, {}, [], []
        self.lock, self.lose_answer, self.fail = threading.Lock(), 0, set()
        self.sleep = lambda s: None

    def price(self, body):
        i = body["input"]
        if body["model"] in VIDEO:
            return round((10 if "video_url" in i else i["duration"]) * 0.09, 4)
        return 0.04

    def quote(self, body):
        return self.price(body), round(self.price(body) * 1.4, 4)

    def balance(self):
        return self.money

    def upload(self, path, mime):
        with self.lock:
            self.uploads.append((str(path), mime))
            return f"https://api.revana.si/v1/uploads/{len(self.uploads)}"

    def create(self, body, idem):
        with self.lock:
            self.creates.append((idem, body))
            if idem not in self.by_key:
                self.by_key[idem] = f"gen_{len(self.jobs) + 1}"
                self.jobs[self.by_key[idem]] = body
                self.money -= self.price(body)
            if self.lose_answer:
                self.lose_answer -= 1
                raise ConnectionError("the computer lost its connection right after sending")
            return self.by_key[idem]

    def job(self, jid):
        body = self.jobs[jid]
        if any(f in body["input"].get("prompt", "") for f in self.fail):
            return {"status": "failed", "error": {"message": "the model declined"}}
        return {"status": "succeeded", "output": {"urls": [jid] * (2 if body["model"].startswith("suno") else 1)}, "cost_usd": self.price(body), "quoted_usd": self.price(body)}

    def download(self, url, dest):
        body = self.jobs[url]
        i = body["input"]
        dest.parent.mkdir(parents=True, exist_ok=True)
        real = self.clips.get(dest.name)
        if real:
            shutil.copyfile(real, dest)
        elif body["model"] in VIDEO:
            secs = i.get("duration", 5)
            ff("-f", "lavfi", "-i", f"testsrc2=s=240x426:r=24:d={secs}", "-f", "lavfi", "-i", f"sine=f=300:d={secs}", "-c:v", "libx264",
               "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", dest)
        elif body["model"].startswith("suno"):
            ff("-f", "lavfi", "-i", "sine=f=440:d=4", dest)
        elif body["model"] == "elevenlabs-v4":
            tone = 200 + zlib.crc32(json.dumps(i, sort_keys=True).encode()) % 1800      # every voice has its own sound
            ff("-f", "lavfi", "-i", f"sine=f={tone}:d=8", dest)
        else:
            ff("-f", "lavfi", "-i", "color=c=gray:s=300x400:d=0.1", "-frames:v", "1", dest)
