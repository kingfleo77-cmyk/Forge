"""Post-production de l'épisode 1 : étalonnage final, pluie, grain, vignettage, titres, carton de fin,
puis encodage MP4 H.264 + AAC (version propre + version sous-titrée).

Usage : python3 post_ep01.py [--encode-only] [--preview]   (python système : numpy + Pillow)
Entrées : EPISODE_01/RENDERS/SC0x/####.png  (rendu 720x1280 ou 1080x1920)
Sorties : EPISODE_01/RENDERS/post/####.jpg ; EPISODE_01/FINAL/*.mp4
"""
import json, math, os, random, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EP = os.path.join(ROOT, "EPISODE_01")
TL = json.load(open(os.path.join(EP, "EDITS", "timeline_ep01.json"), encoding="utf-8"))
W, H, FPS = 1080, 1920, 30
POST = os.path.join(EP, "RENDERS", "post")
FINAL = os.path.join(EP, "FINAL")
AUDIO = os.path.join(EP, "AUDIO", "ep01_mix.wav")
INTER = "/usr/share/fonts/opentype/inter/InterDisplay-{}.otf"
os.makedirs(POST, exist_ok=True); os.makedirs(FINAL, exist_ok=True)
LAST = TL["scenes"][-1]["frame_end"]
TOTAL = int(round(TL["duration"] * FPS))


def fnt(style, size):
    return ImageFont.truetype(INTER.format(style), size)


def scene_of(f):
    for s in TL["scenes"]:
        if s["frame_start"] <= f <= s["frame_end"]:
            return s["id"]


# ------------------------------------------------------------- éléments pré-calculés
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
r = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H / 2) / (H * 0.62)) ** 2)
VIGNETTE = np.clip(1.0 - 0.42 * np.clip(r - 0.35, 0, None) ** 1.6, 0.45, 1.0)[..., None]

rnd = random.Random(42)
DROPS = [dict(x=rnd.uniform(-200, W), y=rnd.uniform(0, H), v=rnd.uniform(38, 95), l=rnd.uniform(22, 85),
              a=rnd.uniform(0.05, 0.22), w=rnd.choice((1, 1, 1, 2))) for _ in range(420)]
# intensité de pluie par plan (moins présente dans les très gros plans d'hologramme)
RAIN_SCALE = {"SC01": 0.65, "SC02": 1.0, "SC03": 1.0, "SC04": 0.7, "SC05": 1.0, "SC06": 1.0}


def rain_layer(f, k):
    lay = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(lay)
    for p in DROPS:
        y = (p["y"] + p["v"] * f) % (H + 200) - 100
        x = (p["x"] + 0.13 * p["v"] * f) % (W + 200) - 100
        d.line([(x, y), (x + 0.13 * p["l"], y + p["l"])], fill=int(255 * p["a"] * k), width=p["w"])
    return np.asarray(lay.filter(ImageFilter.GaussianBlur(0.8)), np.float32)[..., None] / 255.0


def text_glow(img, xy, s, font, fill, glow=(255, 60, 160), radius=16, spacing=0, alpha=1.0, anchor="mm"):
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if spacing:
        wsum = sum(d.textlength(c, font=font) for c in s) + spacing * (len(s) - 1)
        x = xy[0] - wsum / 2
        for c in s:
            d.text((x, xy[1]), c, font=font, fill=fill + (255,), anchor="lm")
            x += d.textlength(c, font=font) + spacing
    else:
        d.text(xy, s, font=font, fill=fill + (255,), anchor=anchor)
    g = lay.filter(ImageFilter.GaussianBlur(radius))
    gl = Image.new("RGBA", img.size, glow + (0,)); gl.putalpha(g.getchannel("A").point(lambda v: int(min(255, v * 1.6))))
    out = Image.alpha_composite(img.convert("RGBA"), Image.blend(Image.new("RGBA", img.size, (0, 0, 0, 0)), gl, alpha))
    lay.putalpha(lay.getchannel("A").point(lambda v: int(v * alpha)))
    return Image.alpha_composite(out, lay)


