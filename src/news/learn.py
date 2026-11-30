"""Aus Aufrufen und Zuschauerbindung lernen, welche Formate, Vorlagen und Creator funktionieren.

Ergebnis: Gewichte je Format (begrenzt auf lernen.gewicht_min … gewicht_max), die in die Themenbewertung
einfließen – erst, wenn je Format genug Videos gemessen sind. Außerdem eine Übersicht für den Bericht.
"""
import math

from .util import path, load_json


def _score(m):
    """Aufrufe (logarithmisch) und Bindung zu einer Zahl verbinden."""
    v = math.log10(1 + int(m.get("aufrufe", 0)))
    b = m.get("bindung_prozent")
    return v * (0.5 + (b / 100.0 if b is not None else 0.5))


def summary(state, cfg, metriken=None):
    metriken = metriken if metriken is not None else (load_json(path("data", "metriken.json"), {}) or {})
    mv = metriken.get("videos", {})
    groups = {"format": {}, "vorlage_layout": {}, "struktur": {}, "creator": {}}
    for sid, s in state.data["shorts"].items():
        m = mv.get(sid)
        if not m:
            continue
        sc = _score(m)
        for g, key in (("format", s.get("format")), ("vorlage_layout", (s.get("vorlage") or "").split("/")[0]),
                       ("struktur", s.get("struktur")), ("creator", s.get("creator"))):
            if key:
                groups[g].setdefault(key, []).append((sc, m))
    out = {}
    for g, d in groups.items():
        out[g] = {k: {"n": len(v), "score": round(sum(x for x, _ in v) / len(v), 3),
                      "aufrufe_schnitt": round(sum(int(m.get("aufrufe", 0)) for _, m in v) / len(v)),
                      "bindung_schnitt": (round(sum(m["bindung_prozent"] for _, m in v if m.get("bindung_prozent") is not None)
                                                / max(1, sum(1 for _, m in v if m.get("bindung_prozent") is not None)), 1)
                                          if any(m.get("bindung_prozent") is not None for _, m in v) else None)}
                  for k, v in d.items()}
    return out, metriken.get("analytics")


def format_weights(state, cfg, metriken=None):
    s, _ = summary(state, cfg, metriken)
    L = cfg["lernen"]
    fm = {k: v for k, v in s["format"].items() if v["n"] >= L["min_videos_je_gruppe"]}
    if len(fm) < 2:
        return {}
    mean = sum(v["score"] for v in fm.values()) / len(fm)
    return {k: round(max(L["gewicht_min"], min(L["gewicht_max"], v["score"] / mean if mean else 1.0)), 3)
            for k, v in fm.items()}
