"""Étape 3 : construit et sauvegarde les 3 personnages + vérifie le rig + planches de test.
Usage : /tmp/bpyenv/venv/bin/python build_characters.py [--sheet]
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from cyberpink import characters as CH, anim as A, matlib as ML

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def check_conventions(arm):
    """Vérifie que rx<0 amène la main vers l'avant (-Y) et que head rx>0 lève le regard."""
    pb = arm.pose.bones["upperarm.L"]
    bpy.context.view_layer.update()
    t0 = (arm.matrix_world @ arm.pose.bones["hand.L"].tail).copy()
    pb.rotation_euler = (math.radians(-80), 0, 0)
    bpy.context.view_layer.update()
    t1 = arm.matrix_world @ arm.pose.bones["hand.L"].tail
    pb.rotation_euler = (0, 0, math.radians(30))
    bpy.context.view_layer.update()
    t2 = arm.matrix_world @ arm.pose.bones["hand.L"].tail
    pb.rotation_euler = (0, 0, 0)
    h = arm.pose.bones["head"]
    h.rotation_euler = (math.radians(30), 0, 0); bpy.context.view_layer.update()
    ht = arm.matrix_world @ h.tail
    h.rotation_euler = (0, 0, math.radians(30)); bpy.context.view_layer.update()
    hz = arm.matrix_world @ h.tail
    h.rotation_euler = (0, 0, 0)
    face = bpy.data.objects[arm["character"] + "_Face"]
    # direction du regard : la normale avant de la tête (-Y local) après rotation Z
    bpy.context.view_layer.update()
    print(f"[rig] bras rx=-80 : dY={t1.y - t0.y:+.3f} (attendu <0, vers l'avant)  rz=+30 : dX={t2.x - t0.x:+.3f} (attendu >0, écarté)")
    print(f"[rig] tête rx=+30 : tail dY={ht.y:+.3f} (>0 = tête vers l'arrière = lever le regard)  rz=+30 tail.x={hz.x:+.3f}")
    print(f"[rig] visage {face.name}: {len(face.data.vertices)} sommets, shape keys = {[k.name for k in face.data.shape_keys.key_blocks]}")


def save_character(name):
    reset()
    arm, coll = CH.build_character(name)
    bpy.context.view_layer.update()
    check_conventions(arm)
    d = os.path.join(ROOT, "CHARACTERS", name)
    os.makedirs(d, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(d, f"{name}_v001.blend"), compress=True)
    # export FBX pour import Roblox Studio (avatar rigide R15 + squelette)
    try:
        bpy.ops.export_scene.fbx(filepath=os.path.join(d, f"{name}_roblox_R15.fbx"), use_selection=False,
                                 add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_UNITS")
    except Exception as e:  # noqa
        print("[fbx] export impossible :", e)
    print("[ok] sauvegardé", name)


def sheet():
    """Planche : les trois personnages + gros plans expressions."""
    reset()
    sc = bpy.context.scene
    arms = {}
    for i, n in enumerate(["KAEL", "LEO", "NAYA"]):
        arm, _ = CH.build_character(n, origin=((i - 1) * 1.05, 0, 0))
        arms[n] = arm
    w = bpy.data.worlds.new("W"); sc.world = w
    w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = ML.hex_rgb("#1A0B2A")
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.6
    def area(name, loc, rot, col, power, size=2.0):
        L = bpy.data.lights.new(name, "AREA"); L.color = ML.hex_rgb(col)[:3]; L.energy = power; L.size = size
        o = bpy.data.objects.new(name, L); o.location = loc; o.rotation_euler = [math.radians(a) for a in rot]
        sc.collection.objects.link(o)
    area("key", (-2.5, -3.5, 3.2), (55, 0, -35), "#FFC2E0", 900)
    area("rim", (3, 2.5, 3), (-60, 0, 140), "#3BE6FF", 700)
    area("fill", (2, -4, 1.0), (80, 0, 25), "#B070FF", 200)
    fl = bpy.data.meshes.new("floor"); fo = bpy.data.objects.new("floor", fl); sc.collection.objects.link(fo)
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=20); bm.to_mesh(fl); bm.free()
    fl.materials.append(ML.principled("floor", "#120A18", rough=0.25))
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam)
    sc.camera = cam
    sc.render.engine = "CYCLES"; sc.cycles.samples = 48; sc.cycles.use_denoising = True
    sc.render.resolution_x = 1080; sc.render.resolution_y = 1920
    sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
    out = os.path.join(ROOT, "EPISODE_01", "RENDERS", "tests")
    os.makedirs(out, exist_ok=True)
    # 1) plan d'ensemble
    cam.location = (0, -6.2, 1.25); cam.rotation_euler = (math.radians(88), 0, 0); cam.data.lens = 40
    sc.render.filepath = os.path.join(out, "T01_lineup.png"); bpy.ops.render.render(write_still=True)
    # 2) gros plans expressions sur Léo
    leo = arms["LEO"]
    hz = leo["head_center_z"]
    cam.data.lens = 85
    for i, ex in enumerate(["neutre", "inquietude", "peur", "determination_tristesse"]):
        for p in CH.FACE_PROPS:
            leo["face_" + p] = 0.0
        for k, v in A.EXPRESSIONS[ex].items():
            leo["face_" + k] = v
        leo["face_look_x"] = 0.0 if i % 2 == 0 else -0.6
        leo.pose.bones["head"].rotation_euler = (math.radians(-8 if ex == "inquietude" else 0), 0, 0)
        bpy.context.view_layer.update()
        cam.location = (0.0, -2.3, hz); cam.rotation_euler = (math.radians(90), 0, 0)
        sc.render.resolution_x = 540; sc.render.resolution_y = 540
        sc.render.filepath = os.path.join(out, f"T02_expr_{i}_{ex}.png"); bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "--sheet" in sys.argv:
        sheet()
    else:
        for n in ["LEO", "NAYA", "KAEL"]:
            save_character(n)
