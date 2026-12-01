"""Génère les textures originales de CYBERPINK (publicités holographiques fictives, interfaces Lumen).
Polices : Inter / JetBrains Mono (SIL Open Font License — usage commercial autorisé).
Usage : python3 textures.py
"""
import math, os, random
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "ASSETS", "VFX", "textures")
os.makedirs(OUT, exist_ok=True)
INTER = "/usr/share/fonts/opentype/inter/InterDisplay-{}.otf"
MONO = "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-{}.ttf"


def F(style, size, mono=False):
    return ImageFont.truetype((MONO if mono else INTER).format(style), size)


def glow(im, radius=14, strength=1.0):
    g = im.filter(ImageFilter.GaussianBlur(radius))
    return Image.blend(im, Image.eval(Image.composite(g, im, g.convert("L")), lambda v: v), 0) if strength == 0 else Image.alpha_composite(g, im)


def text_c(d, xy, s, font, fill, anchor="mm", spacing=0):
    if spacing:
        # tracking manuel
        w = sum(d.textlength(c, font=font) + spacing for c in s) - spacing
        x = xy[0] - w / 2 if anchor[0] == "m" else xy[0]
        for c in s:
            d.text((x, xy[1]), c, font=font, fill=fill, anchor="l" + anchor[1])
            x += d.textlength(c, font=font) + spacing
    else:
        d.text(xy, s, font=font, fill=fill, anchor=anchor)


def scan(im, step=4, alpha=40):
    d = ImageDraw.Draw(im)
    for y in range(0, im.height, step):
        d.line([(0, y), (im.width, y)], fill=(0, 0, 0, alpha))
    return im


def save(im, name):
    im.save(os.path.join(OUT, name))
    print("  ", name, im.size)


# --------------------------------------------------------------- publicités

def ad_propagande():
    W, H = 768, 1280
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    cx, cy = W // 2, 470
    for r, a in [(300, 60), (250, 120), (200, 200), (150, 255)]:
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(255, 90, 170, a), width=6)
    d.ellipse([cx - 95, cy - 95, cx + 95, cy + 95], fill=(255, 70, 160, 255))
    for k in range(12):
        an = k * math.pi / 6
        d.line([(cx + 160 * math.cos(an), cy + 160 * math.sin(an)), (cx + 240 * math.cos(an), cy + 240 * math.sin(an))], fill=(255, 140, 200, 200), width=4)
    text_c(d, (cx, 880), "LE CŒUR ROSE", F("Black", 92), (255, 220, 240, 255))
    text_c(d, (cx, 990), "VEILLE SUR VOUS", F("Bold", 70), (255, 110, 190, 255), spacing=6)
    text_c(d, (cx, 1120), "ÉNERGIE ÉTERNELLE · DEPUIS 212 ANS", F("Medium", 30, False), (255, 170, 215, 220))
    save(scan(glow(im, 18)), "ad_propagande.png")


