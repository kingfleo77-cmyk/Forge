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
