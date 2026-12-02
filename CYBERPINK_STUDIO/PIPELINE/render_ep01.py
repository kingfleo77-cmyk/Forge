"""Rendu de l'épisode 1.
  --stills [--res 33] [--samples 8]      : une vignette au milieu de chaque plan (contrôle du découpage)
  --scene SC03 [--res 67] [--samples 10] : rendu des images d'une séquence -> EPISODE_01/RENDERS/SC03/####.png
  --frames 1000-1010                     : limite la plage (avec --scene)
Les images déjà rendues sont sautées (reprise possible après interruption).
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EP = os.path.join(ROOT, "EPISODE_01")
arg = lambda k, d=None: sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d
res = int(arg("--res", 67)); samples = int(arg("--samples", 4))

MASTER = arg("--master", "EP01_MASTER_v002.blend")
bpy.ops.wm.open_mainfile(filepath=os.path.join(EP, "SCENES", MASTER))
meta = json.load(open(os.path.join(EP, "SCENES", "ep01_scenes.json")))


def setup(s):
    s.render.resolution_percentage = res
    s.cycles.samples = samples
    s.render.use_overwrite = False
    s.render.use_placeholder = True


if "--stills" in sys.argv:
    s = bpy.data.scenes["EP01_MASTER"]
    setup(s)
    out = os.path.join(EP, "RENDERS", "stills")
    os.makedirs(out, exist_ok=True)
    only = arg("--only", "")
    for code, f0, f1, cam in meta["shots"]:
        if only and code not in only.split(","):
            continue
        f = (f0 + f1) // 2 if "--at" not in sys.argv else int(arg("--at"))
        s.camera = bpy.data.objects[cam]
        s.frame_set(f)
        s.render.filepath = os.path.join(out, f"{code}_{f:04d}.png")
        t = time.time()
        bpy.ops.render.render(write_still=True, scene=s.name)
        print(f"[still] {code} image {f} : {time.time() - t:.1f} s", flush=True)
else:
    sc = arg("--scene")
    s = bpy.data.scenes[meta["scenes"][sc]]
    setup(s)
    if arg("--frames"):
        a, b = map(int, arg("--frames").split("-"))
        s.frame_start, s.frame_end = a, b
    out = os.path.join(EP, "RENDERS", sc)
    os.makedirs(out, exist_ok=True)
    s.render.filepath = os.path.join(out, "")
    t0 = [time.time()]

    def post(scene, *a):
        t = time.time()
        print(f"[frame] {sc} {scene.frame_current} {t - t0[0]:.1f}s", flush=True)
        t0[0] = t

    bpy.app.handlers.render_post.append(post)
    bpy.ops.render.render(animation=True, scene=s.name)
    print("[done]", sc)
