-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Config/InputConfig (ModuleScript)
-- Rôle : correspondance entre les entrées physiques et les actions du jeu.
--
-- Déplacement : assuré par le module de contrôle par défaut de Roblox (ControlModule) :
--   clavier (WASD / flèches), stick gauche de la manette, joystick tactile à gauche.
--   Les KeyCode Roblox désignent la POSITION physique de la touche : sur un clavier AZERTY,
--   Enum.KeyCode.W correspond à la touche « Z ». ZQSD fonctionne donc sans réglage.
--   Pour afficher le nom réel d'une touche, utiliser UserInputService:GetStringForKeyCode().
--
-- Actions : déclarées ici, émises par InputController (signaux ActionStarted / ActionEnded).
-- Aucun système de combat ne les écoute encore : ce sera la phase suivante.

local InputConfig = {
	Actions = {
		Attack = { Enum.UserInputType.MouseButton1, Enum.KeyCode.ButtonR2 },
		Ability1 = { Enum.KeyCode.E, Enum.KeyCode.ButtonR1 },
		Ability2 = { Enum.KeyCode.R, Enum.KeyCode.ButtonL1 },
	},

	Aim = {
		-- Zone morte du stick droit de la manette (0 à 1).
		GamepadDeadZone = 0.2,
		-- Zone morte du futur stick de visée tactile (0 à 1).
		VirtualStickDeadZone = 0.15,
	},
}

return InputConfig
