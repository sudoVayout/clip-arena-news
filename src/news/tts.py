"""Sprecherstimme – lokal und kostenlos.

0. Chatterbox Multilingual (MIT, Resemble AI): natürlichste Stimme; spricht mit der synthetischen Kanal-Referenz aus
   assets/stimme/ (keine echte Person). Eigene Umgebung .venv-chatterbox (Python 3.11), Aufruf über
   src/news/tts_chatterbox_worker.py.

1. Qwen3-TTS (Apache 2.0): menschliche Kanal-Stimme. Einmal per Beschreibung entworfen (tools/stimme_entwerfen.py,
   keine echte Person), danach spricht jedes Video mit dieser Referenz (Modell 0.6B-Base, läuft auf der CPU in
   einer eigenen Umgebung .venv-tts, Aufruf über src/news/tts_qwen_worker.py).
2. Fallback Piper (GPL-3.0-Programm, Stimme thorsten-medium CC0), falls Qwen3 nicht verfügbar ist.
Modelle werden kostenlos von Hugging Face geladen."""
import os
import re
import shutil
import subprocess
import sys
import json
import tempfile

from .http import download
from .util import path, NewsError
from .media import probe
from .zahlwort import ausschreiben

VOICE_URL = "https://huggingface.co/rhasspy/piper-voices/resolve/main/de/de_DE/{spk}/{q}/{name}"


def ensure_voice(model_name):
    d = path("models")
    os.makedirs(d, exist_ok=True)
    onnx = os.path.join(d, model_name + ".onnx")
    if not os.path.exists(onnx) or not os.path.exists(onnx + ".json"):
        m = re.fullmatch(r"de_DE-([a-z_]+)-(x_low|low|medium|high)", model_name)
        if not m:
            raise NewsError(f"Unbekannte Piper-Stimme {model_name}", hint="Format: de_DE-<sprecher>-<qualität>")
        for f in (model_name + ".onnx", model_name + ".onnx.json"):
            download(VOICE_URL.format(spk=m.group(1), q=m.group(2), name=f), os.path.join(d, f), timeout=600)
    return onnx


_GEPRUEFT = {}


def stimme_maennlich(cfg, ref):
    """Sperre: Die Kanal-Stimme muss nachweislich männlich sein (Grundton ≤ stimme.max_grundton_hz, Standard 165 Hz).
    Hintergrund: Ein Stimmentwurf „junger Mann“ kam am 01.12.2026 mit 254 Hz (weiblich) heraus."""
    grenze = float(cfg["stimme"].get("max_grundton_hz", 165))
    if ref not in _GEPRUEFT:
        from .media import load_pcm16k
        from .tonhoehe import grundton
        _GEPRUEFT[ref] = grundton(load_pcm16k(ref))
    hz = _GEPRUEFT[ref]
    if hz is None or hz > grenze:
        raise NewsError(f"Kanal-Stimme {os.path.basename(ref)} klingt nicht männlich (Grundton {hz and round(hz)} Hz > {grenze:.0f} Hz).",
                    hint="Männliche Referenz in config (stimme.qwen/chatterbox.referenz) eintragen")
    return hz


def speakable(text, aussprache=None):
    """Text für die Aussprache glätten (Untertitel behalten den Originaltext).
    aussprache: {"nooreax": "Nur-ex"} – Creator-Namen so schreiben, wie sie gesprochen werden."""
    for name, laut in (aussprache or {}).items():
        if name.startswith("_"):
            continue
        text = re.sub(r"(?<![\w])" + re.escape(name) + r"(?![\w])", laut, text, flags=re.I)
    t = text.replace("&", " und ").replace("§", " Paragraf ")
    return ausschreiben(t)


def piper_cmd():
    exe = shutil.which("piper")
    if exe:
        return [exe]
    return [sys.executable, "-m", "piper"]


def synth(cfg, text, out_wav):
    v = cfg["stimme"]
    model = ensure_voice(v["modell"])
    cmd = piper_cmd() + ["-m", model, "-f", out_wav, "--length-scale", str(v["length_scale"]),
                         "--sentence-silence", str(v["satzpause_s"])]
    p = subprocess.run(cmd, input=speakable(text, cfg["stimme"].get("aussprache")), capture_output=True, text=True)
    if p.returncode != 0 or not os.path.exists(out_wav):
        raise NewsError(f"Piper-Sprachausgabe fehlgeschlagen: {p.stderr.strip()[-300:]}",
                         hint="python3 -m pip install -r requirements.txt")
    return probe(out_wav)["duration"]


def _tempo(src, factor):
    """Sprechtempo nachträglich anpassen (Tonhöhe bleibt), z. B. 1.08 = 8 % schneller."""
    if abs(factor - 1.0) < 0.01:
        return
    tmp = src + ".tempo.wav"
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", f"atempo={factor:.3f}", tmp],
                       capture_output=True, text=True)
    if p.returncode == 0:
        os.replace(tmp, src)


