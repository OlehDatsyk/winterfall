# Winterfall: development guide

This guide covers how the simulation is put together, how each effect works,
and how to change or extend it.

---

## 1. Architecture

```
            ┌──────────────────────── main.py (App) ────────────────────────┐
 keyboard → │ events → Settings ──┐                                          │
            │                     ▼                                          │
            │   World.update(dt) ─► Wind, Snowfall, Campfire, Fog, …        │
            │   World.compose()  ─► Canvas (chars + colours + metadata)     │
            │                     │            + atmosphere map (h × w RGB) │
            │                     ▼                                          │
            │   Renderer.draw()  ─► pixels (haze + bloom → glyphs → UI)     │
            └────────────────────────────────────────────────────────────────┘
```

The design rests on three rules:

1. **The simulation never touches Pygame.** Everything under `simulation/`,
   and `engine/world.py`, `canvas.py`, `layout.py`, `lighting.py`,
   `particles.py` and `animation.py`, works only with NumPy arrays. That is
   why the whole scene can be unit-tested headless.
2. **Every frame is composed from scratch** in back-to-front order. Layers
   never keep state on the canvas between frames.
3. **Memory is constant.** All arrays are allocated when the world is built.
   Particles live in fixed-size pools whose slots are reused.

### Main loop (`main.py`)

```python
dt = clock.tick(target_fps) / 1000     # real seconds since the last frame
process_events()                        # keys change Settings
world.update(dt)                        # dt × speed, capped at 0.25 s
canvas = world.compose()
renderer.draw(screen, canvas, world.atmosphere_rgb, status, help)
```

`clock.tick(24)` sleeps for the rest of each frame, so the app doesn't keep a
CPU core busy. The FPS shown in the status bar is measured from real frame
times, not from the target.

When the window is resized or switched to fullscreen, the renderer picks a new
font size and the `World` is rebuilt for the new grid.

---

## 2. The ASCII rendering engine

### Canvas (`engine/canvas.py`)

The canvas is a structure of arrays. Each array has one entry per cell:

| Array | Type | Meaning |
|---|---|---|
| `chars` | int32 | Unicode code point (32 means empty) |
| `colors` | float32 × 3 | RGB colour, 0–255 |
| `emissive` | bool | The cell gives off its own light (fire, stars, fireflies), so the lighting pass leaves it alone |
| `far` | float32 | Depth: 0 is the foreground, 1 is far away. Scales how much fog covers the cell. |
| `solid` | bool | Part of an opaque silhouette. Background particles never draw here. |

`Canvas.put(ys, xs, chars, colors, …)` writes many cells in one vectorised
call. Its flags express depth:

- `only_free`: draw only into empty sky (used for stars and the moon),
- `min_far`: draw only over things at least this far away (used for distant
  snow and smoke),
- `skip_emissive`: never cover a light source (used for near snow over the
  fire).

### Layout (`engine/layout.py`)

`Composition` in `config.py` places everything as fractions of the screen.
`Layout.from_grid(w, h, aspect)` turns those fractions into grid rows and
columns. `aspect` is the cell width divided by the cell height (about 0.5 for
most fonts). Distances that must look round on screen, such as the moon and
the glow, are corrected with it.

### Renderer (`engine/renderer.py`)

1. **Choosing a font size.** The renderer tries sizes from large to small and
   keeps the first one that fits `target_rows` rows. The column count then
   follows from the window width. Leftover pixels are split evenly so the
   grid stays centred. Characters are never stretched.
2. **Background light.** The world's atmosphere map (fire halo, moon halo,
   fog haze), a grid-resolution bloom and the background colour are combined
   into one `(rows × cols)` image. This image paints the whole scene area
   before the glyphs are drawn, which puts a soft light behind them. Only the
   margins and the status row are cleared with a fill.
   - The bloom is each cell's colour × the ink coverage of its glyph
     (measured once per font) × a soft brightness threshold, then a small
     separable blur. It looks like a screen-space bloom but costs almost
     nothing.
   - **Scaling.** On grids wider than 1000 px, the map is smooth-scaled to
     exactly half the grid's pixel size, then enlarged 2× with a
     nearest-neighbour scale written straight into the screen. Pygame has a
     fast path for an exact integer factor of 2 (a factor of 3 or 4 is more
     than twice as slow). Because the map is a smooth gradient, the 2× step
     is invisible. At 4K this cuts the haze from about 25 ms to 6 ms.
