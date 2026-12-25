-- Polyhedral Dice Roller (d4, d6, d8, d10, d12, d20, d100) — Custom OBS Studio Source Plugin (Lua)
-- Registers a native "Polyhedral Dice Roller (d4-d100)" video source in OBS Studio with:
--   * Custom 3D-faceted sprites for d4, d6, d8, d10, d12, d20, and dual-die d100 percentile (4 color themes)
--   * Multi-bounce throw physics, world-aligned impact squash & stretch, spin, and dynamic ground shadows
--   * Rapidly cycling face numbers while tumbling, locking cleanly onto the rolled value
--   * High-contrast modular result banner + max-roll golden sunburst / min-roll crimson shake effects
--   * Global hotkeys for Active Die + individual Roll d4 / d6 / d8 / d10 / d12 / d20 / d100 hotkeys

local obs = obslua
local bit = require("bit")

-- Canvas & sprite layout constants (sized so peak bounce, glow, dual d100, and banner never clip)
local CANVAS_W = 900
local CANVAS_H = 680
local DIE_SIZE_SINGLE = 320
local DIE_SIZE_DUAL = 280
local DIE_REST_X = 450
local DIE_REST_Y = 335
local DIE_START_X = 155
local DUAL_LEFT_X = 305
local DUAL_RIGHT_X = 595
local SHADOW_Y = 472

local PLAQUE_SRC_W = 680
local PLAQUE_SRC_H = 164
local BANNER_SCALE_BASE = 560.0 / PLAQUE_SRC_W
local BANNER_Y = 585

local THEMES = { "crimson", "sapphire", "emerald", "obsidian" }
local PARTNER_THEME = {
	crimson  = "obsidian",
	sapphire = "obsidian",
	emerald  = "obsidian",
	obsidian = "crimson",
}

local DIE_ORDER = { "d4", "d6", "d8", "d10", "d12", "d20", "d100" }
local BODY_SHAPES = { "d4", "d6", "d8", "d10", "d12", "d20" }

-- Exact front-face geometric centers & scales (computed from 3D polyhedron projections)
local DICE_DEFS = {
	d4   = { sides = 4,   body = "d4",  ox = 0.0, oy =  0.1155, face_scale = 0.94, dual = false, label = "D4" },
	d6   = { sides = 6,   body = "d6",  ox = 0.0, oy =  0.0000, face_scale = 1.16, dual = false, label = "D6" },
	d8   = { sides = 8,   body = "d8",  ox = 0.0, oy = -0.0681, face_scale = 0.90, dual = false, label = "D8" },
	d10  = { sides = 10,  body = "d10", ox = 0.0, oy = -0.0033, face_scale = 0.92, dual = false, label = "D10" },
	d12  = { sides = 12,  body = "d12", ox = 0.0, oy =  0.0000, face_scale = 1.05, dual = false, label = "D12" },
	d20  = { sides = 20,  body = "d20", ox = 0.0, oy =  0.0080, face_scale = 0.96, dual = false, label = "D20" },
	d100 = { sides = 100, body = "d10", ox = 0.0, oy = -0.0033, face_scale = 0.92, dual = true,  label = "D100" },
}

local TENS_LABELS = { "00", "10", "20", "30", "40", "50", "60", "70", "80", "90" }
local ONES_LABELS = { "0", "1", "2", "3", "4", "5", "6", "7", "8", "9" }

-- Track all live source instances so global hotkeys & Scripts panel buttons can trigger rolls
local active_instances = {}
local hotkey_ids = {
	active = obs.OBS_INVALID_HOTKEY_ID,
	d4     = obs.OBS_INVALID_HOTKEY_ID,
	d6     = obs.OBS_INVALID_HOTKEY_ID,
	d8     = obs.OBS_INVALID_HOTKEY_ID,
	d10    = obs.OBS_INVALID_HOTKEY_ID,
	d12    = obs.OBS_INVALID_HOTKEY_ID,
	d20    = obs.OBS_INVALID_HOTKEY_ID,
	d100   = obs.OBS_INVALID_HOTKEY_ID,
}

-- Seed RNG once cleanly
math.randomseed(os.time() + math.floor(os.clock() * 100000))
for _ = 1, 8 do
	math.random()
end

--------------------------------------------------------------------------------
-- Math, Easing & Dice Helpers
--------------------------------------------------------------------------------

local function clamp(val, lo, hi)
	if val < lo then return lo end
	if val > hi then return hi end
	return val
end

local function ease_out_cubic(t)
	local u = 1.0 - clamp(t, 0.0, 1.0)
	return 1.0 - (u * u * u)
end

local function ease_out_back(t)
	t = clamp(t, 0.0, 1.0)
	local c1 = 1.70158
	local c3 = c1 + 1.0
	local u = t - 1.0
	return 1.0 + c3 * u * u * u + c1 * u * u
end

local function get_die_def(die_type)
	return DICE_DEFS[die_type] or DICE_DEFS["d20"]
end

local function split_d100_labels(val)
	val = clamp(math.floor(val), 1, 100)
	if val == 100 then
		return "00", "0"
	end
	local tens = math.floor(val / 10) * 10
	local ones = val % 10
	return string.format("%02d", tens), tostring(ones)
end

