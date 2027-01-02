"""Gesamtablauf eines Laufs: Themen → Recherche → Skript → Faktencheck → Grafik/Stimme/Schnitt → Prüfung → Upload."""
import json
import logging
import os
from datetime import timedelta

from . import (factcheck, feeds, graphics, learn, metadata, outbox, quality, render, report, research, rules, script, shops,
               topics, youtube)
from .state import State, log_sources
from .util import path, now_utc, iso, day_key, stable_id, parse_iso, NewsError, save_json

log = logging.getLogger("news")


def collect(cfg, state):
    items, feed_report = feeds.fetch_feeds(cfg, log)
    channels = {}
    if cfg["_sources"].get("youtube_api", {}).get("erlaubt"):
        try:
            channels = youtube.channel_data(cfg, state, log)
        except NewsError as e:
            log.warning("YouTube-API: %s %s", e, f"({e.hint})" if e.hint else "")
    shop_pages = shops.fetch(cfg, log)
    return items, channels, shop_pages, feed_report


def expire_drafts(state, cfg):
    frist = timedelta(hours=cfg["_rules"]["freigabe_frist_h"])
    n = 0
    for s in state.data["shorts"].values():
        if s.get("status") == "entwurf" and now_utc() - (parse_iso(s.get("erstellt")) or now_utc()) > frist:
            s["status"] = "verworfen"
            s["grund"] = "keine Freigabe innerhalb von 24 h"
            n += 1
    return n


def produce(topic, quellen, cfg, state, trocken=False):
    """Ein Short aus einem Thema. -> short-Eintrag (Status fertig/entwurf) oder NewsError mit Grund."""
    creator_names = [c["name"] for c in cfg["_creators"]]
    hist = state.template_history()
    sid = stable_id("n", topic["id"], day_key())
    skr, engine, struktur, tonlage = script.generate(topic, quellen, cfg, state.recent_scripts(),
                                                      [state.data["shorts"].get(h["short_id"], {}) for h in hist[-1:]],
                                                      sid, log, creator_names)
    fc = factcheck.check(skr, quellen, cfg, log)
    if not fc["ok"]:
        raise NewsError("Faktencheck: " + "; ".join(fc["probleme"][:5]))
    return build_video(sid, topic, skr, quellen, cfg, state, fc, engine, struktur, tonlage)


