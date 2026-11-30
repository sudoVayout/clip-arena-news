"""Verbindliche Regeln (config/rules.json). Einstellungen dürfen nur strenger sein; Verstöße stoppen den Lauf
bzw. verwerfen das Video.

Schutz gegen stille Regeländerung: Der Fingerabdruck von config/rules.json, config/rights.json und dieser Datei
muss in docs/CHANGELOG-RULES.md stehen. Wer eine Regel ändert, ohne dort einen Eintrag (mit neuem Fingerabdruck)
zu machen, bekommt keinen Lauf mehr – auch die Tests schlagen dann fehl.
"""
import hashlib
import json
import re

from .util import path, load_json, parse_iso, now_utc, NewsError

FINGERPRINT_FILES = [("config", "rules.json"), ("config", "rights.json"), ("src", "news", "rules.py")]


def fingerprint():
    h = hashlib.sha256()
    for parts in FINGERPRINT_FILES:
        with open(path(*parts), "rb") as f:
            h.update(f.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:12]


def changelog_ok():
    try:
        with open(path("docs", "CHANGELOG-RULES.md"), encoding="utf-8") as f:
            return f"Fingerabdruck: {fingerprint()}" in f.read()
    except FileNotFoundError:
        return False


def load(check_changelog=True):
    r = load_json(path("config", "rules.json"))
    if r is None:
        raise NewsError("config/rules.json fehlt – ohne verbindliche Regeln läuft nichts.")
    if check_changelog and not changelog_ok():
        raise NewsError("Regeln wurden ohne Eintrag in docs/CHANGELOG-RULES.md geändert – Lauf gestoppt.",
                        hint=f"Eigentümer: Änderung prüfen und Zeile mit 'Fingerabdruck: {fingerprint()}' eintragen.")
    if r.get("kosten_eur_pro_monat", 0) != 0:
        raise NewsError("Regel: keine zusätzlichen Kosten (kosten_eur_pro_monat muss 0 sein).")
    return r


