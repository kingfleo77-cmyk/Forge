"""CYBERPINK — Épisode 1 : partition originale (ré mineur), synthèse numpy.

Blocs (voir EPISODE_01/EDITS/decoupage_ep01.md) :
  M1 0–13,8 mystérieux/mélancolique · M2 13,8–18,4 montée de tension · M3 18,4–32,4 thème du trio
  M4 32,9–45,5 urgence · M5 45,5–62,77 suspense (impact sub 60,97) · M6 62,77–76,6 émotion (crescendo 73,4)
  M7 76,6–92,5 dramatique (braam 79,0 / 83,0, coupure nette 92,5) · M8 impact final 92,9 + queue, silence.
Sortie : EPISODE_01/AUDIO/MUSIC/ep01_music.wav (+ stems pads/mélodie/rythmes/impacts)
"""
import os
import numpy as np
from audio_common import *

OUT = os.path.join(EP, "AUDIO", "MUSIC")

# bus : dry stéréo, envoi réverb, impacts (réverb dédiée)
dry = np.zeros((2, N)); send = np.zeros((2, N)); hits = np.zeros((2, N))
st = {k: np.zeros((2, N)) for k in ("pads", "melodie", "rythmes", "impacts")}


def add(bus_name, snd, t, gain=1.0, rev=0.3):
    place(st[bus_name], snd, t, gain)
    place(dry, snd, t, gain)
    place(send, snd, t, gain * rev)


# ---------------------------------------------------------------- instruments
def pad_note(m, dur, amp=0.1, cut=900, att=1.5, rel=2.0, detune=0.11, voices=3, vib=0.0, seed=0, lfo=0.15):
    n = int((dur + rel) * SR)
    f0 = mtof(m)
    t = np.arange(n) / SR
    r = rng(seed + m)
    out = np.zeros((2, n))
    for v in range(voices):
        d = (v - (voices - 1) / 2) * detune
        fv = f0 * 2 ** (d / 12) * (1 + vib * np.sin(2 * np.pi * (5.1 + v * .3) * t + r.uniform(0, 6)))
        s = saw(fv, n, r.uniform())
        out += pan(s, (v - (voices - 1) / 2) * 0.7 / max(1, (voices - 1) / 2))
    c = cut * (1 + 0.25 * np.sin(2 * np.pi * lfo * t + r.uniform(0, 6)))
    out = np.stack([sweep_lp(out[0], c), sweep_lp(out[1], c)])
    e = env_adsr(n, att, 0.5, 0.85, rel, sustain_len=int(max(0, dur - att - 0.5) * SR))
    return out * e * amp / voices


def chord(ms, t0, t1, bus="pads", rev=0.45, **kw):
    for i, m in enumerate(ms):
        add(bus, pad_note(m, t1 - t0, seed=i * 7, **kw), t0, 1.0, rev)


def bell(m, amp=0.12, dec=3.5, ratio=3.5, idx=2.2):
    n = int(dec * 1.6 * SR); t = np.arange(n) / SR
    f = mtof(m)
    mod = idx * np.exp(-t * 2.5) * np.sin(2 * np.pi * f * ratio * t)
    car = np.sin(2 * np.pi * f * t + mod) + 0.3 * np.sin(2 * np.pi * f * 2.01 * t) * np.exp(-t * 3)
    e = np.exp(-t / (dec / 4)) * np.minimum(1, t / 0.004)
    return car * e * amp


def piano(m, amp=0.12, dec=4.0, seed=0):
    n = int(dec * SR); t = np.arange(n) / SR
    f = mtof(m); y = np.zeros(n)
    B = 0.0004
    for k in range(1, 12):
        fk = f * k * np.sqrt(1 + B * k * k)
        if fk > 12000:
            break
        y += (1 / k ** 1.4) * np.sin(2 * np.pi * fk * t + k) * np.exp(-t * (0.9 + 0.55 * k))
    y += 0.02 * noise(n, seed) * np.exp(-t * 60)          # marteau
    y = lp(y, 5000) * np.minimum(1, t / 0.003)
    return y * amp


def pluck(m, amp=0.08, dec=0.35, cut0=3000, seed=0):
    n = int((dec * 3) * SR); t = np.arange(n) / SR
    s = saw(mtof(m), n) + 0.5 * saw(mtof(m) * 1.003, n, .3)
    c = 200 + cut0 * np.exp(-t / (dec * 0.5))
    y = sweep_lp(s, c, q=1.6) * np.exp(-t / dec)
    return y * amp