def ad_neostrata():
    W, H = 640, 1280
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for i in range(7):
        w = 60 + i * 34; y = 700 - i * 75
        d.rectangle([W // 2 - w // 2, y, W // 2 + w // 2, y + 60], outline=(60, 230, 255, 255), width=5)
    text_c(d, (W // 2, 860), "NÉOSTRATA", F("Black", 88), (120, 240, 255, 255))
    text_c(d, (W // 2, 960), "VIVEZ PLUS HAUT", F("SemiBold", 52), (200, 120, 255, 255), spacing=4)
    text_c(d, (W // 2, 1060), "RÉSIDENCES NIVEAU 300+", F("Medium", 32), (150, 220, 255, 220))
    save(scan(glow(im, 16)), "ad_neostrata.png")


def ad_luma():
    W, H = 640, 1280
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([W // 2 - 90, 220, W // 2 + 90, 760], 60, outline=(255, 40, 150, 255), width=10)
    d.rounded_rectangle([W // 2 - 50, 160, W // 2 + 50, 230], 20, fill=(255, 40, 150, 255))
    text_c(d, (W // 2, 500), "7", F("Black", 220), (255, 120, 200, 255))
    text_c(d, (W // 2, 900), "LUMA-7", F("Black", 120), (255, 60, 170, 255))
    text_c(d, (W // 2, 1010), "L'ÉCLAT EN BOUTEILLE", F("SemiBold", 40), (255, 190, 230, 255))
    save(scan(glow(im, 16)), "ad_luma7.png")


def sign_roseway():
    W, H = 1280, 320
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([10, 10, W - 10, H - 10], 30, outline=(60, 230, 255, 255), width=8)
    text_c(d, (W // 2, H // 2 - 10), "ROSEWAY", F("Black", 170), (110, 240, 255, 255), spacing=14)
    text_c(d, (W // 2, H - 45), "BELVÉDÈRE 9 · TRANSIT AÉRIEN", F("SemiBold", 34), (60, 230, 255, 230))
    save(glow(im, 12), "sign_roseway.png")


def sign_vertical(name, txt, col):
    W, H = 220, 1400
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle([8, 8, W - 8, H - 8], outline=col + (255,), width=6)
    f = F("Black", 130)
    y = 110
    for c in txt:
        if c == " ":
            y += 80; continue
        text_c(d, (W // 2, y), c, f, col + (255,)); y += 150
    save(glow(im, 10), name)


# --------------------------------------------------------------- interfaces Lumen (hologrammes)
HW, HH = 1024, 1280
RED = (255, 50, 60); CY = (60, 230, 255); PK = (255, 90, 170); WH = (235, 245, 255)


def holo_base(col):
    im = Image.new("RGBA", (HW, HH), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    m = 40
    d.rectangle([m, m, HW - m, HH - m], outline=col + (150,), width=3)
    for (x, y, sx, sy) in [(m, m, 1, 1), (HW - m, m, -1, 1), (m, HH - m, 1, -1), (HW - m, HH - m, -1, -1)]:
        d.line([(x, y), (x + sx * 90, y)], fill=col + (255,), width=9)
        d.line([(x, y), (x, y + sy * 90)], fill=col + (255,), width=9)
    return im, d


def holo_alert():
    im, d = holo_base(RED)
    text_c(d, (HW // 2, 140), "⚠ ALERTE PLANÉTAIRE ⚠", F("Bold", 50, True), RED + (255,))
    d.polygon([(HW // 2, 230), (HW // 2 - 110, 420), (HW // 2 + 110, 420)], outline=RED + (255,), width=10)
    text_c(d, (HW // 2, 350), "!", F("ExtraBold", 120, True), RED + (255,))
    text_c(d, (HW // 2, 540), "CŒUR ROSE", F("ExtraBold", 110, True), (255, 90, 100, 255))
    text_c(d, (HW // 2, 760), "4 %", F("ExtraBold", 260, True), (255, 60, 70, 255))
    text_c(d, (HW // 2, 950), "D'ÉNERGIE RESTANTE", F("Bold", 64, True), (255, 120, 120, 255))
    x0, x1, y = 150, HW - 150, 1060
    d.rectangle([x0, y, x1, y + 60], outline=RED + (255,), width=5)
    d.rectangle([x0 + 8, y + 8, x0 + 8 + int((x1 - x0 - 16) * 0.04), y + 52], fill=RED + (255,))
    for k in range(1, 10):
        xx = x0 + (x1 - x0) * k / 10
        d.line([(xx, y + 60), (xx, y + 80)], fill=RED + (200,), width=3)
    text_c(d, (HW // 2, 1180), "NIVEAU CRITIQUE · DÉFAILLANCE EN COURS", F("Medium", 34, True), (255, 110, 110, 230))
    save(scan(glow(im, 10)), "holo_01_alerte.png")


def holo_transmission():
    im, d = holo_base(CY)
    text_c(d, (HW // 2, 150), "TRANSMISSION CACHÉE", F("ExtraBold", 74, True), CY + (255,))
    text_c(d, (HW // 2, 240), "SOURCE : ARCHIVES SCELLÉES — AN 0", F("Medium", 34, True), CY + (220,))
    rnd = random.Random(3)
    y = 340
    for i in range(13):
        s = "".join(rnd.choice("0123456789ABCDEF ") for _ in range(30))
        a = 255 if i > 8 else 120
        d.text((110, y), s, font=F("Regular", 36, True), fill=CY + (a,)); y += 50
    d.rectangle([110, 1110, HW - 110, 1170], outline=CY + (255,), width=4)
    d.rectangle([118, 1118, 118 + int((HW - 236) * 0.82), 1162], fill=CY + (220,))
    text_c(d, (HW // 2, 1080), "DÉCRYPTAGE 82 %", F("Bold", 36, True), WH + (255,))
    save(scan(glow(im, 10)), "holo_02_transmission.png")


def holo_starmap():
    im, d = holo_base(CY)
    cx, cy = HW // 2, 600
    rnd = random.Random(7)
    for _ in range(420):
        x, y = rnd.randint(60, HW - 60), rnd.randint(80, 1100)
        r = rnd.choice([1, 1, 1, 2, 2, 3])
        d.ellipse([x - r, y - r, x + r, y + r], fill=WH + (rnd.randint(120, 255),))
    for r in (120, 240, 360, 470):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=CY + (90,), width=2)
    d.line([(cx, 120), (cx, 1080)], fill=CY + (70,), width=2); d.line([(80, cy), (HW - 80, cy)], fill=CY + (70,), width=2)
    sx, sy = 250, 860; tx, ty = 760, 330
    d.ellipse([sx - 16, sy - 16, sx + 16, sy + 16], fill=PK + (255,))
    text_c(d, (sx, sy + 50), "CYBERPINK", F("Bold", 32, True), PK + (255,))
    for k in range(0, 40, 2):
        a = k / 40; b = (k + 1) / 40
        d.line([(sx + (tx - sx) * a, sy + (ty - sy) * a - 120 * math.sin(math.pi * a)),
                (sx + (tx - sx) * b, sy + (ty - sy) * b - 120 * math.sin(math.pi * b))], fill=CY + (255,), width=5)
    d.ellipse([tx - 30, ty - 30, tx + 30, ty + 30], fill=(120, 255, 200, 255))
    for r in (55, 80):
        d.ellipse([tx - r, ty - r, tx + r, ty + r], outline=CY + (255,), width=5)
    text_c(d, (tx, ty - 125), "ÉDEN-4", F("ExtraBold", 64, True), (140, 255, 210, 255))
    text_c(d, (HW // 2, 1150), "COORD. 41°12'07\" / -08°55'31\" · 7,8 AL", F("Bold", 38, True), CY + (255,))
    text_c(d, (HW // 2, 1210), "PLANÈTE HABITABLE CONFIRMÉE", F("Medium", 32, True), (140, 255, 210, 255))
    save(scan(glow(im, 8)), "holo_03_carte.png")


def holo_eden(n):
    im, d = holo_base(CY)
    text_c(d, (HW // 2, 140), "ARCHIVE // NIVEAU ALPHA", F("Medium", 36, True), CY + (200,))
    rows = [("PROJET ÉDEN", F("ExtraBold", 100, True), CY, 300),
            ("ÉVACUATION D'URGENCE", F("Bold", 62, True), WH, 470),
            ("VAISSEAU DISPONIBLE : 1", F("Bold", 62, True), WH, 640)]
    for i, (s, f, c, y) in enumerate(rows[:n]):
        text_c(d, (HW // 2, y), s, f, c + (255,))
    if n >= 3:
        # silhouette du vaisseau
        x, y = HW // 2, 760
        d.polygon([(x - 160, y + 40), (x + 160, y + 40), (x + 60, y), (x - 60, y)], outline=CY + (255,), width=4)
        d.polygon([(x - 40, y), (x + 40, y), (x, y - 50)], outline=CY + (255,), width=4)
    if n >= 4:
        d.rectangle([90, 880, HW - 90, 1120], outline=RED + (255,), width=6, fill=(255, 40, 50, 60))
        text_c(d, (HW // 2, 950), "CAPACITÉ DE SURVIE :", F("Bold", 58, True), (255, 120, 120, 255))
        text_c(d, (HW // 2, 1050), "2 PERSONNES", F("ExtraBold", 92, True), (255, 70, 80, 255))
    save(scan(glow(im, 9)), f"holo_04_eden_{n}.png")


def holo_depart(t):
    im, d = holo_base(RED)
    text_c(d, (HW // 2, 150), "SYSTÈME DE LANCEMENT", F("Bold", 54, True), (255, 120, 120, 255))
    text_c(d, (HW // 2, 230), "VAISSEAU ASTRÉE", F("Medium", 40, True), (255, 150, 150, 230))
    d.rectangle([90, 330, HW - 90, 600], outline=RED + (255,), width=6, fill=(255, 30, 40, 50))
    text_c(d, (HW // 2, 410), "ACCÈS AU VAISSEAU :", F("Bold", 58, True), WH + (255,))
    text_c(d, (HW // 2, 520), "ZONE INTERDITE", F("ExtraBold", 92, True), (255, 60, 70, 255))
    text_c(d, (HW // 2, 760), "DÉPART", F("Bold", 70, True), WH + (255,))
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    text_c(d, (HW // 2, 930), f"{h:02d}:{m:02d}:{s:02d}", F("ExtraBold", 190, True), (255, 70, 80, 255))
    text_c(d, (HW // 2, 1150), "CHAMBRE DU NOYAU · AUTORISATION REQUISE", F("Medium", 32, True), (255, 120, 120, 220))
    save(scan(glow(im, 9)), f"holo_05_depart_{t:05d}.png")


def sky_cracks_dummy():
    pass


if __name__ == "__main__":
    ad_propagande(); ad_neostrata(); ad_luma(); sign_roseway()
    sign_vertical("sign_v_nuit.png", "NUIT ROSE", (255, 70, 170))
    sign_vertical("sign_v_orbite.png", "ORBITE", (90, 220, 255))
    sign_vertical("sign_v_kiro.png", "KIRO", (200, 110, 255))
    holo_alert(); holo_transmission(); holo_starmap()
    for n in (1, 2, 3, 4):
        holo_eden(n)
    for t in range(6 * 3600, 6 * 3600 - 9, -1):
        holo_depart(t)
