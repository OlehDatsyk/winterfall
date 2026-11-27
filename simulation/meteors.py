"""Shooting stars: rare, quick streaks of light across the open sky."""

from __future__ import annotations

import numpy as np

from config import PALETTE
from engine.canvas import Canvas, codes
from engine.layout import Layout
from engine.particles import ParticlePool

# glyphs along the trail, from the head backwards
TRAIL = codes("*+-~-..")


class Meteors:
    """At most a couple of meteors at a time, a few per minute on average.

    Each one is a head moving in a straight line (mostly sideways, slightly
    down) with a fading trail. They are drawn with ``only_free`` so they pass
    *behind* trees, the moon and everything else.
    """

    def __init__(self, layout: Layout, rng: np.random.Generator, rate_per_min: float = 2.5) -> None:
        self.layout = layout
        self.rng = rng
        self.rate = rate_per_min / 60.0
        self.pool = ParticlePool(3, ("x", "y", "vx", "vy", "age", "life"))
        self.color = np.array(PALETTE.star_cold, np.float32)

    def update(self, dt: float) -> None:
        L, rng, p = self.layout, self.rng, self.pool
        if rng.random() < self.rate * dt:
            direction = -1.0 if rng.random() < 0.5 else 1.0
            speed = rng.uniform(55.0, 95.0)                     # columns / second
            p.spawn(1,
                    x=rng.uniform(0.15, 0.85) * L.w,
                    y=rng.uniform(0.03, 0.30) * L.ground_y,
                    vx=direction * speed,
                    vy=speed * L.aspect * rng.uniform(0.25, 0.55),  # rows / second
                    age=0.0,
                    life=rng.uniform(0.45, 0.9))
        a = p.alive
        if a.any():
            p["x"][a] += p["vx"][a] * dt
            p["y"][a] += p["vy"][a] * dt
            p["age"][a] += dt
            out = (p["x"] < -8) | (p["x"] > L.w + 8) | (p["y"] > L.ground_y)
            p.kill(p.alive & ((p["age"] >= p["life"]) | out))

    def draw(self, canvas: Canvas) -> None:
        p = self.pool
        for i in np.flatnonzero(p.alive):
            x, y, vx, vy = p["x"][i], p["y"][i], p["vx"][i], p["vy"][i]
            frac = p["age"][i] / p["life"][i]
            fade = 1.0 - frac ** 2                          # bright, then dies fast
            n = TRAIL.size
            # walk back along the path one column per trail glyph
            steps = np.arange(n, dtype=np.float32)
            xs = np.round(x - np.sign(vx) * steps).astype(np.int64)
            ys = np.round(y - (vy / max(abs(vx), 1e-3)) * steps).astype(np.int64)
            bright = fade * np.linspace(1.0, 0.25, n, dtype=np.float32)
            cols = self.color[None, :] * bright[:, None]
            canvas.put(ys, xs, TRAIL, cols, emissive=True, far=1.0, only_free=True)
