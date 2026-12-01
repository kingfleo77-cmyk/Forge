-- Scénarios de déplacement (tests obligatoires 1 à 8, 10 et 11), simulés hors Roblox.
--
-- Critères fixés AVANT les mesures, à partir du cahier des charges :
--   * zone centrale : le personnage reste à moins de 20 % du centre vers les bords ;
--   * pas d'à-coup : accélération de la caméra <= 300 studs/s² (un suivi rigide subit une
--     accélération infinie lors d'un changement instantané de vitesse) ;
--   * pas de tremblement : écart-type de la vitesse caméra < 0,05 studs/s en mouvement régulier ;
--   * arrêt : caméra recentrée (< 0,05 stud) en moins de 1,5 s, sans repartir en arrière > 0,1 stud.
return function(H, context)
	local Simulation = context.Simulation
	local Schema = H.module("src/client/Client/Config/CameraConfigSchema.luau")
	local CameraConfig = H.module("src/client/Client/Config/CameraConfig.luau")
	local CameraRig = H.module("src/client/Client/Camera/CameraRig.luau")
	local CameraMath = H.module("src/client/Client/Camera/CameraMath.luau")

	local CENTRAL_ZONE = 0.2
	local MAX_ACCELERATION = 300
	local MAX_SPEED_JITTER = 0.05
	local SETTLE_TOLERANCE = 0.05
	local MAX_SETTLE_TIME = 1.5
	local MAX_BACKTRACK = 0.1

	local function newRig(mutate: ((any) -> ())?)
		local config = Schema.deepCopy(CameraConfig)
		if mutate then
			mutate(config)
		end
		assert(#Schema.validate(config) == 0, "configuration de test invalide")
		return CameraRig.new(config), config
	end

	local function run(options: any)
		options.rig = options.rig or newRig()
		options.CameraMath = CameraMath
		options.start = options.start or Vector3.new(0, 3, 0)
		return Simulation.run(options)
	end

	local function horizontalOffsetAlong(frame, direction: Vector3): number
		local offset = frame.focus - frame.character
		return offset.X * direction.X + offset.Z * direction.Z
	end

	local function hasNaN(frames): boolean
		for _, frame in frames do
			local c = frame.camera
			if c.X ~= c.X or c.Y ~= c.Y or c.Z ~= c.Z then
				return true
			end
		end
		return false
	end

	H.group("Déplacements dans les 4 directions et en diagonale (60 img/s)")

	local directions = {
		{ "1. nord (-Z, haut de l'écran)", Vector3.new(0, 0, -1), "up" },
		{ "2. sud (+Z, bas de l'écran)", Vector3.new(0, 0, 1), "down" },
		{ "3. est (+X, droite de l'écran)", Vector3.new(1, 0, 0), "right" },
		{ "4. ouest (-X, gauche de l'écran)", Vector3.new(-1, 0, 0), "left" },
		{ "5. diagonale nord-est", Vector3.new(1, 0, -1).Unit, "upright" },
	}

	for _, case in directions do
		local name, direction, screen = case[1], case[2], case[3]
		H.test(name, function()
			local frames = run({
				duration = 5,
				input = function(t)
					return if t < 3 then direction else Vector3.zero
				end,
			})
			H.expectTrue(not hasNaN(frames), "NaN détecté")

			-- Sens à l'écran : un point devant le personnage doit apparaître du bon côté.
			local last = frames[#frames]
			local ahead = last.character + direction * 10
			local rig = newRig()
			rig:Snap({ position = last.character, velocity = Vector3.zero, grounded = true }, 16 / 9)
			local sx, sy = CameraMath.projectToScreen(rig.CameraPosition, rig.LookVector, rig.FieldOfView, 16 / 9, ahead)
			local expected = {
				up = sy > 0.05 and math.abs(sx) < 1e-3,
				down = sy < -0.05 and math.abs(sx) < 1e-3,
				right = sx > 0.05,
				left = sx < -0.05,
				upright = sx > 0.05 and sy > 0.05,
			}
			H.expectTrue(expected[screen], `direction à l'écran incorrecte (x={sx}, y={sy})`)

			local offset = Simulation.maxScreenOffset(frames)
			local lead = horizontalOffsetAlong(frames[#frames // 2], direction)
			local jitter, meanSpeed = Simulation.cameraSpeedJitter(frames, 1.5, 3)
			local acceleration = Simulation.maxCameraAcceleration(frames)
			local settle = Simulation.settleTime(frames, 3, SETTLE_TOLERANCE)
			local backtrack = 0
			for _, frame in frames do
				if frame.t > 3 then
					backtrack = math.max(backtrack, -horizontalOffsetAlong(frame, direction))
				end
			end

			H.report("écart max au centre de l'écran", string.format("%.3f", offset))
			H.report("anticipation en marche régulière", string.format("%.2f studs", lead))
			H.report("vitesse caméra (moyenne / écart-type)", string.format("%.2f / %.5f studs/s", meanSpeed, jitter))
			H.report("accélération max caméra", string.format("%.1f studs/s²", acceleration))
			H.report("temps de recentrage après arrêt", if settle then string.format("%.2f s", settle) else "jamais")
			H.report("recul derrière le personnage après arrêt", string.format("%.3f studs", backtrack))

			H.expectLessOrEqual(offset, CENTRAL_ZONE, "écart au centre")
			H.expectTrue(lead > 0.5 and lead < CameraConfig.Lead.MaxDistance, `anticipation hors plage : {lead}`)
			H.expectLessOrEqual(jitter, MAX_SPEED_JITTER, "tremblement")
			H.expectLessOrEqual(acceleration, MAX_ACCELERATION, "accélération")
			H.expectTrue(settle ~= nil, "la caméra ne se recentre pas")
			H.expectLessOrEqual(settle :: number, MAX_SETTLE_TIME, "temps de recentrage")
			H.expectLessOrEqual(backtrack, MAX_BACKTRACK, "recul après arrêt")
		end)
	end

	H.group("Cas difficiles")

	H.test("6. arrêt brutal en pleine course", function()
		local frames = run({
			duration = 4,
			input = function(t)
				return if t < 1 then Vector3.new(1, 0, 0) else Vector3.zero
			end,
		})
		local acceleration = Simulation.maxCameraAcceleration(frames, 0.9, 4)
		local settle = Simulation.settleTime(frames, 1, SETTLE_TOLERANCE)
		H.report("accélération max autour de l'arrêt", string.format("%.1f studs/s²", acceleration))
		H.report("temps de recentrage", if settle then string.format("%.2f s", settle) else "jamais")
		H.expectLessOrEqual(acceleration, MAX_ACCELERATION, "accélération")
		H.expectTrue(settle ~= nil and settle <= MAX_SETTLE_TIME, "recentrage trop lent")
	end)

	H.test("7a. demi-tour instantané (est -> ouest)", function()
		local frames = run({
			duration = 5,
			input = function(t)
				return if t < 2 then Vector3.new(1, 0, 0) else Vector3.new(-1, 0, 0)
			end,
		})
		local offset = Simulation.maxScreenOffset(frames)
		local acceleration = Simulation.maxCameraAcceleration(frames)
		H.report("écart max au centre", string.format("%.3f", offset))
		H.report("accélération max", string.format("%.1f studs/s²", acceleration))
		H.expectLessOrEqual(offset, CENTRAL_ZONE, "écart au centre")
		H.expectLessOrEqual(acceleration, MAX_ACCELERATION, "accélération")
	end)

	H.test("7b. zigzag rapide (changement de direction toutes les 0,2 s)", function()
		local frames = run({
			duration = 4,
			input = function(t)
				local phase = math.floor(t / 0.2) % 4
				local dirs = { Vector3.new(1, 0, 0), Vector3.new(0, 0, -1), Vector3.new(-1, 0, 0), Vector3.new(0, 0, 1) }
				return dirs[phase + 1]
			end,
		})
		local offset = Simulation.maxScreenOffset(frames)
		local acceleration = Simulation.maxCameraAcceleration(frames)
		H.report("écart max au centre", string.format("%.3f", offset))
		H.report("accélération max", string.format("%.1f studs/s²", acceleration))
		H.expectTrue(not hasNaN(frames), "NaN détecté")
		H.expectLessOrEqual(offset, CENTRAL_ZONE, "écart au centre")
		H.expectLessOrEqual(acceleration, MAX_ACCELERATION, "accélération")
	end)

	H.test("8. déplacement circulaire (rayon 8 studs)", function()
		local angularSpeed = 16 / 8
		local frames = run({
			duration = 8,
			input = function(t)
				local angle = angularSpeed * t
				return Vector3.new(math.cos(angle), 0, math.sin(angle))
			end,
		})
		local offset = Simulation.maxScreenOffset(frames)
		local acceleration = Simulation.maxCameraAcceleration(frames, 2, 8)
		-- Régime établi : distance caméra/personnage constante (pas de dérive, pas d'à-coup).
		local minGap, maxGap = math.huge, 0
		for _, frame in frames do
			if frame.t > 3 then
				local o = frame.focus - frame.character
				local gap = math.sqrt(o.X * o.X + o.Z * o.Z)
				minGap, maxGap = math.min(minGap, gap), math.max(maxGap, gap)
			end
		end
		H.report("écart max au centre", string.format("%.3f", offset))
		H.report("accélération max en régime établi", string.format("%.1f studs/s²", acceleration))
		H.report("écart caméra/personnage (min-max)", string.format("%.3f - %.3f studs", minGap, maxGap))
		H.expectLessOrEqual(offset, CENTRAL_ZONE, "écart au centre")
		H.expectLessOrEqual(acceleration, MAX_ACCELERATION, "accélération")
		H.expectLessOrEqual(maxGap - minGap, 0.1, "variation de l'écart en régime établi")
	end)

	H.test("10. grande arène : ±2 000 studs de l'origine", function()
		local direction = Vector3.new(1, 0, -1).Unit
		local frames = run({
			duration = 4,
			start = Vector3.new(2000, 3, 2000),
			input = function()
				return direction
			end,
		})
		local jitter = Simulation.cameraSpeedJitter(frames, 1.5, 4)
		H.report("tremblement (écart-type de vitesse)", string.format("%.5f studs/s", jitter))
		H.expectLessOrEqual(jitter, MAX_SPEED_JITTER, "tremblement")
	end)

	H.test("10c. cas extrême : 28 000 studs de l'origine (limite du float32)", function()
		-- À cette distance, Vector3 (float32) n'a qu'une résolution de 0,002 stud : même une
		-- trajectoire parfaite a ~0,06 stud/s de bruit de vitesse. On mesure donc l'erreur
		-- VISIBLE en pixels (1080p), qui doit rester très inférieure au pixel.
		local direction = Vector3.new(1, 0, -1).Unit
		local framing = CameraMath.framing(CameraConfig.Rig.Pitch, CameraConfig.Rig.Distance, CameraConfig.Lens.FieldOfView, 16 / 9)
		local studsPerPixel = framing.heightAtFocus / 1080
		local frames = run({
			duration = 4,
			start = Vector3.new(20000, 3, -20000),
			input = function()
				return direction
			end,
		})
		local pixels = Simulation.maxPositionJitterPixels(frames, 1.5, 4, studsPerPixel)
		local speedJitter = Simulation.cameraSpeedJitter(frames, 1.5, 4)
		H.report("écart-type de vitesse (bruit float32 inclus)", string.format("%.5f studs/s", speedJitter))
		H.report("irrégularité max à l'écran", string.format("%.4f pixel", pixels))
		H.expectLessOrEqual(pixels, 0.1, "irrégularité visible")
	end)

	H.test("10b. traversée d'arène de 2 000 studs (course continue)", function()
		local frames = run({
			duration = 125,
			fps = 60,
			input = function()
				return Vector3.new(0, 0, -1)
			end,
		})
		local last = frames[#frames]
		H.report("distance parcourue", string.format("%.0f studs", -last.character.Z))
		H.expectGreaterOrEqual(-last.character.Z, 1990, "distance parcourue")
		H.expectLessOrEqual(Simulation.maxScreenOffset(frames), CENTRAL_ZONE, "écart au centre")
		local jitter = Simulation.cameraSpeedJitter(frames, 100, 125)
		H.expectLessOrEqual(jitter, MAX_SPEED_JITTER, "tremblement en fin de traversée")
	end)

	H.test("11. résolutions : personnage centré sur tous les formats", function()
		for _, aspect in { 4 / 3, 16 / 10, 16 / 9, 19.5 / 9, 21 / 9, 32 / 9 } do
			local frames = run({
				duration = 4,
				aspect = aspect,
				input = function(t)
					return if t < 2 then Vector3.new(1, 0, -1).Unit else Vector3.zero
				end,
			})
			local offset = Simulation.maxScreenOffset(frames)
			H.report(string.format("format %.2f", aspect), string.format("écart max %.3f, FOV %.1f°", offset, frames[#frames].fov))
			H.expectLessOrEqual(offset, CENTRAL_ZONE, "écart au centre")
		end
	end)

	H.group("Indépendance vis-à-vis du framerate")

	H.test("même trajectoire caméra à 30, 60, 144 et 240 images/s", function()
		local function scenario(fps: number)
			return run({
				fps = fps,
				duration = 5,
				input = function(t)
					if t < 1.5 then
						return Vector3.new(1, 0, 0)
					elseif t < 3 then
						return Vector3.new(-1, 0, -1).Unit
					end
					return Vector3.zero
				end,
			})
		end
		-- Limite : un client à F img/s ne voit le personnage que toutes les 1/F s ; un changement
		-- de direction peut donc être perçu jusqu'à une demi-image plus tard en moyenne, soit
		-- une incertitude d'entrée de vitesse x 1/(2F). Seuil = cette incertitude + 0,05 stud.
		-- (Seuil initial de 0,15 stud fixe : révisé car physiquement inatteignable à 30 img/s.)
		local reference = scenario(240)
		for _, fps in { 30, 60, 144 } do
			local frames = scenario(fps)
			local worst = 0
			for _, frame in frames do
				local diff = (frame.camera - Simulation.cameraAt(reference, frame.t)).Magnitude
				worst = math.max(worst, diff)
			end
			local limit = 16 / (2 * fps) + 0.05
			H.report(`écart max {fps} img/s vs 240 img/s`, string.format("%.4f studs (limite %.3f)", worst, limit))
			H.expectLessOrEqual(worst, limit, `écart {fps} img/s`)
		end
	end)

	H.test("écrans 144 / 165 Hz (pas physique non multiple de l'image) : aucun tremblement", function()
		-- À 144 img/s, le personnage avance d'1 ou 2 pas physiques (240 Hz) selon l'image :
		-- sa position lue est irrégulière. La caméra doit absorber cette irrégularité.
		local framing = CameraMath.framing(CameraConfig.Rig.Pitch, CameraConfig.Rig.Distance, CameraConfig.Lens.FieldOfView, 16 / 9)
		local studsPerPixel = framing.heightAtFocus / 1080
		for _, fps in { 144, 165 } do
			local frames = run({
				fps = fps,
				duration = 4,
				input = function()
					return Vector3.new(1, 0, 0)
				end,
			})
			local cameraPixels = Simulation.maxPositionJitterPixels(frames, 1.5, 4, studsPerPixel)
			local characterPixels = 0
			for i = 2, #frames - 1 do
				if frames[i].t >= 1.5 then
					local midpoint = (frames[i - 1].character + frames[i + 1].character) * 0.5
					characterPixels = math.max(characterPixels, (frames[i].character - midpoint).Magnitude / studsPerPixel)
				end
			end
			H.report(`{fps} img/s : irrégularité personnage lu / caméra`, string.format("%.3f px / %.4f px", characterPixels, cameraPixels))
			H.expectLessOrEqual(cameraPixels, 0.1, `irrégularité caméra à {fps} img/s`)
		end
	end)

	H.test("ralentissement ponctuel (une image de 0,4 s) : pas de saut", function()
		local frames = run({
			duration = 4,
			input = function()
				return Vector3.new(1, 0, 0)
			end,
			frameDt = function(index)
				return if index == 90 then 0.4 else 1 / 60
			end,
		})
		H.expectTrue(not hasNaN(frames), "NaN détecté")
		H.expectLessOrEqual(Simulation.maxScreenOffset(frames), CENTRAL_ZONE, "écart au centre")
	end)

	H.group("Téléportation, sauts et relief")

	H.test("téléportation : recalage immédiat", function()
		local frames = run({
			duration = 2,
			input = function()
				return Vector3.zero
			end,
			teleport = function(t)
				return if t >= 1 and t < 1 + 1 / 240 then Vector3.new(500, 3, 500) else nil
			end,
		})
		for _, frame in frames do
			if frame.t > 1.02 then
				local o = frame.focus - frame.character
				H.expectLessOrEqual(math.sqrt(o.X * o.X + o.Z * o.Z), 1e-3, "écart après téléportation")
			end
		end
	end)

	H.test("saut sur place : la caméra ne monte pas", function()
		local frames = run({
			duration = 3,
			input = function()
				return Vector3.zero
			end,
			jump = function(t)
				return t > 0.5 and t < 0.51
			end,
		})
		local minY, maxY, maxCharacterY = math.huge, -math.huge, -math.huge
		for _, frame in frames do
			minY, maxY = math.min(minY, frame.focus.Y), math.max(maxY, frame.focus.Y)
			maxCharacterY = math.max(maxCharacterY, frame.character.Y)
		end
		H.report("hauteur du saut", string.format("%.2f studs", maxCharacterY - 3))
		H.report("mouvement vertical de la caméra", string.format("%.4f studs", maxY - minY))
		H.expectGreaterOrEqual(maxCharacterY - 3, 5, "le saut a bien eu lieu")
		H.expectLessOrEqual(maxY - minY, 1e-3, "mouvement vertical de la caméra")
	end)

	H.test("escaliers (marches de 1 stud) : montée douce", function()
		local frames = run({
			duration = 6,
			input = function(t)
				return if t < 4 then Vector3.new(0, 0, -1) else Vector3.zero
			end,
			ground = function(_x, z)
				return math.clamp(math.floor(-z / 2), 0, 20)
			end,
		})
		local worstVerticalAccel = 0
		for i = 3, #frames do
			local a, b, c = frames[i - 2].focus.Y, frames[i - 1].focus.Y, frames[i].focus.Y
			worstVerticalAccel = math.max(worstVerticalAccel, math.abs(c - 2 * b + a) * 3600)
		end
		local last = frames[#frames]
		H.report("accélération verticale max", string.format("%.1f studs/s²", worstVerticalAccel))
		H.report("écart vertical final", string.format("%.3f studs", math.abs(last.focus.Y - last.character.Y)))
		H.expectLessOrEqual(worstVerticalAccel, MAX_ACCELERATION, "accélération verticale")
		H.expectLessOrEqual(math.abs(last.focus.Y - last.character.Y), 0.05, "hauteur finale")
	end)

	H.test("chute d'un rebord de 20 studs : la caméra suit vers le bas", function()
		local frames = run({
			duration = 5,
			input = function(t)
				return if t < 1.5 then Vector3.new(1, 0, 0) else Vector3.zero
			end,
			ground = function(x)
				return if x < 10 then 20 else 0
			end,
			start = Vector3.new(0, 23, 0),
		})
		local last = frames[#frames]
		H.expectLessOrEqual(math.abs(last.focus.Y - last.character.Y), 0.05, "hauteur finale")
	end)

	H.group("Réglages modifiés en cours de partie")

	H.test("changement d'angle 55° -> 70° : transition progressive", function()
		local rig, config = newRig()
		local previousPitch = rig.Pitch
		local worstStep = 0
		run({
			rig = rig,
			duration = 3,
			input = function(t)
				if t > 1 then
					config.Rig.Pitch = 70
				end
				return Vector3.zero
			end,
			obstruction = function()
				worstStep = math.max(worstStep, math.abs(rig.Pitch - previousPitch))
				previousPitch = rig.Pitch
				return nil
			end,
		})
		H.report("variation max d'angle par image", string.format("%.2f°", worstStep))
		H.expectLessOrEqual(worstStep, 1.5, "variation d'angle par image")
		H.expectNear(rig.Pitch, 70, 0.1, "angle final")
	end)
end
