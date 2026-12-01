# Lizenzen der verwendeten Werkzeuge (alle kostenlos)

| Werkzeug | Zweck | Lizenz |
|---|---|---|
| Chatterbox Multilingual (Resemble AI), Paket `chatterbox-tts` + Modell `ResembleAI/chatterbox` | Hauptstimme (am natürlichsten), CPU, Python 3.11 | **MIT** – kommerziell erlaubt; jede Ausgabe trägt ein unhörbares Perth-Wasserzeichen (KI-Kennzeichnung) |
| Qwen3-TTS (Alibaba Qwen) | Ersatzstimme 1 | Apache 2.0 – kommerziell erlaubt |
| Kanal-Stimme `assets/stimme/kanal_stimme_v2.wav` | feste Moderatorstimme (seit 01.12.2026) | per Beschreibung synthetisch entworfen mit Qwen3-TTS VoiceDesign (Apache 2.0), keine echte Person; Beschreibung in `kanal_stimme_v2.json` |
| `assets/stimme/moderator_referenz.wav` | alte Stimme (aus clip-arena-recap) | synthetisch, keine echte Person – nicht mehr in Gebrauch |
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
