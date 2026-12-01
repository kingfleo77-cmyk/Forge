"""CYBERPINK — Épisode 1 « Le dernier coucher de soleil » : mise en scène complète.

Construit l'environnement + personnages, anime personnages / hologrammes / ville / ciel / caméras
selon EPISODE_01/EDITS/decoupage_ep01.md, crée 6 scènes Blender (une par séquence) et sauvegarde :
  EPISODE_01/SCENES/EP01_MASTER_v001.blend        (toutes les scènes)
  EPISODE_01/SCENES/EP01_SC0X_<titre>.blend        (une scène par fichier)
Usage : /tmp/bpyenv/venv/bin/python build_episode01.py
"""
import json, math, os, random, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from cyberpink import assemble, anim as A, city as C, props as PR, matlib as ML

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EP = os.path.join(ROOT, "EPISODE_01")
TL = json.load(open(os.path.join(EP, "EDITS", "timeline_ep01.json"), encoding="utf-8"))
FPS = 30


def F(t):
    return int(round(t * FPS)) + 1


bpy.ops.wm.read_factory_settings(use_empty=True)
master = bpy.context.scene
master.name = "EP01_MASTER"
O = assemble.build_all()
arms = O["arms"]; LEO, NAYA, KAEL = arms["LEO"], arms["NAYA"], arms["KAEL"]
H = O["holos"]; HL = O["holo_light"]; L = O["lights"]
END = TL["scenes"][-1]["frame_end"]
master.frame_start, master.frame_end = 1, END

# =====================================================================  MONDE : énergie, ciel, ville
G = C.key_global
G("HeartPower", 1, 1.0); G("CrackAmount", 1, 0.0); G("Collapse", 1, 0.0); G("CityFlicker", 1, 1.0)
G("WaveR", 1, -300.0); G("WaveW", 1, 170.0)
# SC01 : premières fissures (13,8) puis la lumière « commence à mourir » (16,2)
G("CrackAmount", F(13.7), 0.0); G("CrackAmount", F(14.3), 0.36); G("CrackAmount", F(16.1), 0.40); G("CrackAmount", F(16.6), 0.55)
for t, v in [(13.75, 1.0), (13.8, 0.55), (13.9, 1.0), (14.05, 0.7), (14.2, 1.0), (16.2, 1.0), (16.25, 0.5), (16.35, 0.95), (16.5, 0.6), (16.7, 1.0)]:
    G("CityFlicker", F(t), v, "CONSTANT")
G("HeartPower", F(13.7), 1.0); G("HeartPower", F(14.3), 0.85); G("HeartPower", F(16.2), 0.85); G("HeartPower", F(17.2), 0.72)
# SC03 : secousse (32,9), quartiers éteints, relais Est
G("HeartPower", F(32.8), 0.72); G("HeartPower", F(33.2), 0.42); G("HeartPower", F(36.0), 0.38)
G("CrackAmount", F(32.8), 0.55); G("CrackAmount", F(33.4), 0.72)
for t, v in [(32.9, 0.35), (33.0, 1.0), (33.1, 0.5), (33.25, 0.9), (33.6, 1.0)]:
    G("CityFlicker", F(t), v, "CONSTANT")
mats = C.district_materials()
for d, t in zip(C.DISTRICTS_OFF, (33.3, 33.9, 34.6)):
    m = mats[d]
    C.key_power(m, 1, 1.0); C.key_power(m, F(t) - 1, 1.0)
    for dt, v in [(0.0, 0.25), (0.07, 0.9), (0.13, 0.1), (0.2, 0.5), (0.27, 0.0)]:
        C.key_power(m, F(t + dt), v, "CONSTANT")
# SC06 : effondrement du ciel (77,5) et vague de lumière rose (79,0–82,0)
G("CrackAmount", F(77.3), 0.72); G("CrackAmount", F(78.5), 0.88); G("CrackAmount", F(82.0), 1.0)
G("Collapse", F(77.4), 0.0); G("Collapse", F(80.0), 0.16); G("Collapse", F(84.0), 0.33); G("Collapse", F(92.5), 0.42)
G("WaveR", F(78.6), -300.0, "LINEAR"); G("WaveR", F(82.0), 3700.0, "LINEAR")
G("WaveW", F(78.6), 170.0); G("WaveW", F(82.0), 320.0)
G("HeartPower", F(78.4), 0.38); G("HeartPower", F(78.9), 1.4); G("HeartPower", F(80.5), 0.25); G("HeartPower", F(83.0), 0.18)
G("CityFlicker", F(80.9), 1.0); G("CityFlicker", F(81.1), 1.6); G("CityFlicker", F(81.6), 0.75); G("CityFlicker", F(83.0), 0.8)
# pulsation lente du Cœur
fc = C.global_params().animation_data.action.fcurves.find('nodes["HeartPower"].outputs[0].default_value')
mod = fc.modifiers.new("FNGENERATOR"); mod.function_type = "SIN"; mod.amplitude = 0.07; mod.phase_multiplier = 2 * math.pi / 60; mod.use_additive = True

# Relais Est : s'éteint (35,2) puis son sommet s'effondre (35,6–37,5)
cm, hm = O["relays"][1]
for m in (cm, hm):
    C.key_local(m, 1, 1.0); C.key_local(m, F(35.0), 1.0)
    for dt, v in [(0.1, 0.3), (0.2, 1.2), (0.3, 0.1), (0.45, 0.6), (0.6, 0.0)]:
        C.key_local(m, F(35.0 + dt), v, "CONSTANT")
