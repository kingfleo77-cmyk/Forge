"""Mégapole CYBERPINK : ciel artificiel, monde, sol, tours, Cœur Rose, relais, routes suspendues,
véhicules volants, publicités holographiques. Tout est procédural et original.

Repères (mètres) : nord = +Y. Passerelle « Belvédère 9 » centrée en PASSERELLE.
Cœur Rose en HEART. Paramètres animables globaux dans le groupe de nœuds « CP_Global » :
  WaveR / WaveW (vague d'énergie), HeartPower (0..1), CrackAmount (0..1), Collapse (0..1).
"""
import math, os, random
import bpy, bmesh
from mathutils import Vector
from . import matlib as ML
from .nodes import NB

HEART = Vector((0, 2400, 0))
PASSERELLE = Vector((0, -120, 70))
DOME_C = Vector((0, 1000, 0))
DOME_R = 7000.0
DISTRICTS_OFF = (3, 5, 7)
TEX = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "ASSETS", "VFX", "textures")


def coll(name, parent=None):
    c = bpy.data.collections.get(name) or bpy.data.collections.new(name)
    if c.name not in (parent or bpy.context.scene.collection).children:
        (parent or bpy.context.scene.collection).children.link(c)
    return c


def link(ob, c):
    c.objects.link(ob)
    return ob


def district_of(x, y):
    col = 0 if x < -300 else (1 if x <= 300 else 2)
    row = 0 if y < 400 else (1 if y <= 1100 else 2)
    return row * 3 + col


# ------------------------------------------------------------------ paramètres globaux

def global_params():
    g = bpy.data.node_groups.get("CP_Global")
    if g:
        return g
    g = bpy.data.node_groups.new("CP_Global", "ShaderNodeTree")
    out = g.nodes.new("NodeGroupOutput")
    for name, v in [("WaveR", -100.0), ("WaveW", 160.0), ("HeartPower", 1.0), ("CrackAmount", 0.0),
                    ("Collapse", 0.0), ("CityFlicker", 1.0)]:
        g.interface.new_socket(name, in_out="OUTPUT", socket_type="NodeSocketFloat")
        n = g.nodes.new("ShaderNodeValue"); n.name = n.label = name
        n.outputs[0].default_value = v
        g.links.new(n.outputs[0], out.inputs[name])
    return g


def gp_socket(nb):
    gn = nb.n("ShaderNodeGroup")
    gn.node_tree = global_params()
    return gn.outputs


def key_global(name, frame, value, interp="BEZIER"):
    g = global_params()
    s = g.nodes[name].outputs[0]
    s.default_value = value
    s.keyframe_insert("default_value", frame=frame)
    fc = g.animation_data.action.fcurves.find(f'nodes["{name}"].outputs[0].default_value')
    for kp in fc.keyframe_points:
        if abs(kp.co[0] - frame) < 0.01:
            kp.interpolation = interp
    return fc


# ------------------------------------------------------------------ monde & ciel

