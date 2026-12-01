-- Emplacement : StarterPlayer/StarterPlayerScripts/ClientMain (LocalScript)
-- Rôle : point d'entrée UNIQUE du client. Crée les systèmes, leur transmet leurs
-- dépendances et les démarre dans le bon ordre. Les futurs systèmes client (combat,
-- interface...) seront ajoutés ici, jamais dans des LocalScripts isolés.
--
-- Placé dans StarterPlayerScripts : exécuté une seule fois à l'arrivée du joueur
-- (pas à chaque réapparition ; CharacterTracker gère les réapparitions).

local Players = game:GetService("Players")

local Client = script.Parent:WaitForChild("Client")
local Config = Client:WaitForChild("Config")
local Controllers = Client:WaitForChild("Controllers")

local CameraConfig = require(Config:WaitForChild("CameraConfig"))
local InputConfig = require(Config:WaitForChild("InputConfig"))
local CharacterTracker = require(Controllers:WaitForChild("CharacterTracker"))
local CameraController = require(Controllers:WaitForChild("CameraController"))
local InputController = require(Controllers:WaitForChild("InputController"))

local player = Players.LocalPlayer

local characterTracker = CharacterTracker.new(player)
local cameraController = CameraController.new({
	config = CameraConfig,
	characterTracker = characterTracker,
})
local inputController = InputController.new({
	config = InputConfig,
	characterTracker = characterTracker,
})

-- Les écouteurs se branchent avant le démarrage du suivi du personnage pour ne manquer
-- aucune apparition.
cameraController:Start()
inputController:Start()
characterTracker:Start()