def sub_hit(amp=0.6, f0=62, f1=28, dur=2.2):
    n = int(dur * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 3)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 1.6) * np.minimum(1, t / 0.005)
    y += 0.25 * lp(noise(n, 3), 400) * np.exp(-t * 18)
    return np.tanh(y * 1.3) * amp


def braam(root=26, amp=0.5, dur=4.0, seed=0):
    """Grand impact cuivré grave (D1 + quintes), filtre qui s'ouvre et se referme."""
    n = int(dur * SR); t = np.arange(n) / SR
    out = np.zeros((2, n))
    for i, iv in enumerate([0, 12, 19, 24, 31]):
        for d in (-0.08, 0.08):
            fdrop = mtof(root + iv) * (1 - 0.03 * np.exp(-t * 8)) * 2 ** (d / 12)
            out += pan(saw(fdrop, n, rng(seed + i).uniform()), d * 6 * (1 if i % 2 else -1)) / (1 + i * 0.4)
    cut = 180 + 2600 * np.exp(-t * 1.6) * np.minimum(1, t / 0.08)
    out = np.stack([sweep_lp(out[0], cut, q=1.1), sweep_lp(out[1], cut, q=1.1)])
    out = np.tanh(out * 0.9)
    e = np.minimum(1, t / 0.03) * np.exp(-t * 0.9)
    return out * e * amp


def tom(amp=0.35, f0=130, f1=55, dec=0.5, seed=0):
    n = int(dec * 3 * SR); t = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-t * 18)
    y = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / dec)
    y += 0.3 * bp(noise(n, seed), 150, 1500) * np.exp(-t * 30)
    return y * amp


def tick(amp=0.05, f=3200, seed=0):
    n = int(0.06 * SR); t = np.arange(n) / SR
    return bp(noise(n, seed), f * 0.7, f * 1.3) * np.exp(-t * 120) * amp


def riser(dur, amp=0.15, f0=300, f1=6000, seed=0):
    n = int(dur * SR); t = np.arange(n) / SR
    c = f0 * (f1 / f0) ** (t / dur)
    y = sweep_lp(noise(n, seed), c, q=2.5)
    y += 0.3 * sine(c / 8, n)
    e = (t / dur) ** 2
    return fade(y * e * amp, 0.01, 0.02)


def reverse_swell(dur, amp=0.2, seed=0):
    n = int(dur * SR); t = np.arange(n) / SR
    y = hp(noise(n, seed), 2000) * (t / dur) ** 3
    return np.stack([y, hp(noise(n, seed + 1), 2000) * (t / dur) ** 3]) * amp


# ---------------------------------------------------------------- accords (MIDI)
Dm = [50, 53, 57, 62]; Bb = [46, 50, 53, 58]; F = [48, 53, 57, 60]; C = [48, 52, 55, 60]
Gm = [43, 50, 55, 58]; A = [45, 49, 52, 57]; Asus = [45, 50, 52, 57]
BASS = {"Dm": 38, "Bb": 34, "F": 41, "C": 36, "Gm": 31, "A": 33, "Asus": 33}

# ================================================================ M1 0–13,8
for (c, nm), (a, b) in zip([(Dm, "Dm"), (Bb, "Bb"), (F, "F"), (Asus, "Asus")],
                           [(0.0, 3.6), (3.45, 7.0), (6.9, 10.45), (10.35, 13.9)]):
    chord(c, a, b, amp=0.055, cut=850, att=1.6 if a else 2.5, rel=1.8)
    add("pads", pad_note(BASS[nm], b - a, amp=0.06, cut=300, att=1.2, rel=1.5, voices=2), a, 1, 0.2)
add("pads", pad_note(26, 13.8, amp=0.05, cut=120, att=3, rel=1.5, voices=2), 0.0, 1, 0.1)   # bourdon ré grave
for tm, m in [(0.8, 69), (2.4, 74), (4.2, 72), (5.4, 69), (7.2, 65), (8.6, 67), (10.4, 69), (12.0, 64)]:
    add("melodie", pan(bell(m + 12, amp=0.05, dec=4.5), 0.3 * np.sin(tm)), tm, 1, 0.6)

