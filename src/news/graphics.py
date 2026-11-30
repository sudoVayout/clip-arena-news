"""Eigene Grafiken per Code (Pillow): Themengrafik vor unscharfem Hintergrund, Spec-Karten, Preis-Balken,
hochzählende Zahlen, Vergleiche, Urteil-Stempel. Keine fremden Bilder, keine Marken- oder Creator-Logos.

Gegen „inauthentic content“ rotieren Layout, Farbpalette und Hintergrund: Zwei Shorts hintereinander nutzen nie
dieselbe Vorlage (Layout und Palette wechseln immer).

Ergebnis: ein stummes 1080×1920-Video (30 fps) mit allen Grafiken; Stimme, Moderator und Untertitel kommen im
Endschnitt (render.py) dazu.
"""
import math
import os
import random
import subprocess

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .util import NewsError

W, H = 1080, 1920
FONT_DIR = "/usr/share/fonts/opentype/inter"
FONTS = {"black": "Inter-Black.otf", "xbold": "Inter-ExtraBold.otf", "bold": "Inter-Bold.otf",
         "semi": "Inter-SemiBold.otf", "medium": "Inter-Medium.otf"}

PALETTEN = {
    "arena_rot": {"bg1": "#120A0C", "bg2": "#3A0D14", "akzent": "#FF2A36", "akzent2": "#FFC21A", "karte": "#1B1418", "text": "#FFFFFF", "muted": "#D9C9CC"},
    "neon_cyan": {"bg1": "#05111A", "bg2": "#0B3B4A", "akzent": "#22E1FF", "akzent2": "#9B6BFF", "karte": "#0D1B24", "text": "#FFFFFF", "muted": "#BFD8E0"},
    "gold_anthrazit": {"bg1": "#111111", "bg2": "#2E2A1E", "akzent": "#FFC21A", "akzent2": "#FF6B3D", "karte": "#1C1B17", "text": "#FFFFFF", "muted": "#DDD5C0"},
    "gruen_navy": {"bg1": "#06101F", "bg2": "#0E2A3F", "akzent": "#2BE04A", "akzent2": "#3D8BFF", "karte": "#0E1A2A", "text": "#FFFFFF", "muted": "#C4D3E4"},
    "lila_nacht": {"bg1": "#0E0718", "bg2": "#2B1150", "akzent": "#B26BFF", "akzent2": "#FF4FA3", "karte": "#180F26", "text": "#FFFFFF", "muted": "#D7C8EC"},
}
LAYOUTS = ["karte_mitte", "karte_oben", "band"]
HINTERGRUENDE = ["blobs", "raster", "streifen"]
ICON_FUER_FORMAT = {"pc_check": "pc", "creator_news": "mikro"}


# --------------------------------------------------------------------------------------------------- Hilfen
def font(kind, size):
    p = os.path.join(FONT_DIR, FONTS[kind])
    if not os.path.exists(p):
        raise NewsError(f"Schrift fehlt: {p}", hint="apt-get install -y fonts-inter")
    return ImageFont.truetype(p, size)


def rgb(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def ease_out(p):
    p = max(0.0, min(1.0, p))
    return 1 - (1 - p) ** 3


def ease_back(p):
    p = max(0.0, min(1.0, p))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (p - 1) ** 3 + c1 * (p - 1) ** 2


def fmt_de(v, unit=""):
    """Deutsche Schreibweise: 2.099 / 1,5 Mio. / 12,4 Mrd."""
    a = abs(v)
    if a >= 1e9:
        s = f"{v / 1e9:.1f}".replace(".", ",").replace(",0", "") + " Mrd."
    elif a >= 1e6:
        s = f"{v / 1e6:.2f}".rstrip("0").rstrip(".").replace(".", ",") + " Mio."
    elif float(v).is_integer():
        s = f"{int(round(v)):,}".replace(",", ".")
    else:
        s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} {unit}".strip() if unit else s