local function roll_die_value(die_type, mode)
	local def = get_die_def(die_type)
	local sides = def.sides
	local r1 = math.random(1, sides)
	if mode == "advantage" then
		local r2 = math.random(1, sides)
		local kept = math.max(r1, r2)
		obs.script_log(obs.LOG_INFO, string.format("[Dice Roller] %s Advantage: (%d, %d) -> %d", def.label, r1, r2, kept))
		return kept
	elseif mode == "disadvantage" then
		local r2 = math.random(1, sides)
		local kept = math.min(r1, r2)
		obs.script_log(obs.LOG_INFO, string.format("[Dice Roller] %s Disadvantage: (%d, %d) -> %d", def.label, r1, r2, kept))
		return kept
	else
		obs.script_log(obs.LOG_INFO, string.format("[Dice Roller] %s Rolled: %d", def.label, r1))
		return r1
	end
end

local function get_result_style(die_type, value)
	local def = get_die_def(die_type)
	if value >= def.sides then
		return "crit"
	elseif value <= 1 then
		return "fail"
	end
	return "normal"
end

-- Computes die animation pose during the rolling phase (u in [0, 1])
local function compute_roll_pose(u, start_x, rest_x, spin_dir, turns, peak_scale)
	u = clamp(u, 0.0, 1.0)
	peak_scale = peak_scale or 1.0

	-- Horizontal throw travel with smooth deceleration
	local x = start_x + (rest_x - start_x) * ease_out_cubic(u)

	-- 3 damped parabolic bounces
	local height = 0.0
	local squash = 0.0

	if u < 0.46 then
		local bt = u / 0.46
		height = ((1.0 - bt) * 60.0 + 4.0 * bt * (1.0 - bt) * 145.0) * peak_scale
	elseif u < 0.76 then
		local bt = (u - 0.46) / 0.30
		height = 4.0 * bt * (1.0 - bt) * 86.0 * peak_scale
		if bt < 0.22 then
			squash = math.sin((bt / 0.22) * math.pi) * 0.14
		end
	elseif u < 0.94 then
		local bt = (u - 0.76) / 0.18
		height = 4.0 * bt * (1.0 - bt) * 26.0 * peak_scale
		if bt < 0.28 then
			squash = math.sin((bt / 0.28) * math.pi) * 0.08
		end
	else
		local bt = (u - 0.94) / 0.06
		height = 4.0 * bt * (1.0 - bt) * 5.0 * peak_scale
		squash = math.sin(bt * math.pi) * 0.035
	end

	-- Spin decelerates cleanly to 0 rad (exact integer multiple of 2*pi)
	local angle = spin_dir * (turns * 2.0 * math.pi) * (1.0 - ease_out_cubic(u))

	-- World-aligned impact squash & subtle airborne stretch
	local stretch = clamp(height / 210.0, 0.0, 1.0) * 0.045
	local sx = 1.0 + squash - stretch * 0.6
	local sy = 1.0 - squash + stretch
	local y = DIE_REST_Y - height + (squash * 28.0)

	return x, y, height, angle, sx, sy
end

--------------------------------------------------------------------------------
-- Graphics Resource Loading & Drawing
--------------------------------------------------------------------------------

local function load_image(path)
	local img = obs.gs_image_file()
	obs.gs_image_file_init(img, path)
	obs.obs_enter_graphics()
	obs.gs_image_file_init_texture(img)
	obs.obs_leave_graphics()
	if not img.loaded then
		obs.script_log(obs.LOG_WARNING, "[Dice Roller] Failed to load texture: " .. tostring(path))
	end
	return img
end

local function free_image(img)
	if img ~= nil then
		obs.gs_image_file_free(img)
	end
end

local function draw_tex_raw(data, texture, w, h, alpha)
	if data.effect ~= nil and data.param_image ~= nil and data.param_opacity ~= nil then
		obs.gs_effect_set_texture(data.param_image, texture)
		obs.gs_effect_set_float(data.param_opacity, alpha)
		while obs.gs_effect_loop(data.effect, "Draw") do
			obs.gs_draw_sprite(texture, 0, math.floor(w + 0.5), math.floor(h + 0.5))
		end
	else
		local fallback = obs.obs_get_base_effect(obs.OBS_EFFECT_DEFAULT)
		while obs.gs_effect_loop(fallback, "Draw") do
			obs.obs_source_draw(texture, 0, 0, math.floor(w + 0.5), math.floor(h + 0.5), false)
		end
	end
end

local function draw_centered_sprite(data, texture, cx, cy, w, h, angle, sx, sy, alpha)
	if texture == nil or alpha <= 0.004 then
		return
	end
	alpha = clamp(alpha, 0.0, 1.0)

	obs.gs_matrix_push()
	obs.gs_matrix_translate3f(cx, cy, 0.0)
	if sx ~= 1.0 or sy ~= 1.0 then
		obs.gs_matrix_scale3f(sx, sy, 1.0)
	end
	if angle ~= 0.0 then
		obs.gs_matrix_rotaa4f(0.0, 0.0, 1.0, angle)
	end
	obs.gs_matrix_translate3f(-w * 0.5, -h * 0.5, 0.0)
	draw_tex_raw(data, texture, w, h, alpha)
	obs.gs_matrix_pop()
end