top = O["relays"]["east_top"]
top.keyframe_insert("rotation_euler", frame=F(35.6)); top.keyframe_insert("location", frame=F(35.6))
top.rotation_euler = (math.radians(14), math.radians(-38), 0); top.location = top.location + Vector((-25, 10, -95))
top.keyframe_insert("rotation_euler", frame=F(37.5)); top.keyframe_insert("location", frame=F(37.5))
for fc in top.animation_data.action.fcurves:
    for kp in fc.keyframe_points:
        kp.interpolation = "QUAD"; kp.easing = "EASE_IN"

# une tour derrière le trio (vue de face) s'assombrit à 29,5 s
single = mats[0].copy(); single.name = "BLD_Single_Tour29s"
cand = [b for b in O["buildings"] if b.name.endswith("_0") and abs(b.location.x) < 30 and -420 < b.location.y < -160]
tw = max(cand, key=lambda b: b.scale.z)
for b in O["buildings"]:
    if abs(b.location.x - tw.location.x) < 0.01 and abs(b.location.y - tw.location.y) < 0.01:
        b.material_slots[0].material = single
print("[info] tour qui s'assombrit :", tw.name, tuple(round(v) for v in tw.location), round(tw.scale.z))
C.key_power(single, 1, 1.0); C.key_power(single, F(29.4), 1.0)
for dt, v in [(0.05, 0.3), (0.12, 0.8), (0.2, 0.15), (0.35, 0.4), (0.6, 0.0)]:
    C.key_power(single, F(29.5 + dt), v, "CONSTANT")

# grand hologramme de propagande (plan 1B) — grésille à 11,8 s
prop = C.plane("AD_Propagande_Geante", bpy.data.collections["ENV_Hologrammes"], 44, 73, C.holo_mat("AD_ad_propagande", "ad_propagande.png"), (-32, 905, 132), (0, 0, 0))
prop.keyframe_insert('["power"]', frame=1)
for t, v in [(11.8, 0.2), (11.85, 1.0), (11.95, 0.0), (12.05, 0.8), (12.2, 0.1), (12.3, 1.0), (12.6, 0.6)]:
    prop["power"] = v; prop.keyframe_insert('["power"]', frame=F(t))
# enseignes qui s'éteignent (16,4–17,0) : celles proches de l'axe du plan 1C
ads = sorted(O["ads"], key=lambda a: (a.location - Vector((-60, 300, 60))).length)[:6]
for i, a in enumerate(ads):
    t0 = 16.4 + 0.1 * i
    a.keyframe_insert('["power"]', frame=1)
    for dt, v in [(0.0, 1.0), (0.05, 0.1), (0.1, 0.8), (0.18, 0.0)]:
        a["power"] = v; a.keyframe_insert('["power"]', frame=F(t0 + dt))
# enseignes des quartiers éteints
for a in O["ads"]:
    if a.get("district") in C.DISTRICTS_OFF and a not in ads:
        t = {3: 33.3, 5: 33.9, 7: 34.6}[a["district"]]
        a.keyframe_insert('["power"]', frame=F(t) - 1)
        a["power"] = 0.0; a.keyframe_insert('["power"]', frame=F(t + 0.15))

# Gyrophares d'urgence de la passerelle (34,8 s) — pulsation 1 Hz
def pulse_local(mat, f0, period=30, hi=1.0):
    for k, v in [(0, 0.0), (3, hi), (12, hi * 0.8), (17, 0.0), (period, 0.0)]:
        PR.key_local(mat, f0 + k, v)
    fcs = mat.node_tree.animation_data.action.fcurves
    for fc in fcs:
        mm = fc.modifiers.new("CYCLES"); mm.mode_before = "NONE"


def pulse_light(ob, f0, energy, period=30):
    for k, v in [(0, 0.0), (3, energy), (12, energy * 0.8), (17, 0.0), (period, 0.0)]:
        PR.key_light(ob, f0 + k, energy=v)
    fcd = ob.data.animation_data.action.fcurves.find("energy")
    mm = fcd.modifiers.new("CYCLES"); mm.mode_before = "NONE"


EMF = F(34.8)
pulse_local(O["emergency"], EMF)
pulse_light(L["red1"], EMF, 2500); pulse_light(L["red2"], EMF, 2500); pulse_light(L["redface"], EMF, 160)

# insigne de Léo : pulse avec le Cœur, vacille en 2E et à la fin
badge = bpy.data.materials["LEO_badge"]; bs = ML.emission_strength_socket(badge)
for t, v in [(0, 9), (27.6, 9), (28.0, 2), (28.15, 10), (28.4, 3), (28.7, 9), (30.5, 9), (30.6, 1.5), (30.9, 8), (88.6, 8), (89.6, 2.5), (90.4, 9), (91.4, 3)]:
    bs.default_value = v; bs.keyframe_insert("default_value", frame=F(t))

