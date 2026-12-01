"""CYBERPINK — Épisode 1 : bruitages et ambiances (synthèse numpy, 100 % originaux).

1. Génère une bibliothèque de sons réutilisables pour toute la série -> ASSETS/SOUND/*.wav
2. Les cale sur les événements du découpage -> EPISODE_01/AUDIO/SFX/ep01_sfx.wav (+ stems)
"""
import os
import numpy as np
from audio_common import *

LIB = os.path.join(ROOT, "ASSETS", "SOUND")
OUT = os.path.join(EP, "AUDIO", "SFX")
END = 92.5            # passage au noir : tout se tait


# ================================================================ bibliothèque
def amb_city(n, seed=10):
    """Rumeur de mégapole : grave large bande + bourdonnement électrique + trafic lointain."""
    out = np.zeros((2, n)); t = np.arange(n) / SR
    for ch in range(2):
        b = lp(brown(n, seed + ch), 350) * 0.35
        p = bp(pink(n, seed + 5 + ch), 300, 2500) * 0.05
        swell = 0.6 + 0.4 * np.sin(2 * np.pi * (0.05 + 0.02 * ch) * t + ch)
        out[ch] = b + p * swell
    hum = sum(np.sin(2 * np.pi * f * t) / k for k, f in enumerate([60, 120, 180, 240], 1)) * 0.02
    hum *= 0.7 + 0.3 * np.sin(2 * np.pi * 0.13 * t)
    out += hum
    return out


def amb_wind(n, seed=20):
    out = np.zeros((2, n)); t = np.arange(n) / SR
    for ch in range(2):
        g = 0.5 + 0.5 * np.sin(2 * np.pi * 0.07 * t + ch * 1.3) * np.sin(2 * np.pi * 0.023 * t + 0.5)
        c = 350 + 500 * g
        w = sweep_lp(pink(n, seed + ch), c, block=512, q=1.8)
        out[ch] = hp(w, 120) * (0.35 + 0.65 * g)
    return out * 0.5


def amb_rain(n, seed=30):
    r = rng(seed); out = np.zeros((2, n))
    for ch in range(2):
        out[ch] = bp(noise(n, seed + ch), 2500, 11000) * 0.06
        # gouttes sur métal / verre
        for _ in range(int(n / SR * 25)):
            a = r.integers(0, n - 2000); d = r.uniform(0.3, 1.0)
            f = r.uniform(2500, 7000); k = np.arange(400)
            out[ch, a:a + 400] += d * 0.03 * np.sin(2 * np.pi * f * k / SR) * np.exp(-k / 40)
    return out


def whoosh_doppler(dur=3.0, v=60.0, d_min=12.0, f_eng=165.0, seed=40, direction=1):
    """Véhicule volant qui passe : moteur électrique + souffle, Doppler + panoramique."""
    n = int(dur * SR); t = np.arange(n) / SR - dur / 2
    x = v * t; dist = np.sqrt(x ** 2 + d_min ** 2)
    c = 343.0
    vr = v * x / dist                                    # vitesse radiale (+ = s'éloigne)
    fac = c / (c + vr)
    eng = sum(saw(f_eng * k * fac, n, k * .1) / k for k in (1, 2, 3)) * 0.4
    eng += 0.3 * sine(f_eng * 4.02 * fac, n)
    wind = noise(n, seed)
    cut = 600 + 3500 * (d_min / dist)
    sig = sweep_lp(eng, cut * 0.8) + 0.8 * sweep_lp(wind, cut, q=1.2)
    amp = (d_min / dist) ** 1.3
    pn = np.clip(direction * x / (np.abs(x) + d_min), -1, 1) * 0.9
    return fade(pan(sig * amp, pn) * 0.5, 0.05, 0.1)