def build_world():
    w = bpy.data.worlds.new("CP_World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear(); nb = NB(nt)
    out = nb.n("ShaderNodeOutputWorld")
    lp = nb.n("ShaderNodeLightPath")
    tc = nb.n("ShaderNodeTexCoord")
    vor = nb.n("ShaderNodeTexVoronoi", {"Scale": 380.0, "Randomness": 1.0}, voronoi_dimensions="3D", feature="F1")
    nb.link(tc.outputs["Generated"], vor.inputs["Vector"])
    star = nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", vor.outputs["Distance"], 22.0), clamp=True)
    star = nb.math("POWER", star, 6.0)
    bright = nb.math("MULTIPLY", star, nb.math("MULTIPLY", vor.outputs["Color"], 3.0))
    sky = nb.mix(bright, ML.hex_rgb("#05020A"), (1.0, 0.92, 0.98, 1.0))
    amb = ML.hex_rgb("#3B1454")
    col = nb.mix(lp.outputs["Is Camera Ray"], amb, sky)
    bg = nb.n("ShaderNodeBackground", {"Color": col, "Strength": 1.0})
    nb.link(bg.outputs[0], out.inputs[0])
    return w


def build_dome(c):
    me = bpy.data.meshes.new("SKY_Dome")
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=96, v_segments=48, radius=DOME_R)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.08 * DOME_R], context="VERTS")
    bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new("SKY_Dome", me), c)
    ob.location = DOME_C
    ob.pass_index = 1
    ob.visible_shadow = False
    m = bpy.data.materials.new("SKY_Artificiel"); m.use_nodes = True
    m.cycles.emission_sampling = "NONE"
    nt = m.node_tree; nt.nodes.clear(); nb = NB(nt)
    out = nb.n("ShaderNodeOutputMaterial")
    G = gp_socket(nb)
    geo = nb.n("ShaderNodeNewGeometry")
    d = nb.vmath("NORMALIZE", nb.vmath("SUBTRACT", geo.outputs["Position"], tuple(DOME_C)))
    dz = nb.sep(d)[2]
    elev = nb.math("MAXIMUM", dz, 0.0)
    grad = nb.ramp(elev, [(0.0, ML.hex_rgb("#FF6FB2")), (0.05, ML.hex_rgb("#F0387F")), (0.16, ML.hex_rgb("#8E2386")),
                          (0.38, ML.hex_rgb("#3A0F5A")), (0.75, ML.hex_rgb("#1A0730")), (1.0, ML.hex_rgb("#12051F"))])
    # intensité : horizon très lumineux, s'atténue avec HeartPower
    hp = G["HeartPower"]
    inten = nb.math("MULTIPLY_ADD", hp, 1.6, 0.6)
    # projection stéréographique du dôme -> coordonnées 2D (Voronoï 2D, 3x moins coûteux)
    dsp = nb.sep(d)
    den = nb.math("ADD", dsp[2], 1.0)
    st = nb.n("ShaderNodeCombineXYZ"); nb.set(st.inputs[0], nb.math("DIVIDE", dsp[0], den)); nb.set(st.inputs[1], nb.math("DIVIDE", dsp[1], den))
    d2 = st.outputs[0]
    # panneaux du bouclier
    pv = nb.vmath("SCALE", d2, None); pv.node.inputs["Scale"].default_value = 16.0
    vor = nb.n("ShaderNodeTexVoronoi", {"Randomness": 0.25}, voronoi_dimensions="2D", feature="DISTANCE_TO_EDGE")
    nb.link(pv, vor.inputs["Vector"])
    seam = nb.math("SUBTRACT", 1.0, nb.math("DIVIDE", vor.outputs["Distance"], 0.035), clamp=True)
    seam = nb.math("MULTIPLY", seam, nb.math("MULTIPLY", nb.math("GREATER_THAN", elev, 0.04), 0.16))
    vorc = nb.n("ShaderNodeTexVoronoi", {"Randomness": 0.25}, voronoi_dimensions="2D", feature="F1")
    nb.link(pv, vorc.inputs["Vector"])
    cellr = nb.sep(vorc.outputs["Color"])[0]
    # effondrement : du zénith vers l'horizon
    thr = nb.math("MULTIPLY", G["Collapse"], nb.math("MULTIPLY_ADD", elev, 1.6, -0.05))
    dead = nb.math("LESS_THAN", cellr, thr)
    # fissures : lignes de Voronoï déformées par du bruit, brisées en segments,
    # n'apparaissant que dans des régions qui s'étendent avec CrackAmount
    dn = nb.n("ShaderNodeTexNoise", {"Scale": 3.0, "Detail": 4.0}, noise_dimensions="3D")
    nb.link(d2, dn.inputs["Vector"])
    off = nb.vmath("SCALE", nb.vmath("SUBTRACT", dn.outputs["Color"], (0.5, 0.5, 0.5)))
    off.node.inputs["Scale"].default_value = 0.12
    warp = nb.vmath("ADD", d2, off)
    cv = nb.vmath("SCALE", warp); cv.node.inputs["Scale"].default_value = 7.0
    vcr = nb.n("ShaderNodeTexVoronoi", {"Randomness": 1.0}, voronoi_dimensions="2D", feature="DISTANCE_TO_EDGE")
    nb.link(cv, vcr.inputs["Vector"])
    crack = nb.math("SUBTRACT", 1.0, nb.math("DIVIDE", vcr.outputs["Distance"], 0.0055), clamp=True)
    halo = nb.math("SUBTRACT", 1.0, nb.math("DIVIDE", vcr.outputs["Distance"], 0.045), clamp=True)
    seg = nb.n("ShaderNodeTexNoise", {"Scale": 14.0, "Detail": 2.0}, noise_dimensions="3D")
    nb.link(d2, seg.inputs["Vector"])
    segm = nb.math("MULTIPLY", nb.math("SUBTRACT", seg.outputs["Fac"], 0.47), 12.0, clamp=True)
    nz = nb.n("ShaderNodeTexNoise", {"Scale": 1.3, "Detail": 2.0}, noise_dimensions="3D")
    nb.link(d, nz.inputs["Vector"])
    thrc = nb.math("MULTIPLY_ADD", G["CrackAmount"], -0.6, 1.0)
    region = nb.math("MULTIPLY", nb.math("SUBTRACT", nz.outputs["Fac"], thrc), 9.0, clamp=True)
    region = nb.math("MULTIPLY", region, nb.math("GREATER_THAN", elev, 0.02))
    cr = nb.math("MULTIPLY", nb.math("ADD", nb.math("MULTIPLY", crack, segm), nb.math("MULTIPLY", halo, 0.10)), region)
    cr = nb.math("MULTIPLY", cr, G["CityFlicker"])
    col = nb.mix(seam, grad, ML.hex_rgb("#FF8FD0"), "ADD")
    em = nb.n("ShaderNodeEmission", {"Color": col, "Strength": inten})
    emc = nb.n("ShaderNodeEmission", {"Color": ML.hex_rgb("#FFE6F6"), "Strength": nb.math("MULTIPLY", cr, 28.0)})
    add = nb.n("ShaderNodeAddShader"); nb.link(em.outputs[0], add.inputs[0]); nb.link(emc.outputs[0], add.inputs[1])
    tr = nb.n("ShaderNodeBsdfTransparent")
    mx = nb.n("ShaderNodeMixShader"); nb.set(mx.inputs[0], dead); nb.link(add.outputs[0], mx.inputs[1]); nb.link(tr.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs[0])
    me.materials.append(m)
    return ob


