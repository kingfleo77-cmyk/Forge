"""Décors rapprochés et accessoires : passerelle Belvédère 9, lumières motivées, appareil Lumen,
hologrammes de l'appareil, gyrophares d'urgence ; réglages de rendu et compositing."""
import math, os
import bpy, bmesh
from mathutils import Vector, Matrix
from . import matlib as ML
from .nodes import NB
from .city import PASSERELLE, box_obj, plane, holo_mat, link, TEX

P = PASSERELLE


def local_mat(name, color, k):
    """Émission dont la puissance est la valeur « Local » (animable)."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); nb = NB(nt)
    out = nb.n("ShaderNodeOutputMaterial")
    loc = nb.value("Local", 0.0)
    e = nb.n("ShaderNodeEmission", {"Color": ML.hex_rgb(color), "Strength": nb.math("MULTIPLY", loc, k)})
    nb.link(e.outputs[0], out.inputs[0])
    return m


def glass_mat():
    m = bpy.data.materials.get("PSR_glass")
    if m:
        return m
    m = bpy.data.materials.new("PSR_glass"); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear(); nb = NB(nt)
    out = nb.n("ShaderNodeOutputMaterial")
    g = nb.n("ShaderNodeBsdfGlossy", {"Roughness": 0.04, "Color": (0.9, 0.85, 1.0, 1)})
    t = nb.n("ShaderNodeBsdfTransparent", {"Color": (0.85, 0.8, 0.95, 1)})
    lw = nb.n("ShaderNodeLayerWeight", {"Blend": 0.2})
    mx = nb.n("ShaderNodeMixShader"); nb.set(mx.inputs[0], nb.math("MULTIPLY_ADD", lw.outputs["Fresnel"], 0.6, 0.06))
    nb.link(t.outputs[0], mx.inputs[1]); nb.link(g.outputs[0], mx.inputs[2])
    nb.link(mx.outputs[0], out.inputs[0])
    return m


def floor_mat():
    m = bpy.data.materials.get("PSR_floor")
    if m:
        return m
    m = bpy.data.materials.new("PSR_floor"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; nb = NB(nt)
    b.inputs["Base Color"].default_value = ML.hex_rgb("#17141F")
    b.inputs["Metallic"].default_value = 0.6
    geo = nb.n("ShaderNodeNewGeometry")
    nz = nb.n("ShaderNodeTexNoise", {"Scale": 0.6, "Detail": 6.0}); nb.link(geo.outputs["Position"], nz.inputs["Vector"])
    nb.link(nb.ramp(nz.outputs["Fac"], [(0.42, (0.03, 0.03, 0.03, 1)), (0.58, (0.32, 0.32, 0.32, 1))]), b.inputs["Roughness"])
    # plaques métalliques
    br = nb.n("ShaderNodeTexBrick", {"Scale": 0.5, "Mortar Size": 0.012})
    nb.link(geo.outputs["Position"], br.inputs["Vector"])
    bump = nb.n("ShaderNodeBump", {"Strength": 0.25}); nb.link(br.outputs["Fac"], bump.inputs["Height"])
    nb.link(bump.outputs[0], b.inputs["Normal"])
    return m


def build_passerelle(c):
    metal = ML.principled("PSR_metal", "#1C1924", rough=0.3, metal=0.85)
    pink = ML.emission("PSR_led_pink", "#FF2F95", 6.0)
    cyan = ML.emission("PSR_led_cyan", "#2FE6FF", 5.0)
    glass = glass_mat()
    L = 46
    box_obj("PSR_Deck", c, (0, P.y, P.z - 0.6), (L, 6, 0.6), floor_mat())
    box_obj("PSR_Under", c, (0, P.y, P.z - 1.6), (L, 4.5, 1.0), metal)
    for side, y, led in ((1, P.y + 2.9, pink), (-1, P.y - 2.9, cyan)):
        box_obj(f"PSR_Rail{side}", c, (0, y, P.z + 1.02), (L, 0.14, 0.08), metal)
        box_obj(f"PSR_RailLED{side}", c, (0, y - side * 0.05, P.z + 0.97), (L, 0.04, 0.03), led).visible_shadow = False
        box_obj(f"PSR_Glass{side}", c, (0, y, P.z + 0.1), (L, 0.03, 0.88), glass).visible_shadow = False
        box_obj(f"PSR_Kick{side}", c, (0, y, P.z), (L, 0.1, 0.1), led).visible_shadow = False
        n = 19  # pas de poteau au centre (x=0) : poteaux à ±1,21 m
        for k in range(n + 1):
            box_obj(f"PSR_Post{side}_{k}", c, (-L / 2 + k * L / n, y, P.z), (0.09, 0.09, 1.05), metal)
    # gyrophares d'urgence (éteints jusqu'à 34,8 s)
    em = local_mat("PSR_emergency", "#FF1A1A", 60.0)
    beacons = []
    for x in (-22.9, 22.9):
        for y in (P.y + 2.2, P.y - 2.2):
            b = box_obj("PSR_Beacon", c, (x, y, P.z + 2.8), (0.5, 0.5, 0.4), em)
            b.visible_shadow = False
            beacons.append(b)
    # enseigne ROSEWAY (contre-jour cyan motivé)
    sm = holo_mat("SIGN_roseway", "sign_roseway.png", 7.0)
    plane("SIGN_Roseway", c, 9, 2.25, sm, (22.95, P.y + 1.5, P.z + 4.2), (0, 0, -math.pi / 2))
    return em


def area(name, c, loc, target, color, power, size, shape="RECTANGLE", size_y=None):
    L = bpy.data.lights.new(name, "AREA")
    L.color = ML.hex_rgb(color)[:3]; L.energy = power; L.shape = shape; L.size = size
    if size_y:
        L.size_y = size_y
    o = link(bpy.data.objects.new(name, L), c)
    o.location = loc
    d = Vector(target) - Vector(loc)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    return o


def point(name, c, loc, color, power, radius=0.1):
    L = bpy.data.lights.new(name, "POINT")
    L.color = ML.hex_rgb(color)[:3]; L.energy = power; L.shadow_soft_size = radius
    o = link(bpy.data.objects.new(name, L), c)
    o.location = loc
    return o


def build_char_lights(c):
    tgt = (0, P.y + 1.8, P.z + 1.6)
    lights = {
        "key": area("LGT_Key_VilleRose", c, (3.5, P.y + 8.0, P.z - 0.5), tgt, "#FFB8DA", 380, 6.0),
        "rim": area("LGT_Rim_Cyan", c, (14, P.y - 3.0, P.z + 4.5), tgt, "#3FE6FF", 650, 3.0),
        "fill": area("LGT_Fill_Violet", c, (-6, P.y - 9.0, P.z + 4.0), tgt, "#9A5CFF", 260, 6.0),
        "front": area("LGT_Face_Douce", c, (-2.5, P.y + 5.0, P.z + 3.0), tgt, "#F2D8FF", 120, 4.0),
        "red1": point("LGT_Urgence_O", c, (-21.5, P.y, P.z + 2.6), "#FF2020", 0, 0.3),
        "red2": point("LGT_Urgence_E", c, (21.5, P.y, P.z + 2.6), "#FF2020", 0, 0.3),
        "redface": area("LGT_Urgence_Visage", c, (-3.5, P.y + 4.0, P.z + 2.4), tgt, "#FF2424", 0, 1.5),
    }
    return lights


# ------------------------------------------------------------------ appareil Lumen + hologrammes

HOLO_STATES = ["holo_01_alerte", "holo_02_transmission", "holo_03_carte",
               "holo_04_eden_1", "holo_04_eden_2", "holo_04_eden_3", "holo_04_eden_4"] + \
              [f"holo_05_depart_{t:05d}" for t in range(21600, 21591, -1)]


def build_device(c, naya_arm):
    body = ML.principled("LUMEN_body", "#0E0D13", rough=0.25, metal=0.6, coat=1.0)
    edge = ML.emission("LUMEN_edge", "#38E8FF", 8.0)
    scr = local_mat("LUMEN_screen", "#7FF0FF", 4.0)
    pb = naya_arm.pose.bones["hand.L"]
    bpy.context.view_layer.update()
    hm = naya_arm.matrix_world @ pb.matrix
    # dans la paume, écran tourné vers l'avant au repos (vers le haut une fois l'avant-bras horizontal)
    center_local = Vector((0, 0.20, 0.0))   # le long de l'os (Y = vers le bas au repos)
    root = bpy.data.objects.new("LUMEN", None); link(root, c)
    root.matrix_world = hm @ Matrix.Translation(center_local)
    parts = [((0.10, 0.025, 0.17), (0, -0.085, 0), body), ((0.106, 0.012, 0.176), (0, -0.074, 0), edge), ((0.084, 0.004, 0.14), (0, -0.099, 0), scr)]
    for i, (sz, off, m) in enumerate(parts):
        o = box_obj(f"LUMEN_{i}", c, (0, 0, 0), sz, m)
        o.parent = root
        o.location = (off[0], off[1], off[2] - sz[2] / 2)
        o.visible_shadow = (m == body)
    bpy.context.view_layer.update()
    mw = root.matrix_world.copy()
    root.parent = naya_arm; root.parent_type = "BONE"; root.parent_bone = "hand.L"
    tail_m = naya_arm.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.length, 0))
    root.matrix_parent_inverse = tail_m.inverted()
    root.matrix_world = mw
    return root, scr


def build_holograms(c, device_root):
    anchor = bpy.data.objects.new("HOLO_Anchor", None); link(anchor, c)
    cl = anchor.constraints.new("COPY_LOCATION"); cl.target = device_root; cl.use_offset = True
    anchor.location = (0.0, 0.10, 0.30)
    planes = {}
    for s in HOLO_STATES:
        m = holo_mat("HOLO_" + s, s + ".png", 4.5, flip_back=True)
        m.node_tree.nodes["Alpha"].outputs[0].default_value = 0.0
        p = plane("HOLO_" + s, c, 0.32, 0.40, m, (0, 0.004 * len(planes), 0), (math.radians(-12), 0, 0))
        p.parent = anchor
        planes[s] = m
    hl = point("LGT_Hologramme", c, (0, 0, 0), "#FF3040", 0, 0.12)
    hl.parent = anchor; hl.location = (0, -0.12, -0.02)
    return anchor, planes, hl


def key_alpha(mat, frame, v, interp="LINEAR"):
    s = mat.node_tree.nodes["Alpha"].outputs[0]
    s.default_value = v
    s.keyframe_insert("default_value", frame=frame)
    for fc in mat.node_tree.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            if abs(kp.co[0] - frame) < 0.01:
                kp.interpolation = interp


def key_local(mat, frame, v, interp="LINEAR"):
    s = mat.node_tree.nodes["Local"].outputs[0]
    s.default_value = v
    s.keyframe_insert("default_value", frame=frame)
    for fc in mat.node_tree.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            if abs(kp.co[0] - frame) < 0.01:
                kp.interpolation = interp


def key_light(ob, frame, energy=None, color=None, interp="LINEAR"):
    L = ob.data
    if energy is not None:
        L.energy = energy; L.keyframe_insert("energy", frame=frame)
    if color is not None:
        L.color = ML.hex_rgb(color)[:3]; L.keyframe_insert("color", frame=frame)
    if L.animation_data and L.animation_data.action:
        for fc in L.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - frame) < 0.01:
                    kp.interpolation = interp


# ------------------------------------------------------------------ rendu & compositing

def render_setup(scene, res=100, samples=20):
    s = scene
    s.render.engine = "CYCLES"
    c = s.cycles
    c.device = "CPU"
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.06
    c.use_denoising = True
    try:
        c.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    c.max_bounces = 3; c.diffuse_bounces = 1; c.glossy_bounces = 1; c.transmission_bounces = 1
    c.denoising_prefilter = "FAST"
    for m in bpy.data.materials:   # l'éclairage des personnages vient de lumières dédiées
        m.cycles.emission_sampling = "NONE"
    c.transparent_max_bounces = 32; c.volume_bounces = 0
    c.caustics_reflective = False; c.caustics_refractive = False
    c.sample_clamp_indirect = 4.0
    c.blur_glossy = 1.0
    s.render.use_persistent_data = True
    s.render.use_motion_blur = True
    s.render.motion_blur_shutter = 0.45
    s.render.resolution_x = 1080; s.render.resolution_y = 1920
    s.render.resolution_percentage = res
    s.render.fps = 30
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.image_settings.compression = 30
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Punchy"
    s.view_settings.exposure = 0.0
    vl = s.view_layers[0]
    vl.use_pass_mist = True
    vl.use_pass_object_index = True
    w = s.world
    w.mist_settings.start = 25
    w.mist_settings.depth = 2600
    w.mist_settings.falloff = "LINEAR"
    build_compositor(s)
    # Le compositeur de ce build CPU coûte ~6 s/image : brume dans les shaders, bloom en post-production.
    s.render.use_compositing = False
    for m in bpy.data.materials:
        add_fog(m)


def build_compositor(s):
    s.use_nodes = True
    nt = s.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    idm = nt.nodes.new("CompositorNodeIDMask"); idm.index = 1; idm.use_antialiasing = True
    nt.links.new(rl.outputs["IndexOB"], idm.inputs[0])
    inv = nt.nodes.new("CompositorNodeMath"); inv.operation = "SUBTRACT"; inv.inputs[0].default_value = 1.0
    nt.links.new(idm.outputs[0], inv.inputs[1])
    fogd = nt.nodes.new("CompositorNodeValue"); fogd.name = fogd.label = "FogDensity"; fogd.outputs[0].default_value = 0.78
    mul = nt.nodes.new("CompositorNodeMath"); mul.operation = "MULTIPLY"
    nt.links.new(rl.outputs["Mist"], mul.inputs[0]); nt.links.new(inv.outputs[0], mul.inputs[1])
    mul2 = nt.nodes.new("CompositorNodeMath"); mul2.operation = "MULTIPLY"; mul2.use_clamp = True
    nt.links.new(mul.outputs[0], mul2.inputs[0]); nt.links.new(fogd.outputs[0], mul2.inputs[1])
    fogc = nt.nodes.new("CompositorNodeRGB"); fogc.name = fogc.label = "FogColor"
    fogc.outputs[0].default_value = (0.42, 0.09, 0.36, 1)
    mix = nt.nodes.new("CompositorNodeMixRGB")
    nt.links.new(mul2.outputs[0], mix.inputs[0]); nt.links.new(rl.outputs["Image"], mix.inputs[1]); nt.links.new(fogc.outputs[0], mix.inputs[2])
    gl = nt.nodes.new("CompositorNodeGlare"); gl.name = "Bloom"
    gl.glare_type = "FOG_GLOW"; gl.quality = "LOW"; gl.threshold = 1.2; gl.size = 8; gl.mix = -0.55
    nt.links.new(mix.outputs[0], gl.inputs[0])
    ld = nt.nodes.new("CompositorNodeLensdist"); ld.inputs["Dispersion"].default_value = 0.012
    nt.links.new(gl.outputs[0], ld.inputs[0])
    comp = nt.nodes.new("CompositorNodeComposite")
    nt.links.new(ld.outputs[0], comp.inputs[0])


# ------------------------------------------------------------------ brume atmosphérique (dans les shaders)
FOG_SKIP = ("SKY_", "LEO_", "NAYA_", "KAEL_", "FACE_", "LUMEN_", "HOLO_", "PSR_", "LGT_")
FOG_TRANSPARENT = ("AD_", "SIGN_", "TRAFFIC_", "HEART_halo", "HEART_beamhalo", "RELAY_halo")


def add_fog(m, color=(0.42, 0.09, 0.36), dist=1500.0, density=0.8):
    """Brume exponentielle selon la distance caméra : mélange vers une émission rose-violet
    (ou vers la transparence pour les surfaces déjà transparentes)."""
    if not m.use_nodes or m.name.startswith(FOG_SKIP) or m.get("fog"):
        return
    nt = m.node_tree
    outs = [n for n in nt.nodes if n.type == "OUTPUT_MATERIAL"]
    if not outs or not outs[0].inputs["Surface"].links:
        return
    out = outs[0]
    src = out.inputs["Surface"].links[0].from_socket
    cd = nt.nodes.new("ShaderNodeCameraData")
    k = nt.nodes.new("ShaderNodeMath"); k.operation = "DIVIDE"; k.inputs[1].default_value = -dist
    nt.links.new(cd.outputs["View Distance"], k.inputs[0])
    e = nt.nodes.new("ShaderNodeMath"); e.operation = "EXPONENT"; nt.links.new(k.outputs[0], e.inputs[0])
    f = nt.nodes.new("ShaderNodeMath"); f.operation = "MULTIPLY_ADD"; f.use_clamp = True
    nt.links.new(e.outputs[0], f.inputs[0]); f.inputs[1].default_value = -density; f.inputs[2].default_value = density
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(f.outputs[0], mx.inputs[0]); nt.links.new(src, mx.inputs[1])
    if m.name.startswith(FOG_TRANSPARENT):
        fs = nt.nodes.new("ShaderNodeBsdfTransparent")
    else:
        fs = nt.nodes.new("ShaderNodeEmission"); fs.inputs[0].default_value = (*color, 1.0); fs.inputs[1].default_value = 1.0
    nt.links.new(fs.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])
    m["fog"] = True