# =====================================================================  HOLOGRAMMES DE L'APPAREIL
def holo(name, f_on, f_off, fade=3, glitch_in=True):
    m = H[name]
    PR.key_alpha(m, 1, 0.0); PR.key_alpha(m, f_on - 1, 0.0)
    if glitch_in:
        for k, v in [(0, 0.6), (1, 0.0), (2, 0.9), (3, 0.3), (4, 1.0)]:
            PR.key_alpha(m, f_on + k, v, "CONSTANT")
    else:
        PR.key_alpha(m, f_on + fade, 1.0)
    if f_off:
        PR.key_alpha(m, f_off - fade, 1.0); PR.key_alpha(m, f_off, 0.0)


holo("holo_01_alerte", F(38.3), F(47.0))
for t, v in [(46.2, 0.2), (46.27, 1.0), (46.35, 0.0), (46.45, 0.8), (46.6, 0.3), (46.7, 1.0)]:
    PR.key_alpha(H["holo_01_alerte"], F(t), v, "CONSTANT")
holo("holo_02_transmission", F(47.0), F(51.9), fade=2)
holo("holo_03_carte", F(51.9), F(56.6), fade=2, glitch_in=False)
holo("holo_04_eden_1", F(56.7), F(57.45), fade=1, glitch_in=False)
holo("holo_04_eden_2", F(57.4), F(58.15), fade=1, glitch_in=False)
holo("holo_04_eden_3", F(58.1), F(59.45), fade=1, glitch_in=False)
holo("holo_04_eden_4", F(59.4), F(70.2), fade=12, glitch_in=False)
dep = [s for s in PR.HOLO_STATES if s.startswith("holo_05")]
holo(dep[0], F(83.0), F(85.0), fade=1)
for i, s in enumerate(dep[1:]):
    holo(s, F(85.0 + i), F(86.0 + i) if i < len(dep) - 2 else None, fade=1, glitch_in=False)
# visibilité : seul l'hologramme actif existe au rendu (évite l'empilement de surfaces transparentes)
for nm, m in H.items():
    ob = bpy.data.objects["HOLO_" + nm]
    fcA = m.node_tree.animation_data.action.fcurves.find('nodes["Alpha"].outputs[0].default_value')
    state = None
    for f in range(1, END + 2):
        vis = fcA.evaluate(f) > 0.001 or fcA.evaluate(f + 1) > 0.001 or fcA.evaluate(f - 1) > 0.001
        if vis != state:
            ob.hide_render = not vis
            ob.keyframe_insert("hide_render", frame=f)
            state = vis
# lumière de l'hologramme
for t, e, col in [(0, 0, "#FF3040"), (38.25, 0, "#FF3040"), (38.45, 6, "#FF3040"), (46.9, 6, "#FF3040"), (47.05, 7, "#39E6FF"),
                  (59.3, 7, "#39E6FF"), (59.5, 8, "#FF4050"), (69.5, 6, "#FF4050"), (70.3, 0, "#FF4050"),
                  (82.9, 0, "#FF3040"), (83.15, 8, "#FF3040")]:
    PR.key_light(HL, F(t), energy=e, color=col)
scr = O["screen"]
for t, v in [(0, 0.0), (37.9, 0.0), (38.2, 1.0), (70.2, 1.0), (70.5, 0.0), (82.7, 0.0), (82.95, 1.0)]:
    PR.key_local(scr, F(t), v)

# =====================================================================  PERSONNAGES
for a in arms.values():
    A.apply_pose(a, 1, "debout")
    A.move(a, 1, tuple(a.location)); A.turn(a, 1, 180)
    A.expression(a, 1, "neutre"); A.look(a, 1, 0, 0)
A.apply_pose(NAYA, 1, "tient_appareil")
A.expression(LEO, 1, "inquietude", 0.4); A.expression(NAYA, 1, "concentration", 0.5); A.expression(KAEL, 1, "mefiance", 0.4)

# ---- SC02 : Léo remarque l'anomalie, Naya sur l'appareil, Kaël sur les tours
A.go(LEO, F(19.6), F(20.6), "regarde_haut"); A.go_look(LEO, F(19.6), F(20.4), 0.1, 0.6)
A.go_expr(LEO, F(19.8), F(20.8), "inquietude"); A.go_expr(LEO, F(22.6), F(23.6), "incomprehension", 0.8)
A.go_expr(NAYA, F(19.0), F(20.0), "concentration"); A.go_look(NAYA, F(19.0), F(19.6), 0.0, -0.7)
A.go(KAEL, F(20.5), F(21.5), None, head=(-4, 28, 0), spine=(0, 8, 0)); A.go_look(KAEL, F(20.5), F(21.2), 0.6, 0.1)
A.go_expr(KAEL, F(20.6), F(21.6), "mefiance")
# 2E : Léo baisse les yeux vers la ville
A.go(LEO, F(27.4), F(28.4), None, head=(4, 0, 0), spine=(1, 0, 0)); A.go_look(LEO, F(27.4), F(28.2), 0.0, -0.1)
A.go(KAEL, F(29.4), F(30.0), None, head=(-2, 12, 0), spine=(0, 4, 0))  # réagit à la tour qui s'assombrit
A.go_look(KAEL, F(29.4), F(29.9), 0.2, 0.0)

