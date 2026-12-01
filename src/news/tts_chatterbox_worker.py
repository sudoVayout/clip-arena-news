"""Hilfsprozess für Chatterbox Multilingual (läuft in der separaten Umgebung .venv-chatterbox, Python 3.11).
Liest einen Auftrag (JSON) und spricht alle Abschnitte mit der Kanal-Stimme.

Die Kanal-Stimme ist die synthetische Referenz aus assets/stimme/ (per Beschreibung entworfen, keine echte Person).
Chatterbox versieht jede Aufnahme mit einem unhörbaren Wasserzeichen (Perth) – gut für die KI-Kennzeichnung.

Auftrag: {"ref_audio": "...wav", "sprache": "de", "exaggeration": 0.5, "cfg_weight": 0.5, "temperature": 0.8,
          "seed": 7, "items": [{"text": "...", "out": "...wav"}]}
"""
import json
import os
import re
import sys


def chunks(text, limit=260):
    """Lange Abschnitte an Satzgrenzen teilen (Chatterbox klingt bei kurzen Stücken am stabilsten)."""
    parts, cur = [], ""
    for s in re.split(r"(?<=[.!?…])\s+", text.strip()):
        if cur and len(cur) + len(s) + 1 > limit:
            parts.append(cur)
            cur = s
        else:
            cur = (cur + " " + s).strip()
    if cur:
        parts.append(cur)
    return parts or [text]


def main(job_path):
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    import torch
    import soundfile as sf
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)
    torch.set_num_threads(os.cpu_count() or 4)
    model = ChatterboxMultilingualTTS.from_pretrained(device="cpu")
    model.prepare_conditionals(job["ref_audio"], exaggeration=float(job.get("exaggeration", 0.5)))
    pause = torch.zeros(int(model.sr * 0.12))
    for it in job["items"]:
        torch.manual_seed(int(job.get("seed", 7)))
        pieces = []
        for c in chunks(it["text"]):
            wav = model.generate(c, language_id=job.get("sprache", "de"), exaggeration=float(job.get("exaggeration", 0.5)),
                                 cfg_weight=float(job.get("cfg_weight", 0.5)), temperature=float(job.get("temperature", 0.8)))
            pieces += [wav.squeeze(0), pause]
        sf.write(it["out"], torch.cat(pieces[:-1]).numpy(), model.sr)
    print(json.dumps({"ok": True, "n": len(job["items"])}))


if __name__ == "__main__":
    main(sys.argv[1])
