-- Ressorts et géométrie.
return function(H, _context)
	local Spring = H.module("src/client/Client/Camera/Spring.luau")
	local CameraMath = H.module("src/client/Client/Camera/CameraMath.luau")
	local CameraConfig = H.module("src/client/Client/Config/CameraConfig.luau")

	H.group("Ressort amorti")

	H.test("résultat identique quel que soit le découpage du temps (cible fixe)", function()
		for _, damping in { 0.5, 1, 1.8 } do
			local coarse = Spring.new(10, 0, 2.2, damping)
			coarse:Step(0, 0.5)
			local fine = Spring.new(10, 0, 2.2, damping)
			for _ = 1, 120 do
				fine:Step(0, 0.5 / 120)
			end
			H.expectNear(fine.Position, coarse.Position, 1e-9, `position (amortissement {damping})`)
			H.expectNear(fine.Velocity, coarse.Velocity, 1e-9, `vitesse (amortissement {damping})`)
		end
	end)

	H.test("cible en mouvement linéaire : résultat identique quel que soit le découpage", function()
		for _, damping in { 0.5, 1, 1.8 } do
			local coarse = Spring.new(0, 0, 2.2, damping)
			coarse:Step(0, 1 / 60)
			coarse:Step(16 * 0.25, 0.25)
			local fine = Spring.new(0, 0, 2.2, damping)
			fine:Step(0, 1 / 60)
			for i = 1, 60 do
				fine:Step(16 * 0.25 * i / 60, 0.25 / 60)
			end
			H.expectNear(fine.Position, coarse.Position, 1e-9, `position (amortissement {damping})`)
			H.expectNear(fine.Velocity, coarse.Velocity, 1e-9, `vitesse (amortissement {damping})`)
		end
	end)

	H.test("amortissement critique : aucun dépassement de la cible", function()
		local spring = Spring.new(10, 0, 2.2, 1)
		for _ = 1, 600 do
			spring:Step(0, 1 / 60)
			H.expectGreaterOrEqual(spring.Position, -1e-9, "position")
		end
	end)

	H.test("stable avec un très grand pas de temps (ralentissement)", function()
		local spring = Spring.new(10, 0, 2.2, 1)
		spring:Step(0, 5)
		H.expectTrue(spring.Position == spring.Position, "NaN")
		H.expectNear(spring.Position, 0, 1e-6, "position après 5 s")
	end)

	H.test("retard théorique d'un ressort critique = 2 / omega", function()
		local spring = Spring.new(0, 0, 2.2, 1)
		local target = 0
		for _ = 1, 600 do
			target += 16 / 60
			spring:Step(target, 1 / 60)
		end
		local expected = 16 * Spring.steadyStateLagTime(2.2, 1)
		H.expectNear(target - spring.Position, expected, 0.01, "retard en studs")
	end)

	H.group("Géométrie de la caméra")

	H.test("orientation : Yaw 0 regarde vers -Z (nord), inclinée de Pitch", function()
		local look = CameraMath.lookVector(0, 55)
		H.expectNear(look.X, 0, 1e-6, "X")
		H.expectNear(look.Y, -math.sin(math.rad(55)), 1e-6, "Y")
		H.expectNear(look.Z, -math.cos(math.rad(55)), 1e-6, "Z")
		H.expectNear(look.Magnitude, 1, 1e-6, "norme")
	end)

	H.test("le point suivi est exactement au centre de l'écran", function()
		local look = CameraMath.lookVector(0, 55)
		local focus = Vector3.new(10, 3, -20)
		local x, y = CameraMath.projectToScreen(focus - look * 60, look, 40, 16 / 9, focus)
		H.expectNear(x, 0, 1e-5, "x")
		H.expectNear(y, 0, 1e-5, "y")
	end)

	H.test("FOV selon le format d'écran (largeur visible garantie)", function()
		local lens = CameraConfig.Lens
		local referenceWidth = CameraMath.verticalToHorizontal(lens.FieldOfView, lens.ReferenceAspectRatio)
		local cappedWidth = CameraMath.verticalToHorizontal(lens.FieldOfView, lens.MaxAspectRatio)
		local formats = {
			{ "4:3 (tablette)", 4 / 3 },
			{ "16:10", 16 / 10 },
			{ "16:9 (référence)", 16 / 9 },
			{ "19.5:9 (téléphone)", 19.5 / 9 },
			{ "21:9 (ultra-large)", 21 / 9 },
			{ "32:9 (super ultra-large)", 32 / 9 },
		}
		for _, format in formats do
			local aspect = format[2]
			local vertical = CameraMath.verticalFieldOfView(lens, aspect)
			local horizontal = CameraMath.verticalToHorizontal(vertical, aspect)
			H.report(format[1], string.format("FOV vertical %.1f°, horizontal %.1f°", vertical, horizontal))
			H.expectGreaterOrEqual(horizontal, referenceWidth - 1e-6, "largeur visible " .. format[1])
			H.expectLessOrEqual(horizontal, cappedWidth + 1e-6, "largeur plafonnée " .. format[1])
		end
		local portrait = CameraMath.verticalFieldOfView(lens, 9 / 19.5)
		H.report("9:19.5 (portrait)", string.format("FOV vertical %.1f° (plafonné)", portrait))
		H.expectNear(portrait, lens.MaxFieldOfView, 1e-6, "portrait plafonné")
	end)

	H.test("zone visible avec les réglages par défaut (référence 16:9)", function()
		local framing = CameraMath.framing(CameraConfig.Rig.Pitch, CameraConfig.Rig.Distance, CameraConfig.Lens.FieldOfView, 16 / 9)
		H.report("hauteur caméra", string.format("%.1f studs", framing.height))
		H.report("recul horizontal", string.format("%.1f studs", framing.horizontalDistance))
		H.report("sol visible devant (haut d'écran)", string.format("%.1f studs", framing.groundAhead))
		H.report("sol visible derrière (bas d'écran)", string.format("%.1f studs", framing.groundBehind))
		H.report("largeur visible au personnage", string.format("%.1f studs", framing.widthAtFocus))
		H.report("personnage de 5 studs à l'écran", string.format("%.1f %% de la hauteur", 500 / framing.heightAtFocus))
		H.expectTrue(framing.groundAhead ~= nil, "l'horizon ne doit pas être visible")
		H.expectGreaterOrEqual(framing.widthAtFocus / 2, 30, "demi-largeur visible")
		H.expectGreaterOrEqual(framing.groundBehind, 15, "sol visible derrière")
	end)
end