# ------------------------------------------------------------------ sol

def build_ground(c):
    me = bpy.data.meshes.new("GROUND")
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=6000); bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new("GROUND", me), c); ob.location = (0, 1200, 0)
    m = bpy.data.materials.new("GROUND_mouille"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; nb = NB(nt)
    b.inputs["Base Color"].default_value = ML.hex_rgb("#0B0910")
    b.inputs["Metallic"].default_value = 0.2
    geo = nb.n("ShaderNodeNewGeometry")
    nz = nb.n("ShaderNodeTexNoise", {"Scale": 0.02, "Detail": 4.0}); nb.link(geo.outputs["Position"], nz.inputs["Vector"])
    nb.link(nb.ramp(nz.outputs["Fac"], [(0.45, (0.05, 0.05, 0.05, 1)), (0.6, (0.4, 0.4, 0.4, 1))]), b.inputs["Roughness"])
    # lignes de rues lumineuses
    p = nb.sep(geo.outputs["Position"])
    lx = nb.math("LESS_THAN", nb.math("ABSOLUTE", nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", p[0], 70.0)), 0.5)), 0.006)
    ly = nb.math("LESS_THAN", nb.math("ABSOLUTE", nb.math("SUBTRACT", nb.math("FRACT", nb.math("DIVIDE", p[1], 70.0)), 0.5)), 0.006)
    lines = nb.math("MAXIMUM", lx, ly)
    nb.set(b.inputs["Emission Color"], ML.hex_rgb("#FF7A3A"))
    nb.set(b.inputs["Emission Strength"], nb.math("MULTIPLY", lines, 3.0))
    me.materials.append(m)
    return ob


# ------------------------------------------------------------------ tours

def building_group():
    g = bpy.data.node_groups.get("CP_Building")
    if g:
        return g
    g = bpy.data.node_groups.new("CP_Building", "ShaderNodeTree")
    g.interface.new_socket("Power", in_out="INPUT", socket_type="NodeSocketFloat")
    g.interface.new_socket("Shader", in_out="OUTPUT", socket_type="NodeSocketShader")
    nb = NB(g)
    gi = nb.n("NodeGroupInput"); go = nb.n("NodeGroupOutput")
    G = gp_socket(nb)
    geo = nb.n("ShaderNodeNewGeometry"); oi = nb.n("ShaderNodeObjectInfo")
    p = nb.sep(geo.outputs["Position"]); nrm = nb.sep(geo.outputs["Normal"])
    anx = nb.math("ABSOLUTE", nrm[0]); any_ = nb.math("ABSOLUTE", nrm[1]); anz = nb.math("ABSOLUTE", nrm[2])
    u = nb.math("ADD", nb.math("MULTIPLY", p[0], nb.math("GREATER_THAN", any_, 0.5)), nb.math("MULTIPLY", p[1], nb.math("GREATER_THAN", anx, 0.5)))
    rnd = oi.outputs["Random"]
    wu = nb.math("DIVIDE", u, 3.1); wv = nb.math("DIVIDE", p[2], 3.7)
    fu = nb.math("FRACT", wu); fv = nb.math("FRACT", wv)
    mu = nb.math("MULTIPLY", nb.math("GREATER_THAN", fu, 0.16), nb.math("LESS_THAN", fu, 0.84))
    mv = nb.math("MULTIPLY", nb.math("GREATER_THAN", fv, 0.22), nb.math("LESS_THAN", fv, 0.80))
    facade = nb.math("LESS_THAN", anz, 0.5)
    win = nb.math("MULTIPLY", nb.math("MULTIPLY", mu, mv), facade)
    cx = nb.n("ShaderNodeCombineXYZ"); nb.set(cx.inputs[0], nb.math("FLOOR", wu)); nb.set(cx.inputs[1], nb.math("FLOOR", wv)); nb.set(cx.inputs[2], nb.math("MULTIPLY", rnd, 173.0))
    wn = nb.n("ShaderNodeTexWhiteNoise", noise_dimensions="3D"); nb.link(cx.outputs[0], wn.inputs["Vector"])
    ratio = nb.math("MULTIPLY_ADD", rnd, 0.35, 0.18)
    lit = nb.math("LESS_THAN", wn.outputs["Value"], ratio)
    wcol = nb.ramp(nb.sep(wn.outputs["Color"])[1], [(0.0, ML.hex_rgb("#FFD2A8")), (0.45, ML.hex_rgb("#FFC0D8")), (0.62, ML.hex_rgb("#FF4FA8")),
                                                    (0.78, ML.hex_rgb("#C070FF")), (0.93, ML.hex_rgb("#45E0FF"))], "CONSTANT")
    wstr = nb.math("MULTIPLY", nb.math("MULTIPLY", win, lit), 2.6)
    # bandeaux horizontaux
    fb = nb.math("FRACT", nb.math("DIVIDE", p[2], 29.6))
    band = nb.math("MULTIPLY", nb.math("LESS_THAN", fb, 0.035), nb.math("GREATER_THAN", rnd, 0.45))
    band = nb.math("MULTIPLY", band, facade)
    bcol = nb.ramp(nb.math("FRACT", nb.math("MULTIPLY", rnd, 7.0)), [(0.0, ML.hex_rgb("#FF1F8E")), (0.5, ML.hex_rgb("#FF6FB5")), (0.8, ML.hex_rgb("#22E3FF"))], "CONSTANT")
    em = nb.mix(1.0, nb.mix(wstr, (0, 0, 0, 1), wcol, "MIX"), nb.mix(nb.math("MULTIPLY", band, 7.0), (0, 0, 0, 1), bcol), "ADD")
    pw = nb.math("MULTIPLY", gi.outputs["Power"], G["CityFlicker"])
    em = nb.mix(pw, (0, 0, 0, 1), em)
    # vague d'énergie
    dist = nb.vmath("DISTANCE", geo.outputs["Position"], tuple(HEART))
    dd = nb.math("ABSOLUTE", nb.math("SUBTRACT", dist, G["WaveR"]))
    wave = nb.math("SUBTRACT", 1.0, nb.math("DIVIDE", dd, G["WaveW"]), clamp=True)
    wave = nb.math("POWER", wave, 2.0)
    em = nb.mix(nb.math("MULTIPLY", wave, 1.0), em, (6.0, 0.35, 2.4, 1.0), "ADD")
    bsdf = nb.n("ShaderNodeBsdfPrincipled", {"Base Color": ML.hex_rgb("#0B0A13"), "Metallic": 0.55, "Roughness": 0.28,
                                             "Emission Strength": 1.0})
    nb.set(bsdf.inputs["Emission Color"], em)
    nb.link(bsdf.outputs[0], go.inputs[0])
    return g


def district_materials():
    mats = []
    for i in range(9):
        name = f"BLD_District_{i}"
        m = bpy.data.materials.get(name)
        if not m:
            m = bpy.data.materials.new(name); m.use_nodes = True
            nt = m.node_tree; nt.nodes.clear(); nb = NB(nt)
            out = nb.n("ShaderNodeOutputMaterial")
            pw = nb.value("Power", 1.0)
            gn = nb.n("ShaderNodeGroup"); gn.node_tree = building_group()
            nb.link(pw.outputs[0], gn.inputs["Power"]); nb.link(gn.outputs[0], out.inputs[0])
        mats.append(m)
    return mats


def key_power(mat, frame, v, interp="BEZIER"):
    s = mat.node_tree.nodes["Power"].outputs[0]
    s.default_value = v
    s.keyframe_insert("default_value", frame=frame)
    for fc in mat.node_tree.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            if abs(kp.co[0] - frame) < 0.01:
                kp.interpolation = interp


def unit_box():
    me = bpy.data.meshes.get("BLD_unit")
    if me:
        return me
    me = bpy.data.meshes.new("BLD_unit")
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.z += 0.5
    bm.to_mesh(me); bm.free()
    me.materials.append(None)
    return me


def box_obj(name, c, loc, scale, mat):
    ob = bpy.data.objects.new(name, unit_box())
    c.objects.link(ob)
    ob.location = loc; ob.scale = scale
    ob.material_slots[0].link = "OBJECT"
    ob.material_slots[0].material = mat
    return ob


def build_buildings(c, seed=11):
    rnd = random.Random(seed)
    mats = district_materials()
    beacon = ML.emission("BLD_beacon", "#FF2A3A", 25.0)
    antenna_m = ML.principled("BLD_metal", "#16141C", rough=0.3, metal=0.8)
    out = []

    def place(x, y, cell):
        dist_p = (Vector((x, y)) - PASSERELLE.xy).length
        if abs(x) < 48 and -60 < y < 2150:          # boulevard nord (perspective vers le Cœur)
            return
        if (Vector((x, y)) - HEART.xy).length < 260:
            return
        if abs(x) < 70 and -150 < y < -90:           # emprise de la passerelle et de ses tours
            return
        fw = rnd.uniform(0.42, 0.72) * cell; fd = rnd.uniform(0.42, 0.72) * cell
        if -100 < y < 420 and abs(x) < 520:
            h = rnd.uniform(14, 58) * (1.0 if abs(x) > 70 else 0.7)       # quartier résidentiel bas
        elif y <= -100:
            h = rnd.uniform(60, 230)
        else:
            k = min(1.0, (y - 380) / 900)
            h = rnd.uniform(60, 160) + k * rnd.uniform(60, 330)
            h *= 1.0 - 0.45 * min(1.0, abs(x) / 1300)
        d = district_of(x, y)
        m = mats[d]
        x += rnd.uniform(-0.12, 0.12) * cell; y += rnd.uniform(-0.12, 0.12) * cell
        tiers = [(1.0, 0.62 if h > 120 else 1.0)]
        if h > 120:
            tiers += [(0.76, 0.86), (0.5, 1.0)]
        z0 = 0.0
        for i, (s, top) in enumerate(tiers):
            zt = h * top
            ob = box_obj(f"BLD_{len(out):04d}_{i}", c, (x, y, z0), (fw * s, fd * s, zt - z0), m)
            ob["district"] = d
            out.append(ob)
            z0 = zt
        if h > 150 and rnd.random() < 0.55:
            ah = rnd.uniform(20, 60)
            box_obj("ANT", c, (x, y, h), (1.2, 1.2, ah), antenna_m)
            bo = box_obj("BEACON", c, (x, y, h + ah), (2.4, 2.4, 2.4), beacon)
            bo.visible_shadow = False

    for gx in range(-1050, 1051, 70):
        for gy in range(-560, 1260, 70):
            place(gx + 35, gy, 70)
    for gx in range(-1450, 1451, 115):
        for gy in range(1260, 3400, 115):
            place(gx, gy, 115)
    # tours encadrant la passerelle
    PT = []
    for sx, h in ((-1, 168), (1, 132)):
        ob = box_obj(f"TOWER_Passerelle_{'O' if sx < 0 else 'E'}", c, (sx * 36, PASSERELLE.y, 0), (26, 26, h), mats[1])
        ob["district"] = 1
        PT.append(ob)
    return out, PT


# ------------------------------------------------------------------ Cœur Rose & relais

def heart_power_mat(name, color, k, halo=False):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); nb = NB(nt)
    out = nb.n("ShaderNodeOutputMaterial")
    G = gp_socket(nb)
    loc = nb.value("Local", 1.0)
    s = nb.math("MULTIPLY", nb.math("MULTIPLY", G["HeartPower"], loc), k)
    if halo:
        lw = nb.n("ShaderNodeLayerWeight", {"Blend": 0.5})
        f = nb.math("POWER", nb.math("SUBTRACT", 1.0, lw.outputs["Facing"]), 3.0)
        e = nb.n("ShaderNodeEmission", {"Color": ML.hex_rgb(color), "Strength": nb.math("MULTIPLY", s, f)})
        t = nb.n("ShaderNodeBsdfTransparent")
        a = nb.n("ShaderNodeAddShader"); nb.link(e.outputs[0], a.inputs[0]); nb.link(t.outputs[0], a.inputs[1])
        nb.link(a.outputs[0], out.inputs[0])
    else:
        e = nb.n("ShaderNodeEmission", {"Color": ML.hex_rgb(color), "Strength": s})
        nb.link(e.outputs[0], out.inputs[0])
    return m


def tapered(name, c, r0, r1, h, sides, mat, loc):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r0, radius2=r1, depth=h)
    for v in bm.verts:
        v.co.z += h / 2
    bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me), c); ob.location = loc
    me.materials.append(mat)
    return ob