def holo_buzz(dur=1.2, seed=50, flicker=True):
    n = int(dur * SR); t = np.arange(n) / SR; r = rng(seed)
    b = (saw(120, n) * 0.3 + 0.2 * sine(240, n))
    b = bp(b, 100, 3000)
    sh = sine(2400 + 300 * np.sin(2 * np.pi * 7 * t), n) * 0.05
    crack = np.zeros(n)
    for _ in range(int(dur * 30)):
        a = r.integers(0, n - 300); crack[a:a + 300] += r.uniform(-1, 1) * np.exp(-np.arange(300) / 30)
    crack = hp(crack, 2000) * 0.5
    g = np.ones(n)
    if flicker:
        steps = np.repeat(r.random(int(dur * 25) + 1) > 0.35, int(SR / 25))[:n]
        g = 0.3 + 0.7 * steps
    y = (b * g + sh * g + crack) * 0.5
    return fade(y, 0.01, 0.15)


def ui_beep(f=1800, dur=0.09, amp=0.3, two=False):
    n = int(dur * SR); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * f * t) * np.minimum(1, t / 0.003) * np.exp(-t / (dur / 2.5))
    if two:
        y = np.concatenate([y, np.zeros(int(0.05 * SR)), np.sin(2 * np.pi * f * 1.5 * t) * np.exp(-t / (dur / 2.5))])
    return y * amp


def typing(dur=0.45, seed=60):
    r = rng(seed); n = int(dur * SR); y = np.zeros(n); t = 0.0
    while t < dur - 0.03:
        a = int(t * SR); k = np.arange(600)
        y[a:a + 600] += np.sin(2 * np.pi * r.uniform(2500, 4200) * k / SR) * np.exp(-k / 70) * r.uniform(0.4, 1)
        t += r.uniform(0.03, 0.06)
    return y * 0.15


def power_down(dur=1.4, f0=420, f1=40, amp=0.4, seed=70):
    """Coupure électrique : claquement de relais + chute de tonalité + extinction du bourdonnement."""
    n = int(dur * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 3.2)
    y = (saw(f, n) * 0.4 + sine(f * 0.5, n) * 0.6)
    y = lp(y, 1500) * np.exp(-t * 2.2)
    click = hp(noise(n, seed), 1500) * np.exp(-t * 200) * 0.8
    thump = sine(55 * np.exp(-t * 2), n) * np.exp(-t * 6) * 0.6
    return (y + click + thump) * amp


def rumble(dur=3.0, amp=0.6, seed=80):
    """Secousse : coup sourd + grondement + vibration de structures métalliques."""
    n = int(dur * SR); t = np.arange(n) / SR
    boom = sine(48 * np.exp(-t * 0.6) + 18, n) * np.exp(-t * 1.1) * np.minimum(1, t / 0.01)
    rum = lp(brown(n, seed), 120) * np.exp(-t * 0.9) * 0.8
    rattle = bp(noise(n, seed + 1), 800, 3000) * (np.abs(np.sin(2 * np.pi * 9 * t)) ** 4) * np.exp(-t * 1.5) * 0.15
    y = np.tanh((boom + rum) * 1.5) + rattle
    return y * amp


def collapse(dur=2.6, amp=0.5, seed=90):
    """Effondrement lointain : grondement + chocs de débris aléatoires."""
    r = rng(seed); n = int(dur * SR); t = np.arange(n) / SR
    y = lp(brown(n, seed), 200) * (0.4 + 0.6 * np.sin(np.pi * t / dur)) * 0.6
    for _ in range(45):
        a = r.integers(0, n - 8000); L = r.integers(1500, 7000); k = np.arange(L)
        f = r.uniform(80, 900)
        y[a:a + L] += bp(noise(L, r.integers(10**6)), f, f * 3) * np.exp(-k / (L / 5)) * r.uniform(0.2, 0.9)
    return lp(y, 2500) * amp


def alarm(dur=10.0, amp=0.3):
    """Sirène lointaine à deux tons (vibrato), qui sera filtrée et réverbérée."""
    n = int(dur * SR); t = np.arange(n) / SR
    f = np.where((t % 1.4) < 0.7, 620, 830) * (1 + 0.004 * np.sin(2 * np.pi * 6 * t))
    f = lp(f, 15)
    y = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * 0.3 + sine(f, n) * 0.7
    y = bp(y, 400, 2200)
    return fade(y * amp, 1.0, 1.0)


