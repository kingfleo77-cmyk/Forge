-- Point d'entrée des tests hors Roblox.
-- Usage (depuis le dossier roblox/) :
--   cargo run --release --manifest-path tools/headless-runner/Cargo.toml -- tests/run.luau
--
-- Vérifie : compilation de TOUS les scripts Luau du projet, puis comportement des modules
-- purs de la caméra (ressorts, géométrie, suivi, configuration, estompage).
-- Ce qui dépend du moteur (rendu, raycasts réels, entrées, tactile) doit être testé dans
-- Roblox Studio : voir README.md, section « Tests dans Studio ».

local function load(path: string): any
	local chunk, err = __compile(__readfile(path), "@" .. path)
	if not chunk then
		error(err, 0)
	end
	return chunk()
end

local H = load("tests/harness.luau")
H.installGlobals()

-- Compilation de tous les fichiers Luau (syntaxe), y compris ceux qui exigent le moteur.
H.group("Compilation de tous les scripts")
local function walk(dir: string, out: { string })
	for _, name in __listdir(dir) do
		local path = dir .. "/" .. name
		if __isdir(path) then
			walk(path, out)
		elseif string.match(name, "%.luau$") then
			table.insert(out, path)
		end
	end
	return out
end
for _, path in walk("src", {}) do
	H.test(path, function()
		local chunk, err = __compile(__readfile(path), "@" .. path)
		H.expectTrue(chunk ~= nil, tostring(err))
	end)
end

local context = {
	Simulation = load("tests/simulation.luau"),
}

for _, spec in __listdir("tests/specs") do
	if string.match(spec, "%.spec%.luau$") then
		load("tests/specs/" .. spec)(H, context)
	end
end

if not H.summary() then
	error("Des tests ont échoué", 0)
end
