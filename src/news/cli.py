"""Befehle (für Laien): bin/clip-arena-news <befehl>

  check                Einrichtung und Regeln prüfen
  themen               aktuelle Themen-Kandidaten anzeigen (erzeugt nichts)
  run [--trocken]      einen Lauf ausführen (Trockenlauf: kein Upload, nichts gespeichert)
  produktion [...]     wie run, für den geplanten Lauf (tools/produktion.sh)
  status               letzte Shorts und Läufe
  upload-status        YouTube-Status der hochgeladenen Shorts abholen
  freigeben <id> [--meinung "Ein Satz."]   (nur Modus „freigabe“)
  bericht              Tagesbericht schreiben
  fingerabdruck        Regel-Fingerabdruck für docs/CHANGELOG-RULES.md anzeigen
"""
import argparse
import logging
import os
import shutil
import sys

from . import config, rules
from .util import NewsError, path


def _setup_log(verbose=True):
    logging.basicConfig(level=logging.INFO if verbose else logging.WARNING, format="%(asctime)s %(message)s",
                        datefmt="%H:%M:%S", stream=sys.stdout)


def cmd_check(cfg):
    ok = True

    def line(good, text, hint=""):
        nonlocal ok
        ok &= good
        print(("✅ " if good else "❌ ") + text + (f"  → {hint}" if hint and not good else ""))

    line(rules.changelog_ok(), f"Regeln unverändert bzw. im CHANGELOG eingetragen (Fingerabdruck {rules.fingerprint()})")
    line(bool(shutil.which("ffmpeg")), "ffmpeg installiert", "apt-get install -y ffmpeg")
    line(bool(shutil.which("claude")), "Claude Code (claude -p) vorhanden", "Claude Code installieren/anmelden")
    try:
        import PIL  # noqa: F401
        line(True, "Pillow (Grafiken)")
    except ImportError:
        line(False, "Pillow (Grafiken)", "bash tools/setup.sh")
    try:
        import faster_whisper  # noqa: F401
        line(True, "faster-whisper (Untertitel-Timing)")
    except ImportError:
        print("⚠️  faster-whisper fehlt – Untertitel werden gleichmäßig verteilt (bash tools/setup.sh)")
    cb = os.path.exists(path(cfg["stimme"]["chatterbox"]["python"]))
    print(("✅ " if cb else "⚠️  ") + "Chatterbox (Hauptstimme)" + ("" if cb else " fehlt – Ersatzstimme Qwen3/Piper wird genutzt (bash tools/setup.sh)"))
    q = cfg["stimme"]["qwen"]["python"]
    line(os.path.exists(path(q)) or shutil.which("piper") is not None or _has_piper(),
         "Stimme (Qwen3-TTS oder Piper)", "bash tools/setup.sh")
    line(os.path.exists(path(cfg["stimme"]["chatterbox"]["referenz"])), f"Kanal-Stimme {cfg['stimme']['chatterbox']['referenz']}")
    line(all(os.path.exists(path("assets", "moderator", f"{p}.png")) for p in cfg["schnitt"]["moderator"]["posen"]),
         "Moderator-Figur (5 Posen)")
    feeds = [f["name"] for f in cfg["_sources"]["feeds"] if f.get("erlaubt")]
    print(f"ℹ️  Zugelassene Feeds: {', '.join(feeds)}")
    print(f"ℹ️  Modus: {cfg['veroeffentlichung']['modus']} · Notaus: {'AN' if cfg.get('notaus') else 'aus'} · "
          f"Formate aktiv: {', '.join(k for k, v in cfg['formate'].items() if v.get('aktiv'))}")
    return 0 if ok else 1


def _has_piper():
    try:
        import piper  # noqa: F401
        return True
    except ImportError:
        return False


def cmd_themen(cfg):
    from . import learn, pipeline, topics
    from .state import State
    state = State(trocken=True)
    os.environ["NEWS_TROCKEN"] = "1"
    items, channels, shop_pages, rep = pipeline.collect(cfg, state)
    for r in rep:
        print("•", r)
    cands, skipped = topics.candidates(cfg, state, items, channels, shop_pages, learn.format_weights(state, cfg))
    print(f"\n{len(cands)} Kandidaten:")
    for t in cands[:15]:
        print(f"  {t['score']:.3f}  [{t['format']}] {t['creator']}: {t['titel'][:80]}  ({', '.join(t['herausgeber'])})")
    for t, why in skipped[:10]:
        print(f"  übersprungen: {t['titel'][:70]} – {why}")
    return 0


def cmd_status(cfg):
    from .state import State
    st = State()
    shorts = sorted(st.data["shorts"].values(), key=lambda s: s.get("erstellt", ""), reverse=True)[:10]
    for s in shorts:
        yt = s.get("youtube", {})
        print(f"{s['erstellt'][:16]}  {s['id']}  {s['status']:<22} {s['titel'][:50]}  {yt.get('url') or yt.get('status') or ''}")
    for r in st.data["runs"][-5:]:
        print(f"Lauf {r.get('start')}: {r.get('ergebnis')}")
    return 0


def cmd_upload_status(cfg):
    from . import outbox
    from .state import State
    st = State()
    res = outbox.abholen(st)
    st.save()
    for sid, yt in res.items():
        print(f"{sid}: {yt.get('status')} {yt.get('url') or yt.get('fehler') or ''}")
    if not res:
        print("Noch keine Upload-Ergebnisse.")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="clip-arena-news", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("themen")
    for name in ("run", "produktion"):
        p = sub.add_parser(name)
        p.add_argument("--trocken", action="store_true")
        p.add_argument("--max", type=int)
        p.add_argument("--format", choices=["pc_check", "creator_news"])
    sub.add_parser("status")
    sub.add_parser("upload-status")
    p = sub.add_parser("freigeben")
    p.add_argument("short_id")
    p.add_argument("--meinung")
    sub.add_parser("bericht")
    sub.add_parser("fingerabdruck")
    a = ap.parse_args(argv)
    _setup_log()
    try:
        if a.cmd == "fingerabdruck":
            print(f"Fingerabdruck: {rules.fingerprint()}")
            return 0
        cfg = config.load()
        if a.cmd == "check":
            return cmd_check(cfg)
        if a.cmd == "themen":
            return cmd_themen(cfg)
        if a.cmd in ("run", "produktion"):
            from . import pipeline
            code, msg = pipeline.run(cfg, trocken=a.trocken, max_shorts=a.max, nur_format=a.format)
            print(("✅ " if code == 0 else "⚠️ ") + msg)
            return code
        if a.cmd == "status":
            return cmd_status(cfg)
        if a.cmd == "upload-status":
            return cmd_upload_status(cfg)
        if a.cmd == "freigeben":
            from . import pipeline
            s = pipeline.approve(cfg, a.short_id, a.meinung)
            print(f"✅ Freigegeben: {s['titel']} – Upload beauftragt (privat, danach automatisch öffentlich).")
            return 0
        if a.cmd == "bericht":
            from . import report
            from .state import State
            print(report.write(State(), cfg))
            return 0
    except NewsError as e:
        print(f"❌ {e}")
        if e.hint:
            print(f"   Tipp: {e.hint}")
        return 2
    return 1
