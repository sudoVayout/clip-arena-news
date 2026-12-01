"""Hörprüfung: Stimmt das Gesprochene mit dem Skript überein? (faster-whisper, lokal, kostenlos)

Jede Zahl aus dem Skript muss in der Mitschrift wieder auftauchen (als Ziffer oder Zahlwort), und der Text muss
insgesamt ähnlich genug sein. Sonst wird der Abschnitt neu gesprochen (tts.synth_batch). Für einen Fakten-Kanal
ist ein falsch gesprochenes „104“ statt „64“ genauso schlimm wie ein falscher Text.
"""
import difflib
import re

from .factcheck import parse_numbers
from .zahlwort import ausschreiben


def _compact(t):
    return re.sub(r"[^a-zäöüß0-9]", "", (t or "").lower())


def compare(script_text, heard, min_ratio=0.8):
    """-> Liste der Probleme (leer = in Ordnung). Reine Funktion, damit sie testbar ist."""
    probs = []
    heard_nums = {round(n["value"], 6) for n in parse_numbers(heard)}
    heard_c = _compact(ausschreiben(heard))
    for n in parse_numbers(script_text):
        if n.get("wort"):
            continue
        word = _compact(ausschreiben(n["raw"]))
        if round(n["value"], 6) not in heard_nums and word not in heard_c:
            probs.append(f"Zahl „{n['raw']}“ nicht korrekt gesprochen")
    a, b = _compact(ausschreiben(script_text)), heard_c
    ratio = difflib.SequenceMatcher(a=a, b=b, autojunk=False).ratio() if a else 1.0
    if ratio < min_ratio:
        probs.append(f"Gesprochenes weicht vom Skript ab (Ähnlichkeit {ratio:.0%})")
    return probs


def make_verifier(cfg, log=None):
    """-> verify(text, wav) für tts.synth_batch, oder None wenn abgeschaltet."""
    h = cfg["stimme"].get("hoerpruefung", {})
    if not h.get("aktiv"):
        return None
    from .transcribe import transcribe

    def verify(text, wav):
        tr = transcribe(cfg, wav, vad=False)
        heard = " ".join(s["text"] for s in tr["segments"])
        probs = compare(text, heard, float(h.get("min_aehnlichkeit", 0.8)))
        if probs and log:
            log.info("  Hörprüfung: „%s“ → gehört „%s“: %s", text[:60], heard[:80], "; ".join(probs))
        return probs
    return verify
