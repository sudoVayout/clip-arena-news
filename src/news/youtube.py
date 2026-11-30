"""YouTube Data API v3 (kostenloses Kontingent, nur Lesen): Kanal-Statistiken und neue Videos der beobachteten Creator.

Schlüssel: In der Claude-Cloud-Umgebung setzt der Proxy den API-Schlüssel automatisch (Header X-Goog-Api-Key) –
er steht nie im Repo. Lokal optional über die Umgebungsvariable YT_API_KEY.
Verbrauch: ca. 20 Einheiten je Lauf (Limit 10.000/Tag); begrenzt durch rules.youtube_api_max_einheiten_pro_tag.
"""
import json
import os

from . import http
from .util import path, load_json, save_json, clean_text, day_key, NewsError

API = "https://www.googleapis.com/youtube/v3/"
KANAELE = path("data", "kanaele.json")


class Quota:
    def __init__(self, state, limit):
        self.state, self.limit = state, limit
        q = state.data.setdefault("api_kontingent", {})
        if q.get("tag") != day_key():
            q.clear()
            q.update(tag=day_key(), einheiten=0)
        self.q = q

    def spend(self, n):
        if self.q["einheiten"] + n > self.limit:
            raise NewsError("YouTube-API-Tageskontingent (eigene Grenze) erreicht – keine weiteren Abfragen heute.")
        self.q["einheiten"] += n


def _get(endpoint, params, quota, cost=1, fetch=None):
    quota.spend(cost)
    headers = {}
    if os.environ.get("YT_API_KEY"):
        headers["X-Goog-Api-Key"] = os.environ["YT_API_KEY"]
    try:
        _, txt, _ = (fetch or http.request)(API + endpoint, params=params, headers=headers, retries=1, timeout=30)
    except http.HttpError as e:
        if e.status in (400, 401, 403):
            raise NewsError(f"YouTube-API verweigert ({e.status}).",
                            hint="API-Schlüssel für www.googleapis.com in der Umgebung hinterlegen (README → Einrichtung).") from None
        raise NewsError(f"YouTube-API nicht erreichbar ({e.status}).") from None
    return json.loads(txt)


def resolve_channels(cfg, quota, log, fetch=None):
    """@Handles einmalig in Kanal-IDs auflösen (forHandle, 1 Einheit je Creator). Ergebnis in data/kanaele.json."""
    known = load_json(KANAELE, {}) or {}
    changed = False
    for c in cfg["_creators"]:
        if c["name"] in known or not c.get("handle"):
            continue
        d = _get("channels", {"part": "id,snippet", "forHandle": c["handle"]}, quota, fetch=fetch)
        items = d.get("items") or []
        if not items:
            log.warning("Kanal %s (%s) nicht gefunden – bitte Handle in config/creators.json prüfen", c["name"], c["handle"])
            known[c["name"]] = {"id": None, "handle": c["handle"], "fehler": "nicht gefunden"}
        else:
            known[c["name"]] = {"id": items[0]["id"], "handle": c["handle"],
                                "titel": clean_text(items[0]["snippet"].get("title"), 80)}
        changed = True
    if changed and not os.environ.get("NEWS_TROCKEN") == "1":
        save_json(KANAELE, known)
    return {k: v for k, v in known.items() if v.get("id")}


def channel_data(cfg, state, log, fetch=None, max_videos=4):
    """-> {creator: {id, url, abos, aufrufe, videos_anzahl, neue_videos:[{titel, url, datum}]}}"""
    quota = Quota(state, cfg["_rules"]["youtube_api_max_einheiten_pro_tag"])
    chans = resolve_channels(cfg, quota, log, fetch)
    if not chans:
        return {}
    by_id = {v["id"]: k for k, v in chans.items()}
    out = {}
    ids = list(by_id)
    for i in range(0, len(ids), 50):
        d = _get("channels", {"part": "statistics,contentDetails", "id": ",".join(ids[i:i + 50])}, quota, fetch=fetch)
        for it in d.get("items", []):
            st = it.get("statistics", {})
            name = by_id[it["id"]]
            out[name] = {"id": it["id"], "url": f"https://www.youtube.com/channel/{it['id']}",
                         "abos": None if st.get("hiddenSubscriberCount") else int(st.get("subscriberCount", 0) or 0),
                         "aufrufe": int(st.get("viewCount", 0) or 0), "videos_anzahl": int(st.get("videoCount", 0) or 0),
                         "uploads": it.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads"),
                         "neue_videos": []}
    for name, c in out.items():
        if not c["uploads"]:
            continue
        try:
            d = _get("playlistItems", {"part": "snippet", "playlistId": c["uploads"], "maxResults": max_videos}, quota, fetch=fetch)
        except NewsError as e:
            log.warning("Uploads von %s nicht lesbar: %s", name, e)
            continue
        for it in d.get("items", []):
            sn = it.get("snippet", {})
            vid = sn.get("resourceId", {}).get("videoId")
            if vid:
                c["neue_videos"].append({"titel": clean_text(sn.get("title"), 140), "url": f"https://www.youtube.com/watch?v={vid}",
                                         "datum": sn.get("publishedAt"), "text": clean_text(sn.get("description"), 600)})
    return out
