# Lizenzen der verwendeten Werkzeuge (alle kostenlos)

| Werkzeug | Zweck | Lizenz |
|---|---|---|
| Chatterbox Multilingual (Resemble AI), Paket `chatterbox-tts` + Modell `ResembleAI/chatterbox` | Ersatzstimme 1, CPU, Python 3.11 | **MIT** – kommerziell erlaubt; jede Ausgabe trägt ein unhörbares Perth-Wasserzeichen (KI-Kennzeichnung) |
| Qwen3-TTS (Alibaba Qwen) | **Hauptstimme** (Einstellung „Mix 1“) | Apache 2.0 – kommerziell erlaubt |
| Kanal-Stimme `assets/stimme/moderator_referenz.wav` | feste Moderatorstimme (männlich, Grundton ≈ 150 Hz; gleiche Stimme wie Clip Arena Recap) | per Beschreibung synthetisch entworfen (keine echte Person), aus clip-arena-recap übernommen |
| Piper TTS + Stimme `de_DE-thorsten-medium` | Ersatzstimme 2 | MIT/GPL-3.0 (lokal); Stimme CC0 |
| faster-whisper + Whisper „small“ | Wort-Zeiten für Untertitel | MIT |
| ffmpeg | Schnitt | LGPL/GPL |
| Pillow | eigene Grafiken | HPND |
| Inter (Schrift) | Grafiken, Untertitel | SIL OFL 1.1 |
| Claude Code (`claude -p`) | Skript + Faktencheck | bestehendes Claude-Abo |
| Ollama (optional) | Fallback-Sprachmodell | MIT |
| YouTube Data API v3 / Analytics API | Kanaldaten, Upload, Messung | kostenloses Kontingent |
| GitHub Actions | Upload + Messung | kostenloses Kontingent |

Moderator-Figur `assets/moderator/*.png`: selbst gezeichnet (tools/moderator_platzhalter.py), aus clip-arena-recap übernommen.
Alle Grafiken in den Shorts werden per Code erzeugt (src/news/graphics.py) – keine fremden Bilder, keine Marken- oder Creator-Logos.
