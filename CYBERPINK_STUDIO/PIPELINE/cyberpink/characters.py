"""Construction des personnages CYBERPINK (avatars type Roblox R15, originaux).

Chaque personnage = 1 armature (rig) + pièces rigides parentées aux os (comme un avatar R15)
+ vêtements/cheveux + un mesh « visage » à shape keys pilotées par drivers depuis
des propriétés personnalisées de l'armature (face_*).
Le personnage regarde vers -Y. Sa gauche (.L) est +X.
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix
from . import matlib as ML

S = 0.32  # 1 stud en mètres

SPECS = {
    "LEO": dict(
        skin="#D9A27E", hair="#0E0D12", brow="#141217",
        jacket="#121118", pad="#26232F", pants="#1A1922", boots="#0B0B0E",
        accent="#FF1F8E", accent2="#FF6FB5", badge="#FF4FA8",
        torso_w=2.0, torso_d=1.0, arm_w=1.0, leg_scale=1.0, hip_w=2.0,
        hair_style="messy",
    ),
    "NAYA": dict(
        skin="#F1CBAE", hair="#CDD2E0", brow="#9EA3B4",
        jacket="#16141D", pad="#221F2B", pants="#1B1A24", boots="#0C0C10",
        accent="#FF5FB0", accent2="#38E8FF", badge=None,
        torso_w=1.8, torso_d=0.95, arm_w=0.9, leg_scale=0.97, hip_w=1.8,
        hair_style="bob",
    ),
    "KAEL": dict(
        skin="#8C5B3D", hair="#1B1310", brow="#140E0C",
        jacket="#12161D", pad="#222833", pants="#191B22", boots="#0B0C0E",
        accent="#20D8FF", accent2="#20D8FF", badge=None,
        torso_w=2.25, torso_d=1.1, arm_w=1.1, leg_scale=1.02, hip_w=2.2,
        hair_style="crest",
    ),
}

FACE_PROPS = ["brow_worry", "brow_angry", "brow_up", "brow_down", "eyes_wide", "eyes_squint",
              "blink", "look_x", "look_y", "mouth_frown", "mouth_tight", "mouth_smile"]


# ---------------------------------------------------------------- géométrie

def rbox(name, size, center, bevel=0.06, seg=2, mat=None, coll=None):
    """Boîte biseautée (dimensions en studs, centre en studs)."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if bevel > 0:
        b = min(bevel, min(size) * 0.45)
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=seg, affect="EDGES", profile=0.5)
    for v in bm.verts:
        v.co = (v.co + Vector(center)) * S
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    if mat:
        me.materials.append(mat)
    (coll or bpy.context.scene.collection).objects.link(ob)
    return ob


def parent_bone(ob, arm, bone):
    """Parente un objet à un os en conservant sa position monde."""
    mw = ob.matrix_world.copy()
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    pb = arm.pose.bones[bone]
    # matrice de parentage os : tête de l'os -> tail
    bone_mat = arm.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))
    ob.matrix_parent_inverse = bone_mat.inverted()
    ob.matrix_world = mw


# ---------------------------------------------------------------- visage

def _disk(bm, cx, cz, rx, rz, y, n=18):
    c = bm.verts.new((cx, y, cz))
    ring = [bm.verts.new((cx + rx * math.cos(2 * math.pi * i / n), y, cz + rz * math.sin(2 * math.pi * i / n))) for i in range(n)]
    for i in range(n):
        bm.faces.new((c, ring[(i + 1) % n], ring[i]))
    return [c] + ring


def _strip(bm, pts, th, y):
    """Bande épaisse le long d'une polyligne (x,z)."""
    top, bot = [], []
    for (x, z) in pts:
        top.append(bm.verts.new((x, y, z + th / 2)))
        bot.append(bm.verts.new((x, y, z - th / 2)))
    for i in range(len(pts) - 1):
        bm.faces.new((bot[i], bot[i + 1], top[i + 1], top[i]))
    return top + bot


