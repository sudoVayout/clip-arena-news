"""Zustand (data/state.json, im Repo versioniert) + Quellen-Log (data/quellen-log.csv).

state.json
  themen:  {themen_id: {key, format, creator, stichwoerter, status, grund, am}}   – Dubletten-Schutz (30 Tage)
  shorts:  {short_id: {...}}                                                     – produzierte Shorts
  kanaele: {creator: {datum: {abos, aufrufe, videos}}}                           – Statistik-Verlauf (Meilensteine)
  vorlagen: [{short_id, vorlage, am}]                                            – Rotation
  runs:    [...]
"""
import csv
import os
from datetime import timedelta

from .util import path, load_json, save_json, now_utc, iso, parse_iso, jaccard, day_key

STATE = path("data", "state.json")
SOURCE_LOG = path("data", "quellen-log.csv")
LOG_FIELDS = ["datum_utc", "short_id", "format", "creator", "titel", "quelle_nr", "quelle_url", "herausgeber", "status"]


class State:
    def __init__(self, p=STATE, trocken=False):
        self.path = p
        self.trocken = trocken
        self.data = load_json(p, None) or {}
        for k, d in (("schema", 1), ("themen", {}), ("shorts", {}), ("kanaele", {}), ("vorlagen", []), ("runs", [])):
            self.data.setdefault(k, d)

    def save(self):
        if not self.trocken:
            save_json(self.path, self.data)

    # --- Themen / Dubletten -------------------------------------------------------------------------------
    def is_duplicate(self, topic, days=30, threshold=0.5, now=None):
        now = now or now_utc()
        for t in self.data["themen"].values():
            at = parse_iso(t.get("am"))
            if not at or now - at > timedelta(days=days):
                continue
            if t.get("key") == topic["key"]:
                return True
            if t.get("creator") == topic.get("creator") and \
                    jaccard(t.get("stichwoerter", []), topic.get("stichwoerter", [])) >= threshold:
                return True
            if set(t.get("urls", [])) & set(topic.get("urls", [])):
                return True
        return False

    def mark_topic(self, topic, status, grund=""):
        self.data["themen"][topic["id"]] = {
            "key": topic["key"], "format": topic["format"], "creator": topic.get("creator"),
            "stichwoerter": topic.get("stichwoerter", []), "urls": topic.get("urls", [])[:6],
            "titel": topic.get("titel", "")[:140], "status": status, "grund": grund[:300], "am": iso(now_utc())}

    def prune(self, days=45):
        cut = now_utc() - timedelta(days=days)
        self.data["themen"] = {k: v for k, v in self.data["themen"].items() if (parse_iso(v.get("am")) or cut) > cut}

    # --- Shorts -------------------------------------------------------------------------------------------
    def shorts_today(self, now=None):
        d = day_key(now)
        return [s for s in self.data["shorts"].values() if s.get("tag") == d and s.get("status") != "verworfen"]

    def template_history(self):
        return self.data["vorlagen"]

    def add_template(self, short_id, key):
        self.data["vorlagen"] = (self.data["vorlagen"] + [{"short_id": short_id, "vorlage": key, "am": iso(now_utc())}])[-50:]

    def recent_scripts(self, n=20):
        s = sorted(self.data["shorts"].values(), key=lambda x: x.get("erstellt", ""), reverse=True)
        return [x for x in s if x.get("skript_text")][:n]

    def add_run(self, entry):
        self.data["runs"] = (self.data["runs"] + [entry])[-80:]

    # --- Kanalstatistik -----------------------------------------------------------------------------------
    def record_stats(self, creator, stats, now=None):
        d = day_key(now)
        hist = self.data["kanaele"].setdefault(creator, {})
        hist[d] = stats
        for k in sorted(hist)[:-40]:
            del hist[k]

    def previous_stats(self, creator, now=None):
        d = day_key(now)
        hist = self.data["kanaele"].get(creator, {})
        older = [k for k in sorted(hist) if k < d]
        return hist[older[-1]] if older else None


def log_sources(short_id, fmt, creator, titel, sources, status):
    """Jede verwendete Quelle festhalten (Pflicht)."""
    if os.environ.get("NEWS_TROCKEN") == "1":
        return
    os.makedirs(os.path.dirname(SOURCE_LOG), exist_ok=True)
    rows = []
    if os.path.exists(SOURCE_LOG):
        with open(SOURCE_LOG, newline="", encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if r.get("short_id") != short_id]
    for s in sources:
        rows.append({"datum_utc": iso(now_utc()), "short_id": short_id, "format": fmt, "creator": creator or "",
                     "titel": titel, "quelle_nr": s["id"], "quelle_url": s["url"], "herausgeber": s["herausgeber"],
                     "status": status})
    tmp = SOURCE_LOG + ".tmp"
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=LOG_FIELDS, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, SOURCE_LOG)
