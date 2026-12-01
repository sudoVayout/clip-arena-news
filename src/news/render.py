"""Endschnitt: Grafik-Video + Kanal-Stimme + Moderator-Figur + Untertitel (1 Wort, groß) → fertiger 9:16-Short.

Ablauf
1. Stimme je Segment (Qwen3-TTS, Fallback Piper) → Segmentdauern.
2. Grafik-Video passend zu den Segmentdauern (graphics.render_video).
3. Sprachspur: Segmente an ihren Startzeiten platzieren.
4. Wort-Zeitstempel (faster-whisper; ohne Whisper: gleichmäßig nach Silbenlänge) → ASS-Untertitel.
5. ffmpeg: Moderator-Figur nur im Hook und im Urteil (fliegt kurz ein), Fortschrittsbalken, Untertitel, −14 LUFS.
"""
import os

from PIL import Image, ImageDraw

from . import graphics, hoerpruefung, subtitles, tts
from .media import run, probe, need
from .util import NewsError, path


def proportional_words(text, start, end):
    toks = text.split()
    if not toks:
        return []
    weights = [max(2, len(t)) for t in toks]
    tot = sum(weights)
    out, t = [], start
    for tok, w in zip(toks, weights):
        d = (end - start) * w / tot
        out.append((tok, t, t + d))
        t += d
    return out


def word_timings(cfg, script, voice_wav, tl, durations, log=None):
    """Wörter mit absoluten Zeiten. Whisper wenn verfügbar, sonst proportional je Segment."""
    full = " ".join(s["text"] for s in script["segmente"])
    try:
        from .transcribe import transcribe
        tr = transcribe(cfg, voice_wav, vad=False)
        ww = [w for s in tr["segments"] for w in s["words"]]
        if len(ww) >= len(full.split()) * 0.6:
            return subtitles.align(full, ww, tl[-1][1])
    except Exception as e:  # noqa: BLE001 – Whisper ist optional
        if log:
            log.info("Wort-Zeiten ohne Whisper (%s) – gleichmäßige Verteilung", str(e)[:120])
    out = []
    for (a, _, seg), dur in zip(tl, durations):
        out += proportional_words(seg["text"], a, a + dur)
    return out


def moderator_intervals(script, tl, cfg):
    m = cfg["schnitt"].get("moderator", {})
    if not m.get("aktiv"):
        return []
    posen = m.get("posen") or ["verschraenkt"]
    rollen = set(m.get("einsaetze", ["hook", "urteil"]))
    out, k = [], 0
    for a, b, seg in tl:
        if seg.get("rolle") in rollen:
            out.append((round(a, 3), round(b, 3), posen[k % len(posen)]))
            k += 1
    return out


def _bar(color, workdir):
    p = os.path.join(workdir, "balken.png")
    b = Image.new("RGBA", (1080, 12))
    ImageDraw.Draw(b).rectangle([0, 0, 1080, 12], fill=graphics.rgb(color))
    b.save(p)
    return p


