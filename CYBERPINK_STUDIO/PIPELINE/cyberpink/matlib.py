"""Bibliothèque de matériaux CYBERPINK (Cycles)."""
import bpy


def hex_rgb(h, alpha=1.0):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    # sRGB -> linéaire
    c = [(x / 12.92) if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return (*c, alpha)


def _new(name):
    m = bpy.data.materials.get(name)
    if m:
        return m, False
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, True


def principled(name, color, rough=0.5, metal=0.0, emit=None, emit_strength=0.0, coat=0.0, spec=0.5):
    m, new = _new(name)
    if not new:
        return m
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = hex_rgb(color) if isinstance(color, str) else color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Specular IOR Level"].default_value = spec
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = hex_rgb(emit) if isinstance(emit, str) else emit
        b.inputs["Emission Strength"].default_value = emit_strength
    return m


def emission(name, color, strength=5.0):
    m, new = _new(name)
    if not new:
        return m
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs[0].default_value = hex_rgb(color) if isinstance(color, str) else color
    e.inputs[1].default_value = strength
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def emission_strength_socket(m):
    """Renvoie le socket de puissance d'émission (pour l'animer)."""
    for n in m.node_tree.nodes:
        if n.type == "EMISSION":
            return n.inputs[1]
        if n.type == "BSDF_PRINCIPLED":
            return n.inputs["Emission Strength"]
    return None
