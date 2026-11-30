"""Titel, Beschreibung (mit ALLEN Quellen), Hashtags. Affiliate-Links nur mit Kennzeichnung „Werbung“."""
import re

from . import rules

BASE_TAGS = ["#Shorts", "#ClipArena", "#CreatorNews"]
FORMAT_TAGS = {"pc_check": ["#GamingPC", "#PCCheck"], "creator_news": ["#YouTuber", "#Streamer"]}
HINWEIS = ("Gesprochen von der synthetischen Clip-Arena-Kanalstimme (KI, keine echte Person). Alle Grafiken selbst erstellt. "
           "Die genannten Creator sprechen in diesem Video nicht selbst und haben nichts empfohlen.")


def _tag(t):
    t = re.sub(r"[^\wÄÖÜäöüß]", "", str(t).lstrip("#"))
    return f"#{t}" if 2 <= len(t) <= 30 else None


def hashtags(script, topic, limit):
    cand = [_tag(t) for t in script.get("hashtags") or []] + [_tag(topic["creator"].replace(" ", ""))]
    out, seen = [], set()
    for t in BASE_TAGS[:1] + [c for c in cand if c] + FORMAT_TAGS.get(topic["format"], []) + BASE_TAGS[1:]:
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out[:limit]


def build(script, topic, quellen, cfg):
    v = cfg["veroeffentlichung"]
    title = re.sub(r"\s+", " ", str(script["titel"])).strip()[:70]
    desc = re.sub(r"\s+", " ", str(script.get("beschreibung", ""))).strip()[:400]
    src_lines = ["Quellen:"]
    for q in quellen:
        src_lines.append(f"[{q['id']}] {q['herausgeber']} – {q['titel'][:90]}: {q['url']}")
    parts = [desc, "\n".join(src_lines), HINWEIS]
    links = v.get("affiliate_links") or []
    if links:
        parts.append("\n".join(f"{cfg['_rules']['affiliate_kennzeichnung']}: {l}" for l in links))
    tags = hashtags(script, topic, v["max_hashtags"])
    body = "\n\n".join(parts + [" ".join(tags)])
    return {"youtube_shorts": {"titel": title, "beschreibung": body, "tags": [t.lstrip("#") for t in tags],
                               "kategorie": v["youtube_kategorie"]},
            "quellen": [{k: q[k] for k in ("id", "herausgeber", "titel", "url")} for q in quellen]}


def validate(meta, quellen, cfg):
    probs = []
    yt = meta["youtube_shorts"]
    for q in quellen:
        if q["url"] not in yt["beschreibung"]:
            probs.append(f"Quelle {q['id']} fehlt in der Beschreibung")
    if len(yt["beschreibung"]) > 4900:
        probs.append("YouTube-Beschreibung zu lang")
    if "<" in yt["titel"] or ">" in yt["titel"]:
        probs.append("Titel enthält < oder >")
    if not rules.affiliate_ok(yt["beschreibung"], cfg["veroeffentlichung"].get("affiliate_links"), cfg["_rules"]):
        probs.append("Affiliate-Link ohne Kennzeichnung „Werbung“")
    if cfg["_rules"].get("ki_stimme_kennzeichnen") and "KI" not in yt["beschreibung"]:
        probs.append("Hinweis auf KI-Stimme fehlt")
    return probs