3. **Glyphs.**
   - **Cache key.** Each colour channel is reduced to 5 bits (`>> 3`), and
     the code point and colour are packed into one integer key.
   - **Cache entries.** Each glyph is rendered once per key, cropped to its
     ink bounding box and stored with premultiplied alpha as
     `(surface, dx, dy)`.
   - **Blending.** Cropping removes about two thirds of the pixels to blend,
     and `BLEND_PREMULTIPLIED` is Pygame's fastest alpha path. Together they
     make 4K glyph drawing about 2.5× faster.
   - **Python work per frame.** `np.unique` groups the visible cells by key,
     so the Python code runs once per *distinct* glyph (a few thousand), not
     once per cell (10–20 thousand). Positions are computed with NumPy, and
     the blit list is assembled by `zip()` / `itertools.repeat()` in C. A
     frame is then one `Surface.blits()` call.
   - **Skipped cells and cache size.** Cells dimmer than about 12/255 are
     skipped, because they would be invisible against the haze. The cache
     is cleared if it grows past 40,000 entries.
4. **Missing glyphs.** `glyph_ok()` compares a rendered character with the
   font's "no glyph" box. Missing characters (such as `·`, `°` or `✦`) are
   replaced from a fallback table.
5. **UI.** The status bar and help box are drawn last, straight onto the
   screen. Status-bar text surfaces are cached by `(text, colour)`.

Measured cost per frame, simulation included (the budget is 41 ms at 24 fps):

| Screen | Grid | Update + compose | Draw | Total |
|---|---|---|---|---|
| 1920 × 1080 | 274 × 67 | ≈ 5 ms | ≈ 16 ms | ≈ 21 ms |
| 2560 × 1440 | 284 × 72 | ≈ 6 ms | ≈ 20 ms | ≈ 26 ms |
| 3840 × 2160 | 256 × 67 | ≈ 5 ms | ≈ 25 ms | ≈ 30 ms |

To benchmark another size, run
`python main.py --capture out.png --size 4k --seconds 4`. It prints
`ms_per_frame`.

### Window, fullscreen and export (`main.py`, `engine/recorder.py`)

- **Fullscreen.** `--fullscreen` / F11 opens the display at its native
  resolution and hides the cursor.
- **Oversized windows.** A window larger than the monitor (for example
  `--size 4k` on a 1080p screen) is scaled down to fit, keeping its aspect
  ratio.
- **`--size`** accepts `WIDTHxHEIGHT` or presets: `1080p`, `1440p` / `2k`,
  `2160p` / `4k` and others.
- **`--capture` and `--record`.** These run with SDL's dummy video driver,
  so any resolution can be rendered on any machine. `Recorder` saves
  numbered PNG frames. If `shutil.which("ffmpeg")` finds ffmpeg, it encodes
  them into an MP4 with
  `-c:v libx264 -crf 16 -pix_fmt yuv420p -movflags +faststart`. Frames are
  simulated with a fixed `dt = 1/fps`, so a recording is smooth even when a
  4K PNG takes longer than a frame to save.

### Saved settings (`engine/prefs.py`)

- **What is saved.** `App.run()` saves the adjustable settings to
  `settings.json` in the user's config folder when the app quits. The next
  start loads them back.
- **Validation.** Values are checked when loaded:
  - unknown keys are ignored,
  - wrong types (including `1` for a boolean) are ignored,
  - numbers outside `LIMITS` are clamped,
  - a damaged file falls back to the defaults.
- **Exceptions.** Pause and help are never saved. Offscreen runs and
  `--fresh` ignore the file. The `WINTERFALL_CONFIG_DIR` environment variable
  overrides the folder, which the tests use.

---

## 3. Static landscape (`simulation/forest.py`)

The landscape is generated once per layout into `World.static`, and every
frame starts from a copy of it.

- **Tree plan.** There are three depth layers:
  - FAR: a low, dense, misty tree line,
  - MID: tall slender pines,
  - NEAR: large trees kept clear of the fire, plus two giants at the edges
    whose tips run off the top of the screen.
- **Tree drawing.** For each row of a tree, the half-width is

  `hw · envelope(t) · (0.58 + 0.42·u)`

  where `t` is the position from tip to base and `u` is the position inside
  the current branch tier. Because the width shrinks at the start of every
  tier, the outline has the jagged pine shape `/\ → /  \ → /_  _\`.
  - The edges are drawn with `/` and `\`. The edge facing the moon is a
    little brighter.
  - The inside is filled with glyphs that depend on the layer. Far trees use
    many spaces so they look airy. Near trees use dense glyphs such as `#`,
    `H`, `@` and `m`.
  - Snow glyphs (`* = ~ - "`) gather at the bottom of each tier.
