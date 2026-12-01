"""CYBERPINK — outils audio communs (synthèse 100 % originale, numpy/scipy).

Toutes les sources sonores de la série sont générées ici : aucun échantillon externe,
donc aucune restriction de diffusion publique ou commerciale.
"""
import os, wave
import numpy as np
from scipy import signal

SR = 48000
DUR = 98.5
N = int(round(DUR * SR))
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EP = os.path.join(ROOT, "EPISODE_01")


def rng(seed):
    return np.random.default_rng(seed)


def mtof(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


NOTE = {n: i for i, n in enumerate(["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"])}


def note(name):
    """'D3' -> midi"""
    p, o = name[:-1], int(name[-1])
    return 12 * (o + 1) + NOTE[p]


def tsamp(t):
    return int(round(t * SR))


# ---------------------------------------------------------------- filtres
def _sos(kind, f, order=2):
    nyq = SR / 2
    if kind in ("bandpass", "bandstop"):
        wn = [max(10, f[0]) / nyq, min(nyq * 0.98, f[1]) / nyq]
    else:
        wn = min(max(f, 10), nyq * 0.98) / nyq
    return signal.butter(order, wn, btype=kind, output="sos")


def lp(x, f, order=2):
    return signal.sosfilt(_sos("lowpass", f, order), x, axis=-1)


def hp(x, f, order=2):
    return signal.sosfilt(_sos("highpass", f, order), x, axis=-1)


def bp(x, lo, hi, order=2):
    return signal.sosfilt(_sos("bandpass", (lo, hi), order), x, axis=-1)


def sweep_lp(x, cut, block=256, q=0.9):
    """Passe-bas résonant à fréquence variable (cut : tableau même longueur que x)."""
    y = np.zeros_like(x)
    z = np.zeros((1, 2))
    for i in range(0, len(x), block):
        c = float(np.clip(cut[min(i, len(cut) - 1)], 30, SR * 0.45))
        b, a = _rbj_lp(c, q)
        sos = np.concatenate([b, a])[None, :]
        y[i:i + block], z = signal.sosfilt(sos, x[i:i + block], zi=z)
    return y


def _rbj_lp(f, q):
    w = 2 * np.pi * f / SR
    al = np.sin(w) / (2 * q)
    cw = np.cos(w)
    b = np.array([(1 - cw) / 2, 1 - cw, (1 - cw) / 2])
    a = np.array([1 + al, -2 * cw, 1 - al])
    return b / a[0], a / a[0]


# ---------------------------------------------------------------- générateurs
def env_adsr(n, a, d, s, r, sustain_len=None):
    a_, d_, r_ = int(a * SR), int(d * SR), int(r * SR)
    if sustain_len is None:
        sustain_len = max(0, n - a_ - d_ - r_)
    e = np.concatenate([np.linspace(0, 1, max(a_, 1)), np.linspace(1, s, max(d_, 1)),
                        np.full(max(sustain_len, 0), s), np.linspace(s, 0, max(r_, 1))])
    if len(e) < n:
        e = np.concatenate([e, np.zeros(n - len(e))])
    return e[:n]


def saw(freq, n, phase0=0.0):
    f = np.broadcast_to(np.asarray(freq, float), (n,))
    ph = (phase0 + np.cumsum(f) / SR) % 1.0
    # polyBLEP anti-repliement
    dt = f / SR
    y = 2 * ph - 1
    m1 = ph < dt
    t1 = ph[m1] / dt[m1]
    y[m1] -= t1 + t1 - t1 * t1 - 1
    m2 = ph > 1 - dt
    t2 = (ph[m2] - 1) / dt[m2]
    y[m2] -= t2 * t2 + t2 + t2 + 1
    return y


def sine(freq, n, phase0=0.0):
    f = np.broadcast_to(np.asarray(freq, float), (n,))
    return np.sin(2 * np.pi * (phase0 + np.cumsum(f) / SR))


def noise(n, seed=0):
    return rng(seed).standard_normal(n)


def pink(n, seed=0):
    w = rng(seed).standard_normal(n)
    X = np.fft.rfft(w)
    f = np.arange(len(X)); f[0] = 1
    y = np.fft.irfft(X / np.sqrt(f), n)
    return y / (np.std(y) + 1e-9)


def brown(n, seed=0):
    y = np.cumsum(rng(seed).standard_normal(n))
    y = hp(y, 20)
    return y / (np.std(y) + 1e-9)


# ---------------------------------------------------------------- spatial / réverb
def pan(x, p):
    """p dans [-1, 1] (scalaire ou tableau) -> stéréo à puissance constante."""
    p = np.asarray(p, float)
    a = (p + 1) * np.pi / 4
    return np.stack([x * np.cos(a), x * np.sin(a)])


def make_ir(length=3.5, seed=1, damp=4000, predelay=0.02, early=True):
    n = int(length * SR)
    r = rng(seed)
    t = np.arange(n) / SR
    ir = []
    for ch in range(2):
        w = r.standard_normal(n) * np.exp(-6.9 * t / length)   # -60 dB à `length`
        # plus sombre avec le temps
        w = 0.6 * lp(w, damp) + 0.4 * lp(w, damp / 4)
        pd = int(predelay * SR)
        w = np.concatenate([np.zeros(pd), w])[:n]
        if early:
            for k in range(8):
                d = int(r.uniform(0.008, 0.07) * SR)
                w[d] += r.uniform(0.2, 0.5) * (1 if r.random() > .5 else -1)
        ir.append(w / np.sqrt((w ** 2).sum()))
    return np.stack(ir)


_IR_CACHE = {}


def reverb(x, length=3.0, wet=0.3, seed=1, damp=4000, predelay=0.02):
    """x : mono (n,) ou stéréo (2, n). Retour stéréo (2, n)."""
    key = (length, seed, damp, predelay)
    if key not in _IR_CACHE:
        _IR_CACHE[key] = make_ir(length, seed, damp, predelay)
    ir = _IR_CACHE[key]
    if x.ndim == 1:
        x = np.stack([x, x])
    out = np.zeros_like(x)
    for ch in range(2):
        out[ch] = signal.fftconvolve(x[ch], ir[ch])[: x.shape[1]]
    return (1 - wet) * x + wet * out * 0.8


# ---------------------------------------------------------------- mise en place
def place(buf, snd, t, gain=1.0):
    """Ajoute snd (mono ou stéréo) dans buf (2, N) à t secondes."""
    a = tsamp(t)
    if snd.ndim == 1:
        snd = np.stack([snd, snd]) * 0.7071
    if a < 0:
        snd = snd[:, -a:]; a = 0
    b = min(buf.shape[1], a + snd.shape[1])
    if b > a:
        buf[:, a:b] += gain * snd[:, : b - a]
    return buf


def fade(x, fin=0.01, fout=0.01):
    n = x.shape[-1]
    a, b = int(fin * SR), int(fout * SR)
    e = np.ones(n)
    if a:
        e[:a] = np.linspace(0, 1, a)
    if b:
        e[-b:] = np.minimum(e[-b:], np.linspace(1, 0, b))
    return x * e


def ramp(points, n=N):
    """Enveloppe linéaire par morceaux [(t, valeur), ...] sur toute la durée."""
    ts = np.array([p[0] for p in points]) * SR
    vs = np.array([p[1] for p in points], float)
    return np.interp(np.arange(n), ts, vs)


def db(x):
    return 10 ** (x / 20)


def write_wav(path, x, sr=SR):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if x.ndim == 1:
        x = x[None, :]
    x = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(x.shape[0]); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x.T * 32767).astype("<i2").tobytes())


