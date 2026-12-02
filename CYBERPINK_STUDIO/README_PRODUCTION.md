# CYBERPINK — LES DERNIERS SURVIVANTS · Studio de production

Épisode 1 « Le dernier coucher de soleil » — 98,5 s, vertical 1080×1920, 30 i/s, H.264 + AAC.

## Arborescence
```
CYBERPINK_STUDIO/
  SERIES_BIBLE/   STORY/bible_serie.md · CHARACTERS/fiches_personnages.md · CONTINUITY/continuite.md
  CHARACTERS/     LEO, NAYA, KAEL : <NOM>_v001.blend (rig + visage) et <NOM>_roblox_R15.fbx
  ENVIRONMENTS/   CYBERPINK_CITY/CYBERPINK_CITY_v001.blend (ville + passerelle + personnages)
  ASSETS/         VFX/textures (hologrammes, publicités fictives) · SOUND (22 sons originaux réutilisables)
  EPISODE_01/
    EDITS/        decoupage_ep01.md (24 plans) · timeline_ep01.json · ep01_sous_titres.srt
    SCENES/       EP01_MASTER_v002.blend (version de rendu, 6 scènes) · v001 + EP01_SC01…SC06_v001.blend
    AUDIO/        NARRATION/ · MUSIC/ · SFX/ · ep01_mix.wav (-14 LUFS)
    RENDERS/      tests/ (planches de contrôle) — les images de rendu ne sont pas versionnées
    FINAL/        CYBERPINK_EP01_LeDernierCoucherDeSoleil.mp4 (+ version sous-titrée)
  PIPELINE/       tous les scripts (source de vérité : tout se régénère)
```

## Régénérer l'épisode
Prérequis : Python 3.11 + `pip install bpy==4.2.0` (Blender en module), ffmpeg, Python système avec numpy + Pillow.
Narration : `pip install mycroft-mimic3-tts gruut-lang-fr "setuptools<70"` + voix `fr_FR/m-ailabs_low`.

| Étape | Commande (depuis `PIPELINE/`) |
|---|---|
| Narration + timeline | `python3 narration.py` |
| Musique / bruitages / mix | `python audio_music.py && python audio_sfx.py && python audio_mix.py` (scipy) |
| Textures | `python3 textures.py` |
| Personnages | `BPY build_characters.py` (+ `--sheet` pour la planche de test) |
| Scènes de l'épisode | `BPY build_episode01.py` (v001) puis `BPY patch_ep01_v002.py` (v002 : hologrammes lisibles de dos) |
| Contrôle du découpage | `BPY render_ep01.py --stills --res 33` |
| Rendu | `./render_all.sh` (`RES=100` pour du 1080×1920 natif, `SAMPLES=…`) |
| Post-production + MP4 | `python3 post_ep01.py` |

(`BPY` = l'interpréteur Python où `bpy` est installé.)

## Choix techniques et limites (à lire)
- **Environnement réel de fabrication** : conteneur Linux cloud, 4 cœurs CPU, **sans GPU**, sans ordinateur personnel connecté.
  Blender 4.2 a été piloté en Python (module `bpy`), Cycles CPU.
- **Roblox Studio / Toolbox : non accessibles** depuis ce conteneur (Roblox Studio n'existe que sur Windows/macOS).
  Aucun asset de la Toolbox n'a donc été utilisé : tout est original. Les personnages reprennent la morphologie
  Roblox R15 (15 pièces rigides) et sont exportés en FBX pour import dans Roblox Studio (Avatar Importer).
- **Résolution** : rendu interne 720×1280 (4 échantillons + débruitage OpenImageDenoise), mis à l'échelle en
  1080×1920 (Lanczos + accentuation + grain). Un rendu natif 1080×1920 demandait ~19 h sur ce CPU.
  Sur une machine avec GPU : `RES=100 SAMPLES=16 ./render_all.sh` puis `post_ep01.py`.
- **Compositing** : le compositeur de ce build CPU coûtait ~6 s/image ; la brume est donc calculée dans les shaders
  (distance caméra) et le halo lumineux / l'aberration chromatique / la pluie / le grain en post-production (numpy).
- **Voix** : synthèse vocale Mimic3 (VITS), locuteur `gilles_g_le_blanc` du jeu M-AILABS (licence permettant l'usage
  commercial, voir `AUDIO/NARRATION/LICENSE_VOIX.txt`), abaissée d'un demi-ton, égalisée, compressée.
  Elle reste reconnaissable comme une voix de synthèse : pour une diffusion, un comédien ou un moteur TTS haut de gamme
  est recommandé — il suffit de remplacer les fichiers de `NARRATION/proc/` (mêmes noms) et relancer le mix.
- **Musique et bruitages** : entièrement synthétisés (aucun droit tiers) — fonctionnels mais au timbre synthétique.
- **Export** : H.264 High 2 passes à 6,5 Mb/s (~82 Mo). Le grain image rendait un CRF 18 énorme (~48 Mb/s, 590 Mo),
  au-delà de la limite de 100 Mo par fichier de GitHub. Débit modifiable : `VBITRATE=20M python3 post_ep01.py --encode-only`.
- **Polices** : Inter et JetBrains Mono (SIL Open Font License).
- **Règle « aucun dialogue »** : respectée — bouches toujours fermées ; émotions par sourcils, yeux, regard, tête,
  posture, gestes ; le sourire (`face_mouth_smile`) n'est utilisé dans aucune expression.

## Réutilisation pour les épisodes 2 à 5
`cyberpink/characters.py`, `anim.py`, `city.py`, `props.py` sont génériques : un nouvel épisode = un nouveau
`build_episode0X.py` (mise en scène) + une timeline issue de `narration.py`. L'état du monde à la fin de l'épisode 1
est décrit dans `SERIES_BIBLE/CONTINUITY/continuite.md`.
