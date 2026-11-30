"""Erzeugt die Clip-Arena-Moderatorfigur „Arena-Bot“ in 5 Posen (PNG mit Transparenz).

Gamer-Maskottchen im Sticker-Stil: Kopf = Clip-Arena-Logo (Blitz) als leuchtende Kugel mit Neon-Ring und
Gaming-Headset samt Mikro, lila Hoodie mit CLIP-ARENA-Schriftzug, dicke Kontur + Schatten (wirkt auf jedem
Hintergrund). Alles selbst gezeichnet – keine fremden Marken.

Eigenes Logo verwenden: SVG/PNG nach assets/branding/ legen und LOGO_PNG unten setzen; dann wird es statt des
gezeichneten Blitzes auf Kopf und Brust gesetzt. Eigene, fertige Figur: PNGs mit gleichen Namen nach
assets/moderator/ legen.

Aufruf: python3 tools/moderator_platzhalter.py
"""
import os

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

K = 3                      # Supersampling (Kantenglättung)
W, H = 620, 900            # Ausgabegröße
OUT = os.path.join(os.path.dirname(__file__), "..", "assets", "moderator")
FONT = "/usr/share/fonts/opentype/inter/Inter-Black.otf"
ROOT = os.path.join(os.path.dirname(__file__), "..")
LOGO_PNG = os.path.join(ROOT, "assets", "branding", "clip-arena-logo.png")      # komplettes Logo (Brust)
EMBLEM_PNG = os.path.join(ROOT, "assets", "branding", "clip-arena-emblem.png")  # CA + Krone (Kopf)

# Markenfarben laut Clip-Arena-Logo: Rot, Weiß, Schwarz
CYAN, PURPLE, PURPLE_D, PURPLE_DD = (255, 64, 64), (30, 31, 38), (20, 21, 27), (12, 12, 16)
RED, RED_D = (232, 18, 32), (150, 6, 18)
INK, NIGHT, WHITE, YELLOW = (10, 11, 18), (11, 13, 20), (244, 246, 251), (255, 225, 77)
GRAY, GRAY_D = (52, 56, 72), (32, 35, 48)


def s(*v):
    return [int(round(x * K)) for x in v]


def P(pts):
    return [(int(x * K), int(y * K)) for x, y in pts]


def glow(size, draw_fn, radius, color, strength=1.0):
    """Leuchten: Form zeichnen, weichzeichnen, eingefärbt zurückgeben."""
    m = Image.new("L", size, 0)
    draw_fn(ImageDraw.Draw(m))
    m = m.filter(ImageFilter.GaussianBlur(radius * K))
    if strength != 1.0:
        m = m.point(lambda v: min(255, int(v * strength)))
    layer = Image.new("RGBA", size, color + (0,))
    layer.putalpha(m)
    return layer


BOLT = [(-22, -100), (48, -100), (12, -18), (58, -18), (-38, 108), (-6, 14), (-52, 14)]


def bolt_pts(cx, cy, sc=1.0):
    return P([(cx + x * sc, cy + y * sc) for x, y in BOLT])


# ---------------------------------------------------------------------------------------------------
def draw_body(img):
    d = ImageDraw.Draw(img)
    cx = W / 2
    # Kapuze hinter dem Kopf
    d.ellipse(s(cx - 150, 330, cx + 150, 470), fill=PURPLE_DD)
    # Hoodie-Rumpf
    torso = [(cx - 205, H), (cx - 198, 520), (cx - 165, 445), (cx - 70, 420), (cx + 70, 420),
             (cx + 165, 445), (cx + 198, 520), (cx + 205, H)]
    d.polygon(P(torso), fill=PURPLE)
    # Schattierung rechts + Bündchen
    d.polygon(P([(cx + 60, 430), (cx + 165, 445), (cx + 198, 520), (cx + 205, H), (cx + 120, H)]), fill=PURPLE_D)
    d.rectangle(s(cx - 205, H - 38, cx + 205, H), fill=PURPLE_DD)
    for i in range(-190, 200, 18):
        d.line(s(cx + i, H - 36, cx + i, H - 4), fill=PURPLE_D, width=2 * K)
    # Neon-Kanten an den Schultern
    d.line(P([(cx - 198, 520), (cx - 165, 445), (cx - 70, 420)]), fill=RED, width=8 * K, joint="curve")
    d.line(P([(cx + 70, 420), (cx + 165, 445), (cx + 198, 520)]), fill=RED, width=8 * K, joint="curve")
    # Halsausschnitt + Kordeln
    d.pieslice(s(cx - 80, 375, cx + 80, 475), 0, 180, fill=PURPLE_DD)
    for x, ln in ((cx - 34, 120), (cx + 30, 104)):
        d.line(s(x, 468, x + (4 if x > cx else -4), 468 + ln), fill=WHITE, width=7 * K)
        d.rounded_rectangle(s(x - 7, 468 + ln, x + 7, 468 + ln + 22), radius=4 * K, fill=RED)
    # Brust-Logo: Blitz + CLIP ARENA
    if LOGO_PNG and os.path.exists(LOGO_PNG):
        logo = Image.open(LOGO_PNG).convert("RGBA")
        lw = 250
        lh = int(lw * logo.height / logo.width)
        logo = logo.resize(tuple(s(lw, lh)), Image.LANCZOS)
        img.alpha_composite(logo, tuple(s(cx - lw / 2, 600)))
    else:
        d.polygon(bolt_pts(cx - 92, 668, 0.36), fill=CYAN)
        f = ImageFont.truetype(FONT, 44 * K)
        d.text(s(cx - 68, 625), "CLIP", font=f, fill=WHITE)
        d.text(s(cx - 68, 672), "ARENA", font=f, fill=YELLOW)
    # Bauchtasche
    d.rounded_rectangle(s(cx - 120, 790, cx + 120, 860), radius=18 * K, outline=RED_D, width=5 * K)


