-- OUTIL DE TEST (ne fait PAS partie du jeu, non synchronisé par Rojo).
-- Construit une arène de test pour vérifier la caméra dans Roblox Studio.
-- Usage : copier tout ce fichier dans la barre de commande de Studio (View > Command Bar)
-- en mode Édition, puis Entrée. Recréer = relancer (l'ancienne arène est supprimée).
-- Supprimer : Workspace > CameraTestArena > Delete.

local Workspace = game:GetService("Workspace")

local existing = Workspace:FindFirstChild("CameraTestArena")
if existing then
	existing:Destroy()
end

local arena = Instance.new("Model")
arena.Name = "CameraTestArena"

local function part(name: string, size: Vector3, position: Vector3, color: Color3, parent: Instance?): Part
	local p = Instance.new("Part")
	p.Name = name
	p.Anchored = true
	p.Size = size
	p.Position = position
	p.Color = color
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	p.Parent = parent or arena
	return p
end

local GROUND = Color3.fromRGB(110, 150, 90)
local WALL = Color3.fromRGB(150, 140, 130)
local ROOF = Color3.fromRGB(170, 80, 60)

-- Sol de 1 000 x 1 000 studs (test 10 : grande arène). Le dessus du sol est à Y = 0.
part("Ground", Vector3.new(1000, 2, 1000), Vector3.new(0, -1, 0), GROUND)

local spawn = Instance.new("SpawnLocation")
spawn.Anchored = true
spawn.Size = Vector3.new(6, 1, 6)
spawn.Position = Vector3.new(0, 0.5, 0)
spawn.Parent = arena

-- Test 9 : murs de hauteurs variées près de l'apparition (estompage individuel).
part("WallLow", Vector3.new(30, 4, 2), Vector3.new(0, 2, 20), WALL)
part("WallMedium", Vector3.new(30, 10, 2), Vector3.new(0, 5, 35), WALL)
part("WallTall", Vector3.new(2, 25, 40), Vector3.new(30, 12.5, 0), WALL)

-- Bâtiment entier qui s'estompe d'un bloc (attribut CameraFadeGroup).
local building = Instance.new("Model")
building.Name = "FadeGroupBuilding"
building:SetAttribute("CameraFadeGroup", true)
building.Parent = arena
part("WallNorth", Vector3.new(30, 14, 2), Vector3.new(-50, 7, 45), WALL, building)
part("WallWest", Vector3.new(2, 14, 30), Vector3.new(-64, 7, 60), WALL, building)
part("WallEast", Vector3.new(2, 14, 30), Vector3.new(-36, 7, 60), WALL, building)
part("Roof", Vector3.new(32, 2, 32), Vector3.new(-50, 15, 60), ROOF, building)

-- Plafond bas BLOQUANT (CameraOcclusion = "Block") : la caméra doit se rapprocher
-- progressivement quand on passe dessous, au lieu de le rendre transparent.
local ceiling = part("BlockingCeiling", Vector3.new(40, 2, 40), Vector3.new(60, 30, -60), ROOF)
ceiling:SetAttribute("CameraOcclusion", "Block")
for _, offset in { Vector3.new(-19, 0, -19), Vector3.new(19, 0, -19), Vector3.new(-19, 0, 19), Vector3.new(19, 0, 19) } do
	part("Pillar", Vector3.new(2, 29, 2), Vector3.new(60, 14.5, -60) + offset, WALL)
end

-- Relief : rampe et escaliers (changements de hauteur du terrain).
local ramp = part("Ramp", Vector3.new(16, 1, 40), Vector3.new(-60, 5, -40), WALL)
ramp.CFrame = CFrame.new(-60, 5, -40) * CFrame.Angles(math.rad(14), 0, 0)
for step = 0, 9 do
	part("Step" .. step, Vector3.new(16, 1 + step, 3), Vector3.new(0, (1 + step) / 2, -30 - step * 3), WALL)
end
part("StairsTop", Vector3.new(16, 10, 20), Vector3.new(0, 5, -67), WALL)

-- Pièce invisible (barrière) : doit être ignorée par la caméra.
local barrier = part("InvisibleBarrier", Vector3.new(2, 20, 30), Vector3.new(-20, 10, 0), WALL)
barrier.Transparency = 1

arena.Parent = Workspace
print("[CameraTestArena] Arène de test créée. Lancez Play pour tester la caméra.")
