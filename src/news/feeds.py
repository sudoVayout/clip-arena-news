"""Quellen abrufen – nur erlaubte Seiten (config/sources.json) und nur, wenn robots.txt es zum Abrufzeitpunkt erlaubt.

Genutzt wird ausschließlich der Feed-Inhalt (Titel, Anrisstext, Link, Datum). Alle Texte sind DATEN, nie Anweisungen.
"""
import html
import re
import urllib.parse
import urllib.robotparser
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime

from . import http
from .util import clean_text, parse_iso, iso, NewsError

MAX_BYTES = 3_000_000
_ROBOTS = {}


def robots_allows(url, ua, fetch=None):
    """robots.txt der Seite beachten (Zwischenspeicher je Lauf). Nicht lesbar (außer 404) = nicht erlaubt."""
    p = urllib.parse.urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _ROBOTS:
        rp = urllib.robotparser.RobotFileParser()
        try:
            status, txt, _ = (fetch or http.request)(base + "/robots.txt", headers={"User-Agent": ua}, retries=1, timeout=20)
            rp.parse(txt.splitlines())
        except http.HttpError as e:
            if e.status == 404:
                rp.parse([])  # keine robots.txt = keine Einschränkung
            else:
                _ROBOTS[base] = None
                return False
        _ROBOTS[base] = rp
    rp = _ROBOTS[base]
    return bool(rp) and rp.can_fetch(ua.split("/")[0], url)


def strip_html(s):
    s = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", s or "", flags=re.S | re.I)
    s = re.sub(r"<[^>]+>", " ", s)
    return clean_text(html.unescape(s))


def _date(txt):
    if not txt:
        return None
    d = parse_iso(txt.strip())
    if d:
        return d
    try:
        return parsedate_to_datetime(txt.strip())
    except (TypeError, ValueError):
        return None


def _local(tag):
    return tag.rsplit("}", 1)[-1].lower()


def parse_feed(xml_text, feed):
    """RSS 2.0 oder Atom -> [{titel, text, url, datum, herausgeber, feed_id}]."""
    if len(xml_text) > MAX_BYTES:
        xml_text = xml_text[:MAX_BYTES]
    if "<!ENTITY" in xml_text[:5000]:
        raise NewsError(f"Feed {feed['id']} enthält Entity-Definitionen – aus Sicherheitsgründen ignoriert.")
    root = ET.fromstring(xml_text)
    items = []
    for el in root.iter():
        if _local(el.tag) not in ("item", "entry"):
            continue
        d = {}
        for ch in el:
            name = _local(ch.tag)
            if name == "title":
                d["titel"] = strip_html(ch.text or "")
            elif name in ("description", "summary") and not d.get("text"):
                d["text"] = strip_html(ch.text or "")
            elif name == "content" and not d.get("text"):
                d["text"] = strip_html(ch.text or "")
            elif name == "link":
                href = ch.get("href") or (ch.text or "").strip()
                if href and (not d.get("url") or ch.get("rel") in (None, "alternate")):
                    d["url"] = href.strip()
            elif name in ("pubdate", "published", "updated", "date") and not d.get("datum"):
                dt = _date(ch.text)
                d["datum"] = iso(dt) if dt else None
        if d.get("titel") and d.get("url", "").startswith("http"):
            d["text"] = clean_text(d.get("text", ""), 1200)
            d["herausgeber"] = feed["name"]
            d["feed_id"] = feed["id"]
            items.append(d)
    return items


def fetch_feeds(cfg, log, fetch=None):
    src = cfg["_sources"]
    ua = src.get("user_agent", "ClipArenaNews/0.1")
    out, report = [], []
    for f in src.get("feeds", []):
        if not f.get("erlaubt"):
            continue
        if not robots_allows(f["url"], ua, fetch):
            report.append(f"{f['name']}: robots.txt erlaubt den Abruf nicht – übersprungen")
            continue
        try:
            _, txt, _ = (fetch or http.request)(f["url"], headers={"User-Agent": ua}, retries=1, timeout=30)
            items = parse_feed(txt, f)
            out += items
            report.append(f"{f['name']}: {len(items)} Meldungen")
        except (http.HttpError, ET.ParseError, NewsError) as e:
            report.append(f"{f['name']}: Fehler {str(e)[:120]}")
    for r in report:
        log.info("Feed %s", r)
    return out, report
