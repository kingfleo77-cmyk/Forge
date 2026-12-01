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
