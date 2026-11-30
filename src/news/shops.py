"""Öffentliche Shopseiten von Creator-PC-Editionen – nur mit erlaubt=true in config/sources.json und nur,
wenn robots.txt den Abruf erlaubt. Kein Umgehen von Bot-Schutz: Antwortet ein Shop mit 403/429, wird er übersprungen.

Eintrag je Edition (config/sources.json → shops.seiten[].creator_editionen):
  {"creator": "MontanaBlack", "titel": "GetOnMyLvl Mini Edition", "url": "https://…"}
"""
from . import http
from .feeds import robots_allows, strip_html
from .util import clean_text, now_utc, iso


def fetch(cfg, log, fetch_fn=None):
    src = cfg["_sources"]
    ua = src.get("user_agent", "ClipArenaNews/0.1")
    out = []
    for shop in src.get("shops", {}).get("seiten", []):
        if not shop.get("erlaubt"):
            continue
        for ed in shop.get("creator_editionen", []):
            if not robots_allows(ed["url"], ua, fetch_fn):
                log.info("Shop %s: robots.txt erlaubt %s nicht", shop["name"], ed["url"])
                continue
            try:
                _, txt, _ = (fetch_fn or http.request)(ed["url"], headers={"User-Agent": ua}, retries=1, timeout=30)
            except http.HttpError as e:
                log.info("Shop %s: %s nicht abrufbar (HTTP %s) – übersprungen", shop["name"], ed["url"], e.status)
                continue
            out.append({"creator": ed["creator"], "titel": clean_text(ed["titel"], 120), "url": ed["url"],
                        "herausgeber": shop["name"], "text": clean_text(strip_html(txt), 5000), "datum": iso(now_utc())})
    return out