def draw_head(img):
    cx, cy, r = W / 2, 225, 150
    size = img.size
    # Aura
    img.alpha_composite(glow(size, lambda d: d.ellipse(s(cx - r - 10, cy - r - 10, cx + r + 10, cy + r + 10), fill=255),
                             28, RED, 1.2))
    d = ImageDraw.Draw(img)
    # Headset-Bügel (hinter dem Kopf)
    d.arc(s(cx - r - 22, cy - r - 30, cx + r + 22, cy + r + 10), 190, 350, fill=GRAY_D, width=30 * K)
    d.arc(s(cx - r - 22, cy - r - 30, cx + r + 22, cy + r + 10), 205, 335, fill=RED, width=10 * K)
    # Kugel mit Verlauf
    for i in range(r, 0, -2):
        t = i / r
        col = tuple(int(NIGHT[k] * t + (58, 58, 66)[k] * (1 - t)) for k in range(3))
        ox, oy = -40 * (1 - t), -50 * (1 - t)
        d.ellipse(s(cx - i + ox, cy - i + oy, cx + i + ox, cy + i + oy), fill=col)
    # Neon-Ring doppelt
    d.ellipse(s(cx - r, cy - r, cx + r, cy + r), outline=RED, width=16 * K)
    d.ellipse(s(cx - r + 14, cy - r + 14, cx + r - 14, cy + r - 14), outline=WHITE, width=4 * K)
    # Glanzlicht
    d.arc(s(cx - r + 30, cy - r + 30, cx + r - 30, cy + r - 30), 200, 250, fill=(255, 255, 255), width=8 * K)
    # Logo-Blitz mit Leuchten
    if EMBLEM_PNG and os.path.exists(EMBLEM_PNG):
        em = Image.open(EMBLEM_PNG).convert("RGBA")
        ew = 232
        eh = int(ew * em.height / em.width)
        em = em.resize(tuple(s(ew, eh)), Image.LANCZOS)
        img.alpha_composite(glow(size, lambda m: m.ellipse(s(cx - 90, cy - 50, cx + 90, cy + 70), fill=255), 30, RED, 0.6))
        img.alpha_composite(em, tuple(s(cx - ew / 2, cy - eh / 2 + 6)))
    else:
        img.alpha_composite(glow(size, lambda m: m.polygon(bolt_pts(cx, cy, 1.0), fill=255), 14, CYAN, 1.6))
        d = ImageDraw.Draw(img)
        d.polygon(bolt_pts(cx, cy, 1.0), fill=CYAN)
        d.polygon(bolt_pts(cx - 4, cy - 4, 0.55), fill=(190, 250, 255))
    # Ohrmuscheln
    d = ImageDraw.Draw(img)
    for side in (-1, 1):
        x = cx + side * (r + 6)
        d.rounded_rectangle(s(x - 30, cy - 62, x + 30, cy + 62), radius=26 * K, fill=GRAY_D, outline=INK, width=4 * K)
        d.rounded_rectangle(s(x - 18, cy - 46, x + 18, cy + 46), radius=16 * K, outline=RED, width=6 * K)
    # Mikrofon-Arm links zum „Mund“
    d.line(P([(cx - r - 6, cy + 40), (cx - r + 10, cy + 120), (cx - 60, cy + 150)]), fill=GRAY_D, width=12 * K, joint="curve")
    d.ellipse(s(cx - 78, cy + 132, cx - 42, cy + 168), fill=INK)
    d.ellipse(s(cx - 72, cy + 138, cx - 48, cy + 162), fill=(255, 70, 90))  # On-Air-Lämpchen


