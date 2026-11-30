"""Lokales Transkript mit faster-whisper (kostenlos, MIT). Wort-Zeitstempel, Cache je Datei."""
import json
import os

from .media import load_pcm16k
from .util import NewsError

_MODEL = {}


def model(cfg):
    key = (cfg["transkript"]["modell"], cfg["transkript"]["compute_type"])
    if key not in _MODEL:
        try:
            from faster_whisper import WhisperModel
        except ImportError:
            raise NewsError("faster-whisper ist nicht installiert.", hint="python3 -m pip install -r requirements.txt") from None
        _MODEL[key] = WhisperModel(key[0], device="cpu", compute_type=key[1])
    return _MODEL[key]


def transcribe(cfg, media_path, cache_path=None, vad=True):
    """-> {"segments":[{start,end,text,words:[{w,s,e}]}], "duration": s}"""
    if cache_path and os.path.exists(cache_path):
        with open(cache_path, encoding="utf-8") as f:
            return json.load(f)
    audio = load_pcm16k(media_path)
    segs, info = model(cfg).transcribe(audio, language=cfg["transkript"]["sprache"], word_timestamps=True,
                                       vad_filter=vad, beam_size=5)
    out = {"duration": round(len(audio) / 16000, 2), "segments": []}
    for s in segs:
        out["segments"].append({"start": round(s.start, 2), "end": round(s.end, 2), "text": s.text.strip(),
                                "words": [{"w": w.word.strip(), "s": round(w.start, 2), "e": round(w.end, 2)}
                                          for w in (s.words or []) if w.word.strip()]})
    if cache_path:
        with open(cache_path, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False)
    return out


def as_lines(tr, max_chars=4000):
    """Kompakte Zeilen '[12.3–15.0] Text' für das Skript-Briefing."""
    lines, n = [], 0
    for s in tr["segments"]:
        ln = f"[{s['start']:.1f}–{s['end']:.1f}] {s['text']}"
        n += len(ln)
        if n > max_chars:
            lines.append("[…]")
            break
        lines.append(ln)
    return "\n".join(lines)
