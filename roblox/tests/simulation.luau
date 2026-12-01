-- Simulation d'un personnage et de la caméra, hors Roblox.
--
-- Modèle du personnage (volontairement pessimiste) :
--   * physique à 240 Hz comme Roblox, rendu à la cadence demandée (30, 60, 144, 240 img/s) ;
--   * la vitesse horizontale change INSTANTANÉMENT (pire cas pour la caméra) ;
--   * la caméra lit la position du dernier pas physique, sans interpolation
--     (décalage pas physique / image, source classique de tremblement) ;
--   * saut : vitesse initiale 50 studs/s, gravité 196.2 (valeurs par défaut de Roblox).

local Simulation = {}

local PHYSICS_HZ = 240
local GRAVITY = 196.2
local JUMP_VELOCITY = 50
local ROOT_HEIGHT = 3 -- hauteur du HumanoidRootPart au-dessus du sol (R15 par défaut ≈ 3)

export type Frame = {
	t: number,
	dt: number,
	character: Vector3,
	focus: Vector3,
	camera: Vector3,
	distance: number,
	fov: number,
	screenX: number,
	screenY: number,
}

-- options :
--   rig            : instance de CameraRig
--   CameraMath     : module CameraMath
--   fps            : cadence de rendu
--   duration       : durée simulée (s)
--   start          : position initiale du HumanoidRootPart
--   walkSpeed      : vitesse de marche (défaut 16)
--   input(t)       : direction voulue (Vector3 unitaire ou nul)
--   ground(x, z)   : hauteur du sol (défaut 0)
--   jump(t)        : true pour déclencher un saut si au sol
--   teleport(t)    : position de téléportation éventuelle (appelé à chaque pas physique)
--   obstruction(t) : distance d'obstruction ou nil
--   aspect         : format d'écran (défaut 16/9)
--   frameDt(i, t)  : durée personnalisée de l'image i (ralentissements)
function Simulation.run(options: any): { Frame }
	local Vector3 = _G.Vector3
	local rig = options.rig
	local CameraMath = options.CameraMath
	local fps = options.fps or 60
	local walkSpeed = options.walkSpeed or 16
	local ground = options.ground or function()
		return 0
	end
	local aspect = options.aspect or 16 / 9

	local x, z = options.start.X, options.start.Z
	local y = options.start.Y
	local vy = 0
	local grounded = true
	local velocity = Vector3.zero
	local physicsTime = 0
	local physicsDt = 1 / PHYSICS_HZ

	local function physicsStep()
		local direction = options.input(physicsTime)
		velocity = direction * walkSpeed
		if options.teleport then
			local target = options.teleport(physicsTime)
			if target then
				x, y, z = target.X, target.Y, target.Z
			end
		end
		x += velocity.X * physicsDt
		z += velocity.Z * physicsDt
		local floor = ground(x, z) + ROOT_HEIGHT
		if grounded and options.jump and options.jump(physicsTime) then
			grounded = false
			vy = JUMP_VELOCITY
		end
		if grounded then
			y = floor
			vy = 0
		else
			vy -= GRAVITY * physicsDt
			y += vy * physicsDt
			if y <= floor then
				y = floor
				vy = 0
				grounded = true
			end
		end
		physicsTime += physicsDt
	end

	local function sample()
		return {
			position = Vector3.new(x, y, z),
			velocity = Vector3.new(velocity.X, vy, velocity.Z),
			grounded = grounded,
		}
	end

	rig:Snap(sample(), aspect)

	local frames = {}
	local t = 0
	local index = 0
	while t < options.duration do
		index += 1
		local dt = if options.frameDt then options.frameDt(index, t) else 1 / fps
		t += dt
		while physicsTime + physicsDt <= t + 1e-9 do
			physicsStep()
		end
		local s = sample()
		rig:Update(dt, s, aspect)
		local obstruction = if options.obstruction then options.obstruction(t) else nil
		rig:ResolveDistance(dt, obstruction)
		local sx, sy = CameraMath.projectToScreen(rig.CameraPosition, rig.LookVector, rig.FieldOfView, aspect, s.position)
		table.insert(frames, {
			t = t,
			dt = dt,
			character = s.position,
			focus = rig.Focus,
			camera = rig.CameraPosition,
			distance = rig.Distance,
			fov = rig.FieldOfView,
			screenX = sx,
			screenY = sy,
		})
	end
	return frames
