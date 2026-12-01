# Jeu d'arène Roblox — Phase 01 : architecture et caméra

Caméra aérienne inclinée à orientation fixe, inspirée de la *sensation* de la caméra de
Zooba (aucune ressource, carte ou élément du jeu original n'est utilisé).

> Ce dossier est indépendant de l'application web Forge (`index.html`, `sw.js`…) qui se
> trouve à la racine du dépôt : rien n'y a été modifié.

## 1. Architecture

```
roblox/
├── default.project.json              Projet Rojo (facultatif : voir §3)
├── src/
│   ├── shared/                       → ReplicatedStorage.Shared
│   │   └── Util/
│   │       ├── Signal.luau           Signal léger (Connect / Once / Fire)
│   │       └── Janitor.luau          Nettoyage groupé (connexions, instances, threads)
│   └── client/
│       ├── ClientMain.client.luau    → StarterPlayerScripts.ClientMain (LocalScript)
│       └── Client/                   → StarterPlayerScripts.Client (Folder)
│           ├── Config/
│           │   ├── CameraConfig.luau         Tous les réglages de la caméra
│           │   ├── CameraConfigSchema.luau   Types et bornes de chaque réglage
│           │   └── InputConfig.luau          Touches / boutons des actions
│           ├── Camera/
│           │   ├── Spring.luau               Ressort amorti analytique
│           │   ├── CameraMath.luau           Orientation, FOV selon l'écran, zone visible
│           │   ├── CameraRig.luau            Logique pure du suivi
│           │   ├── OcclusionSystem.luau      Détection des obstacles (raycasts)
│           │   ├── FadeController.luau       Transparence progressive des obstacles
│           │   └── CameraTuner.luau          Réglage en direct (Studio uniquement)
│           └── Controllers/
│               ├── CharacterTracker.luau     Personnage local (apparition, mort…)
│               ├── CameraController.luau     Applique la caméra à chaque image
│               └── InputController.luau      Visée et actions (préparation du combat)
├── tests/                            Tests hors Roblox (outil de développement)
└── tools/
    ├── StudioTestArena.luau          Arène de test à coller dans la barre de commande
    └── headless-runner/              Petit exécuteur Luau (Rust) pour les tests
```

Principes :

* **Un seul LocalScript** (`ClientMain`) : c'est la racine de composition. Il crée les
  systèmes et leur passe leurs dépendances. Les futurs systèmes client s'y ajoutent.
* **Caméra 100 % client.** Aucun script serveur n'est nécessaire dans cette phase.
* **Logique séparée du moteur.** `CameraRig`, `Spring`, `CameraMath` et `FadeController`
  n'accèdent ni à Workspace ni aux Players : ils sont testés hors Roblox.
* **Contrôles séparés de la caméra.** `InputController` ne dépend pas de
  `CameraController`. Il lit seulement `Workspace.CurrentCamera` pour convertir la visée.
* **Aucune boucle permanente.** Une seule mise à jour par image
  (`RunService:BindToRenderStep`). Toutes les connexions passent par un `Janitor`.
* **Aucune erreur silencieuse.** Une configuration invalide arrête le démarrage avec la
  liste des erreurs. Les conflits (CameraType modifié par un autre script, Shift Lock
  activé, clic pour se déplacer…) produisent un avertissement explicite dans Output.

### Rôle précis de chaque script

| Script | Type | Emplacement Studio | Rôle |
|---|---|---|---|
| `ClientMain` | LocalScript | StarterPlayer › StarterPlayerScripts | Crée et démarre CharacterTracker, CameraController, InputController. |
| `Client` | Folder | StarterPlayer › StarterPlayerScripts | Contient Config, Camera, Controllers. |
| `CameraConfig` | ModuleScript | …› Client › Config | Valeurs réglables de la caméra. |
| `CameraConfigSchema` | ModuleScript | …› Client › Config | Bornes et types, validation, mode Angle/Offset. |
| `InputConfig` | ModuleScript | …› Client › Config | Correspondance entrées → actions, zones mortes. |
| `Spring` | ModuleScript | …› Client › Camera | Ressort exact, indépendant du framerate. |
| `CameraMath` | ModuleScript | …› Client › Camera | Orientation, FOV par format d'écran, zone visible, projection. |
| `CameraRig` | ModuleScript | …› Client › Camera | Suivi : anticipation, ressorts, hauteur, distance de collision. |
| `OcclusionSystem` | ModuleScript | …› Client › Camera | Raycasts et spherecasts : obstacles à estomper ou bloquants. |
| `FadeController` | ModuleScript | …› Client › Camera | Transparence locale progressive avec maintien et restauration. |
| `CameraTuner` | ModuleScript | …› Client › Camera | Attributs de réglage en direct pendant un test Studio. |
| `CharacterTracker` | ModuleScript | …› Client › Controllers | Personnage, Humanoid et HumanoidRootPart courants, avec signaux. |
| `CameraController` | ModuleScript | …› Client › Controllers | Prise de contrôle de la caméra, mise à jour par image, gestion des conflits. |
| `InputController` | ModuleScript | …› Client › Controllers | Direction de visée (souris / stick droit / stick tactile futur) et actions. |
| `Signal` | ModuleScript | ReplicatedStorage › Shared › Util | Événements internes. |
| `Janitor` | ModuleScript | ReplicatedStorage › Shared › Util | Nettoyage des connexions. |

Chaque fichier commence par un commentaire `-- Emplacement : …` qui rappelle sa place exacte.

## 2. Comportement de la caméra

* Vue en trois quarts, au-dessus et derrière le personnage, **orientation fixe**
  (`CameraType = Scriptable`). Le clic droit, la molette, le glisser au doigt et le stick
  droit ne font pas tourner la caméra.
* **Repère écran** : haut de l'écran = nord (−Z), droite = est (+X). Le déplacement par
  défaut de Roblox se fait par rapport à la caméra. Z/W fait donc monter le personnage
  à l'écran, sur PC comme sur mobile.
* **Suivi** : ressort amorti critique sur le HumanoidRootPart, avec une légère
  anticipation dans le sens de la marche (≈ 1,7 stud à 16 studs/s). Le personnage ne
  s'écarte jamais de plus de 8 studs du centre (`Follow.MaxOffset`).
* **Vertical** : suivi plus doux. Pendant un saut, la caméra garde la hauteur du dernier
  appui et ne « sautille » donc pas. Elle suit les escaliers, les rampes et les chutes.
* **Obstacles** :
  * Par défaut, une pièce qui masque le personnage devient **transparente localement**
    (`LocalTransparencyModifier` : rien n'est modifié côté serveur), progressivement,
    avec un délai de maintien anti-clignotement. La perspective ne change pas.
  * **Terrain** et pièces marquées `CameraOcclusion = "Block"` : la caméra se **rapproche
    progressivement** (vitesse et accélération partent de zéro), puis revient en douceur.
* **Écrans** : le FOV vertical s'adapte pour que la largeur visible ne soit jamais
  inférieure à celle du 16:9. Elle est plafonnée au-delà du 21:9, par équité.
* **Réapparition / téléportation** (> 40 studs en une image) : recalage instantané.
* **Mort** : la caméra reste sur la dernière position vivante.

### Attributs pour les cartes (à poser dans Studio)

| Attribut | Où | Effet |
|---|---|---|
| `CameraOcclusion` = `"Fade"` | pièce ou ancêtre | Estompée si elle masque le joueur (défaut). |
| `CameraOcclusion` = `"Block"` | pièce ou ancêtre | La caméra se rapproche au lieu de traverser (plafonds, falaises). |
| `CameraOcclusion` = `"Ignore"` | pièce ou ancêtre | Jamais prise en compte. |
| `CameraFadeGroup` = `true` | Model / Folder | Toutes ses pièces s'estompent ensemble (bâtiment entier). |

Les pièces avec `CanQuery = false`, les pièces quasi invisibles (Transparency ≥ 0,95)
et les personnages (joueurs et PNJ) sont toujours ignorés.

## 3. Installation

### Option A — Rojo (recommandé)

1. Installer Rojo 7 et son plugin Studio.
2. Dans `roblox/` : `rojo serve`, puis « Connect » dans le plugin.
3. Les propriétés de StarterPlayer du §4 sont appliquées automatiquement.
   Rojo ne supprime rien d'autre dans ReplicatedStorage ou StarterPlayerScripts.

### Option B — Copie manuelle dans Studio

1. **ReplicatedStorage** : créer un Folder `Shared`, puis dedans un Folder `Util`.
   Y créer deux **ModuleScripts** `Signal` et `Janitor`, et coller le contenu des fichiers.
2. **StarterPlayer › StarterPlayerScripts** :
   * un **LocalScript** `ClientMain` (contenu de `ClientMain.client.luau`) ;
   * un **Folder** `Client` contenant trois Folders, `Config`, `Camera` et `Controllers`,
     avec un **ModuleScript** par fichier (nom = nom du fichier sans `.luau`).
3. Appliquer les réglages du §4.

⚠️ Les noms doivent être exactement ceux des fichiers : les scripts se trouvent par leur nom.

### Vérification des conflits dans votre place existante

Je n'ai pas accès à votre place Studio. Avant d'installer, vérifiez :

* qu'aucun autre script ne modifie `Workspace.CurrentCamera` (CameraType, CFrame, FieldOfView).
  Si c'est le cas, un avertissement « CameraType a été changé… » apparaîtra dans Output ;
* qu'aucun `CameraScript` ou `PlayerModule` modifié n'a été placé dans StarterPlayerScripts.
  Le `PlayerModule` par défaut est **nécessaire** : il fournit le déplacement clavier, manette
  et joystick tactile ;
* qu'aucun script n'utilise déjà les noms `ClientMain`, `Client` ou `ReplicatedStorage.Shared`.

## 4. Réglages du projet (StarterPlayer)

| Propriété | Valeur | Pourquoi |
|---|---|---|
| `EnableMouseLockOption` | `false` | Le Shift Lock entrerait en conflit avec la visée à la souris. |
| `DevComputerMovementMode` | `KeyboardMouse` | Empêche le « clic pour se déplacer », qui volerait le clic gauche d'attaque. |
| `DevTouchMovementMode` | `DynamicThumbstick` | Joystick flottant à gauche sur mobile. Pas de « toucher pour se déplacer ». |

Si ces réglages ne sont pas appliqués, un avertissement l'indique dans Output au lancement.

**Clavier AZERTY** : les `KeyCode` de Roblox désignent la *position physique* des touches.
ZQSD fonctionne donc sans réglage (Z = `KeyCode.W`). Pour afficher le nom réel d'une
touche à l'écran, utilisez `UserInputService:GetStringForKeyCode()`.

## 5. Configuration de la caméra

Tout se règle dans `Client/Config/CameraConfig`. Correspondance avec le cahier des charges :

| Demandé | Paramètre | Défaut |
|---|---|---|
| Angle d'inclinaison | `Rig.Pitch` (mode `"Angle"`) | 55° |
| Distance | `Rig.Distance` (mode `"Angle"`) | 60 studs |
| Hauteur | `Rig.Height` (mode `"Offset"`) | 49,15 studs |
| Distance horizontale | `Rig.HorizontalDistance` (mode `"Offset"`) | 34,41 studs |
| Champ de vision | `Lens.FieldOfView` (vertical, pour du 16:9) | 40° |
| Vitesse de suivi | `Follow.Frequency` | 2,2 Hz |
| Amortissement | `Follow.DampingRatio` (1 = sans rebond) | 1 |
| Sensibilité du déplacement | `Lead.Time` (anticipation) | 0,25 s |

Hauteur, distance horizontale et angle sont liés : deux suffisent à fixer le troisième.
`Rig.Mode` choisit donc le couple utilisé. `"Angle"` utilise Pitch + Distance, `"Offset"`
utilise Height + HorizontalDistance, et l'angle est alors calculé. Les valeurs par défaut
des deux modes donnent exactement la même caméra.

**Ce que voit le joueur avec les valeurs par défaut** (calculé, écran 16:9) :
caméra à 49 studs de haut, 78 studs de largeur visible au niveau du personnage,
36 studs de sol visibles devant (haut d'écran) et 21 derrière (bas d'écran). Un personnage
de 5 studs occupe environ 11 % de la hauteur de l'écran. Ces valeurs sont un point de
départ **à valider visuellement dans Studio** : voir le réglage en direct ci-dessous.

### Réglage en direct dans Studio

1. Play (F5).
2. Explorer › Players › *votre joueur* › **CameraTuning**.
3. Modifier les attributs (`Rig_Pitch`, `Follow_Frequency`, `Lens_FieldOfView`…).
   Le changement s'applique progressivement. Une valeur invalide est refusée avec un
   message dans Output.
4. Cocher **PrintConfig** : la configuration complète s'affiche dans Output.
   Recopiez-la dans `CameraConfig` : les modifications en direct ne sont **pas** enregistrées.

Désactivable avec `Debug.StudioTuner = false`. Le réglage n'existe jamais en jeu publié.

## 6. Points d'intégration pour la phase combat

* `InputController.ActionStarted` / `ActionEnded` : signaux `(actionName)`
  pour `Attack`, `Ability1`, `Ability2` (voir `InputConfig`).
* `InputController:GetAimDirection()` : direction horizontale unitaire, ou `nil`.
  Source automatique selon le dernier périphérique : souris (PC), stick droit (manette)
  ou stick tactile.
* `InputController:SetVirtualAimStick(Vector2?)`, `PressAction` / `ReleaseAction` :
  points d'entrée pour le futur stick de visée et les boutons tactiles de droite.
* `InputController:GetMoveDirection()` : direction de déplacement (ControlModule).
* `CameraController:SetEnabled(false)` : rend la main (cinématique, spectateur).
  `CameraController:Snap()` : recalage immédiat (début de manche, téléportation scriptée).
* `CharacterTracker.CharacterReady` / `CharacterLost`.

Correspondance des entrées prévue :

| | PC | Manette | Mobile |
|---|---|---|---|
| Déplacement | ZQSD/WASD, flèches | Stick gauche | Joystick à gauche (DynamicThumbstick) |
| Visée | Souris | Stick droit | *Stick à droite : phase combat* |
| Attaque | Clic gauche | R2 | *Bouton : phase combat* |
| Compétence 1 / 2 | E / R | R1 / L1 | *Boutons : phase combat* |

## 7. Tests

### Tests automatiques hors Roblox (exécutés)

```
cd roblox
cargo run --release --manifest-path tools/headless-runner/Cargo.toml -- tests/run.luau
```

L'exécuteur compile la VM Luau officielle (crate `mlua`). Les tests vérifient :

* la **compilation** de tous les scripts du projet ;
* le **vrai code** de `CameraRig`, `Spring`, `CameraMath`, `FadeController` et
  `CameraConfigSchema`, dans une simulation. Le personnage y est simulé à 240 Hz, avec
  des changements de vitesse instantanés (pire cas). Le rendu va de 30 à 240 img/s, et
  `Vector3` est émulé en float32 comme dans Roblox.

Ce qu'ils **ne peuvent pas** vérifier : le rendu, les vrais raycasts, `RunService`, les
entrées, le tactile, les API Roblox (noms, signatures). Seul Studio le peut.

### Tests à faire dans Studio

1. Coller `tools/StudioTestArena.luau` dans la barre de commande (mode Édition).
2. Play, puis vérifier :
   * nord / sud / est / ouest / diagonale : le personnage reste centré, sans tremblement ;
   * arrêt brut, demi-tour, zigzag, cercle : aucune saccade ;
   * murs bas, moyen et haut : estompage progressif, retour à l'opacité en s'éloignant ;
   * bâtiment `FadeGroupBuilding` : il s'estompe d'un bloc ;
   * sous `BlockingCeiling` : la caméra se rapproche en douceur, puis revient ;
   * `InvisibleBarrier` : aucune réaction ;
   * rampe et escaliers : montée douce. Saut : la caméra ne monte pas ;
   * clic droit, molette, Shift : la caméra ne tourne pas et ne zoome pas.
3. Device Emulator (onglet Test) : téléphone, tablette, 4:3, portrait. Joystick tactile
   à gauche, personnage centré.
4. Manette si disponible.
5. Vérifier qu'**Output ne contient aucune erreur**.