# ================================================================ M2 13,8–18,4 montée de tension
chord([50, 53, 57], 13.8, 18.4, amp=0.05, cut=900, att=0.3, rel=0.3, lfo=0.4)
chord([63, 75], 14.6, 18.4, amp=0.035, cut=1600, att=2.5, rel=0.3, vib=0.002)   # mi bémol : dissonance
add("pads", pad_note(26, 4.6, amp=0.07, cut=160, att=0.2, rel=0.3, voices=2), 13.8, 1, 0.1)
add("impacts", sub_hit(0.25, 55, 30, 2.5), 13.8, 1, 0.3)
tp = 14.0; gap = 0.55
while tp < 18.25:
    add("rythmes", pluck(38, amp=0.09, dec=0.25, cut0=1200 + (tp - 14) * 500), tp, 1, 0.2)
    tp += gap; gap = max(0.14, gap * 0.9)
add("rythmes", riser(3.2, amp=0.09), 15.1, 1, 0.4)

# ================================================================ M3 18,4–32,4 thème du trio
for (c, nm), (a, b) in zip([(Dm, "Dm"), (Bb, "Bb"), (F, "F"), (A, "A")],
                           [(18.4, 22.0), (21.9, 25.5), (25.4, 29.0), (28.9, 32.5)]):
    chord(c, a, b, amp=0.05, cut=1200, att=0.9, rel=1.0, vib=0.0015)
    add("pads", pad_note(BASS[nm], b - a, amp=0.065, cut=280, att=0.4, rel=0.8, voices=2), a, 1, 0.15)
theme = [(18.9, 69), (19.6, 74), (20.3, 76), (21.0, 77), (22.4, 77), (23.1, 76), (23.8, 74), (24.5, 74),
         (25.9, 72), (26.6, 69), (27.3, 72), (28.0, 77), (29.4, 76), (30.1, 73), (30.8, 76), (31.5, 69)]
for i, (tm, m) in enumerate(theme):
    add("melodie", pan(piano(m, amp=0.075, dec=3.5, seed=i), -0.15), tm, 1, 0.5)
    if i % 4 == 0:
        add("melodie", pan(piano(m - 24, amp=0.05, dec=4, seed=i + 50), -0.1), tm, 1, 0.5)

# ================================================================ M4 32,9–45,5 urgence
add("rythmes", reverse_swell(0.9, 0.12), 32.0, 1, 0.3)
add("impacts", braam(26, 0.32, 3.5, seed=4), 32.9, 1, 0.5)
add("impacts", sub_hit(0.55), 32.9, 1, 0.2)
add("impacts", tom(0.4, 110, 45, 0.7), 32.9, 1, 0.4)
bars = [("Dm", Dm), ("Dm", Dm), ("Bb", Bb), ("Bb", Bb), ("Gm", Gm), ("A", A), ("A", A)]
acc = [1, .45, .6, .45, .9, .45, .7, .5]
for bi, (nm, c) in enumerate(bars):
    t0 = 32.9 + bi * 2.0
    t1 = min(t0 + 2.0, 45.5)
    chord(c, t0, t1 + 0.1, amp=0.03 + 0.006 * bi, cut=900 + 250 * bi, att=0.15, rel=0.3, lfo=0.5)
    root = {"Dm": 38, "Bb": 34, "Gm": 43, "A": 45}[nm]
    for k in range(8):
        tt = t0 + k * 0.25
        if tt >= 45.45:
            break
        add("rythmes", pluck(root, amp=0.11 * acc[k], dec=0.18, cut0=1500 + 300 * bi, seed=k), tt, 1, 0.15)
        if k in (0, 4):
            add("rythmes", tom(0.18 + 0.03 * bi, 120, 60, 0.35, seed=bi * 8 + k), tt, 1, 0.35)
        if bi >= 3 and k in (2, 6):
            add("rythmes", tom(0.12, 180, 90, 0.25, seed=bi * 9 + k), tt, 1, 0.35)
    # trémolo de cordes aigu qui s'intensifie
    if bi >= 2:
        trem = pad_note(c[-1] + 12, 2.0, amp=0.02 + 0.006 * bi, cut=3000, att=0.4, rel=0.2, vib=0.003)
        n = trem.shape[1]; tr = 0.6 + 0.4 * np.sign(np.sin(2 * np.pi * 8 * np.arange(n) / SR))
        add("pads", trem * tr, t0, 1, 0.4)
