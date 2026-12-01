-- Emplacement : ReplicatedStorage/Shared/Util/Signal (ModuleScript)
-- Rôle : signal léger (Connect / Once / Fire / DisconnectAll) pour la communication
-- entre systèmes sans créer d'instances BindableEvent.
--
-- Chaque écouteur est exécuté via task.spawn : une erreur dans un écouteur est
-- affichée dans Output avec sa trace (jamais silencieuse) et n'empêche pas les
-- autres écouteurs de recevoir l'événement.

local Signal = {}
Signal.__index = Signal

local Connection = {}
Connection.__index = Connection

export type Connection = {
	Connected: boolean,
	Disconnect: (self: Connection) -> (),
}

export type Signal = {
	Connect: (self: Signal, handler: (...any) -> ()) -> Connection,
	Once: (self: Signal, handler: (...any) -> ()) -> Connection,
	Fire: (self: Signal, ...any) -> (),
	DisconnectAll: (self: Signal) -> (),
	Destroy: (self: Signal) -> (),
}

function Connection:Disconnect()
	if not self.Connected then
		return
	end
	self.Connected = false
	local handlers = self._signal._handlers
	local index = table.find(handlers, self)
	if index then
		table.remove(handlers, index)
	end
end

function Signal.new(): Signal
	local self = setmetatable({
		_handlers = {},
	}, Signal)
	return (self :: any) :: Signal
end

function Signal:Connect(handler: (...any) -> ()): Connection
	assert(type(handler) == "function", "Signal:Connect attend une fonction")
	local connection = setmetatable({
		Connected = true,
		_signal = self,
		_handler = handler,
	}, Connection)
	table.insert(self._handlers, connection)
	return (connection :: any) :: Connection
end

function Signal:Once(handler: (...any) -> ()): Connection
	assert(type(handler) == "function", "Signal:Once attend une fonction")
	local connection
	connection = self:Connect(function(...)
		connection:Disconnect()
		handler(...)
	end)
	return connection
end

function Signal:Fire(...: any)
	-- Copie : un écouteur peut se déconnecter (ou en connecter un autre) pendant Fire.
	local snapshot = table.clone(self._handlers)
	for _, connection in snapshot do
		if connection.Connected then
			task.spawn(connection._handler, ...)
		end
	end
end

function Signal:DisconnectAll()
	for _, connection in self._handlers do
		connection.Connected = false
	end
	table.clear(self._handlers)
end

Signal.Destroy = Signal.DisconnectAll

return Signal