# ---- SC03 : secousse et alerte
for a, amp in ((LEO, 1.0), (NAYA, 0.8), (KAEL, 1.2)):
    A.go(a, F(32.9), F(33.05), None, spine=(-8 * amp, 0, 0), head=(-12 * amp, 0, 0) if a is not KAEL else (-12, 14, 0))
    A.go(a, F(33.4), F(34.2), None, spine=(5, 0, 0), head=(8, 0, 0) if a is not KAEL else (4, 14, 0))
    A.go_expr(a, F(32.9), F(33.1), "choc")
    A.go_look(a, F(32.9), F(33.1), 0.0, 0.2)
A.go_expr(LEO, F(34.6), F(35.4), "peur", 0.8); A.go_expr(NAYA, F(34.6), F(35.4), "peur_contenue"); A.go_expr(KAEL, F(34.6), F(35.4), "peur", 0.7)
# Kaël se tourne vers le relais Est qui meurt (à sa droite)
A.go(KAEL, F(35.0), F(35.7), None, head=(-6, -30, 0), spine=(0, -12, 0)); A.go_look(KAEL, F(35.0), F(35.5), -0.7, 0.2)
A.go(LEO, F(35.1), F(35.9), None, head=(-4, -18, 0), spine=(0, -6, 0)); A.go_look(LEO, F(35.1), F(35.6), -0.5, 0.2)
# Naya lève l'appareil (37,8–38,3) ; Léo se rapproche (38,8–40,0)
A.go(NAYA, F(37.7), F(38.35), "leve_appareil"); A.go_look(NAYA, F(37.7), F(38.2), 0.0, -0.3)
A.go_expr(NAYA, F(38.3), F(38.8), "concentration")
A.go(LEO, F(38.5), F(39.2), None, head=(6, -22, 0), spine=(4, -8, 0)); A.go_look(LEO, F(38.5), F(39.0), -0.6, -0.4)
A.go_move(LEO, F(38.8), F(40.0), (0.55, -118.0, 70.0))
A.go_turn(LEO, F(38.8), F(40.0), 168)
A.go_expr(LEO, F(39.0), F(39.8), "incomprehension")
A.go_expr(LEO, F(42.5), F(43.1), "peur")          # bascule incompréhension -> peur (3C)
A.go_look(LEO, F(42.4), F(42.9), -0.2, -0.2)
A.go(LEO, F(42.4), F(43.2), None, head=(-3, -6, 0), spine=(0, -3, 0))
A.go(KAEL, F(41.0), F(42.0), None, head=(4, -20, 0), spine=(2, -6, 0)); A.go_look(KAEL, F(41.0), F(41.6), -0.5, -0.4)
A.go_expr(KAEL, F(41.0), F(42.0), "colere_inquietude", 0.7)

# ---- SC04 : le message interdit
for a in (LEO, KAEL):
    A.go(a, F(45.6), F(46.6), None, spine=(10, 0, 0), head=(12, -14 if a is LEO else -24, 0))
A.go_move(KAEL, F(45.6), F(46.8), (-0.75, -118.25, 70.0), legs=True)
A.go_turn(KAEL, F(45.6), F(46.8), 165)
A.go_look(LEO, F(45.6), F(46.4), -0.4, -0.5); A.go_look(KAEL, F(45.6), F(46.4), -0.6, -0.5)
A.go_expr(NAYA, F(47.0), F(47.8), "peur_espoir"); A.go_expr(LEO, F(47.0), F(47.8), "peur_espoir"); A.go_expr(KAEL, F(47.0), F(47.8), "incomprehension")
A.go_expr(NAYA, F(52.0), F(53.2), "peur_espoir", 1.0); A.go_expr(LEO, F(52.6), F(53.6), "incomprehension", 0.6)
A.go_expr(KAEL, F(53.0), F(54.0), "peur_espoir")
for a, e in ((NAYA, "choc"), (LEO, "choc"), (KAEL, "choc")):
    A.go_expr(a, F(59.5), F(59.9), e, 0.85)
A.go_expr(LEO, F(61.0), F(61.6), "peur"); A.go_expr(NAYA, F(61.0), F(61.6), "peur_contenue"); A.go_expr(KAEL, F(61.0), F(61.6), "colere_inquietude", 0.6)
# 4E : ils se regardent
A.go(LEO, F(60.9), F(61.5), None, spine=(2, -8, 0), head=(0, -34, 0)); A.go_look(LEO, F(60.9), F(61.3), -0.7, 0.0)
A.go(NAYA, F(61.0), F(61.6), None, head=(0, 30, 0)); A.go_look(NAYA, F(61.0), F(61.4), 0.7, 0.05)
A.go(KAEL, F(61.1), F(61.7), None, spine=(2, 0, 0), head=(0, -26, 0)); A.go_look(KAEL, F(61.1), F(61.5), -0.6, 0.0)
A.go(LEO, F(62.0), F(62.6), None, head=(0, 22, 0), spine=(2, 6, 0)); A.go_look(LEO, F(62.0), F(62.4), 0.7, 0.0)