def sphere(name, c, r, mat, loc, seg=32):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=r); bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me), c); ob.location = loc
    me.materials.append(mat)
    return ob


def torus(name, c, R, r, mat, loc):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    seg, sseg = 96, 8
    verts = []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        ring = []
        for j in range(sseg):
            b = 2 * math.pi * j / sseg
            ring.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        verts.append(ring)
    for i in range(seg):
        for j in range(sseg):
            bm.faces.new((verts[i][j], verts[(i + 1) % seg][j], verts[(i + 1) % seg][(j + 1) % sseg], verts[i][(j + 1) % sseg]))
    bm.to_mesh(me); bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = link(bpy.data.objects.new(name, me), c); ob.location = loc
    me.materials.append(mat)
    return ob


def spin(ob, axis, period_frames, phase=0.0):
    ob.rotation_euler[axis] = phase
    ob.keyframe_insert("rotation_euler", index=axis, frame=1)
    ob.rotation_euler[axis] = phase + 2 * math.pi
    ob.keyframe_insert("rotation_euler", index=axis, frame=1 + period_frames)
    fc = ob.animation_data.action.fcurves.find("rotation_euler", index=axis)
    for kp in fc.keyframe_points:
        kp.interpolation = "LINEAR"
    fc.modifiers.new("CYCLES")