def build_face(name, head_center, spec, coll):
    """Visage animable : sourcils, yeux (avec reflets), bouche fermée.
    Coordonnées en studs relatives au centre de la tête, plan avant y=-0.605."""
    y0 = -0.607
    bm = bmesh.new()
    groups = {}  # nom -> liste d'indices de sommets
    feats = {}

    def add(key, verts):
        bm.verts.ensure_lookup_table()
        feats[key] = verts

    eye = dict(rx=0.068, rz=0.105, x=0.19, z=0.03)
    for side, sx in (("L", 1), ("R", -1)):
        add("eye" + side, _disk(bm, sx * eye["x"], eye["z"], eye["rx"], eye["rz"], y0))
        add("hl" + side, _disk(bm, sx * eye["x"] + 0.022, eye["z"] + 0.045, 0.024, 0.024, y0 - 0.003, n=10))
        bx = [0.085, 0.16, 0.255]
        add("brow" + side, _strip(bm, [(sx * x, 0.215 + (0.012 if i == 1 else 0)) for i, x in enumerate(bx)], 0.045, y0))
    mx = [-0.12, -0.08, -0.04, 0.0, 0.04, 0.08, 0.12]
    add("mouth", _strip(bm, [(x, -0.215) for x in mx], 0.032, y0))

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    # indices par trait (ordre de création conservé)
    idx = 0
    order = ["eyeL", "hlL", "browL", "eyeR", "hlR", "browR", "mouth"]
    counts = {"eyeL": 19, "hlL": 11, "browL": 6, "eyeR": 19, "hlR": 11, "browR": 6, "mouth": 14}
    for k in order:
        groups[k] = list(range(idx, idx + counts[k]))
        idx += counts[k]
    # matériaux : 0 traits sombres, 1 reflets, 2 sourcils
    me.materials.append(ML.principled("FACE_ink", "#0B0709", rough=0.35))
    me.materials.append(ML.emission("FACE_highlight", "#FFFFFF", 1.2))
    me.materials.append(ML.principled(f"FACE_brow_{spec['brow']}", spec["brow"], rough=0.6))
    for p in me.polygons:
        vs = set(p.vertices)
        if vs <= set(groups["hlL"]) | set(groups["hlR"]):
            p.material_index = 1
        elif vs <= set(groups["browL"]) | set(groups["browR"]):
            p.material_index = 2
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)

    base = [v.co.copy() for v in me.vertices]
    ob.shape_key_add(name="Basis")

    def key(kname, fn, smin=0.0):
        sk = ob.shape_key_add(name=kname, from_mix=False)
        sk.slider_min = smin
        for g, ids in groups.items():
            for i in ids:
                d = fn(g, base[i])
                if d is not None:
                    sk.data[i].co = base[i] + Vector(d)
        return sk

    def brow_rot(g, co, inner_dz, outer_dz):
        if not g.startswith("brow"):
            return None
        t = (abs(co.x) - 0.085) / (0.255 - 0.085)  # 0 = intérieur, 1 = extérieur
        return (0, 0, inner_dz * (1 - t) + outer_dz * t)

    key("brow_worry", lambda g, c: brow_rot(g, c, 0.075, -0.025))
    key("brow_angry", lambda g, c: brow_rot(g, c, -0.065, 0.025) if g.startswith("brow") else None)
    key("brow_up", lambda g, c: (0, 0, 0.06) if g.startswith("brow") else None)
    key("brow_down", lambda g, c: (0, 0, -0.04) if g.startswith("brow") else None)

    def eye_scale(g, c, kx, kz, dz=0.0):
        if g[:-1] not in ("eye", "hl"):
            return None
        cx = (1 if g.endswith("L") else -1) * eye["x"]
        return ((c.x - cx) * (kx - 1), 0, (c.z - eye["z"]) * (kz - 1) + dz)

    key("eyes_wide", lambda g, c: eye_scale(g, c, 1.1, 1.28))
    key("eyes_squint", lambda g, c: (0, 0, -max(0.0, c.z - eye["z"]) * 0.55) if g[:-1] in ("eye", "hl") else None)
    key("blink", lambda g, c: eye_scale(g, c, 1.08, 0.08, -0.02) if g[:-1] == "eye" else ((0, 0.004, -0.05) if g[:-1] == "hl" else None))
    key("look_x", lambda g, c: (0.035, 0, 0) if g[:-1] in ("eye", "hl") else None, smin=-1.0)
    key("look_y", lambda g, c: (0, 0, 0.03) if g[:-1] in ("eye", "hl") else None, smin=-1.0)
    key("mouth_frown", lambda g, c: (0, 0, -0.055 * (c.x / 0.12) ** 2 + 0.012) if g == "mouth" else None)
    key("mouth_smile", lambda g, c: (0, 0, 0.05 * (c.x / 0.12) ** 2 - 0.01) if g == "mouth" else None)
    key("mouth_tight", lambda g, c: (-c.x * 0.3, 0, (c.z + 0.215) * -0.45) if g == "mouth" else None)

    # passage en mètres, placement sur la tête
    for kb in ob.data.shape_keys.key_blocks:
        for d in kb.data:
            d.co = (d.co + Vector(head_center)) * S
    for v in me.vertices:
        v.co = (v.co + Vector(head_center)) * S
    return ob