# ---- SC05 : le choix
A.go_expr(LEO, F(63.0), F(63.8), "peur", 0.7)
A.go(LEO, F(63.4), F(64.1), None, head=(2, -32, 0), spine=(1, -10, 0)); A.go_look(LEO, F(63.4), F(63.9), -0.75, 0.0)   # vers Naya
A.go(LEO, F(65.2), F(66.0), None, head=(2, 30, 0), spine=(1, 8, 0)); A.go_look(LEO, F(65.2), F(65.8), 0.75, 0.0)      # vers Kaël
A.go_expr(LEO, F(66.4), F(67.6), "determination_tristesse", 0.8)
A.go(LEO, F(66.6), F(67.6), None, head=(3, 0, 0), spine=(0, 0, 0)); A.go_look(LEO, F(66.6), F(67.2), 0.0, -0.1)
A.go(NAYA, F(67.9), F(69.6), "tete_basse", upperarm_L=(-30, 0, 12), lowerarm_L=(-55, 0, 16))
A.go_expr(NAYA, F(67.9), F(69.2), "tristesse"); A.go_look(NAYA, F(68.0), F(69.0), 0.0, -0.6)
A.go(KAEL, F(70.1), F(70.6), "poings_serres", head=(8, -6, 0)); A.go_expr(KAEL, F(70.0), F(70.5), "colere_inquietude")
A.go_look(KAEL, F(70.1), F(70.5), -0.2, -0.3)
A.go(LEO, F(71.6), F(72.4), None, head=(-6, 4, 0), spine=(-1, 0, 0)); A.go_look(LEO, F(71.6), F(72.2), 0.0, 0.25)  # dernier regard sur la ville
A.go_expr(LEO, F(71.6), F(72.6), "determination_tristesse")
# 5E : Léo se retourne, tend la main ; ils se rapprochent
A.go_turn(LEO, F(73.4), F(74.4), 0)
A.go_move(LEO, F(73.4), F(74.4), (0.3, -118.1, 70.0))
A.go(LEO, F(73.4), F(74.2), None, head=(4, 0, 0), spine=(0, 0, 0)); A.go_look(LEO, F(73.4), F(74.0), 0.0, -0.1)
A.go(LEO, F(74.3), F(75.1), "tend_main")
A.go_move(NAYA, F(74.0), F(75.3), (1.05, -119.15, 70.0)); A.go_turn(NAYA, F(74.0), F(75.3), 215)
A.go(NAYA, F(74.0), F(75.0), None, head=(6, 0, 0), spine=(0, 0, 0), upperarm_L=(-34, 0, 12), lowerarm_L=(-62, 0, 16))
A.go(NAYA, F(75.0), F(75.8), None, upperarm_R=(-58, 0, -18), lowerarm_R=(-14, 0, 0))
A.go_move(KAEL, F(74.1), F(75.3), (-0.5, -119.2, 70.0)); A.go_turn(KAEL, F(74.1), F(75.3), 144)
A.go(KAEL, F(74.6), F(75.6), "debout", head=(4, 0, 0), upperarm_L=(-56, 0, 18), lowerarm_L=(-14, 0, 0))
A.go_expr(NAYA, F(74.4), F(75.2), "peur_espoir"); A.go_expr(KAEL, F(74.6), F(75.4), "colere_inquietude", 0.5)
A.go_look(NAYA, F(74.4), F(75.0), 0.0, 0.1); A.go_look(KAEL, F(74.6), F(75.0), 0.0, 0.1)

# ---- SC06 : face à la ville, la vague, le compte à rebours
A.go(LEO, F(76.8), F(77.4), "debout"); A.go(NAYA, F(76.8), F(77.4), "tient_appareil"); A.go(KAEL, F(76.8), F(77.4), "debout")
A.go_turn(LEO, F(76.9), F(78.0), 180); A.go_turn(NAYA, F(77.0), F(78.1), 180); A.go_turn(KAEL, F(77.0), F(78.1), 180)
A.go_move(LEO, F(76.9), F(78.0), (0.2, -118.15, 70.0)); A.go_move(NAYA, F(77.0), F(78.1), (1.4, -118.3, 70.0)); A.go_move(KAEL, F(77.0), F(78.1), (-1.25, -118.3, 70.0))
for a in (LEO, NAYA, KAEL):
    A.go(a, F(78.2), F(79.0), None, head=(-14, 0, 0), spine=(-3, 0, 0)); A.go_look(a, F(78.2), F(78.8), 0.0, 0.5)
    A.go_expr(a, F(78.9), F(79.3), "choc", 0.9)
    A.go(a, F(80.9), F(81.1), None, spine=(-5, 0, 0), head=(-18, 0, 0))   # la vague les traverse
    A.go(a, F(81.4), F(82.2), None, spine=(1, 0, 0), head=(-6, 0, 0))
A.go_expr(LEO, F(81.6), F(82.6), "peur", 0.8); A.go_expr(NAYA, F(81.6), F(82.6), "peur_contenue"); A.go_expr(KAEL, F(81.6), F(82.6), "peur", 0.6)
A.go(NAYA, F(82.4), F(83.0), "leve_appareil"); A.go_look(NAYA, F(82.4), F(82.9), 0.0, -0.3); A.go_expr(NAYA, F(83.0), F(83.6), "concentration")
A.go(LEO, F(82.8), F(83.6), None, head=(10, -26, 0), spine=(4, -8, 0)); A.go_look(LEO, F(82.8), F(83.3), -0.6, -0.5)
A.go(KAEL, F(83.0), F(83.8), None, head=(10, -22, 0), spine=(4, -6, 0)); A.go_look(KAEL, F(83.0), F(83.5), -0.5, -0.5)
A.go_expr(LEO, F(85.0), F(85.8), "incomprehension", 0.7)
# 6C : Léo comprend que le temps est compté
A.go(LEO, F(88.0), F(89.0), None, head=(2, -4, 0), spine=(1, -2, 0)); A.go_look(LEO, F(88.0), F(88.8), -0.05, 0.0)
A.go_expr(LEO, F(88.2), F(89.4), "determination_tristesse", 1.0)
A.go_look(LEO, F(90.6), F(91.4), 0.0, 0.05)