def wrap(draw, text, fnt, max_w):
    words, lines, cur = str(text).split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if draw.textlength(t, font=fnt) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def fit_font(draw, text, kind, max_w, max_lines, start, minimum=40):
    size = start
    while size > minimum:
        f = font(kind, size)
        lines = wrap(draw, text, f, max_w)
        if len(lines) <= max_lines and all(draw.textlength(l, font=f) <= max_w for l in lines):
            return f, lines
        size -= 4
    f = font(kind, minimum)
    return f, wrap(draw, text, f, max_w)[:max_lines]


# --------------------------------------------------------------------------------------------------- Vorlage
def choose_template(history, salt):
    """Layout UND Palette unterscheiden sich immer vom letzten Short. -> dict"""
    last = (history[-1]["vorlage"] if history else "//").split("/")
    rnd = random.Random(salt)
    lays = [l for l in LAYOUTS if l != last[0]] or LAYOUTS
    pals = [p for p in PALETTEN if p != (last[1] if len(last) > 1 else "")] or list(PALETTEN)
    bgs = [b for b in HINTERGRUENDE if b != (last[2] if len(last) > 2 else "")] or HINTERGRUENDE
    t = {"layout": rnd.choice(lays), "palette": rnd.choice(pals), "hintergrund": rnd.choice(bgs)}
    t["key"] = f"{t['layout']}/{t['palette']}/{t['hintergrund']}"
    return t


