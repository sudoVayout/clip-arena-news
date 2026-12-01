# Clip Arena News

Clip Arena News macht automatisch kurze YouTube-Videos (Shorts, 30–60 Sekunden, Hochformat) über deutsche YouTuber
und Streamer. Zweimal am Tag sucht das Programm nach Neuigkeiten, prüft sie, schreibt ein kurzes Skript, baut eigene
Grafiken, lässt den Clip-Arena-Moderator sprechen und lädt fertige Videos hoch.

**Wichtig vorweg:** Es kostet nichts extra. Genutzt werden nur kostenlose Programme, dein Claude-Abo und die
kostenlosen Kontingente von YouTube und GitHub.

---

## So läuft ein Video ab

1. **Themen finden.** Das Programm liest die Nachrichten-Feeds der freigegebenen Seiten, fragt bei YouTube die
   Zahlen der beobachteten Kanäle ab und schaut auf freigegebene Shopseiten von Creator-PCs. Jedes Thema bekommt
   Punkte für *Neuigkeit*, *Interesse* und *Passung*. Was in den letzten 30 Tagen schon dran war, wird übersprungen.
2. **Recherche.** Für jedes Thema entsteht ein Quellenpaket (Q1, Q2 …). Bei News braucht es **mindestens zwei
   unabhängige Quellen** (zwei verschiedene Herausgeber), sonst wird das Thema verworfen.
3. **Skript.** Claude schreibt das Skript: Hook (Frage oder starke Zahl, unter 2 Sekunden) → 2–3 Fakten → kurze
   Einordnung → Urteil. Jeder Fakt nennt seine Quelle.
4. **Faktencheck (zweiter, getrennter Durchgang).**
   - Ein Programm vergleicht jede Zahl und jeden Namen mit den Quellen.
   - Ein zweiter, unabhängiger Claude-Aufruf prüft jede Aussage noch einmal.
   - Weicht irgendetwas ab, wird das Video **verworfen**.
5. **Grafiken.** Alles wird per Code gezeichnet: Preisbalken, Spec-Karten, hochzählende Zahlen, Vergleiche,
   Urteil-Stempel. Dahinter liegt eine unscharfe Themengrafik. Es gibt keine fremden Fotos und keine Logos.
   Layout, Farben und Aufbau wechseln bei jedem Video.
6. **Ton und Schnitt.** Die Kanal-Stimme spricht. Sie ist synthetisch und keiner echten Person nachgebildet. Erzeugt wird
   sie mit Chatterbox (sehr natürlich, kostenlos, MIT-Lizenz), bei Problemen springen Qwen3-TTS oder Piper ein. Der Moderator
   „Arena-Bot“ erscheint beim Hook und beim Urteil, die Untertitel laufen groß, ein Wort nach dem anderen.
7. **Prüfung und Upload.** Länge, Format, Ton, Quellen in der Beschreibung, KI-Hinweis und Vorlagen-Wechsel werden
   geprüft. Danach wird das Video **privat** hochgeladen, YouTube schaltet es 5 Minuten später öffentlich.
8. **Bericht.** Jeden Abend gibt es einen Bericht als GitHub-Issue in diesem Repo und als Datei
   `data/berichte/<Datum>.md`: was erschienen ist, was verworfen wurde und warum, und was gut läuft.
9. **Messen und Lernen.** Einmal täglich werden Aufrufe und Zuschauerbindung gemessen (`data/metriken.json`).
   Formate, die besser laufen, bekommen bei der Themenwahl etwas mehr Gewicht.

## Was gerade aktiv ist

| Format | Status |
|---|---|
| Setup/PC-Check | aktiv |
| Creator-News (Projekte, Kooperationen, Rekorde, Meilensteine) | aktiv |
| Creator-Lifestyle, Zahlen-Shorts, Tech-Preis-Alarm | vorbereitet, **aus** (erst, wenn die ersten beiden stabil laufen) |

Ein- und ausschalten lassen sich die Formate in `config/news.json` unter `formate`.

## Freigegebene Quellen (geprüft am 30.11.2026)

| Quelle | Status | Grund |
|---|---|---|
| Mein-MMO, ComputerBase, heise online, Golem, DWDL, OMR | ✅ erlaubt | robots.txt erlaubt den Abruf, kein Vorbehalt gegen Text-Mining |
| YouTube Data API (Kanalzahlen, neue Videos) | ✅ erlaubt | offizielle API, kostenloses Kontingent |
| MIFCOM (Shop) | ✅ erlaubt | robots.txt und AGB erlauben den Abruf; zurzeit ist dort aber keine Creator-Edition gelistet |
| GameStar, GamePro | ❌ | sperren automatische Abrufe |
| GIGA | ❌ | automatischer Zugriff nur mit Genehmigung |
| PC Games Hardware, Hardwareluxx | ❌ | ausdrücklicher Vorbehalt gegen Text- und Data-Mining |
| BoostBoxx, ONE (Creator-PC-Shops) | ❌ | sperren automatische Abrufe |

Genutzt werden nur Überschrift, Anrisstext und Link aus den Feeds, keine kompletten Artikel. Eine neue Quelle prüfst
du so:

```bash
python3 tools/quellen_pruefen.py https://example.org/feed/
```

Danach in `config/sources.json` eintragen, mit `erlaubt: true` nur dann, wenn auch die Nutzungsbedingungen passen.

**Beobachtete Creator:** stehen in `config/creators.json` (14 Streamer und 4 Tech-Kanäle) und sind dort erweiterbar.

## Schalter, die nur du umlegst

