"""Prüft eine Website, bevor sie als Quelle eingetragen wird: robots.txt (für den Clip-Arena-News-Abruf),
Text-und-Data-Mining-Vorbehalt (/.well-known/tdmrep.json, Hinweise in robots.txt) und Bot-Sperren (HTTP 403/429).
Die Nutzungsbedingungen/AGB muss zusätzlich ein Mensch lesen – das Skript zeigt nur Hinweise.

Aufruf: python3 tools/quellen_pruefen.py https://example.org/feed/ [weitere URLs …]
"""
import sys
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser

UA = "ClipArenaNews/0.1 (+private automation)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, r.read(400_000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, ""
    except Exception as e:  # noqa: BLE001
        return 0, str(e)


def check(url):
    p = urllib.parse.urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    st, robots = get(base + "/robots.txt")
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(robots.splitlines() if st == 200 else [])
    allowed = rp.can_fetch("ClipArenaNews", url) if st in (200, 404) else False
    tdm_st, tdm = get(base + "/.well-known/tdmrep.json")
    hints = [l.strip() for l in robots.splitlines() if any(k in l.lower() for k in ("tdm", "44b", "data mining", "content-signal", "permission", "genehmig"))]
    page_st, _ = get(url)
    print(f"\n{url}")
    print(f"  robots.txt: HTTP {st} → Abruf {'ERLAUBT' if allowed else 'NICHT erlaubt'}")
    print(f"  tdmrep.json: {'TDM-VORBEHALT: ' + tdm[:160] if tdm_st == 200 and 'reservation' in tdm else 'keiner (HTTP %s)' % tdm_st}")
    for h in hints[:6]:
        print(f"  Hinweis robots.txt: {h[:160]}")
    print(f"  Seite selbst: HTTP {page_st}" + ("  → BOT-SPERRE, nicht verwenden" if page_st in (401, 403, 429) else ""))
    ok = allowed and not (tdm_st == 200 and "reservation\": 1" in tdm.replace(" ", "")) and page_st == 200 and not hints
    print("  Ergebnis: " + ("technisch zulässig – AGB/Nutzungsbedingungen noch lesen" if ok else "PRÜFEN/NICHT VERWENDEN"))


if __name__ == "__main__":
    for u in sys.argv[1:]:
        check(u)