def build_video(sid, topic, skr, quellen, cfg, state, fc, engine, struktur, tonlage):
    hist = state.template_history()
    tpl = graphics.choose_template(hist, sid)
    workdir = path("output", sid)
    os.makedirs(workdir, exist_ok=True)
    mp4 = os.path.join(workdir, f"{sid}.mp4")
    info, voice_engine, total = render.render(cfg, skr, quellen, tpl, topic["format"], os.path.join(workdir, "arbeit"), mp4, log, seed=sid)
    vorschau = graphics.preview_png(skr, quellen, tpl, topic["format"], os.path.join(workdir, "vorschau.jpg"), seed=sid)
    meta = metadata.build(skr, topic, quellen, cfg)
    with open(os.path.join(workdir, "metadaten.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)
    with open(os.path.join(workdir, "skript.json"), "w", encoding="utf-8") as f:
        json.dump(skr, f, ensure_ascii=False, indent=1)
    q = quality.check(cfg, info, skr, fc, metadata.validate(meta, quellen, cfg), hist, tpl["key"],
                      [{"art": "eigene_grafik"}])
    modus = cfg["veroeffentlichung"]["modus"]
    entry = {
        "id": sid, "tag": day_key(), "erstellt": iso(now_utc()), "format": topic["format"], "creator": topic["creator"],
        "thema_id": topic["id"], "titel": meta["youtube_shorts"]["titel"], "video": os.path.relpath(mp4, path()),
        "vorschau": os.path.relpath(vorschau, path()), "dauer_s": q["dauer_s"], "vorlage": tpl["key"],
        "struktur": struktur, "tonlage": tonlage, "dopamin_loop": bool(skr.get("loop_satz")), "skript_engine": engine, "stimme": voice_engine,
        "skript_text": script.speech_text(skr), "skript_segmente": [f"[{s['rolle']}] {s['text']}" for s in skr["segmente"]],
        "skript": skr, "quellen": [{k: x[k] for k in ("id", "herausgeber", "titel", "url", "text", "typ")} for x in quellen],
        "faktencheck": {"ok": fc["ok"], "engine": fc.get("engine"), "probleme": fc["probleme"]},
        "pruefung": q, "status": ("fertig" if modus == "automatisch" else "entwurf") if q["ok"] else "pruefung_fehlgeschlagen"}
    return entry, tpl


def run(cfg, trocken=False, max_shorts=None, nur_format=None):
    """-> (exit_code, zusammenfassung)"""
    if cfg.get("notaus"):
        return 0, "Notaus aktiv (config/news.json) – nichts getan."
    if trocken:
        os.environ["NEWS_TROCKEN"] = "1"
    state = State(trocken=trocken)
    try:
        outbox.abholen(state)
    except Exception as e:  # noqa: BLE001 – Statusabgleich ist nicht kritisch
        log.info("Upload-Status nicht abrufbar: %s", e)
    expired = expire_drafts(state, cfg)
    today = len(state.shorts_today())
    remaining = min(max_shorts or cfg["shorts_pro_lauf_max"], cfg["shorts_pro_tag_max"] - today)
    summary = {"start": iso(now_utc()), "trocken": trocken, "abgelaufene_entwuerfe": expired, "shorts": [], "verworfen": []}
    if remaining <= 0:
        summary["ergebnis"] = f"Tagesziel erreicht ({today} Shorts heute)."
        _finish(state, cfg, summary, trocken)
        return 0, summary["ergebnis"]
    items, channels, shop_pages, feed_report = collect(cfg, state)
    summary["quellen"] = feed_report
    weights = learn.format_weights(state, cfg)
    cands, skipped = topics.candidates(cfg, state, items, channels, shop_pages, weights)
    for name, ch in channels.items():
        state.record_stats(name, {"abos": ch.get("abos"), "aufrufe": ch.get("aufrufe"), "videos": ch.get("videos_anzahl")})
    if nur_format:
        cands = [c for c in cands if c["format"] == nur_format]
    log.info("%d Themen-Kandidaten (%d übersprungen)", len(cands), len(skipped))
    produced, exit_code = [], 0
    for topic in cands[:cfg["themen"]["max_kandidaten_je_lauf"]]:
        if len(produced) >= remaining:
            break
        log.info("Thema: %s [%s, Score %.3f]", topic["titel"], topic["format"], topic["score"])
        quellen, pubs, grund = research.build(topic, items, channels, cfg)
        if grund:
            state.mark_topic(topic, "verworfen", grund)
            summary["verworfen"].append(f"{topic['titel']}: {grund}")
            log.info("  verworfen: %s", grund)
            continue
        try:
            entry, tpl = produce(topic, quellen, cfg, state, trocken)
        except NewsError as e:
            state.mark_topic(topic, "verworfen", str(e))
            summary["verworfen"].append(f"{topic['titel']}: {e}")
            log.info("  verworfen: %s", e)
            continue
        state.data["shorts"][entry["id"]] = entry
        state.add_template(entry["id"], tpl["key"])
        state.mark_topic(topic, "produziert" if entry["pruefung"]["ok"] else "verworfen",
                         "" if entry["pruefung"]["ok"] else "; ".join(entry["pruefung"]["probleme"]))
        log_sources(entry["id"], entry["format"], entry["creator"], entry["titel"], quellen, entry["status"])
        if not entry["pruefung"]["ok"]:
            exit_code = 3
            summary["verworfen"].append(f"{entry['titel']}: Qualitätsprüfung – {'; '.join(entry['pruefung']['probleme'])}")
            continue
        produced.append(entry["id"])
        summary["shorts"].append({"id": entry["id"], "titel": entry["titel"], "dauer_s": entry["dauer_s"],
                                  "format": entry["format"], "creator": entry["creator"], "status": entry["status"]})
    if produced and not trocken and cfg["veroeffentlichung"]["modus"] == "automatisch":
        outbox.bereitstellen(state, produced, cfg, log)
        for s in summary["shorts"]:
            s["status"] = "upload_beauftragt"
    if not produced and exit_code == 0:
        summary["ergebnis"] = "Nichts zu tun – kein Thema hat Quellen- und Faktencheck bestanden." if cands else \
            "Nichts zu tun – keine neuen Themen."
    else:
        summary["ergebnis"] = f"{len(produced)} Short(s) erstellt."
    _finish(state, cfg, summary, trocken)
    return exit_code, summary["ergebnis"]


def _finish(state, cfg, summary, trocken):
    state.add_run({k: v for k, v in summary.items() if k != "quellen"})
    state.prune()
    if not trocken:
        report.write(state, cfg)
        url = report.evening_issue(state, cfg, log)
        if url:
            summary["bericht_issue"] = url
    state.save()
    if trocken:
        save_json(path("output", "trockenlauf.json"), summary)


def approve(cfg, short_id, meinung=None):
    """Modus „freigabe“: Entwurf freigeben, optional mit 1 Satz eigener Meinung des Eigentümers (wird eingebaut)."""
    state = State()
    s = state.data["shorts"].get(short_id)
    if not s:
        raise NewsError(f"Short {short_id} unbekannt.")
    if s.get("status") != "entwurf":
        raise NewsError(f"Short {short_id} ist nicht im Status „entwurf“ (aktuell: {s.get('status')}).")
    if meinung:
        meinung = " ".join(str(meinung).split())
        if len(meinung.split()) > 25 or "." in meinung.rstrip(".!?"):
            raise NewsError("Bitte genau einen kurzen Satz (max. 25 Wörter).")
        hits = rules.forbidden_hits(meinung, cfg["_rules"])
        if hits:
            raise NewsError("Meinungssatz enthält verbotene Inhalte: " + ", ".join(hits))
        skr = json.loads(json.dumps(s["skript"]))
        skr["segmente"].insert(len(skr["segmente"]) - 1, {"rolle": "einordnung", "text": meinung, "quellen": [],
                                                           "grafik": {"typ": "fakt", "text": "Unsere Meinung"}})
        a = factcheck.stage_a(skr, s["quellen"], cfg)
        if a:
            raise NewsError("Meinungssatz enthält unbelegte Zahlen/Namen: " + "; ".join(a))
        topic = {"id": s["thema_id"], "format": s["format"], "creator": s["creator"]}
        entry, tpl = build_video(short_id, topic, skr, s["quellen"], cfg, state, {"ok": True, **s["faktencheck"]},
                                 s["skript_engine"], s["struktur"], s["tonlage"])
        if not entry["pruefung"]["ok"]:
            raise NewsError("Mit Meinungssatz nicht bestanden: " + "; ".join(entry["pruefung"]["probleme"]))
        entry["meinung"] = meinung
        state.data["shorts"][short_id] = entry
        state.add_template(short_id, tpl["key"])
    state.data["shorts"][short_id]["status"] = "freigegeben"
    outbox.bereitstellen(state, [short_id], cfg, log)
    state.save()
    return state.data["shorts"][short_id]