# clignements + vie (respiration, micro-mouvements)
for i, a in enumerate((LEO, NAYA, KAEL)):
    A.auto_blinks(a, 1, END, seed=i * 7 + 1, every=(75, 140), avoid=[(F(59.4), F(60.2)), (F(88.4), F(90.4))])
    A.add_life(a, 1, END, seed=i + 3, amp=0.9)
A.blink(LEO, F(90.6), dur=8)   # un seul clignement lent, à la fin

# =====================================================================  CAMÉRAS
cams_coll = C.coll("CAMERAS_EP01")


def head_pos(arm, f):
    master.frame_set(f)
    pb = arm.pose.bones["head"]
    return arm.matrix_world @ ((pb.head + pb.tail) / 2 + Vector((0, 0, 0.02)))


def holo_pos(f):
    master.frame_set(f)
    return O["holo_anchor"].matrix_world.translation.copy()


def cam(name, keys, fstop=None, focus=None, parent=None, interp="BEZIER"):
    """keys = [(frame, loc, target, lens)] ; focus = point ou None (= cible)."""
    co = bpy.data.objects.new(name, bpy.data.cameras.new(name)); cams_coll.objects.link(co)
    cd = co.data; cd.clip_start = 0.02; cd.clip_end = 20000; cd.sensor_width = 36; cd.sensor_fit = "AUTO"
    if parent:
        co.parent = parent
    prev = None
    for f, loc, tgt, lens in keys:
        loc, tgt = Vector(loc), Vector(tgt)
        co.location = loc
        e = (tgt - loc).to_track_quat("-Z", "Y").to_euler("XYZ", prev) if prev else (tgt - loc).to_track_quat("-Z", "Y").to_euler("XYZ")
        prev = e
        co.rotation_euler = e
        co.keyframe_insert("location", frame=f); co.keyframe_insert("rotation_euler", frame=f)
        cd.lens = lens; cd.keyframe_insert("lens", frame=f)
        if fstop:
            cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
            fp = Vector(focus) if focus is not None else tgt
            cd.dof.focus_distance = (fp - loc).length
            cd.dof.keyframe_insert("focus_distance", frame=f)
    for ad in (co.animation_data, cd.animation_data):
        if ad and ad.action:
            for fc in ad.action.fcurves:
                for kp in fc.keyframe_points:
                    kp.interpolation = interp
    return co


def shake(co, f0, f1, strength=0.012, scale=2.5, blend_in=2, blend_out=20):
    for i in range(3):
        fc = co.animation_data.action.fcurves.find("rotation_euler", index=i)
        m = fc.modifiers.new("NOISE"); m.scale = scale; m.strength = strength * (1.0 if i < 2 else 0.5) * 2
        m.phase = random.uniform(0, 50); m.blend_type = "ADD"
        m.use_restricted_range = True; m.frame_start = f0; m.frame_end = f1; m.blend_in = blend_in; m.blend_out = blend_out


SHOTS = []


def shot(code, t0, t1, co):
    SHOTS.append((code, F(t0), F(t1) - 1, co))


P = C.PASSERELLE
HEART = C.HEART
# ---------- SC01
shot("1A", 0.0, 7.0, cam("CAM_1A_Aerien", [(F(0), (70, -980, 395), (10, 1400, 330), 22), (F(7.0), (40, -560, 338), (0, 1400, 300), 22)], interp="LINEAR"))
shot("1B", 7.0, 12.6, cam("CAM_1B_ContrePlongee", [(F(7.0), (-8, 690, 22), (-30, 905, 120), 20), (F(12.6), (-12, 715, 26), (-30, 905, 175), 20)]))
shot("1C", 12.6, 18.4, cam("CAM_1C_Descente", [(F(12.6), (-150, -470, 245), (-20, 900, 520), 24), (F(16.0), (-90, -330, 160), (-10, 400, 260), 24),
                                               (F(18.4), (-28, -185, 95), (0, -110, 72), 26)]))
