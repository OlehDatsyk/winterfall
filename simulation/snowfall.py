"""Snowfall particle system with depth, wind and sway."""

from __future__ import annotations

import numpy as np

from config import LIMITS, PALETTE, PHYSICS
from engine.canvas import Canvas
from engine.layout import Layout
from engine.particles import ParticlePool

FIELDS = ("x", "y", "z", "vy", "freq", "phase", "amp", "land", "char")


class Snowfall:
    """A fixed pool of flakes.

    Each flake has a depth ``z`` in [0, 1]: far flakes (small z) are tiny, dim,
    slow and drawn *behind* trees; near flakes are large, bright, fast and drawn
    in front of everything except light sources. Wind pushes near flakes more
    than far ones (parallax), and every flake sways on its own sine wave.
    """

    BEHIND = 0.45   # flakes with z below this are behind the forest

    def __init__(self, layout: Layout, rng: np.random.Generator, glyph_ok=None) -> None:
        self.layout = layout
        self.rng = rng
        self.per_unit = layout.w * layout.h * PHYSICS.snow_per_cell
        cap = int(self.per_unit * LIMITS["snow"][1]) + 8
        self.pool = ParticlePool(cap, FIELDS)
        ok = glyph_ok or (lambda c: True)
        dot = "·" if ok("·") else "."
        # glyph sets by depth bucket (far -> near)
        self.glyph_sets = [
            np.array([ord(c) for c in s], np.int32)
            for s in (".'", f".*{dot}", "*+*", "**")
        ]
        self.color = np.array(PALETTE.snow, np.float32)
        self._spawn_budget = 0.0

    def target_count(self, density: float, level: float) -> int:
        return int(self.per_unit * density * level)

    def _spawn(self, n: int, y_lo: float, y_hi: float) -> None:
        if n <= 0:
            return
        rng, L = self.rng, self.layout
        z = rng.random(n) ** 1.15                     # slightly more far flakes than near ones
        bucket = np.minimum((z * 4).astype(int), 3)
        chars = np.empty(n, np.float32)
        for b in range(4):
            sel = bucket == b
            gs = self.glyph_sets[b]
            chars[sel] = gs[rng.integers(0, gs.size, sel.sum())]
        land = np.where(z < self.BEHIND,
                        rng.uniform(L.ground_y - 1, L.h + 1, n), L.h + 1)
        self.pool.spawn(
            n,
            x=rng.random(n) * L.w,
            y=rng.uniform(y_lo, y_hi, n),
            z=z,
            vy=(1.6 + 7.5 * z) * rng.uniform(0.8, 1.2, n),
            freq=rng.uniform(0.6, 2.2, n),
            phase=rng.random(n) * np.pi * 2,
            amp=rng.uniform(0.3, 1.6, n) * (0.4 + z),
            land=land,
            char=chars,
        )

    def prewarm(self, density: float) -> None:
        self.pool.clear()
        self._spawn(self.target_count(density, 1.0), 0.0, self.layout.h)

    def update(self, dt: float, t: float, wind: float, density: float, level: float) -> None:
        p = self.pool
        a = p.alive
        if a.any():
            z = p["z"][a]
            vx = wind * (0.9 + 2.6 * z) + p["amp"][a] * np.cos(t * p["freq"][a] + p["phase"][a])
            p["x"][a] = (p["x"][a] + vx * dt) % self.layout.w
            p["y"][a] += p["vy"][a] * dt
            p.kill(p.alive & (p["y"] >= p["land"]))
        # respawn at the top to maintain the target density (rate limited so
        # increasing the density produces a natural stream, not a sheet)
        deficit = self.target_count(density, level) - p.count
        if deficit > 0:
            self._spawn_budget += dt * max(4.0, self.per_unit * density * 0.7)
            n = min(deficit, int(self._spawn_budget))
            self._spawn_budget -= n
            self._spawn(n, -2.0, 0.0)
        else:
            self._spawn_budget = 0.0

    def melt(self, heat: np.ndarray, y0: int, x0: int, threshold: float = 0.18):
        """Remove near flakes that fall into hot flame cells.

        ``heat`` is the fire's displayed heat buffer whose top-left cell sits at
        grid (y0, x0). Returns the x/y positions of the melted flakes so the
        fire can release a puff of steam there.
        """
        p = self.pool
        idx = np.flatnonzero(p.alive & (p["z"] >= self.BEHIND))
        if idx.size == 0:
            return np.empty(0, np.float32), np.empty(0, np.float32)
        by = np.floor(p["y"][idx]).astype(np.int64) - y0
        bx = np.floor(p["x"][idx]).astype(np.int64) - x0
        fh, fw = heat.shape
        inside = (by >= 0) & (by < fh) & (bx >= 0) & (bx < fw)
        hot = np.zeros(idx.size, bool)
        hot[inside] = heat[by[inside], bx[inside]] > threshold
        hit = idx[hot]
        xs, ys = p["x"][hit].copy(), p["y"][hit].copy()
        p.alive[hit] = False
        return xs, ys

    def draw(self, canvas: Canvas, behind: bool) -> None:
        p = self.pool
        z = p["z"]
        sel = p.alive & ((z < self.BEHIND) if behind else (z >= self.BEHIND))
        if not sel.any():
            return
        zs = z[sel]
        ys = np.floor(p["y"][sel]).astype(np.int64)
        xs = np.floor(p["x"][sel]).astype(np.int64)
        cols = self.color * (0.42 + 0.62 * zs)[:, None]
        chars = p["char"][sel].astype(np.int32)
        if behind:
            canvas.put(ys, xs, chars, cols, far=1.0 - zs, min_far=0.95)
        else:
            canvas.put(ys, xs, chars, cols, far=1.0 - zs, skip_emissive=True)
