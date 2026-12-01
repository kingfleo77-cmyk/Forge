-- Emplacement : StarterPlayer/StarterPlayerScripts/Client/Camera/Spring (ModuleScript)
-- Rôle : ressort amorti (oscillateur harmonique) résolu de façon ANALYTIQUE.
--
-- Pourquoi analytique : la position après dt est calculée exactement (pas d'intégration
-- numérique), et la cible est supposée se déplacer en ligne droite entre deux images
-- (et non rester immobile puis sauter). Le résultat est donc quasi identique à 30, 60,
-- 144 ou 240 images/s, et le ressort reste stable même lors d'un ralentissement (grand dt).
-- La vitesse de la caméra reste continue : pas d'à-coup quand la cible change de direction.
--
-- Fonctionne avec des nombres et des Vector3 (tout type supportant +, - et * nombre).
--
-- Référence des formules : Ryan Juckett, « Damped Springs » (2012).

local Spring = {}
Spring.__index = Spring

local EPSILON = 1e-4

export type Spring<T> = {
	Position: T,
	Velocity: T,
	Frequency: number,
	DampingRatio: number,
	Step: (self: Spring<T>, target: T, dt: number) -> T,
	Reset: (self: Spring<T>, position: T, velocity: T?) -> (),
	SetState: (self: Spring<T>, position: T, velocity: T) -> (),
}

-- Coefficients tels que, pour x = position - cible et v = vitesse :
--   x' = x * posPos + v * posVel
--   v' = x * velPos + v * velVel
function Spring.coefficients(dt: number, frequencyHz: number, dampingRatio: number): (number, number, number, number)
	local omega = 2 * math.pi * frequencyHz
	local zeta = math.max(dampingRatio, 0)

	if omega < EPSILON or dt <= 0 then
		return 1, 0, 0, 1
	end

	if zeta > 1 + EPSILON then
		-- Sur-amorti.
		local za = -omega * zeta
		local zb = omega * math.sqrt(zeta * zeta - 1)
		local z1 = za - zb
		local z2 = za + zb
		local e1 = math.exp(z1 * dt)
		local e2 = math.exp(z2 * dt)
		local invTwoZb = 1 / (2 * zb)
		local e1OverTwoZb = e1 * invTwoZb
		local e2OverTwoZb = e2 * invTwoZb
		local z1e1OverTwoZb = z1 * e1OverTwoZb
		local z2e2OverTwoZb = z2 * e2OverTwoZb
		return e1OverTwoZb * z2 - z2e2OverTwoZb + e2,
			-e1OverTwoZb + e2OverTwoZb,
			(z1e1OverTwoZb - z2e2OverTwoZb + e2) * z2,
			-z1e1OverTwoZb + z2e2OverTwoZb
	elseif zeta < 1 - EPSILON then
		-- Sous-amorti.
		local omegaZeta = omega * zeta
		local alpha = omega * math.sqrt(1 - zeta * zeta)
		local expTerm = math.exp(-omegaZeta * dt)
		local cosTerm = math.cos(alpha * dt)
		local sinTerm = math.sin(alpha * dt)
		local invAlpha = 1 / alpha
		local expSin = expTerm * sinTerm
		local expCos = expTerm * cosTerm
		local expOmegaZetaSinOverAlpha = expTerm * omegaZeta * sinTerm * invAlpha
		return expCos + expOmegaZetaSinOverAlpha,
			expSin * invAlpha,
			-expSin * alpha - omegaZeta * expOmegaZetaSinOverAlpha,
			expCos - expOmegaZetaSinOverAlpha
	else
		-- Amortissement critique.
		local expTerm = math.exp(-omega * dt)
		local timeExp = dt * expTerm
		local timeExpFreq = timeExp * omega
		return timeExpFreq + expTerm, timeExp, -omega * timeExpFreq, -timeExpFreq + expTerm
	end
end

-- zero : valeur nulle du type suivi (0 ou Vector3.zero), utilisée pour la vitesse initiale.
function Spring.new<T>(initial: T, zero: T, frequencyHz: number, dampingRatio: number): Spring<T>
	local self = setmetatable({
		Position = initial,
		Velocity = zero,
		Frequency = frequencyHz,
		DampingRatio = dampingRatio,
		_zero = zero,
		_target = nil, -- cible de l'image précédente (nil = inconnue)
	}, Spring)
	return (self :: any) :: Spring<T>
end

-- Avance de dt vers target. La cible est supposée aller en ligne droite de sa valeur de
-- l'image précédente jusqu'à target pendant dt. Pour x'' = -w²(x - T) - 2zw x' avec
-- T(t) = T0 + u t, l'écart y = x - T converge vers y* = -2zu/w et z = y - y* suit
-- l'oscillateur libre : on applique les coefficients exacts à z.
function Spring:Step(target: any, dt: number): any
	if dt <= 0 then
		return self.Position
	end
	local previousTarget = self._target
	self._target = target

	local omega = 2 * math.pi * self.Frequency
	local posPos, posVel, velPos, velVel = Spring.coefficients(dt, self.Frequency, self.DampingRatio)

	if previousTarget == nil or omega < EPSILON then
		-- Pas d'historique : cible supposée immobile pendant dt.
		local offset = self.Position - target
		local velocity = self.Velocity
		self.Position = target + offset * posPos + velocity * posVel
		self.Velocity = offset * velPos + velocity * velVel
		return self.Position
	end

	local targetVelocity = (target - previousTarget) * (1 / dt)
	local equilibrium = targetVelocity * (-2 * math.max(self.DampingRatio, 0) / omega)
	local offset = (self.Position - previousTarget) - equilibrium
	local relativeVelocity = self.Velocity - targetVelocity
	self.Position = target + equilibrium + offset * posPos + relativeVelocity * posVel
	self.Velocity = targetVelocity + offset * velPos + relativeVelocity * velVel
	return self.Position
end

-- Repositionne le ressort et oublie l'historique de la cible (recalage, téléportation).
function Spring:Reset(position: any, velocity: any?)
	self.Position = position
	self.Velocity = if velocity ~= nil then velocity else self._zero
	self._target = nil
end

-- Corrige position et vitesse sans oublier la cible (contraintes appliquées en continu).
function Spring:SetState(position: any, velocity: any)
	self.Position = position
	self.Velocity = velocity
end

-- Retard d'un ressort critique (ou sur-amorti) qui suit une cible à vitesse constante :
-- retard = vitesse * 2 * zeta / omega. Sert à doser l'anticipation.
function Spring.steadyStateLagTime(frequencyHz: number, dampingRatio: number): number
	local omega = 2 * math.pi * frequencyHz
	if omega < EPSILON then
		return math.huge
	end
	return 2 * dampingRatio / omega
end

-- Lissage exponentiel indépendant du framerate : rapproche current de target.
-- speed en 1/s (plus grand = plus rapide). Fonctionne avec nombres et Vector3.
function Spring.approach(current: any, target: any, speed: number, dt: number): any
	if dt <= 0 then
		return current
	end
	local alpha = 1 - math.exp(-speed * dt)
	return current + (target - current) * alpha
end

return Spring
