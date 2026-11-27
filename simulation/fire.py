"""The campfire: heat-propagation flame, log pile, embers, sparks and smoke.

Flame model
-----------
The flame is a classic "heat buffer" fire. A small 2-D array holds a heat
value per cell. Every simulation step:

1. the bottom row is re-seeded from a bell-shaped profile modulated by smooth
   1-D noise, so the base breathes instead of flickering randomly;
2. every other row copies the row *below* it, shifted by -1/0/+1 columns at
   random (plus a bias in the wind direction) and minus a random decay.

Heat therefore rises, wobbles sideways and cools as it climbs, which produces
licking tongues of flame of varying height. The displayed heat is temporally
smoothed so characters don't change every frame (that would read as noise).
Heat is then mapped to characters and to a white -> yellow -> orange -> red
colour ramp.
"""

from __future__ import annotations

import numpy as np

from config import PALETTE, PHYSICS
from engine.animation import FixedStep, hash01, noise1
from engine.canvas import Canvas, codes
from engine.layout import Layout
from engine.particles import ParticlePool

# heat thresholds -> glyph options (coolest first)
FIRE_LEVELS = (
    (0.07, ".,'"),
    (0.16, "',.`"),
    (0.28, "+*'"),
    (0.42, "*+x"),
    (0.60, "x*X"),
    (0.80, "xX"),
    (1.00, "X#"),
    (9.99, "X#0"),
)
SPARK_GLYPHS = codes("*'.`,")
SMOKE_GLYPHS = (codes("0O"), codes("O0o"), codes("o~-"), codes("~-.'"))
STEAM_GLYPHS = codes("'.,`")


def _ramp(stops) -> tuple[np.ndarray, np.ndarray]:
    xs = np.array([s[0] for s in stops], np.float32)
    cs = np.array([s[1] for s in stops], np.float32)
    return xs, cs