def _qwen(cfg, items, log=None, seed_offset=0):
    q = cfg["stimme"]["qwen"]
    py = q["python"] if os.path.isabs(q["python"]) else path(q["python"])
    if not os.path.exists(py):
        raise NewsError("Qwen3-TTS-Umgebung fehlt.", hint="Siehe requirements-tts.txt (.venv-tts einrichten)")
    ref = path(q["referenz"])
    meta = os.path.splitext(ref)[0] + ".json"
    if not os.path.exists(ref) or not os.path.exists(meta):
        raise NewsError("Kanal-Stimme fehlt.", hint="tools/stimme_entwerfen.py ausführen")
    stimme_maennlich(cfg, ref)
    with open(meta, encoding="utf-8") as f:
        ref_text = json.load(f)["text"]
    job = {"modell": q["modell"], "ref_audio": ref, "ref_text": ref_text, "sprache": "German",
           "seed": q.get("seed", 7) + seed_offset, "batch": q.get("batch", 2), "sampling": q.get("sampling", {}), "items": [{"text": speakable(t, cfg["stimme"].get("aussprache")), "out": o} for t, o in items]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False)
        job_path = f.name
    try:
        p = subprocess.run([py, "-I", path("src", "news", "tts_qwen_worker.py"), job_path], capture_output=True, text=True,
                           timeout=1800)
    finally:
        os.unlink(job_path)
    if p.returncode != 0 or not all(os.path.exists(o) for _, o in items):
        raise NewsError(f"Qwen3-TTS fehlgeschlagen: {(p.stderr or p.stdout).strip()[-400:]}")


def _chatterbox(cfg, items, log=None, seed_offset=0):
    """Chatterbox Multilingual (MIT) in der Umgebung .venv-chatterbox – klingt am natürlichsten."""
    c = cfg["stimme"]["chatterbox"]
    py = c["python"] if os.path.isabs(c["python"]) else path(c["python"])
    if not os.path.exists(py):
        raise NewsError("Chatterbox-Umgebung fehlt.", hint="bash tools/setup.sh (.venv-chatterbox einrichten)")
    ref = path(c["referenz"])
    if not os.path.exists(ref):
        raise NewsError("Kanal-Stimme fehlt.", hint="assets/stimme/ prüfen")
    stimme_maennlich(cfg, ref)
    job = {"ref_audio": ref, "sprache": "de", "exaggeration": c.get("exaggeration", 0.5), "cfg_weight": c.get("cfg_weight", 0.5),
           "temperature": c.get("temperature", 0.8), "seed": c.get("seed", 7) + seed_offset,
           "items": [{"text": speakable(t, cfg["stimme"].get("aussprache")), "out": o} for t, o in items]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False)
        job_path = f.name
    try:
        p = subprocess.run([py, "-I", path("src", "news", "tts_chatterbox_worker.py"), job_path], capture_output=True,
                           text=True, timeout=2400)
    finally:
        os.unlink(job_path)
    if p.returncode != 0 or not all(os.path.exists(o) for _, o in items):
        raise NewsError(f"Chatterbox fehlgeschlagen: {(p.stderr or p.stdout).strip()[-400:]}")


def _trim(src):
    """Stille am Anfang und Ende einer Aufnahme entfernen (gleichmäßige Pausen im Schnitt)."""
    tmp = src + ".trim.wav"
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af",
                        "silenceremove=start_periods=1:start_threshold=-45dB,areverse,"
                        "silenceremove=start_periods=1:start_threshold=-45dB,areverse", tmp], capture_output=True, text=True)
    if p.returncode == 0 and os.path.getsize(tmp) > 1000:
        os.replace(tmp, src)


def _run_engine(eng, cfg, items, log, seed_offset):
    if eng == "chatterbox":
        _chatterbox(cfg, items, log, seed_offset)
    elif eng == "qwen3":
        _qwen(cfg, items, log, seed_offset)
    elif eng == "piper":
        for t, o in items:
            synth(cfg, t, o)
    else:
        raise NewsError(f"unbekannte Stimme {eng}")


def synth_batch(cfg, items, tempo=1.0, log=None, verify=None, retries=2):
    """items: [(text, out_wav)] -> (engine, [dauer_s]). Engines der Reihe nach (laut stimme.engines: Qwen3, Chatterbox, Piper).

    verify(text, wav) -> [probleme]: Hörprüfung je Abschnitt. Fehlerhafte Abschnitte werden mit neuem Zufallswert
    neu gesprochen (max. `retries`); klappt das nicht, übernimmt die nächste Stimme ALLE Abschnitte (einheitlicher Klang)."""
    errors = []
    for eng in cfg["stimme"].get("engines", ["piper"]):
        try:
            _run_engine(eng, cfg, items, log, 0)
            bad = [(t, o) for t, o in items if verify and verify(t, o)]
            for k in range(1, retries + 1 if eng != "piper" else 1):
                if not bad:
                    break
                if log:
                    log.info("Hörprüfung (%s): %d Abschnitt(e) neu sprechen, Versuch %d", eng, len(bad), k)
                _run_engine(eng, cfg, bad, log, 1000 * k)
                bad = [(t, o) for t, o in bad if verify(t, o)]
            if bad:
                probs = "; ".join(p for t, o in bad for p in verify(t, o))[:300]
                raise NewsError(f"Hörprüfung nicht bestanden: {probs}")
            for _, o in items:
                if eng == "qwen3" and cfg["stimme"]["qwen"].get("stille_trimmen"):
                    _trim(o)
                _tempo(o, tempo * float(cfg["stimme"].get("tempo", {}).get(eng, 1.0)))
            return eng, [probe(o)["duration"] for _, o in items]
        except (NewsError, subprocess.TimeoutExpired) as e:
            errors.append(f"{eng}: {e}")
            if log:
                log.warning("Stimme %s nicht nutzbar: %s", eng, e)
    raise NewsError("Keine korrekte Sprachausgabe – " + " | ".join(errors))