- **Ground.** Snowy rows run from `ground_y` to the bottom. Characters get
  denser and brighter towards the viewer, which gives perspective.
- **Fallen logs.** Runs of `(====-==#==O)` with snow resting on top. Two
  seating logs lie next to the fire.
- **Fire pocket.** `World._carve_fire_pocket()` clears a dithered ellipse of
  cells around the flame. This keeps the fire in a dark gap so it stays the
  brightest, clearest thing in the scene.

---

## 4. Stars and moon (`simulation/stars.py`)

- Every free sky cell becomes a star with a probability that decreases
  towards the horizon. This gives natural clustering with no grid pattern,
  and the density doesn't depend on how many trees there are.
- Brightness `base ∈ [0.32, 1]` follows a power law: many faint stars and a
  few brilliant ones. The brightness class decides the glyph: faint `.`,
  `'` or `` ` ``, medium `+`, `·` or `°`, bright `*` or `✦`.
- Twinkling multiplies two sine waves with different frequencies. Their
  product is not periodic, so the pattern doesn't visibly repeat. Stars fall
  into three groups:
  - 70 % shimmer gently (amplitude 0.12),
  - 20 % twinkle strongly (amplitude 0.45),
  - 10 % sometimes vanish, when both waves dip at once.
- The moon is a disc of `0` and `O` with `.` and `o` craters and `( )` limbs.
  It is shaded from the upper right. It is drawn with `only_free`, so trees
  can partly hide it.

---

## 5. Snowfall (`simulation/snowfall.py`)

Each flake is one slot in a `ParticlePool` with the fields
`x, y, z, vy, freq, phase, amp, land, char`.

- **Depth `z`.** Sampled with a slight bias towards far flakes. It controls
  the glyph (`.` far, then `' ·`, then `+ *`, with `*` nearest), the
  brightness (`0.42 + 0.62 z`), the fall speed (`1.6 + 7.5 z` rows per
  second) and the response to wind.
- **Horizontal motion.**

  `vx = wind · (0.9 + 2.6 z) + amp · cos(t · freq + phase)`

  The first term gives wind parallax and the second gives each flake its own
  sway. `x` wraps around the screen edges.
- **Behind or in front.** Flakes with `z < 0.45` are background flakes. They
  are drawn with `min_far = 0.95`, so they show in front of the far tree line
  but behind the mid and near trees. They also "land" at a random row on the
  ground. Foreground flakes fall to the bottom of the screen and can cover
  anything except light sources.
- **Respawning.** Dead slots are reused at the top. The number of active
  flakes = cells × `snow_per_cell` × density × the smoothed on/off level.
  Respawns are rate-limited, so raising the density brings in a natural
  stream of new flakes rather than a solid sheet. Switching snow off lets the
  flakes already in the air finish falling.

---

## 6. Fire (`simulation/fire.py`)

### Heat field

`heat` is an `Fh × Fw` buffer that sits just above the logs. Each fixed step
(22 Hz × speed, driven by `FixedStep`) does the following:

1. **Seed the bottom row.**

   ```
   d    = |x − centre| / (flame_w / 2)
   prof = max(0, 1 − d^1.8)                       # bell-shaped base
   gate = 0.45 + 1.1 · noise1(t·4 + x·0.8)        # moving hot spots
   pulse = 0.8 + 0.4 · noise1(t·1.3)              # whole-fire breathing
   heat[bottom, x] = min(1.6, prof · intensity · gate · pulse)
   ```

2. **Propagate upwards.** Every other row takes its heat from the row below,
   offset by one column:
   - the offset is −1, 0 or +1, with probabilities 28 %, 44 % and 28 %,
   - with wind, there is an extra pull from the upwind side, so the flame
     drifts downwind as it rises,
   - a random cooling amount is then subtracted:

   ```
   heat[y, x] = heat[y+1, x + shift] − dec · (0.45 + rand) − 0.02 · hash
   dec        = 1.15 / Fh / intensity^0.6
   ```

   Heat therefore rises, wobbles and cools, which gives tongues of flame of
   different heights.
3. **Smooth over time.** `display = 0.42 · display + 0.58 · heat`. Only
   `display` is drawn. This removes the frame-to-frame noise that you get
   from randomising cells independently.

The whole step is vectorised with `np.take_along_axis`. There is no Python
loop over cells.

### Heat → characters and colours