class Campfire:
    def __init__(self, layout: Layout, rng: np.random.Generator) -> None:
        self.layout = layout
        self.rng = rng
        self.Fw, self.Fh = layout.fire_w, layout.fire_h
        self.heat = np.zeros((self.Fh, self.Fw), np.float32)
        self.display = np.zeros_like(self.heat)
        self.stepper = FixedStep(PHYSICS.fire_step_hz, max_steps=4)
        self.t = 0.0
        self.x0 = layout.fire_x - self.Fw // 2      # grid column of buffer col 0
        self.y0 = layout.fire_base - self.Fh + 1    # grid row of buffer row 0
        xs = np.arange(self.Fw, dtype=np.float32)
        self._xs = xs
        self._cols = np.arange(self.Fw)
        self._ramp_x, self._ramp_c = _ramp(PALETTE.fire_ramp)
        self._lv_th = np.array([lv[0] for lv in FIRE_LEVELS], np.float32)
        self._lv_glyphs = [codes(g) for g in (lv[1] for lv in FIRE_LEVELS)]
        gy, gx = np.mgrid[0:self.Fh, 0:self.Fw]
        self._grid_y = gy + self.y0
        self._grid_x = gx + self.x0
        self._cell_hash = hash01((gy * 7919 + gx * 104729).astype(np.int64), 17)

        self.sparks = ParticlePool(PHYSICS.max_sparks, ("x", "y", "vx", "vy", "age", "life"))
        self.smoke = ParticlePool(PHYSICS.max_smoke, ("x", "y", "vx", "vy", "age", "life", "seed", "steam"))
        self._spark_acc = 0.0
        self._smoke_acc = 0.0
        self.flicker = 1.0
        self.crackle = 0.0          # 1 right after a spark burst, decays quickly
        self.top_row = float(layout.fire_base)
        self._build_logs()

    # ------------------------------------------------------------------
    # simulation
    # ------------------------------------------------------------------
    def step(self, inten: float, wind: float) -> None:
        """One heat-propagation step (fixed rate)."""
        Fw, Fh, rng, t = self.Fw, self.Fh, self.rng, self.t
        heat = self.heat
        cen = (Fw - 1) / 2.0
        if inten > 0.01:
            half = self.layout.flame_w / 2.0 + 0.5
            d = np.abs(self._xs - cen) / half
            prof = np.clip(1.0 - d ** 1.8, 0.0, None)
            gate = 0.45 + 1.1 * noise1(t * 4.0 + self._xs * 0.8, 23)
            pulse = 0.8 + 0.4 * noise1(t * 1.3, 29)
            heat[Fh - 1] = np.minimum(1.6, prof * inten * gate * pulse)
        else:
            heat[Fh - 1] *= 0.6        # dying embers when the fire is switched off

        lean = 1 if wind > 0.8 else (-1 if wind < -0.8 else 0)
        dec = 1.15 / Fh / (max(inten, 0.25) ** 0.6)
        r = rng.random((Fh - 1, Fw))
        sx = self._cols[None, :] + np.where(r < 0.28, -1, np.where(r > 0.72, 1, 0))
        if lean:
            # each cell pulls heat from the *upwind* cell below it, so the
            # flame drifts downwind as it rises
            sx = sx - np.where(rng.random((Fh - 1, Fw)) < min(0.6, 0.18 * abs(wind)), lean, 0)
        sx = np.clip(sx, 0, Fw - 1)
        below = heat[1:]
        src = np.take_along_axis(below, sx, axis=1)
        v = src - dec * (0.45 + rng.random((Fh - 1, Fw))) - 0.02 * self._cell_hash[:-1]
        heat[:-1] = np.maximum(v, 0.0)
        # temporal smoothing of the displayed field
        self.display *= 0.42
        self.display += 0.58 * heat

    def update(self, dt: float, t: float, level: float, wind: float) -> None:
        """level = current (smoothed) intensity; 0 means extinguished."""
        self.t = t
        for _ in range(self.stepper.advance(dt)):
            self.step(level, wind)
            self.t += self.stepper.step
        self.crackle *= np.exp(-dt * 9.0)
        self.flicker = (0.82 + 0.20 * noise1(t * 6.5, 41) + 0.08 * noise1(t * 17.0, 43)
                        + 0.18 * self.crackle) * min(level / 1.7, 1.5)
        self._update_top()
        self._update_sparks(dt, level, wind)
        self._update_smoke(dt, level, wind)

    def _update_top(self) -> None:
        """Track the highest row with significant heat (where smoke starts)."""
        rows = np.flatnonzero((self.display > 0.25).any(axis=1))
        top = float(self.y0 + rows[0]) if rows.size else float(self.layout.fire_base)
        self.top_row = min(top, float(self.layout.fire_base - 3))

    def _update_sparks(self, dt: float, level: float, wind: float) -> None:
        p, rng, L = self.sparks, self.rng, self.layout
        self._spark_acc += dt * PHYSICS.spark_rate * level
        n = int(self._spark_acc)
        self._spark_acc -= n
        if n:
            top = self.top_row
            p.spawn(n,
                    x=L.fire_x + rng.normal(0, L.flame_w * 0.22, n),
                    y=rng.uniform(top, L.fire_base - 2, n),
                    vx=wind * 0.7 + rng.normal(0, 1.6, n),
                    vy=-rng.uniform(5.0, 12.0, n),
                    age=0.0, life=rng.uniform(0.5, 1.9, n))
        # crackle: now and then a pocket of sap pops and throws a burst of
        # fast sparks in a fan, briefly brightening the flame
        if level > 0.2 and rng.random() < PHYSICS.crackle_rate * dt * min(level, 2.5):
            k = int(rng.integers(8, 18))
            ang = rng.uniform(-1.1, 1.1, k)
            spd = rng.uniform(9.0, 18.0, k)
            p.spawn(k,
                    x=L.fire_x + rng.normal(0, L.flame_w * 0.15, k),
                    y=rng.uniform(L.fire_base - L.fire_h * 0.45, L.fire_base - 1, k),
                    vx=np.sin(ang) * spd / L.aspect * 0.5 + wind * 0.5,
                    vy=-np.cos(ang) * spd,
                    age=0.0, life=rng.uniform(0.4, 1.2, k))
            self.crackle = 1.0
        a = p.alive
        if a.any():
            p["age"][a] += dt
            p["vx"][a] += (rng.normal(0, 6.0, a.sum()) + (wind * 0.7 - p["vx"][a]) * 0.8) * dt
            p["vy"][a] += 2.2 * dt                       # sparks slow down as they cool
            p["x"][a] += p["vx"][a] * dt
            p["y"][a] += p["vy"][a] * dt
            p.kill(p.alive & ((p["age"] >= p["life"]) | (p["y"] < -1)))

    def _update_smoke(self, dt: float, level: float, wind: float) -> None:
        p, rng, L = self.smoke, self.rng, self.layout
        self._smoke_acc += dt * PHYSICS.smoke_rate * min(level, 2.5)
        n = int(self._smoke_acc)
        self._smoke_acc -= n
        if n:
            p.spawn(n,
                    x=L.fire_x + rng.normal(0, 1.2, n),
                    y=self.top_row - rng.uniform(0.0, 1.5, n),
                    vx=wind * 0.35 + rng.normal(0, 0.5, n),
                    vy=-rng.uniform(1.6, 3.2, n),
                    age=0.0, life=rng.uniform(2.5, 5.0, n),
                    seed=rng.random(n) * 1000, steam=0.0)
        a = p.alive
        if a.any():
            p["age"][a] += dt
            p["vx"][a] += ((wind * 0.9 - p["vx"][a]) * 0.35 + (noise1(p["seed"][a] + p["age"][a], 3) - 0.5) * 2.5) * dt
            p["x"][a] += p["vx"][a] * dt
            p["y"][a] += p["vy"][a] * dt
            p.kill(p.alive & ((p["age"] >= p["life"]) | (p["y"] < -1)))

    def prewarm(self, inten: float, wind: float, seconds: float = 3.0) -> None:
        steps = int(seconds * PHYSICS.fire_step_hz)
        for _ in range(steps):
            self.step(inten, wind)
            self.t += self.stepper.step
        self._update_top()
        for _ in range(int(seconds * 10)):
            self._update_sparks(0.1, inten, wind)
            self._update_smoke(0.1, inten, wind)

    # ------------------------------------------------------------------
    # logs (geometry built once, coloured every frame)
    # ------------------------------------------------------------------
    def _build_logs(self) -> None:
        L = self.layout
        cx, base = L.fire_x, L.h - 1
        half = L.flame_w // 2
        ys, xs, chars, kind = [], [], [], []   # kind: 0 bottom log, 1 side log, 2 teepee

        def add(y, x, ch, k):
            if 0 <= y < L.h and 0 <= x < L.w:
                ys.append(y)
                xs.append(x)
                chars.append(ord(ch))
                kind.append(k)

        # bottom log running across under the whole fire
        span = half + 7
        for x in range(cx - span, cx + span + 1):
            if x == cx - span:
                ch = "("
            elif x == cx + span:
                ch = ")"
            else:
                ch = "#" if abs(x - cx) <= half - 1 else "="
            add(base, x, ch, 0)
        # two logs either side of the flame base (the fire rises between them)
        for side in (-1, 1):
            for i in range(half + 1, half + 8):
                x = cx + side * i
                ch = "O" if i == half + 7 else ("=" if i % 4 else "-")
                add(base - 1, x, ch, 1)
        # leaning logs forming a small teepee around the flame base
        tall = max(3, min(L.fire_h // 3, 6))
        for side in (-1, 1):
            for r in range(tall):
                x = cx + side * (half + 3 - r)
                y = base - 1 - r
                g = "/" if side < 0 else "\\"
                add(y, x, g, 2)
                add(y, x + (-side), g, 2)
        self.log_y = np.array(ys, np.int64)
        self.log_x = np.array(xs, np.int64)
        self.log_chars = np.array(chars, np.int32)
        self.log_kind = np.array(kind, np.int8)
        n = len(ys)
        rng = np.random.default_rng(7)
        wood = np.array(PALETTE.wood, np.float32)
        grey = np.array(PALETTE.wood_grey, np.float32)
        mix = rng.random(n)[:, None] * 0.5
        self.log_base_col = (wood * (1 - mix) + grey * mix) * rng.uniform(0.8, 1.1, n)[:, None]
        self.log_dist = np.abs(self.log_x - cx) / max(1.0, half + 7)
        self.log_seed = rng.random(n).astype(np.float32) * 100

    # ------------------------------------------------------------------
    # drawing
    # ------------------------------------------------------------------
    def heat_color(self, h: np.ndarray) -> np.ndarray:
        cols = np.empty(h.shape + (3,), np.float32)
        for c in range(3):
            cols[..., c] = np.interp(h, self._ramp_x, self._ramp_c[:, c])
        return cols

    def draw_flame(self, canvas: Canvas) -> None:
        disp = self.display
        vis = disp > FIRE_LEVELS[0][0]
        if not vis.any():
            return
        h = disp[vis]
        level = np.searchsorted(self._lv_th, h, side="right")
        level = np.minimum(level, len(FIRE_LEVELS) - 1)
        # pick a glyph per cell; the choice changes slowly (every ~3 steps)
        slow = int(self.t * 7.0)
        pick = hash01((self._cell_hash[vis] * 1e6).astype(np.int64) + slow, 31)
        chars = np.empty(h.size, np.int32)
        for i, glyphs in enumerate(self._lv_glyphs):
            sel = level == i
            if sel.any():
                chars[sel] = glyphs[(pick[sel] * glyphs.size).astype(int) % glyphs.size]
        # flame edges: use bracket / slash glyphs that follow the contour
        left = np.zeros_like(disp)
        right = np.zeros_like(disp)
        left[:, 1:] = disp[:, :-1]
        right[:, :-1] = disp[:, 1:]
        lv, rv = left[vis], right[vis]
        mid = (h > 0.16) & (h < 0.7)
        up = np.zeros_like(disp)
        up[1:] = disp[:-1]
        tip = (up[vis] < h * 0.3) & (h > 0.12)
        e_left = mid & (lv < h * 0.35)
        e_right = mid & (rv < h * 0.35)
        chars[e_left] = np.where(pick[e_left] < 0.5, ord("("), ord("/"))
        chars[e_right] = np.where(pick[e_right] < 0.5, ord(")"), ord("\\"))
        chars[tip & ~e_left & ~e_right & (h < 0.5)] = ord("'")
        cols = self.heat_color(h) * np.clip(0.55 + 0.5 * self.flicker, 0.7, 1.2)
        canvas.put(self._grid_y[vis], self._grid_x[vis], chars, cols,
                   emissive=True, far=0.0)

    def draw_logs(self, canvas: Canvas, level: float) -> None:
        if self.log_y.size == 0:
            return
        # teepee logs are hidden where the flame is bright (fire shows through)
        show = np.ones(self.log_y.size, bool)
        by = self.log_y - self.y0
        bx = self.log_x - self.x0
        inside = (by >= 0) & (by < self.Fh) & (bx >= 0) & (bx < self.Fw)
        hot = np.zeros(self.log_y.size, np.float32)
        hot[inside] = self.display[by[inside], bx[inside]]
        show &= ~((self.log_kind == 2) & (hot > 0.45))
        show &= ~((self.log_kind == 1) & (hot > 0.75))
        # embers smoulder along the wood closest to the flame
        flick = noise1(self.log_seed + self.t * 3.0, 51)
        ember = np.clip(1.15 - self.log_dist * 1.3, 0, 1) * (0.35 + 0.65 * flick) * min(level / 1.7, 1.3)
        ember = np.clip(ember + hot * 0.6, 0, 1)[:, None]
        cols = self.log_base_col * (1 - ember * 0.6) + np.array(PALETTE.ember, np.float32) * ember * 0.9
        canvas.put(self.log_y[show], self.log_x[show], self.log_chars[show], cols[show],
                   emissive=False, far=0.0)
        # glowing coal bed directly under the flame
        L = self.layout
        half = L.flame_w // 2
        xs = np.arange(L.fire_x - half, L.fire_x + half + 1)
        coal = noise1(xs * 0.9 + self.t * 2.0, 61)
        hb = np.clip(coal * 0.8 + 0.3, 0, 1.15) * min(level / 1.7, 1.2)
        glyph = np.where(coal > 0.55, ord("#"), np.where(coal > 0.3, ord("*"), ord(",")))
        if level > 0.05:
            canvas.put(np.full(xs.size, L.h - 1), xs, glyph, self.heat_color(hb * 0.9),
                       emissive=True, far=0.0)

    def draw_sparks(self, canvas: Canvas) -> None:
        p = self.sparks
        a = p.alive
        if not a.any():
            return
        frac = (p["age"][a] / p["life"][a]).astype(np.float32)
        heat = np.clip(1.05 - frac * 1.1, 0.05, 1.05)
        blink = hash01((p["x"][a] * 997 + p["age"][a] * 61).astype(np.int64), 71) > 0.15
        gi = np.minimum((frac * SPARK_GLYPHS.size).astype(int), SPARK_GLYPHS.size - 1)
        ys = np.floor(p["y"][a]).astype(np.int64)
        xs = np.floor(p["x"][a]).astype(np.int64)
        canvas.put(ys[blink], xs[blink], SPARK_GLYPHS[gi][blink],
                   self.heat_color(heat)[blink], emissive=True, far=0.0)

    def add_steam(self, xs: np.ndarray, ys: np.ndarray) -> None:
        """A snowflake hit the flame: release a tiny, short-lived wisp of steam."""
        n = xs.size
        if n == 0:
            return
        rng = self.rng
        self.smoke.spawn(n, x=xs, y=ys - 1.0, vx=rng.normal(0, 0.8, n),
                         vy=-rng.uniform(3.0, 5.0, n), age=0.0,
                         life=rng.uniform(0.35, 0.7, n), seed=rng.random(n) * 1000, steam=1.0)

    def draw_smoke(self, canvas: Canvas) -> None:
        p = self.smoke
        a = p.alive
        if not a.any():
            return
        frac = (p["age"][a] / p["life"][a]).astype(np.float32)
        stage = np.minimum((frac * 4).astype(int), 3)
        seed = p["seed"][a].astype(np.int64)
        chars = np.empty(frac.size, np.int32)
        for s, g in enumerate(SMOKE_GLYPHS):
            sel = stage == s
            chars[sel] = g[seed[sel] % g.size]
        steam = p["steam"][a] > 0.5
        if steam.any():
            chars[steam] = STEAM_GLYPHS[seed[steam] % STEAM_GLYPHS.size]
        fade = (1.0 - frac) ** 0.9
        cols = np.array(PALETTE.smoke, np.float32) * (0.25 + 0.75 * fade)[:, None]
        cols[steam] = np.array(PALETTE.steam, np.float32) * fade[steam, None]
        ys = np.floor(p["y"][a]).astype(np.int64)
        xs = np.floor(p["x"][a]).astype(np.int64)
        canvas.put(ys, xs, chars, cols, far=0.35, min_far=0.5, skip_emissive=True)
