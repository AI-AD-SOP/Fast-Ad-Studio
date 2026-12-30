"""Paid work. Every request goes through Shop.run: it checks the price and the ad's limit, saves the request, and only then
sends it. All requests of one step run at the same time. After a crash `studio resume` finishes them without paying twice."""
import hashlib
import mimetypes
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import ROOT, Stop, read
from .plan import sha
from .revana import Revana

mimetypes.add_type("image/webp", ".webp")
UPLOAD_DAYS = 12          # Revana keeps uploads 14 days


def settings():
    return read(ROOT / "config" / "settings.json")


class Shop:
    def __init__(self, ad, api=None, poll=5):
        self.ad, self._api, self.poll, self.cfg = ad, api, poll, settings()

    @property
    def api(self):
        self._api = self._api or Revana()
        return self._api

    # ---- files the model has to see or hear
    def link(self, path):
        digest = sha(path)
        with self.ad.lock:
            old = self.ad.state["uploads"].get(digest)
        if old and time.time() - old["at"] < UPLOAD_DAYS * 86400:
            return old["url"]
        mime = {".wav": "audio/wav", ".mp3": "audio/mpeg"}.get(path.suffix.lower()) or mimetypes.guess_type(path.name)[0]
        url = self.api.upload(path, mime or "application/octet-stream")
        with self.ad.lock:
            self.ad.state["uploads"][digest] = {"url": url, "at": time.time()}
        self.ad.save()
        return url

    def links(self, paths):
        with ThreadPoolExecutor(6) as pool:
            return list(pool.map(self.link, paths))

    def video(self):
        """The video model the person agreed to for this ad."""
        if not self.ad.state["model"]:
            raise Stop(f"Nothing is made yet: suggest a video model, wait for the person's approval, then run studio model {self.ad.name} seedance (or muse)")
        return self.cfg["video"][self.ad.state["model"]]

    # ---- money
    def committed(self):
        """What this ad has cost, plus the most that unfinished requests can still cost."""
        return sum(j["usd"] if j["status"] == "done" else j["most"] for j in self.ad.state["jobs"].values() if j["status"] != "failed")

    def run(self, wanted, on_done, dry=False):
        """wanted: [{"what": words, "target": {...}, "file": path in the ad, "body": request}]. Makes them all at once."""
        if not wanted:
            return []
        if not dry:
            self.video()                                 # nothing is paid for before the person agreed to the video model
        self.unfinished()
        with ThreadPoolExecutor(6) as pool:
            prices = list(pool.map(lambda w: self.api.quote(w["body"]), wanted))
        normal, most = sum(p[0] for p in prices), sum(p[1] for p in prices)
        limit, before = float(self.cfg["limit_usd_per_ad"]), self.committed()
        print(f"Cost: {len(wanted)} x {wanted[0]['kind']} = ${normal:.2f} normally, ${most:.2f} at most. "
                 f"This ad so far: ${self.ad.spent():.2f} of its ${limit:.0f} limit.")
        for w, p in zip(wanted, prices):
            print(f"  - {w['what']}: ${p[0]:.2f}")
        if before + most > limit:
            raise Stop(f"Stopped before spending: this could take the ad to ${before + most:.2f}, over its ${limit:.0f} limit. "
                       "Ask the person whether to raise limit_usd_per_ad in config/settings.json.")
        have = self.api.balance()
        if have < most:
            raise Stop(f"Stopped before spending: the Revana account has ${have:.2f} and this needs up to ${most:.2f}. "
                       "The person adds credits on revana.si.")
        if dry:
            print("Only a price check: nothing was made.")
            return []
        keys = []
        for w, p in zip(wanted, prices):
            key = uuid.uuid4().hex
            body = {**w["body"], "max_cost_usd": round(p[1], 4)}
            self.ad.state["jobs"][key] = {"kind": w["kind"], "what": w["what"], "target": w["target"], "file": w["file"], "body": body,
                                          "status": "sending", "placed": False, "revana_id": None, "most": p[1], "usd": None, "at": time.time()}
            keys.append(key)
        self.ad.save()                                  # saved first: from here on a crash can't lose or repeat a payment
        return self.finish(keys, on_done)

    def unfinished(self):
        open_jobs = [self.ad.state["jobs"][k]["what"] for k in unfinished(self.ad)]
        if open_jobs:
            raise Stop(f"Earlier requests are not finished ({', '.join(open_jobs)}). First run: studio resume {self.ad.name}")

    def finish(self, keys, on_done):
        done, failed = [], []
        with ThreadPoolExecutor(max(1, int(self.cfg["at_once"]))) as pool:
            work = {pool.submit(self._one, k): k for k in keys}
            for f in as_completed(work):
                key = work[f]
                job = self.ad.state["jobs"][key]
                try:
                    f.result()
                    with self.ad.lock:
                        on_done(job)
                        job["placed"] = True
                    self.ad.save()
                    done.append(job)
                    print(f"  ready: {job['what']} (${job['usd']:.2f})")
                except Exception as e:                      # one that goes wrong never holds up or loses the others
                    failed.append(f"{job['what']}: {e}")
                    print(f"  NOT ready: {job['what']}: {e}")
        if failed:
            more = f"\nStill to finish: studio resume {self.ad.name}" if unfinished(self.ad) else ""
            raise Stop(f"{len(done)} ready, {len(failed)} not:\n  " + "\n  ".join(failed) + more)
        return done

    def _one(self, key):
        from .revana import ApiError
        job = self.ad.state["jobs"][key]
        if job["status"] == "done" and (self.ad.dir / job["file"]).is_file():
            return
        try:
            if not job["revana_id"]:
                got = self.api.create(job["body"], key)
                with self.ad.lock:
                    job.update(revana_id=got, status="running")
                self.ad.save()
        except ApiError as e:
            if e.status in (400, 401, 402, 403, 404, 413, 422):   # refused before anything was charged
                self._failed(job, str(e))
            raise
        while True:
            r = self.api.job(job["revana_id"])
            if r["status"] == "succeeded":
                break
            if r["status"] == "failed":
                why = (r.get("error") or {}).get("message") or "no reason given"
                self._failed(job, why)
                raise Stop(f"Revana could not make it (no charge): {why}")
            self.api.sleep(self.poll)
        first = self.ad.dir / job["file"]
        for n, url in enumerate(r["output"]["urls"][1:] if job["kind"] in ("music", "split") else [], 2):
            self.api.download(url, first.with_name(f"{first.stem}-{n}{first.suffix}"))      # the second track, or the other half of a split
        self.api.download(r["output"]["urls"][0], first)
        with self.ad.lock:
            job.update(status="done", usd=float(r["cost_usd"] if r.get("cost_usd") is not None else r["quoted_usd"]),
                       sha=sha(self.ad.dir / job["file"]))
        self.ad.save()

    def _failed(self, job, why):
        with self.ad.lock:
            job.update(status="failed", why=why[:300], usd=0.0)
        self.ad.save()


def unfinished(ad):
    """Requests that were sent, or are ready but not yet in their place in the ad."""
    return [k for k, j in ad.state["jobs"].items() if j["status"] in ("sending", "running") or (j["status"] == "done" and not j["placed"])]


def short(text):
    return hashlib.sha256(text.encode()).hexdigest()[:10]
