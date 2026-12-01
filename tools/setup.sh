#!/usr/bin/env bash
# Einrichtung (idempotent): Python-Umgebungen für Pipeline (.venv) und Stimme (.venv-tts). Alles kostenlos/Open Source.
# Modelle (Whisper, Qwen3-TTS, Piper-Stimme) werden beim ersten Lauf kostenlos von Hugging Face geladen.
set -euo pipefail
cd "$(dirname "$0")/.."
command -v ffmpeg >/dev/null || { echo "ffmpeg fehlt – bitte installieren (apt-get install -y ffmpeg)"; exit 1; }
if [ ! -x .venv/bin/python ]; then
  python3 -m venv .venv
  .venv/bin/python -m pip install -q --upgrade pip
fi
.venv/bin/python -m pip install -q -r requirements.txt
if [ ! -x .venv-tts/bin/python ]; then
  python3 -m venv .venv-tts
  .venv-tts/bin/python -m pip install -q --upgrade pip
  .venv-tts/bin/python -m pip install -q --index-url https://download.pytorch.org/whl/cpu torch torchaudio
fi
.venv-tts/bin/python -m pip install -q -r requirements-tts.txt
# Chatterbox (natürlichste Stimme) braucht Python 3.11 – fehlt es, bleibt Qwen3-TTS die Hauptstimme
if command -v python3.11 >/dev/null; then
  if [ ! -x .venv-chatterbox/bin/python ]; then
    python3.11 -m venv .venv-chatterbox
    .venv-chatterbox/bin/python -m pip install -q --upgrade pip
    .venv-chatterbox/bin/python -m pip install -q --index-url https://download.pytorch.org/whl/cpu torch==2.6.0 torchaudio==2.6.0
  fi
  .venv-chatterbox/bin/python -m pip install -q chatterbox-tts==0.1.7 --no-deps
  grep -v -- "--no-deps" requirements-chatterbox.txt > .venv-chatterbox/req.txt
  .venv-chatterbox/bin/python -m pip install -q -r .venv-chatterbox/req.txt
else
  echo "Hinweis: python3.11 fehlt – Chatterbox wird übersprungen, Stimme fällt auf Qwen3-TTS zurück."
fi
echo "Einrichtung fertig."
