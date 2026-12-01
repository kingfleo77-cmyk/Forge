-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Config/CameraConfig (ModuleScript)
-- Rôle : TOUS les réglages de la caméra d'arène. Aucune autre valeur de réglage
-- n'est codée en dur dans les scripts de caméra.
--
-- Les bornes autorisées de chaque valeur sont définies dans CameraConfigSchema :
-- une valeur hors bornes provoque une erreur explicite au démarrage.
--
-- Réglage en direct dans Studio : pendant un test (Play), sélectionner
-- Players > <votre joueur> > CameraTuning et modifier ses attributs.
-- Cocher l'attribut « PrintConfig » affiche dans Output les valeurs à recopier ici.
--
-- Repère : avec Yaw = 0, la caméra regarde vers -Z. « Nord » (haut de l'écran) = -Z,
-- « Est » (droite de l'écran) = +X.

local CameraConfig = {
	-- Placement de la caméra autour du point suivi.
	Rig = {
		-- "Angle"  : placement décrit par Pitch + Distance.
		-- "Offset" : placement décrit par Height + HorizontalDistance (Pitch est alors déduit).
		Mode = "Angle",

		Pitch = 55, -- Angle d'inclinaison sous l'horizon, en degrés (90 = vue verticale).
		Distance = 60, -- Distance caméra -> point suivi, en studs (mode "Angle").

		Height = 49.15, -- Hauteur au-dessus du point suivi, en studs (mode "Offset").
		HorizontalDistance = 34.41, -- Recul horizontal derrière le point suivi, en studs (mode "Offset").

		Yaw = 0, -- Orientation fixe de la vue, en degrés. Ne change jamais en jeu.
		FocusHeightOffset = 0, -- Décalage vertical du point visé par rapport au HumanoidRootPart.

		-- Vitesse (1/s) à laquelle la caméra rejoint de nouvelles valeurs Pitch/Distance/Yaw/FOV
		-- si elles changent en cours de partie (réglage en direct, effets futurs).
		TransitionSpeed = 4,
	},

	-- Objectif.
	Lens = {
		FieldOfView = 40, -- Champ de vision VERTICAL en degrés, pour l'écran de référence.
		ReferenceAspectRatio = 16 / 9, -- Format pour lequel FieldOfView est réglé.
		-- Sur un écran plus étroit que la référence (4:3, tablette), le FOV vertical est
		-- augmenté pour conserver la même largeur visible. Sur un écran plus large que
		-- MaxAspectRatio, la largeur visible est plafonnée (équité entre joueurs).
		MaxAspectRatio = 21 / 9,
		MinFieldOfView = 20,
		MaxFieldOfView = 70,
	},

	-- Suivi horizontal du personnage (ressort amorti, indépendant du framerate).
	Follow = {
		Frequency = 2.2, -- Vitesse de suivi, en Hz. Plus haut = caméra plus « collée ».
		DampingRatio = 1, -- Amortissement : 1 = critique (aucun dépassement), < 1 = léger rebond.
		MaxOffset = 8, -- Écart horizontal maximal autorisé caméra/personnage, en studs.
		TeleportDistance = 40, -- Déplacement en une image au-delà duquel la caméra se recale instantanément.
		FreezeOnDeath = true, -- À la mort, la caméra reste sur la dernière position vivante.
	},

	-- Anticipation : la caméra se décale légèrement dans le sens du déplacement.
	Lead = {
		Time = 0.25, -- Sensibilité au déplacement : secondes d'anticipation (vitesse x Time).
		MaxDistance = 5, -- Anticipation maximale, en studs.
		Frequency = 1.2, -- Douceur de l'anticipation, en Hz (plus bas = transitions plus douces).
		DampingRatio = 1,
		MinSpeed = 0.5, -- Sous cette vitesse (studs/s), pas d'anticipation (filtre le bruit).
	},

	-- Suivi vertical (relief, escaliers, sauts).
	Vertical = {
		Frequency = 1.6, -- Hz. Plus bas que le suivi horizontal pour ne pas « sautiller ».
		DampingRatio = 1,
		-- En l'air, la caméra garde la hauteur du dernier appui au sol : un saut normal ne la
		-- fait pas monter. Au-delà de cette élévation (studs), elle suit malgré tout.
		MaxAirborneRise = 10,
	},

	-- Obstacles qui BLOQUENT la caméra (Terrain, pièces marquées CameraOcclusion = "Block").
	-- La caméra se rapproche progressivement au lieu de traverser l'obstacle.
	Collision = {
		Enabled = true,
		Radius = 1, -- Rayon de la sphère de détection, en studs.
		MinDistance = 15, -- Distance minimale caméra -> point suivi, en studs.
		PullInFrequency = 3, -- Vitesse de rapprochement quand un obstacle apparaît, en Hz.
		ReleaseFrequency = 0.8, -- Vitesse de retour à la distance normale, en Hz (plus doux).
		MaxIterations = 6, -- Pièces « transparentes » traversées au maximum par lancer.
	},

	-- Obstacles qui MASQUENT le personnage (murs, bâtiments, décor) : rendus transparents
	-- localement (LocalTransparencyModifier), jamais modifiés côté serveur.
	Fade = {
		Enabled = true,
		Transparency = 0.75, -- Transparence ajoutée aux obstacles masquants (0 à 1).
		FadeInTime = 0.15, -- Durée de l'apparition de la transparence, en secondes.
		FadeOutTime = 0.3, -- Durée du retour à l'opacité, en secondes.
		HoldTime = 0.2, -- Délai avant de rendre l'opacité (évite le clignotement en bordure).
		-- Hauteurs (studs, relatives au HumanoidRootPart) des points du personnage testés.
		SampleHeights = { 1.5, 0, -1.5 },
		MaxIterations = 8, -- Obstacles détectés au maximum par point testé.
		IgnoreTransparencyAbove = 0.95, -- Pièces déjà quasi invisibles : ignorées.
	},

	Debug = {
		StudioTuner = true, -- Réglage en direct via attributs (actif uniquement dans Studio).
	},
}

return CameraConfig
