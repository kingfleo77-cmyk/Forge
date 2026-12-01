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
