"""Lädt Clip-Arena-News-Shorts PRIVAT zu YouTube hoch (läuft in GitHub Actions auf dem Zweig `outbox`).

Liest outbox/auftrag.json, lädt jedes Video mit status.privacyStatus=private über die offizielle YouTube Data API v3
(resumable upload) hoch und schreibt outbox/ergebnis.json. Zugangsdaten nur aus den GitHub-Secrets
YT_UPLOAD_CLIENT_ID / YT_UPLOAD_CLIENT_SECRET / YT_UPLOAD_REFRESH_TOKEN – nie im Repo, nie im Log.
Nur Standardbibliothek. Kosten: 0 € (YouTube-Kontingent: 1.600 Einheiten je Upload von 10.000/Tag).
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status"
VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"


def _req(url, data=None, headers=None, method=None):
    req = urllib.request.Request(url, data=data, headers=headers or {}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return r.status, r.read().decode("utf-8", "replace"), dict(r.headers)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        raise RuntimeError(f"HTTP {e.code} bei {url.split('?')[0]}: {body[:500]}") from None


def access_token():
    env = {k: os.environ.get(k, "").strip() for k in ("YT_UPLOAD_CLIENT_ID", "YT_UPLOAD_CLIENT_SECRET", "YT_UPLOAD_REFRESH_TOKEN")}
    missing = [k for k, v in env.items() if not v]
    if missing:
        raise RuntimeError("GitHub-Secrets fehlen: " + ", ".join(missing))
    data = urllib.parse.urlencode({"client_id": env["YT_UPLOAD_CLIENT_ID"], "client_secret": env["YT_UPLOAD_CLIENT_SECRET"],
                                   "refresh_token": env["YT_UPLOAD_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    _, txt, _ = _req(TOKEN_URL, data=data, headers={"Content-Type": "application/x-www-form-urlencoded"})
    tok = json.loads(txt)
    print("::add-mask::" + tok["access_token"])
    return tok["access_token"], tok.get("scope", "")


def upload(tok, path, meta, oeffentlich_nach_min=None):
    size = os.path.getsize(path)
    body = {"snippet": {"title": meta["titel"][:100], "description": meta["beschreibung"][:4900],
                        "tags": meta.get("tags", [])[:15], "categoryId": str(meta.get("kategorie", "20")),
                        "defaultLanguage": "de", "defaultAudioLanguage": "de"},
            "status": {"privacyStatus": "private", "selfDeclaredMadeForKids": False, "embeddable": True}}
    if oeffentlich_nach_min:
        # YouTube-Planung: bleibt privat und wird von YouTube selbst zum Zeitpunkt öffentlich geschaltet
        t = time.gmtime(time.time() + float(oeffentlich_nach_min) * 60)
        body["status"]["publishAt"] = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", t)
    _, _, h = _req(UPLOAD_URL, data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
        "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)})
    loc = h.get("Location") or h.get("location")
    if not loc:
        raise RuntimeError("Keine Upload-Adresse von YouTube erhalten")
    with open(path, "rb") as f:
        _, txt, _ = _req(loc, data=f.read(), method="PUT", headers={"Authorization": f"Bearer {tok}", "Content-Type": "video/mp4"})
    return json.loads(txt)


def status(tok, vid):
    q = urllib.parse.urlencode({"part": "status,processingDetails", "id": vid})
    _, txt, _ = _req(f"{VIDEOS_URL}?{q}", headers={"Authorization": f"Bearer {tok}"})
    items = json.loads(txt).get("items", [])
    return items[0] if items else {}


def main(base="outbox"):
    auftrag = json.load(open(os.path.join(base, "auftrag.json"), encoding="utf-8"))
    erg_path = os.path.join(base, "ergebnis.json")
    ergebnis = json.load(open(erg_path, encoding="utf-8")) if os.path.exists(erg_path) else {"videos": {}}
    tok, scope = access_token()
    ok = True
    for v in auftrag.get("videos", []):
        rid = v["recap_id"]
        if ergebnis["videos"].get(rid, {}).get("youtube_id"):
            print(f"{rid}: bereits hochgeladen – übersprungen")
            continue
        try:
            res = upload(tok, os.path.join(base, v["datei"]), v["youtube"], v.get("oeffentlich_nach_min"))
            vid = res["id"]
            time.sleep(5)
            st = status(tok, vid).get("status", {})
            ergebnis["videos"][rid] = {"youtube_id": vid, "url": f"https://youtube.com/shorts/{vid}",
                                       "privacy": st.get("privacyStatus"), "upload_status": st.get("uploadStatus"),
                                       "oeffentlich_ab": st.get("publishAt"),
                                       "hochgeladen_am": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            print(f"{rid}: hochgeladen als PRIVAT → https://youtube.com/shorts/{vid} ({st.get('uploadStatus')}), "
                  f"öffentlich ab {st.get('publishAt') or '– (nur privat)'}")
        except Exception as e:  # noqa: BLE001 – Fehler je Video festhalten, Rest weiter
            ok = False
            ergebnis["videos"][rid] = {"fehler": str(e)[:600], "zeit": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
            print(f"{rid}: FEHLER {e}")
    # Tatsächlichen Status aller hochgeladenen Videos nachprüfen (privat / geplant / öffentlich)
    ids = [(rid, e["youtube_id"]) for rid, e in ergebnis["videos"].items() if e.get("youtube_id")]
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        q = urllib.parse.urlencode({"part": "status", "id": ",".join(v for _, v in chunk)})
        try:
            _, txt, _ = _req(f"{VIDEOS_URL}?{q}", headers={"Authorization": f"Bearer {tok}"})
            found = {it["id"]: it.get("status", {}) for it in json.loads(txt).get("items", [])}
        except Exception as e:  # noqa: BLE001
            print(f"Statusprüfung fehlgeschlagen: {e}")
            break
        for rid, vid in chunk:
            st = found.get(vid)
            e = ergebnis["videos"][rid]
            e["geprueft_am"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            if st is None:
                e["privacy"] = "nicht_gefunden"
            else:
                e["privacy"] = st.get("privacyStatus")
                e["upload_status"] = st.get("uploadStatus")
                if st.get("publishAt"):
                    e["oeffentlich_ab"] = st["publishAt"]
            print(f"{rid}: {vid} ist {e['privacy']}")
    ergebnis["scope"] = scope
    json.dump(ergebnis, open(erg_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
