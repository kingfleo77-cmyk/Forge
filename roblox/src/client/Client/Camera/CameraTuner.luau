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
