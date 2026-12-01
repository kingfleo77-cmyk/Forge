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