def build_heart(c):
    metal = ML.principled("HEART_metal", "#120E18", rough=0.25, metal=0.85)
    core_h = 700
    tapered("HEART_Spire", c, 75, 16, 660, 8, metal, HEART)
    ringm = heart_power_mat("HEART_rings_glow", "#FF4FA8", 8.0)
    for i, z in enumerate(range(60, 640, 45)):
        r = 75 - (75 - 16) * z / 660 + 1.5
        tapered(f"HEART_Band{i}", c, r, r - 0.5, 2.5, 8, ringm, HEART + Vector((0, 0, z)))
    core = sphere("HEART_Core", c, 62, heart_power_mat("HEART_core", "#FF3FA0", 55.0), HEART + Vector((0, 0, core_h)), 48)
    sphere("HEART_Halo", c, 170, heart_power_mat("HEART_halo", "#FF5FB0", 3.0, halo=True), HEART + Vector((0, 0, core_h)), 48).visible_shadow = False
    rm = heart_power_mat("HEART_ring", "#FF9AD5", 9.0)
    for i, (R, ax, per) in enumerate([(115, 0, 300), (150, 1, 420), (190, 0, 560)]):
        t = torus(f"HEART_Ring{i}", c, R, 2.6, rm, HEART + Vector((0, 0, core_h)))
        t.rotation_euler = (math.radians(70 + 20 * i), math.radians(15 * i), 0)
        spin(t, 2, per, i * 1.3)
    beam = tapered("HEART_Beam", c, 9, 9, DOME_R, 16, heart_power_mat("HEART_beam", "#FF6FB8", 18.0), HEART + Vector((0, 0, core_h)))
    beam.visible_shadow = False
    tapered("HEART_BeamHalo", c, 40, 40, DOME_R, 24, heart_power_mat("HEART_beamhalo", "#FF4FA8", 1.2, halo=True), HEART + Vector((0, 0, core_h))).visible_shadow = False
    return core