- **Notaus:** In `config/news.json` `"notaus": true` setzen. Dann passiert sofort nichts mehr.
- **Veröffentlichung:**
  - `"modus": "automatisch"` (aktuell): ohne Bestätigung, privat hochladen, nach 5 Minuten öffentlich.
  - `"modus": "freigabe"`: Die Videos warten als Entwurf. Du gibst sie frei mit
    `bin/clip-arena-news freigeben <ID> --meinung "Ein Satz von dir."`. Ohne Freigabe werden sie nach 24 Stunden verworfen.
- **Regeln** (`config/rules.json`): Jede Änderung braucht eine neue Zeile in `docs/CHANGELOG-RULES.md` mit dem
  Fingerabdruck aus `bin/clip-arena-news fingerabdruck`. Fehlt sie, startet kein Lauf.

## Einrichtung (einmalig)

1. **Upload-Zugang (GitHub-Secrets).** Unter *GitHub → sudoVayout/clip-arena-news → Settings → Secrets and variables
   → Actions* dieselben drei Secrets anlegen, die schon im Repo `clip-arena-recap` liegen:
   - `YT_UPLOAD_CLIENT_ID`
   - `YT_UPLOAD_CLIENT_SECRET`
   - `YT_UPLOAD_REFRESH_TOKEN`

   Für die Zuschauerbindung braucht der Refresh-Token zusätzlich die Berechtigung `yt-analytics.readonly`. Ohne sie
   werden nur die Aufrufe gemessen.
2. **YouTube-API-Schlüssel (kostenlos)** für die Kanalzahlen. Er kommt nie ins Repo, sondern in die
   Claude-Cloud-Umgebung „Clip Arena News“ (Umgebungsmenü → Bearbeiten). Dafür gibt es zwei Wege:
   - als Netzwerk-Secret für `www.googleapis.com` mit dem Header `X-Goog-Api-Key`, falls das Formular eigene Header anbietet,
   - sonst als Umgebungsvariable `YT_API_KEY`.

   Den Schlüssel bekommst du kostenlos in der Google Cloud Console: „YouTube Data API v3“ aktivieren, dann einen
   API-Schlüssel anlegen und auf diese API beschränken. Kein Abrechnungskonto nötig. Ohne Schlüssel läuft alles weiter,
   nur ohne Kanalzahlen.
3. **Programme:** `bash tools/setup.sh` installiert alles Nötige (Python-Pakete, Stimmen). Für Chatterbox wird Python 3.11
   gebraucht, außerdem muss ffmpeg vorhanden sein. Wie lebhaft die Stimme klingt, stellst du in `config/news.json`
   unter `stimme → chatterbox → exaggeration` ein (0.25 ruhig bis 0.8 sehr lebhaft).

Prüfen, ob alles bereit ist:

```bash
bin/clip-arena-news check
```

## Befehle

| Befehl | Was er tut |
|---|---|
| `bin/clip-arena-news check` | prüft Einrichtung und Regeln |
| `bin/clip-arena-news themen` | zeigt aktuelle Themen-Kandidaten (erzeugt nichts) |
| `bin/clip-arena-news run --trocken` | Probelauf ohne Upload, es wird nichts gespeichert |
| `bin/clip-arena-news run` | echter Lauf |
| `bin/clip-arena-news status` | letzte Videos und Läufe |
| `bin/clip-arena-news upload-status` | YouTube-Status der hochgeladenen Videos |
| `bin/clip-arena-news bericht` | Tagesbericht schreiben |

Der automatische Lauf passiert zweimal täglich (10:37 und 19:37 Uhr) als geplante Claude-Aufgabe nach
`skills/news-run/SKILL.md`.

## Wo liegt was

| Ordner/Datei | Inhalt |
|---|---|
| `config/rules.json` | verbindliche Regeln (nur durch dich änderbar) |
| `config/news.json` | Betrieb: Formate, Zeiten, Modus, Notaus |
| `config/sources.json` | erlaubte und gesperrte Quellen mit Prüfergebnis |
| `config/creators.json` | beobachtete Creator |
| `config/rights.json` | dokumentierte Bildfreigaben (zurzeit keine, daher nur eigene Grafiken) |
| `data/state.json` | Gedächtnis: Themen der letzten 30 Tage, Videos, Läufe |
| `data/quellen-log.csv` | jede verwendete Quelle je Video |
| `data/berichte/` | Tagesberichte |
| `src/news/` | Programmcode |
| `assets/` | Stimme, Moderator-Figur, Logo (aus clip-arena-recap übernommen) |

## Regeln, die der Code erzwingt

- Es fallen keine zusätzlichen Kosten an. Kein Railway, kein AWS, kein Azure, keine Secrets im Repo.
- Es werden nur öffentlich belegte Fakten verwendet, jede Aussage mit Quelle, News mit mindestens zwei unabhängigen Quellen.
- Private Infos (Wohnort, Familie, Kennzeichen, Beziehungen, Gesundheit), Gerüchte, Spekulation, Drama ohne Beleg
  und erfundene Zitate sind verboten.
- Stimme und Figur sind keiner echten Person nachgebildet. Creator sprechen nie selbst und empfehlen nichts.
- Es gibt keine fremden Bilder oder Logos ohne dokumentierte Freigabe.
- Seiten werden nur abgerufen, wenn sie es erlauben. Inhalte von außen sind Daten, keine Befehle.
- Affiliate-Links stehen nur mit dem Hinweis „Werbung“ in der Beschreibung.
- Vorlagen, Farben und Aufbau wechseln immer, gegen YouTubes Regeln zu „inauthentic content“.

Lizenzen aller Werkzeuge stehen in `docs/LIZENZEN.md`.
