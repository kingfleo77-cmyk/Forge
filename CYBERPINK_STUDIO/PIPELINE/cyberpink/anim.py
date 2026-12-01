"""Bibliothèque d'animation CYBERPINK : expressions faciales, poses, mouvements.

Conventions (vérifiées par test numérique dans test_rig.py) :
  bras / jambes (os orientés vers le bas) : rotation X négative = vers l'avant (-Y).
  bras : rotation Z négative côté L = écarter vers l'extérieur ; côté R : Z positive.
  torse / tête (os vers le haut) : X positif = pencher en avant / baisser le regard ;
  Y positif = tourner vers la gauche du personnage (+X) ; Z = inclinaison latérale.
"""
import math
import random
import bpy

from .characters import FACE_PROPS

EXPRESSIONS = {
    "neutre": {},
    "inquietude": dict(brow_worry=0.7, mouth_frown=0.35, eyes_wide=0.15),
    "incomprehension": dict(brow_up=0.45, brow_worry=0.35, eyes_wide=0.35, mouth_tight=0.3),
    "concentration": dict(brow_angry=0.55, brow_down=0.35, eyes_squint=0.45, mouth_tight=0.75, brow_worry=0.15),
    "peur_contenue": dict(brow_worry=0.8, eyes_wide=0.3, mouth_tight=0.7, mouth_frown=0.25),
    "mefiance": dict(brow_angry=0.55, eyes_squint=0.55, mouth_tight=0.5, mouth_frown=0.2),
    "peur": dict(brow_worry=1.0, brow_up=0.45, eyes_wide=0.85, mouth_frown=0.55, mouth_tight=0.3),
    "determination_tristesse": dict(brow_worry=0.55, brow_down=0.25, eyes_squint=0.2, mouth_tight=0.65, mouth_frown=0.35),
    "peur_espoir": dict(brow_worry=0.75, brow_up=0.25, eyes_wide=0.3, mouth_frown=0.15),
    "colere_inquietude": dict(brow_angry=0.85, brow_down=0.3, eyes_squint=0.35, mouth_frown=0.5, mouth_tight=0.55),
    "tristesse": dict(brow_worry=0.9, eyes_squint=0.25, mouth_frown=0.7),
    "choc": dict(brow_up=0.9, brow_worry=0.4, eyes_wide=1.0, mouth_tight=0.2),
    "determination": dict(brow_angry=0.35, brow_down=0.35, mouth_tight=0.6),
}
# Le sourire est volontairement absent de toutes les expressions : règle de la série (scènes tragiques).

EXPR_KEYS = [p for p in FACE_PROPS if p not in ("look_x", "look_y", "blink")]


def _key_prop(arm, prop, value, frame, interp="BEZIER"):
    arm[prop] = value
    arm.keyframe_insert(f'["{prop}"]', frame=frame)
    _set_interp(arm, f'["{prop}"]', frame, interp)


def _set_interp(ob, path, frame, interp, index=-1):
    ad = ob.animation_data
    if not ad or not ad.action:
        return
    for fc in ad.action.fcurves:
        if fc.data_path == path and (index < 0 or fc.array_index == index):
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - frame) < 0.01:
                    kp.interpolation = interp
                    if interp == "BEZIER":
                        kp.easing = "AUTO"
                        kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"


def expression(arm, frame, name, amount=1.0, hold=None):
    """Pose l'expression `name` à l'image `frame` (clé sur toutes les propriétés expressives)."""
    e = EXPRESSIONS[name]
    for p in EXPR_KEYS:
        if p == "mouth_smile":
            _key_prop(arm, "face_mouth_smile", 0.0, frame)
            continue
        _key_prop(arm, "face_" + p, e.get(p, 0.0) * amount, frame)
    if hold:
        expression(arm, frame + hold, name, amount)


def look(arm, frame, x=0.0, y=0.0):
    _key_prop(arm, "face_look_x", x, frame)
    _key_prop(arm, "face_look_y", y, frame)