RELAYS = [(-900, 700), (720, 880), (-520, 1650), (920, 1900), (-1150, 2650), (420, 3050)]


def build_relays(c):
    metal = bpy.data.materials.get("HEART_metal")
    out = {}
    for i, (x, y) in enumerate(RELAYS):
        east = (i == 1)
        base = Vector((x, y, 0))
        h = 230
        cm = heart_power_mat(f"RELAY_core_{i}", "#FF3FA0", 40.0)
        hm = heart_power_mat(f"RELAY_halo_{i}", "#FF5FB0", 2.2, halo=True)
        if east:
            # deux tronçons : la base reste, le sommet s'effondre (pivot en bas du sommet)
            low = tapered(f"RELAY_{i}_Base", c, 26, 15, 160, 6, metal, base)
            top = bpy.data.objects.new(f"RELAY_{i}_TopPivot", None); link(top, c)
            top.location = base + Vector((0, 0, 160))
            t1 = tapered(f"RELAY_{i}_Top", c, 15, 6, 70, 6, metal, (0, 0, 0)); t1.parent = top
            core = sphere(f"RELAY_{i}_Core", c, 17, cm, (0, 0, 86), 24); core.parent = top
            halo = sphere(f"RELAY_{i}_Halo", c, 48, hm, (0, 0, 86), 24); halo.parent = top; halo.visible_shadow = False
            out["east_top"] = top
        else:
            tapered(f"RELAY_{i}", c, 26, 6, h, 6, metal, base)
            sphere(f"RELAY_{i}_Core", c, 17, cm, base + Vector((0, 0, h + 16)), 24)
            sphere(f"RELAY_{i}_Halo", c, 48, hm, base + Vector((0, 0, h + 16)), 24).visible_shadow = False
        out[i] = (cm, hm)
    return out


def key_local(mat, frame, v, interp="BEZIER"):
    s = mat.node_tree.nodes["Local"].outputs[0]
    s.default_value = v
    s.keyframe_insert("default_value", frame=frame)
    for fc in mat.node_tree.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            if abs(kp.co[0] - frame) < 0.01:
                kp.interpolation = interp


# ------------------------------------------------------------------ routes suspendues & trafic

def traffic_mat(name, color, speed, direction=0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); nb = NB(nt)
    out = nb.n("ShaderNodeOutputMaterial")
    geo = nb.n("ShaderNodeNewGeometry")
    mp = nb.n("ShaderNodeMapping"); nb.link(geo.outputs["Position"], mp.inputs["Vector"])
    # décalage animé linéairement (extrapolation linéaire)
    mp.inputs["Location"].default_value[direction] = 0.0
    mp.inputs["Location"].keyframe_insert("default_value", index=direction, frame=1)
    mp.inputs["Location"].default_value[direction] = speed * 100.0
    mp.inputs["Location"].keyframe_insert("default_value", index=direction, frame=101)
    fc = nt.animation_data.action.fcurves[0]
    for kp in fc.keyframe_points:
        kp.interpolation = "LINEAR"
    fc.extrapolation = "LINEAR"
    p = nb.sep(mp.outputs[0])
    wv = nb.n("ShaderNodeTexWave", {"Scale": 0.02, "Distortion": 0.0}, wave_type="BANDS", bands_direction="X" if direction == 0 else "Y")
    nb.link(mp.outputs[0], wv.inputs["Vector"])
    dash = nb.math("GREATER_THAN", wv.outputs["Fac"], 0.93)
    wn = nb.n("ShaderNodeTexNoise", {"Scale": 0.05}); nb.link(mp.outputs[0], wn.inputs["Vector"])
    dash = nb.math("MULTIPLY", dash, nb.math("GREATER_THAN", wn.outputs["Fac"], 0.45))
    e = nb.n("ShaderNodeEmission", {"Color": ML.hex_rgb(color), "Strength": nb.math("MULTIPLY", dash, 14.0)})
    t = nb.n("ShaderNodeBsdfTransparent")
    mx = nb.n("ShaderNodeMixShader"); nb.set(mx.inputs[0], dash); nb.link(t.outputs[0], mx.inputs[1]); nb.link(e.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs[0])
    return m


