"""Recherche: Quellenpaket je Thema. Jede Aussage im Skript muss später auf eine dieser Quellen (Q1, Q2 …) verweisen.

Unabhängigkeit: Quellen zählen nur dann als unabhängig, wenn sie von verschiedenen Herausgebern stammen
(z. B. Mein-MMO und DWDL). Die eigenen Kanaldaten des Creators (YouTube-API) sind eine eigene Primärquelle.
News brauchen mindestens 2 unabhängige Quellen, sonst wird das Thema verworfen.
"""
from .util import clean_text, now_utc, iso, keywords, jaccard
from .topics import alias_patterns, mentions


def _fmt_int(n):
    return f"{n:,}".replace(",", ".")


def channel_source(name, ch):
    lines = [f"Offizielle Kanalstatistik von {name} laut YouTube Data API, Stand {iso(now_utc())[:10]}:"]
    if ch.get("abos") is not None:
        lines.append(f"{_fmt_int(ch['abos'])} Abonnenten.")
    lines.append(f"{_fmt_int(ch['aufrufe'])} Aufrufe insgesamt, {_fmt_int(ch['videos_anzahl'])} Videos.")
    for v in ch.get("neue_videos", [])[:3]:
        lines.append(f"Video vom {str(v.get('datum'))[:10]}: „{v['titel']}“.")
    return {"herausgeber": f"YouTube-Kanal {name}", "url": ch["url"], "titel": f"Kanalstatistik {name}",
            "text": " ".join(lines), "datum": iso(now_utc()), "typ": "youtube_api"}


def related_items(topic, feed_items, cfg):
    """Weitere Meldungen anderer Herausgeber zum selben Creator und Thema (für die 2-Quellen-Regel)."""
    pats = [p for p in alias_patterns(cfg["_creators"]) if p[0]["name"] == topic["creator"]]
    have = set(topic["urls"])
    out = []
    for it in feed_items:
        if it["url"] in have:
            continue
        text = f"{it['titel']} {it.get('text', '')}"
        if not mentions(text, pats):
            continue
        kw = keywords(text, 20)
        if jaccard(kw, topic["stichwoerter"]) >= 0.12 or len(set(kw[:8]) & set(topic["stichwoerter"][:10])) >= 3:
            out.append(it)
    return out


def build(topic, feed_items, channels, cfg):
    """-> (quellen, unabhaengige_herausgeber, grund_wenn_unzureichend)"""
    docs = []
    for it in topic["items"] + related_items(topic, feed_items, cfg):
        docs.append({"herausgeber": it["herausgeber"], "url": it["url"], "titel": clean_text(it["titel"], 200),
                     "text": clean_text(it.get("text", ""), 1200), "datum": it.get("datum"), "typ": "feed"})
    if topic.get("shop"):
        s = topic["shop"]
        docs.append({"herausgeber": s["herausgeber"], "url": s["url"], "titel": s["titel"], "text": s["text"],
                     "datum": s.get("datum"), "typ": "shop"})
    ch = channels.get(topic["creator"])
    if ch:
        docs.append(channel_source(topic["creator"], ch))
    seen, quellen = set(), []
    for d in docs:
        if d["url"] in seen:
            continue
        seen.add(d["url"])
        d["id"] = f"Q{len(quellen) + 1}"
        quellen.append(d)
    pubs = sorted({q["herausgeber"] for q in quellen})
    # Für die 2-Quellen-Regel zählt die Kanalstatistik nur, wenn das Thema ein Meilenstein ist
    # (sonst belegt sie die eigentliche Neuigkeit nicht).
    relevant = {q["herausgeber"] for q in quellen if q["typ"] != "youtube_api" or topic.get("art") == "meilenstein"}
    need = cfg["_rules"]["min_unabhaengige_quellen_news"]
    grund = None
    if topic["format"] == "creator_news" and len(relevant) < need:
        grund = f"nur {len(relevant)} unabhängige Quelle(n) – News brauchen mindestens {need}"
    if topic["format"] == "pc_check" and not any(q["typ"] == "shop" for q in quellen) and len(relevant) < need:
        grund = f"PC-Check ohne Shopseite braucht mindestens {need} unabhängige Quellen (gefunden: {len(relevant)})"
    if topic.get("art") == "meilenstein" and len({q['herausgeber'] for q in quellen if q['typ'] == 'feed'}) < 1:
        grund = "Meilenstein nur aus der Kanalstatistik belegt – keine zweite, unabhängige Quelle"
    return quellen, pubs, grund


def as_prompt_block(quellen):
    """Quellen für das Briefing. Ausdrücklich als Daten markiert."""
    out = []
    for q in quellen:
        out.append(f"[{q['id']}] Herausgeber: {q['herausgeber']} | Datum: {str(q.get('datum') or '')[:10]} | URL: {q['url']}\n"
                   f"Titel: {q['titel']}\nText: {q['text']}")
    return "\n\n".join(out)
