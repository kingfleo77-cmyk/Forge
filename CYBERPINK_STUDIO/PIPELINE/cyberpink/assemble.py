"""Assemble l'environnement complet + les trois personnages dans la scène courante."""
import math, time
import bpy
from mathutils import Vector
from . import city as C, props as PR, characters as CH

# Positions sur la passerelle (vus de dos, regardant le nord) : Kaël à gauche, Léo au centre, Naya à droite.
SPOTS = {"KAEL": Vector((-1.5, -118.3, 70.0)), "LEO": Vector((0.0, -118.15, 70.0)), "NAYA": Vector((1.42, -118.35, 70.0))}


def build_all(with_chars=True):
    t = time.time()
    scn = bpy.context.scene
    root = scn.collection
    cE = C.coll("ENV_CyberpinkCity")
    cSky = C.coll("ENV_Ciel", cE); cBld = C.coll("ENV_Tours", cE); cHeart = C.coll("ENV_CoeurRose", cE)
    cRoad = C.coll("ENV_RoutesSuspendues", cE); cVeh = C.coll("ENV_Vehicules", cE); cAds = C.coll("ENV_Hologrammes", cE)
    cPsr = C.coll("SET_Passerelle_Belvedere9"); cLgt = C.coll("LGT_Personnages"); cProps = C.coll("PROPS")
    C.build_world()
    C.build_dome(cSky)
    C.build_ground(cE)
    blds, towers = C.build_buildings(cBld)
    C.build_heart(cHeart)
    relays = C.build_relays(cHeart)
    C.build_highways(cRoad)
    nveh = C.build_vehicles(cVeh)
    ads = C.build_ads(cAds, blds)
    em = PR.build_passerelle(cPsr)
    lights = PR.build_char_lights(cLgt)
    out = dict(buildings=blds, towers=towers, relays=relays, ads=ads, emergency=em, lights=lights, nveh=nveh)
    if with_chars:
        arms = {}
        for n in ("KAEL", "LEO", "NAYA"):
            arm, _ = CH.build_character(n)
            arm.location = SPOTS[n]
            arm.rotation_euler = (0, 0, math.pi)  # face au nord
            arms[n] = arm
        bpy.context.view_layer.update()
        dev, scr = PR.build_device(cProps, arms["NAYA"])
        anchor, holos, hl = PR.build_holograms(cProps, dev)
        out.update(arms=arms, device=dev, screen=scr, holo_anchor=anchor, holos=holos, holo_light=hl)
    print(f"[assemble] {len(blds)} volumes de tours, {len(ads)} hologrammes, {nveh} véhicules — {time.time() - t:.1f} s")
    return out
