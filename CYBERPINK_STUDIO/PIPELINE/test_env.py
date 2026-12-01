"""Étapes 4–5 : construit l'environnement, le sauvegarde, et rend des plans de test (caméra/lumière/expressions)."""
import math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from cyberpink import assemble, props as PR, anim as A, city as C

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "EPISODE_01", "RENDERS", "tests")
res = int(sys.argv[sys.argv.index("--res") + 1]) if "--res" in sys.argv else 50
samples = int(sys.argv[sys.argv.index("--samples") + 1]) if "--samples" in sys.argv else 16

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene
o = assemble.build_all()
PR.render_setup(scn, res=res, samples=samples)

if "--save-env" in sys.argv:
    d = os.path.join(ROOT, "ENVIRONMENTS", "CYBERPINK_CITY"); os.makedirs(d, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(d, "CYBERPINK_CITY_v001.blend"), compress=True)

cam = bpy.data.objects.new("CAM_test", bpy.data.cameras.new("CAM_test")); scn.collection.objects.link(cam); scn.camera = cam


def aim(loc, tgt, lens, roll=0.0):
    cam.location = loc
    d = Vector(tgt) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens


def shot(name, frame=300):
    scn.frame_set(frame)
    scn.render.filepath = os.path.join(OUT, name)
    t = time.time(); bpy.ops.render.render(write_still=True)
    print(f"[temps] {name}: {time.time() - t:.1f} s")


arms = o["arms"]
for n, a in arms.items():
    A.apply_pose(a, 1, "debout")
A.apply_pose(arms["NAYA"], 1, "tient_appareil")
A.apply_pose(arms["LEO"], 1, "regarde_haut")
for n, e in (("LEO", "inquietude"), ("NAYA", "concentration"), ("KAEL", "mefiance")):
    A.expression(arms[n], 1, e)
C.key_global("CrackAmount", 1, 0.45)
PR.key_alpha(o["holos"]["holo_01_alerte"], 1, 1.0)
PR.key_light(o["holo_light"], 1, energy=4.0)

which = sys.argv[sys.argv.index("--shots") + 1].split(",") if "--shots" in sys.argv else ["aerial", "wide", "cu"]
if "aerial" in which:
    aim((150, -700, 330), (0, 1400, 120), 24); shot("T10_aerien.png")
if "wide" in which:
    aim((4.5, -126.5, 72.2), (0, -116, 71.6), 28); shot("T11_passerelle_large.png")
if "cu" in which:
    cam.data.dof.use_dof = True; cam.data.dof.focus_distance = 1.25; cam.data.dof.aperture_fstop = 2.0
    hz = arms["LEO"]["head_center_z"]
    aim((0.35, -116.95, 70 + hz - 0.02), (0, -118.15, 70 + hz + 0.02), 70); shot("T12_gp_leo.png")
