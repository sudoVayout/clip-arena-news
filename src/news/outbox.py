"""Übergabe an den Upload-Workflow (GitHub Actions) über den Zweig `outbox` (übernommen aus clip-arena-recap).

bereitstellen(): baut einen eigenständigen Commit (Workflow + Upload-Skript + Videos + auftrag.json) und schiebt ihn
auf `outbox` (Force-Push: der Zweig hält nur die letzten Aufträge, das Repo wächst nicht mit jedem Video).
Ein vorhandenes ergebnis.json wird übernommen, damit nichts doppelt hochgeladen wird.
abholen(): liest outbox/ergebnis.json und trägt YouTube-ID/Status in data/state.json ein.
Zugangsdaten liegen nur als GitHub-Secrets im Repo clip-arena-news (YT_UPLOAD_*), nie im Code.
"""
import json
import os
import shutil
import subprocess
import tempfile
import time

from .util import path, NewsError, now_utc, iso

BRANCH = "outbox"
KEEP = 6


def _git(*args, cwd=None, check=True):
    p = subprocess.run(["git", *args], cwd=cwd or path(), capture_output=True, text=True)
    if check and p.returncode != 0:
        raise NewsError(f"git {' '.join(args[:2])} fehlgeschlagen: {p.stderr.strip()[-300:]}")
    return p.stdout


def _remote_ergebnis():
    if subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", f"+{BRANCH}:refs/remotes/origin/{BRANCH}"],
                      cwd=path(), capture_output=True).returncode != 0:
        return None
    p = subprocess.run(["git", "show", f"origin/{BRANCH}:outbox/ergebnis.json"], cwd=path(), capture_output=True, text=True)
    return json.loads(p.stdout) if p.returncode == 0 and p.stdout.strip() else None


def _remote_auftrag(tmp_out):
    p = subprocess.run(["git", "show", f"origin/{BRANCH}:outbox/auftrag.json"], cwd=path(), capture_output=True, text=True)
    if p.returncode != 0 or not p.stdout.strip():
        return []
    keep = []
    for v in json.loads(p.stdout).get("videos", [])[-KEEP:]:
        q = subprocess.run(["git", "show", f"origin/{BRANCH}:outbox/{v['datei']}"], cwd=path(), capture_output=True)
        if q.returncode == 0 and len(q.stdout) > 1000:
            with open(os.path.join(tmp_out, v["datei"]), "wb") as f:
                f.write(q.stdout)
            keep.append(v)
    return keep


def _push(tmp, msg):
    url = _git("remote", "get-url", "origin").strip()
    _git("init", "-q", "-b", BRANCH, cwd=tmp)
    _git("add", "-A", cwd=tmp)
    _git("-c", "user.name=clip-arena-news", "-c", "user.email=news@users.noreply.github.com", "commit", "-q", "-m", msg, cwd=tmp)
    for attempt in range(4):
        p = subprocess.run(["git", "push", "-q", "-f", url, f"HEAD:refs/heads/{BRANCH}"], cwd=tmp, capture_output=True, text=True)
        if p.returncode == 0:
            return
        if attempt == 3:
            raise NewsError(f"Push auf {BRANCH} fehlgeschlagen: {p.stderr.strip()[-300:]}")
        time.sleep(2 ** (attempt + 1))


def _auftrag_schreiben(neu=None, msg="Auftrag"):
    alt_erg = _remote_ergebnis() or {"videos": {}}
    tmp = tempfile.mkdtemp(prefix="outbox-")
    try:
        out = os.path.join(tmp, "outbox")
        os.makedirs(out)
        os.makedirs(os.path.join(tmp, ".github", "workflows"))
        shutil.copy(path("tools", "outbox", "upload.yml"), os.path.join(tmp, ".github", "workflows", "upload.yml"))
        shutil.copy(path("tools", "outbox", "youtube_upload.py"), os.path.join(out, "youtube_upload.py"))
        videos = _remote_auftrag(out)
        for v, mp4 in (neu or []):
            shutil.copy(mp4, os.path.join(out, v["datei"]))
            videos = [x for x in videos if x["recap_id"] != v["recap_id"]] + [v]
        videos = videos[-KEEP:]
        for f in os.listdir(out):
            if f.endswith(".mp4") and f not in {v["datei"] for v in videos}:
                os.remove(os.path.join(out, f))
        with open(os.path.join(out, "auftrag.json"), "w", encoding="utf-8") as f:
            json.dump({"erstellt": iso(now_utc()), "videos": videos}, f, ensure_ascii=False, indent=1)
        with open(os.path.join(out, "ergebnis.json"), "w", encoding="utf-8") as f:
            json.dump(alt_erg, f, ensure_ascii=False, indent=1)
        _push(tmp, msg)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def bereitstellen(state, short_ids, cfg, log=None):
    nach = cfg["veroeffentlichung"]["youtube_oeffentlich_nach_min"]
    neu = []
    for sid in short_ids:
        s = state.data["shorts"].get(sid)
        if not s:
            raise NewsError(f"Short {sid} unbekannt")
        if not s.get("pruefung", {}).get("ok") or not s.get("faktencheck", {}).get("ok"):
            raise NewsError(f"Short {sid} hat Prüfung/Faktencheck nicht bestanden – wird nicht hochgeladen.")
        mp4 = path(s["video"])
        meta_p = os.path.join(os.path.dirname(mp4), "metadaten.json")
        if not os.path.exists(mp4) or not os.path.exists(meta_p):
            raise NewsError(f"Video/Metadaten zu {sid} fehlen lokal ({s['video']}).")
        if os.path.getsize(mp4) > 95 * 1024 * 1024:
            raise NewsError(f"Video {sid} ist größer als 95 MB (GitHub-Grenze 100 MB).")
        with open(meta_p, encoding="utf-8") as f:
            meta = json.load(f)
        # Feldname recap_id bleibt, damit das übernommene Upload-Skript unverändert funktioniert
        neu.append(({"recap_id": sid, "datei": f"{sid}.mp4", "youtube": meta["youtube_shorts"],
                     "quelle": [q["url"] for q in meta.get("quellen", [])], "oeffentlich_nach_min": nach}, mp4))
    _auftrag_schreiben(neu=neu, msg=f"Upload-Auftrag: {', '.join(short_ids)}")
    for sid in short_ids:
        state.data["shorts"][sid]["youtube"] = {"status": "upload_beauftragt", "am": iso(now_utc())}
    if log:
        log.info("Upload beauftragt (Zweig %s): %s", BRANCH, ", ".join(short_ids))


def abholen(state):
    erg = _remote_ergebnis()
    if not erg:
        return {}
    out = {}
    for sid, e in erg.get("videos", {}).items():
        s = state.data["shorts"].get(sid)
        if not s:
            continue
        yt = s.setdefault("youtube", {})
        if e.get("youtube_id"):
            status = {"public": "oeffentlich", "unlisted": "nicht_gelistet"}.get(e.get("privacy")) or \
                ("geplant_oeffentlich" if e.get("oeffentlich_ab") else "privat_hochgeladen")
            yt.update(status=status, youtube_id=e["youtube_id"], url=e.get("url"), privacy=e.get("privacy"),
                      oeffentlich_ab=e.get("oeffentlich_ab"), hochgeladen_am=e.get("hochgeladen_am"))
        elif e.get("fehler"):
            yt.update(status="upload_fehler", fehler=e["fehler"])
        out[sid] = yt
    return out