- **Glyph.** Thresholds on `display` choose a glyph group, from
  `. , '` → `' , . `` → `+ * '` → `* + x` → `x * X` → `x X` → `X #` →
  `X # 0`. The glyph inside a group comes from a per-cell hash combined with
  `int(t · 7)`, so it changes about 7 times a second rather than every frame.
- **Contours.** A cell whose left neighbour is much cooler becomes `(` or
  `/`. A cell whose right neighbour is much cooler becomes `)` or `\`. Flame
  tips become `'`. This gives the flame an outline instead of a blob.
- **Colour.** Piecewise-linear interpolation along `Palette.fire_ramp`:
  dark red → red → orange → yellow-orange → yellow → pale yellow → white.
  It is multiplied by a flicker value built from two noise frequencies.

### Logs, embers, sparks and smoke

- **Logs.** The geometry is built once: a base log, two side logs and the
  two leaning teepee logs. Each frame it is recoloured with ember glow, which
  is stronger near the centre and flickers with noise. Teepee cells hidden
  behind bright flame are skipped, so the fire seems to burn between the
  logs. A coal bed of `# * ,` glows under the flame.
- **Sparks.** Spawned in the upper flame and rising at 5–12 rows per second.
  They drift with the wind, slow down, and fade from yellow to red through
  the glyphs `* ' . ` ,` before dying.
- **Smoke.** Spawned at the flame tip. It rises slowly, is pushed by wind
  and noise, and ages through `0 O` → `o` → `~ -` → `.` while fading. It is
  drawn only over distant cells (`min_far`).
- **Crackle.**
  - **Bursts.** With probability `Physics.crackle_rate × level` per second,
    the fire throws 8–18 fast sparks in a fan of ±63° from the lower half of
    the flame.
  - **Flash.** It sets `crackle = 1`, which decays as `e^(−9t)` and is added
    to the flicker. Both the flame and its glow flash briefly.
- **Melting snow.** After the fire step, `World.update()` calls
  `Snowfall.melt(fire.display, fire.y0, fire.x0)`.
  - **Which flakes melt.** Near flakes (`z ≥ 0.45`) whose cell lies in the
    heat buffer with displayed heat above 0.18 are removed.
  - **Steam.** Their positions go to `Campfire.add_steam()`, which spawns
    short-lived wisps in the smoke pool with `steam = 1`. Steam is drawn as
    pale `' . , `` instead of grey smoke.
  - **Distant flakes are left alone.** They sit visually behind the flames
    and are hidden there anyway.

### Shooting stars (`simulation/meteors.py`)

- **Spawning.** A pool of 3 particles. The spawn chance per frame is
  `rate_per_min / 60 × dt`, with `Physics.meteors_per_minute = 2.5` by
  default.
- **Motion.** A meteor starts high in the sky and travels 55–95 columns per
  second sideways, sloping slightly downwards. It lives for 0.45–0.9 s and
  fades as `1 − age²`, so it is bright at first and dies quickly.
- **Drawing.** A 7-glyph trail `* + - ~ - . .` is drawn back along the path,
  one column per glyph, with `only_free`. Meteors therefore pass behind
  trees and the moon.

---

## 7. Lighting and fog

### Fire glow (`engine/lighting.py`)

`glow_field` is computed once. It mixes a Gaussian with an inverse-square
tail, centred a little above the fire's base:

```
d²   = ((dx · aspect)² + dy²) / R²       # dy is stretched below the fire, compressed above
glow = 0.80 · exp(−1.6 d²) + 0.30 / (1 + 9 d²)
```

Each frame, every non-emissive, non-empty cell is lit like this:

```
colour = colour · ambient · (1 + 1.6 · g · warm) + 90 · g · warm
g       = glow_field · glow_level · flicker
ambient = 0.74 + 0.26 · moon_level
```

The multiplying term brightens reflective surfaces such as snow more than
dark bark. The adding term makes sure even dark wood picks up warm light.
The background haze adds `halo_field · glow_haze`, which is narrower than the
lighting field so the glow stays restrained.

### Fog (`simulation/fog.py`)

```
density(y, x) = band(y) · (0.25 + 0.75 · noise_tex(y, x + offset)) · (1 − 1.6 · glow)
band(y)       = exp(−((y − 0.64 h) / (0.14 h))²) + 0.18 · (high haze)
```

- `noise_tex` is fractal value noise that tiles horizontally. `offset`
  drifts with time and wind, which moves the fog.
- Each cell is blended towards the fog colour by `density · far · 0.55`, so
  distant trees fade into the mist and near ones stay sharp.