-- Draws a die body + its face glyph rigidly locked to the front facet's geometric center
local function draw_die_with_face(data, body_tex, face_tex, def, cx, cy, die_size, angle, sx, sy, alpha)
	if body_tex == nil or alpha <= 0.004 then
		return
	end
	alpha = clamp(alpha, 0.0, 1.0)

	obs.gs_matrix_push()
	obs.gs_matrix_translate3f(cx, cy, 0.0)
	if sx ~= 1.0 or sy ~= 1.0 then
		obs.gs_matrix_scale3f(sx, sy, 1.0)
	end
	if angle ~= 0.0 then
		obs.gs_matrix_rotaa4f(0.0, 0.0, 1.0, angle)
	end

	-- 1. Polyhedral body centered at local (0, 0)
	obs.gs_matrix_push()
	obs.gs_matrix_translate3f(-die_size * 0.5, -die_size * 0.5, 0.0)
	draw_tex_raw(data, body_tex, die_size, die_size, alpha)
	obs.gs_matrix_pop()

	-- 2. Face number centered on the exact front facet centroid in local die space
	if face_tex ~= nil then
		local face_draw_size = die_size * 0.5 * def.face_scale
		local fx = def.ox * die_size
		local fy = def.oy * die_size
		obs.gs_matrix_push()
		obs.gs_matrix_translate3f(fx - face_draw_size * 0.5, fy - face_draw_size * 0.5, 0.0)
		draw_tex_raw(data, face_tex, face_draw_size, face_draw_size, alpha)
		obs.gs_matrix_pop()
	end

	obs.gs_matrix_pop()
end

-- Draws the modular result banner plaque + subtitle + dynamically composed result text (1..100)
local function draw_result_banner(data, die_type, value, cx, cy, scale, alpha)
	if alpha <= 0.004 then
		return
	end
	alpha = clamp(alpha, 0.0, 1.0)

	local style = get_result_style(die_type, value)
	local plaque = data.plaques[style]
	if plaque == nil or plaque.texture == nil then
		return
	end

	local total_scale = scale * BANNER_SCALE_BASE

	obs.gs_matrix_push()
	obs.gs_matrix_translate3f(cx, cy, 0.0)
	obs.gs_matrix_scale3f(total_scale, total_scale, 1.0)
	obs.gs_matrix_translate3f(-PLAQUE_SRC_W * 0.5, -PLAQUE_SRC_H * 0.5, 0.0)

	-- 1. Beveled plaque background
	draw_tex_raw(data, plaque.texture, PLAQUE_SRC_W, PLAQUE_SRC_H, alpha)

	-- 2. Top subtitle strip (e.g. "D8 ROLL RESULT", "NATURAL 20 • CRITICAL HIT!", "D100 • PERFECT 100!")
	local sub = data.subtitles[die_type .. "_" .. style]
	if sub ~= nil and sub.texture ~= nil then
		obs.gs_matrix_push()
		obs.gs_matrix_translate3f(0.0, 22.0, 0.0)
		draw_tex_raw(data, sub.texture, 680, 44, alpha)
		obs.gs_matrix_pop()
	end

	-- 3. Compose headline tokens cleanly centered horizontally
	--    Each token entry: { img = gs_image_file, w = draw_w, advance = advance_w }
	local tokens = {}
	local function add_word(key, w, adv)
		local img = data.words[key]
		if img ~= nil and img.texture ~= nil then
			table.insert(tokens, { img = img, w = w, h = 96, adv = adv })
		end
	end

	if die_type == "d20" and style == "crit" then
		add_word("nat_crit", 180, 184)
	elseif die_type == "d20" and style == "fail" then
		add_word("nat_fail", 180, 184)
	elseif style == "crit" then
		add_word("max_crit", 190, 194)
	elseif style == "fail" then
		add_word("rolled_fail", 310, 314)
	else
		add_word("rolled_normal", 310, 314)
	end

	-- Small gap between word and digits
	table.insert(tokens, { img = nil, w = 0, h = 96, adv = 16 })

	local num_str = tostring(math.floor(value))
	for i = 1, #num_str do
		local ch = num_str:sub(i, i)
		local d_img = data.digits[style .. "_" .. ch]
		if d_img ~= nil and d_img.texture ~= nil then
			table.insert(tokens, { img = d_img, w = 54, h = 96, adv = 46 })
		end
	end

	if style == "crit" then
		add_word("bang_crit", 36, 30)
	elseif die_type == "d20" and style == "fail" then
		add_word("bang_fail", 36, 30)
	end

	local total_w = 0
	for _, tok in ipairs(tokens) do
		total_w = total_w + tok.adv
	end

	local cur_x = (PLAQUE_SRC_W - total_w) * 0.5
	local row_y = 56.0
	for _, tok in ipairs(tokens) do
		if tok.img ~= nil then
			local dx = cur_x + (tok.adv - tok.w) * 0.5
			obs.gs_matrix_push()
			obs.gs_matrix_translate3f(dx, row_y, 0.0)
			draw_tex_raw(data, tok.img.texture, tok.w, tok.h, alpha)
			obs.gs_matrix_pop()
		end
		cur_x = cur_x + tok.adv
	end

	obs.gs_matrix_pop()
end

--------------------------------------------------------------------------------
-- Roll State Triggers
--------------------------------------------------------------------------------

local function get_face_image(data, label, style)
	if style == "crit" and data.faces_crit[label] ~= nil then
		return data.faces_crit[label]
	elseif style == "fail" and data.faces_fail[label] ~= nil then
		return data.faces_fail[label]
	end
	return data.faces[label]
end

