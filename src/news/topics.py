"""Themen finden und bewerten (Neuigkeit, Interesse, Passung). Dubletten der letzten 30 Tage werden übersprungen.

Quellen eines Themas: Feed-Meldungen, die einen beobachteten Creator nennen (gebündelt, wenn mehrere Herausgeber
dasselbe melden), Abo-Meilensteine aus der YouTube-API und freigegebene Shopseiten von Creator-PC-Editionen.
"""
import math
import re
from datetime import timedelta

from .util import keywords, jaccard, parse_iso, now_utc, stable_id, domain, iso


def alias_patterns(creators):
    return [(c, re.compile(r"(?<![\w])(" + "|".join(re.escape(a) for a in c["aliase"]) + r")(?![\w])", re.I))
            for c in creators]


def mentions(text, pats):
    return [c for c, p in pats if p.search(text or "")]


def is_pc(text, cfg):
    low = (text or "").lower()
    return any(k in low for k in cfg["themen"]["pc_stichwoerter"])


def _publisher(item):
    return item.get("herausgeber") or domain(item.get("url"))


def from_feeds(items, cfg, now=None):
    now = now or now_utc()
    pats = alias_patterns(cfg["_creators"])
    max_age = timedelta(hours=cfg["themen"]["max_alter_h"])
    hits = []
    for it in items:
        dt = parse_iso(it.get("datum")) or now
        if now - dt > max_age:
            continue
        text = f"{it['titel']} {it.get('text', '')}"
        for c in mentions(text, pats):
            hits.append((c, it, dt))
    # Bündeln: gleicher Creator, ähnliche Stichwörter, innerhalb des Fensters
    clusters = []
    win = timedelta(hours=cfg["themen"]["cluster_fenster_h"])
    for c, it, dt in sorted(hits, key=lambda h: h[2]):
        kw = keywords(f"{it['titel']} {it.get('text', '')}", 20)
        for cl in clusters:
            if cl["creator"] == c["name"] and abs(dt - cl["_dt"]) <= win and \
                    (jaccard(kw, cl["_kw"]) >= 0.12 or len(set(kw[:8]) & set(cl["_kw"][:8])) >= 3):
                if it["url"] not in [x["url"] for x in cl["items"]]:
                    cl["items"].append(it)
                    cl["_kw"] = list(dict.fromkeys(cl["_kw"] + kw))[:30]
                    cl["_dt"] = max(cl["_dt"], dt)
                break
        else:
            clusters.append({"creator": c["name"], "_c": c, "items": [it], "_kw": kw, "_dt": dt})
    topics = []
    for cl in clusters:
        first = cl["items"][0]
        text_all = " ".join(f"{x['titel']} {x.get('text', '')}" for x in cl["items"])
        fmt = "pc_check" if is_pc(text_all, cfg) else "creator_news"
        kw = [k for k in keywords(first["titel"], 8)]
        topics.append({
            "id": stable_id("t", fmt, cl["creator"], first["url"]),
            "key": f"{fmt}|{cl['creator'].lower()}|{'-'.join(sorted(kw[:5]))}",
            "format": fmt, "creator": cl["creator"], "gewicht": cl["_c"].get("gewicht", 1.0),
            "titel": first["titel"], "items": cl["items"], "stichwoerter": cl["_kw"][:20],
            "urls": [x["url"] for x in cl["items"]], "datum": iso(cl["_dt"]),
            "herausgeber": sorted({_publisher(x) for x in cl["items"]}), "art": "feed"})
    return topics


def milestone(prev, cur, steps):
    """Erste überschrittene Abo-Schwelle zwischen zwei Messungen (oder None)."""
    if not prev or prev.get("abos") is None or cur.get("abos") is None:
        return None
    crossed = [s for s in steps if prev["abos"] < s <= cur["abos"]]
    return crossed[-1] if crossed else None


def from_channels(channels, state, cfg, now=None):
    topics = []
    by_name = {c["name"]: c for c in cfg["_creators"]}
    for name, ch in channels.items():
        prev = state.previous_stats(name, now)
        m = milestone(prev, ch, cfg["themen"]["meilensteine_abos"])
        if m:
            topics.append({
                "id": stable_id("t", "meilenstein", name, m), "key": f"creator_news|{name.lower()}|meilenstein-{m}",
                "format": "creator_news", "creator": name, "gewicht": by_name.get(name, {}).get("gewicht", 1.0),
                "titel": f"{name} knackt {m:,} Abonnenten".replace(",", "."), "items": [],
                "stichwoerter": ["abonnenten", "meilenstein", str(m)], "urls": [ch["url"]],
                "datum": iso(now or now_utc()), "herausgeber": ["YouTube Data API"], "art": "meilenstein",
                "meilenstein": m})
    return topics


def from_shops(shop_pages, cfg, now=None):
    topics = []
    by_name = {c["name"]: c for c in cfg["_creators"]}
    for p in shop_pages:
        topics.append({
            "id": stable_id("t", "pc_check", p["creator"], p["url"]), "key": f"pc_check|{p['creator'].lower()}|{p['url']}",
            "format": "pc_check", "creator": p["creator"], "gewicht": by_name.get(p["creator"], {}).get("gewicht", 1.0),
            "titel": p["titel"], "items": [], "shop": p, "stichwoerter": keywords(p["titel"], 10), "urls": [p["url"]],
            "datum": p.get("datum") or iso(now or now_utc()), "herausgeber": [p["herausgeber"]], "art": "shop"})
    return topics


def score(topic, channels, cfg, learn_weights=None, now=None):
    now = now or now_utc()
    g = cfg["themen"]["gewichtung"]
    age_h = max(0.0, (now - (parse_iso(topic["datum"]) or now)).total_seconds() / 3600)
    neu = math.exp(-age_h / 24)
    abos = (channels.get(topic["creator"]) or {}).get("abos") or 100_000
    reach = min(1.0, math.log10(max(abos, 10)) / 7)
    breite = min(1.0, len(topic.get("herausgeber", [])) / 3)
    interesse = min(1.0, (0.6 * reach + 0.4 * breite) * float(topic.get("gewicht", 1.0)))
    passung = {"pc_check": 1.0, "creator_news": 0.85}.get(topic["format"], 0.5)
    lw = (learn_weights or {}).get(topic["format"], 1.0)
    return round((g["neuigkeit"] * neu + g["interesse"] * interesse + g["passung"] * passung) * lw, 4)


def candidates(cfg, state, feed_items, channels, shop_pages, learn_weights=None, now=None):
    active = {k for k, v in cfg["formate"].items() if v.get("aktiv")}
    ts = from_feeds(feed_items, cfg, now) + from_channels(channels, state, cfg, now) + from_shops(shop_pages, cfg, now)
    out, skipped = [], []
    for t in ts:
        if t["format"] not in active:
            skipped.append((t, "Format noch nicht aktiv"))
            continue
        if state.is_duplicate(t, cfg["themen"]["dubletten_tage"], cfg["themen"]["aehnlichkeit_dublette"], now):
            skipped.append((t, "Dublette (letzte 30 Tage)"))
            continue
        t["score"] = score(t, channels, cfg, learn_weights, now)
        out.append(t)
    out.sort(key=lambda t: t["score"], reverse=True)
    return out, skipped
