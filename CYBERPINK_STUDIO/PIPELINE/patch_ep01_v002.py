"""EP01_MASTER v001 -> v002 : texte des hologrammes de l'appareil LUMEN lisible aussi par l'arrière
(plans 4A, 4E, 5B filmés derrière l'hologramme). Même correction que holo_mat(flip_back=True) dans city.py."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from cyberpink.nodes import NB
from cyberpink.city import flip_backface_uv
SC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "EPISODE_01", "SCENES")
bpy.ops.wm.open_mainfile(filepath=os.path.join(SC, "EP01_MASTER_v001.blend"))
n = 0
for m in bpy.data.materials:
    if not m.name.startswith("HOLO_holo"):
        continue
    nt = m.node_tree; nb = NB(nt)
    tex = next(x for x in nt.nodes if x.type == "TEX_IMAGE")
    src = tex.inputs[0].links[0].from_socket
    nt.links.new(flip_backface_uv(nb, src), tex.inputs[0]); n += 1
print("[patch] matériaux corrigés :", n)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SC, "EP01_MASTER_v002.blend"))
