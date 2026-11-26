# Winterfall

**A winter night drawn entirely in text characters.** It's a live ASCII
simulation: a forest of snowy pines under hundreds of twinkling stars, a small
moon, steady snowfall, drifting fog, fireflies, and a campfire burning between
its logs, with smoke rising from the flames and warm light falling on the snow.

Every object on screen is an individual character on a monospaced grid. There
are no images, sprites or pre-rendered frames. The forest, sky, fire, snow,
light and fog are all generated and animated by code at 24 frames per second.

---

## Screenshots

| Landscape window (1200 × 900) | Portrait window (720 × 1000) |
|---|---|
| ![Winterfall, landscape](docs/screenshot.jpg) | ![Winterfall, portrait](docs/screenshot-portrait.jpg) |

Press **F12** while the app is running to save your own screenshot to
`screenshots/`.

---

## Features

- **Character renderer.** Every cell is drawn as its own glyph on a monospaced
  grid. The grid size adapts to any window or screen, so the composition stays
  the same on every monitor.
- **Night sky.** Hundreds of stars (`. ' · + * °`), more of them higher up,
  in cold and warm tints. Each star twinkles on its own: some stay steady, some
  shimmer, and a few briefly disappear.
- **Layered pine forest.** Far, middle and near trees with jagged branch tiers.
  Snow settles on the branches. Distant trees are dim and misty, and two giant
  pines frame the edges of the scene. The layout is procedural and
  reproducible from a seed.
- **Snowfall.** Each flake has a depth. Far flakes are small, slow, dim and
  fall behind the trees. Near flakes are large, fast, bright and fall in
  front. Wind pushes near flakes more than far ones (parallax), and every flake
  sways on its own path.
- **Campfire.** A heat-propagation fire simulation shades the flame from white
  to yellow, orange and red. It flickers, licks upwards in tongues of
  different heights, leans with the wind, and is smoothed over time so it
  never turns into random noise. It also has:
  - logs (a teepee and a base log) with glowing embers and a coal bed,
  - sparks that rise and cool,
  - grey `0 O o ~` smoke that drifts away on the wind.
- **Warm lighting.** The firelight is strongest near the flame and fades with
  distance. It tints the snow, logs and branches, and adds a soft halo behind
  the characters without brightening the whole screen.
- **Fog.** A band of slow-moving mist settles among the trunks. It thins out
  near the fire and hides distant trees more than near ones.
- **Moon and fireflies.** A small `0/O` moon with a soft halo, and yellow
  fireflies that blink among the trees.
- **Bloom.** A light glow around bright characters gives the scene the
  luminous look of a dark display at night. It can be turned down or off.
- **Status bar** that shows the live settings and the real frame rate:
  `WINTER NIGHT | speed 1.00x | wind 2.4 | snow 1.6 | fire 1.7 | flies 2.4 | glow on | moon on | 24 fps | (H)elp`
- **Smooth transitions.** Toggling the fire, snow, glow or moon fades the
  effect in or out instead of switching it instantly.
- **Steady timing.** All motion is based on elapsed time, so the animation
  runs at the same pace whatever the frame rate. Memory use stays constant:
  particle pools have a fixed size, and the app never creates new objects
  without limit.

---

## Requirements

- **Python 3.11 or newer** (3.10 also works)
- **pygame** ≥ 2.5 and **NumPy** ≥ 1.24 (the launchers install these)
- Windows 10/11 or macOS 12+ (Linux also works)

---

## Installation and launch

### The easy way: launch scripts

| System | What to do |
|---|---|
| **Windows** | Double-click **`Start App Windows.bat`** |
| **macOS** | Double-click **`Start App (Mac).command`**. If macOS blocks it, run `chmod +x "Start App (Mac).command"` once in Terminal, or right-click the file and choose **Open**. |

On the first run the script:

1. creates a private virtual environment in `.venv/`,
2. installs pygame and NumPy into it,
3. starts Winterfall.

Later runs start straight away. Any arguments you add are passed through, for
example `"Start App Windows.bat" --fullscreen`.