def fade(t, a, b, fi=0.6, fo=0.6):
    if t < a or t > b:
        return 0.0
    return max(0.0, min(1.0, (t - a) / fi, (b - t) / fo))


def titles(img, t):
    a = fade(t, 0.8, 4.6, 1.0, 0.9)
    if a > 0:
        img = text_glow(img, (W / 2, 560), "CYBERPINK", fnt("Black", 132), (255, 228, 244), spacing=10, alpha=a, radius=22)
        img = text_glow(img, (W / 2, 680), "LES DERNIERS SURVIVANTS", fnt("SemiBold", 40), (255, 150, 205), spacing=9, alpha=a * 0.95, radius=10)
    a = fade(t, 2.2, 6.4, 0.9, 0.9)
    if a > 0:
        img = text_glow(img, (W / 2, 790), "ÉPISODE 1 — LE DERNIER COUCHER DE SOLEIL", fnt("Medium", 32), (240, 220, 255), spacing=3, alpha=a * 0.9, radius=8, glow=(140, 60, 255))
    return img


def end_card(t):
    """Carton final : noir, impact 92,9 ; CYBERPINK 93,3 ; ÉPISODE 2 94,3 ; fondu 97,3."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    a1 = fade(t, 93.3, 97.3, 0.5, 1.0)
    a2 = fade(t, 94.3, 97.3, 0.8, 1.0)
    if a1 > 0:
        img = text_glow(img, (W / 2, 880), "CYBERPINK", fnt("Black", 120), (255, 225, 242), spacing=10, alpha=a1, radius=24)
    if a2 > 0:
        img = text_glow(img, (W / 2, 1010), "ÉPISODE 2", fnt("SemiBold", 44), (255, 120, 190), spacing=8, alpha=a2, radius=10)
        img = text_glow(img, (W / 2, 1075), "LES OUBLIÉS", fnt("Bold", 64), (255, 200, 230), spacing=12, alpha=a2, radius=14)
    return img.convert("RGB")


def process(f):
    t = (f - 1) / FPS
    out = os.path.join(POST, f"{f:04d}.jpg")
    if f > LAST:
        end_card(t).save(out, quality=95)
        return
    sc = scene_of(f)
    src = os.path.join(EP, "RENDERS", sc, f"{f:04d}.png")
    img = finish(Image.open(src).convert("RGB"), f, sc, t)
    img.save(out, quality=95)


def bloom_ca(im):
    """Halo lumineux des néons (deux échelles) + légère aberration chromatique radiale."""
    small = im.resize((W // 4, H // 4), Image.BILINEAR)
    a = np.asarray(small, np.float32) / 255.0
    lum = a.max(axis=2, keepdims=True)
    hi = Image.fromarray((np.clip((lum - 0.55) / 0.45, 0, 1) * a * 255).astype(np.uint8))
    g1 = np.asarray(hi.filter(ImageFilter.GaussianBlur(4)).resize((W, H), Image.BILINEAR), np.float32) / 255.0
    g2 = np.asarray(hi.filter(ImageFilter.GaussianBlur(16)).resize((W, H), Image.BILINEAR), np.float32) / 255.0
    base = np.asarray(im, np.float32) / 255.0
    # aberration chromatique : canaux R et B légèrement agrandis / réduits
    r = im.getchannel("R").resize((int(W * 1.0025), int(H * 1.0025)), Image.BILINEAR)
    r = r.crop(((r.width - W) // 2, (r.height - H) // 2, (r.width - W) // 2 + W, (r.height - H) // 2 + H))
    b = im.getchannel("B").resize((int(W * 0.9975), int(H * 0.9975)), Image.BILINEAR)
    bb = Image.new("L", (W, H)); bb.paste(b, ((W - b.width) // 2, (H - b.height) // 2)); bb.paste(im.getchannel("B").crop((0, 0, W, 2)), (0, 0))
    base[..., 0] = np.asarray(r, np.float32) / 255.0
    bch = np.asarray(bb, np.float32) / 255.0
    base[..., 2] = np.where(bch > 0, bch, base[..., 2])
    glow = 0.55 * g1 + 0.45 * g2
    return 1 - (1 - base) * (1 - np.clip(glow, 0, 1))


def finish(im, f, sc, t):
    if im.size != (W, H):
        im = im.resize((W, H), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.6, percent=55, threshold=2))
    a = bloom_ca(im)
    # pluie (écran) teintée rose-lavande
    rl = rain_layer(f, RAIN_SCALE[sc])
    a = 1 - (1 - a) * (1 - rl * np.array([0.92, 0.82, 1.0], np.float32))
    # étalonnage : noirs légèrement violets, hautes lumières douces
    a = a * 0.97 + np.array([0.012, 0.0, 0.022], np.float32)
    a = a * VIGNETTE
    # grain argentique
    g = np.random.default_rng(f).normal(0, 0.018, (H, W, 1)).astype(np.float32)
    a = np.clip(a + g * (0.6 + 0.4 * a), 0, 1)
    img = Image.fromarray((a * 255 + 0.5).astype(np.uint8))
    if t < 6.5:
        img = titles(img, t).convert("RGB")
    return img


def subtitle_frame(img, t):
    for ln in TL["lines"]:
        if ln["start"] <= t <= ln["end"] + 0.25:
            d = ImageDraw.Draw(img)
            f = fnt("SemiBold", 44)
            words, lines, cur = ln["text"].split(), [], ""
            for w_ in words:
                if d.textlength(cur + " " + w_, font=f) > 900 and cur:
                    lines.append(cur); cur = w_
                else:
                    cur = (cur + " " + w_).strip()
            lines.append(cur)
            y = 1560 - 30 * (len(lines) - 1)
            for l in lines:
                d.text((W / 2, y), l, font=f, fill=(255, 255, 255), anchor="mm", stroke_width=4, stroke_fill=(20, 5, 25))
                y += 60
    return img


VBITRATE = os.environ.get("VBITRATE", "6500k")   # ~80 Mo / épisode (< 100 Mo, limite GitHub par fichier)


def encode(subs=False):
    """H.264 High, 2 passes à débit cible (le grain image rend le CRF 18 énorme : ~48 Mb/s)."""
    name = "CYBERPINK_EP01_LeDernierCoucherDeSoleil" + ("_soustitres" if subs else "") + ".mp4"
    out = os.path.join(FINAL, name)
    log = os.path.join(POST, "x264_2pass")
    for npass in (1, 2):
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", AUDIO, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "slow", "-b:v", VBITRATE,
               "-maxrate", "12M", "-bufsize", "24M", "-pass", str(npass), "-passlogfile", log, "-profile:v", "high",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-shortest"]
        cmd += ["-f", "mp4", os.devnull] if npass == 1 else [out]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for f in range(1, TOTAL + 1):
            im = Image.open(os.path.join(POST, f"{f:04d}.jpg")).convert("RGB")
            if subs:
                im = subtitle_frame(im, (f - 1) / FPS)
            p.stdin.write(im.tobytes())
        p.stdin.close(); p.wait()
    print("[mp4]", out)


if __name__ == "__main__":
    if "--preview" in sys.argv:   # applique la finition à des vignettes de contrôle
        for path in sys.argv[sys.argv.index("--preview") + 1].split(","):
            f = int(os.path.basename(path).split("_")[1][:4]); sc = scene_of(f)
            finish(Image.open(path).convert("RGB"), f, sc, (f - 1) / FPS).save(path.replace(".png", "_post.jpg"), quality=92)
        sys.exit()
    if "--encode-only" not in sys.argv:
        from multiprocessing import Pool
        with Pool(int(os.environ.get("JOBS", "2"))) as pool:
            frames = range(1, TOTAL + 1)
            if "--frames" in sys.argv:   # ex. --frames 1366-1557,2038-2100 : ne refinit que ces images
                frames = [f for r in sys.argv[sys.argv.index("--frames") + 1].split(",")
                          for f in range(int(r.split("-")[0]), int(r.split("-")[1]) + 1)]
            for i, _ in enumerate(pool.imap(process, frames, chunksize=8)):
                if i % 300 == 0:
                    print("[post]", i, flush=True)
    encode(False)
    encode(True)