def sky_crack(dur=2.2, amp=0.5, seed=100):
    """Fissure électrique dans le ciel artificiel : crépitement + déchirure descendante + tonnerre."""
    r = rng(seed); n = int(dur * SR); t = np.arange(n) / SR
    cr = np.zeros(n)
    dens = np.exp(-t * 2.5)
    for i in np.where(r.random(n) < 0.004 * dens)[0]:
        L = min(400, n - i); cr[i:i + L] += r.uniform(-1, 1) * np.exp(-np.arange(L) / 25)
    cr = hp(cr, 1200)
    tear = sweep_lp(noise(n, seed), 6000 * np.exp(-t * 2) + 300, q=3) * np.exp(-t * 1.8) * 0.6
    zap = sine(1800 * np.exp(-t * 4) + 200, n) * np.exp(-t * 5) * 0.2
    thunder = lp(brown(n, seed + 3), 150) * np.minimum(1, t / 0.3) * np.exp(-t * 1.2) * 0.7
    return (cr * 0.6 + tear + zap + thunder) * amp


def energy_wave(dur=4.0, amp=0.6, seed=110):
    """Vague d'énergie : souffle massif qui passe de gauche à droite + crépitement + sub."""
    n = int(dur * SR); t = np.arange(n) / SR
    shape = np.exp(-((t - dur * 0.45) / (dur * 0.22)) ** 2)
    cut = 200 + 5000 * shape
    w = sweep_lp(noise(n, seed), cut, q=1.5) * (0.2 + shape)
    sub = sine(35 + 20 * shape, n) * shape * 0.8
    hum = sine(110 * (1 + 0.3 * shape), n) * shape * 0.15
    y = np.tanh((w + sub + hum) * 1.2)
    p = np.clip((t - dur * 0.45) / (dur * 0.3), -1, 1)
    return pan(y * amp, p * 0.8)


def glitch(dur=0.6, amp=0.4, seed=120):
    r = rng(seed); n = int(dur * SR); y = np.zeros(n); a = 0
    while a < n:
        L = int(r.uniform(0.01, 0.06) * SR); L = min(L, n - a); k = np.arange(L)
        kind = r.integers(3)
        if kind == 0:
            seg = np.sign(np.sin(2 * np.pi * r.uniform(200, 3000) * k / SR))
        elif kind == 1:
            seg = noise(L, r.integers(10**6))
            seg = np.round(seg * 3) / 3                       # écrasement de bits
        else:
            seg = np.zeros(L)
        y[a:a + L] = seg * r.uniform(0.3, 1)
        a += L
    return lp(y, 9000) * amp


def holo_open(dur=1.0, amp=0.35, up=True):
    n = int(dur * SR); t = np.arange(n) / SR
    f = (600 * (4 ** (t / dur))) if up else (2400 * (0.25 ** (t / dur)))
    y = sine(f, n) * 0.4 + sine(f * 1.5, n) * 0.2
    y *= np.minimum(1, t / 0.02) * np.exp(-t * 2.5)
    sh = hp(noise(n, 7), 5000) * np.exp(-t * 4) * 0.15
    return (y + sh) * amp


def alert_beep(amp=0.3):
    n = int(0.16 * SR); t = np.arange(n) / SR
    y = np.sign(np.sin(2 * np.pi * 980 * t)) * 0.4 + np.sin(2 * np.pi * 980 * t) * 0.6
    return lp(y, 4000) * np.minimum(1, t / 0.003) * np.exp(-t * 14) * amp


def relay_clunk(amp=0.4, seed=130):
    n = int(0.6 * SR); t = np.arange(n) / SR
    y = bp(noise(n, seed), 200, 2500) * np.exp(-t * 60) + sine(90, n) * np.exp(-t * 12) * 0.5
    y += sine(100, n) * 0.08 * np.minimum(1, t / 0.1)        # bourdon des lampes d'urgence
    return y * amp