local function trigger_roll(data, die_override, forced_value)
	if data == nil then
		return
	end

	local active_die = die_override or data.die_type
	if DICE_DEFS[active_die] == nil then
		active_die = data.die_type
	end

	-- Respect "Lock Source to Selected Die Type" when triggered by a different die's hotkey
	if die_override ~= nil and data.lock_die_type and die_override ~= data.die_type then
		return
	end

	data.active_die = active_die
	local def = get_die_def(active_die)
	local result = forced_value or roll_die_value(active_die, data.roll_mode)
	result = clamp(math.floor(result), 1, def.sides)

	data.state = "rolling"
	data.state_time = 0.0
	data.target_result = result
	data.glow_angle = 0.0
	data.visible_alpha = 1.0

	if def.dual then
		data.target_tens, data.target_ones = split_d100_labels(result)
		data.display_face = TENS_LABELS[math.random(1, 10)]
		data.display_face_2 = ONES_LABELS[math.random(1, 10)]
		data.face_cycle_timer = 0.0
		data.face_cycle_timer_2 = 0.0
		data.spin_dir = (math.random(0, 1) == 0) and 1.0 or -1.0
		data.spin_dir_2 = -data.spin_dir
	else
		data.display_face = tostring(math.random(1, def.sides))
		data.face_cycle_timer = 0.0
		data.spin_dir = (math.random(0, 1) == 0) and 1.0 or -1.0
	end
end

local function trigger_roll_all(die_override, forced_value)
	for _, data in pairs(active_instances) do
		trigger_roll(data, die_override, forced_value)
	end
end

--------------------------------------------------------------------------------
-- OBS Source Definition ("Polyhedral Dice Roller (d4-d100)")
--------------------------------------------------------------------------------

local source_def = {}
source_def.id = "polyhedral_dice_roller_source"
source_def.type = obs.OBS_SOURCE_TYPE_INPUT
source_def.output_flags = bit.bor(obs.OBS_SOURCE_VIDEO, obs.OBS_SOURCE_CUSTOM_DRAW)

source_def.get_name = function()
	return "Polyhedral Dice Roller (d4-d100)"
end

source_def.get_width = function(data)
	return CANVAS_W
end

source_def.get_height = function(data)
	return CANVAS_H
end

source_def.get_defaults = function(settings)
	obs.obs_data_set_default_string(settings, "die_type", "d20")
	obs.obs_data_set_default_string(settings, "theme", "crimson")
	obs.obs_data_set_default_string(settings, "roll_mode", "normal")
	obs.obs_data_set_default_double(settings, "roll_duration", 1.65)
	obs.obs_data_set_default_bool(settings, "show_banner", true)
	obs.obs_data_set_default_bool(settings, "roll_on_show", true)
	obs.obs_data_set_default_bool(settings, "lock_die_type", false)
	obs.obs_data_set_default_bool(settings, "auto_hide", false)
	obs.obs_data_set_default_double(settings, "hold_duration", 4.5)
end

source_def.update = function(data, settings)
	local new_die = obs.obs_data_get_string(settings, "die_type")
	if DICE_DEFS[new_die] == nil then
		new_die = "d20"
	end
	local die_changed = (new_die ~= data.die_type)
	data.die_type = new_die

	local new_theme = obs.obs_data_get_string(settings, "theme")
	if PARTNER_THEME[new_theme] == nil then
		new_theme = "crimson"
	end
	data.theme = new_theme

	data.roll_mode = obs.obs_data_get_string(settings, "roll_mode")
	data.roll_duration = clamp(obs.obs_data_get_double(settings, "roll_duration"), 0.5, 4.0)
	data.show_banner = obs.obs_data_get_bool(settings, "show_banner")
	data.roll_on_show = obs.obs_data_get_bool(settings, "roll_on_show")
	data.lock_die_type = obs.obs_data_get_bool(settings, "lock_die_type")
	data.auto_hide = obs.obs_data_get_bool(settings, "auto_hide")
	data.hold_duration = clamp(obs.obs_data_get_double(settings, "hold_duration"), 1.0, 30.0)

	-- Update idle preview when user picks a different die type in Properties
	if die_changed and (data.state == "idle" or data.state == "hidden") then
		data.active_die = data.die_type
		local def = get_die_def(data.active_die)
		data.target_result = def.sides
		if def.dual then
			data.target_tens, data.target_ones = split_d100_labels(100)
			data.display_face = data.target_tens
			data.display_face_2 = data.target_ones
		else
			data.display_face = tostring(def.sides)
		end
	end

	if not data.auto_hide and data.state == "hidden" then
		data.state = "idle"
		data.visible_alpha = 1.0
	end
end