end

local function inWindow(frame: Frame, from: number?, to: number?): boolean
	return (from == nil or frame.t >= from) and (to == nil or frame.t <= to)
end

-- Écart maximal du personnage par rapport au centre de l'écran (coordonnées -1..1).
function Simulation.maxScreenOffset(frames: { Frame }, from: number?, to: number?): number
	local worst = 0
	for _, frame in frames do
		if inWindow(frame, from, to) then
			worst = math.max(worst, math.abs(frame.screenX), math.abs(frame.screenY))
		end
	end
	return worst
end

-- Accélération maximale de la caméra (studs/s²) : mesure des à-coups.
function Simulation.maxCameraAcceleration(frames: { Frame }, from: number?, to: number?): number
	local worst = 0
	for i = 3, #frames do
		local a, b, c = frames[i - 2], frames[i - 1], frames[i]
		if inWindow(c, from, to) and inWindow(a, from, to) then
			local v1 = (b.camera - a.camera) / b.dt
			local v2 = (c.camera - b.camera) / c.dt
			local accel = ((v2 - v1) / ((b.dt + c.dt) / 2)).Magnitude
			worst = math.max(worst, accel)
		end
	end
	return worst
end

-- Écart-type de la vitesse de la caméra : tremblement pendant un mouvement régulier.
function Simulation.cameraSpeedJitter(frames: { Frame }, from: number, to: number): (number, number)
	local speeds = {}
	for i = 2, #frames do
		local frame = frames[i]
		if inWindow(frame, from, to) then
			table.insert(speeds, ((frame.camera - frames[i - 1].camera) / frame.dt).Magnitude)
		end
	end
	local sum = 0
	for _, speed in speeds do
		sum += speed
	end
	local mean = sum / math.max(#speeds, 1)
	local variance = 0
	for _, speed in speeds do
		variance += (speed - mean) ^ 2
	end
	return math.sqrt(variance / math.max(#speeds, 1)), mean
end

-- Irrégularité maximale du mouvement de la caméra, en PIXELS d'un écran 1080p : écart entre
-- la position à une image et la moyenne de ses deux voisines (nul pour un mouvement régulier).
-- Mesure ce que le joueur voit réellement, indépendamment de la précision des coordonnées.
function Simulation.maxPositionJitterPixels(frames: { Frame }, from: number, to: number, studsPerPixel: number): number
	local worst = 0
	for i = 2, #frames - 1 do
		local frame = frames[i]
		if inWindow(frame, from, to) then
			local midpoint = (frames[i - 1].camera + frames[i + 1].camera) * 0.5
			worst = math.max(worst, (frame.camera - midpoint).Magnitude / studsPerPixel)
		end
	end
	return worst
end

-- Instant à partir duquel la caméra reste à moins de tolerance (horizontalement) du personnage.
function Simulation.settleTime(frames: { Frame }, from: number, tolerance: number): number?
	local settledAt = nil
	for _, frame in frames do
		if frame.t >= from then
			local offset = frame.focus - frame.character
			local horizontal = math.sqrt(offset.X * offset.X + offset.Z * offset.Z)
			if horizontal <= tolerance then
				settledAt = settledAt or frame.t
			else
				settledAt = nil
			end
		end
	end
	return if settledAt then settledAt - from else nil
end

-- Position de la caméra à l'instant t (interpolation linéaire entre images).
function Simulation.cameraAt(frames: { Frame }, t: number): Vector3
	local previous = frames[1]
	for _, frame in frames do
		if frame.t >= t then
			if frame == previous then
				return frame.camera
			end
			local alpha = (t - previous.t) / (frame.t - previous.t)
			return previous.camera:Lerp(frame.camera, alpha)
		end
		previous = frame
	end
	return frames[#frames].camera
end

return Simulation
