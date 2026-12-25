-- Automated LuaJIT mock-OBS test suite for obs_dice_roller.lua
-- Run from repo root: luajit tests/test_lua_plugin.lua

local script_dir = arg[1] or "./"
if script_dir:sub(-1) ~= "/" then
	script_dir = script_dir .. "/"
end
function script_path() return script_dir end

local registered_source = nil
local hotkeys = {}
local loaded_files = {}
local created_images = 0
local freed_images = 0
local graphics_depth = 0
local blend_depth = 0
local matrix_depth = 0
local effect_destroyed = false
local draw_count = 0

local function file_exists(path)
	local f = io.open(path, "rb")
	if f then f:close(); return true end
	return false
end

obslua = {
	OBS_SOURCE_TYPE_INPUT = 0,
	OBS_SOURCE_VIDEO = 1,
	OBS_SOURCE_CUSTOM_DRAW = 2,
	OBS_INVALID_HOTKEY_ID = -1,
	OBS_COMBO_TYPE_LIST = 2,
	OBS_COMBO_FORMAT_STRING = 3,
	OBS_EFFECT_DEFAULT = 0,
	LOG_INFO = 1,
	LOG_WARNING = 2,
	script_log = function(level, msg)
		if level == 2 then error("OBS WARNING: " .. msg) end
	end,
	obs_register_source = function(def) registered_source = def end,
	obs_data_set_default_string = function(s, k, v) if s[k] == nil then s[k] = v end end,
	obs_data_set_default_double = function(s, k, v) if s[k] == nil then s[k] = v end end,
	obs_data_set_default_bool = function(s, k, v) if s[k] == nil then s[k] = v end end,
	obs_data_get_string = function(s, k) return s[k] or "" end,
	obs_data_get_double = function(s, k) return s[k] or 0.0 end,
	obs_data_get_bool = function(s, k) return s[k] == true end,
	obs_data_get_array = function(s, k) return {} end,
	obs_data_set_array = function(s, k, a) end,
	obs_data_array_release = function(a) end,
	obs_hotkey_register_frontend = function(id, desc, cb)
		hotkeys[id] = { desc = desc, cb = cb }
		return id
	end,
	obs_hotkey_load = function(id, arr) end,
	obs_hotkey_save = function(id) return {} end,
	obs_properties_create = function() return { buttons = {}, props = {} } end,
	obs_properties_add_button = function(p, name, text, cb) p.buttons[name] = cb; return {} end,
	obs_properties_add_list = function(p, name, desc, t, f) local l = {}; p.props[name] = l; return l end,
	obs_property_list_add_string = function(l, label, val) table.insert(l, { label = label, val = val }) end,
	obs_properties_add_float_slider = function(p, name, ...) p.props[name] = true end,
	obs_properties_add_bool = function(p, name, ...) p.props[name] = true end,
	obs_enter_graphics = function() graphics_depth = graphics_depth + 1 end,
	obs_leave_graphics = function()
		graphics_depth = graphics_depth - 1
		assert(graphics_depth >= 0, "Unbalanced obs_leave_graphics")
	end,
	gs_image_file = function()
		created_images = created_images + 1
		return { loaded = false, texture = nil, path = nil }
	end,
	gs_image_file_init = function(img, path)
		assert(file_exists(path), "Missing asset file: " .. tostring(path))
		img.path = path
		img.loaded = true
		loaded_files[path] = true
	end,
	gs_image_file_init_texture = function(img)
		assert(graphics_depth > 0, "gs_image_file_init_texture called outside obs_enter_graphics")
		img.texture = { path = img.path }
	end,
	gs_image_file_free = function(img)
		assert(graphics_depth > 0, "gs_image_file_free called outside obs_enter_graphics")
		if img.texture then
			freed_images = freed_images + 1
			img.texture = nil
		end
	end,
	gs_effect_create_from_file = function(path, err)
		assert(graphics_depth > 0, "gs_effect_create_from_file called outside obs_enter_graphics")
		assert(file_exists(path), "Missing effect file: " .. tostring(path))
		return { path = path }
	end,
	gs_effect_get_param_by_name = function(eff, name) return name end,
	gs_effect_destroy = function(eff)
		assert(graphics_depth > 0, "gs_effect_destroy called outside obs_enter_graphics")
		effect_destroyed = true
	end,
	gs_effect_set_texture = function(param, tex) end,
	gs_effect_set_float = function(param, val) end,
	gs_effect_loop = function(eff, tech)
		if not eff._ran then eff._ran = true; return true end
		eff._ran = false
		return false
	end,
	gs_blend_state_push = function() blend_depth = blend_depth + 1 end,
	gs_reset_blend_state = function() end,
	gs_blend_state_pop = function()
		blend_depth = blend_depth - 1
		assert(blend_depth >= 0, "Unbalanced gs_blend_state_pop")
	end,
	gs_matrix_push = function() matrix_depth = matrix_depth + 1 end,
	gs_matrix_pop = function()
		matrix_depth = matrix_depth - 1
		assert(matrix_depth >= 0, "Unbalanced gs_matrix_pop")
	end,
	gs_matrix_translate3f = function(x, y, z) end,
	gs_matrix_rotaa4f = function(x, y, z, a) end,
	gs_matrix_scale3f = function(x, y, z) end,
	gs_draw_sprite = function(tex, flip, w, h)
		assert(w > 0 and h > 0, "Invalid sprite draw dimensions")
		draw_count = draw_count + 1
	end,
}