add("rythmes", riser(2.0, amp=0.1, seed=5), 43.5, 1, 0.4)

# ================================================================ M5 45,5–62,77 suspense
add("pads", pad_note(26, 15.6, amp=0.06, cut=150, att=1.0, rel=1.5, voices=2), 45.5, 1, 0.1)
add("pads", pad_note(38, 15.6, amp=0.03, cut=400, att=2.0, rel=1.5, voices=2), 45.5, 1, 0.2)
arp_ch = [[62, 65, 69, 76], [58, 62, 65, 69], [55, 62, 65, 70], [57, 61, 64, 70]]
pat = [0, 1, 2, 3, 2, 1, 2, 3]
tt = 45.5; k = 0
while tt < 60.95:
    ci = int((tt - 45.5) // 2.4) % 4
    m = arp_ch[ci][pat[k % 8]]
    prog = (tt - 45.5) / 15.5
    a = 0.035 + 0.035 * min(1, (tt - 45.5) / 1.5)
    add("melodie", pan(pluck(m, amp=a, dec=0.22, cut0=900 + 2200 * prog, seed=k), 0.5 if k % 2 else -0.5), tt, 1, 0.45)
    if k % 4 == 0:
        add("rythmes", tick(0.06 if k % 8 == 0 else 0.04, 3000, seed=k), tt, 1, 0.2)
    tt += 0.15; k += 1
for i, (nm, c) in enumerate([("Dm", Dm), ("Bb", Bb), ("Gm", Gm), ("A", A)] * 2):
    t0 = 45.5 + i * 2.4
    if t0 >= 60.9:
        break
    chord([x + 12 for x in c[1:]], t0, min(t0 + 2.5, 61.0), amp=0.018, cut=1400, att=1.0, rel=0.4)
add("impacts", sub_hit(0.7, 70, 26, 3.0), 60.97, 1, 0.3)
add("impacts", braam(26, 0.18, 2.5, seed=9), 60.97, 1, 0.5)
add("melodie", bell(50, amp=0.07, dec=5, ratio=2.76), 60.97, 1, 0.6)

# ================================================================ M6 62,77–76,6 émotion
prog6 = [(Bb, "Bb", 62.77, 65.6), (F, "F", 65.5, 68.4), (Gm, "Gm", 68.3, 71.1), (Dm, "Dm", 71.0, 73.5),
         (Bb, "Bb", 73.4, 75.1), (Asus, "Asus", 75.0, 76.0), (A, "A", 75.9, 76.7)]
for c, nm, a, b in prog6:
    big = a >= 73.4
    chord(c, a, b, amp=0.06 if not big else 0.085, cut=1500 if not big else 2600, att=1.2 if a < 73 else 0.6,
          rel=1.0, vib=0.002, voices=4)
    chord([x + 12 for x in c], a, b, amp=0.02 + (0.03 if big else 0.012 * (a - 62.77) / 10), cut=3000,
          att=1.5, rel=1.0, vib=0.003, voices=3)
    add("pads", pad_note(BASS[nm], b - a, amp=0.07 if not big else 0.09, cut=300, att=0.6, rel=0.8, voices=2), a, 1, 0.2)
mel6 = [(63.4, 69), (64.1, 74), (64.8, 76), (65.5, 77), (67.0, 76), (68.3, 74), (69.0, 70), (70.4, 69),
        (71.1, 74), (72.5, 72), (73.4, 77), (74.1, 81), (74.8, 79), (75.4, 77), (76.0, 76)]
for i, (tm, m) in enumerate(mel6):
    amp = 0.07 if tm < 73.4 else 0.095
    add("melodie", pan(piano(m, amp=amp, dec=4, seed=100 + i), 0.1), tm, 1, 0.55)
add("melodie", pan(bell(81, amp=0.05, dec=5), 0.4), 73.4, 1, 0.7)
add("impacts", tom(0.22, 90, 45, 0.9), 73.4, 1, 0.6)
add("rythmes", reverse_swell(1.6, 0.06, 7), 71.8, 1, 0.5)

# ================================================================ M7 76,6–92,5 dramatique
dr = pad_note(26, 15.9, amp=0.075, cut=200, att=2.0, rel=0.1, voices=3)
add("pads", dr, 76.6, 1, 0.15)
add("pads", pad_note(33, 15.9, amp=0.045, cut=260, att=3.0, rel=0.1, voices=2), 76.6, 1, 0.15)
for c, a, b in [(Dm, 76.6, 79.1), (Bb, 79.0, 83.1), (Gm, 83.0, 86.1), (A, 86.0, 89.1), ([46, 50, 53, 57], 89.0, 92.5)]:
    chord(c, a, b, amp=0.045 + 0.004 * (a - 76.6) / 3, cut=900 + 120 * (a - 76.6), att=0.8, rel=0.1, vib=0.002, voices=3)
clu = pad_note(74, 13.5, amp=0.02, cut=3500, att=6, rel=0.05, vib=0.004)
clu += pad_note(75, 13.5, amp=0.016, cut=3500, att=8, rel=0.05, vib=0.004)
add("pads", clu, 79.0, 1, 0.5)
add("rythmes", reverse_swell(1.4, 0.12, 11), 77.6, 1, 0.4)
add("impacts", braam(26, 0.42, 4.5, seed=21), 79.0, 1, 0.55)
add("impacts", sub_hit(0.6, 60, 26, 3.0), 79.0, 1, 0.2)
add("impacts", braam(31, 0.26, 3.5, seed=22), 83.0, 1, 0.55)
add("impacts", sub_hit(0.35, 60, 30, 2.0), 83.0, 1, 0.2)
for s in range(85, 93):                          # pulsations « cœur » calées sur le décompte
    if s >= 92.5:
        break
    add("impacts", sub_hit(0.22 + 0.03 * (s - 85), 75, 40, 0.7), float(s), 1, 0.15)
    add("rythmes", tom(0.15 + 0.02 * (s - 85), 140, 70, 0.3, seed=s), float(s), 1, 0.3)
    if s >= 88:
        add("rythmes", tom(0.1 + 0.015 * (s - 85), 140, 70, 0.3, seed=s + 40), s + 0.5, 1, 0.3)
tt = 88.0
while tt < 92.4:
    add("rythmes", pluck(38, amp=0.07, dec=0.15, cut0=1800, seed=int(tt * 10)), tt, 1, 0.1)
    tt += 0.25
add("rythmes", riser(3.0, amp=0.12, f0=200, f1=9000, seed=13), 89.5, 1, 0.3)

# ---------------------------------------------------------------- réverb + coupure nette 92,5
wet = reverb(send, length=3.6, wet=1.0, seed=2, damp=5000, predelay=0.03)
music = dry + 0.55 * wet
cut_n = tsamp(92.5)
music[:, cut_n:] = 0.0
for k in st:
    st[k][:, cut_n:] = 0.0

# ================================================================ M8 impact final 92,9
fin = np.zeros((2, N))
place(fin, braam(26, 0.5, 5.0, seed=31), 92.9)
place(fin, sub_hit(0.75, 65, 24, 4.0), 92.9)
place(fin, tom(0.35, 100, 40, 1.2), 92.9)
place(fin, pan(bell(38, amp=0.12, dec=6, ratio=2.76, idx=1.5), 0.0), 92.9)
fin = reverb(fin, length=5.0, wet=0.5, seed=5, damp=3000, predelay=0.04)
e = ramp([(0, 1), (95.8, 1), (97.3, 0), (DUR, 0)])
fin *= e
music += fin
st["impacts"] += fin
music[:, tsamp(97.4):] = 0.0

# légère sortie de fondu au tout début
music[:, :tsamp(0.05)] *= np.linspace(0, 1, tsamp(0.05))
# compression de bus : resserre l'écart entre lit musical et impacts
pre = np.abs(music).max()
music = compress(music / pre, thr_db=-24, ratio=3.5, att=0.005, rel=0.3)
pk = np.abs(music).max()
g = db(-3) / pk
for k in st:
    st[k] = st[k] / pre
music *= g
music = soft_limit(music, db(-1.5))
write_wav(os.path.join(OUT, "ep01_music.wav"), music)
for k, v in st.items():
    write_wav(os.path.join(OUT, "stems", f"ep01_music_{k}.wav"), np.clip(v * g, -1, 1))
print("musique ok, pic", 20 * np.log10(np.abs(music).max()), "dBFS")