def footstep(amp=0.25, seed=140):
    """Pas sur passerelle métallique mouillée."""
    n = int(0.35 * SR); t = np.arange(n) / SR
    y = lp(noise(n, seed), 900) * np.exp(-t * 35) + sine(110, n) * np.exp(-t * 25) * 0.4
    y += bp(noise(n, seed + 1), 3000, 8000) * np.exp(-t * 25) * 0.25     # éclaboussure
    return y * amp


def cloth(dur=0.5, amp=0.12, seed=150):
    n = int(dur * SR); t = np.arange(n) / SR
    return bp(noise(n, seed), 900, 5000) * np.sin(np.pi * t / dur) ** 2 * amp


def countdown_tick(amp=0.3):
    n = int(0.1 * SR); t = np.arange(n) / SR
    y = np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 80) + bp(noise(n, 9), 3000, 9000) * np.exp(-t * 200) * 0.5
    return y * amp


def scan_whoosh(dur=1.4, amp=0.3):
    n = int(dur * SR); t = np.arange(n) / SR
    c = 400 * (20 ** (t / dur))
    y = sweep_lp(noise(n, 11), c, q=4) * np.sin(np.pi * t / dur)
    y += sine(c / 4, n) * 0.1 * np.sin(np.pi * t / dur)
    return y * amp


# ---------------------------------------------------------------- export bibliothèque
lib = {
    "amb_ville_futuriste": amb_city(tsamp(20)), "amb_vent": amb_wind(tsamp(20)), "amb_pluie_legere": amb_rain(tsamp(20)),
    "vehicule_souffle_doppler": whoosh_doppler(), "hologramme_gresillement": holo_buzz(),
    "ui_bip": ui_beep(), "ui_bip_double": ui_beep(two=True), "ui_frappe": typing(),
    "coupure_electrique": power_down(), "secousse_grondement": rumble(), "effondrement_lointain": collapse(),
    "alarme_lointaine": reverb(alarm(8.0), 3.5, 0.6, seed=3), "fissure_ciel": sky_crack(), "vague_energie": energy_wave(),
    "glitch": glitch(), "hologramme_ouverture": holo_open(), "alerte_bip": alert_beep(), "relais_lumiere_urgence": relay_clunk(),
    "pas_metal_mouille": footstep(), "tissu_mouvement": cloth(), "decompte_tic": countdown_tick(), "scan_donnees": scan_whoosh(),
}
for k, v in lib.items():
    v = v / (np.abs(v).max() + 1e-9) * db(-3)
    write_wav(os.path.join(LIB, f"cp_{k}.wav"), v)

# ================================================================ calage épisode 1
S = {k: np.zeros((2, N)) for k in ("ambiances", "vehicules", "hologrammes", "catastrophe", "foley")}


def put(bus, snd, t, gain=1.0, rev=0.0, rlen=2.5, p=None):
    if p is not None and snd.ndim == 1:
        snd = pan(snd, p)
    if rev > 0:
        snd = reverb(snd, rlen, rev, seed=4)
    place(S[bus], snd, t, gain)


# --- ambiances continues (ville + vent + pluie), dynamiques selon le récit
city = amb_city(N); wind = amb_wind(N, 21); rain = amb_rain(N, 31)
city_env = ramp([(0, 0), (1.5, 0.9), (16.4, 0.9), (17.2, 0.7), (32.9, 0.7), (33.3, 0.55), (34.6, 0.35),
                 (45.5, 0.35), (76.6, 0.35), (82, 0.25), (END, 0.25), (END + 0.25, 0), (DUR, 0)])
wind_env = ramp([(0, 0), (2, 0.55), (12.6, 0.5), (18.4, 0.75), (32.4, 0.75), (35, 0.9), (45.5, 0.6),
                 (62.77, 0.55), (76.6, 0.9), (88.4, 1.0), (END, 1.0), (END + 0.25, 0), (DUR, 0)])
rain_env = ramp([(0, 0), (3, 0.35), (12.6, 0.4), (18.4, 0.9), (32.4, 0.9), (45.5, 0.7), (62.77, 0.8),
                 (76.6, 0.9), (END, 0.9), (END + 0.25, 0), (DUR, 0)])
