"""CYBERPINK — Épisode 1 : mixage final.

Narration (centre, prioritaire) + musique (ducking -8 dB sous la voix) + SFX (ducking -3 dB).
Normalisation EBU R128 en deux passes (ffmpeg loudnorm, mode linéaire) : -14 LUFS intégrés, TP <= -1 dBTP.
Sorties : EPISODE_01/AUDIO/ep01_mix.wav (48 kHz stéréo 16 bits) + EPISODE_01/AUDIO/STEMS/*.wav
"""
import json, os, re, subprocess
import numpy as np
from audio_common import *

A = os.path.join(EP, "AUDIO")
TL = json.load(open(os.path.join(EP, "EDITS", "timeline_ep01.json"), encoding="utf-8"))

# gains de mixage relatifs (dB)
G_NAR, G_MUS, G_SFX = 0.0, 3.0, -2.0
DUCK_MUS, DUCK_SFX = -8.0, -3.0


def load(p):
    x, sr = read_wav(p)
    assert sr == SR, p
    if x.shape[0] == 1:
        x = np.stack([x[0], x[0]]) * 0.7071 * np.sqrt(2)   # mono centré, même niveau par canal
    out = np.zeros((2, N)); L = min(N, x.shape[1]); out[:, :L] = x[:, :L]
    return out


nar = load(os.path.join(A, "NARRATION", "narration_full.wav"))
mus = load(os.path.join(A, "MUSIC", "ep01_music.wav"))
sfx = load(os.path.join(A, "SFX", "ep01_sfx.wav"))

# enveloppe de ducking construite depuis la timeline (anticipation 0,3 s, relâchement 0,7 s,
# maintien si deux répliques sont séparées de moins d'une seconde)
spans = []
for ln in TL["lines"]:
    a, b = ln["start"] - 0.3, ln["end"] + 0.15
    if spans and a - spans[-1][1] < 1.0:
        spans[-1][1] = b
    else:
        spans.append([a, b])
d = np.zeros(N)
for a, b in spans:
    pts = [(a, 0), (a + 0.3, 1), (b, 1), (b + 0.7, 0)]
    seg = ramp(pts)
    d = np.maximum(d, np.where((np.arange(N) >= tsamp(a)) & (np.arange(N) <= tsamp(b + 0.7)), seg, 0))

mus_d = mus * db(G_MUS) * db(DUCK_MUS * d)
sfx_d = sfx * db(G_SFX) * db(DUCK_SFX * d)
nar_d = nar * db(G_NAR)
mix = nar_d + mus_d + sfx_d


def loudnorm_measure(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af",
                        "loudnorm=I=-14:TP=-1:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True)
    return json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S).group(0))


tmp = os.path.join(A, "_premix.wav")
write_wav(tmp, mix / max(1.0, np.abs(mix).max()))
pre_scale = 1 / max(1.0, np.abs(mix).max())
m1 = loudnorm_measure(tmp)
G = -14.0 - float(m1["input_i"])                    # gain linéaire nécessaire
# limiteur doux pour que le gain linéaire respecte TP <= -1 dBTP (marge 0,8 dB pour les inter-échantillons)
mix_l = soft_limit(mix * pre_scale, db(-1.8 - G))
write_wav(tmp, mix_l)
m1 = loudnorm_measure(tmp)
af = ("loudnorm=I=-14:TP=-1:LRA=11:linear=true:print_format=json:"
      f"measured_I={m1['input_i']}:measured_TP={m1['input_tp']}:measured_LRA={m1['input_lra']}:"
      f"measured_thresh={m1['input_thresh']}:offset={m1['target_offset']}")
out = os.path.join(A, "ep01_mix.wav")
r = subprocess.run(["ffmpeg", "-y", "-hide_banner", "-nostats", "-i", tmp, "-af", af, "-ar", str(SR),
                    "-c:a", "pcm_s16le", out], capture_output=True, text=True)
m2 = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S).group(0))
os.remove(tmp)
print("passe 2 :", m2["normalization_type"], "gain", m2["target_offset"])

# stems au niveau du mix (ils se ré-additionnent à ~0,1 dB près : seul le limiteur diffère)
gst = pre_scale * db(-14.0 - float(m1["input_i"]))
for name, s in (("narration", nar_d), ("musique", mus_d), ("sfx", sfx_d)):
    write_wav(os.path.join(A, "STEMS", f"ep01_stem_{name}.wav"), np.clip(s * gst, -1, 1))
json.dump({"passe1": m1, "passe2": m2, "gains_db": {"narration": G_NAR, "musique": G_MUS, "sfx": G_SFX,
           "ducking_musique": DUCK_MUS, "ducking_sfx": DUCK_SFX}},
          open(os.path.join(A, "ep01_mix_mesures.json"), "w"), indent=1)
print("mix ok")