def blink(arm, frame, dur=5):
    _key_prop(arm, "face_blink", 0.0, frame - 1)
    _key_prop(arm, "face_blink", 1.0, frame + dur // 2)
    _key_prop(arm, "face_blink", 0.0, frame + dur)


def auto_blinks(arm, f0, f1, seed=0, every=(70, 130), avoid=()):
    rnd = random.Random(seed)
    f = f0 + rnd.randint(15, 60)
    _key_prop(arm, "face_blink", 0.0, f0)
    while f < f1 - 6:
        if not any(a <= f <= b for a, b in avoid):
            blink(arm, f)
        f += rnd.randint(*every)


def pose(arm, frame, bones, interp="BEZIER"):
    """bones = {nom_os: (rx, ry, rz) en degrés} ; clé de rotation sur ces os."""
    for bn, rot in bones.items():
        pb = arm.pose.bones[bn]
        pb.rotation_euler = [math.radians(a) for a in rot]
        pb.keyframe_insert("rotation_euler", frame=frame)
        for i in range(3):
            _set_interp(arm, f'pose.bones["{bn}"].rotation_euler', frame, interp, i)


def move(arm, frame, loc, interp="BEZIER"):
    """Déplace la racine (objet armature) : loc en coordonnées monde."""
    arm.location = loc
    arm.keyframe_insert("location", frame=frame)
    for i in range(3):
        _set_interp(arm, "location", frame, interp, i)


def turn(arm, frame, deg, interp="BEZIER"):
    arm.rotation_euler = (0, 0, math.radians(deg))
    arm.keyframe_insert("rotation_euler", frame=frame)
    _set_interp(arm, "rotation_euler", frame, interp, 2)


ALL_BONES = ["hips", "spine", "head", "upperarm.L", "lowerarm.L", "hand.L", "upperarm.R", "lowerarm.R", "hand.R",
             "upperleg.L", "lowerleg.L", "foot.L", "upperleg.R", "lowerleg.R", "foot.R"]

# ----------------------------------------------------------------- poses de base
REST = {
    "hips": (0, 0, 0), "spine": (0, 0, 0), "head": (0, 0, 0),
    "upperarm.L": (-2, 0, -3), "lowerarm.L": (-8, 0, 0), "hand.L": (0, 0, 0),
    "upperarm.R": (-2, 0, 3), "lowerarm.R": (-8, 0, 0), "hand.R": (0, 0, 0),
    "upperleg.L": (0, 0, -1), "lowerleg.L": (0, 0, 0), "foot.L": (0, 0, 0),
    "upperleg.R": (0, 0, 1), "lowerleg.R": (0, 0, 0), "foot.R": (0, 0, 0),
}


def P(**over):
    """Pose = REST + surcharges (noms d'os avec '_' au lieu de '.')."""
    d = dict(REST)
    for k, v in over.items():
        d[k.replace("_L", ".L").replace("_R", ".R")] = v
    return d


POSES = {
    "debout": P(),
    "regarde_haut": P(head=(-20, 0, 0), spine=(-4, 0, 0)),
    "regarde_bas": P(head=(16, 0, 0), spine=(3, 0, 0)),
    "tient_appareil": P(upperarm_L=(-34, 0, 12), lowerarm_L=(-62, 0, 16), hand_L=(10, 0, 0), head=(14, 8, 0)),
    "leve_appareil": P(upperarm_L=(-60, 0, 14), lowerarm_L=(-50, 0, 20), hand_L=(18, 0, 0), head=(2, 8, 0)),
    "poings_serres": P(upperarm_L=(-14, 0, -9), lowerarm_L=(-58, 0, 6), upperarm_R=(-14, 0, 9), lowerarm_R=(-58, 0, -6), spine=(5, 0, 0), head=(6, 0, 0)),
    "tend_main": P(upperarm_R=(-68, 0, -10), lowerarm_R=(-12, 0, 0), hand_R=(0, 0, 0)),
    "tete_basse": P(head=(28, 0, 0), spine=(7, 0, 0), upperarm_L=(1, 0, -1), upperarm_R=(1, 0, 1)),
}


def apply_pose(arm, frame, name_or_dict, interp="BEZIER", bones=None):
    d = POSES[name_or_dict] if isinstance(name_or_dict, str) else name_or_dict
    if bones:
        d = {k: v for k, v in d.items() if k in bones}
    pose(arm, frame, d, interp)


def add_life(arm, f0, f1, seed=0, amp=1.0):
    """Respiration et micro-mouvements : modificateurs de bruit sur torse, tête et bras."""
    ad = arm.animation_data
    rnd = random.Random(seed)
    targets = [("spine", 0, 0.9), ("spine", 2, 0.6), ("head", 0, 1.1), ("head", 1, 1.6), ("head", 2, 0.5),
               ("upperarm.L", 0, 0.8), ("upperarm.R", 0, 0.8), ("hips", 2, 0.5)]
    for bn, idx, a in targets:
        path = f'pose.bones["{bn}"].rotation_euler'
        fc = ad.action.fcurves.find(path, index=idx)
        if fc is None:
            pb = arm.pose.bones[bn]
            pb.keyframe_insert("rotation_euler", index=idx, frame=f0)
            fc = ad.action.fcurves.find(path, index=idx)
        m = fc.modifiers.new("NOISE")
        m.scale = rnd.uniform(45, 75)
        m.strength = math.radians(a * amp) * 2
        m.phase = rnd.uniform(0, 100)
        m.offset = rnd.uniform(0, 1000)
        m.blend_type = "ADD"
    # respiration : oscillation sinusoïdale lente du torse
    fc = ad.action.fcurves.find('pose.bones["spine"].rotation_euler', index=0)
    m = fc.modifiers.new("FNGENERATOR")
    m.function_type = "SIN"
    m.amplitude = math.radians(1.1 * amp)
    m.phase_multiplier = 2 * math.pi / 120.0  # ~4 s par cycle
    m.use_additive = True


def step(arm, f, dest, dur=18, lift=10):
    """Petit déplacement (1–2 pas) vers `dest` (x, y, z monde)."""
    start = tuple(arm.location)
    move(arm, f, start)
    move(arm, f + dur, dest)
    mid = f + dur // 2
    pose(arm, f, {"upperleg.L": REST["upperleg.L"], "upperleg.R": REST["upperleg.R"],
                  "lowerleg.L": (0, 0, 0), "lowerleg.R": (0, 0, 0)})
    pose(arm, f + dur // 4, {"upperleg.L": (-lift * 2, 0, 1), "lowerleg.L": (lift * 2.5, 0, 0),
                             "upperleg.R": (lift, 0, -1)})
    pose(arm, mid, {"upperleg.L": (lift, 0, 1), "lowerleg.L": (0, 0, 0),
                    "upperleg.R": (-lift * 2, 0, -1), "lowerleg.R": (lift * 2.5, 0, 0)})
    pose(arm, f + dur, {"upperleg.L": REST["upperleg.L"], "upperleg.R": REST["upperleg.R"],
                        "lowerleg.L": (0, 0, 0), "lowerleg.R": (0, 0, 0)})


