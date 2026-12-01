# Fiches personnages — définitives (verrouillées pour les épisodes 1 à 5)

Les modèles sont générés par `PIPELINE/cyberpink/characters.py` (source de vérité) et sauvegardés dans
`CHARACTERS/<NOM>/<NOM>_v001.blend`. Toute modification passe par ce script et incrémente la version.

Style : avatar type Roblox **R15** (15 pièces rigides : tête, torse haut/bas, bras haut/bas, mains, jambes haut/bas, pieds), arêtes biseautées, vêtements modélisés par-dessus (veste, protections), cheveux en blocs sculptés, visage « décalque » animable.

Échelle : 1 stud = 0,32 m. Tête 1,2 stud.

## LÉO — le protecteur
| | |
|---|---|
| Rôle | Personnage principal, celui qui se sacrifiera (ép. 5) |
| Silhouette | Athlétique, hauteur 5,9 studs (≈ 1,89 m). Torse 2,0 × 1,6 |
| Peau | `#D9A27E` |
| Cheveux | Noirs `#0E0D12`, mèches désordonnées en pointes vers l'avant-droite |
| Veste | Technique noire `#121118`, col montant, épaulières de protection `#26232F`, bandes magenta `#FF1F8E` (lumineuses) sur épaules et avant-bras, liseré rose `#FF6FB5` à la taille |
| Insigne | Disque rose lumineux `#FF4FA8` sur la poitrine gauche — hérité de son père, technicien du Cœur Rose. **Pulse au rythme du Cœur.** |
| Bas | Pantalon `#1A1922`, genouillères `#26232F`, bottes `#0B0B0E` |
| Personnalité | Protecteur, courageux, loyal, parfois impulsif |
| Langage corporel | Se place entre ses amis et le danger ; menton haut ; mouvements décidés ; regarde loin |
| Interdits | Jamais de sourire dans une scène tragique. Bouche toujours fermée |

## NAYA — l'esprit
| | |
|---|---|
| Rôle | Experte en systèmes, porteuse de l'appareil « Lumen » (hologrammes) |
| Silhouette | Élégante, torse 1,8 × 1,6, hanches plus fines, hauteur 5,8 studs |
| Peau | `#F1CBAE` |
| Cheveux | Argentés `#CDD2E0`, carré long asymétrique avec mèche frontale |
| Veste | Sombre `#16141D`, col asymétrique, bandes roses `#FF5FB0` et filets cyan `#38E8FF` |
| Accessoire | Appareil « Lumen » (main gauche) : boîtier noir, liseré cyan, projette des hologrammes |
| Bas | Pantalon `#1B1A24`, bottes hautes `#0C0C10` |
| Personnalité | Intelligente, observatrice, courageuse, attachée à Léo |
| Langage corporel | Gestes précis, tête légèrement inclinée quand elle analyse, regarde souvent Léo |

## KAËL — le frère
| | |
|---|---|
| Rôle | Meilleur ami de Léo, qu'il considère comme son frère |
| Silhouette | Plus imposante : torse 2,25 × 1,7, bras 1,1, hauteur 6,0 studs |
| Peau | `#8C5B3D` |
| Cheveux | Brun très foncé `#1B1310`, coupe courte dégradée, petite crête |
| Veste | Sombre `#12161D`, épaulières larges `#222833`, bandes cyan `#20D8FF`, gants `#15171C` |
| Bas | Pantalon `#191B22`, bottes renforcées `#0B0C0E` |
| Personnalité | Loyal, protecteur, impulsif, émotionnellement sensible |
| Langage corporel | Poings qui se serrent, épaules en avant, regard méfiant vers l'extérieur |

## Système facial (identique pour les trois)
Visage modélisé sur la face avant de la tête (sourcils, yeux avec reflet, bouche fermée), piloté par des **shape keys** reliées par **drivers** à des propriétés de l'armature (`face_*`), animables en un clic :
`face_brow_worry`, `face_brow_angry`, `face_brow_up`, `face_brow_down`, `face_eyes_wide`, `face_eyes_squint`, `face_blink`, `face_look_x` (−1…1), `face_look_y` (−1…1), `face_mouth_frown`, `face_mouth_tight`, `face_mouth_smile` (**interdit en scène tragique**).

Bibliothèque d'expressions (`cyberpink/anim.py → EXPRESSIONS`) : neutre, inquiétude, incompréhension, concentration, peur_contenue, méfiance, peur, détermination_tristesse, peur_espoir, colère_inquiétude, tristesse, choc.

## Bibliothèque de mouvements (`cyberpink/anim.py`)
respiration (idle procédural), regarder (cible), lever_les_yeux, tenir_appareil, lever_appareil, baisser_la_tête, serrer_les_poings, tendre_la_main, prendre_la_main, pas (déplacement court), se_retourner, tressaillir (secousse).
