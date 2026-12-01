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