source_def.create = function(settings, source)
	local base = script_path()
	local data = {
		source = source,
		die_type = "d20",
		active_die = "d20",
		theme = "crimson",
		roll_mode = "normal",
		roll_duration = 1.65,
		show_banner = true,
		roll_on_show = true,
		lock_die_type = false,
		auto_hide = false,
		hold_duration = 4.5,

		-- Animation state: "idle" | "rolling" | "reveal" | "fadeout" | "hidden"
		state = "idle",
		state_time = 0.0,
		target_result = 20,
		target_tens = "00",
		target_ones = "0",
		display_face = "20",
		display_face_2 = "0",
		face_cycle_timer = 0.0,
		face_cycle_timer_2 = 0.0,
		spin_dir = 1.0,
		spin_dir_2 = -1.0,
		glow_angle = 0.0,
		visible_alpha = 1.0,

		bodies = {},
		faces = {},
		faces_crit = {},
		faces_fail = {},
		plaques = {},
		subtitles = {},
		digits = {},
		words = {},
		shadow = nil,
		glow_crit = nil,
		glow_fail = nil,
		effect = nil,
		param_image = nil,
		param_opacity = nil,
	}

	-- 1. Load custom opacity shader
	obs.obs_enter_graphics()
	data.effect = obs.gs_effect_create_from_file(base .. "dice_opacity.effect", nil)
	if data.effect ~= nil then
		data.param_image = obs.gs_effect_get_param_by_name(data.effect, "image")
		data.param_opacity = obs.gs_effect_get_param_by_name(data.effect, "opacity")
	else
		obs.script_log(obs.LOG_WARNING, "[Dice Roller] Could not load dice_opacity.effect; using default shader.")
	end
	obs.obs_leave_graphics()

	-- 2. Load polyhedral bodies (6 shapes x 4 themes = 24 textures)
	for _, shape in ipairs(BODY_SHAPES) do
		for _, th in ipairs(THEMES) do
			local key = shape .. "_" .. th
			data.bodies[key] = load_image(base .. "assets/bodies/" .. key .. ".png")
		end
	end

	-- 3. Load shadow & crit/fail halos
	data.shadow = load_image(base .. "assets/shadow.png")
	data.glow_crit = load_image(base .. "assets/glow_crit.png")
	data.glow_fail = load_image(base .. "assets/glow_fail.png")

	-- 4. Load modular face glyphs (0..20 + tens 00,30..90 + crit/fail styles)
	for n = 0, 20 do
		local lbl = tostring(n)
		data.faces[lbl] = load_image(base .. "assets/faces/face_" .. lbl .. ".png")
	end
	for _, lbl in ipairs({ "00", "30", "40", "50", "60", "70", "80", "90" }) do
		data.faces[lbl] = load_image(base .. "assets/faces/face_" .. lbl .. ".png")
	end
	for _, lbl in ipairs({ "0", "00", "4", "6", "8", "10", "12", "20" }) do
		data.faces_crit[lbl] = load_image(base .. "assets/faces/face_crit_" .. lbl .. ".png")
	end
	for _, lbl in ipairs({ "00", "1" }) do
		data.faces_fail[lbl] = load_image(base .. "assets/faces/face_fail_" .. lbl .. ".png")
	end

	-- 5. Load modular result banner plaques, subtitles, digits, and words
	for _, style in ipairs({ "normal", "crit", "fail" }) do
		data.plaques[style] = load_image(base .. "assets/banners/plaque_" .. style .. ".png")
		for d = 0, 9 do
			local dk = style .. "_" .. tostring(d)
			data.digits[dk] = load_image(base .. "assets/banners/digit_" .. dk .. ".png")
		end
		for _, die_key in ipairs(DIE_ORDER) do
			local sk = die_key .. "_" .. style
			data.subtitles[sk] = load_image(base .. "assets/banners/sub_" .. sk .. ".png")
		end
	end
	for _, wk in ipairs({ "rolled_normal", "rolled_fail", "max_crit", "nat_crit", "nat_fail", "bang_crit", "bang_fail" }) do
		data.words[wk] = load_image(base .. "assets/banners/word_" .. wk .. ".png")
	end

	source_def.update(data, settings)
	-- Initialize resting display to match configured die_type
	data.active_die = data.die_type
	local def = get_die_def(data.active_die)
	data.target_result = def.sides
	if def.dual then
		data.target_tens, data.target_ones = split_d100_labels(100)
		data.display_face = data.target_tens
		data.display_face_2 = data.target_ones
	else
		data.display_face = tostring(def.sides)
	end

	active_instances[data] = data
	return data
end

source_def.destroy = function(data)
	active_instances[data] = nil

	obs.obs_enter_graphics()
	for _, img in pairs(data.bodies) do free_image(img) end
	for _, img in pairs(data.faces) do free_image(img) end
	for _, img in pairs(data.faces_crit) do free_image(img) end
	for _, img in pairs(data.faces_fail) do free_image(img) end
	for _, img in pairs(data.plaques) do free_image(img) end
	for _, img in pairs(data.subtitles) do free_image(img) end
	for _, img in pairs(data.digits) do free_image(img) end
	for _, img in pairs(data.words) do free_image(img) end
	free_image(data.shadow)
	free_image(data.glow_crit)
	free_image(data.glow_fail)
	if data.effect ~= nil then
		obs.gs_effect_destroy(data.effect)
		data.effect = nil
	end
	obs.obs_leave_graphics()
end

source_def.show = function(data)
	if data.roll_on_show then
		trigger_roll(data, data.die_type, nil)
	end
end

