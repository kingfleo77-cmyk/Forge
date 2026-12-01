-- INSTALLATEUR DE LA CAMÉRA D'ARÈNE (Phase 01) — généré depuis roblox/src, ne pas modifier à la main.
-- Usage : Place ouverte dans Studio, en mode Édition (pas en Play) :
--   View > Command Bar, coller TOUT ce fichier, Entrée.
-- Ce que fait l'installateur :
--   1. Vérifie qu'aucune instance du même nom n'existe déjà (sinon il s'arrête sans rien modifier,
--      sauf s'il s'agit d'une installation précédente de ce même installateur, qui est remplacée).
--   2. Liste les autres scripts de la place qui touchent à la caméra (conflits possibles).
--   3. Crée les dossiers et scripts, règle StarterPlayer, crée un point d'annulation (Ctrl+Z).

local ReplicatedStorage = game:GetService("ReplicatedStorage")
local StarterPlayer = game:GetService("StarterPlayer")
local StarterPlayerScripts = StarterPlayer:WaitForChild("StarterPlayerScripts")
local ChangeHistoryService = game:GetService("ChangeHistoryService")
local INSTALL_TAG = "ArenaCameraInstall"

local FILES = {
	{ parent = "ReplicatedStorage/Shared/Util", name = "Signal", class = "ModuleScript", source = [==[
-- Emplacement : ReplicatedStorage/Shared/Util/Signal (ModuleScript)
-- Rôle : signal léger (Connect / Once / Fire / DisconnectAll) pour la communication
-- entre systèmes sans créer d'instances BindableEvent.
--
-- Chaque écouteur est exécuté via task.spawn : une erreur dans un écouteur est
-- affichée dans Output avec sa trace (jamais silencieuse) et n'empêche pas les
-- autres écouteurs de recevoir l'événement.

local Signal = {}
Signal.__index = Signal

local Connection = {}
Connection.__index = Connection

export type Connection = {
	Connected: boolean,
	Disconnect: (self: Connection) -> (),
}

export type Signal = {
	Connect: (self: Signal, handler: (...any) -> ()) -> Connection,
	Once: (self: Signal, handler: (...any) -> ()) -> Connection,
	Fire: (self: Signal, ...any) -> (),
	DisconnectAll: (self: Signal) -> (),
	Destroy: (self: Signal) -> (),
}

function Connection:Disconnect()
	if not self.Connected then
		return
	end
	self.Connected = false
	local handlers = self._signal._handlers
	local index = table.find(handlers, self)
	if index then
		table.remove(handlers, index)
	end
end

function Signal.new(): Signal
	local self = setmetatable({
		_handlers = {},
	}, Signal)
	return (self :: any) :: Signal
end

function Signal:Connect(handler: (...any) -> ()): Connection
	assert(type(handler) == "function", "Signal:Connect attend une fonction")
	local connection = setmetatable({
		Connected = true,
		_signal = self,
		_handler = handler,
	}, Connection)
	table.insert(self._handlers, connection)
	return (connection :: any) :: Connection
end

function Signal:Once(handler: (...any) -> ()): Connection
	assert(type(handler) == "function", "Signal:Once attend une fonction")
	local connection
	connection = self:Connect(function(...)
		connection:Disconnect()
		handler(...)
	end)
	return connection
end

function Signal:Fire(...: any)
	-- Copie : un écouteur peut se déconnecter (ou en connecter un autre) pendant Fire.
	local snapshot = table.clone(self._handlers)
	for _, connection in snapshot do
		if connection.Connected then
			task.spawn(connection._handler, ...)
		end
	end
end

function Signal:DisconnectAll()
	for _, connection in self._handlers do
		connection.Connected = false
	end
	table.clear(self._handlers)
end

Signal.Destroy = Signal.DisconnectAll

return Signal
]==] },
	{ parent = "ReplicatedStorage/Shared/Util", name = "Janitor", class = "ModuleScript", source = [==[
-- Emplacement : ReplicatedStorage/Shared/Util/Janitor (ModuleScript)
-- Rôle : regroupe tout ce qui doit être nettoyé (connexions, instances, fonctions,
-- objets possédant Destroy) et le libère en une fois avec Cleanup().
-- Évite les fuites de connexions lors des réapparitions ou de l'arrêt d'un système.

local Janitor = {}
Janitor.__index = Janitor

export type Janitor = {
	Add: <T>(self: Janitor, item: T, cleanupMethod: string?) -> T,
	Cleanup: (self: Janitor) -> (),
	Destroy: (self: Janitor) -> (),
}

local function cleanItem(item: any, method: string?)
	local itemType = typeof(item)
	if itemType == "function" then
		item()
	elseif itemType == "RBXScriptConnection" then
		item:Disconnect()
	elseif itemType == "Instance" then
		item:Destroy()
	elseif itemType == "thread" then
		if coroutine.status(item) ~= "dead" then
			task.cancel(item)
		end
	elseif itemType == "table" then
		local name = method or (item.Destroy and "Destroy") or (item.Disconnect and "Disconnect")
		if not name or type(item[name]) ~= "function" then
			error(`Janitor : impossible de nettoyer cette table (aucune méthode '{tostring(method or "Destroy/Disconnect")}')`, 2)
		end
		item[name](item)
	else
		error(`Janitor : type non pris en charge '{itemType}'`, 2)
	end
end

function Janitor.new(): Janitor
	return (setmetatable({ _items = {} }, Janitor) :: any) :: Janitor
end

function Janitor:Add<T>(item: T, cleanupMethod: string?): T
	assert(item ~= nil, "Janitor:Add a reçu nil")
	table.insert(self._items, { item = item, method = cleanupMethod })
	return item
end

function Janitor:Cleanup()
	-- Ordre inverse de l'ajout : les dépendances créées en dernier partent en premier.
	local items = self._items
	self._items = {}
	for index = #items, 1, -1 do
		local entry = items[index]
		local ok, err = pcall(cleanItem, entry.item, entry.method)
		if not ok then
			warn(`[Janitor] Échec du nettoyage d'un élément : {err}`)
		end
	end
end

Janitor.Destroy = Janitor.Cleanup

return Janitor
]==] },
	{ parent = "StarterPlayerScripts/Client/Config", name = "CameraConfig", class = "ModuleScript", source = [==[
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
]==] },
	{ parent = "StarterPlayerScripts/Client/Config", name = "CameraConfigSchema", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Config/CameraConfigSchema (ModuleScript)
-- Rôle : décrit le type et les bornes de chaque réglage de CameraConfig.
-- Utilisé par la validation au démarrage et par le réglage en direct dans Studio
-- (une seule source de vérité : impossible d'oublier de valider un nouveau paramètre).

export type Entry = {
	path: string,
	kind: "number" | "boolean" | "enum" | "numberList",
	min: number?,
	max: number?,
	values: { string }?,
}

local ENTRIES: { Entry } = {
	{ path = "Rig.Mode", kind = "enum", values = { "Angle", "Offset" } },
	{ path = "Rig.Pitch", kind = "number", min = 10, max = 89 },
	{ path = "Rig.Distance", kind = "number", min = 5, max = 500 },
	{ path = "Rig.Height", kind = "number", min = 1, max = 500 },
	{ path = "Rig.HorizontalDistance", kind = "number", min = 0, max = 500 },
	{ path = "Rig.Yaw", kind = "number", min = -360, max = 360 },
	{ path = "Rig.FocusHeightOffset", kind = "number", min = -20, max = 20 },
	{ path = "Rig.TransitionSpeed", kind = "number", min = 0.1, max = 100 },

	{ path = "Lens.FieldOfView", kind = "number", min = 5, max = 110 },
	{ path = "Lens.ReferenceAspectRatio", kind = "number", min = 0.5, max = 4 },
	{ path = "Lens.MaxAspectRatio", kind = "number", min = 0.5, max = 5 },
	{ path = "Lens.MinFieldOfView", kind = "number", min = 1, max = 120 },
	{ path = "Lens.MaxFieldOfView", kind = "number", min = 1, max = 120 },

	{ path = "Follow.Frequency", kind = "number", min = 0.1, max = 30 },
	{ path = "Follow.DampingRatio", kind = "number", min = 0.3, max = 3 },
	{ path = "Follow.MaxOffset", kind = "number", min = 0.5, max = 100 },
	{ path = "Follow.TeleportDistance", kind = "number", min = 5, max = 10000 },
	{ path = "Follow.FreezeOnDeath", kind = "boolean" },

	{ path = "Lead.Time", kind = "number", min = 0, max = 2 },
	{ path = "Lead.MaxDistance", kind = "number", min = 0, max = 50 },
	{ path = "Lead.Frequency", kind = "number", min = 0.1, max = 30 },
	{ path = "Lead.DampingRatio", kind = "number", min = 0.3, max = 3 },
	{ path = "Lead.MinSpeed", kind = "number", min = 0, max = 50 },

	{ path = "Vertical.Frequency", kind = "number", min = 0.1, max = 30 },
	{ path = "Vertical.DampingRatio", kind = "number", min = 0.3, max = 3 },
	{ path = "Vertical.MaxAirborneRise", kind = "number", min = 0, max = 200 },

	{ path = "Collision.Enabled", kind = "boolean" },
	{ path = "Collision.Radius", kind = "number", min = 0.05, max = 10 },
	{ path = "Collision.MinDistance", kind = "number", min = 1, max = 500 },
	{ path = "Collision.PullInFrequency", kind = "number", min = 0.1, max = 30 },
	{ path = "Collision.ReleaseFrequency", kind = "number", min = 0.1, max = 30 },
	{ path = "Collision.MaxIterations", kind = "number", min = 1, max = 32 },

	{ path = "Fade.Enabled", kind = "boolean" },
	{ path = "Fade.Transparency", kind = "number", min = 0, max = 1 },
	{ path = "Fade.FadeInTime", kind = "number", min = 0.01, max = 5 },
	{ path = "Fade.FadeOutTime", kind = "number", min = 0.01, max = 5 },
	{ path = "Fade.HoldTime", kind = "number", min = 0, max = 5 },
	{ path = "Fade.SampleHeights", kind = "numberList", min = -20, max = 20 },
	{ path = "Fade.MaxIterations", kind = "number", min = 1, max = 32 },
	{ path = "Fade.IgnoreTransparencyAbove", kind = "number", min = 0, max = 1 },

	{ path = "Debug.StudioTuner", kind = "boolean" },
}

local INTEGER_PATHS = {
	["Collision.MaxIterations"] = true,
	["Fade.MaxIterations"] = true,
}

local Schema = {}
Schema.Entries = ENTRIES

local function splitPath(path: string): { string }
	return string.split(path, ".")
end

function Schema.get(config: any, path: string): any
	local node = config
	for _, key in splitPath(path) do
		if type(node) ~= "table" then
			return nil
		end
		node = node[key]
	end
	return node
end

function Schema.set(config: any, path: string, value: any)
	local keys = splitPath(path)
	local node = config
	for index = 1, #keys - 1 do
		node = node[keys[index]]
		assert(type(node) == "table", `CameraConfigSchema.set : section introuvable pour '{path}'`)
	end
	node[keys[#keys]] = value
end

function Schema.findEntry(path: string): Entry?
	for _, entry in ENTRIES do
		if entry.path == path then
			return entry
		end
	end
	return nil
end

local function isFiniteNumber(value: any): boolean
	return type(value) == "number" and value == value and value ~= math.huge and value ~= -math.huge
end

-- Vérifie une valeur isolée. Retourne un message d'erreur ou nil.
function Schema.checkValue(entry: Entry, value: any): string?
	if entry.kind == "boolean" then
		if type(value) ~= "boolean" then
			return `{entry.path} doit être true ou false (reçu : {tostring(value)})`
		end
	elseif entry.kind == "enum" then
		if type(value) ~= "string" or not table.find(entry.values :: { string }, value) then
			return `{entry.path} doit valoir {table.concat(entry.values :: { string }, " ou ")} (reçu : {tostring(value)})`
		end
	elseif entry.kind == "number" then
		if not isFiniteNumber(value) then
			return `{entry.path} doit être un nombre fini (reçu : {tostring(value)})`
		end
		if value < (entry.min :: number) or value > (entry.max :: number) then
			return `{entry.path} = {value} hors bornes [{entry.min}, {entry.max}]`
		end
		if INTEGER_PATHS[entry.path] and value % 1 ~= 0 then
			return `{entry.path} doit être un entier (reçu : {value})`
		end
	elseif entry.kind == "numberList" then
		if type(value) ~= "table" or #value == 0 then
			return `{entry.path} doit être une liste non vide de nombres`
		end
		for index, item in value do
			if type(index) ~= "number" or not isFiniteNumber(item) then
				return `{entry.path} contient une valeur invalide à l'index {tostring(index)}`
			end
			if item < (entry.min :: number) or item > (entry.max :: number) then
				return `{entry.path}[{index}] = {item} hors bornes [{entry.min}, {entry.max}]`
			end
		end
	end
	return nil
end

-- Calcule l'angle (degrés) et la distance effectifs du placement, quel que soit le mode.
function Schema.resolveRig(config: any): (number, number)
	local rig = config.Rig
	if rig.Mode == "Offset" then
		local distance = math.sqrt(rig.Height * rig.Height + rig.HorizontalDistance * rig.HorizontalDistance)
		local pitch = math.deg(math.atan2(rig.Height, rig.HorizontalDistance))
		return pitch, distance
	end
	return rig.Pitch, rig.Distance
end

-- Valide toute la configuration. Retourne la liste des erreurs (vide si tout est correct).
function Schema.validate(config: any): { string }
	local errors = {}
	if type(config) ~= "table" then
		return { "CameraConfig doit être une table" }
	end

	for _, entry in ENTRIES do
		local message = Schema.checkValue(entry, Schema.get(config, entry.path))
		if message then
			table.insert(errors, message)
		end
	end
	if #errors > 0 then
		return errors
	end

	-- Contraintes entre paramètres.
	local lens = config.Lens
	if lens.MinFieldOfView > lens.MaxFieldOfView then
		table.insert(errors, "Lens.MinFieldOfView doit être <= Lens.MaxFieldOfView")
	end
	if lens.FieldOfView < lens.MinFieldOfView or lens.FieldOfView > lens.MaxFieldOfView then
		table.insert(errors, "Lens.FieldOfView doit être compris entre Lens.MinFieldOfView et Lens.MaxFieldOfView")
	end
	if lens.MaxAspectRatio < lens.ReferenceAspectRatio then
		table.insert(errors, "Lens.MaxAspectRatio doit être >= Lens.ReferenceAspectRatio")
	end

	local pitch, distance = Schema.resolveRig(config)
	if pitch < 10 or pitch > 89 then
		table.insert(
			errors,
			`Rig (mode Offset) : l'angle déduit de Height/HorizontalDistance vaut {string.format("%.1f", pitch)}°, il doit être entre 10° et 89°`
		)
	end
	if config.Collision.MinDistance >= distance then
		table.insert(
			errors,
			`Collision.MinDistance ({config.Collision.MinDistance}) doit être inférieure à la distance de la caméra ({string.format("%.1f", distance)})`
		)
	end
	if config.Follow.TeleportDistance <= config.Follow.MaxOffset then
		table.insert(errors, "Follow.TeleportDistance doit être supérieure à Follow.MaxOffset")
	end

	return errors
end

function Schema.deepCopy<T>(value: T): T
	if type(value) ~= "table" then
		return value
	end
	local copy = {}
	for key, item in value :: any do
		copy[key] = Schema.deepCopy(item)
	end
	return (copy :: any) :: T
end

return Schema
]==] },
	{ parent = "StarterPlayerScripts/Client/Config", name = "InputConfig", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Config/InputConfig (ModuleScript)
-- Rôle : correspondance entre les entrées physiques et les actions du jeu.
--
-- Déplacement : assuré par le module de contrôle par défaut de Roblox (ControlModule) :
--   clavier (WASD / flèches), stick gauche de la manette, joystick tactile à gauche.
--   Les KeyCode Roblox désignent la POSITION physique de la touche : sur un clavier AZERTY,
--   Enum.KeyCode.W correspond à la touche « Z ». ZQSD fonctionne donc sans réglage.
--   Pour afficher le nom réel d'une touche, utiliser UserInputService:GetStringForKeyCode().
--
-- Actions : déclarées ici, émises par InputController (signaux ActionStarted / ActionEnded).
-- Aucun système de combat ne les écoute encore : ce sera la phase suivante.

local InputConfig = {
	Actions = {
		Attack = { Enum.UserInputType.MouseButton1, Enum.KeyCode.ButtonR2 },
		Ability1 = { Enum.KeyCode.E, Enum.KeyCode.ButtonR1 },
		Ability2 = { Enum.KeyCode.R, Enum.KeyCode.ButtonL1 },
	},

	Aim = {
		-- Zone morte du stick droit de la manette (0 à 1).
		GamepadDeadZone = 0.2,
		-- Zone morte du futur stick de visée tactile (0 à 1).
		VirtualStickDeadZone = 0.15,
	},
}

return InputConfig
]==] },
	{ parent = "StarterPlayerScripts/Client/Camera", name = "CameraMath", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Camera/CameraMath (ModuleScript)
-- Rôle : calculs géométriques purs de la caméra (orientation, champ de vision selon le
-- format d'écran, zone de sol visible). Aucun accès au moteur : testable hors Roblox.

local CameraMath = {}

-- Direction de visée (unitaire) pour un lacet (yaw) et une inclinaison (pitch) en degrés.
-- Yaw = 0 : la caméra regarde vers -Z. Pitch = angle sous l'horizon.
-- Identique au LookVector de CFrame.fromEulerAnglesYXZ(-pitch, yaw, 0).
function CameraMath.lookVector(yawDegrees: number, pitchDegrees: number): Vector3
	local yaw = math.rad(yawDegrees)
	local pitch = math.rad(pitchDegrees)
	local cosPitch = math.cos(pitch)
	return Vector3.new(-math.sin(yaw) * cosPitch, -math.sin(pitch), -math.cos(yaw) * cosPitch)
end

local function verticalToHorizontal(verticalDegrees: number, aspect: number): number
	return math.deg(2 * math.atan(math.tan(math.rad(verticalDegrees) / 2) * aspect))
end

local function horizontalToVertical(horizontalDegrees: number, aspect: number): number
	return math.deg(2 * math.atan(math.tan(math.rad(horizontalDegrees) / 2) / aspect))
end

CameraMath.verticalToHorizontal = verticalToHorizontal
CameraMath.horizontalToVertical = horizontalToVertical

-- Champ de vision vertical à appliquer pour un format d'écran donné.
--  * Écran plus étroit que la référence : la largeur visible de référence est conservée
--    (le FOV vertical augmente), personne ne perd de vision latérale.
--  * Écran entre la référence et MaxAspectRatio : FOV vertical inchangé (plus large = un peu plus de vision).
--  * Écran plus large que MaxAspectRatio : largeur visible plafonnée.
function CameraMath.verticalFieldOfView(lens: any, aspect: number): number
	local base = lens.FieldOfView
	local fov = base
	if aspect ~= aspect or aspect <= 0 then
		return math.clamp(base, lens.MinFieldOfView, lens.MaxFieldOfView)
	end
	if aspect < lens.ReferenceAspectRatio then
		fov = horizontalToVertical(verticalToHorizontal(base, lens.ReferenceAspectRatio), aspect)
	elseif aspect > lens.MaxAspectRatio then
		fov = horizontalToVertical(verticalToHorizontal(base, lens.MaxAspectRatio), aspect)
	end
	return math.clamp(fov, lens.MinFieldOfView, lens.MaxFieldOfView)
end

export type Framing = {
	height: number, -- hauteur de la caméra au-dessus du point suivi
	horizontalDistance: number, -- recul horizontal
	groundAhead: number?, -- sol visible devant le personnage (haut de l'écran), nil si l'horizon est visible
	groundBehind: number, -- sol visible derrière le personnage (bas de l'écran)
	widthAtFocus: number, -- largeur visible à hauteur du personnage
	heightAtFocus: number, -- hauteur d'image (perpendiculaire à la visée) au point suivi
}

-- Zone visible sur un sol plat à la hauteur du point suivi. Sert à choisir les réglages
-- en connaissant précisément ce que le joueur voit (portées, distance des ennemis).
function CameraMath.framing(pitchDegrees: number, distance: number, verticalFov: number, aspect: number): Framing
	local pitch = math.rad(pitchDegrees)
	local halfV = math.rad(verticalFov) / 2
	local height = distance * math.sin(pitch)
	local horizontal = distance * math.cos(pitch)

	local groundAhead: number? = nil
	if pitch - halfV > 1e-3 then
		groundAhead = height / math.tan(pitch - halfV) - horizontal
	end
	local groundBehind = horizontal - height / math.tan(math.min(pitch + halfV, math.rad(89.999)))

	local heightAtFocus = 2 * distance * math.tan(halfV)
	return {
		height = height,
		horizontalDistance = horizontal,
		groundAhead = groundAhead,
		groundBehind = groundBehind,
		widthAtFocus = heightAtFocus * aspect,
		heightAtFocus = heightAtFocus,
	}
end

-- Projette un point du monde à l'écran (coordonnées normalisées -1..1, 0 = centre).
-- Utilisé pour vérifier que le personnage reste dans la zone centrale.
function CameraMath.projectToScreen(
	cameraPosition: Vector3,
	look: Vector3,
	verticalFov: number,
	aspect: number,
	point: Vector3
): (number, number)
	local worldUp = Vector3.new(0, 1, 0)
	local right = look:Cross(worldUp).Unit
	local up = right:Cross(look).Unit
	local relative = point - cameraPosition
	local depth = relative:Dot(look)
	local tanHalfV = math.tan(math.rad(verticalFov) / 2)
	local x = relative:Dot(right) / (depth * tanHalfV * aspect)
	local y = relative:Dot(up) / (depth * tanHalfV)
	return x, y
end

return CameraMath
]==] },
	{ parent = "StarterPlayerScripts/Client/Camera", name = "CameraRig", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Camera/CameraRig (ModuleScript)
-- Rôle : logique PURE du suivi (aucun accès à Workspace, aux Players ou au rendu).
-- Reçoit à chaque image l'état du personnage, calcule le point suivi, l'orientation,
-- la distance et le champ de vision. CameraController applique ensuite le résultat.
--
-- Étapes par image :
--   1. Update(dt, sample, aspect)       -> point suivi, orientation, FOV, distance voulue
--   2. (CameraController interroge le monde : obstacles bloquants éventuels)
--   3. ResolveDistance(dt, obstruction) -> distance finale et position de la caméra

local Config = script.Parent.Parent.Config
local Schema = require(Config.CameraConfigSchema)
local Spring = require(script.Parent.Spring)
local CameraMath = require(script.Parent.CameraMath)

local CameraRig = {}
CameraRig.__index = CameraRig

export type Sample = {
	position: Vector3, -- position du HumanoidRootPart
	velocity: Vector3, -- vitesse linéaire du HumanoidRootPart
	grounded: boolean, -- true si le Humanoid est au sol
}

local ZERO = Vector3.new(0, 0, 0)

local function flatten(vector: Vector3): Vector3
	return Vector3.new(vector.X, 0, vector.Z)
end

-- Interpolation d'angle par le chemin le plus court (degrés).
local function approachAngle(current: number, target: number, speed: number, dt: number): number
	local delta = ((target - current + 180) % 360) - 180
	return current + delta * (1 - math.exp(-speed * dt))
end

function CameraRig.new(config: any)
	local self = setmetatable({}, CameraRig)
	self._config = config

	self._focusSpring = Spring.new(ZERO, ZERO, config.Follow.Frequency, config.Follow.DampingRatio)
	self._leadSpring = Spring.new(ZERO, ZERO, config.Lead.Frequency, config.Lead.DampingRatio)
	self._verticalSpring = Spring.new(0, 0, config.Vertical.Frequency, config.Vertical.DampingRatio)
	-- Distance réelle (rapprochement en cas d'obstacle bloquant). La cible d'obstruction est
	-- d'abord lissée, puis suivie par un ressort critique : vitesse ET accélération partent de
	-- zéro quand un obstacle apparaît d'un coup (pas de « coup de zoom »), sans dépassement.
	self._distanceTarget = 0
	self._distanceSpring = Spring.new(0, 0, config.Collision.PullInFrequency, 1)

	self._hasTarget = false
	self._lastTargetPosition = ZERO
	self._groundY = 0

	local pitch, distance = Schema.resolveRig(config)
	self.Pitch = pitch
	self.Yaw = config.Rig.Yaw
	self.DesiredDistance = distance
	self.Distance = distance
	self._distanceTarget = distance
	self._distanceSpring:Reset(distance, 0)
	self.FieldOfView = config.Lens.FieldOfView
	self.Focus = ZERO
	self.LookVector = CameraMath.lookVector(self.Yaw, self.Pitch)
	self.CameraPosition = self.Focus - self.LookVector * self.Distance
	return self
end

function CameraRig:HasTarget(): boolean
	return self._hasTarget
end

-- Recale instantanément la caméra sur la cible (apparition, réapparition, téléportation).
function CameraRig:Snap(sample: Sample, aspect: number)
	local config = self._config
	local position = sample.position
	self._hasTarget = true
	self._lastTargetPosition = position
	self._groundY = position.Y

	local flat = flatten(position)
	self._focusSpring:Reset(flat, ZERO)
	self._leadSpring:Reset(ZERO, ZERO)
	self._verticalSpring:Reset(position.Y + config.Rig.FocusHeightOffset, 0)

	local pitch, distance = Schema.resolveRig(config)
	self.Pitch = pitch
	self.Yaw = config.Rig.Yaw
	self.DesiredDistance = distance
	self.Distance = distance
	self._distanceTarget = distance
	self._distanceSpring:Reset(distance, 0)
	self.FieldOfView = CameraMath.verticalFieldOfView(config.Lens, aspect)
	self.LookVector = CameraMath.lookVector(self.Yaw, self.Pitch)
	self.Focus = Vector3.new(flat.X, position.Y + config.Rig.FocusHeightOffset, flat.Z)
	self.CameraPosition = self.Focus - self.LookVector * self.Distance
end

-- Si un paramètre de placement change en cours de partie, la caméra le rejoint en douceur.
function CameraRig:_updateRigParameters(dt: number, aspect: number)
	local config = self._config
	local speed = config.Rig.TransitionSpeed
	local targetPitch, targetDistance = Schema.resolveRig(config)
	self.Pitch = Spring.approach(self.Pitch, targetPitch, speed, dt)
	self.DesiredDistance = Spring.approach(self.DesiredDistance, targetDistance, speed, dt)
	self.Yaw = approachAngle(self.Yaw, config.Rig.Yaw, speed, dt)
	self.FieldOfView =
		Spring.approach(self.FieldOfView, CameraMath.verticalFieldOfView(config.Lens, aspect), speed, dt)
	self.LookVector = CameraMath.lookVector(self.Yaw, self.Pitch)
end

-- Hauteur de référence : celle du dernier appui au sol pendant un saut.
function CameraRig:_updateGroundHeight(sample: Sample)
	local y = sample.position.Y
	if sample.grounded then
		self._groundY = y
	elseif y < self._groundY then
		-- Chute (rebord, trou) : on suit vers le bas.
		self._groundY = y
	else
		local maxRise = self._config.Vertical.MaxAirborneRise
		if y - self._groundY > maxRise then
			self._groundY = y - maxRise
		end
	end
end

function CameraRig:_leadTarget(velocity: Vector3): Vector3
	local lead = self._config.Lead
	local flatVelocity = flatten(velocity)
	local speed = flatVelocity.Magnitude
	if speed < lead.MinSpeed or speed < 1e-6 then
		return ZERO
	end
	local offset = flatVelocity * lead.Time
	local length = offset.Magnitude
	if length > lead.MaxDistance then
		offset = offset * (lead.MaxDistance / length)
	end
	return offset
end

-- sample peut être nil (pas de personnage) : la caméra reste alors immobile.
function CameraRig:Update(dt: number, sample: Sample?, aspect: number)
	if dt <= 0 then
		return
	end
	local config = self._config

	if sample == nil then
		if self._hasTarget then
			self:_updateRigParameters(dt, aspect)
		end
		return
	end

	local position = sample.position
	if not self._hasTarget or (position - self._lastTargetPosition).Magnitude > config.Follow.TeleportDistance then
		self:Snap(sample, aspect)
		return
	end
	self._lastTargetPosition = position

	self:_updateRigParameters(dt, aspect)
	self:_updateGroundHeight(sample)

	-- Les paramètres des ressorts sont relus à chaque image (réglage en direct possible).
	local focusSpring, leadSpring, verticalSpring = self._focusSpring, self._leadSpring, self._verticalSpring
	focusSpring.Frequency, focusSpring.DampingRatio = config.Follow.Frequency, config.Follow.DampingRatio
	leadSpring.Frequency, leadSpring.DampingRatio = config.Lead.Frequency, config.Lead.DampingRatio
	verticalSpring.Frequency, verticalSpring.DampingRatio = config.Vertical.Frequency, config.Vertical.DampingRatio

	local lead = leadSpring:Step(self:_leadTarget(sample.velocity), dt)
	local flatPosition = flatten(position)
	local focus = focusSpring:Step(flatPosition + lead, dt)

	-- Garde-fou : le personnage ne sort jamais de la zone centrale, même à très grande vitesse.
	local offset = focus - flatPosition
	local offsetLength = offset.Magnitude
	local maxOffset = config.Follow.MaxOffset
	if offsetLength > maxOffset then
		focus = flatPosition + offset * (maxOffset / offsetLength)
		focusSpring:SetState(focus, flatten(sample.velocity))
	end

	local y = verticalSpring:Step(self._groundY + config.Rig.FocusHeightOffset, dt)
	self.Focus = Vector3.new(focus.X, y, focus.Z)
end

-- obstruction : distance (depuis le point suivi) du premier obstacle bloquant, ou nil.
function CameraRig:ResolveDistance(dt: number, obstruction: number?): number
	local collision = self._config.Collision
	local desired = self.DesiredDistance
	local target = desired
	if obstruction ~= nil then
		target = math.clamp(obstruction, math.min(collision.MinDistance, desired), desired)
	end

	if dt > 0 then
		local filterFrequency = if target < self._distanceTarget
			then collision.PullInFrequency
			else collision.ReleaseFrequency
		self._distanceTarget = Spring.approach(self._distanceTarget, target, 2 * math.pi * filterFrequency, dt)

		local spring = self._distanceSpring
		spring.Frequency = if self._distanceTarget < self.Distance
			then collision.PullInFrequency
			else collision.ReleaseFrequency
		local distance = spring:Step(self._distanceTarget, dt)
		if distance > desired then
			-- Jamais au-delà de la distance voulue (pas de rebond vers l'extérieur).
			spring:SetState(desired, 0)
			distance = desired
		end
		self.Distance = distance
	end
	self.CameraPosition = self.Focus - self.LookVector * self.Distance
	return self.Distance
end

return CameraRig
]==] },
	{ parent = "StarterPlayerScripts/Client/Camera", name = "CameraTuner", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Camera/CameraTuner (ModuleScript)
-- Rôle : réglage EN DIRECT de la caméra pendant un test dans Roblox Studio.
-- N'est jamais actif en jeu publié (CameraController ne le crée que si RunService:IsStudio()).
--
-- Utilisation :
--   1. Lancer Play dans Studio.
--   2. Explorer > Players > <votre joueur> > CameraTuning.
--   3. Modifier les attributs (ex. Rig_Pitch, Follow_Frequency) : effet immédiat et progressif.
--   4. Cocher PrintConfig : la configuration complète s'affiche dans Output, prête à être
--      recopiée dans CameraConfig. (Les modifications ne sont PAS enregistrées automatiquement.)
-- Une valeur invalide est refusée avec un message dans Output et l'attribut est rétabli.

local CameraConfigSchema = require(script.Parent.Parent.Config.CameraConfigSchema)

local FOLDER_NAME = "CameraTuning"
local PRINT_ATTRIBUTE = "PrintConfig"

local CameraTuner = {}
CameraTuner.__index = CameraTuner

local function attributeName(path: string): string
	return (string.gsub(path, "%.", "_"))
end

local function formatValue(value: any): string
	if type(value) == "number" then
		if value % 1 == 0 then
			return tostring(value)
		end
		return string.format("%.6g", value)
	elseif type(value) == "string" then
		return string.format("%q", value)
	elseif type(value) == "table" then
		local items = {}
		for _, item in value do
			table.insert(items, formatValue(item))
		end
		return "{ " .. table.concat(items, ", ") .. " }"
	end
	return tostring(value)
end

-- Produit un texte Luau reprenant toutes les sections, dans l'ordre du schéma.
local function serialize(config: any): string
	local lines = { "local CameraConfig = {" }
	local currentSection = nil
	for _, entry in CameraConfigSchema.Entries do
		local section, key = string.match(entry.path, "^(%w+)%.(%w+)$")
		if section ~= currentSection then
			if currentSection then
				table.insert(lines, "\t},")
			end
			table.insert(lines, `\t{section} = \{`)
			currentSection = section
		end
		table.insert(lines, `\t\t{key} = {formatValue(CameraConfigSchema.get(config, entry.path))},`)
	end
	table.insert(lines, "\t},")
	table.insert(lines, "}")
	return table.concat(lines, "\n")
end

function CameraTuner.new(config: any, player: Player)
	local self = setmetatable({}, CameraTuner)
	self._config = config
	self._suppress = false

	local folder = Instance.new("Configuration")
	folder.Name = FOLDER_NAME
	self._folder = folder

	for _, entry in CameraConfigSchema.Entries do
		-- Les listes ne sont pas représentables en attribut : à modifier dans CameraConfig.
		if entry.kind ~= "numberList" then
			folder:SetAttribute(attributeName(entry.path), CameraConfigSchema.get(config, entry.path))
		end
	end
	folder:SetAttribute(PRINT_ATTRIBUTE, false)

	self._connection = folder.AttributeChanged:Connect(function(name)
		self:_onAttributeChanged(name)
	end)
	folder.Parent = player
	print(`[ArenaCamera] Réglage en direct disponible : Players > {player.Name} > {FOLDER_NAME}`)
	return self
end

function CameraTuner:_revert(name: string, value: any)
	self._suppress = true
	self._folder:SetAttribute(name, value)
	self._suppress = false
end

function CameraTuner:_onAttributeChanged(name: string)
	if self._suppress then
		return
	end
	local folder = self._folder

	if name == PRINT_ATTRIBUTE then
		if folder:GetAttribute(PRINT_ATTRIBUTE) == true then
			print("[ArenaCamera] Configuration actuelle (à recopier dans CameraConfig) :\n" .. serialize(self._config))
			self:_revert(PRINT_ATTRIBUTE, false)
		end
		return
	end

	local path = string.gsub(name, "_", ".")
	local entry = CameraConfigSchema.findEntry(path)
	if not entry then
		return -- Attribut ajouté à la main, sans rapport avec la configuration.
	end

	local previous = CameraConfigSchema.get(self._config, path)
	local value = folder:GetAttribute(name)
	local problem = CameraConfigSchema.checkValue(entry, value)
	if not problem then
		CameraConfigSchema.set(self._config, path, value)
		local errors = CameraConfigSchema.validate(self._config)
		if #errors > 0 then
			problem = table.concat(errors, " ; ")
			CameraConfigSchema.set(self._config, path, previous)
		end
	end

	if problem then
		warn(`[ArenaCamera] Réglage refusé : {problem}`)
		self:_revert(name, previous)
	end
end

function CameraTuner:Destroy()
	self._connection:Disconnect()
	self._folder:Destroy()
end

return CameraTuner
]==] },
	{ parent = "StarterPlayerScripts/Client/Camera", name = "FadeController", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Camera/FadeController (ModuleScript)
-- Rôle : rend progressivement transparents (puis opaques) les obstacles qui masquent le
-- personnage. Utilise LocalTransparencyModifier : effet purement local au client, la
-- propriété Transparency des pièces n'est jamais modifiée.
--
-- Ne fait aucun lancer de rayon : OcclusionSystem lui signale les obstacles détectés.

local FadeController = {}
FadeController.__index = FadeController

type Entry = {
	parts: { BasePart },
	originals: { [BasePart]: number },
	alpha: number,
	applied: number,
	lastSeen: number,
}

function FadeController.new(config: any)
	local self = setmetatable({}, FadeController)
	self._config = config
	self._entries = {} :: { [any]: Entry }
	self._count = 0
	return self
end

-- key   : instance représentant l'obstacle (la pièce, ou le Model portant CameraFadeGroup).
-- parts : fonction qui renvoie les pièces à estomper (appelée une seule fois par obstacle).
function FadeController:MarkOccluding(key: any, getParts: () -> { BasePart }, now: number)
	local entry = self._entries[key]
	if entry then
		entry.lastSeen = now
		return
	end
	local parts = getParts()
	local originals = {}
	for _, part in parts do
		originals[part] = part.LocalTransparencyModifier
	end
	self._entries[key] = {
		parts = parts,
		originals = originals,
		alpha = 0,
		applied = -1,
		lastSeen = now,
	}
	self._count += 1
end

local function apply(entry: Entry)
	local alpha = entry.alpha
	for _, part in entry.parts do
		if part.Parent ~= nil then
			part.LocalTransparencyModifier = math.max(entry.originals[part], alpha)
		end
	end
	entry.applied = alpha
end

local function restore(entry: Entry)
	for _, part in entry.parts do
		if part.Parent ~= nil then
			part.LocalTransparencyModifier = entry.originals[part]
		end
	end
end

function FadeController:Update(dt: number, now: number)
	local fade = self._config.Fade
	local maxAlpha = fade.Transparency
	local fadeInRate = maxAlpha / fade.FadeInTime
	local fadeOutRate = math.max(maxAlpha, 0.01) / fade.FadeOutTime

	for key, entry in self._entries do
		local occluding = fade.Enabled and (now - entry.lastSeen) <= fade.HoldTime
		local target = if occluding then maxAlpha else 0

		if entry.alpha < target then
			entry.alpha = math.min(target, entry.alpha + fadeInRate * dt)
		elseif entry.alpha > target then
			entry.alpha = math.max(target, entry.alpha - fadeOutRate * dt)
		end

		if entry.alpha <= 0 and not occluding then
			restore(entry)
			self._entries[key] = nil
			self._count -= 1
		elseif entry.alpha ~= entry.applied then
			apply(entry)
		end
	end
end

function FadeController:IsFaded(key: any): boolean
	return self._entries[key] ~= nil
end

function FadeController:GetFadedCount(): number
	return self._count
end

-- Rend immédiatement leur opacité d'origine à toutes les pièces (arrêt de la caméra).
function FadeController:RestoreAll()
	for _, entry in self._entries do
		restore(entry)
	end
	table.clear(self._entries)
	self._count = 0
end

return FadeController
]==] },
	{ parent = "StarterPlayerScripts/Client/Camera", name = "OcclusionSystem", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Camera/OcclusionSystem (ModuleScript)
-- Rôle : détecte les obstacles entre la caméra et le personnage.
--
-- Deux comportements, choisis par obstacle :
--   * "Fade"  (défaut pour les pièces) : l'obstacle devient transparent localement.
--             La perspective ne change pas : idéal pour un jeu compétitif.
--   * "Block" (Terrain, ou attribut CameraOcclusion = "Block") : la caméra se rapproche
--             progressivement pour ne pas traverser l'obstacle (plafonds, falaises).
--   * "Ignore" (attribut CameraOcclusion = "Ignore", personnages, pièces invisibles).
--
-- Attributs reconnus (sur la pièce ou sur un de ses ancêtres, le plus proche l'emporte) :
--   CameraOcclusion : "Fade" | "Block" | "Ignore"
--   CameraFadeGroup : true -> toutes les pièces de cet ancêtre s'estompent ensemble
--                     (un bâtiment entier plutôt qu'une pièce isolée).
-- Les pièces avec CanQuery = false ne sont jamais détectées.

local Workspace = game:GetService("Workspace")

local FadeController = require(script.Parent.FadeController)

local OcclusionSystem = {}
OcclusionSystem.__index = OcclusionSystem

local VALID_MODES = { Fade = true, Block = true, Ignore = true }

type Classification = {
	mode: string, -- "Fade" | "Block" | "Ignore"
	fadeKey: Instance?, -- pièce ou groupe à estomper
	filter: Instance?, -- instance à exclure des lancers suivants (modèle entier d'un personnage)
}

function OcclusionSystem.new(config: any)
	local self = setmetatable({}, OcclusionSystem)
	self._config = config
	self._fade = FadeController.new(config)
	self._params = RaycastParams.new()
	self._params.FilterType = Enum.RaycastFilterType.Exclude
	self._params.IgnoreWater = true
	self._groupParts = setmetatable({}, { __mode = "k" }) :: { [Instance]: { BasePart } }
	self._warnedInstances = setmetatable({}, { __mode = "k" }) :: { [Instance]: boolean }
	return self
end

function OcclusionSystem:_warnInvalidAttribute(instance: Instance, value: any)
	if self._warnedInstances[instance] then
		return
	end
	self._warnedInstances[instance] = true
	warn(
		`[ArenaCamera] Attribut CameraOcclusion invalide sur {instance:GetFullName()} : '{tostring(value)}'. `
			.. `Valeurs acceptées : "Fade", "Block", "Ignore". La pièce est traitée comme "Fade".`
	)
end

-- Remonte la hiérarchie une seule fois pour déterminer le comportement de la pièce.
function OcclusionSystem:_classify(part: BasePart): Classification
	if part:IsA("Terrain") then
		return { mode = "Block", fadeKey = nil }
	end

	local mode: string? = nil
	local fadeGroup: Instance? = nil
	local node: Instance? = part
	while node and node ~= Workspace do
		if node:IsA("Model") and node:FindFirstChildOfClass("Humanoid") then
			-- Personnage (joueur ou PNJ) : jamais estompé, jamais bloquant.
			return { mode = "Ignore", fadeKey = nil, filter = node }
		end
		if mode == nil then
			local value = node:GetAttribute("CameraOcclusion")
			if value ~= nil then
				if VALID_MODES[value] then
					mode = value
				else
					self:_warnInvalidAttribute(node, value)
					mode = "Fade"
				end
			end
		end
		if fadeGroup == nil and node ~= part and node:GetAttribute("CameraFadeGroup") == true then
			fadeGroup = node
		end
		node = node.Parent
	end

	if mode == nil then
		mode = if part.Transparency >= self._config.Fade.IgnoreTransparencyAbove then "Ignore" else "Fade"
	end
	return { mode = mode :: string, fadeKey = fadeGroup or part }
end

function OcclusionSystem:_partsOf(key: Instance): { BasePart }
	if key:IsA("BasePart") then
		return { key }
	end
	local cached = self._groupParts[key]
	if cached then
		return cached
	end
	local parts = {}
	for _, descendant in key:GetDescendants() do
		if descendant:IsA("BasePart") then
			table.insert(parts, descendant)
		end
	end
	self._groupParts[key] = parts
	return parts
end

function OcclusionSystem:_resetFilter(character: Model?)
	self._params.FilterDescendantsInstances = if character then { character } else {}
end

-- Distance (depuis focus) du premier obstacle BLOQUANT sur le trajet focus -> caméra, ou nil.
function OcclusionSystem:_findBlockingDistance(focus: Vector3, cameraPosition: Vector3): number?
	local collision = self._config.Collision
	local offset = cameraPosition - focus
	if offset.Magnitude < 1e-3 then
		return nil
	end
	for _ = 1, collision.MaxIterations do
		local result = Workspace:Spherecast(focus, collision.Radius, offset, self._params)
		if result == nil then
			return nil
		end
		local classification = self:_classify(result.Instance)
		if classification.mode == "Block" then
			return result.Distance
		end
		-- Pièce estompable ou ignorée : on la traverse et on relance.
		self._params:AddToFilter(classification.filter or result.Instance)
	end
	return nil
end

-- Marque les obstacles qui masquent les points échantillonnés du personnage.
function OcclusionSystem:_detectOccluders(samplePoints: { Vector3 }, cameraPosition: Vector3, now: number)
	local fadeConfig = self._config.Fade
	for _, origin in samplePoints do
		local direction = cameraPosition - origin
		if direction.Magnitude > 1e-3 then
			for _ = 1, fadeConfig.MaxIterations do
				local result = Workspace:Raycast(origin, direction, self._params)
				if result == nil then
					break
				end
				local hit = result.Instance
				local classification = self:_classify(hit)
				if classification.mode == "Block" then
					break -- Opaque par nature (Terrain...) : géré par le rapprochement.
				end
				if classification.mode == "Fade" then
					local key = classification.fadeKey :: Instance
					self._fade:MarkOccluding(key, function()
						return self:_partsOf(key)
					end, now)
				end
				self._params:AddToFilter(classification.filter or hit)
			end
		end
	end
end

-- Appelé une fois par image par CameraController.
--   focus           : point suivi
--   desiredPosition : position de la caméra sans aucun rapprochement
--   cameraPosition  : position réelle de la caméra cette image (pour l'estompage)
--   samplePoints    : points du personnage à garder visibles (vide si aucun personnage)
-- Retourne la distance d'obstruction à transmettre à CameraRig:ResolveDistance.
function OcclusionSystem:Update(
	dt: number,
	now: number,
	character: Model?,
	focus: Vector3,
	desiredPosition: Vector3,
	cameraPosition: Vector3,
	samplePoints: { Vector3 }
): number?
	local config = self._config
	local obstruction: number? = nil

	if config.Collision.Enabled then
		self:_resetFilter(character)
		obstruction = self:_findBlockingDistance(focus, desiredPosition)
	end

	if config.Fade.Enabled and #samplePoints > 0 then
		self:_resetFilter(character)
		self:_detectOccluders(samplePoints, cameraPosition, now)
	end

	-- Toujours mis à jour : les obstacles déjà estompés doivent pouvoir redevenir opaques,
	-- y compris si l'estompage vient d'être désactivé.
	self._fade:Update(dt, now)
	return obstruction
end

function OcclusionSystem:GetFadedCount(): number
	return self._fade:GetFadedCount()
end

-- Rend leur opacité à tous les obstacles estompés (caméra désactivée).
function OcclusionSystem:RestoreAll()
	self._fade:RestoreAll()
	table.clear(self._groupParts)
end

OcclusionSystem.Destroy = OcclusionSystem.RestoreAll

return OcclusionSystem
]==] },
	{ parent = "StarterPlayerScripts/Client/Camera", name = "Spring", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Camera/Spring (ModuleScript)
-- Rôle : ressort amorti (oscillateur harmonique) résolu de façon ANALYTIQUE.
--
-- Pourquoi analytique : la position après dt est calculée exactement (pas d'intégration
-- numérique), et la cible est supposée se déplacer en ligne droite entre deux images
-- (et non rester immobile puis sauter). Le résultat est donc quasi identique à 30, 60,
-- 144 ou 240 images/s, et le ressort reste stable même lors d'un ralentissement (grand dt).
-- La vitesse de la caméra reste continue : pas d'à-coup quand la cible change de direction.
--
-- Fonctionne avec des nombres et des Vector3 (tout type supportant +, - et * nombre).
--
-- Référence des formules : Ryan Juckett, « Damped Springs » (2012).

local Spring = {}
Spring.__index = Spring

local EPSILON = 1e-4

export type Spring<T> = {
	Position: T,
	Velocity: T,
	Frequency: number,
	DampingRatio: number,
	Step: (self: Spring<T>, target: T, dt: number) -> T,
	Reset: (self: Spring<T>, position: T, velocity: T?) -> (),
	SetState: (self: Spring<T>, position: T, velocity: T) -> (),
}

-- Coefficients tels que, pour x = position - cible et v = vitesse :
--   x' = x * posPos + v * posVel
--   v' = x * velPos + v * velVel
function Spring.coefficients(dt: number, frequencyHz: number, dampingRatio: number): (number, number, number, number)
	local omega = 2 * math.pi * frequencyHz
	local zeta = math.max(dampingRatio, 0)

	if omega < EPSILON or dt <= 0 then
		return 1, 0, 0, 1
	end

	if zeta > 1 + EPSILON then
		-- Sur-amorti.
		local za = -omega * zeta
		local zb = omega * math.sqrt(zeta * zeta - 1)
		local z1 = za - zb
		local z2 = za + zb
		local e1 = math.exp(z1 * dt)
		local e2 = math.exp(z2 * dt)
		local invTwoZb = 1 / (2 * zb)
		local e1OverTwoZb = e1 * invTwoZb
		local e2OverTwoZb = e2 * invTwoZb
		local z1e1OverTwoZb = z1 * e1OverTwoZb
		local z2e2OverTwoZb = z2 * e2OverTwoZb
		return e1OverTwoZb * z2 - z2e2OverTwoZb + e2,
			-e1OverTwoZb + e2OverTwoZb,
			(z1e1OverTwoZb - z2e2OverTwoZb + e2) * z2,
			-z1e1OverTwoZb + z2e2OverTwoZb
	elseif zeta < 1 - EPSILON then
		-- Sous-amorti.
		local omegaZeta = omega * zeta
		local alpha = omega * math.sqrt(1 - zeta * zeta)
		local expTerm = math.exp(-omegaZeta * dt)
		local cosTerm = math.cos(alpha * dt)
		local sinTerm = math.sin(alpha * dt)
		local invAlpha = 1 / alpha
		local expSin = expTerm * sinTerm
		local expCos = expTerm * cosTerm
		local expOmegaZetaSinOverAlpha = expTerm * omegaZeta * sinTerm * invAlpha
		return expCos + expOmegaZetaSinOverAlpha,
			expSin * invAlpha,
			-expSin * alpha - omegaZeta * expOmegaZetaSinOverAlpha,
			expCos - expOmegaZetaSinOverAlpha
	else
		-- Amortissement critique.
		local expTerm = math.exp(-omega * dt)
		local timeExp = dt * expTerm
		local timeExpFreq = timeExp * omega
		return timeExpFreq + expTerm, timeExp, -omega * timeExpFreq, -timeExpFreq + expTerm
	end
end

-- zero : valeur nulle du type suivi (0 ou Vector3.zero), utilisée pour la vitesse initiale.
function Spring.new<T>(initial: T, zero: T, frequencyHz: number, dampingRatio: number): Spring<T>
	local self = setmetatable({
		Position = initial,
		Velocity = zero,
		Frequency = frequencyHz,
		DampingRatio = dampingRatio,
		_zero = zero,
		_target = nil, -- cible de l'image précédente (nil = inconnue)
	}, Spring)
	return (self :: any) :: Spring<T>
end

-- Avance de dt vers target. La cible est supposée aller en ligne droite de sa valeur de
-- l'image précédente jusqu'à target pendant dt. Pour x'' = -w²(x - T) - 2zw x' avec
-- T(t) = T0 + u t, l'écart y = x - T converge vers y* = -2zu/w et z = y - y* suit
-- l'oscillateur libre : on applique les coefficients exacts à z.
function Spring:Step(target: any, dt: number): any
	if dt <= 0 then
		return self.Position
	end
	local previousTarget = self._target
	self._target = target

	local omega = 2 * math.pi * self.Frequency
	local posPos, posVel, velPos, velVel = Spring.coefficients(dt, self.Frequency, self.DampingRatio)

	if previousTarget == nil or omega < EPSILON then
		-- Pas d'historique : cible supposée immobile pendant dt.
		local offset = self.Position - target
		local velocity = self.Velocity
		self.Position = target + offset * posPos + velocity * posVel
		self.Velocity = offset * velPos + velocity * velVel
		return self.Position
	end

	local targetVelocity = (target - previousTarget) * (1 / dt)
	local equilibrium = targetVelocity * (-2 * math.max(self.DampingRatio, 0) / omega)
	local offset = (self.Position - previousTarget) - equilibrium
	local relativeVelocity = self.Velocity - targetVelocity
	self.Position = target + equilibrium + offset * posPos + relativeVelocity * posVel
	self.Velocity = targetVelocity + offset * velPos + relativeVelocity * velVel
	return self.Position
end

-- Repositionne le ressort et oublie l'historique de la cible (recalage, téléportation).
function Spring:Reset(position: any, velocity: any?)
	self.Position = position
	self.Velocity = if velocity ~= nil then velocity else self._zero
	self._target = nil
end

-- Corrige position et vitesse sans oublier la cible (contraintes appliquées en continu).
function Spring:SetState(position: any, velocity: any)
	self.Position = position
	self.Velocity = velocity
end

-- Retard d'un ressort critique (ou sur-amorti) qui suit une cible à vitesse constante :
-- retard = vitesse * 2 * zeta / omega. Sert à doser l'anticipation.
function Spring.steadyStateLagTime(frequencyHz: number, dampingRatio: number): number
	local omega = 2 * math.pi * frequencyHz
	if omega < EPSILON then
		return math.huge
	end
	return 2 * dampingRatio / omega
end

-- Lissage exponentiel indépendant du framerate : rapproche current de target.
-- speed en 1/s (plus grand = plus rapide). Fonctionne avec nombres et Vector3.
function Spring.approach(current: any, target: any, speed: number, dt: number): any
	if dt <= 0 then
		return current
	end
	local alpha = 1 - math.exp(-speed * dt)
	return current + (target - current) * alpha
end

return Spring
]==] },
	{ parent = "StarterPlayerScripts/Client/Controllers", name = "CameraController", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Controllers/CameraController (ModuleScript)
-- Rôle : pilote la caméra d'arène (vue aérienne inclinée à orientation fixe).
--   * Prend le contrôle de Workspace.CurrentCamera (CameraType = Scriptable) : les
--     contrôles caméra de Roblox (clic droit, molette, glisser au doigt, stick droit)
--     sont donc inactifs. Le déplacement par défaut (ControlModule) reste actif et se
--     fait relativement à l'écran : haut = nord, droite = est.
--   * Une seule mise à jour par image, via RunService:BindToRenderStep (aucune boucle while).
--   * Délègue le calcul du suivi à CameraRig et la gestion des obstacles à OcclusionSystem.

local Players = game:GetService("Players")
local RunService = game:GetService("RunService")
local Workspace = game:GetService("Workspace")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

-- WaitForChild : ReplicatedStorage peut encore être en cours de réplication au démarrage du client.
local SharedUtil = ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Util")
local Janitor = require(SharedUtil:WaitForChild("Janitor"))

local Client = script.Parent.Parent
local CameraConfigSchema = require(Client.Config.CameraConfigSchema)
local CameraRig = require(Client.Camera.CameraRig)
local OcclusionSystem = require(Client.Camera.OcclusionSystem)
local CameraTuner = require(Client.Camera.CameraTuner)

local RENDER_STEP_NAME = "ArenaCameraUpdate"
-- Juste après la priorité Camera : le module caméra par défaut de Roblox (inactif en
-- Scriptable) passe avant nous, le personnage est déjà à jour pour cette image.
local RENDER_PRIORITY = Enum.RenderPriority.Camera.Value + 1
-- Intervalle minimal entre deux avertissements de conflit (anti-spam d'Output).
local CONFLICT_WARNING_INTERVAL = 10

local CameraController = {}
CameraController.__index = CameraController

export type Dependencies = {
	config: any, -- table CameraConfig (copiée : le module source n'est jamais modifié)
	characterTracker: any,
}

function CameraController.new(dependencies: Dependencies)
	local config = CameraConfigSchema.deepCopy(dependencies.config)
	local errors = CameraConfigSchema.validate(config)
	if #errors > 0 then
		error("[ArenaCamera] CameraConfig invalide :\n  - " .. table.concat(errors, "\n  - "), 2)
	end

	local self = setmetatable({}, CameraController)
	self._config = config
	self._tracker = dependencies.characterTracker
	self._janitor = Janitor.new()
	self._cameraJanitor = Janitor.new()
	self._rig = CameraRig.new(config)
	self._occlusion = OcclusionSystem.new(config)
	self._camera = nil :: Camera?
	self._enabled = false
	self._needsSnap = true
	self._lastAlivePosition = nil :: Vector3?
	self._lastConflictWarning = -math.huge
	self._samplePoints = {} :: { Vector3 }
	return self
end

function CameraController:GetConfig(): any
	return self._config
end

function CameraController:GetRig(): any
	return self._rig
end

function CameraController:_warnConflict(message: string)
	local now = os.clock()
	if now - self._lastConflictWarning >= CONFLICT_WARNING_INTERVAL then
		self._lastConflictWarning = now
		warn("[ArenaCamera] " .. message)
	end
end

function CameraController:_bindCamera(camera: Camera?)
	self._cameraJanitor:Cleanup()
	self._camera = camera
	if not camera then
		return
	end

	camera.CameraType = Enum.CameraType.Scriptable
	self._cameraJanitor:Add(camera:GetPropertyChangedSignal("CameraType"):Connect(function()
		if self._enabled and camera.CameraType ~= Enum.CameraType.Scriptable then
			self:_warnConflict(
				`CameraType a été changé en {camera.CameraType.Name} par une autre source (script ou moteur). `
					.. "Il est rétabli en Scriptable. Pour reprendre la main sur la caméra (cinématique, "
					.. "spectateur...), appelez CameraController:SetEnabled(false)."
			)
			camera.CameraType = Enum.CameraType.Scriptable
		end
	end))
	-- La caméra a pu être remplacée : on repart de la position actuelle du personnage.
	self._needsSnap = true
end

-- Construit l'état du personnage pour cette image, ou nil s'il n'y en a pas.
function CameraController:_sample(): CameraRig.Sample?
	local rootPart = self._tracker:GetRootPart()
	local humanoid = self._tracker:GetHumanoid()
	if not rootPart or not humanoid then
		return nil
	end

	local position = rootPart.Position
	if self._config.Follow.FreezeOnDeath and not self._tracker:IsAlive() then
		local frozen = self._lastAlivePosition or position
		return { position = frozen, velocity = Vector3.zero, grounded = true }
	end

	self._lastAlivePosition = position
	return {
		position = position,
		velocity = rootPart.AssemblyLinearVelocity,
		grounded = humanoid.FloorMaterial ~= Enum.Material.Air,
	}
end

function CameraController:_updateSamplePoints(rootPart: BasePart?)
	local points = self._samplePoints
	table.clear(points)
	if rootPart and self._tracker:IsAlive() then
		local base = rootPart.Position
		for _, height in self._config.Fade.SampleHeights do
			table.insert(points, base + Vector3.new(0, height, 0))
		end
	end
end

function CameraController:_update(dt: number)
	local camera = self._camera
	if not camera or camera.Parent == nil then
		self:_bindCamera(Workspace.CurrentCamera)
		camera = self._camera
		if not camera then
			return
		end
	end
	if camera.CameraType ~= Enum.CameraType.Scriptable then
		camera.CameraType = Enum.CameraType.Scriptable
	end

	local viewport = camera.ViewportSize
	local aspect = if viewport.Y > 0 then viewport.X / viewport.Y else self._config.Lens.ReferenceAspectRatio

	local sample = self:_sample()
	local rig = self._rig
	if sample and self._needsSnap then
		rig:Snap(sample, aspect)
		self._needsSnap = false
	else
		rig:Update(dt, sample, aspect)
	end

	if not rig:HasTarget() then
		return -- Aucun personnage n'a encore été vu : on ne touche pas à la caméra.
	end

	local desiredPosition = rig.Focus - rig.LookVector * rig.DesiredDistance
	local currentPosition = rig.Focus - rig.LookVector * rig.Distance
	self:_updateSamplePoints(self._tracker:GetRootPart())

	local obstruction = self._occlusion:Update(
		dt,
		os.clock(),
		self._tracker:GetCharacter(),
		rig.Focus,
		desiredPosition,
		currentPosition,
		self._samplePoints
	)
	rig:ResolveDistance(dt, obstruction)

	camera.FieldOfView = rig.FieldOfView
	camera.CFrame = CFrame.lookAt(rig.CameraPosition, rig.Focus)
	camera.Focus = CFrame.new(rig.Focus)
end

-- Recale immédiatement la caméra sur le personnage (téléportation scriptée, début de manche).
function CameraController:Snap()
	self._needsSnap = true
end

function CameraController:IsEnabled(): boolean
	return self._enabled
end

-- Active ou rend la main sur la caméra (cinématiques, mode spectateur à venir).
function CameraController:SetEnabled(enabled: boolean)
	if enabled == self._enabled then
		return
	end
	self._enabled = enabled

	if enabled then
		self:_bindCamera(Workspace.CurrentCamera)
		self._needsSnap = true
		RunService:BindToRenderStep(RENDER_STEP_NAME, RENDER_PRIORITY, function(dt)
			self:_update(dt)
		end)
	else
		RunService:UnbindFromRenderStep(RENDER_STEP_NAME)
		self._occlusion:RestoreAll()
		self._cameraJanitor:Cleanup()
		local camera = Workspace.CurrentCamera
		if camera then
			camera.CameraType = Enum.CameraType.Custom
			local humanoid = self._tracker:GetHumanoid()
			if humanoid then
				camera.CameraSubject = humanoid
			end
		end
		self._camera = nil
	end
end

function CameraController:_checkProjectSettings()
	local player = Players.LocalPlayer
	if player.DevEnableMouseLock then
		warn(
			"[ArenaCamera] Le verrouillage de la souris (Shift Lock) est autorisé. Il entre en conflit avec "
				.. "la visée à la souris. Désactivez StarterPlayer.EnableMouseLockOption."
		)
	end
end

function CameraController:Start()
	self:_checkProjectSettings()

	self._janitor:Add(Workspace:GetPropertyChangedSignal("CurrentCamera"):Connect(function()
		if self._enabled then
			self:_bindCamera(Workspace.CurrentCamera)
		end
	end))
	self._janitor:Add(self._tracker.CharacterReady:Connect(function()
		self._lastAlivePosition = nil
		self._needsSnap = true
	end))

	if self._config.Debug.StudioTuner and RunService:IsStudio() then
		self._janitor:Add(CameraTuner.new(self._config, Players.LocalPlayer))
	end

	self:SetEnabled(true)
end

function CameraController:Destroy()
	self:SetEnabled(false)
	self._janitor:Cleanup()
end

return CameraController
]==] },
	{ parent = "StarterPlayerScripts/Client/Controllers", name = "CharacterTracker", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Controllers/CharacterTracker (ModuleScript)
-- Rôle : source unique de vérité côté client pour le personnage local
-- (Model, Humanoid, HumanoidRootPart). Gère l'apparition, la réapparition, la mort et
-- la disparition du HumanoidRootPart (chute dans le vide).
-- La caméra et les contrôles l'utilisent au lieu de chercher le personnage chacun de leur côté.

local ReplicatedStorage = game:GetService("ReplicatedStorage")

-- WaitForChild : ReplicatedStorage peut encore être en cours de réplication au démarrage du client.
local SharedUtil = ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Util")
local Signal = require(SharedUtil:WaitForChild("Signal"))
local Janitor = require(SharedUtil:WaitForChild("Janitor"))

-- Délai maximal d'attente du Humanoid et du HumanoidRootPart après l'apparition.
local PARTS_TIMEOUT_SECONDS = 10

local CharacterTracker = {}
CharacterTracker.__index = CharacterTracker

function CharacterTracker.new(player: Player)
	local self = setmetatable({}, CharacterTracker)
	self._player = player
	self._janitor = Janitor.new()
	self._characterJanitor = Janitor.new()
	self._character = nil :: Model?
	self._humanoid = nil :: Humanoid?
	self._rootPart = nil :: BasePart?
	self._started = false

	-- (character, humanoid, rootPart) : personnage prêt à être suivi.
	self.CharacterReady = Signal.new()
	-- (character) : le personnage n'est plus utilisable (retiré ou HumanoidRootPart perdu).
	self.CharacterLost = Signal.new()
	return self
end

function CharacterTracker:GetCharacter(): Model?
	return self._character
end

function CharacterTracker:GetHumanoid(): Humanoid?
	return self._humanoid
end

function CharacterTracker:GetRootPart(): BasePart?
	return self._rootPart
end

function CharacterTracker:IsAlive(): boolean
	local humanoid = self._humanoid
	return humanoid ~= nil and humanoid.Health > 0 and humanoid:GetState() ~= Enum.HumanoidStateType.Dead
end

function CharacterTracker:_clear()
	local character = self._character
	self._characterJanitor:Cleanup()
	self._character = nil
	self._humanoid = nil
	self._rootPart = nil
	if character then
		self.CharacterLost:Fire(character)
	end
end

function CharacterTracker:_onCharacterAdded(character: Model)
	self:_clear()
	self._character = character

	-- Attente du Humanoid et du HumanoidRootPart sans bloquer le reste du client.
	local thread = task.spawn(function()
		local humanoid = character:WaitForChild("Humanoid", PARTS_TIMEOUT_SECONDS)
		local rootPart = humanoid and character:WaitForChild("HumanoidRootPart", PARTS_TIMEOUT_SECONDS)

		if self._character ~= character then
			return -- Un autre personnage est apparu entre-temps.
		end
		if not humanoid or not humanoid:IsA("Humanoid") or not rootPart or not rootPart:IsA("BasePart") then
			warn(
				`[CharacterTracker] Le personnage {character:GetFullName()} n'a pas de Humanoid/HumanoidRootPart `
					.. `valide après {PARTS_TIMEOUT_SECONDS} s. La caméra ne peut pas le suivre.`
			)
			return
		end

		self._humanoid = humanoid :: Humanoid
		self._rootPart = rootPart :: BasePart

		-- HumanoidRootPart détruit (FallenPartsDestroyHeight, script...) : on le signale.
		self._characterJanitor:Add(rootPart.AncestryChanged:Connect(function()
			if self._rootPart == rootPart and not rootPart:IsDescendantOf(game) then
				self:_clear()
			end
		end))

		self.CharacterReady:Fire(character, humanoid, rootPart)
	end)
	self._characterJanitor:Add(thread)
end

function CharacterTracker:Start()
	assert(not self._started, "CharacterTracker:Start appelé deux fois")
	self._started = true

	local player = self._player
	self._janitor:Add(player.CharacterAdded:Connect(function(character)
		self:_onCharacterAdded(character)
	end))
	self._janitor:Add(player.CharacterRemoving:Connect(function(character)
		if character == self._character then
			self:_clear()
		end
	end))

	if player.Character then
		self:_onCharacterAdded(player.Character)
	end
end

function CharacterTracker:Destroy()
	self._janitor:Cleanup()
	self._characterJanitor:Cleanup()
	self.CharacterReady:Destroy()
	self.CharacterLost:Destroy()
	self._character = nil
	self._humanoid = nil
	self._rootPart = nil
end

return CharacterTracker
]==] },
	{ parent = "StarterPlayerScripts/Client/Controllers", name = "InputController", class = "ModuleScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Controllers/InputController (ModuleScript)
-- Rôle : couche d'entrées indépendante de la caméra, préparée pour le futur combat.
--   * Visée : direction horizontale vers la souris (PC), stick droit (manette) ou stick
--     virtuel tactile (à brancher par l'interface mobile de la phase combat).
--   * Actions : Attack / Ability1 / Ability2 (voir InputConfig) émises par signaux.
--   * Déplacement : laissé au ControlModule de Roblox (clavier, manette, joystick tactile),
--     lu ici via Humanoid.MoveDirection.
-- Aucune logique de combat ici : uniquement des intentions du joueur.

local Players = game:GetService("Players")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

-- WaitForChild : ReplicatedStorage peut encore être en cours de réplication au démarrage du client.
local SharedUtil = ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Util")
local Signal = require(SharedUtil:WaitForChild("Signal"))
local Janitor = require(SharedUtil:WaitForChild("Janitor"))

local InputController = {}
InputController.__index = InputController

export type AimSource = "Mouse" | "Gamepad" | "Touch"

local GAMEPAD_TYPES = {
	[Enum.UserInputType.Gamepad1] = true,
	[Enum.UserInputType.Gamepad2] = true,
	[Enum.UserInputType.Gamepad3] = true,
	[Enum.UserInputType.Gamepad4] = true,
	[Enum.UserInputType.Gamepad5] = true,
	[Enum.UserInputType.Gamepad6] = true,
	[Enum.UserInputType.Gamepad7] = true,
	[Enum.UserInputType.Gamepad8] = true,
}

local function buildBindings(actions: any): ({ [EnumItem]: { string } })
	assert(type(actions) == "table", "InputConfig.Actions doit être une table")
	local bindings: { [EnumItem]: { string } } = {}
	for actionName, inputs in actions do
		assert(type(actionName) == "string", "InputConfig.Actions : les noms d'action doivent être des chaînes")
		assert(type(inputs) == "table" and #inputs > 0, `InputConfig.Actions.{actionName} doit lister au moins une entrée`)
		for _, input in inputs do
			local valid = typeof(input) == "EnumItem"
				and (input.EnumType == Enum.KeyCode or input.EnumType == Enum.UserInputType)
			assert(valid, `InputConfig.Actions.{actionName} : entrée invalide '{tostring(input)}' (KeyCode ou UserInputType attendu)`)
			bindings[input] = bindings[input] or {}
			table.insert(bindings[input], actionName)
		end
	end
	return bindings
end

function InputController.new(dependencies: { config: any, characterTracker: any })
	local config = dependencies.config
	assert(type(config.Aim) == "table", "InputConfig.Aim manquant")
	for _, key in { "GamepadDeadZone", "VirtualStickDeadZone" } do
		local value = config.Aim[key]
		assert(type(value) == "number" and value >= 0 and value < 1, `InputConfig.Aim.{key} doit être un nombre dans [0, 1[`)
	end

	local self = setmetatable({}, InputController)
	self._config = config
	self._tracker = dependencies.characterTracker
	self._bindings = buildBindings(config.Actions)
	self._janitor = Janitor.new()
	-- action -> { [entrée physique] = true } : une action reste active tant qu'une de ses
	-- entrées est enfoncée (ex. clic gauche ET gâchette).
	self._pressed = {} :: { [string]: { [EnumItem]: boolean } }
	self._gamepadStick = Vector2.zero
	self._virtualStick = nil :: Vector2?

	-- (actionName: string, input: InputObject?)
	self.ActionStarted = Signal.new()
	self.ActionEnded = Signal.new()
	return self
end

-- Source de visée correspondant au dernier périphérique utilisé.
function InputController:GetAimSource(): AimSource
	local lastType = UserInputService:GetLastInputType()
	if lastType == Enum.UserInputType.Touch then
		return "Touch"
	elseif GAMEPAD_TYPES[lastType] then
		return "Gamepad"
	end
	return "Mouse"
end

-- Convertit un stick (x vers la droite, y vers le haut) en direction au sol relative à l'écran.
function InputController:_stickToWorld(stick: Vector2, deadZone: number): Vector3?
	if stick.Magnitude <= deadZone then
		return nil
	end
	local camera = Workspace.CurrentCamera
	if not camera then
		return nil
	end
	local cameraCFrame = camera.CFrame
	local forward = Vector3.new(cameraCFrame.LookVector.X, 0, cameraCFrame.LookVector.Z)
	if forward.Magnitude < 1e-3 then
		forward = Vector3.new(cameraCFrame.UpVector.X, 0, cameraCFrame.UpVector.Z)
	end
	local right = Vector3.new(cameraCFrame.RightVector.X, 0, cameraCFrame.RightVector.Z)
	local direction = right.Unit * stick.X + forward.Unit * stick.Y
	if direction.Magnitude < 1e-3 then
		return nil
	end
	return direction.Unit
end

function InputController:_mouseAim(origin: Vector3): Vector3?
	local camera = Workspace.CurrentCamera
	if not camera then
		return nil
	end
	-- GetMouseLocation et ViewportPointToRay utilisent tous deux l'espace du viewport
	-- (barre supérieure incluse) : pas de correction d'encart à appliquer.
	local mouse = UserInputService:GetMouseLocation()
	local ray = camera:ViewportPointToRay(mouse.X, mouse.Y)
	if ray.Direction.Y > -1e-4 then
		return nil -- Rayon parallèle au sol ou vers le ciel.
	end
	-- Intersection avec le plan horizontal passant par le personnage.
	local distance = (origin.Y - ray.Origin.Y) / ray.Direction.Y
	if distance <= 0 then
		return nil
	end
	local hit = ray.Origin + ray.Direction * distance
	local flat = Vector3.new(hit.X - origin.X, 0, hit.Z - origin.Z)
	if flat.Magnitude < 0.05 then
		return nil
	end
	return flat.Unit
end

-- Direction de visée horizontale (unitaire) depuis le personnage, ou nil si le joueur ne vise
-- pas (stick relâché, curseur sur le personnage, pas de personnage).
function InputController:GetAimDirection(): Vector3?
	local rootPart = self._tracker:GetRootPart()
	if not rootPart then
		return nil
	end
	local source = self:GetAimSource()
	if source == "Gamepad" then
		return self:_stickToWorld(self._gamepadStick, self._config.Aim.GamepadDeadZone)
	elseif source == "Touch" then
		local stick = self._virtualStick
		return if stick then self:_stickToWorld(stick, self._config.Aim.VirtualStickDeadZone) else nil
	end
	return self:_mouseAim(rootPart.Position)
end

-- Direction de déplacement voulue (monde, horizontale), fournie par le ControlModule.
function InputController:GetMoveDirection(): Vector3
	local humanoid = self._tracker:GetHumanoid()
	return if humanoid then humanoid.MoveDirection else Vector3.zero
end

-- Point d'entrée du futur stick de visée tactile : vecteur -1..1 (y vers le haut), nil = relâché.
function InputController:SetVirtualAimStick(stick: Vector2?)
	self._virtualStick = stick
end

function InputController:IsActionPressed(actionName: string): boolean
	local sources = self._pressed[actionName]
	return sources ~= nil and next(sources) ~= nil
end

-- Pour les futurs boutons tactiles : déclenche une action comme une entrée physique.
function InputController:PressAction(actionName: string, source: EnumItem)
	local sources = self._pressed[actionName]
	if not sources then
		sources = {}
		self._pressed[actionName] = sources
	end
	local wasPressed = next(sources) ~= nil
	sources[source] = true
	if not wasPressed then
		self.ActionStarted:Fire(actionName)
	end
end

function InputController:ReleaseAction(actionName: string, source: EnumItem)
	local sources = self._pressed[actionName]
	if not sources or not sources[source] then
		return
	end
	sources[source] = nil
	if next(sources) == nil then
		self.ActionEnded:Fire(actionName)
	end
end

function InputController:_releaseAll()
	for actionName, sources in self._pressed do
		if next(sources) ~= nil then
			table.clear(sources)
			self.ActionEnded:Fire(actionName)
		end
	end
end

function InputController:_actionsFor(input: InputObject): ({ string }?, EnumItem?, { string }?, EnumItem?)
	local byKey = if input.KeyCode ~= Enum.KeyCode.Unknown then self._bindings[input.KeyCode] else nil
	local byType = self._bindings[input.UserInputType]
	return byKey, input.KeyCode, byType, input.UserInputType
end

function InputController:_onInputBegan(input: InputObject, gameProcessed: boolean)
	if gameProcessed then
		return -- Clic sur un bouton d'interface, saisie de texte, etc.
	end
	local byKey, keyCode, byType, inputType = self:_actionsFor(input)
	for _, actionName in byKey or {} do
		self:PressAction(actionName, keyCode :: EnumItem)
	end
	for _, actionName in byType or {} do
		self:PressAction(actionName, inputType :: EnumItem)
	end
end

function InputController:_onInputEnded(input: InputObject)
	-- Pas de filtre gameProcessed : une action commencée doit toujours pouvoir se terminer.
	local byKey, keyCode, byType, inputType = self:_actionsFor(input)
	for _, actionName in byKey or {} do
		self:ReleaseAction(actionName, keyCode :: EnumItem)
	end
	for _, actionName in byType or {} do
		self:ReleaseAction(actionName, inputType :: EnumItem)
	end
end

function InputController:_checkMovementSettings()
	local player = Players.LocalPlayer
	local computerMode = player.DevComputerMovementMode
	if computerMode ~= Enum.DevComputerMovementMode.KeyboardMouse then
		warn(
			`[InputController] StarterPlayer.DevComputerMovementMode = {computerMode.Name}. Le mode « clic pour `
				.. "se déplacer » peut entrer en conflit avec le clic gauche d'attaque. Valeur recommandée : KeyboardMouse."
		)
	end
	local touchMode = player.DevTouchMovementMode
	if touchMode == Enum.DevTouchMovementMode.ClickToMove or touchMode == Enum.DevTouchMovementMode.Scriptable then
		warn(
			`[InputController] StarterPlayer.DevTouchMovementMode = {touchMode.Name} : le joystick tactile de `
				.. "déplacement ne sera pas affiché. Valeur recommandée : DynamicThumbstick."
		)
	end
end

function InputController:Start()
	self:_checkMovementSettings()

	self._janitor:Add(UserInputService.InputBegan:Connect(function(input, gameProcessed)
		self:_onInputBegan(input, gameProcessed)
	end))
	self._janitor:Add(UserInputService.InputEnded:Connect(function(input)
		self:_onInputEnded(input)
	end))
	self._janitor:Add(UserInputService.InputChanged:Connect(function(input)
		if input.KeyCode == Enum.KeyCode.Thumbstick2 then
			self._gamepadStick = Vector2.new(input.Position.X, input.Position.Y)
		end
	end))
	-- Évite les actions « bloquées enfoncées » si la fenêtre perd le focus ou la manette se déconnecte.
	self._janitor:Add(UserInputService.WindowFocusReleased:Connect(function()
		self:_releaseAll()
	end))
	self._janitor:Add(UserInputService.GamepadDisconnected:Connect(function()
		self._gamepadStick = Vector2.zero
		self:_releaseAll()
	end))
	self._janitor:Add(self._tracker.CharacterLost:Connect(function()
		self:_releaseAll()
	end))
end

function InputController:Destroy()
	self._janitor:Cleanup()
	self.ActionStarted:Destroy()
	self.ActionEnded:Destroy()
end

return InputController
]==] },
	{ parent = "StarterPlayerScripts", name = "ClientMain", class = "LocalScript", source = [==[
-- Emplacement : StarterPlayer/StarterPlayerScripts/ClientMain (LocalScript)
-- Rôle : point d'entrée UNIQUE du client. Crée les systèmes, leur transmet leurs
-- dépendances et les démarre dans le bon ordre. Les futurs systèmes client (combat,
-- interface...) seront ajoutés ici, jamais dans des LocalScripts isolés.
--
-- Placé dans StarterPlayerScripts : exécuté une seule fois à l'arrivée du joueur
-- (pas à chaque réapparition ; CharacterTracker gère les réapparitions).

local Players = game:GetService("Players")

local Client = script.Parent:WaitForChild("Client")
local Config = Client:WaitForChild("Config")
local Controllers = Client:WaitForChild("Controllers")

local CameraConfig = require(Config:WaitForChild("CameraConfig"))
local InputConfig = require(Config:WaitForChild("InputConfig"))
local CharacterTracker = require(Controllers:WaitForChild("CharacterTracker"))
local CameraController = require(Controllers:WaitForChild("CameraController"))
local InputController = require(Controllers:WaitForChild("InputController"))

local player = Players.LocalPlayer

local characterTracker = CharacterTracker.new(player)
local cameraController = CameraController.new({
	config = CameraConfig,
	characterTracker = characterTracker,
})
local inputController = InputController.new({
	config = InputConfig,
	characterTracker = characterTracker,
})

-- Les écouteurs se branchent avant le démarrage du suivi du personnage pour ne manquer
-- aucune apparition.
cameraController:Start()
inputController:Start()
characterTracker:Start()
]==] },
}

