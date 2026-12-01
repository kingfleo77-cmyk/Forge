-- Emplacement : ReplicatedStorage/Shared/Util/Janitor (ModuleScript)
-- Rôle : regroupe tout ce qui doit être nettoyé (connexions, instances, fonctions,
-- objets possédant Destroy) et le libère en une fois avec Cleanup().
-- Évite les fuites de connexions lors des réapparitions ou de l'arrêt d'un système.

local Janitor = {}
Janitor.__index = Janitor

export type Janitor = {
	Add: <T>(self: Janitor, item: T, cleanupMethod: string?) -> T,
	Cleanup: (self: Janitor) -> (),
	Destroy: (self: Janitor) -> (),
}

local function cleanItem(item: any, method: string?)
	local itemType = typeof(item)
	if itemType == "function" then
		item()
	elseif itemType == "RBXScriptConnection" then
		item:Disconnect()
	elseif itemType == "Instance" then
		item:Destroy()
	elseif itemType == "thread" then
		if coroutine.status(item) ~= "dead" then
			task.cancel(item)
		end
	elseif itemType == "table" then
		local name = method or (item.Destroy and "Destroy") or (item.Disconnect and "Disconnect")
		if not name or type(item[name]) ~= "function" then
			error(`Janitor : impossible de nettoyer cette table (aucune méthode '{tostring(method or "Destroy/Disconnect")}')`, 2)
		end
		item[name](item)
	else
		error(`Janitor : type non pris en charge '{itemType}'`, 2)
	end
end

function Janitor.new(): Janitor
	return (setmetatable({ _items = {} }, Janitor) :: any) :: Janitor
end

function Janitor:Add<T>(item: T, cleanupMethod: string?): T
	assert(item ~= nil, "Janitor:Add a reçu nil")
	table.insert(self._items, { item = item, method = cleanupMethod })
	return item
end

function Janitor:Cleanup()
	-- Ordre inverse de l'ajout : les dépendances créées en dernier partent en premier.
	local items = self._items
	self._items = {}
	for index = #items, 1, -1 do
		local entry = items[index]
		local ok, err = pcall(cleanItem, entry.item, entry.method)
		if not ok then
			warn(`[Janitor] Échec du nettoyage d'un élément : {err}`)
		end
	end
end

Janitor.Destroy = Janitor.Cleanup

return Janitor
