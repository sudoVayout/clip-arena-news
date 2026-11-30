"""Tagesbericht (data/berichte/JJJJ-MM-TT.md) und abends ein Info-Issue im Repo clip-arena-news.

Im Modus „automatisch“ ist der Bericht nur zur Information (keine Freigabe nötig). Im Modus „freigabe“ enthält er
die Entwürfe mit Skript, Quellen und Vorschau; freigegeben wird mit `bin/clip-arena-news freigeben <id>`.
"""
import json
import os
import subprocess

from . import learn
from .util import path, day_key, now_utc, BERLIN

REPO = "sudoVayout/clip-arena-news"


def build(state, cfg, day=None):
    day = day or day_key()
    shorts = [s for s in state.data["shorts"].values() if s.get("tag") == day]
    themen = [t for t in state.data["themen"].values() if (t.get("am") or "")[:10] == day or t.get("am", "").startswith(day)]
    modus = cfg["veroeffentlichung"]["modus"]
    L = [f"# Clip Arena News – Bericht {day}", "",
         f"Modus: **{modus}**" + (" (keine Freigabe nötig – nur zur Info)" if modus == "automatisch" else
                                  " – Entwürfe ohne Freigabe werden nach 24 h verworfen"), ""]
    if not shorts:
        L.append("Heute ist kein Short entstanden.")
    for s in sorted(shorts, key=lambda x: x.get("erstellt", "")):
        yt = s.get("youtube", {})
        L += [f"## {s['titel']}", f"- ID: `{s['id']}` · Format: {s['format']} · Creator: {s.get('creator')} · Dauer: {s.get('dauer_s')} s",
              f"- Status: **{s.get('status')}**" + (f" · YouTube: {yt.get('url')} ({yt.get('status')})" if yt.get("url") else
                                                     (f" · YouTube: {yt.get('status')}" if yt else "")),
              f"- Vorlage: {s.get('vorlage')} · Struktur: {s.get('struktur')} · Faktencheck: "
              f"{'bestanden' if s.get('faktencheck', {}).get('ok') else 'NICHT bestanden'}",
              "", "**Skript**", ""]
        L += [f"> {x}" for x in s.get("skript_segmente", [])]
        L += ["", "**Quellen**", ""] + [f"- [{q['id']}] {q['herausgeber']}: {q['url']}" for q in s.get("quellen", [])]
        if s.get("vorschau"):
            L += ["", f"Vorschau (lokal im Lauf): `{s['vorschau']}`"]
        L.append("")
    verworfen = [t for t in themen if t.get("status") == "verworfen"]
    if verworfen:
        L += ["## Verworfene Themen", ""] + [f"- {t.get('titel')} ({t.get('format')}): {t.get('grund')}" for t in verworfen[:15]]
        L.append("")
    s, analytics = learn.summary(state, cfg)
    if s["format"]:
        L += ["## Was funktioniert (Messung)", ""]
        for g in ("format", "vorlage_layout", "struktur"):
            for k, v in sorted(s[g].items(), key=lambda kv: -kv[1]["score"]):
                L.append(f"- {g} **{k}**: {v['n']} Shorts, Ø {v['aufrufe_schnitt']} Aufrufe, Bindung {v['bindung_schnitt'] or '–'} %")
        if analytics and analytics != "ok":
            L.append(f"- Hinweis: {analytics}")
        L.append("")
    return "\n".join(L) + "\n"


def write(state, cfg, day=None):
    day = day or day_key()
    p = path("data", "berichte", f"{day}.md")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(build(state, cfg, day))
    return p


def evening_issue(state, cfg, log, day=None):
    """Abends einmal pro Tag ein Info-Issue anlegen (gh api). Schlägt das fehl, bleibt der Bericht als Datei."""
    if not cfg["bericht"].get("issue_abends"):
        return None
    now = now_utc().astimezone(BERLIN)
    if now.strftime("%H:%M") < cfg["bericht"]["abend_ab_lokal"]:
        return None
    day = day or day_key()
    done = state.data.setdefault("issues", {})
    if done.get(day):
        return done[day]
    body = build(state, cfg, day)[:60000] + "\n---\n_Automatisch erstellt von Clip Arena News (Claude Code)._\n"
    p = subprocess.run(["gh", "api", f"repos/{REPO}/issues", "-X", "POST", "-f", f"title=Clip Arena News – Bericht {day}",
                        "-f", f"body={body}"], capture_output=True, text=True)
    if p.returncode != 0:
        log.warning("Bericht-Issue nicht angelegt: %s", (p.stderr or p.stdout).strip()[-200:])
        return None
    url = json.loads(p.stdout).get("html_url")
    done[day] = url
    return url