- The densest empty patches get faint `. - ~` mist glyphs.
- The density is also added to the background haze.

---

## 8. Adding a new effect

Example: falling clumps of snow that drop off branches now and then.
`simulation/meteors.py` is a complete real example of the same pattern.

1. **Create `simulation/clumps.py`:**

   ```python
   import numpy as np
   from engine.canvas import Canvas
   from engine.particles import ParticlePool

   class SnowClumps:
       def __init__(self, layout, rng, trees):
           self.layout, self.rng = layout, rng
           self.trees = [t for t in trees if t.layer == 2]   # near trees only
           self.pool = ParticlePool(8, ("x", "y", "vy", "age"))

       def update(self, dt):
           if self.trees and self.rng.random() < dt * 0.1:   # about one every 10 s
               t = self.trees[int(self.rng.integers(len(self.trees)))]
               y = self.rng.uniform(max(t.apex, 0), t.base - 2)
               self.pool.spawn(1, x=t.cx + self.rng.uniform(-t.hw, t.hw) * 0.6,
                               y=y, vy=0.0, age=0.0)
           p = self.pool
           a = p.alive
           p["vy"][a] += 30 * dt                             # gravity, rows/s²
           p["y"][a] += p["vy"][a] * dt
           p["age"][a] += dt
           p.kill(p.alive & (p["y"] >= self.layout.h))

       def draw(self, canvas: Canvas):
           p = self.pool
           a = p.alive
           canvas.put(p["y"][a].astype(int), p["x"][a].astype(int), ord("*"),
                      (230, 235, 245), far=0.2)
   ```

2. **Create it** in `World.__init__` (pass `self.trees`), call `update(dt)`
   in `World.update`, and call `draw(c)` in `World.compose()` at the right
   depth (here: next to the foreground snow).
3. **Add a setting**, if it needs one, to `Settings`, `LIMITS`, the status
   bar, the help box and `App.handle_key`.
4. **Add a test** in `tests/`. Worlds build headless, so you can assert on
   `canvas.chars` and `canvas.colors` directly.

Guidelines:

- Allocate arrays in `__init__`, never once per frame.
- Use `rng` from the world, so a seed reproduces the scene.
- Scale every motion by `dt`.
- Express positions through `Layout` or `Composition`, not fixed cell
  numbers.

---

## 9. Changing the look

| To change | Edit |
|---|---|
| Colours | `Palette` in `config.py`. The fire uses `fire_ramp` stops of the form `(heat, rgb)`. |
| Where things are | `Composition`: `ground_y`, `fire_x`, `fire_height`, `flame_ratio`, `moon_*`, `fog_*` |
| Amount of stars, snow and fireflies | `Physics.star_density`, `snow_per_cell`, `flies_per_cell` |
| Shooting stars, crackle | `Physics.meteors_per_minute`, `Physics.crackle_rate` |
| Tree textures | `NEEDLES` and `SNOW_GLYPHS` in `simulation/forest.py` |
| Number and size of trees | `plan_trees()` in `simulation/forest.py` |
| Flame glyphs | `FIRE_LEVELS` in `simulation/fire.py` |
| Flame height | `dec` in `Campfire.step()`: lower values give a taller flame |
| Fog thickness | the `strength` argument of `Fog` and `fog_width` in `Composition` |
| Overall glow | `DisplayConfig.bloom` or `--bloom`. Fire halo strength: `Palette.glow_haze`. |
| Character size | `DisplayConfig.target_rows` or `--rows` |

Use `--capture` to check a change quickly without opening a window:

```bash
python main.py --capture test.png --seconds 3 --size 720x1000
python main.py --capture nofire.png --seconds 6 --keys f,g
```

The same seed always produces the same image, so before-and-after
comparisons are exact.

---

## 10. Tests

```bash
python -m pytest
```

`tests/conftest.py` selects SDL's dummy video driver. No test opens a window.

| File | Covers |
|---|---|
| `test_fire.py` | Heat bounds, rising flame, animation, extinguishing, determinism, wind lean, pool limits, centred drawing |
| `test_particles.py` | Pool capacity, snow density over 30 simulated seconds, wrapping, gravity, switching off, wind |
| `test_world.py` | Many grid sizes, element counts, determinism, pause and speed, smooth toggles, status bar, help box, reset, animation helpers |
| `test_features.py` | Shooting stars (spawn, motion, expiry), snow melting into steam (near flakes only), crackle bursts, a 20-second run with every feature, `--size` presets and invalid sizes, saved settings (round trip, damaged files, clamping, missing file) |