source_def.get_properties = function(data)
	local props = obs.obs_properties_create()

	obs.obs_properties_add_button(props, "btn_roll", "Roll Selected Die Now!", function(p, prop)
		trigger_roll(data, data.die_type, nil)
		return false
	end)

	local p_die = obs.obs_properties_add_list(
		props,
		"die_type",
		"Dice Type",
		obs.OBS_COMBO_TYPE_LIST,
		obs.OBS_COMBO_FORMAT_STRING
	)
	obs.obs_property_list_add_string(p_die, "d4  (4-sided Pyramid)", "d4")
	obs.obs_property_list_add_string(p_die, "d6  (6-sided Cube)", "d6")
	obs.obs_property_list_add_string(p_die, "d8  (8-sided Octahedron)", "d8")
	obs.obs_property_list_add_string(p_die, "d10 (10-sided Kite)", "d10")
	obs.obs_property_list_add_string(p_die, "d12 (12-sided Dodecahedron)", "d12")
	obs.obs_property_list_add_string(p_die, "d20 (20-sided Icosahedron)", "d20")
	obs.obs_property_list_add_string(p_die, "d100 (Percentile Pair: 00-90 + 0-9)", "d100")

	local p_theme = obs.obs_properties_add_list(
		props,
		"theme",
		"Dice Color",
		obs.OBS_COMBO_TYPE_LIST,
		obs.OBS_COMBO_FORMAT_STRING
	)
	obs.obs_property_list_add_string(p_theme, "Ruby Crimson & Gold", "crimson")
	obs.obs_property_list_add_string(p_theme, "Arcane Sapphire & Silver", "sapphire")
	obs.obs_property_list_add_string(p_theme, "Emerald Jade & Gold", "emerald")
	obs.obs_property_list_add_string(p_theme, "Obsidian & Gold", "obsidian")

	local p_mode = obs.obs_properties_add_list(
		props,
		"roll_mode",
		"Roll Mode",
		obs.OBS_COMBO_TYPE_LIST,
		obs.OBS_COMBO_FORMAT_STRING
	)
	obs.obs_property_list_add_string(p_mode, "Normal (1 roll)", "normal")
	obs.obs_property_list_add_string(p_mode, "Advantage (Roll 2, keep highest)", "advantage")
	obs.obs_property_list_add_string(p_mode, "Disadvantage (Roll 2, keep lowest)", "disadvantage")

	obs.obs_properties_add_float_slider(props, "roll_duration", "Roll Duration (sec)", 0.6, 3.0, 0.05)
	obs.obs_properties_add_bool(props, "show_banner", "Show Result Banner")
	obs.obs_properties_add_bool(props, "roll_on_show", "Roll Automatically When Shown")
	obs.obs_properties_add_bool(props, "lock_die_type", "Lock Source to Selected Die Type")
	obs.obs_properties_add_bool(props, "auto_hide", "Auto-Hide After Result")
	obs.obs_properties_add_float_slider(props, "hold_duration", "Hold Result Before Hiding (sec)", 1.5, 15.0, 0.5)

	obs.obs_properties_add_button(props, "btn_test_max", "Preview Max Roll (Crit)", function(p, prop)
		local def = get_die_def(data.die_type)
		trigger_roll(data, data.die_type, def.sides)
		return false
	end)
	obs.obs_properties_add_button(props, "btn_test_min", "Preview Min Roll (1)", function(p, prop)
		trigger_roll(data, data.die_type, 1)
		return false
	end)

	return props
end

source_def.video_tick = function(data, seconds)
	local dt = clamp(seconds, 0.0, 0.1)
	data.state_time = data.state_time + dt

	local def = get_die_def(data.active_die)

	if data.state == "rolling" then
		local dur = data.roll_duration
		local u = clamp(data.state_time / dur, 0.0, 1.0)

		if def.dual then
			-- Cycle left (tens) die
			if u < 0.86 then
				local interval = 0.048 + 0.092 * (u * u)
				data.face_cycle_timer = data.face_cycle_timer + dt
				if data.face_cycle_timer >= interval then
					data.face_cycle_timer = 0.0
					local idx = math.random(1, 10)
					if TENS_LABELS[idx] == data.display_face then
						idx = (idx % 10) + 1
					end
					data.display_face = TENS_LABELS[idx]
				end
			else
				data.display_face = data.target_tens
			end

			-- Cycle right (ones) die slightly staggered
			local u2 = clamp((data.state_time - 0.06) / (dur - 0.06), 0.0, 1.0)
			if u2 < 0.88 then
				local interval2 = 0.044 + 0.096 * (u2 * u2)
				data.face_cycle_timer_2 = data.face_cycle_timer_2 + dt
				if data.face_cycle_timer_2 >= interval2 then
					data.face_cycle_timer_2 = 0.0
					local idx = math.random(1, 10)
					if ONES_LABELS[idx] == data.display_face_2 then
						idx = (idx % 10) + 1
					end
					data.display_face_2 = ONES_LABELS[idx]
				end
			else
				data.display_face_2 = data.target_ones
			end
		else
			-- Single polyhedral die face cycling
			if u < 0.88 then
				local interval = 0.045 + 0.095 * (u * u)
				data.face_cycle_timer = data.face_cycle_timer + dt
				if data.face_cycle_timer >= interval then
					data.face_cycle_timer = 0.0
					local n = math.random(1, def.sides)
					if tostring(n) == data.display_face then
						n = (n % def.sides) + 1
					end
					data.display_face = tostring(n)
				end
			else
				data.display_face = tostring(data.target_result)
			end
		end

		if data.state_time >= dur then
			data.state = "reveal"
			data.state_time = 0.0
			if def.dual then
				data.display_face = data.target_tens
				data.display_face_2 = data.target_ones
			else
				data.display_face = tostring(data.target_result)
			end
		end

	elseif data.state == "reveal" then
		data.glow_angle = data.glow_angle + dt * 0.55
		if data.auto_hide and data.state_time >= data.hold_duration then
			data.state = "fadeout"
			data.state_time = 0.0
		end

	elseif data.state == "fadeout" then
		local fade_dur = 0.55
		data.glow_angle = data.glow_angle + dt * 0.55
		data.visible_alpha = clamp(1.0 - (data.state_time / fade_dur), 0.0, 1.0)
		if data.state_time >= fade_dur then
			data.state = "hidden"
			data.visible_alpha = 0.0
		end
	end
end

