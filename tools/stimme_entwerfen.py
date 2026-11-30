"""Entwirft einmalig die Kanal-Stimme des Clip-Arena-Moderators mit Qwen3-TTS VoiceDesign (Apache 2.0).

Die Stimme wird per Beschreibung erzeugt (keine echte Person, kein Stimmklon eines Menschen) und als Referenz
unter assets/stimme/ gespeichert. Alle Recaps sprechen danach mit genau dieser Stimme (Qwen3-TTS Base, Klon der
eigenen synthetischen Referenz) – so klingt der Moderator in jedem Video gleich.

Aufruf (in der TTS-Umgebung): .venv-tts/bin/python tools/stimme_entwerfen.py
"""
import json
import os
import sys

import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel

OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "stimme")
BESCHREIBUNG = ("Junger deutscher Mann, Mitte zwanzig, Voiceover-Sprecher eines Streamer-News-Kanals. Natürlich und warm, entspannt aber lebendig, leichtes Lächeln in der Stimme, flüssig und zügig, wie ein echter YouTuber, absolut menschlich.")
TEXT = ("Papaplatte trollt nooreax zweiunddreißig Minuten lang. Eigentlich wollen die beiden in Gambo nur zusammen den Berg hoch – doch kurz vor dem Ziel geht plötzlich alles schief.")


def main(seed=int(sys.argv[1]) if len(sys.argv) > 1 else 11):
    torch.manual_seed(seed)
    torch.set_num_threads(os.cpu_count() or 4)
    m = Qwen3TTSModel.from_pretrained("Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", device_map="cpu", dtype=torch.float32)
    wavs, sr = m.generate_voice_design(text=TEXT, language="German", instruct=BESCHREIBUNG)
    os.makedirs(OUT, exist_ok=True)
    sf.write(os.path.join(OUT, "moderator_referenz.wav"), wavs[0], sr)
    with open(os.path.join(OUT, "moderator_referenz.json"), "w", encoding="utf-8") as f:
        json.dump({"text": TEXT, "beschreibung": BESCHREIBUNG, "seed": seed,
                   "modell": "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign", "lizenz": "Apache-2.0"}, f, ensure_ascii=False, indent=1)
    print("Referenzstimme gespeichert:", round(len(wavs[0]) / sr, 1), "s")


if __name__ == "__main__":
    main()
