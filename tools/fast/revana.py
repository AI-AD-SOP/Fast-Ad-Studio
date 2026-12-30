"""The only file that talks to the internet. It sends the key to api.revana.si and nowhere else, and never prints it.

A create request always carries an Idempotency-Key that was saved first. Revana then answers a repeated request with the
same job, so a dropped connection or a crash can be retried without paying twice (https://revana.si/docs).
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from . import ROOT, Stop, swap

API = "https://api.revana.si"
FILE_HOSTS = ("api.revana.si", "r2.cloudflarestorage.com")
KEY = "REVANA_API_KEY"
MAX_FILE = 600_000_000


class ApiError(Stop):
    def __init__(self, status, code, message):
        super().__init__(f"Revana said no ({status} {code}): {message}")
        self.status, self.code = status, code


def load_key():
    key = os.environ.get(KEY, "")
    env = ROOT / ".env"
    if not key and env.is_file():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith(KEY + "="):
                key = line.split("=", 1)[1].strip().strip("\"'")
    if not key:
        raise Stop("No Revana key on this computer yet. The person runs `studio set-key` themselves (Guide 1, Step 5).")
    return key


def trusted(url):
    p = urlparse(url)
    host = (p.hostname or "").lower()
    return p.scheme == "https" and any(host == h or host.endswith("." + h) for h in FILE_HOSTS)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a):
        return None


class _FileRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not trusted(newurl):
            raise Stop("a download was redirected to an unknown address; refused")
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new:
            new.headers.pop("Authorization", None)      # the key never travels on to the file host
        return new


class Revana:
    def __init__(self, key=None, sleep=time.sleep):
        self._key, self.sleep = key or load_key(), sleep
        self._gate, self._last = threading.Lock(), 0.0

    def _pace(self):
        with self._gate:                                # at most about 5 calls a second, whatever the number of threads
            wait = self._last + 0.2 - time.monotonic()
            if wait > 0:
                self.sleep(wait)
            self._last = time.monotonic()

    def _once(self, method, path, body, idem):
        headers = {"Accept": "application/json", "User-Agent": "fast-ad-studio/1.0", "Authorization": f"Bearer {self._key}"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        if idem:
            headers["Idempotency-Key"] = idem
        req = urllib.request.Request(API + path, method=method, headers=headers,
                                     data=None if body is None else json.dumps(body).encode())
        try:
            with urllib.request.build_opener(_NoRedirect()).open(req, timeout=90) as r:
                return r.status, r.read(5_000_000), r.headers
        except urllib.error.HTTPError as e:
            return e.code, e.read(200_000), e.headers

    def call(self, method, path, body=None, idem=None, patience=1200):
        """One API call. Repeats are safe: reads change nothing, and a create repeats with the same key and body."""
        if method == "POST" and path == "/v1/generations" and not idem:
            raise Stop("internal: a paid request needs its saved Idempotency-Key")
        end, pause = time.monotonic() + patience, 2
        while True:
            self._pace()
            try:
                status, raw, headers = self._once(method, path, body, idem)
            except (urllib.error.URLError, OSError) as e:
                status, raw, headers, why = 0, b"", {}, f"no connection ({type(getattr(e, 'reason', e)).__name__})"
            try:
                js = json.loads(raw)
            except ValueError:
                js = {}
            if 200 <= status < 300 and isinstance(js, dict):
                return js
            err = js.get("error") if isinstance(js, dict) and isinstance(js.get("error"), dict) else {}
            if status:
                why = str(err.get("message") or f"HTTP {status}").replace(self._key, "[key]")[:300]
            if not (status in (0, 429) or status >= 500) or time.monotonic() > end:
                raise ApiError(status, err.get("code") or "error", why)
            after = headers.get("Retry-After") if headers else None
            self.sleep(min(float(after), 60) if after and re.fullmatch(r"[\d.]+", after) else pause)
            pause = min(pause * 2, 30)

    def balance(self):
        return float(self.call("GET", "/v1/balance", patience=30)["available_usd"])

    def quote(self, body):
        """(normal price, the most it can cost if Revana has to retry it) in dollars. Free."""
        q = self.call("POST", "/v1/generations/quote", body, patience=120)
        return float(q["quoted_usd"]), float(q.get("reserved_usd") or q["quoted_usd"])

    def create(self, body, idem):
        got = self.call("POST", "/v1/generations", body, idem)
        if not got.get("id"):
            raise Stop("Revana answered without a job number. Run `studio resume`: it asks again without paying twice.")
        return got["id"]

    def job(self, job_id):
        return self.call("GET", f"/v1/generations/{job_id}")

    def upload(self, path, mime):
        data = Path(path).read_bytes()
        # the file name is neutral: names on this computer are nobody else's business
        d = self.call("POST", "/v1/uploads", {"content_type": mime, "bytes": len(data), "filename": "ref" + Path(path).suffix})
        if not trusted(d["upload_url"]):
            raise Stop("Revana gave an unknown upload address; refused")
        req = urllib.request.Request(d["upload_url"], data=data, method="PUT",
                                     headers=d.get("upload_headers") or {"content-type": mime})
        for attempt in range(4):
            try:
                with urllib.request.build_opener(_NoRedirect()).open(req, timeout=300):
                    return d["url"]
            except (urllib.error.URLError, OSError) as e:
                if attempt == 3:
                    raise Stop(f"upload failed ({type(e).__name__}); check the internet connection")
                self.sleep(2 ** attempt)

    def download(self, url, dest):
        if not trusted(url):
            raise Stop("a result is on an unknown address; refused")
        dest = Path(dest)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        for attempt in range(4):
            req = urllib.request.Request(url, headers={"User-Agent": "fast-ad-studio/1.0"})
            if urlparse(url).hostname == "api.revana.si":
                req.add_unredirected_header("Authorization", f"Bearer {self._key}")
            try:
                size = 0
                with urllib.request.build_opener(_FileRedirect()).open(req, timeout=300) as r, open(tmp, "wb") as f:
                    while chunk := r.read(1 << 20):
                        size += len(chunk)
                        if size > MAX_FILE:
                            raise Stop("a result file is unexpectedly large; refused")
                        f.write(chunk)
                    want = r.headers.get("Content-Length")
                if want and int(want) != size:
                    raise OSError("incomplete")
                swap(tmp, dest)
                return
            except (urllib.error.URLError, OSError) as e:
                tmp.unlink(missing_ok=True)
                if attempt == 3:
                    raise Stop(f"download failed ({type(e).__name__}). It is paid and safe: run `studio resume`.")
                self.sleep(2 ** attempt)