source_def.video_render = function(data, effect)
	if data.state == "hidden" or data.visible_alpha <= 0.004 then
		return
	end

	local def = get_die_def(data.active_die)
	local body_img = data.bodies[def.body .. "_" .. data.theme] or data.bodies["d20_crimson"]
	if body_img == nil or body_img.texture == nil then
		return
	end

	local master_alpha = data.visible_alpha
	local result_style = get_result_style(data.active_die, data.target_result)
	local face_style = (data.state == "reveal" or data.state == "fadeout" or data.state == "idle") and result_style or "normal"

	local banner_alpha = 0.0
	local banner_scale = 1.0
	local banner_y = BANNER_Y
	local glow_alpha = 0.0
	local glow_scale = 1.0

	if data.state == "reveal" or data.state == "fadeout" then
		local rt = (data.state == "reveal") and data.state_time or data.hold_duration

		if result_style == "crit" or result_style == "fail" then
			local pulse = 1.0 + 0.06 * math.sin(rt * 4.2)
			glow_alpha = master_alpha * clamp(rt / 0.25, 0.0, 1.0) * 0.92
			glow_scale = pulse * (0.85 + 0.25 * ease_out_cubic(clamp(rt / 0.30, 0.0, 1.0)))
		end

		if data.show_banner then
			local bt = clamp(rt / 0.32, 0.0, 1.0)
			banner_alpha = master_alpha * clamp(rt / 0.16, 0.0, 1.0)
			banner_scale = 0.72 + 0.28 * ease_out_back(bt)
			banner_y = BANNER_Y + (1.0 - ease_out_cubic(bt)) * 22.0
		end
	elseif data.state == "idle" then
		if data.show_banner then
			banner_alpha = master_alpha
		end
	end

	-- Build render list of 1 die (d4..d20) or 2 dice (d100 percentile pair)
	local dice_draws = {}

	if def.dual then
		local partner = PARTNER_THEME[data.theme] or "obsidian"
		local body_img_2 = data.bodies["d10_" .. partner] or body_img

		local d1 = { x = DUAL_LEFT_X,  y = DIE_REST_Y, h = 0.0, ang = 0.0, sx = 1.0, sy = 1.0, a = master_alpha, size = DIE_SIZE_DUAL, body = body_img,   face = get_face_image(data, data.display_face, face_style) }
		local d2 = { x = DUAL_RIGHT_X, y = DIE_REST_Y, h = 0.0, ang = 0.0, sx = 1.0, sy = 1.0, a = master_alpha, size = DIE_SIZE_DUAL, body = body_img_2, face = get_face_image(data, data.display_face_2, face_style) }

		if data.state == "rolling" then
			local u1 = clamp(data.state_time / (data.roll_duration * 0.94), 0.0, 1.0)
			local u2 = clamp((data.state_time - 0.06) / (data.roll_duration - 0.06), 0.0, 1.0)
			d1.x, d1.y, d1.h, d1.ang, d1.sx, d1.sy = compute_roll_pose(u1, 120, DUAL_LEFT_X, data.spin_dir, 3.0, 0.96)
			d2.x, d2.y, d2.h, d2.ang, d2.sx, d2.sy = compute_roll_pose(u2, 185, DUAL_RIGHT_X, data.spin_dir_2, 3.0, 1.04)
			d1.a = master_alpha * clamp(u1 / 0.12, 0.0, 1.0)
			d2.a = master_alpha * clamp(u2 / 0.12, 0.0, 1.0)

		elseif data.state == "reveal" or data.state == "fadeout" then
			local rt = (data.state == "reveal") and data.state_time or data.hold_duration
			if rt < 0.28 then
				local bump = math.sin((rt / 0.28) * math.pi) * 0.11
				d1.sx, d1.sy = 1.0 + bump, 1.0 + bump
				d2.sx, d2.sy = 1.0 + bump, 1.0 + bump
			end
			if result_style == "fail" and rt < 0.42 then
				local decay = 1.0 - (rt / 0.42)
				local shx = math.sin(rt * 55.0) * 12.0 * decay
				local shang = math.sin(rt * 48.0) * 0.09 * decay
				d1.x, d1.ang = DUAL_LEFT_X + shx, shang
				d2.x, d2.ang = DUAL_RIGHT_X - shx, -shang
			end

		elseif data.state == "idle" then
			local bob1 = math.sin(data.state_time * 1.8) * 4.0
			local bob2 = math.sin(data.state_time * 1.8 + 0.9) * 4.0
			d1.y, d1.h = DIE_REST_Y + bob1, math.max(0.0, -bob1)
			d2.y, d2.h = DIE_REST_Y + bob2, math.max(0.0, -bob2)
		end

		dice_draws[1] = d1
		dice_draws[2] = d2
	else
		local d1 = {
			x = DIE_REST_X,
			y = DIE_REST_Y,
			h = 0.0,
			ang = 0.0,
			sx = 1.0,
			sy = 1.0,
			a = master_alpha,
			size = DIE_SIZE_SINGLE,
			body = body_img,
			face = get_face_image(data, data.display_face, face_style),
		}

		if data.state == "rolling" then
			local u = clamp(data.state_time / data.roll_duration, 0.0, 1.0)
			d1.x, d1.y, d1.h, d1.ang, d1.sx, d1.sy = compute_roll_pose(u, DIE_START_X, DIE_REST_X, data.spin_dir, 3.0, 1.0)
			d1.a = master_alpha * clamp(u / 0.12, 0.0, 1.0)

		elseif data.state == "reveal" or data.state == "fadeout" then
			local rt = (data.state == "reveal") and data.state_time or data.hold_duration
			if rt < 0.28 then
				local bump = math.sin((rt / 0.28) * math.pi) * 0.11
				d1.sx, d1.sy = 1.0 + bump, 1.0 + bump
			end
			if result_style == "fail" and rt < 0.42 then
				local decay = 1.0 - (rt / 0.42)
				d1.x = DIE_REST_X + math.sin(rt * 55.0) * 14.0 * decay
				d1.ang = math.sin(rt * 48.0) * 0.10 * decay
			end

		elseif data.state == "idle" then
			local bob = math.sin(data.state_time * 1.8) * 4.0
			d1.y = DIE_REST_Y + bob
			d1.h = math.max(0.0, -bob)
		end

		dice_draws[1] = d1
	end

	obs.gs_blend_state_push()
	obs.gs_reset_blend_state()

	-- 1. Ground shadows underneath each die
	if data.shadow ~= nil and data.shadow.texture ~= nil then
		for _, d in ipairs(dice_draws) do
			local h_norm = clamp(d.h / 210.0, 0.0, 1.0)
			local sh_scale = 1.0 - 0.42 * h_norm
			local sh_alpha = d.a * (0.78 - 0.45 * h_norm)
			draw_centered_sprite(
				data,
				data.shadow.texture,
				d.x,
				SHADOW_Y,
				d.size * 0.95,
				d.size * 0.95,
				0.0,
				sh_scale,
				sh_scale,
				sh_alpha
			)
		end
	end

	-- 2. Crit (golden sunburst) / Fail (crimson aura) halos behind dice
	if glow_alpha > 0.004 then
		local glow_img = (result_style == "crit") and data.glow_crit or data.glow_fail
		if glow_img ~= nil and glow_img.texture ~= nil then
			for _, d in ipairs(dice_draws) do
				draw_centered_sprite(
					data,
					glow_img.texture,
					d.x,
					d.y,
					d.size * 1.48,
					d.size * 1.48,
					data.glow_angle,
					glow_scale,
					glow_scale,
					glow_alpha
				)
			end
		end
	end

	-- 3. Polyhedral die bodies + rigidly aligned face numbers
	for _, d in ipairs(dice_draws) do
		local face_tex = (d.face ~= nil) and d.face.texture or nil
		draw_die_with_face(data, d.body.texture, face_tex, def, d.x, d.y, d.size, d.ang, d.sx, d.sy, d.a)
	end

	-- 4. High-contrast modular result banner
	if banner_alpha > 0.004 then
		draw_result_banner(data, data.active_die, data.target_result, DIE_REST_X, banner_y, banner_scale, banner_alpha)
	end

	obs.gs_blend_state_pop()
