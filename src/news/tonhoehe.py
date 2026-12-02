"""Grundton (Tonhöhe) einer Stimme schätzen – damit die Kanal-Stimme nachweislich männlich bleibt.

Männliche Sprechstimmen liegen typisch bei ca. 85–155 Hz, weibliche bei ca. 165–255 Hz. Eine neue Kanal-Stimme
(Referenzaufnahme) wird abgelehnt, wenn ihr mittlerer Grundton über `max_hz` liegt. Nur numpy, kein Zusatzpaket.
"""
import numpy as np

SR = 16000


def grundton(samples, sr=SR, fmin=70.0, fmax=400.0, frame_s=0.04, hop_s=0.01):
    """Median-Grundton (Hz) der stimmhaften Stellen per normierter Autokorrelation. None, wenn nichts Stimmhaftes."""
    x = np.asarray(samples, dtype=np.float64)
    n, hop = int(frame_s * sr), int(hop_s * sr)
    lo, hi = int(sr / fmax), int(sr / fmin)
    if len(x) < n + hi:
        return None
    rms_all = np.sqrt(np.mean(x ** 2)) + 1e-12
    f0s = []
    for start in range(0, len(x) - n - hi, hop):
        fr = x[start:start + n + hi]
        if np.sqrt(np.mean(fr[:n] ** 2)) < 0.3 * rms_all:
            continue  # leise/Stille
        fr = fr - fr.mean()
        a = fr[:n]
        cs = np.array([np.dot(a, fr[lag:lag + n]) / (np.sqrt(np.dot(a, a) * np.dot(fr[lag:lag + n], fr[lag:lag + n])) + 1e-12)
                       for lag in range(lo, hi)])
        best = cs.max()
        if best > 0.6:
            # kleinste Periode nahe am Maximum wählen (sonst Oktavfehler bei Vielfachen der Periode)
            f0s.append(sr / (lo + int(np.argmax(cs >= 0.97 * best))))
    return float(np.median(f0s)) if len(f0s) >= 10 else None