def sleeve(d, pts, w=58):
    d.line(P(pts), fill=INK, width=(w + 10) * K, joint="curve")
    for p in (pts[0], pts[-1]):
        d.ellipse(s(p[0] - w / 2 - 5, p[1] - w / 2 - 5, p[0] + w / 2 + 5, p[1] + w / 2 + 5), fill=INK)
    d.line(P(pts), fill=PURPLE_D, width=w * K, joint="curve")
    for p in (pts[0], pts[-1]):
        d.ellipse(s(p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2), fill=PURPLE_D)
    d.line(P(pts[1:]), fill=PURPLE, width=(w - 18) * K, joint="curve")


def glove(d, p, kind="faust", angle=0):
    x, y = p
    if kind == "zeig":
        d.ellipse(s(x - 30, y - 26, x + 30, y + 26), fill=WHITE, outline=INK, width=4 * K)
        d.rounded_rectangle(s(x + 10, y - 50, x + 26, y - 12), radius=8 * K, fill=WHITE, outline=INK, width=4 * K)
    elif kind == "offen":
        d.ellipse(s(x - 32, y - 26, x + 32, y + 26), fill=WHITE, outline=INK, width=4 * K)
        for dx in (-20, -6, 8, 22):
            d.rounded_rectangle(s(x + dx - 6, y - 44, x + dx + 6, y - 14), radius=6 * K, fill=WHITE, outline=INK, width=3 * K)
    else:
        d.ellipse(s(x - 36, y - 33, x + 36, y + 33), fill=WHITE, outline=INK, width=4 * K)
        d.arc(s(x - 20, y - 14, x + 8, y + 14), 270, 90, fill=INK, width=3 * K)
    d.rectangle(s(x - 26, y + 18, x + 26, y + 30), fill=RED)  # Bündchen


POSEN = {
    "verschraenkt": lambda d: (sleeve(d, [(118, 480), (140, 770), (410, 755)]), sleeve(d, [(502, 480), (480, 790), (210, 745)]),
                               glove(d, (415, 750)), glove(d, (205, 740))),
    "zeigt": lambda d: (sleeve(d, [(118, 480), (110, 650), (140, 780)]), sleeve(d, [(502, 480), (560, 380), (575, 285)]),
                        glove(d, (140, 790)), glove(d, (575, 270), "zeig")),
    "nachdenklich": lambda d: (sleeve(d, [(118, 480), (150, 780), (430, 790)]), sleeve(d, [(502, 480), (540, 640), (400, 400)]),
                               glove(d, (435, 785)), glove(d, (398, 392))),
    "schulterzucken": lambda d: (sleeve(d, [(118, 480), (70, 620), (50, 540)]), sleeve(d, [(502, 480), (550, 620), (570, 540)]),
                                 glove(d, (50, 525), "offen"), glove(d, (570, 525), "offen")),
    "jubelt": lambda d: (sleeve(d, [(118, 480), (70, 360), (60, 230)]), sleeve(d, [(502, 480), (510, 640), (440, 760)]),
                         glove(d, (60, 215)), glove(d, (440, 770))),
}


def sticker(img, outline=7, shadow=10):
    """Dicke dunkle Kontur + weicher Schlagschatten (wie ausgeschnitten)."""
    a = img.split()[3]
    ring = a.filter(ImageFilter.MaxFilter(outline * 2 * K + 1))
    edge = Image.new("RGBA", img.size, INK + (255,))
    edge.putalpha(ring)
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    blur = ring.filter(ImageFilter.GaussianBlur(shadow * K)).point(lambda v: int(v * 0.55))
    sh.putalpha(ImageChops.offset(blur, 6 * K, 10 * K))
    out = Image.new("RGBA", img.size, (0, 0, 0, 0))
    aura = Image.new("RGBA", img.size, RED + (0,))
    aura.putalpha(a.filter(ImageFilter.MaxFilter(9 * K)).filter(ImageFilter.GaussianBlur(26 * K)).point(lambda v: int(v * 0.8)))
    out.alpha_composite(aura)
    out.alpha_composite(sh)
    out.alpha_composite(edge)
    out.alpha_composite(img)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    for old in os.listdir(OUT):
        if old.endswith(".png"):
            os.remove(os.path.join(OUT, old))
    pad = 30
    for name, pose in POSEN.items():
        base = Image.new("RGBA", ((W + 2 * pad) * K, (H + pad) * K), (0, 0, 0, 0))
        fig = Image.new("RGBA", (W * K, H * K), (0, 0, 0, 0))
        draw_body(fig)
        d = ImageDraw.Draw(fig)
        pose(d)
        draw_head(fig)
        base.alpha_composite(fig, (pad * K, pad * K))
        out = sticker(base).resize((W + 2 * pad, H + pad), Image.LANCZOS)
        out.save(os.path.join(OUT, f"{name}.png"))
        print("geschrieben:", name)


if __name__ == "__main__":
    main()
