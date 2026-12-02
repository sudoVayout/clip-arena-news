"""Hilfsprozess für Qwen3-TTS (läuft in der separaten TTS-Umgebung mit torch + qwen-tts).
Liest einen Auftrag (JSON) und erzeugt alle Sätze in einem Durchgang mit der Kanal-Stimme.

Auftrag: {"modell": "...", "ref_audio": "...wav", "ref_text": "...", "sprache": "German",
          "items": [{"text": "...", "out": "...wav"}]}
"""
import json
import os
import sys


def main(job_path):
    # Klassischer Download (cdn-lfs) statt Xet-CDN – funktioniert mit der freigegebenen Hostliste der Cloud-Umgebung
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    import soundfile as sf
    import torch
    from qwen_tts import Qwen3TTSModel
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)
    torch.set_num_threads(os.cpu_count() or 4)
    torch.manual_seed(int(job.get("seed", 7)))
    m = Qwen3TTSModel.from_pretrained(job["modell"], device_map="cpu", dtype=torch.float32)
    items = job["items"]
    bs = max(1, int(job.get("batch", 2)))  # kleine Pakete: begrenzt den Speicherbedarf (CPU, 1.7B-Modell)
    for i in range(0, len(items), bs):
        part = items[i:i + bs]
        n = len(part)
        with torch.inference_mode():
            wavs, sr = m.generate_voice_clone(text=[it["text"] for it in part], language=[job.get("sprache", "German")] * n,
                                              ref_audio=[job["ref_audio"]] * n, ref_text=[job["ref_text"]] * n,
                                              **job.get("sampling", {}))
        for it, w in zip(part, wavs):
            sf.write(it["out"], w, sr)
        del wavs
    print(json.dumps({"ok": True, "n": len(items)}))


if __name__ == "__main__":
    main(sys.argv[1])
