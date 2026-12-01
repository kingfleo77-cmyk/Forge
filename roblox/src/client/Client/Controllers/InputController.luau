-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Controllers/InputController (ModuleScript)
-- Rôle : couche d'entrées indépendante de la caméra, préparée pour le futur combat.
--   * Visée : direction horizontale vers la souris (PC), stick droit (manette) ou stick
--     virtuel tactile (à brancher par l'interface mobile de la phase combat).
--   * Actions : Attack / Ability1 / Ability2 (voir InputConfig) émises par signaux.
--   * Déplacement : laissé au ControlModule de Roblox (clavier, manette, joystick tactile),
--     lu ici via Humanoid.MoveDirection.
-- Aucune logique de combat ici : uniquement des intentions du joueur.

local Players = game:GetService("Players")
local UserInputService = game:GetService("UserInputService")
local Workspace = game:GetService("Workspace")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

-- WaitForChild : ReplicatedStorage peut encore être en cours de réplication au démarrage du client.
local SharedUtil = ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Util")
local Signal = require(SharedUtil:WaitForChild("Signal"))
local Janitor = require(SharedUtil:WaitForChild("Janitor"))

local InputController = {}
InputController.__index = InputController

export type AimSource = "Mouse" | "Gamepad" | "Touch"

local GAMEPAD_TYPES = {
	[Enum.UserInputType.Gamepad1] = true,
	[Enum.UserInputType.Gamepad2] = true,
	[Enum.UserInputType.Gamepad3] = true,
	[Enum.UserInputType.Gamepad4] = true,
	[Enum.UserInputType.Gamepad5] = true,
	[Enum.UserInputType.Gamepad6] = true,
	[Enum.UserInputType.Gamepad7] = true,
	[Enum.UserInputType.Gamepad8] = true,
}

local function buildBindings(actions: any): ({ [EnumItem]: { string } })
	assert(type(actions) == "table", "InputConfig.Actions doit être une table")
	local bindings: { [EnumItem]: { string } } = {}
	for actionName, inputs in actions do
		assert(type(actionName) == "string", "InputConfig.Actions : les noms d'action doivent être des chaînes")
		assert(type(inputs) == "table" and #inputs > 0, `InputConfig.Actions.{actionName} doit lister au moins une entrée`)
		for _, input in inputs do
			local valid = typeof(input) == "EnumItem"
				and (input.EnumType == Enum.KeyCode or input.EnumType == Enum.UserInputType)
			assert(valid, `InputConfig.Actions.{actionName} : entrée invalide '{tostring(input)}' (KeyCode ou UserInputType attendu)`)
			bindings[input] = bindings[input] or {}
			table.insert(bindings[input], actionName)
		end
	end
	return bindings
end

function InputController.new(dependencies: { config: any, characterTracker: any })
	local config = dependencies.config
	assert(type(config.Aim) == "table", "InputConfig.Aim manquant")
	for _, key in { "GamepadDeadZone", "VirtualStickDeadZone" } do
		local value = config.Aim[key]
		assert(type(value) == "number" and value >= 0 and value < 1, `InputConfig.Aim.{key} doit être un nombre dans [0, 1[`)
	end

	local self = setmetatable({}, InputController)
	self._config = config
	self._tracker = dependencies.characterTracker
	self._bindings = buildBindings(config.Actions)
	self._janitor = Janitor.new()
	-- action -> { [entrée physique] = true } : une action reste active tant qu'une de ses
	-- entrées est enfoncée (ex. clic gauche ET gâchette).
	self._pressed = {} :: { [string]: { [EnumItem]: boolean } }
	self._gamepadStick = Vector2.zero
	self._virtualStick = nil :: Vector2?

	-- (actionName: string, input: InputObject?)
	self.ActionStarted = Signal.new()
	self.ActionEnded = Signal.new()
	return self
end

-- Source de visée correspondant au dernier périphérique utilisé.
function InputController:GetAimSource(): AimSource
	local lastType = UserInputService:GetLastInputType()
	if lastType == Enum.UserInputType.Touch then
		return "Touch"
	elseif GAMEPAD_TYPES[lastType] then
		return "Gamepad"
	end
	return "Mouse"
end

-- Convertit un stick (x vers la droite, y vers le haut) en direction au sol relative à l'écran.
function InputController:_stickToWorld(stick: Vector2, deadZone: number): Vector3?
	if stick.Magnitude <= deadZone then
		return nil
	end
	local camera = Workspace.CurrentCamera
	if not camera then
		return nil
	end
	local cameraCFrame = camera.CFrame
	local forward = Vector3.new(cameraCFrame.LookVector.X, 0, cameraCFrame.LookVector.Z)
	if forward.Magnitude < 1e-3 then
		forward = Vector3.new(cameraCFrame.UpVector.X, 0, cameraCFrame.UpVector.Z)
	end
	local right = Vector3.new(cameraCFrame.RightVector.X, 0, cameraCFrame.RightVector.Z)
	local direction = right.Unit * stick.X + forward.Unit * stick.Y
	if direction.Magnitude < 1e-3 then
		return nil
	end
	return direction.Unit
end

function InputController:_mouseAim(origin: Vector3): Vector3?
	local camera = Workspace.CurrentCamera
	if not camera then
		return nil
	end
	-- GetMouseLocation et ViewportPointToRay utilisent tous deux l'espace du viewport
	-- (barre supérieure incluse) : pas de correction d'encart à appliquer.
	local mouse = UserInputService:GetMouseLocation()
	local ray = camera:ViewportPointToRay(mouse.X, mouse.Y)
	if ray.Direction.Y > -1e-4 then
		return nil -- Rayon parallèle au sol ou vers le ciel.
	end
	-- Intersection avec le plan horizontal passant par le personnage.
	local distance = (origin.Y - ray.Origin.Y) / ray.Direction.Y
	if distance <= 0 then
		return nil
	end
	local hit = ray.Origin + ray.Direction * distance
	local flat = Vector3.new(hit.X - origin.X, 0, hit.Z - origin.Z)
	if flat.Magnitude < 0.05 then
		return nil
	end
	return flat.Unit
end

-- Direction de visée horizontale (unitaire) depuis le personnage, ou nil si le joueur ne vise
-- pas (stick relâché, curseur sur le personnage, pas de personnage).
function InputController:GetAimDirection(): Vector3?
	local rootPart = self._tracker:GetRootPart()
	if not rootPart then
		return nil
	end
	local source = self:GetAimSource()
	if source == "Gamepad" then
		return self:_stickToWorld(self._gamepadStick, self._config.Aim.GamepadDeadZone)
	elseif source == "Touch" then
		local stick = self._virtualStick
		return if stick then self:_stickToWorld(stick, self._config.Aim.VirtualStickDeadZone) else nil
	end
	return self:_mouseAim(rootPart.Position)
end

-- Direction de déplacement voulue (monde, horizontale), fournie par le ControlModule.
function InputController:GetMoveDirection(): Vector3
	local humanoid = self._tracker:GetHumanoid()
	return if humanoid then humanoid.MoveDirection else Vector3.zero
end

-- Point d'entrée du futur stick de visée tactile : vecteur -1..1 (y vers le haut), nil = relâché.
function InputController:SetVirtualAimStick(stick: Vector2?)
	self._virtualStick = stick
end

function InputController:IsActionPressed(actionName: string): boolean
	local sources = self._pressed[actionName]
	return sources ~= nil and next(sources) ~= nil
end

-- Pour les futurs boutons tactiles : déclenche une action comme une entrée physique.
function InputController:PressAction(actionName: string, source: EnumItem)
	local sources = self._pressed[actionName]
	if not sources then
		sources = {}
		self._pressed[actionName] = sources
	end
	local wasPressed = next(sources) ~= nil
	sources[source] = true
	if not wasPressed then
		self.ActionStarted:Fire(actionName)
	end
end

function InputController:ReleaseAction(actionName: string, source: EnumItem)
	local sources = self._pressed[actionName]
	if not sources or not sources[source] then
		return
	end
	sources[source] = nil
	if next(sources) == nil then
		self.ActionEnded:Fire(actionName)
	end
end

function InputController:_releaseAll()
	for actionName, sources in self._pressed do
		if next(sources) ~= nil then
			table.clear(sources)
			self.ActionEnded:Fire(actionName)
		end
	end
end

function InputController:_actionsFor(input: InputObject): ({ string }?, EnumItem?, { string }?, EnumItem?)
	local byKey = if input.KeyCode ~= Enum.KeyCode.Unknown then self._bindings[input.KeyCode] else nil
	local byType = self._bindings[input.UserInputType]
	return byKey, input.KeyCode, byType, input.UserInputType
end

function InputController:_onInputBegan(input: InputObject, gameProcessed: boolean)
	if gameProcessed then
		return -- Clic sur un bouton d'interface, saisie de texte, etc.
	end
	local byKey, keyCode, byType, inputType = self:_actionsFor(input)
	for _, actionName in byKey or {} do
		self:PressAction(actionName, keyCode :: EnumItem)
	end
	for _, actionName in byType or {} do
		self:PressAction(actionName, inputType :: EnumItem)
	end
end

function InputController:_onInputEnded(input: InputObject)
	-- Pas de filtre gameProcessed : une action commencée doit toujours pouvoir se terminer.
	local byKey, keyCode, byType, inputType = self:_actionsFor(input)
	for _, actionName in byKey or {} do
		self:ReleaseAction(actionName, keyCode :: EnumItem)
	end
	for _, actionName in byType or {} do
		self:ReleaseAction(actionName, inputType :: EnumItem)
	end
end

function InputController:_checkMovementSettings()
	local player = Players.LocalPlayer
	local computerMode = player.DevComputerMovementMode
	if computerMode ~= Enum.DevComputerMovementMode.KeyboardMouse then
		warn(
			`[InputController] StarterPlayer.DevComputerMovementMode = {computerMode.Name}. Le mode « clic pour `
				.. "se déplacer » peut entrer en conflit avec le clic gauche d'attaque. Valeur recommandée : KeyboardMouse."
		)
	end
	local touchMode = player.DevTouchMovementMode
	if touchMode == Enum.DevTouchMovementMode.ClickToMove or touchMode == Enum.DevTouchMovementMode.Scriptable then
		warn(
			`[InputController] StarterPlayer.DevTouchMovementMode = {touchMode.Name} : le joystick tactile de `
				.. "déplacement ne sera pas affiché. Valeur recommandée : DynamicThumbstick."
		)
	end
end

function InputController:Start()
	self:_checkMovementSettings()

	self._janitor:Add(UserInputService.InputBegan:Connect(function(input, gameProcessed)
		self:_onInputBegan(input, gameProcessed)
	end))
	self._janitor:Add(UserInputService.InputEnded:Connect(function(input)
		self:_onInputEnded(input)
	end))
	self._janitor:Add(UserInputService.InputChanged:Connect(function(input)
		if input.KeyCode == Enum.KeyCode.Thumbstick2 then
			self._gamepadStick = Vector2.new(input.Position.X, input.Position.Y)
		end
	end))
	-- Évite les actions « bloquées enfoncées » si la fenêtre perd le focus ou la manette se déconnecte.
	self._janitor:Add(UserInputService.WindowFocusReleased:Connect(function()
		self:_releaseAll()
	end))
	self._janitor:Add(UserInputService.GamepadDisconnected:Connect(function()
		self._gamepadStick = Vector2.zero
		self:_releaseAll()
	end))
	self._janitor:Add(self._tracker.CharacterLost:Connect(function()
		self:_releaseAll()
	end))
end

function InputController:Destroy()
	self._janitor:Cleanup()
	self.ActionStarted:Destroy()
	self.ActionEnded:Destroy()
end

return InputController
