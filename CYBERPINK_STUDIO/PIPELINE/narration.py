"""CYBERPINK — Épisode 1 : synthèse + traitement de la narration, et calcul de la timeline.

Voix : Mimic3 / modèle VITS « fr_FR/m-ailabs_low », locuteur gilles_g_le_blanc
(jeu de données M-AILABS — licence autorisant l'usage commercial, voir LICENSE_VOIX.txt).

Sortie :
  EPISODE_01/AUDIO/NARRATION/raw/<id>.wav        voix brute (22,05 kHz)
  EPISODE_01/AUDIO/NARRATION/proc/<id>.wav       voix traitée (48 kHz, grave, compressée)
  EPISODE_01/AUDIO/NARRATION/narration_full.wav  piste narration complète calée
  EPISODE_01/EDITS/timeline_ep01.json            timeline maîtresse (scènes, répliques, secondes)
  EPISODE_01/EDITS/ep01_sous_titres.srt          sous-titres
Usage : python3 narration.py  (nécessite MIMIC3 = chemin du binaire mimic3)
"""
import json, os, subprocess, wave
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EP = os.path.join(ROOT, "EPISODE_01")
NAR = os.path.join(EP, "AUDIO", "NARRATION")
MIMIC3 = os.environ.get("MIMIC3", "/tmp/bpyenv/ttsvenv/bin/mimic3")
VOICE = "fr_FR/m-ailabs_low#gilles_g_le_blanc"
SR = 48000
FPS = 30

# Structure dramatique : (scène, titre, pré-roll s, [(id_réplique, silence_après_s)], post-roll s)
SCENES = [
    ("SC01", "La beauté d'une planète condamnée", 1.8, [("s1a", 0.6), ("s1b", 0.8), ("s1c", 0.0)], 1.2),
    ("SC02", "Les trois amis",                    0.6, [("s2a", 0.5), ("s2b", 0.6), ("s2c", 0.0)], 0.9),
    ("SC03", "L'alerte",                          1.8, [("s3a", 0.7), ("s3b", 0.0)], 1.2),
    ("SC04", "Le message interdit",               1.2, [("s4a", 0.6), ("s4b", 0.5), ("s4c", 0.7), ("s4d", 0.0)], 1.4),
    ("SC05", "Le choix",                          1.0, [("s5a", 0.8), ("s5b", 0.0)], 2.2),
    ("SC06", "Le dernier coucher de soleil",      1.0, [("s6a", 0.7), ("s6b", 0.9), ("s6c", 0.0)], 1.8),
]
END_CARD = 6.0  # noir + impact + carton « ÉPISODE 2 — LES OUBLIÉS » + silence


def read_lines():
    lines = {}
    with open(os.path.join(NAR, "narration_ep01.txt"), encoding="utf-8") as f:
        for ln in f:
            if ln.startswith("#") or not ln.strip():
                continue
            i, disp, say = ln.rstrip("\n").split("|")
            lines[i] = (disp, say)
    return lines


def wav_read(p):
    w = wave.open(p)
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    return x, w.getframerate()


def wav_write(p, x, sr):
    x = np.clip(x, -1, 1)
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


def trim(x, thr=0.008, pad=0.03, sr=SR):
    idx = np.where(np.abs(x) > thr)[0]
    if len(idx) == 0:
        return x
    a = max(0, idx[0] - int(pad * sr)); b = min(len(x), idx[-1] + int(pad * sr))
    y = x[a:b].copy()
    f = int(0.01 * sr)
    y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
    return y


def main():
    lines = read_lines()
    os.makedirs(os.path.join(NAR, "raw"), exist_ok=True)
    os.makedirs(os.path.join(NAR, "proc"), exist_ok=True)
    clips = {}
    for i, (disp, say) in lines.items():
        raw = os.path.join(NAR, "raw", i + ".wav")
        proc = os.path.join(NAR, "proc", i + ".wav")
        with open(raw, "wb") as fo:
            subprocess.run([MIMIC3, "--voice", VOICE, "--length-scale", "1.0",
                            "--noise-scale", "0.55", "--noise-w", "0.7"],
                           input=say.encode(), stdout=fo, stderr=subprocess.DEVNULL, check=True)
        # Voix grave et cinématographique : -1 demi-ton (durée conservée), corps dans les bas-médiums,
        # présence, dé-essing léger, compression douce.
        af = ("aresample=48000,rubberband=pitch=0.944:formant=preserved,"
              "highpass=f=60,equalizer=f=140:t=q:w=1.0:g=3.5,equalizer=f=320:t=q:w=1.2:g=-1.5,"
              "equalizer=f=3200:t=q:w=1.5:g=2,equalizer=f=7000:t=q:w=2:g=-3,"
              "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=2")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-af", af, "-ac", "1", "-ar", str(SR), proc], check=True)
        x, _ = wav_read(proc)
        x = trim(x)
        x = x / (np.abs(x).max() + 1e-9) * 0.89
        wav_write(proc, x, SR)
        clips[i] = x

    # Timeline
    t = 0.0
    tl = {"fps": FPS, "sr": SR, "scenes": [], "lines": []}
    for sc, title, pre, items, post in SCENES:
        start = t
        t += pre
        for lid, gap in items:
            d = len(clips[lid]) / SR
            tl["lines"].append({"id": lid, "scene": sc, "start": round(t, 3), "end": round(t + d, 3),
                                "text": lines[lid][0]})
            t += d + gap
        t += post
        # cale les frontières de scènes sur des images entières
        t = round(t * FPS) / FPS
        tl["scenes"].append({"id": sc, "title": title, "start": round(start, 3), "end": round(t, 3),
                             "frame_start": int(round(start * FPS)) + 1, "frame_end": int(round(t * FPS))})
    tl["end_card"] = {"start": round(t, 3), "end": round(t + END_CARD, 3)}
    tl["duration"] = round(t + END_CARD, 3)

    full = np.zeros(int((t + END_CARD) * SR) + SR, np.float32)
    for ln in tl["lines"]:
        a = int(ln["start"] * SR); x = clips[ln["id"]]
        full[a:a + len(x)] += x
    wav_write(os.path.join(NAR, "narration_full.wav"), full, SR)

    os.makedirs(os.path.join(EP, "EDITS"), exist_ok=True)
    with open(os.path.join(EP, "EDITS", "timeline_ep01.json"), "w", encoding="utf-8") as f:
        json.dump(tl, f, ensure_ascii=False, indent=1)

    def ts(s):
        ms = int(round(s * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); sec, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{sec:02d},{ms:03d}"
    with open(os.path.join(EP, "EDITS", "ep01_sous_titres.srt"), "w", encoding="utf-8") as f:
        for k, ln in enumerate(tl["lines"], 1):
            f.write(f"{k}\n{ts(ln['start'])} --> {ts(ln['end'] + 0.25)}\n{ln['text']}\n\n")
    for s in tl["scenes"]:
        print(s["id"], s["start"], s["end"], s["frame_start"], s["frame_end"], s["title"])
    print("durée totale", tl["duration"])


if __name__ == "__main__":
    main()