local ROOTS = {
	ReplicatedStorage = ReplicatedStorage,
	StarterPlayerScripts = StarterPlayerScripts,
}

-- 1. Conflits de noms
local blocking = {}
local previous = {}
for _, entry in { { ReplicatedStorage, "Shared" }, { StarterPlayerScripts, "Client" }, { StarterPlayerScripts, "ClientMain" } } do
	local existing = entry[1]:FindFirstChild(entry[2])
	if existing then
		if existing:GetAttribute(INSTALL_TAG) then
			table.insert(previous, existing)
		else
			table.insert(blocking, existing:GetFullName())
		end
	end
end
if #blocking > 0 then
	warn("[Installateur] ARRÊT : ces instances existent déjà et n'ont pas été créées par cet installateur :\n  - "
		.. table.concat(blocking, "\n  - ")
		.. "\nRien n'a été modifié. Vérifiez leur contenu et leurs dépendances, puis renommez-les ou supprimez-les.")
	return
end

-- 2. Autres scripts qui pilotent la caméra (conflits possibles)
local suspects = {}
for _, container in { game:GetService("StarterPlayer"), game:GetService("StarterGui"), game:GetService("ReplicatedFirst"), ReplicatedStorage, workspace } do
	for _, item in container:GetDescendants() do
		if item:IsA("LocalScript") or item:IsA("ModuleScript") or item:IsA("Script") then
			local ok, source = pcall(function() return item.Source end)
			if ok and source and (string.find(source, "CameraType", 1, true) or string.find(source, "CurrentCamera", 1, true)) then
				local own = false
				for _, p in previous do
					if item:IsDescendantOf(p) then own = true end
				end
				if not own then
					table.insert(suspects, item:GetFullName())
				end
			end
		end
	end