dofile(script_dir .. "obs_dice_roller.lua")

assert(registered_source ~= nil, "Source not registered")
assert(registered_source.id == "polyhedral_dice_roller_source")
assert(registered_source.get_width() == 900 and registered_source.get_height() == 680)
assert(type(script_description()) == "string")

local script_settings = {}
script_load(script_settings)

local expected_hotkeys = {
	"polyhedral_dice_roll_active",
	"polyhedral_dice_roll_d4",
	"polyhedral_dice_roll_d6",
	"polyhedral_dice_roll_d8",
	"polyhedral_dice_roll_d10",
	"polyhedral_dice_roll_d12",
	"polyhedral_dice_roll_d20",
	"polyhedral_dice_roll_d100",
}
for _, hk_id in ipairs(expected_hotkeys) do
	assert(hotkeys[hk_id] ~= nil, "Missing hotkey: " .. hk_id)
end

local sprops = script_properties()
assert(sprops.buttons.script_roll_active ~= nil)
assert(sprops.buttons.script_roll_d100 ~= nil)

local settings = {}
registered_source.get_defaults(settings)
local data = registered_source.create(settings, {})
assert(graphics_depth == 0, "Unbalanced graphics lock in create")

local props = registered_source.get_properties(data)
assert(props.buttons.btn_roll ~= nil)
assert(props.buttons.btn_test_max ~= nil)
assert(props.buttons.btn_test_min ~= nil)

-- Test every die type through a full rolling -> reveal cycle + render
for _, hk_id in ipairs({
	"polyhedral_dice_roll_d4",
	"polyhedral_dice_roll_d6",
	"polyhedral_dice_roll_d8",
	"polyhedral_dice_roll_d10",
	"polyhedral_dice_roll_d12",
	"polyhedral_dice_roll_d20",
	"polyhedral_dice_roll_d100",
}) do
	hotkeys[hk_id].cb(true)
	assert(data.state == "rolling")
	for _ = 1, 120 do
		registered_source.video_tick(data, 1/60)
		registered_source.video_render(data, nil)
		assert(blend_depth == 0 and matrix_depth == 0)
	end
	assert(data.state == "reveal", "Expected reveal state for " .. hk_id)
end

-- Test lock_die_type
settings.die_type = "d20"
settings.lock_die_type = true
registered_source.update(data, settings)
hotkeys["polyhedral_dice_roll_d20"].cb(true)
assert(data.active_die == "d20")
hotkeys["polyhedral_dice_roll_d6"].cb(true)
assert(data.active_die == "d20", "lock_die_type failed to block d6 hotkey")

-- Test Advantage, Disadvantage, and Auto-Hide
for _, mode in ipairs({ "advantage", "disadvantage", "normal" }) do
	settings.roll_mode = mode
	registered_source.update(data, settings)
	props.buttons.btn_roll(props, nil)
	assert(data.state == "rolling")
end

settings.auto_hide = true
settings.hold_duration = 1.5
registered_source.update(data, settings)
for _ = 1, 240 do
	registered_source.video_tick(data, 1/60)
end
assert(data.state == "hidden", "Auto-hide did not transition to hidden")

-- Cleanup & verify zero VRAM/resource leaks
script_save(script_settings)
registered_source.destroy(data)
assert(graphics_depth == 0, "Unbalanced graphics lock in destroy")
assert(freed_images == created_images, string.format("Texture leak: created=%d freed=%d", created_images, freed_images))
assert(effect_destroyed, "Shader effect was not destroyed")

print(string.format("PASS: 7 dice types, 8 hotkeys, %d draw calls, %d/%d textures cleanly freed.", draw_count, freed_images, created_images))
