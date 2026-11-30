"""ffmpeg/ffprobe-Helfer."""
import json
import os
import shutil
import subprocess

from .util import NewsError


def need(tool):
    if not shutil.which(tool):
        raise NewsError(f"'{tool}' ist nicht installiert.", hint="Siehe README → Einrichtung (ffmpeg installieren).")


def run(cmd, what):
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise NewsError(f"{what} fehlgeschlagen: {p.stderr.strip()[-600:]}")
    return p.stdout


def probe(p):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
               "-of", "json", p], f"Analyse von {os.path.basename(p)}")
    d = json.loads(out)
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    return {"duration": float(d.get("format", {}).get("duration") or 0), "width": v.get("width"),
            "height": v.get("height"), "has_audio": any(s.get("codec_type") == "audio" for s in d.get("streams", []))}


def load_pcm16k(p):
    """Audio als float32-Mono 16 kHz."""
    import numpy as np
    need("ffmpeg")
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