S["ambiances"] += city * city_env * db(-6) + wind * wind_env * db(-4) + rain * rain_env * db(-9)

# --- SC01
for tc, d, f, g, dr in [(2.6, 30, 140, -14, 1), (5.2, 45, 190, -16, -1)]:          # passages lointains (survol)
    put("vehicules", whoosh_doppler(3.0, 55, d, f, seed=int(tc * 10), direction=dr), tc - 1.5, db(g))
put("vehicules", whoosh_doppler(3.2, 70, 10, 160, seed=85, direction=1), 8.5 - 1.6, db(-4))      # souffles 8,5
put("vehicules", whoosh_doppler(3.2, 85, 8, 205, seed=108, direction=-1), 10.8 - 1.6, db(-3))    # et 10,8
hb = np.concatenate([holo_buzz(0.9, 51, False) * 0.25, holo_buzz(1.6, 52, True)])
put("hologrammes", pan(hb, -0.3), 11.8 - 0.9, db(-8), rev=0.2)                                # hologramme grésille 11,8
put("catastrophe", sky_crack(2.4, 1.0, 101), 13.8, db(-7), rev=0.5, rlen=4)                    # fissure 13,8
put("catastrophe", sky_crack(2.4, 1.0, 102), 16.2, db(-5), rev=0.5, rlen=4)                    # fissure 16,2
for k, tt in enumerate([16.4, 16.65, 16.9]):                                                     # enseignes s'éteignent
    put("catastrophe", power_down(1.2, 380 - 40 * k, 50, 1.0, 71 + k), tt, db(-14 - 2 * k), rev=0.35, p=0.4 - 0.4 * k)

# --- SC02 : tour qui s'assombrit derrière eux 29,5 ; badge de Léo qui vacille
put("catastrophe", power_down(1.6, 300, 40, 1.0, 75), 29.5, db(-18), rev=0.5, rlen=3.5)
put("hologrammes", holo_buzz(0.8, 53, True), 30.2, db(-24), p=-0.1)

# --- SC03 : l'alerte
put("catastrophe", rumble(3.5, 1.0, 81), 32.9, db(-2), rev=0.3)                                 # secousse
for k, tt in enumerate([33.3, 33.9, 34.6]):                                                      # quartiers éteints
    put("catastrophe", power_down(1.8, 260, 30, 1.0, 76 + k), tt, db(-9), rev=0.6, rlen=4, p=[-0.6, 0.5, -0.1][k])
al = lp(alarm(29.0, 1.0), 1600)                                                                  # alarmes lointaines
al = reverb(al, 4.0, 0.75, seed=6)
al *= ramp([(0, 0), (1.0, 1), (10, 1), (14, 0.6), (29, 0.3)], al.shape[1])
put("catastrophe", al, 34.0, db(-17))
al2 = reverb(lp(alarm(16.0, 1.0), 1300), 4.0, 0.8, seed=7) * ramp([(0, 0), (3, 1), (16, 1)], tsamp(16))
put("catastrophe", al2, 76.5, db(-23))                                                           # elles reviennent en SC06
put("foley", relay_clunk(1.0, 131), 34.8, db(-10), p=0.3)                                        # lumières rouges d'urgence
put("catastrophe", power_down(2.2, 200, 25, 1.0, 79), 35.2, db(-6), rev=0.6, rlen=4.5, p=0.35)  # tour énergétique
put("catastrophe", collapse(2.6, 1.0, 91), 35.6, db(-6), rev=0.55, rlen=4.5, p=0.35)            # effondrement
put("hologrammes", holo_open(0.9, 1.0, True), 38.3, db(-10))                                     # hologramme rouge
for k in range(6):
    put("hologrammes", alert_beep(1.0), 38.5 + 0.55 * k, db(-17 - k), p=0.1)
put("foley", footstep(1.0, 141), 38.9, db(-14), p=-0.2)                                          # Léo se rapproche
put("foley", footstep(1.0, 142), 39.45, db(-15), p=-0.15)
put("foley", cloth(0.6, 1.0, 151), 38.8, db(-22))
put("hologrammes", holo_buzz(3.0, 54, False), 38.4, db(-26))

