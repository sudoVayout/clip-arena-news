"""Untertitel (ASS) aus Whisper-Wort-Zeitstempeln: Text aus dem Skript, Timing aus der Stimme."""
import difflib
import re

_TOK = re.compile(r"\S+")


def _norm(w):
    return re.sub(r"[^a-z0-9äöüß]", "", w.lower())


def align(script_text, whisper_words, total):
    """Skriptwörter (richtige Schreibweise) bekommen die Zeiten der erkannten Wörter.
    Nicht zuordenbare Wörter werden zwischen den Nachbarn interpoliert."""
    toks = _TOK.findall(script_text)
    if not toks:
        return []
    a = [_norm(t) for t in toks]
    b = [_norm(w["w"]) for w in whisper_words]
    times = [None] * len(toks)
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            w = whisper_words[blk.b + k]
            times[blk.a + k] = (w["s"], w["e"])
    # Ersetzungen gleicher Länge 1:1 übernehmen (z. B. „720“ vs. „siebenhundertzwanzig“)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            n = i2 - i1
            span_s, span_e = whisper_words[j1]["s"], whisper_words[j2 - 1]["e"]
            for k in range(n):
                times[i1 + k] = (span_s + (span_e - span_s) * k / n, span_s + (span_e - span_s) * (k + 1) / n)
    # Lücken interpolieren
    known = [i for i, t in enumerate(times) if t]
    if not known:
        step = total / len(toks)
        return [(t, i * step, (i + 1) * step) for i, t in enumerate(toks)]
    for i, t in enumerate(times):
        if t:
            continue
        prev = max((k for k in known if k < i), default=None)
        nxt = min((k for k in known if k > i), default=None)
        s = times[prev][1] if prev is not None else 0.0
        e = times[nxt][0] if nxt is not None else total
        gap = [k for k in range(i, nxt if nxt is not None else len(toks)) if not times[k]]
        n = len(gap)
        for j, k in enumerate(gap):
            times[k] = (s + (e - s) * j / n, s + (e - s) * (j + 1) / n)
    return [(tok, max(0.0, s), max(s + 0.05, e)) for tok, (s, e) in zip(toks, times)]


def chunk(words, max_words=2, max_chars=16):
    """Wortgruppen für die Anzeige; Satzzeichen beenden eine Gruppe."""
    out, cur = [], []
    for w in words:
        cur.append(w)
        text = " ".join(x[0] for x in cur)
        if len(cur) >= max_words or len(text) >= max_chars or re.search(r"[.!?,;:–]$", w[0]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def _ass_color(hexc, alpha=0):
    h = hexc.lstrip("#")
    return f"&H{alpha:02X}{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def _t(s):
    s = max(0.0, s)
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{s % 60:05.2f}"


def _esc(t):
    return t.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def emphasis_map(emphasis, cfg):
    """-> {normalisiertes Wort: ASS-Farbe}. Einträge: {"wort", "farbe"} oder einfache Strings (lila)."""
    cols = cfg["schnitt"]["farben"].get("betonung", {})
    default = cfg["schnitt"]["farben"]["highlight"]
    out = {}
    for e in emphasis or []:
        word, color = (e.get("wort"), e.get("farbe")) if isinstance(e, dict) else (e, None)
        for part in str(word or "").split():
            if _norm(part):
                out[_norm(part)] = _ass_color(cols.get(color, default))
    return out


def word_color(tok, emap, cfg):
    n = _norm(tok)
    if n in emap:
        return emap[n]
    if n and any(ch.isdigit() for ch in n):
        cols = cfg["schnitt"]["farben"].get("betonung", {})
        return _ass_color(cols.get("lila", cfg["schnitt"]["farben"]["highlight"]))
    return None


def build_ass(cfg, events, header, hook_overlay, duration, emphasis=()):
    """events: Liste {start, words:[(text, s, e)], kind: 'voice'|'oton'} (absolute Zeiten).
    Stil wie Referenz: 1–2 Wörter, Großbuchstaben, weiß mit schwarzer Kontur, Schlüsselwörter lila, Aufploppen."""
    sc = cfg["schnitt"]
    col = sc["farben"]
    u = sc["untertitel"]
    font = sc["schrift"]
    emap = emphasis_map(emphasis, cfg)
    head = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 0",
        "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
        "MarginR, MarginV, Encoding",
        f"Style: Sub,{font},{u['groesse']},{_ass_color(col['text'])},&H00FFFFFF,{_ass_color(col['kontur'])},&H80000000,"
        f"-1,0,0,0,100,100,1,0,1,{u['kontur']},{u['schatten']},5,60,60,0,1",
        f"Style: Kopf,{font},40,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,1,0,1,3,0,7,40,40,60,1",
        f"Style: Hook,{font},76,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,-1,0,0,0,100,100,0,0,1,6,0,8,60,60,190,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    lines = list(head)
    if sc.get("kopfzeile") and header:
        lines.append(f"Dialogue: 2,{_t(0)},{_t(duration)},Kopf,,0,0,0,,{_esc(header)}")
    if sc.get("hook_einblendung") and hook_overlay:
        lines.append(f"Dialogue: 2,{_t(0.15)},{_t(min(3.2, duration))},Hook,,0,0,0,,{_esc(hook_overlay)}")
    base = _ass_color(col["text"])
    pop = int(u.get("aufploppen_ms", 0))
    anim = (f"\\blur1.2\\fscx78\\fscy78\\t(0,{pop},\\fscx106\\fscy106)\\t({pop},{pop + 70},\\fscx100\\fscy100)"
            if pop else "")
    cues = []
    for ev in events:
        groups = chunk(ev["words"], u["max_woerter"], u["max_zeichen"])
        for gi, g in enumerate(groups):
            g_start = g[0][1]
            g_end = groups[gi + 1][0][1] if gi + 1 < len(groups) else max(g[-1][2] + 0.15, g_start + 0.35)
            words_txt = []
            for tok, _, _ in g:
                t = tok.strip(",;:–.!?…\"„“»«")
                t = t.upper() if u.get("grossbuchstaben") else t
                c = word_color(tok, emap, cfg) or base
                words_txt.append(f"{{\\c{c}}}" + _esc(t))
            cues.append([g_start, g_end, " ".join(words_txt)])
    cues.sort(key=lambda c: c[0])
    for i, c in enumerate(cues):  # nie zwei Untertitel gleichzeitig
        if i + 1 < len(cues):
            c[1] = min(c[1], cues[i + 1][0])
        c[1] = min(c[1], duration)
        if c[1] - c[0] >= 0.05:
            lines.append(f"Dialogue: 0,{_t(c[0])},{_t(c[1])},Sub,,0,0,0,,{{\\pos(540,{u['y']}){anim}}}" + c[2])
    return "\n".join(lines) + "\n"