# ---------- SC02
hL = head_pos(LEO, F(24.0)); hN = head_pos(NAYA, F(25.2)); hK = head_pos(KAEL, F(26.3))
shot("2A", 18.4, 23.7, cam("CAM_2A_TrioLarge", [(F(18.4), (2.2, -122.6, 71.95), (-1.0, -114.0, 72.5), 22), (F(23.7), (1.7, -121.8, 71.85), (-0.9, -114.0, 72.5), 22)], fstop=4.0, focus=(0, -118.2, 71.5)))
shot("2B", 23.7, 24.8, cam("CAM_2B_GP_Leo", [(F(23.7), hL + Vector((0.25, 1.30, -0.08)), hL + Vector((0, 0, 0.02)), 52), (F(24.8), hL + Vector((0.22, 1.18, -0.08)), hL + Vector((0, 0, 0.02)), 52)], fstop=2.0))
shot("2C", 24.8, 25.8, cam("CAM_2C_GP_Naya", [(F(24.8), hN + Vector((-0.28, 1.25, -0.22)), hN + Vector((0, 0, -0.06)), 52), (F(25.8), hN + Vector((-0.26, 1.15, -0.2)), hN + Vector((0, 0, -0.06)), 52)], fstop=2.0))
shot("2D", 25.8, 27.0, cam("CAM_2D_GP_Kael", [(F(25.8), hK + Vector((-0.38, 1.25, -0.06)), hK, 50), (F(27.0), hK + Vector((-0.34, 1.15, -0.06)), hK, 50)], fstop=2.0))
shot("2E", 27.0, 32.4, cam("CAM_2E_TrioMoyen", [(F(27.0), (2.75, -115.3, 71.62), (-0.2, -118.35, 71.4), 30), (F(32.4), (2.45, -115.75, 71.6), (-0.2, -118.35, 71.4), 30)], fstop=4.0))
# ---------- SC03
c3a = cam("CAM_3A_Secousse", [(F(32.4), (-3.4, -124.2, 72.5), (1.8, -110.0, 74.2), 22), (F(37.6), (-3.0, -123.6, 72.4), (2.6, -110.0, 74.6), 22)], fstop=5.6, focus=(0, -118.2, 71.5))
shake(c3a, F(32.9), F(35.0), 0.014, 2.2, 1, 25)
shot("3A", 32.4, 37.6, c3a)
hp = holo_pos(F(41.0))
shot("3B", 37.6, 41.8, cam("CAM_3B_EpauleNaya", [(F(37.6), hp + Vector((-0.28, -1.6, 0.58)), hp + Vector((0.05, 0.0, -0.08)), 30),
                                                 (F(40.3), hp + Vector((-0.24, -1.45, 0.5)), hp + Vector((0.03, 0.0, -0.04)), 30),
                                                 (F(41.8), hp + Vector((-0.1, -0.62, 0.1)), hp, 34)], fstop=2.8, focus=hp))
hL3 = head_pos(LEO, F(43.0))
c3c = cam("CAM_3C_GP_Leo", [(F(41.8), hL3 + Vector((0.32, 1.35, -0.06)), hL3, 50), (F(45.5), hL3 + Vector((0.26, 1.12, -0.05)), hL3, 50)], fstop=2.0)
shake(c3c, F(41.8), F(45.5), 0.002, 12, 5, 5)
shot("3C", 41.8, 45.5, c3c)
# ---------- SC04
hp4 = holo_pos(F(48.0)); hL4 = head_pos(LEO, F(48.0))
shot("4A", 45.5, 51.9, cam("CAM_4A_Appareil", [(F(45.5), hp4 + Vector((0.95, 1.05, 0.12)), (hp4 + hL4) / 2 + Vector((0.1, 0, -0.05)), 30),
                                               (F(51.9), hp4 + Vector((0.8, 0.85, 0.08)), (hp4 + hL4) / 2 + Vector((0.1, 0, -0.05)), 30)], fstop=2.8, focus=hp4 + Vector((0, -0.25, 0.1))))
anchor = O["holo_anchor"]
shot("4B", 51.9, 56.5, cam("CAM_4B_CarteStellaire", [(F(51.9), (0.02, -0.64, 0.02), (0.0, 0, 0.0), 40), (F(56.5), (0.07, -0.40, 0.09), (0.078, 0, 0.097), 40)], fstop=4.0, parent=anchor))
shot("4C", 56.5, 59.2, cam("CAM_4C_ProjetEden", [(F(56.5), (-0.02, -0.60, 0.06), (0.0, 0, 0.05), 40), (F(59.2), (0.0, -0.54, 0.05), (0.0, 0, 0.05), 40)], fstop=4.0, parent=anchor))
shot("4D", 59.2, 60.9, cam("CAM_4D_DeuxPlaces", [(F(59.2), (0.0, -0.56, -0.08), (0.0, 0, -0.11), 40), (F(60.9), (0.0, -0.46, -0.09), (0.0, 0, -0.11), 40)], fstop=4.0, parent=anchor))
shot("4E", 60.9, 62.77, cam("CAM_4E_Regards", [(F(60.9), (0.05, -114.9, 71.55), (0.0, -118.3, 71.6), 26), (F(62.77), (0.05, -115.6, 71.58), (0.0, -118.3, 71.62), 26)], fstop=2.8))
# ---------- SC05
hL5 = head_pos(LEO, F(65.0)); hN5 = head_pos(NAYA, F(69.0)); hK5 = head_pos(KAEL, F(70.8))
shot("5A", 62.77, 67.9, cam("CAM_5A_Leo", [(F(62.77), hL5 + Vector((-0.12, 1.65, -0.12)), hL5 + Vector((0, 0, -0.04)), 42), (F(67.9), hL5 + Vector((-0.1, 1.45, -0.1)), hL5 + Vector((0, 0, -0.04)), 42)], fstop=2.2))
shot("5B", 67.9, 70.0, cam("CAM_5B_Naya", [(F(67.9), hN5 + Vector((-0.2, 1.15, -0.32)), hN5 + Vector((0, 0, -0.04)), 50), (F(70.0), hN5 + Vector((-0.18, 1.05, -0.36)), hN5 + Vector((0, 0, -0.06)), 50)], fstop=2.0))
shot("5C", 70.0, 71.6, cam("CAM_5C_Kael", [(F(70.0), hK5 + Vector((0.42, 1.6, -0.85)), hK5 + Vector((0, 0, -0.72)), 26), (F(71.6), hK5 + Vector((0.38, 1.48, -0.8)), hK5 + Vector((0, 0, -0.68)), 26)], fstop=2.8, focus=hK5 + Vector((0, 0.15, -0.3))))
hL5d = head_pos(LEO, F(72.5))
shot("5D", 71.6, 73.4, cam("CAM_5D_DernierRegard", [(F(71.6), hL5d + Vector((-0.2, -0.85, 0.1)), hL5d + Vector((0.9, 40, 12)), 28), (F(73.4), hL5d + Vector((-0.18, -0.8, 0.09)), hL5d + Vector((0.9, 40, 16)), 28)], fstop=2.8, focus=hL5d + Vector((0, 40, 20))))
ctr = Vector((0.3, -118.6, 71.35))
orb = []
for k, ang in enumerate((-30, -5, 20, 42)):
    a = math.radians(ang); r = 3.3
    orb.append((F(73.4) + int(k * (F(76.6) - F(73.4)) / 3), ctr + Vector((r * math.sin(a), -r * math.cos(a), 0.35)), ctr, 26))
