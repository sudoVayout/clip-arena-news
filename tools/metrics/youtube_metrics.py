"""Misst Aufrufe und Zuschauerbindung der hochgeladenen Shorts (läuft täglich in GitHub Actions auf main).

- Aufrufe/Likes/Kommentare: YouTube Data API v3 (videos.list, 1 Einheit je 50 Videos).
- Zuschauerbindung (durchschnittlich angesehener Anteil/Dauer): YouTube Analytics API. Braucht beim Upload-Zugang
  die Berechtigung yt-analytics.readonly – fehlt sie, wird nur „Berechtigung fehlt“ vermerkt (kein Fehler).
Zugangsdaten nur aus GitHub-Secrets. Nur Standardbibliothek. Kosten: 0 €.
Schreibt data/metriken.json.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "outbox"))
from youtube_upload import access_token  # noqa: E402

VIDEOS = "https://www.googleapis.com/youtube/v3/videos"
REPORTS = "https://youtubeanalytics.googleapis.com/v2/reports"


def _get(url, tok):
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {tok}"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def main(state_path="data/state.json", out_path="data/metriken.json"):
    state = json.load(open(state_path, encoding="utf-8"))
    ids = {s["youtube"]["youtube_id"]: sid for sid, s in state.get("shorts", {}).items()
           if s.get("youtube", {}).get("youtube_id")}
    out = json.load(open(out_path, encoding="utf-8")) if os.path.exists(out_path) else {"videos": {}}
    if not ids:
        print("Noch keine hochgeladenen Shorts.")
        return 0
    tok, scope = access_token()
    vids = list(ids)
    for i in range(0, len(vids), 50):
        q = urllib.parse.urlencode({"part": "statistics,status", "id": ",".join(vids[i:i + 50])})
        for it in _get(f"{VIDEOS}?{q}", tok).get("items", []):
            st = it.get("statistics", {})
            e = out["videos"].setdefault(ids[it["id"]], {})
            e.update(youtube_id=it["id"], aufrufe=int(st.get("viewCount", 0)), likes=int(st.get("likeCount", 0)),
                     kommentare=int(st.get("commentCount", 0)), privacy=it.get("status", {}).get("privacyStatus"),
                     gemessen=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    out["analytics"] = "ok"
    try:
        q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": "2026-01-01", "endDate": time.strftime("%Y-%m-%d"),
                                    "metrics": "views,averageViewDuration,averageViewPercentage", "dimensions": "video",
                                    "filters": "video==" + ",".join(vids[:200]), "maxResults": 200})
        rep = _get(f"{REPORTS}?{q}", tok)
        cols = [c["name"] for c in rep.get("columnHeaders", [])]
        for row in rep.get("rows", []):
            d = dict(zip(cols, row))
            if d.get("video") in ids:
                e = out["videos"].setdefault(ids[d["video"]], {})
                e.update(bindung_prozent=round(float(d.get("averageViewPercentage", 0)), 1),
                         schnitt_dauer_s=round(float(d.get("averageViewDuration", 0)), 1))
    except urllib.error.HTTPError as e:
        out["analytics"] = f"Berechtigung fehlt oder nicht verfügbar (HTTP {e.code}) – nur Aufrufe gemessen"
    out["stand"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    out["scope"] = scope
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    print(f"{len(out['videos'])} Shorts gemessen; Analytics: {out['analytics']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
