"""Fireflies: small yellow lights drifting and blinking among the trees.

They appear as yellow ``*``/``+`` points scattered through the forest in the
reference, and their amount is the "flies" value in the status bar.
"""

from __future__ import annotations

import numpy as np

from config import LIMITS, PALETTE, PHYSICS
from engine.animation import noise1
from engine.canvas import Canvas, codes
from engine.layout import Layout

GLYPHS = codes(".+*")


class Fireflies:
    def __init__(self, layout: Layout, rng: np.random.Generator) -> None:
        self.layout = layout
        per_unit = layout.w * layout.h * PHYSICS.flies_per_cell
        self.per_unit = per_unit
        n = int(per_unit * LIMITS["flies"][1]) + 1
        self.n = n
        # home positions concentrated in the lower forest and clearing
        self.hx = rng.random(n).astype(np.float32) * layout.w
        self.hy = rng.uniform(0.30, 0.95, n).astype(np.float32) * layout.h
        self.seed = (rng.random(n) * 1000).astype(np.float32)
        self.freq = rng.uniform(0.35, 1.2, n).astype(np.float32)
        self.order = rng.permutation(n)        # which flies appear first as density grows
        self.color = np.array(PALETTE.firefly, np.float32)

    def draw(self, canvas: Canvas, t: float, density: float) -> None:
        k = min(self.n, int(self.per_unit * density))
        if k <= 0:
            return
        idx = self.order[:k]
        s = self.seed[idx]
        wx = (noise1(s + t * 0.15, 81) - 0.5) * 14.0
        wy = (noise1(s * 1.3 + t * 0.12, 83) - 0.5) * 5.0
        x = (self.hx[idx] + wx) % self.layout.w
        y = np.clip(self.hy[idx] + wy, 0, self.layout.h - 1)
        b = np.sin(t * self.freq[idx] * 2.2 + s) * 0.5 + 0.5
        b = b ** 3 * (0.4 + 0.6 * noise1(s + t * 0.7, 87))
        vis = b > 0.08
        if not vis.any():
            return
        gi = np.where(b > 0.55, 2, np.where(b > 0.25, 1, 0))
        cols = self.color * (0.25 + 0.95 * b)[:, None]
        canvas.put(y[vis].astype(np.int64), x[vis].astype(np.int64), GLYPHS[gi[vis]],
                   cols[vis], emissive=True, far=0.4)
