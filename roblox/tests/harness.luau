-- Banc de test HORS Roblox (outil de développement, non inclus dans le jeu).
-- Fournit :
--   * Vector3 : émulation du type Roblox, arrondie en float32 comme le vrai Vector3,
--   * un chargeur de modules reproduisant script / script.Parent / require,
--   * un mini-framework de tests.
-- Seuls les modules PURS (sans accès au moteur) peuvent être chargés ici.

local Harness = {}

---------------------------------------------------------------------------
-- Vector3 (float32)
---------------------------------------------------------------------------
local function f32(x: number): number
	return (string.unpack("<f", string.pack("<f", x)))
end

local Vector3Meta = {}
local Vector3 = {}

local function vec(x: number, y: number, z: number)
	return setmetatable({ X = f32(x), Y = f32(y), Z = f32(z) }, Vector3Meta)
end

local function isVector(v: any): boolean
	return type(v) == "table" and getmetatable(v) == Vector3Meta
end

Vector3Meta.__index = function(v, key)
	if key == "Magnitude" then
		return f32(math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z))
	elseif key == "Unit" then
		local m = math.sqrt(v.X * v.X + v.Y * v.Y + v.Z * v.Z)
		if m == 0 then
			return vec(0 / 0, 0 / 0, 0 / 0) -- Comme Roblox : Unit d'un vecteur nul = NaN.
		end
		return vec(v.X / m, v.Y / m, v.Z / m)
	elseif key == "Dot" then
		return function(a, b)
			return f32(a.X * b.X + a.Y * b.Y + a.Z * b.Z)
		end
	elseif key == "Cross" then
		return function(a, b)
			return vec(a.Y * b.Z - a.Z * b.Y, a.Z * b.X - a.X * b.Z, a.X * b.Y - a.Y * b.X)
		end
	elseif key == "Lerp" then
		return function(a, b, t)
			return vec(a.X + (b.X - a.X) * t, a.Y + (b.Y - a.Y) * t, a.Z + (b.Z - a.Z) * t)
		end
	end
	error(`Vector3 : membre inconnu '{tostring(key)}'`, 2)
end
Vector3Meta.__newindex = function()
	error("Vector3 est immuable", 2)
end
Vector3Meta.__add = function(a, b)
	assert(isVector(a) and isVector(b), "Vector3 + : opérandes invalides")
	return vec(a.X + b.X, a.Y + b.Y, a.Z + b.Z)
end
Vector3Meta.__sub = function(a, b)
	assert(isVector(a) and isVector(b), "Vector3 - : opérandes invalides")
	return vec(a.X - b.X, a.Y - b.Y, a.Z - b.Z)
end
Vector3Meta.__mul = function(a, b)
	if type(a) == "number" then
		return vec(b.X * a, b.Y * a, b.Z * a)
	elseif type(b) == "number" then
		return vec(a.X * b, a.Y * b, a.Z * b)
	end
	return vec(a.X * b.X, a.Y * b.Y, a.Z * b.Z)
end
Vector3Meta.__div = function(a, b)
	assert(type(b) == "number", "Vector3 / : diviseur numérique attendu")
	return vec(a.X / b, a.Y / b, a.Z / b)
end
Vector3Meta.__unm = function(a)
	return vec(-a.X, -a.Y, -a.Z)
end
Vector3Meta.__tostring = function(v)
	return string.format("%.3f, %.3f, %.3f", v.X, v.Y, v.Z)
end

Vector3.new = function(x: number?, y: number?, z: number?)
	return vec(x or 0, y or 0, z or 0)
end
Vector3.zero = vec(0, 0, 0)
Vector3.yAxis = vec(0, 1, 0)

Harness.Vector3 = Vector3
Harness.isVector = isVector

---------------------------------------------------------------------------
-- Chargeur de modules (script / script.Parent / require)
---------------------------------------------------------------------------
local NodeMeta = {}
local function node(path: string, kind: string)
	return setmetatable({ __path = path, __kind = kind }, NodeMeta)
