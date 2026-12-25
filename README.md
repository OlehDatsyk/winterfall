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

| Full HD (1920 × 1080) | Portrait window (720 × 1000) |
|---|---|
| ![Winterfall in Full HD](docs/screenshot.jpg) | ![Winterfall, portrait](docs/screenshot-portrait.jpg) |

**4K detail, shown at 1:1 scale** (a crop around the campfire from a
3840 × 2160 frame):

![Winterfall 4K detail](docs/detail-4k.jpg)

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
- **Shooting stars.** A few times a minute, a meteor streaks across the open
  sky, passing behind the trees.
- **A fire that reacts.** Snowflakes that fall into the flames hiss away as
  a small puff of steam. Now and then a pocket of sap pops, throwing out a
  fan of sparks and briefly brightening the flame.
- **Bloom.** A light glow around bright characters gives the scene the
  luminous look of a dark display at night. It can be turned down or off.
- **Status bar** that shows the live settings and the real frame rate:
  `WINTER NIGHT | speed 1.00x | wind 2.4 | snow 1.6 | fire 1.7 | flies 2.4 | glow on | moon on | 24 fps | (H)elp`
- **Smooth transitions.** Toggling the fire, snow, glow or moon fades the
  effect in or out instead of switching it instantly.
- **Sharp at any resolution.** Full HD, 2K (1440p) and 4K (2160p) all run
  at the full 24 fps. Characters are drawn at the screen's native size, so
  they are never stretched or blurred.
- **Video export.** `--record` renders the animation offscreen at any
  resolution, including 4K on a Full HD laptop. It saves a numbered image
  sequence, plus an MP4 if ffmpeg is installed.
- **Remembers your settings.** Speed, wind, snow, fire, fireflies and the
  toggles are restored the next time you start the app.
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

### Full HD, 2K and 4K

Winterfall draws real characters at the native resolution of your screen, so
it stays sharp on any monitor. The number of character rows stays at about
66, so the composition looks the same everywhere and only the detail of each
character increases.

| Resolution | Grid (columns × rows) | Character size | Time per frame* |
|---|---|---|---|
| Full HD 1920 × 1080 | 274 × 67 | 13 px | ≈ 22 ms |
| 2K / QHD 2560 × 1440 | 284 × 72 | 17 px | ≈ 27 ms |
| 4K / UHD 3840 × 2160 | 256 × 67 | 27 px | ≈ 31 ms |

\* Simulation plus drawing, measured on the development laptop. The budget
at 24 fps is 41 ms.

- **To view it on your monitor:** run `--fullscreen`, or press **F11**.
  Fullscreen always uses the monitor's native resolution.
- **To try a size in a window:** use `--size 1080p`, `--size 2k` or
  `--size 4k`. A window larger than your screen is scaled down to fit.
- **To produce 2K or 4K output on a smaller monitor:** render it offscreen
  instead:

  ```bash
  python main.py --capture winter-4k.png --size 4k            # one 4K image
  python main.py --record export --size 4k --seconds 20       # a 20 s 4K clip
  ```

  `--record` writes `export/frames/frame_00000.png` and so on. If
  [ffmpeg](https://ffmpeg.org/download.html) is on your PATH, it also writes
  `export/winterfall.mp4` (H.264, 24 fps, high quality). Without ffmpeg it
  prints the exact command to turn the frames into a video.

### Command-line options

| Option | Description |
|---|---|
| `--fullscreen` | Start in fullscreen mode |
| `--size 1280x800` | Window or output size: `WIDTHxHEIGHT`, or a preset such as `1080p` / `fhd`, `1440p` / `2k` / `qhd`, `2160p` / `4k` / `uhd` (default `1200x900`) |
| `--fps 30` | Target frame rate (default `24`) |
| `--rows 60` | Approximate number of character rows on screen (default `66`). Fewer rows give bigger characters. |
| `--seed 7` | Seed for the forest layout and the randomness (default `2026`) |
| `--bloom 0` | Strength of the glow around characters, from `0` to `2` (default `1.3`) |
| `--capture out.png --seconds 4` | Render offscreen for the given simulated time, save an image and exit |
| `--record DIR --seconds 20` | Render offscreen into `DIR/frames/`, plus `DIR/winterfall.mp4` if ffmpeg is installed, then exit |
| `--keys f,g` | Keys to press before `--capture` or `--record`, for example to grab the scene with the fire off |
| `--fresh` | Start with the default settings, ignoring the ones remembered from last time |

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
new size. In fullscreen the mouse cursor is hidden.

Your settings are saved when you quit and restored the next time you start:

| System | Settings file |
|---|---|
| Windows | `%APPDATA%\Winterfall\settings.json` |
| macOS | `~/Library/Application Support/Winterfall/settings.json` |
| Linux | `~/.config/winterfall/settings.json` |

Press **R** to go back to the defaults, or start with `--fresh` to ignore the
saved file once. Captures and recordings always use the defaults, so their
output is reproducible.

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
| `Physics` | Star, snow and firefly density, fire update rate, spark, smoke and crackle rates, shooting stars per minute, particle pool sizes |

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
- the status bar,
- shooting stars, melting snow, crackle, the `--size` presets and saved
  settings.

GitHub Actions runs the suite on Python 3.10 to 3.13 for every push to `main` and every pull request, then renders a frame offscreen with `--capture` as an end-to-end check (the image is attached to the run).

---

## Troubleshooting

| Problem | Fix |
|---|---|
| *"Python 3.11 or newer is required"* | Install Python from [python.org](https://www.python.org/downloads/). On Windows, tick **Add python.exe to PATH** during setup. |
| Installing the dependencies fails | Check your internet connection. Then delete the `.venv` folder and run the launcher again. |
| macOS says the `.command` file can't be opened | Run `chmod +x "Start App (Mac).command"`, or right-click the file and choose **Open**. |
| The characters look tiny or huge | Use `--rows`. A smaller number gives bigger characters, for example `--rows 50`. |
| Some symbols show as `?` or boxes | The font is missing those glyphs. Winterfall replaces `· ° ✦` automatically. If other symbols are affected, put a different monospaced font in `assets/fonts/`. |
| It starts with odd settings, such as the moon off | Your last settings were restored. Press **R** for the defaults, or start with `--fresh`. |
| 4K drops below 24 fps on an older computer | Use `--bloom 0`, or use slightly fewer rows (`--rows 56`). Recording is not affected, because `--record` renders every frame regardless of speed. |
| `--record` made no MP4 | Install [ffmpeg](https://ffmpeg.org/download.html) and make sure `ffmpeg` runs in a terminal. You can also run the command that Winterfall printed on the frames it already saved. |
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
│   ├── prefs.py         remembers settings between runs
│   ├── recorder.py      image-sequence / MP4 export
│   ├── particles.py     fixed-capacity particle pool
│   ├── animation.py     noise, smoothing, fixed-step timer, FPS meter
│   └── lighting.py      fire glow, moonlight, background haze
├── simulation/          scene elements
│   ├── stars.py  meteors.py  forest.py  snowfall.py
│   ├── fire.py  fog.py  fireflies.py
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
