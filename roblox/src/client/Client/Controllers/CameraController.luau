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
