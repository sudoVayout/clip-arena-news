import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BERLIN = ZoneInfo("Europe/Berlin")


def path(*p):
    return os.path.join(ROOT, *p)


def now_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(s):
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def day_key(dt=None):
    return (dt or now_utc()).astimezone(BERLIN).strftime("%Y-%m-%d")


def stable_id(prefix, *parts):
    h = hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:10]
    return f"{prefix}_{h}"


def load_json(p, default=None):
    if not os.path.exists(p):
        return default
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save_json(p, data):
    """Atomar schreiben (kein halbes JSON bei Abbruch)."""
    os.makedirs(os.path.dirname(p) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(p) or ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, sort_keys=True)
        f.write("\n")
    os.replace(tmp, p)


_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(s, limit=None):
    """Externe Texte bereinigen. Sie sind Daten, nie Anweisungen."""
    s = _CTRL.sub("", str(s or "")).strip()
    s = re.sub(r"\s+", " ", s)
    return s[:limit] if limit else s


def slug(s, n=40):
    s = re.sub(r"[^a-zA-Z0-9äöüÄÖÜß]+", "-", s or "").strip("-").lower()
    return s[:n] or "short"


_WORD = re.compile(r"[A-Za-zÄÖÜäöüß0-9]+")
STOP = set("""der die das und oder aber ein eine einen einem einer eines ist sind war waren wird werden hat haben
hatte ich du er sie es wir ihr mit von zu im in am an auf aus bei für nicht noch nur auch so wie was wer dann
den dem des als wenn weil dass doch schon mal hier da jetzt man sich sein seine seinen ihren ihre diesem dieser
dieses diese mehr sehr ganz alles einfach immer genau neue neuen neuer neues jetzt über nach vor beim zum zur bis
the and of for to on new""".split())


def keywords(text, n=12):
    out = []
    for w in _WORD.findall((text or "").lower()):
        if len(w) > 2 and w not in STOP and w not in out:
            out.append(w)
    return out[:n]


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / max(1, len(a | b))


def domain(url):
    m = re.match(r"https?://([^/]+)", url or "")
    host = (m.group(1) if m else "").lower().split(":")[0]
    parts = host.split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


class NewsError(Exception):
    """Verständlicher Fehler für den Laien – wird ohne Traceback ausgegeben."""

    def __init__(self, msg, hint=None):
        super().__init__(msg)
        self.hint = hint