end

--------------------------------------------------------------------------------
-- OBS Script Lifecycle (Tools -> Scripts UI & Global Hotkeys)
--------------------------------------------------------------------------------

function script_description()
	return [[<h2>Polyhedral Dice Roller (d4, d6, d8, d10, d12, d20, d100)</h2>
<p>Registers a native <b>Polyhedral Dice Roller (d4-d100)</b> video source in OBS Studio.</p>
<ol>
  <li>Add <b>Polyhedral Dice Roller (d4-d100)</b> to any scene (<b>Sources &rarr; +</b>).</li>
  <li>Bind shortcuts in <b>Settings &rarr; Hotkeys</b> for <b>Roll Active Dice</b> or any individual die (<b>Roll d4</b> through <b>Roll d100</b>).</li>
</ol>]]
end

function script_properties()
	local props = obs.obs_properties_create()
	obs.obs_properties_add_button(props, "script_roll_active", "Roll Active Die", function(p, prop)
		trigger_roll_all(nil, nil)
		return false
	end)
	for _, die_key in ipairs(DIE_ORDER) do
		local label = "Roll " .. die_key
		obs.obs_properties_add_button(props, "script_roll_" .. die_key, label, function(p, prop)
			trigger_roll_all(die_key, nil)
			return false
		end)
	end
	return props
end

local HOTKEY_SPECS = {
	{ key = "active", id = "polyhedral_dice_roll_active", desc = "Roll Active Dice", die = nil },
	{ key = "d4",     id = "polyhedral_dice_roll_d4",     desc = "Roll d4",          die = "d4" },
	{ key = "d6",     id = "polyhedral_dice_roll_d6",     desc = "Roll d6",          die = "d6" },
	{ key = "d8",     id = "polyhedral_dice_roll_d8",     desc = "Roll d8",          die = "d8" },
	{ key = "d10",    id = "polyhedral_dice_roll_d10",    desc = "Roll d10",         die = "d10" },
	{ key = "d12",    id = "polyhedral_dice_roll_d12",    desc = "Roll d12",         die = "d12" },
	{ key = "d20",    id = "polyhedral_dice_roll_d20",    desc = "Roll d20",         die = "d20" },
	{ key = "d100",   id = "polyhedral_dice_roll_d100",   desc = "Roll d100",        die = "d100" },
}

function script_load(settings)
	for _, spec in ipairs(HOTKEY_SPECS) do
		local die_target = spec.die
		local hk = obs.obs_hotkey_register_frontend(spec.id, spec.desc, function(pressed)
			if pressed then
				trigger_roll_all(die_target, nil)
			end
		end)
		hotkey_ids[spec.key] = hk
		local arr = obs.obs_data_get_array(settings, "hk_" .. spec.key)
		obs.obs_hotkey_load(hk, arr)
		obs.obs_data_array_release(arr)
	end
end

function script_save(settings)
	for _, spec in ipairs(HOTKEY_SPECS) do
		local hk = hotkey_ids[spec.key]
		local arr = obs.obs_hotkey_save(hk)
		obs.obs_data_set_array(settings, "hk_" .. spec.key, arr)
		obs.obs_data_array_release(arr)
	end
end

obs.obs_register_source(source_def)