# ---------------------------------------------------------------- personnage

def build_character(cname, origin=(0, 0, 0), coll=None):
    sp = SPECS[cname]
    if coll is None:
        coll = bpy.data.collections.new("CHR_" + cname)
        bpy.context.scene.collection.children.link(coll)

    M = {k: ML.principled(f"{cname}_{k}", sp[k], rough=r, coat=c) for k, r, c in [
        ("skin", 0.45, 0.0), ("hair", 0.55, 0.0), ("jacket", 0.62, 0.1), ("pad", 0.32, 0.4),
        ("pants", 0.7, 0.0), ("boots", 0.35, 0.3)]}
    M["accent"] = ML.emission(f"{cname}_accent", sp["accent"], 7.0)
    M["accent2"] = ML.emission(f"{cname}_accent2", sp["accent2"], 5.0)

    ls = sp["leg_scale"]
    upleg, loleg, foot = 1.25 * ls, 1.15 * ls, 0.32
    hip_z = upleg + loleg + foot
    lowT, upT, head = 0.45, 1.55, 1.2
    sh_z = hip_z + lowT + upT
    tw, td, aw = sp["torso_w"], sp["torso_d"], sp["arm_w"]
    ax = tw / 2 + aw / 2
    lx = sp["hip_w"] / 4
    hc = (0, 0, sh_z + head / 2 + 0.02)

    # ---- armature
    ad = bpy.data.armatures.new(cname + "_RIG")
    arm = bpy.data.objects.new(cname + "_RIG", ad)
    coll.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = ad.edit_bones

    def bone(n, h, t, parent=None):
        b = eb.new(n)
        b.head = Vector(h) * S
        b.tail = Vector(t) * S
        b.roll = 0
        if parent:
            b.parent = eb[parent]
        return b

    bone("root", (0, 0, 0), (0, 0.8, 0))
    bone("hips", (0, 0, hip_z), (0, 0, hip_z + lowT), "root")
    bone("spine", (0, 0, hip_z + lowT), (0, 0, sh_z), "hips")
    bone("head", (0, 0, sh_z), (0, 0, sh_z + head), "spine")
    sp_z = sh_z - 0.35
    for side, sx in (("L", 1), ("R", -1)):
        bone(f"upperarm.{side}", (sx * ax, 0, sp_z), (sx * ax, 0, sp_z - 1.0), "spine")
        bone(f"lowerarm.{side}", (sx * ax, 0, sp_z - 1.0), (sx * ax, 0, sp_z - 1.95), f"upperarm.{side}")
        bone(f"hand.{side}", (sx * ax, 0, sp_z - 1.95), (sx * ax, 0, sp_z - 2.35), f"lowerarm.{side}")
        bone(f"upperleg.{side}", (sx * lx, 0, hip_z), (sx * lx, 0, hip_z - upleg), "hips")
        bone(f"lowerleg.{side}", (sx * lx, 0, hip_z - upleg), (sx * lx, 0, foot), f"upperleg.{side}")
        bone(f"foot.{side}", (sx * lx, 0, foot), (sx * lx, -0.6, 0.0), f"lowerleg.{side}")
    bpy.ops.object.mode_set(mode="OBJECT")
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    ad.display_type = "STICK"
    bpy.context.view_layer.update()

    parts = []

    def P(name, size, center, mat, bone_name, bevel=0.07, seg=2):
        ob = rbox(f"{cname}_{name}", size, center, bevel, seg, M[mat] if isinstance(mat, str) else mat, coll)
        parent_bone(ob, arm, bone_name)
        parts.append(ob)
        return ob

    # ---- corps (pièces R15)
    P("Head", (head, head, head), hc, "skin", "head", bevel=0.24, seg=4)
    P("UpperTorso", (tw, td, upT), (0, 0, hip_z + lowT + upT / 2), "jacket", "spine", 0.1)
    P("LowerTorso", (sp["hip_w"], td * 0.96, lowT), (0, 0, hip_z + lowT / 2), "pants", "hips", 0.06)
    P("Belt", (sp["hip_w"] * 1.02, td * 1.0, 0.12), (0, 0, hip_z + lowT - 0.04), "pad", "hips", 0.03)
    P("BeltTrim", (sp["hip_w"] * 1.03, td * 1.01, 0.03), (0, 0, hip_z + lowT - 0.04), "accent2", "hips", 0.0)
    for side, sx in (("L", 1), ("R", -1)):
        P(f"UpperArm.{side}", (aw, aw, 1.05), (sx * ax, 0, sp_z - 0.25), "jacket", f"upperarm.{side}", 0.09)
        P(f"LowerArm.{side}", (aw * 0.94, aw * 0.94, 0.98), (sx * ax, 0, sp_z - 1.47), "jacket", f"lowerarm.{side}", 0.08)
        P(f"Hand.{side}", (aw * 0.8, aw * 0.8, 0.42), (sx * ax, 0, sp_z - 2.15), "skin" if cname != "KAEL" else "pad", f"hand.{side}", 0.1)
        P(f"Pad.{side}", (aw * 1.12, aw * 1.1, 0.55), (sx * ax, 0, sh_z - 0.12), "pad", f"upperarm.{side}", 0.1, 3)
        P(f"PadStrip.{side}", (aw * 1.13, 0.06, 0.08), (sx * ax, -aw * 0.55, sh_z - 0.2), "accent", f"upperarm.{side}", 0.0)
        P(f"ArmStrip.{side}", (aw * 0.96, aw * 0.96, 0.07), (sx * ax, 0, sp_z - 1.6), "accent", f"lowerarm.{side}", 0.0)
        P(f"UpperLeg.{side}", (sp["hip_w"] / 2 * 0.98, td * 0.94, upleg), (sx * lx, 0, hip_z - upleg / 2), "pants", f"upperleg.{side}", 0.08)
        P(f"LowerLeg.{side}", (sp["hip_w"] / 2 * 0.94, td * 0.9, loleg), (sx * lx, 0, foot + loleg / 2), "pants", f"lowerleg.{side}", 0.08)
        P(f"Knee.{side}", (sp["hip_w"] / 2 * 0.7, 0.18, 0.42), (sx * lx, -td * 0.47, foot + loleg - 0.22), "pad", f"lowerleg.{side}", 0.06)
        P(f"Boot.{side}", (sp["hip_w"] / 2 * 0.98, td * 0.95, 0.62), (sx * lx, 0, foot + 0.24), "boots", f"lowerleg.{side}", 0.08)
        P(f"Foot.{side}", (sp["hip_w"] / 2 * 0.98, td * 1.15, foot), (sx * lx, -0.08, foot / 2), "boots", f"foot.{side}", 0.08)
    # ---- veste : col, fermeture, bandes
    P("Collar", (tw * 0.62, td * 0.75, 0.32), (0, 0.12, sh_z + 0.08), "jacket", "spine", 0.08)
    P("Zip", (0.06, 0.04, upT * 0.9), (0, -td / 2 - 0.01, hip_z + lowT + upT / 2), "pad", "spine", 0.0)
    P("ChestStrip", (tw * 1.005, td * 1.01, 0.06), (0, 0, hip_z + lowT + upT * 0.33), "accent2", "spine", 0.0)
    if sp["badge"]:
        badge = ML.emission(f"{cname}_badge", sp["badge"], 9.0)
        b = P("Badge", (0.26, 0.06, 0.26), (0.48, -td / 2 - 0.03, hip_z + lowT + upT * 0.72), badge, "spine", 0.1, 3)
        b["role"] = "insigne_coeur_rose"
    if cname == "NAYA":
        P("CollarCyan", (tw * 0.64, td * 0.77, 0.04), (0, 0.12, sh_z + 0.2), "accent2", "spine", 0.0)
    if cname == "KAEL":
        for side, sx in (("L", 1), ("R", -1)):
            P(f"Glove.{side}", (aw * 0.98, aw * 0.98, 0.3), (sx * ax, 0, sp_z - 1.86), "pad", f"lowerarm.{side}", 0.06)

    # ---- cheveux (blocs sculptés, parentés à la tête)
    hz = hc[2]
    H = []
    st = sp["hair_style"]
    if st == "messy":
        H += [((1.3, 1.3, 0.5), (0, 0.05, hz + 0.48)), ((1.3, 0.55, 1.05), (0, 0.42, hz + 0.08)),
              ((0.2, 1.1, 0.85), (0.62, 0.1, hz + 0.25)), ((0.2, 1.1, 0.85), (-0.62, 0.1, hz + 0.25))]
        spikes = [((0.42, 0.5, 0.32), (-0.36, -0.42, hz + 0.6), (25, 0, 18)), ((0.4, 0.5, 0.3), (0.05, -0.45, hz + 0.66), (30, 0, -8)),
                  ((0.38, 0.45, 0.3), (0.42, -0.38, hz + 0.6), (22, 0, -22)), ((0.35, 0.5, 0.3), (-0.15, 0.1, hz + 0.78), (-12, 15, 0)),
                  ((0.35, 0.45, 0.28), (0.32, 0.25, hz + 0.74), (-20, -10, 10))]
    elif st == "bob":
        H += [((1.32, 1.32, 0.48), (0, 0.04, hz + 0.47)), ((1.32, 0.6, 1.4), (0, 0.4, hz - 0.08)),
              ((0.22, 1.2, 1.35), (0.64, 0.06, hz - 0.08)), ((0.22, 1.2, 1.15), (-0.64, 0.06, hz + 0.02))]
        spikes = [((0.95, 0.22, 0.34), (0.2, -0.62, hz + 0.47), (0, 0, -12)), ((0.5, 0.2, 0.55), (0.52, -0.6, hz + 0.25), (0, 0, -8))]
    else:  # crest
        H += [((1.28, 1.28, 0.32), (0, 0.03, hz + 0.5)), ((1.28, 0.4, 0.9), (0, 0.46, hz + 0.18)),
              ((0.12, 1.0, 0.5), (0.62, 0.12, hz + 0.38)), ((0.12, 1.0, 0.5), (-0.62, 0.12, hz + 0.38))]
        spikes = [((0.5, 0.9, 0.26), (0, -0.05, hz + 0.72), (8, 0, 0)), ((0.42, 0.3, 0.22), (0, -0.5, hz + 0.66), (25, 0, 0))]
    for i, (sz, ct) in enumerate(H):
        P(f"Hair{i}", sz, ct, "hair", "head", 0.1, 2)
    for i, (sz, ct, rot) in enumerate(spikes):
        ob = rbox(f"{cname}_HairSpike{i}", sz, (0, 0, 0), 0.1, 2, M["hair"], coll)
        ob.rotation_euler = [math.radians(a) for a in rot]
        ob.location = Vector(ct) * S
        bpy.context.view_layer.update()
        parent_bone(ob, arm, "head")
        parts.append(ob)

    # ---- visage
    face = build_face(f"{cname}_Face", hc, sp, coll)
    parent_bone(face, arm, "head")
    for p in FACE_PROPS:
        arm["face_" + p] = 0.0
        ui = arm.id_properties_ui("face_" + p)
        ui.update(min=-1.0 if p.startswith("look") else 0.0, max=1.0, soft_min=-1.0 if p.startswith("look") else 0.0, soft_max=1.0)
        kb = face.data.shape_keys.key_blocks[p]
        fc = kb.driver_add("value")
        drv = fc.driver
        drv.type = "AVERAGE"
        v = drv.variables.new()
        v.type = "SINGLE_PROP"
        v.targets[0].id = arm
        v.targets[0].data_path = f'["face_{p}"]'

    arm["character"] = cname
    arm["head_center_z"] = hc[2] * S
    arm.location = origin
    return arm, coll