### Manual setup

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
python main.py
```

### Command-line options

| Option | Description |
|---|---|
| `--fullscreen` | Start in fullscreen mode |
| `--size 1280x800` | Window size (default `1200x900`) |
| `--fps 30` | Target frame rate (default `24`) |
| `--rows 60` | Approximate number of character rows on screen (default `66`). Fewer rows give bigger characters. |
| `--seed 7` | Seed for the forest layout and the randomness (default `2026`) |
| `--bloom 0` | Strength of the glow around characters, from `0` to `2` (default `1.3`) |
| `--capture out.png --seconds 4` | Render offscreen for the given simulated time, save an image and exit |
| `--keys f,g` | Keys to press before `--capture`, for example to grab the scene with the fire off |

---

## Keyboard controls

| Key | Action |
|---|---|
| **SPACE** | Pause or resume the simulation |
| **↑ / ↓** | Increase or decrease animation speed (0.25× to 4×) |
| **← / →** | Change wind strength and direction (−6 to +6) |
| **S** | Toggle snowfall |
| **F** | Toggle the fire (it fades to embers) |
| **G** | Toggle the fire glow |
| **M** | Toggle the moon and moonlight |
| **1 / 2** | Less or more snow |
| **3 / 4** | Smaller or bigger fire |
| **5 / 6** | Fewer or more fireflies |
| **H** | Show or hide the help box |
| **R** | Reset every setting and restart the simulation |
| **F11** or **Alt+Enter** | Switch between fullscreen and window |
| **F12** | Save a screenshot to `screenshots/` |
| **ESC** | Quit |

You can resize the window freely. The character grid is rebuilt to fit the
new size.

---

## Configuration

Everything that affects the look of the scene is in **`config.py`**:

| Section | What you can change |
|---|---|
| `Settings` | Starting values for speed, wind, snow, fire, fireflies and the toggles |
| `LIMITS` | Minimum, maximum and step size for each keyboard control |
| `DisplayConfig` | Window size, target FPS, target rows, font preference list, background colour, bloom |
| `Composition` | Where things sit, as fractions of the screen: ground line, fire position and size, moon position, fog band |
| `Palette` | Every colour in the scene, including the fire colour ramp |
| `Physics` | Star, snow and firefly density, fire update rate, spark and smoke rates, particle pool sizes |

### Fonts

Winterfall uses the first monospaced font it finds: Consolas on Windows, Menlo
on macOS, then DejaVu Sans Mono and other common fallbacks. To use a different
font, put one `.ttf` or `.otf` file in `assets/fonts/`. See
[assets/fonts/README.md](assets/fonts/README.md) for free fonts that you're
allowed to redistribute.

---

## Running the tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

The tests run headless, without opening a window. They cover:

- the fire: heat bounds, animation, wind lean, extinguishing,
  reproducibility,
- the particle systems: fixed capacity, density, wind, wrapping,
- the world: every grid size, pause and speed, smooth toggles,
- the status bar.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| *"Python 3.11 or newer is required"* | Install Python from [python.org](https://www.python.org/downloads/). On Windows, tick **Add python.exe to PATH** during setup. |
| Installing the dependencies fails | Check your internet connection. Then delete the `.venv` folder and run the launcher again. |
| macOS says the `.command` file can't be opened | Run `chmod +x "Start App (Mac).command"`, or right-click the file and choose **Open**. |
| The characters look tiny or huge | Use `--rows`. A smaller number gives bigger characters, for example `--rows 50`. |
| Some symbols show as `?` or boxes | The font is missing those glyphs. Winterfall replaces `· ° ✦` automatically. If other symbols are affected, put a different monospaced font in `assets/fonts/`. |
| The frame rate is below 24 on a slow machine | Use a smaller window, or fewer rows (`--rows 50`), or turn bloom off (`--bloom 0`). The status bar always shows the real frame rate. |
| The scene looks too bright or too soft | Lower the bloom (`--bloom 0.6`) or edit the colours in `config.py`. |
| The window is blurry on a high-DPI Windows display | Winterfall asks Windows not to scale its window. If it's still blurry, open the properties of `python.exe`, go to **Compatibility → Change high DPI settings**, and set the override to **Application**. |

---

## Project layout

```
winterfall/
├── main.py              application loop, keyboard controls, command line
├── config.py            settings, palette, composition, physics
├── engine/              Pygame-independent core and the renderer
│   ├── canvas.py        character grid (code points, colours, metadata)
│   ├── layout.py        composition fractions → grid coordinates
│   ├── world.py         owns every system, composes the frame
│   ├── renderer.py      Pygame glyph renderer, glyph cache, bloom
│   ├── particles.py     fixed-capacity particle pool
│   ├── animation.py     noise, smoothing, fixed-step timer, FPS meter
│   └── lighting.py      fire glow, moonlight, background haze
├── simulation/          scene elements
│   ├── stars.py  forest.py  snowfall.py  fire.py  fog.py  fireflies.py
├── ui/                  status bar and help box
├── tests/               pytest suite
├── assets/fonts/        optional custom font
└── docs/                screenshots
```

See **[DEVELOPMENT_GUIDE.md](DEVELOPMENT_GUIDE.md)** for how everything works
and how to extend it.

---

## Licence

[MIT](LICENSE). No third-party assets are bundled.
