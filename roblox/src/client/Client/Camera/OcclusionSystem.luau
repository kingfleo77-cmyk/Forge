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