shot("5E", 73.4, 76.6, cam("CAM_5E_Orbite", orb, fstop=4.0, interp="BEZIER"))
# ---------- SC06
c6a = cam("CAM_6A_Grue", [(F(76.6), (0.4, -124.0, 71.9), (0.3, -118.0, 71.6), 22), (F(79.0), (0.4, -127.5, 80.0), (0.2, -60.0, 95.0), 20),
                          (F(82.4), (0.4, -131.5, 96.0), (0.0, 600.0, 330.0), 20)], fstop=8.0, focus=(0, -118.2, 71.5))
shake(c6a, F(79.0), F(82.0), 0.006, 3.0, 4, 20)
shot("6A", 76.6, 82.4, c6a)
hp6 = holo_pos(F(84.0))
shot("6B", 82.4, 88.4, cam("CAM_6B_Depart", [(F(82.4), hp6 + Vector((-0.35, -1.1, 0.38)), hp6 + Vector((0.0, 0, 0.02)), 32),
                                             (F(88.4), hp6 + Vector((0.02, -0.52, 0.02)), hp6 + Vector((0.0, 0, -0.01)), 36)], fstop=2.8, focus=hp6))
hL6 = head_pos(LEO, F(90.0))
shot("6C", 88.4, 92.5, cam("CAM_6C_Leo_Final", [(F(88.4), hL6 + Vector((0.18, 1.2, -0.05)), hL6 + Vector((0, 0, -0.03)), 46), (F(92.5), hL6 + Vector((0.16, 1.1, -0.05)), hL6 + Vector((0, 0, -0.03)), 46)], fstop=1.8))

# éclairage d'appoint dans les gros plans de fin (rouge d'urgence plus présent sur le visage)
PR.key_light(L["key"], 1, energy=380); PR.key_light(L["key"], F(80.8), energy=380); PR.key_light(L["key"], F(81.1), energy=1600); PR.key_light(L["key"], F(82.0), energy=240)

for code, f0, f1, co in SHOTS:
    mk = master.timeline_markers.new(code, frame=f0); mk.camera = co
master.camera = SHOTS[0][3]

# =====================================================================  SCÈNES & RÉGLAGES
PR.render_setup(master, res=67, samples=4)
scene_names = {}
for sc in TL["scenes"]:
    nm = f"EP01_{sc['id']}_" + "".join(ch for ch in sc["title"].title() if ch.isalnum())
    s = bpy.data.scenes.new(nm)
    for ch in master.collection.children:
        s.collection.children.link(ch)
    s.world = master.world
    s.frame_start, s.frame_end = sc["frame_start"], sc["frame_end"]
    PR.render_setup(s, res=67, samples=4)
    for code, f0, f1, co in SHOTS:
        if sc["frame_start"] <= f0 <= sc["frame_end"]:
            mk = s.timeline_markers.new(code, frame=f0); mk.camera = co
            if f0 == min(x[1] for x in SHOTS if sc["frame_start"] <= x[1] <= sc["frame_end"]):
                s.camera = co
    scene_names[sc["id"]] = nm
    if sc["id"] == "SC01":   # plans aériens : les lumières des personnages sont inutiles
        s.view_layers[0].layer_collection.children["LGT_Personnages"].exclude = True
# brume plus dense pour les plans aériens
os.makedirs(os.path.join(EP, "SCENES"), exist_ok=True)
json.dump({"scenes": scene_names, "shots": [(c, f0, f1, co.name) for c, f0, f1, co in SHOTS]},
          open(os.path.join(EP, "SCENES", "ep01_scenes.json"), "w"), indent=1)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(EP, "SCENES", "EP01_MASTER_v001.blend"), compress=True)
# un fichier par scène (la scène + toutes ses dépendances)
for sid, nm in scene_names.items():
    bpy.data.libraries.write(os.path.join(EP, "SCENES", f"EP01_{sid}_v001.blend"), {bpy.data.scenes[nm]}, fake_user=True, compress=True)
print("[ok] master sauvegardé ;", len(SHOTS), "plans ;", scene_names)