end

local function dirname(path: string): string
	return (string.match(path, "^(.*)/[^/]+$")) or "."
end

NodeMeta.__index = function(self, key)
	local path = rawget(self, "__path")
	if key == "Parent" then
		return node(dirname(path), "dir")
	elseif key == "Name" then
		return (string.match(path, "([^/]+)$"):gsub("%.luau$", ""))
	end
	if rawget(self, "__kind") ~= "dir" then
		error(`'{path}' est un module : pas d'enfant '{key}'`, 2)
	end
	local file = path .. "/" .. key .. ".luau"
	if __isfile(file) then
		return node(file, "file")
	elseif __isdir(path .. "/" .. key) then
		return node(path .. "/" .. key, "dir")
	end
	error(`Instance introuvable : {path}/{key}`, 2)
end

local cache: { [string]: any } = {}
local loading: { [string]: boolean } = {}

local function requireNode(target: any): any
	local path = rawget(target, "__path")
	assert(path and rawget(target, "__kind") == "file", "require attend un ModuleScript")
	if cache[path] ~= nil then
		return cache[path]
	end
	assert(not loading[path], `Dépendance circulaire sur {path}`)
	loading[path] = true
	-- « local script = ... » est ajouté sur la première ligne : les numéros de ligne restent exacts.
	local chunk, err = __compile("local script = ...; " .. __readfile(path), "@" .. path)
	if not chunk then
		error(err, 0)
	end
	local result = chunk(target)
	loading[path] = nil
	cache[path] = result
	return result
end

function Harness.module(path: string): any
	return requireNode(node(path, "file"))
end

-- Globals Roblox minimaux utilisés par les modules purs.
function Harness.installGlobals()
	_G.Vector3 = Vector3
	_G.require = requireNode
	_G.typeof = function(value: any): string
		if isVector(value) then
			return "Vector3"
		end
		return type(value)
	end
	_G.warn = function(...)
		print("[warn]", ...)
	end
end

---------------------------------------------------------------------------
-- Mini-framework de tests
---------------------------------------------------------------------------
local results = { passed = 0, failed = 0, failures = {} }
local currentGroup = ""

function Harness.group(name: string)
	currentGroup = name
	print("\n## " .. name)
end

function Harness.test(name: string, fn: () -> ())
	local ok, err = pcall(fn)
	if ok then
		results.passed += 1
		print("  [OK]    " .. name)
	else
		results.failed += 1
		table.insert(results.failures, `{currentGroup} > {name} : {err}`)
		print("  [ÉCHEC] " .. name .. "\n          " .. tostring(err))
	end
end

function Harness.report(label: string, value: any)
	print(string.format("          %-46s %s", label, tostring(value)))
end

function Harness.expectLessOrEqual(actual: number, limit: number, label: string)
	if not (actual <= limit) then
		error(string.format("%s = %.4f dépasse la limite %.4f", label, actual, limit), 2)
	end
end

function Harness.expectGreaterOrEqual(actual: number, limit: number, label: string)
	if not (actual >= limit) then
		error(string.format("%s = %.4f inférieur au minimum %.4f", label, actual, limit), 2)
	end
end

function Harness.expectNear(actual: number, expected: number, tolerance: number, label: string)
	if not (math.abs(actual - expected) <= tolerance) then
		error(string.format("%s = %.5f, attendu %.5f ± %.5f", label, actual, expected, tolerance), 2)
	end
end

function Harness.expectTrue(condition: any, message: string)
	if not condition then
		error(message, 2)
	end
end

function Harness.summary(): boolean
	print(string.format("\n%d tests réussis, %d échoués", results.passed, results.failed))
	for _, failure in results.failures do
		print("  - " .. failure)
	end
	return results.failed == 0
end

return Harness