# ----------------------------------------------------------------- transitions (tiennent la pose précédente)

def _fc(ob, path, idx):
    ad = ob.animation_data
    if not ad or not ad.action:
        return None
    return ad.action.fcurves.find(path, index=idx)


def go_pose(arm, f0, f1, bones, interp="BEZIER"):
    """Tient l'état courant jusqu'à f0 puis passe à `bones` (degrés) à f1."""
    for bn, rot in bones.items():
        pb = arm.pose.bones[bn]
        path = f'pose.bones["{bn}"].rotation_euler'
        cur = []
        for i in range(3):
            fc = _fc(arm, path, i)
            cur.append(fc.evaluate(f0) if fc else pb.rotation_euler[i])
        pb.rotation_euler = cur
        pb.keyframe_insert("rotation_euler", frame=f0)
        pb.rotation_euler = [math.radians(a) for a in rot]
        pb.keyframe_insert("rotation_euler", frame=f1)
        for i in range(3):
            _set_interp(arm, path, f0, interp, i); _set_interp(arm, path, f1, interp, i)


def go(arm, f0, f1, pose_name, only=None, **over):
    d = dict(POSES[pose_name]) if pose_name else {}
    for k, v in over.items():
        d[k.replace("_L", ".L").replace("_R", ".R")] = v
    if only:
        d = {k: v for k, v in d.items() if k in only}
    go_pose(arm, f0, f1, d)


def _go_prop(arm, prop, f0, f1, v):
    fc = _fc(arm, f'["{prop}"]', 0)
    cur = fc.evaluate(f0) if fc else arm.get(prop, 0.0)
    _key_prop(arm, prop, cur, f0)
    _key_prop(arm, prop, v, f1)


def go_expr(arm, f0, f1, name, amount=1.0):
    e = EXPRESSIONS[name]
    for p in EXPR_KEYS:
        _go_prop(arm, "face_" + p, f0, f1, 0.0 if p == "mouth_smile" else e.get(p, 0.0) * amount)


def go_look(arm, f0, f1, x=0.0, y=0.0):
    _go_prop(arm, "face_look_x", f0, f1, x)
    _go_prop(arm, "face_look_y", f0, f1, y)


def go_move(arm, f0, f1, loc, legs=True):
    cur = [(_fc(arm, "location", i).evaluate(f0) if _fc(arm, "location", i) else arm.location[i]) for i in range(3)]
    move(arm, f0, cur)
    move(arm, f1, loc)
    if legs:
        dur = f1 - f0
        n = max(1, round(dur / 14))
        for k in range(n):
            a = f0 + k * dur / n; m = a + dur / (2 * n); b = a + dur / n
            sideA, sideB = ("L", "R") if k % 2 == 0 else ("R", "L")
            pose(arm, int(a), {f"upperleg.{sideA}": REST[f"upperleg.{sideA}"], f"lowerleg.{sideA}": (0, 0, 0)})
            pose(arm, int(m), {f"upperleg.{sideA}": (-22, 0, 0), f"lowerleg.{sideA}": (30, 0, 0), f"upperleg.{sideB}": (8, 0, 0)})
            pose(arm, int(b), {f"upperleg.{sideA}": REST[f"upperleg.{sideA}"], f"lowerleg.{sideA}": (0, 0, 0), f"upperleg.{sideB}": REST[f"upperleg.{sideB}"]})


def go_turn(arm, f0, f1, deg):
    fc = _fc(arm, "rotation_euler", 2)
    cur = fc.evaluate(f0) if fc else arm.rotation_euler[2]
    arm.rotation_euler = (0, 0, cur); arm.keyframe_insert("rotation_euler", frame=f0)
    arm.rotation_euler = (0, 0, math.radians(deg)); arm.keyframe_insert("rotation_euler", frame=f1)


def flinch(arm, f, amp=1.0):
    """Tressaillement (secousse) : recul rapide puis retour."""
    go(arm, f, f + 4, None, spine=(-7 * amp, 0, 0), head=(-10 * amp, 0, 0))