def read_wav(path):
    w = wave.open(path)
    x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float64) / 32768
    x = x.reshape(-1, w.getnchannels()).T
    return x, w.getframerate()


def soft_limit(x, ceiling=0.89):
    """Limiteur doux à anticipation (enveloppe de gain lissée)."""
    from scipy.ndimage import minimum_filter1d
    peak = np.max(np.abs(x), axis=0)
    g0 = np.minimum(1.0, ceiling / np.maximum(peak, 1e-9))
    la = int(0.005 * SR)                       # fenêtre d'anticipation 5 ms
    g = minimum_filter1d(g0, size=4 * la + 1)
    g = signal.sosfilt(signal.butter(1, 8 / (SR / 2), output="sos"), g - 1) + 1  # lissage
    g = np.minimum(g, minimum_filter1d(g0, size=2 * la + 1))  # garantit le plafond
    return x * g


def compress(x, thr_db=-30, ratio=3.0, att=0.01, rel=0.25, makeup_db=0.0):
    """Compresseur RMS stéréo lié (détection sur la somme)."""
    m = x if x.ndim == 1 else np.mean(x, axis=0)
    p = m ** 2
    a_att = np.exp(-1 / (att * SR)); a_rel = np.exp(-1 / (rel * SR))
    # détecteur : lissage asymétrique, calculé par blocs de 64 pour la vitesse
    blk = 64
    pb = p[: len(p) // blk * blk].reshape(-1, blk).mean(1)
    pb = np.concatenate([pb, [p[len(p) // blk * blk:].mean() if len(p) % blk else pb[-1]]])
    env = np.zeros_like(pb); e = 0.0
    aa, ar = a_att ** blk, a_rel ** blk
    for i, v in enumerate(pb):
        c = aa if v > e else ar
        e = c * e + (1 - c) * v
        env[i] = e
    lvl = 10 * np.log10(env + 1e-12)
    gr = np.minimum(0, (thr_db - lvl) * (1 - 1 / ratio)) + makeup_db
    g = np.repeat(db(gr), blk)[: len(m)]
    if len(g) < len(m):
        g = np.concatenate([g, np.full(len(m) - len(g), g[-1])])
    return x * g