def _walk_strings(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not str(k).startswith("_"):
                yield from _walk_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _walk_strings(v)
    elif isinstance(obj, str):
        yield obj


def enforce_config(cfg, r):
    l = cfg["laenge"]
    if l["min_s"] < r["laenge_min_s"] or l["max_s"] > r["laenge_max_s"] or l["min_s"] > l["max_s"]:
        raise NewsError(f"Länge {l['min_s']}–{l['max_s']} s verletzt die Regel {r['laenge_min_s']}–{r['laenge_max_s']} s.")
    if list(cfg["schnitt"]["aufloesung"]) != list(r["aufloesung"]):
        raise NewsError("Auflösung muss 1080×1920 (9:16) sein.")
    v = cfg["veroeffentlichung"]
    if v["modus"] not in ("automatisch", "freigabe"):
        raise NewsError(f"Unbekannter Veröffentlichungsmodus '{v['modus']}'.")
    if v["modus"] == "automatisch" and not r.get("auto_veroeffentlichen_erlaubt"):
        raise NewsError("Regel: automatisch veröffentlichen ist nicht freigegeben (nur der Eigentümer kann das festlegen).")
    if not r.get("erst_privat_veroeffentlichen"):
        raise NewsError("Regel 'erst privat veröffentlichen' fehlt.")
    if float(v.get("youtube_oeffentlich_nach_min", 0)) < float(r["youtube_auto_oeffentlich_nach_min"]):
        raise NewsError(f"Regel: öffentlich frühestens {r['youtube_auto_oeffentlich_nach_min']} Minuten nach dem privaten Upload.")
    for s in _walk_strings(cfg):
        low = s.lower()
        for bad in r.get("verbotene_dienste", []):
            if re.search(r"(^|[^a-z])" + re.escape(bad) + r"([^a-z]|$)", low):
                raise NewsError(f"Regel: Dienst '{bad}' ist nicht erlaubt (Konfiguration: „{s[:60]}“).")
    for k in ("min_s", "max_s"):
        if not isinstance(l[k], (int, float)):
            raise NewsError("Länge falsch konfiguriert.")


# --- Inhaltsregeln ------------------------------------------------------------------------------------------
def forbidden_hits(text, r):
    """-> Liste der Treffer verbotener Inhalte (private Infos, Gerüchte, Drama)."""
    hits = []
    low = (text or "").lower()
    for pat in r["verbotene_inhalte"]["muster"]:
        for m in re.finditer(pat, low):
            hits.append(m.group(0))
    return sorted(set(hits))


_QUOTE = re.compile(r"[„\"»«“]([^„\"»«“”]{4,200})[“”\"«»]")


def _norm(s):
    return re.sub(r"[^a-z0-9äöüß]+", " ", (s or "").lower()).strip()


def quote_problems(text, source_texts):
    """Zitate (Text in Anführungszeichen) müssen wörtlich in einer Quelle stehen."""
    src = " ".join(_norm(t) for t in source_texts)
    return [q for q in _QUOTE.findall(text or "") if _norm(q) and _norm(q) not in src]


_SPEAK = re.compile(r"\b(ich|mein|meine|meinen|wir|unser|unsere)\b", re.I)


def creator_speaks_problems(segments, creator_names):
    """Creator dürfen nie so dargestellt werden, als sprächen/empfählen sie selbst ("Papaplatte: Ich empfehle ...")."""
    probs = []
    for seg in segments:
        t = seg.get("text", "")
        for n in creator_names:
            if re.search(re.escape(n) + r"\s*[:–-]\s*[„\"]?\s*" + _SPEAK.pattern, t, re.I):
                probs.append(f"{n} wird als Sprecher dargestellt")
            if re.search(re.escape(n) + r"\s+(empfiehlt|rät|sagt euch|will, dass ihr)", t, re.I):
                probs.append(f"{n} wird als Empfehlender dargestellt")
    return probs


def image_allowed(img):
    """Bildquelle prüfen: eigene Grafik/Pressebild/lizenzfrei immer, fremdes Material nur mit dokumentierter Freigabe.
    img: {"art": "eigene_grafik"|"hersteller_pressebild"|"lizenzfrei"|"creator_material", "creator_id"?, "lizenz"?}"""
    r = load(check_changelog=False)
    art = img.get("art")
    if art in r["erlaubte_bildquellen_ohne_rechte"]:
        if art != "eigene_grafik" and not img.get("lizenz"):
            return False, "Lizenz/Quelle des Bildes fehlt"
        return True, "erlaubt"
    if art == "creator_material":
        return rights_for(img.get("creator_id"), img.get("nutzung", "short_bild"))
    return False, f"Bildquelle '{art}' nicht erlaubt"


def rights_for(creator_id, nutzung, at=None):
    data = load_json(path("config", "rights.json")) or {}
    at = at or now_utc()
    for g in data.get("grants", []):
        if g.get("creator_id") != creator_id or g.get("revoked"):
            continue
        missing = [k for k in ("holder", "evidence", "granted_at", "nutzungen") if not g.get(k)]
        if missing:
            return False, "Freigabe unvollständig: " + ", ".join(missing)
        if nutzung not in g["nutzungen"]:
            return False, f"Freigabe deckt '{nutzung}' nicht ab"
        exp = parse_iso(g.get("expires_at"))
        if exp and exp <= at:
            return False, "Freigabe abgelaufen"
        return True, "freigegeben"
    return False, "keine dokumentierte Freigabe"


def affiliate_ok(description, links, r):
    """Affiliate-Links nur mit Kennzeichnung „Werbung“ direkt davor."""
    for l in links or []:
        if l in description:
            idx = description.index(l)
            if r["affiliate_kennzeichnung"].lower() not in description[max(0, idx - 80):idx].lower():
                return False
    return True


def template_rotation_ok(history, template_key, r):
    """Keine identischen Vorlagen hintereinander."""
    n = int(r["vorlagen_rotation_max_gleich_hintereinander"])
    last = [h.get("vorlage") for h in history[-n:]]
    return not (len(last) == n and all(x == template_key for x in last))


def as_json_summary(r):
    return json.dumps({k: v for k, v in r.items() if not k.startswith("_")}, ensure_ascii=False)