# --- SC04 : le message interdit
put("hologrammes", holo_buzz(8.0, 55, False), 45.5, db(-28))
put("hologrammes", glitch(0.7, 1.0, 121), 46.2, db(-9), p=0.05)
put("hologrammes", holo_open(1.0, 1.0, True), 47.0, db(-11))
put("hologrammes", ui_beep(2400, 0.12, 1.0, two=True), 47.25, db(-16))
put("hologrammes", scan_whoosh(1.4, 1.0), 51.9, db(-14), rev=0.3)                                # plongée carte stellaire
for k, tt in enumerate([53.0, 53.25, 53.5]):
    put("hologrammes", ui_beep(1600 + 300 * k, 0.07, 1.0), tt, db(-17))                          # coordonnées
for tt in (56.7, 57.4, 58.1):                                                                    # lignes de texte
    put("hologrammes", typing(0.4, int(tt * 10)), tt, db(-14))
    put("hologrammes", ui_beep(1900, 0.08, 1.0), tt + 0.42, db(-18))
put("hologrammes", typing(0.4, 594), 59.4, db(-13))
put("hologrammes", alert_beep(1.0), 59.85, db(-12))                                              # ligne « 2 PERSONNES »
put("hologrammes", holo_open(0.8, 1.0, False), 60.97, db(-16))

# --- SC05 : le choix (foley discret)
put("foley", cloth(0.7, 1.0, 152), 67.9, db(-24))          # Naya baisse la tête
put("foley", cloth(0.5, 1.0, 153), 70.2, db(-20))          # Kaël serre les poings
k = np.arange(tsamp(0.4)); creak = bp(noise(len(k), 154), 400, 1800) * np.exp(-k / SR * 6) * (np.sin(2 * np.pi * 30 * k / SR) > 0)
put("foley", creak, 70.4, db(-20))                         # crissement des gants
put("foley", cloth(0.8, 1.0, 155), 73.5, db(-21))          # Léo tend la main
for k, tt in enumerate([74.2, 74.6, 75.0, 75.3]):
    put("foley", footstep(1.0, 160 + k), tt, db(-20), p=[-0.4, 0.4, -0.3, 0.3][k])

# --- SC06 : le dernier coucher de soleil
put("catastrophe", sky_crack(3.0, 1.0, 103), 77.5, db(-6), rev=0.6, rlen=5)                      # le ciel s'effondre
put("catastrophe", sky_crack(2.5, 1.0, 104), 78.4, db(-9), rev=0.6, rlen=5)
put("catastrophe", energy_wave(4.5, 1.0, 111), 78.6, db(-3), rev=0.35, rlen=4)                   # vague 79,0–82,0
put("catastrophe", rumble(3.0, 1.0, 82), 79.2, db(-10), rev=0.4)
put("hologrammes", holo_open(0.8, 1.0, True), 83.0, db(-12))                                     # texte 83,0
put("hologrammes", alert_beep(1.0), 83.3, db(-15))
put("hologrammes", holo_buzz(7.4, 56, False), 83.0, db(-30))
for s in range(85, 93):                                                                          # décompte
    if s < END:
        put("hologrammes", countdown_tick(1.0), float(s), db(-13))

# ---------------------------------------------------------------- coupure au noir + export
sfx = sum(S.values())
cut_n = tsamp(END)
fo = tsamp(0.08)                                       # coupure franche (80 ms anti-clic)
for b in list(S.values()) + [sfx]:
    b[:, cut_n:cut_n + fo] *= np.linspace(1, 0, fo)
    b[:, cut_n + fo:] = 0
pk = np.abs(sfx).max()
g = db(-3) / pk
sfx = soft_limit(sfx * g, db(-1.5))
write_wav(os.path.join(OUT, "ep01_sfx.wav"), sfx)
for k, v in S.items():
    write_wav(os.path.join(OUT, "stems", f"ep01_sfx_{k}.wav"), np.clip(v * g, -1, 1))
print("sfx ok, pic avant normalisation", 20 * np.log10(pk))
