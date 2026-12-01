-- Validation de la configuration et du schéma.
return function(H, _context)
	local Schema = H.module("src/client/Client/Config/CameraConfigSchema.luau")
	local CameraConfig = H.module("src/client/Client/Config/CameraConfig.luau")

	local function withChange(path: string, value: any)
		local copy = Schema.deepCopy(CameraConfig)
		Schema.set(copy, path, value)
		return Schema.validate(copy)
	end

	H.group("Configuration")

	H.test("la configuration par défaut est valide", function()
		local errors = Schema.validate(CameraConfig)
		H.expectTrue(#errors == 0, "erreurs : " .. table.concat(errors, " | "))
	end)

	H.test("chaque entrée du schéma existe dans CameraConfig", function()
		for _, entry in Schema.Entries do
			H.expectTrue(Schema.get(CameraConfig, entry.path) ~= nil, "absent : " .. entry.path)
		end
	end)

	H.test("chaque valeur de CameraConfig est décrite par le schéma", function()
		for section, values in CameraConfig do
			for key in values do
				H.expectTrue(Schema.findEntry(section .. "." .. key) ~= nil, `non décrit : {section}.{key}`)
			end
		end
	end)

	H.test("valeurs invalides refusées avec un message explicite", function()
		local cases = {
			{ "Rig.Pitch", 95 },
			{ "Rig.Pitch", 0 / 0 },
			{ "Rig.Mode", "Libre" },
			{ "Lens.FieldOfView", 80 }, -- au-delà de MaxFieldOfView = 70
			{ "Follow.DampingRatio", "1" },
			{ "Fade.SampleHeights", {} },
			{ "Collision.MinDistance", 70 }, -- >= distance caméra
			{ "Collision.MaxIterations", 2.5 },
			{ "Follow.FreezeOnDeath", 1 },
		}
		for _, case in cases do
			local errors = withChange(case[1], case[2])
			H.expectTrue(#errors > 0, `{case[1]} = {tostring(case[2])} aurait dû être refusé`)
		end
	end)

	H.test("mode Offset : angle et distance déduits de Height/HorizontalDistance", function()
		local copy = Schema.deepCopy(CameraConfig)
		copy.Rig.Mode = "Offset"
		local pitch, distance = Schema.resolveRig(copy)
		H.expectNear(pitch, CameraConfig.Rig.Pitch, 0.05, "angle déduit")
		H.expectNear(distance, CameraConfig.Rig.Distance, 0.05, "distance déduite")
		H.expectTrue(#Schema.validate(copy) == 0, "mode Offset par défaut invalide")

		copy.Rig.Height = 1
		copy.Rig.HorizontalDistance = 100
		H.expectTrue(#Schema.validate(copy) > 0, "angle déduit de 0.6° aurait dû être refusé")
	end)

	H.test("deepCopy ne partage aucune table avec l'original", function()
		local copy = Schema.deepCopy(CameraConfig)
		copy.Fade.SampleHeights[1] = 99
		copy.Rig.Pitch = 12
		H.expectTrue(CameraConfig.Fade.SampleHeights[1] ~= 99 and CameraConfig.Rig.Pitch ~= 12, "copie superficielle")
	end)
end
