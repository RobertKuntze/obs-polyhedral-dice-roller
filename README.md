FULL SLOP AHEAD, FULLY WRITTEN BY GEMINI NEON


# OBS Polyhedral Dice Roller (`d4` – `d100`)

[![License: MIT](https://img.shields.io/badge/License-MIT-gold.svg)](LICENSE)
![OBS Studio](https://img.shields.io/badge/OBS%20Studio-28%2B%20%7C%20Lua%20Source-blue)
![Platforms](https://img.shields.io/badge/Platforms-Windows%20%7C%20macOS%20%7C%20Linux-brightgreen)

A native, self-contained **OBS Studio Lua video source** that animates tabletop RPG dice throws for **`d4`, `d6`, `d8`, `d10`, `d12`, `d20`, and `d100` (dual percentile pair)** — complete with custom 3D-faceted sprites, multi-bounce throw physics, cycling face numbers, and clear result callout banners.

Works out of the box on **Windows, macOS, and Linux** (including **Fedora/Flathub Flatpak OBS** builds without Browser Source / CEF) — no compiling, no browser server, and no Python required for end users.

![Polyhedral Dice Roller Preview](docs/preview.png)

## Features

- **Full RPG Dice Set (`d4`–`d100`)**: Custom 3D-shaded sprites for `d4` (pyramid), `d6` (chamfered cube), `d8` (octahedron diamond), `d10` (pentagonal kite), `d12` (dodecahedron), `d20` (icosahedron), and `d100` (dual contrasting `d10` tens `00–90` + ones `0–9` rolled together).
- **4 Dice Color Themes**: *Ruby Crimson & Gold*, *Arcane Sapphire & Silver*, *Emerald Jade & Gold*, and *Obsidian & Gold*.
- **Tactile Roll Animation**: Throw arc with 3 damped bounces, world-aligned impact squash-and-stretch, decelerating spin, dynamic ground shadows, and rapidly cycling face numbers.
- **Unmistakable Result Banner**: High-contrast medieval plaque clearly showing the rolled value (`1`–`100`), plus **golden sunburst** effects on max rolls / **NAT 20!** and **crimson shake** effects on min rolls / **NAT 1!**.
- **Per-Die Global Hotkeys**: Bind shortcuts for **Roll Active Dice** or individual dice (**Roll d4** through **Roll d100**) so one OBS source can roll your entire dice bag.
- **Advantage & Disadvantage**: Built-in `Normal`, `Advantage (keep highest)`, and `Disadvantage (keep lowest)` modes (both values are logged in the OBS Script Log).

## Quick Installation (No Coding Required)

1. **Download the plugin**
   - Download the latest ZIP from **Releases** (or click **Code → Download ZIP** and unzip it somewhere permanent on your computer).
   - Keep `obs_dice_roller.lua`, `dice_opacity.effect`, and the `assets/` folder together in the same directory.
2. **Load the script in OBS Studio**
   - Open OBS Studio → **Tools → Scripts**.
   - Click **`+`** (Add Scripts) and select `obs_dice_roller.lua`.
3. **Add the source to your scene**
   - In the **Sources** dock, click **`+`** → choose **`Polyhedral Dice Roller (d4-d100)`**.
   - Drag and resize the transparent `900×680` overlay anywhere on your canvas.
4. **Bind Hotkeys (Optional but Recommended)**
   - Go to **File → Settings → Hotkeys** and search for `Roll`:
     - **`Roll Active Dice`**
     - **`Roll d4`**, **`Roll d6`**, **`Roll d8`**, **`Roll d10`**, **`Roll d12`**, **`Roll d20`**, **`Roll d100`**

## Source Properties

| Property | Description |
| :--- | :--- |
| **Dice Type** | Default die (`d4`, `d6`, `d8`, `d10`, `d12`, `d20`, `d100`). |
| **Dice Color** | *Ruby Crimson & Gold*, *Arcane Sapphire & Silver*, *Emerald Jade & Gold*, or *Obsidian & Gold*. |
| **Roll Mode** | *Normal*, *Advantage (keep highest)*, or *Disadvantage (keep lowest)*. |
| **Roll Duration (sec)** | Throw and tumble duration (`0.6s – 3.0s`, default `1.65s`). |
| **Show Result Banner** | Show or hide the result plaque beneath the die. |
| **Roll Automatically When Shown** | Trigger a fresh roll whenever the source's visibility is toggled ON. |
| **Lock Source to Selected Die Type** | When OFF (default), one source responds to all per-die hotkeys. Enable to dedicate separate sources to specific dice. |
| **Auto-Hide After Result** | Smoothly fade the dice and banner out after the hold timer. |
| **Hold Result Before Hiding (sec)** | Duration the settled result remains visible before fading (`1.5s – 15.0s`). |

## Repository Layout

```text
obs-polyhedral-dice-roller/
├── obs_dice_roller.lua        # OBS Studio Lua source plugin
├── dice_opacity.effect        # Cross-platform OBS GPU alpha shader (D3D11/Metal/OpenGL)
├── assets/                    # Pre-rendered PNG sprites (ready to use out of the box)
│   ├── bodies/                # 6 polyhedral shapes x 4 color themes
│   ├── faces/                 # Centered face numbers (0-20, 00-90, crit/fail variants)
│   ├── banners/               # Modular result plaques, subtitles, words, and digits
│   ├── shadow.png
│   ├── glow_crit.png
│   └── glow_fail.png
├── tools/
│   └── generate_sprites.py    # Optional script to customize/regenerate all sprites
├── tests/
│   └── test_lua_plugin.lua    # LuaJIT mock-OBS test suite
├── docs/
│   └── preview.png            # README preview banner
├── requirements-dev.txt       # Optional Python deps for sprite regeneration
└── LICENSE                    # MIT License
```

## Customizing Sprites & Running Tests (Developers)

End users do **not** need Python. If you want to add new dice colors, tweak lighting, or swap fonts:

```bash
pip install -r requirements-dev.txt
python3 tools/generate_sprites.py
# Optional custom fonts & standalone 1024x1024 sprite export:
python3 tools/generate_sprites.py --serif-font /path/to/font.ttf --showcase-dir ./showcase
```

Run the automated LuaJIT plugin verification test suite:

```bash
luajit tests/test_lua_plugin.lua .
```

## License

Released under the [MIT License](LICENSE).
