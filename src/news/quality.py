"""Abschluss-Qualitätsprüfung des fertigen Shorts (harte Regeln). Nicht bestanden = kein Upload."""
from . import rules


def check(cfg, info, script, factcheck, meta_probs, history, template_key, image_sources=()):
    r = cfg["_rules"]
    probs = []
    if not (r["laenge_min_s"] <= info["duration"] <= r["laenge_max_s"]):
        probs.append(f"Länge {info['duration']:.1f} s außerhalb {r['laenge_min_s']}–{r['laenge_max_s']} s")
    if (info["width"], info["height"]) != tuple(r["aufloesung"]):
        probs.append(f"Auflösung {info['width']}×{info['height']} statt 1080×1920")
    if not info["has_audio"]:
        probs.append("keine Tonspur")
    if not (factcheck or {}).get("ok"):
        probs.append("Faktencheck nicht bestanden")
    if not rules.template_rotation_ok(history, template_key, r):
        probs.append("gleiche Vorlage wie im letzten Short (Rotation verletzt)")
    for img in image_sources:
        ok, why = rules.image_allowed(img)
        if not ok:
            probs.append(f"Bildquelle nicht erlaubt: {why}")
    hits = rules.forbidden_hits(" ".join(s["text"] for s in script["segmente"]) + " " + script["titel"], r)
    if hits:
        probs.append("verbotene Inhalte: " + ", ".join(hits))
    probs += meta_probs
    return {"ok": not probs, "probleme": probs, "dauer_s": round(info["duration"], 2)}
