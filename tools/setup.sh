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
echo "Einrichtung fertig."