def build_highways(c):
    deck = ML.principled("HWY_deck", "#100E16", rough=0.35, metal=0.5)
    pk = ML.emission("HWY_edge_pink", "#FF2F95", 9.0)
    cy = ML.emission("HWY_edge_cyan", "#2FE6FF", 7.0)
    W = 22
    roads = [((-1400, 330), (1400, 330), 46, pk), ((-1400, 980), (1400, 980), 118, cy),
             ((-360, -40), (-360, 2300), 82, pk), ((420, 200), (420, 2600), 150, cy), ((-1400, 1600), (1400, 1600), 190, pk)]
    for i, ((x0, y0), (x1, y1), z, em) in enumerate(roads):
        along_x = (y0 == y1)
        L = abs(x1 - x0) if along_x else abs(y1 - y0)
        cx, cy_ = (x0 + x1) / 2, (y0 + y1) / 2
        sx, sy = (L, W) if along_x else (W, L)
        box_obj(f"HWY_{i}_deck", c, (cx, cy_, z - 2.0), (sx, sy, 2.0), deck)
        for side in (-1, 1):
            off = (0, side * W / 2) if along_x else (side * W / 2, 0)
            box_obj(f"HWY_{i}_edge", c, (cx + off[0], cy_ + off[1], z), (sx if along_x else 0.5, 0.5 if along_x else sy, 0.6), em)
        for lane, (col, spd) in enumerate([("#FFF4E8", 0.35), ("#FF2A3A", -0.3)]):
            me = bpy.data.meshes.new(f"HWY_{i}_traffic{lane}")
            bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5); bm.to_mesh(me); bm.free()
            ob = link(bpy.data.objects.new(f"HWY_{i}_traffic{lane}", me), c)
            loff = (lane - 0.5) * 9
            ob.location = (cx + (0 if along_x else loff), cy_ + (loff if along_x else 0), z + 0.8)
            ob.scale = (sx, 3.0, 1) if along_x else (3.0, sy, 1)
            ob.visible_shadow = False
            me.materials.append(traffic_mat(f"TRAFFIC_{i}_{lane}", col, spd * (1 if along_x else 1), 0 if along_x else 1))
        n = int(L // 90)
        for k in range(n):
            t = (k + 0.5) / n
            px, py = (x0 + (x1 - x0) * t, y0) if along_x else (x0, y0 + (y1 - y0) * t)
            box_obj(f"HWY_{i}_pillar", c, (px, py, 0), (5, 5, z - 2), deck)


def build_vehicles(c, seed=5):
    rnd = random.Random(seed)
    body = ML.principled("VEH_body", "#1A1824", rough=0.18, metal=0.7, coat=1.0)
    head = ML.emission("VEH_head", "#FFF6EC", 40.0)
    tail = ML.emission("VEH_tail", "#FF1E2E", 25.0)
    under = ML.emission("VEH_under", "#FF3FA0", 8.0)
    # gabarit véhicule (objets parentés à un vide)
    lanes = []
    for z in (60, 95, 140, 210, 280):
        for y in (150, 520, 760, 1150, 1450):
            lanes.append(("x", y + rnd.uniform(-40, 40), z + rnd.uniform(-10, 10)))
    for x in (-220, -120, 140, 260, 600, -650):
        for z in (75, 130, 190):
            lanes.append(("y", x + rnd.uniform(-20, 20), z + rnd.uniform(-10, 10)))
    vid = 0
    for (ax, off, z) in lanes:
        sgn = rnd.choice((-1, 1))
        speed = rnd.uniform(26, 48)  # m/s
        L = 2800 if ax == "x" else 3200
        per = int(L / speed * 30)
        for k in range(rnd.randint(1, 3)):
            root = bpy.data.objects.new(f"VEH_{vid:03d}", None); link(root, c)
            s = rnd.uniform(0.9, 1.6)
            parts = [((5.2 * s, 2.3 * s, 1.0 * s), (0, 0, 0), body), ((2.4 * s, 1.9 * s, 0.8 * s), (-0.3 * s, 0, 0.75 * s), body),
                     ((0.15, 0.55 * s, 0.22 * s), (2.62 * s, 0.7 * s, 0.1 * s), head), ((0.15, 0.55 * s, 0.22 * s), (2.62 * s, -0.7 * s, 0.1 * s), head),
                     ((0.15, 2.0 * s, 0.18 * s), (-2.62 * s, 0, 0.15 * s), tail), ((4.4 * s, 1.6 * s, 0.08), (0, 0, -0.55 * s), under)]
            for j, (sz, ct, m) in enumerate(parts):
                o = box_obj(f"VEH_{vid:03d}_{j}", c, (ct[0], ct[1], ct[2] - sz[2] / 2), sz, m)
                o.parent = root
                if m in (head, tail, under):
                    o.visible_shadow = False
            if ax == "x":
                a, b = Vector((-1400 * sgn, off + k * 6, z)), Vector((1400 * sgn, off + k * 6, z))
                root.rotation_euler = (0, 0, 0 if sgn > 0 else math.pi)
            else:
                a, b = Vector((off + k * 6, -200 if sgn > 0 else 3000, z)), Vector((off + k * 6, 3000 if sgn > 0 else -200, z))
                root.rotation_euler = (0, 0, math.pi / 2 if sgn > 0 else -math.pi / 2)
            ph = rnd.randint(0, per)
            root.location = a; root.keyframe_insert("location", frame=1 - ph)
            root.location = b; root.keyframe_insert("location", frame=1 - ph + per)
            for fc in root.animation_data.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = "LINEAR"
                fc.modifiers.new("CYCLES")
            vid += 1
    return vid


# ------------------------------------------------------------------ hologrammes publicitaires

def flip_backface_uv(nb, uv_socket):
    """U miroir sur la face arrière : le texte d'un hologramme se lit à l'endroit des deux côtés."""
    geo = nb.n("ShaderNodeNewGeometry")
    sep = nb.n("ShaderNodeSeparateXYZ"); nb.link(uv_socket, sep.inputs[0])
    u = nb.math("MULTIPLY_ADD", geo.outputs["Backfacing"], nb.math("SUBTRACT", 1.0, nb.math("MULTIPLY", sep.outputs[0], 2.0)), sep.outputs[0])
    comb = nb.n("ShaderNodeCombineXYZ"); nb.set(comb.inputs[0], u); nb.link(sep.outputs[1], comb.inputs[1])
    return comb.outputs[0]


def holo_mat(name, img_file, strength=6.0, color=None, flip_back=False):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
    nt = m.node_tree; nt.nodes.clear(); nb = NB(nt)
    out = nb.n("ShaderNodeOutputMaterial")
    tex = nb.n("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(os.path.join(TEX, img_file), check_existing=True)
    tc = nb.n("ShaderNodeTexCoord")
    nb.link(flip_backface_uv(nb, tc.outputs["UV"]) if flip_back else tc.outputs["UV"], tex.inputs[0])
    alpha = nb.value("Alpha", 1.0)
    fl = nb.value("Flicker", 1.0)
    # lignes de balayage
    sc = nb.n("ShaderNodeTexWave", {"Scale": 60.0}, wave_type="BANDS", bands_direction="Y")
    nb.link(tc.outputs["UV"], sc.inputs["Vector"])
    scan = nb.math("MULTIPLY_ADD", sc.outputs["Fac"], 0.25, 0.8)
    a = nb.math("MULTIPLY", nb.math("MULTIPLY", tex.outputs["Alpha"], alpha), fl)
    ob_pw = nb.n("ShaderNodeAttribute", attribute_type="OBJECT", attribute_name="power")
    a = nb.math("MULTIPLY", a, nb.math("ADD", ob_pw.outputs["Fac"], 0.0))
    e = nb.n("ShaderNodeEmission", {"Color": tex.outputs["Color"], "Strength": nb.math("MULTIPLY", scan, strength)})
    t = nb.n("ShaderNodeBsdfTransparent")
    mx = nb.n("ShaderNodeMixShader"); nb.set(mx.inputs[0], nb.math("MINIMUM", a, 1.0)); nb.link(t.outputs[0], mx.inputs[1]); nb.link(e.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs[0])
    return m


def plane(name, c, w, h, mat, loc, rot):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    vs = [bm.verts.new((-w / 2, 0, -h / 2)), bm.verts.new((w / 2, 0, -h / 2)), bm.verts.new((w / 2, 0, h / 2)), bm.verts.new((-w / 2, 0, h / 2))]
    f = bm.faces.new(vs)
    for lp, uvc in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        lp[uv].uv = uvc
    bm.to_mesh(me); bm.free()
    ob = link(bpy.data.objects.new(name, me), c)
    ob.location = loc; ob.rotation_euler = rot
    me.materials.append(mat)
    ob.visible_shadow = False
    ob["power"] = 1.0
    return ob


def build_ads(c, buildings, seed=21):
    rnd = random.Random(seed)
    ads = [("ad_propagande.png", 0.6), ("ad_neostrata.png", 0.5), ("ad_luma7.png", 0.5),
           ("sign_v_nuit.png", 0.157), ("sign_v_orbite.png", 0.157), ("sign_v_kiro.png", 0.157)]
    mats = [holo_mat(f"AD_{f[:-4]}", f, 5.0) for f, _ in ads]
    placed = []
    cands = [b for b in buildings if b.name.endswith("_0") and b.scale.z > 35 and -60 < b.location.y < 1500 and abs(b.location.x) < 900]
    rnd.shuffle(cands)
    for b in cands[:70]:
        i = rnd.randrange(len(ads))
        f, ratio = ads[i]
        h = min(b.scale.z * 0.45, rnd.uniform(20, 46))
        w = h * ratio
        if w > b.scale.x * 0.9:
            continue
        loc = Vector((b.location.x + rnd.uniform(-0.25, 0.25) * (b.scale.x - w), b.location.y - b.scale.y / 2 - 0.6, b.scale.z * rnd.uniform(0.45, 0.8)))
        ob = plane(f"AD_{len(placed):03d}", c, w, h, mats[i], loc, (0, 0, 0))
        ob["district"] = b["district"]
        placed.append(ob)
    return placed