# --------------------------------------------------------------------------------------------------- Icons
def draw_icon(kind, size, pal):
    """Eigene, generische Themengrafik (keine Marke): PC-Gehäuse, Mikrofon, Pokal, Diagramm."""
    K = 2
    s = size * K
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    a, a2, card = rgb(pal["akzent"]), rgb(pal["akzent2"]), rgb(pal["karte"])
    white = (255, 255, 255, 255)
    lw = max(4, s // 40)
    if kind == "pc":
        x0, y0, x1, y1 = s * .22, s * .06, s * .78, s * .94
        d.rounded_rectangle([x0, y0, x1, y1], radius=s * .05, fill=card, outline=white, width=lw)
        d.rounded_rectangle([x0 + s * .06, y0 + s * .08, x1 - s * .06, y1 - s * .32], radius=s * .03, fill=(255, 255, 255, 28), outline=a, width=lw // 2)
        for i, cy in enumerate((.30, .50)):  # Lüfter
            cx, r = s * .5, s * .085
            d.ellipse([cx - r, s * cy - r, cx + r, s * cy + r], outline=a if i == 0 else a2, width=lw)
            for k in range(3):
                ang = k * 2.094
                d.line([cx, s * cy, cx + r * .8 * math.cos(ang), s * cy + r * .8 * math.sin(ang)], fill=white, width=lw // 2)
        d.rectangle([x0 + s * .08, y1 - s * .24, x1 - s * .08, y1 - s * .21], fill=a)
        d.ellipse([s * .46, y1 - s * .14, s * .54, y1 - s * .06], outline=white, width=lw // 2)
    elif kind == "mikro":
        d.rounded_rectangle([s * .36, s * .08, s * .64, s * .58], radius=s * .14, fill=card, outline=white, width=lw)
        for k in range(5):
            y = s * (.18 + k * .07)
            d.line([s * .41, y, s * .59, y], fill=a, width=lw // 2)
        d.arc([s * .26, s * .30, s * .74, s * .72], 0, 180, fill=white, width=lw)
        d.line([s * .5, s * .72, s * .5, s * .86], fill=white, width=lw)
        d.rounded_rectangle([s * .32, s * .86, s * .68, s * .92], radius=s * .02, fill=a2)
    elif kind == "pokal":
        d.pieslice([s * .25, s * .0, s * .75, s * .6], 0, 180, fill=a, outline=white, width=lw)
        d.rectangle([s * .45, s * .58, s * .55, s * .76], fill=a2)
        d.rounded_rectangle([s * .32, s * .76, s * .68, s * .9], radius=s * .03, fill=card, outline=white, width=lw)
    else:  # diagramm
        for i, h in enumerate((.35, .55, .8)):
            d.rounded_rectangle([s * (.18 + i * .24), s * (.9 - h), s * (.34 + i * .24), s * .9], radius=s * .03,
                                fill=a if i == 2 else a2, outline=white, width=lw // 2)
    return im.resize((size, size), Image.LANCZOS)


# --------------------------------------------------------------------------------------------------- Hintergrund
def background(tpl, icon_kind, seed):
    pal = PALETTEN[tpl["palette"]]
    rnd = random.Random(seed)
    bg = Image.new("RGBA", (W, H), rgb(pal["bg1"]))
    d = ImageDraw.Draw(bg)
    for i in range(H):  # vertikaler Verlauf
        t = i / H
        c1, c2 = rgb(pal["bg1"]), rgb(pal["bg2"])
        d.line([(0, i), (W, i)], fill=tuple(int(c1[k] * (1 - t) + c2[k] * t) for k in range(3)) + (255,))
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    if tpl["hintergrund"] == "blobs":
        for _ in range(6):
            r = rnd.randint(180, 420)
            x, y = rnd.randint(-100, W + 100), rnd.randint(-100, H + 100)
            ld.ellipse([x - r, y - r, x + r, y + r], fill=rgb(rnd.choice([pal["akzent"], pal["akzent2"]]), 90))
    elif tpl["hintergrund"] == "raster":
        for x in range(0, W, 90):
            ld.line([(x, 0), (x, H)], fill=rgb(pal["akzent"], 60), width=3)
        for y in range(0, H, 90):
            ld.line([(0, y), (W, y)], fill=rgb(pal["akzent2"], 50), width=3)
    else:
        for k in range(-H, W, 140):
            ld.line([(k, H), (k + H, 0)], fill=rgb(pal["akzent"], 70), width=46)
    # Themengrafik groß und unscharf im Hintergrund
    ic = draw_icon(icon_kind, 1100, pal)
    layer.alpha_composite(ic, (rnd.randint(-260, 160), rnd.randint(300, 900)))
    layer = layer.filter(ImageFilter.GaussianBlur(48))
    bg.alpha_composite(layer)
    vign = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    vd = ImageDraw.Draw(vign)
    for i in range(40):
        vd.rectangle([i * 12, i * 20, W - i * 12, H - i * 20], outline=(0, 0, 0, max(0, 110 - i * 3)), width=14)
    bg.alpha_composite(vign.filter(ImageFilter.GaussianBlur(30)))
    return bg


# --------------------------------------------------------------------------------------------------- Karten
def card_box(tpl):
    if tpl["layout"] == "karte_oben":
        return (60, 170, W - 60, 1000)
    if tpl["layout"] == "band":
        return (0, 300, W, 1120)
    return (70, 280, W - 70, 1130)


def _card_base(tpl, box):
    pal = PALETTEN[tpl["palette"]]
    w, h = box[2] - box[0], box[3] - box[1]
    im = Image.new("RGBA", (w + 80, h + 80), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if tpl["layout"] == "band":
        d.polygon([(0, 70), (w + 80, 0), (w + 80, h + 10), (0, h + 80)], fill=rgb(pal["karte"], 235))
        d.line([(0, 70), (w + 80, 0)], fill=rgb(pal["akzent"]), width=10)
        d.line([(0, h + 80), (w + 80, h + 10)], fill=rgb(pal["akzent2"]), width=6)
    else:
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([48, 58, w + 48, h + 58], radius=44, fill=(0, 0, 0, 150))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(18)))
        d.rounded_rectangle([40, 40, w + 40, h + 40], radius=44, fill=rgb(pal["karte"], 238), outline=rgb(pal["akzent"]), width=6)
        if tpl["layout"] == "karte_oben":
            d.rounded_rectangle([40, 40, w + 40, 64], radius=12, fill=rgb(pal["akzent"]))
    return im, 40, 40, w, h


def _source_line(d, ox, oy, w, h, pal, quellen_text):
    if quellen_text:
        f = font("semi", 30)
        t = "Quelle: " + quellen_text
        while d.textlength(t, font=f) > w - 80 and len(t) > 20:
            t = t[:-4] + "…"
        d.text((ox + 40, oy + h - 64), t, font=f, fill=rgb(pal["muted"], 230))


def _label(d, ox, oy, text, pal):
    if not text:
        return
    f = font("xbold", 40)
    tw = d.textlength(text.upper(), font=f)
    d.rounded_rectangle([ox + 40, oy + 50, ox + 40 + tw + 44, oy + 112], radius=30, fill=rgb(pal["akzent"]))
    d.text((ox + 62, oy + 58), text.upper(), font=f, fill=rgb(pal["bg1"]))


def render_card(g, tpl, p, quellen_text="", rolle_label=""):
    """Eine Grafik-Karte im Animationsfortschritt p (0..1). -> (RGBA-Bild, (x, y))"""
    pal = PALETTEN[tpl["palette"]]
    box = card_box(tpl)
    im, ox, oy, w, h = _card_base(tpl, box)
    d = ImageDraw.Draw(im)
    t = g.get("typ")
    _label(d, ox, oy, rolle_label, pal)
    inner_w = w - 120
    cx = ox + w // 2
    if t in ("zahl", "preis"):
        unit = "€" if t == "preis" else str(g.get("einheit", ""))
        val = float(g["wert"]) * ease_out(p / 0.85)
        txt = fmt_de(round(val) if float(g["wert"]).is_integer() else val, unit)
        f, lines = fit_font(d, fmt_de(float(g["wert"]), unit), "black", inner_w, 1, 190, 70)
        tw = d.textlength(txt, font=f)
        d.text((cx - tw / 2, oy + h * 0.36), txt, font=f, fill=rgb(pal["akzent"] if t == "zahl" else pal["akzent2"]))
        lf, ll = fit_font(d, str(g.get("label", "")), "bold", inner_w, 2, 64, 36)
        for i, l in enumerate(ll):
            d.text((cx - d.textlength(l, font=lf) / 2, oy + h * 0.62 + i * (lf.size + 10)), l, font=lf, fill=rgb(pal["text"]))
    elif t == "balken":
        ein = g["eintraege"][:5]
        mx = max(abs(float(e["wert"])) for e in ein) or 1
        unit = str(g.get("einheit", ""))
        top, rowh = oy + 150, (h - 260) / len(ein)
        lf = font("bold", 44)
        vf = font("black", 52)
        for i, e in enumerate(ein):
            pp = ease_out((p * (len(ein) + 1) - i) / 1.6)
            y = top + i * rowh
            d.text((ox + 60, y), str(e.get("label", ""))[:26], font=lf, fill=rgb(pal["text"]))
            bw = (inner_w - 20) * abs(float(e["wert"])) / mx * pp
            col = pal["akzent"] if i % 2 == 0 else pal["akzent2"]
            d.rounded_rectangle([ox + 60, y + 60, ox + 60 + max(bw, 24), y + 60 + min(70, rowh - 80)], radius=18, fill=rgb(col))
            vt = fmt_de(float(e["wert"]) * pp if not float(e["wert"]).is_integer() else round(float(e["wert"]) * pp), unit)
            d.text((ox + 60, y + 60 + min(70, rowh - 80) + 4), vt, font=vf, fill=rgb(pal["muted"]))
    elif t == "vergleich":
        unit = str(g.get("einheit", ""))
        L, R = g["links"], g["rechts"]
        mx = max(abs(float(L["wert"])), abs(float(R["wert"]))) or 1
        for k, (e, col) in enumerate(((L, pal["akzent"]), (R, pal["akzent2"]))):
            pp = ease_out(p * 1.5 - k * 0.3)
            x = ox + 70 + k * (w // 2)
            bh = (h - 430) * abs(float(e["wert"])) / mx * pp
            base = oy + h - 200
            d.rounded_rectangle([x, base - max(bh, 20), x + w // 2 - 170, base], radius=22, fill=rgb(col))
            vf, _ = fit_font(d, fmt_de(float(e["wert"]), unit), "black", w // 2 - 100, 1, 72, 36)
            d.text((x, base - max(bh, 20) - vf.size - 16), fmt_de(round(float(e["wert"]) * pp) if float(e["wert"]).is_integer() else float(e["wert"]) * pp, unit), font=vf, fill=rgb(pal["text"]))
            lf, ll = fit_font(d, str(e.get("label", "")), "bold", w // 2 - 100, 2, 44, 30)
            for i, l in enumerate(ll):
                d.text((x, base + 14 + i * (lf.size + 6)), l, font=lf, fill=rgb(pal["muted"]))
        vs = font("black", 56)
        d.ellipse([cx - 56, oy + h - 330, cx + 56, oy + h - 218], fill=rgb(pal["bg1"]), outline=rgb(pal["text"]), width=5)
        d.text((cx - d.textlength("VS", font=vs) / 2, oy + h - 308), "VS", font=vs, fill=rgb(pal["text"]))
    elif t == "specs":
        tf, tl = fit_font(d, str(g.get("titel", "")), "black", inner_w, 2, 72, 40)
        y = oy + 140
        for l in tl:
            d.text((ox + 60, y), l, font=tf, fill=rgb(pal["text"]))
            y += tf.size + 8
        y += 20
        rows = g["zeilen"][:6]
        kf, vf = font("semi", 40), font("xbold", 46)
        for i, row in enumerate(rows):
            pp = ease_out((p * (len(rows) + 1) - i) / 1.2)
            if pp <= 0:
                continue
            k, v = (list(row) + ["", ""])[:2]
            xo = ox + 60 + (1 - pp) * 120
            d.rounded_rectangle([xo, y, ox + w - 60, y + 96], radius=20, fill=rgb(pal["bg2"], int(200 * pp)))
            d.text((xo + 24, y + 26), str(k)[:14], font=kf, fill=rgb(pal["akzent"], int(255 * pp)))
            vfit, _ = fit_font(d, str(v), "xbold", inner_w - 300, 1, 46, 28)
            d.text((xo + 280, y + 22), str(v)[:40], font=vfit, fill=rgb(pal["text"], int(255 * pp)))
            y += 112
    elif t == "urteil":
        col = {"top": pal["akzent"], "okay": pal["akzent2"], "teuer": "#FF4A4A", "abwarten": pal["muted"]}.get(g.get("wertung"), pal["akzent"])
        sc = 1.7 - 0.7 * ease_back(p / 0.6)
        stamp = Image.new("RGBA", (900, 420), (0, 0, 0, 0))
        sd = ImageDraw.Draw(stamp)
        sd.rounded_rectangle([20, 20, 880, 400], radius=40, outline=rgb(col), width=16)
        f, lines = fit_font(sd, str(g.get("text", "")).upper(), "black", 780, 2, 120, 50)
        yy = 210 - len(lines) * (f.size + 6) / 2
        for l in lines:
            sd.text((450 - sd.textlength(l, font=f) / 2, yy), l, font=f, fill=rgb(col))
            yy += f.size + 6
        stamp = stamp.resize((max(1, int(900 * sc)), max(1, int(420 * sc))), Image.LANCZOS).rotate(-7, expand=True, resample=Image.BICUBIC)
        a = int(255 * min(1, p / 0.25))
        stamp.putalpha(stamp.getchannel("A").point(lambda v: v * a // 255))
        im.alpha_composite(stamp, (int(cx - stamp.width / 2), int(oy + h / 2 - stamp.height / 2)))
    else:  # titel / fakt
        big = t == "titel"
        f, lines = fit_font(d, str(g.get("text", "")), "black", inner_w, 4 if big else 5, 104 if big else 84, 44)
        total_h = len(lines) * (f.size + 12)
        y = oy + h * (0.42 if big else 0.5) - total_h / 2
        for i, l in enumerate(lines):
            pp = ease_out(p * 2.2 - i * 0.25)
            col = pal["text"] if i % 2 == 0 or not big else pal["akzent"]
            d.text((cx - d.textlength(l, font=f) / 2, y + (1 - pp) * 40), l, font=f, fill=rgb(col, int(255 * max(0, pp))))
            y += f.size + 12
        if big and g.get("unterzeile"):
            sf, sl = fit_font(d, str(g["unterzeile"]), "semi", inner_w, 2, 48, 32)
            for l in sl:
                d.text((cx - d.textlength(l, font=sf) / 2, y + 20), l, font=sf, fill=rgb(pal["muted"]))
                y += sf.size + 8
    _source_line(d, ox, oy, w, h, pal, quellen_text)
    return im, (box[0] - 40, box[1] - 40)


# --------------------------------------------------------------------------------------------------- Video
def timeline(segments, durations, pause):
    t, out = 0.0, []
    for s, dur in zip(segments, durations):
        out.append((t, t + dur + pause, s))
        t += dur + pause
    return out, t


def render_video(script, durations, quellen, tpl, fmt, out_path, cfg, seed="x"):
    """Stummes Grafik-Video rendern (Frames per Pipe an ffmpeg). -> Gesamtdauer s"""
    fps = int(cfg["schnitt"]["fps"])
    pause = float(cfg["schnitt"].get("segment_pause_s", 0.12))
    segs = script["segmente"]
    tl, total = timeline(segs, durations, pause)
    pub = {q["id"]: q["herausgeber"] for q in quellen}
    bg = background(tpl, ICON_FUER_FORMAT.get(fmt, "diagramm"), seed)
    icon = draw_icon(ICON_FUER_FORMAT.get(fmt, "diagramm"), 220, PALETTEN[tpl["palette"]])
    labels = {"hook": "", "fakt": "Fakt", "einordnung": "Einordnung", "urteil": "Urteil"}
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(fps),
           "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", "-pix_fmt", "yuv420p", out_path]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    n_frames = int(math.ceil(total * fps))
    cache_key, cache_bytes = None, None
    try:
        for fi in range(n_frames):
            t = fi / fps
            idx = next((i for i, (a, b, _) in enumerate(tl) if a <= t < b), len(tl) - 1)
            a, b, seg = tl[idx]
            anim = max(0.6, min(1.4, (b - a) * 0.55))
            p = (t - a) / anim
            p_in = (t - a) / 0.28
            key = (idx, round(min(p, 1.0), 3), round(min(p_in, 1.0), 3))
            if key == cache_key and cache_bytes is not None:
                proc.stdin.write(cache_bytes)
                continue
            frame = bg.copy()
            qtext = ", ".join(dict.fromkeys(pub.get(q, "") for q in seg.get("quellen") or [] if pub.get(q)))
            card, pos = render_card(seg["grafik"], tpl, min(p, 1.0), qtext, labels.get(seg.get("rolle"), ""))
            e = ease_out(min(p_in, 1.0))
            if e < 1:
                card.putalpha(card.getchannel("A").point(lambda v, e=e: int(v * e)))
            frame.alpha_composite(card, (int(pos[0] + (1 - e) * 160), int(pos[1])))
            if seg.get("rolle") == "hook" or tpl["layout"] == "karte_oben":
                # als „Sticker“ an der unteren Kartenecke, immer oberhalb der Untertitel (y ≈ 1300)
                ic_y = min(card_box(tpl)[3] - 70, 1190 - icon.height)
                frame.alpha_composite(icon, (W - icon.width - 50, ic_y))
            cache_bytes = frame.convert("RGB").tobytes()
            cache_key = key
            proc.stdin.write(cache_bytes)
        proc.stdin.close()
        err = proc.stderr.read().decode("utf-8", "replace")
        proc.stderr.close()
        if proc.wait() != 0:
            raise NewsError(f"Grafik-Video fehlgeschlagen: {err[-400:]}")
    except BrokenPipeError:
        raise NewsError(f"Grafik-Video fehlgeschlagen: {proc.stderr.read().decode('utf-8', 'replace')[-400:]}") from None
    return round(total, 3), tl


def preview_png(script, quellen, tpl, fmt, out_path, seed="x"):
    """Vorschaubild (Hook-Karte) für Bericht und Freigabe."""
    bg = background(tpl, ICON_FUER_FORMAT.get(fmt, "diagramm"), seed)
    seg = script["segmente"][0]
    card, pos = render_card(seg["grafik"], tpl, 1.0, "", "")
    bg.alpha_composite(card, pos)
    bg.convert("RGB").resize((540, 960), Image.LANCZOS).save(out_path, quality=88)
    return out_path
