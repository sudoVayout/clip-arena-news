"""Minimaler HTTP-Client (stdlib) mit begrenzten Wiederholungen."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

UA = "ClipArenaNews/0.1 (+private automation)"
TRANSIENT = {408, 425, 429, 500, 502, 503, 504}


class HttpError(Exception):
    def __init__(self, status, body, url):
        super().__init__(f"HTTP {status} für {url.split('?')[0]}: {body[:200]}")
        self.status, self.body, self.url = status, body, url


def request(url, method="GET", params=None, headers=None, data=None, timeout=30, retries=3, raw=False, sleep=time.sleep):
    if params:
        url = url + ("&" if "?" in url else "?") + urllib.parse.urlencode(params, doseq=True)
    h = {"User-Agent": UA, **(headers or {})}
    body = None
    if data is not None:
        if isinstance(data, (dict, list)):
            body = json.dumps(data).encode()
            h.setdefault("Content-Type", "application/json")
        else:
            body = data.encode() if isinstance(data, str) else data
    for attempt in range(1, retries + 2):
        try:
            req = urllib.request.Request(url, data=body, headers=h, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                content = r.read()
                return r.status, (content if raw else content.decode("utf-8", "replace")), dict(r.headers)
        except urllib.error.HTTPError as e:
            txt = e.read().decode("utf-8", "replace")
            if e.code in TRANSIENT and attempt <= retries:
                sleep(1.5 ** attempt)
                continue
            raise HttpError(e.code, txt, url) from None
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if attempt <= retries:
                sleep(1.5 ** attempt)
                continue
            raise HttpError(0, str(e), url) from None


def download(url, dest, timeout=120):
    """Datei herunterladen (streamend, atomar)."""
    import os
    import shutil
    tmp = dest + ".part"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f, 1 << 20)
    except urllib.error.HTTPError as e:
        raise HttpError(e.code, e.read().decode("utf-8", "replace")[:200], url) from None
    os.replace(tmp, dest)
    return dest