def render(cfg, script, quellen, tpl, fmt, workdir, out_path, log=None, seed="x"):
    need("ffmpeg")
    os.makedirs(workdir, exist_ok=True)
    sc = cfg["schnitt"]
    segs = script["segmente"]
    # 1) Stimme
    items = [(s["text"], os.path.join(workdir, f"stimme_{i:02d}.wav")) for i, s in enumerate(segs)]
    engine, durations = tts.synth_batch(cfg, items, log=log, verify=hoerpruefung.make_verifier(cfg, log))
    # 2) Grafiken
    gfx = os.path.join(workdir, "grafik.mp4")
    total, tl = graphics.render_video(script, durations, quellen, tpl, fmt, gfx, cfg, seed=seed)
    # 3) Sprachspur
    inputs, filters, labels = [], [], []
    for k, ((a, _, _), (_, wav)) in enumerate(zip(tl, items)):
        inputs += ["-i", wav]
        ms = int(round(a * 1000))
        filters.append(f"[{k}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[v{k}]")
        labels.append(f"[v{k}]")
    voice = os.path.join(workdir, "stimme.wav")
    filters.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,apad=whole_dur={total:.3f}[out]")
    run(["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", ";".join(filters), "-map", "[out]",
         "-t", f"{total:.3f}", "-c:a", "pcm_s16le", voice], "Erstellen der Sprachspur")
    # 4) Untertitel
    words = word_timings(cfg, script, voice, tl, durations, log)
    ass = subtitles.build_ass(cfg, [{"words": words, "kind": "voice"}], None, None, total, script.get("betonung", []))
    ass_path = os.path.join(workdir, "untertitel.ass")
    with open(ass_path, "w", encoding="utf-8") as f:
        f.write(ass)
    # 5) Endmischung
    m = sc.get("moderator", {})
    moderator = moderator_intervals(script, tl, cfg)
    inputs = ["-i", gfx, "-i", voice]
    chain, last = [], "[0:v]"
    posen = sorted({p for _, _, p in moderator})
    uses = {p: [n for n, (_, _, q) in enumerate(moderator) if q == p] for p in posen}
    for k, pose in enumerate(posen):
        png = os.path.join(path(m.get("ordner", "assets/moderator")), f"{pose}.png")
        if not os.path.exists(png):
            raise NewsError(f"Moderator-Grafik fehlt: {png}", hint="python3 tools/moderator_platzhalter.py ausführen")
        inputs += ["-loop", "1", "-framerate", str(sc["fps"]), "-t", f"{total:.3f}", "-i", png]
        outs = "".join(f"[m{n}]" for n in uses[pose])
        chain.append(f"[{k + 2}:v]scale=-1:{int(m.get('hoehe', 600))},format=rgba,split={len(uses[pose])}{outs}")
    fly = float(m.get("einfliegen_s", 0.32))
    x0 = int(m.get("x", 0))
    for n, (a, b, pose) in enumerate(moderator):
        p = f"min(1\\,(t-{a})/{fly})"
        ease = f"(1+2.70158*pow({p}-1\\,3)+1.70158*pow({p}-1\\,2))"
        xexpr = f"-w+(w+{x0})*{ease}"
        yexpr = f"H-h+8+8*sin(2*PI*(t-{a})*0.9)"
        chain.append(f"{last}[m{n}]overlay=x={xexpr}:y={yexpr}:enable='between(t,{a},{b})'[v{n}]")
        last = f"[v{n}]"
    k_bar = len(posen) + 2
    inputs += ["-loop", "1", "-framerate", str(sc["fps"]), "-t", f"{total:.3f}", "-i",
               _bar(graphics.PALETTEN[tpl["palette"]]["akzent"], workdir)]
    chain.append(f"{last}[{k_bar}:v]overlay=x=-w+w*t/{total:.3f}:y=0[vb]")
    a = ass_path.replace("\\", "/").replace(":", "\\:").replace("'", "\\'")
    chain.append(f"[vb]ass='{a}'[v]")
    fc = ";".join(chain) + ";[1:a]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000[a]"
    run(["ffmpeg", "-v", "error", "-y"] + inputs + ["-filter_complex", fc, "-map", "[v]", "-map", "[a]",
         "-t", f"{total:.3f}", "-c:v", "libx264", "-preset", "medium", "-crf", str(sc["crf"]), "-maxrate", sc["max_bitrate"],
         "-bufsize", "8M", "-pix_fmt", "yuv420p", "-r", str(sc["fps"]), "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
         "-movflags", "+faststart", out_path], "Endschnitt")
    info = probe(out_path)
    if abs(info["duration"] - total) > 1.0:
        raise NewsError(f"Endschnitt hat {info['duration']:.1f} s statt {total:.1f} s")
    return info, engine, total