end

-- 3. Installation
for _, old in previous do
	old:Destroy()
end

local function ensureFolder(path)
	local segments = string.split(path, "/")
	local node = ROOTS[segments[1]]
	assert(node, "racine inconnue : " .. segments[1])
	for i = 2, #segments do
		local child = node:FindFirstChild(segments[i])
		if not child then
			child = Instance.new("Folder")
			child.Name = segments[i]
			child.Parent = node
			if i == 2 then
				child:SetAttribute(INSTALL_TAG, true)
			end
		end
		node = child
	end
	return node
end

local created = 0
for _, file in FILES do
	local parent = ensureFolder(file.parent)
	local script = Instance.new(file.class)
	script.Name = file.name
	script.Source = file.source
	if parent == StarterPlayerScripts then
		script:SetAttribute(INSTALL_TAG, true)
	end
	script.Parent = parent
	created += 1
end

StarterPlayer.EnableMouseLockOption = false
StarterPlayer.DevComputerMovementMode = Enum.DevComputerMovementMode.KeyboardMouse
StarterPlayer.DevTouchMovementMode = Enum.DevTouchMovementMode.DynamicThumbstick

pcall(function()
	ChangeHistoryService:SetWaypoint("Installation caméra d'arène")
end)

print(string.format("[Installateur] %d scripts installés%s.", created, if #previous > 0 then " (ancienne installation remplacée)" else ""))
print("[Installateur] StarterPlayer : Shift Lock désactivé, déplacement KeyboardMouse / DynamicThumbstick.")
if #suspects > 0 then
	warn("[Installateur] Ces scripts touchent aussi à la caméra et peuvent entrer en conflit. Vérifiez-les :\n  - "
		.. table.concat(suspects, "\n  - "))
else
	print("[Installateur] Aucun autre script de caméra détecté.")
end
print("[Installateur] Lancez Play (F5) pour tester. Réglages en direct : Players > votre joueur > CameraTuning.")
