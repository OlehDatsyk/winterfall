"""Slow-moving atmospheric fog that gives the forest depth."""

from __future__ import annotations

import numpy as np

from config import COMPOSITION, PALETTE
from engine.animation import value_noise_2d
from engine.canvas import EMPTY, Canvas, codes
from engine.layout import Layout

FOG_GLYPHS = codes(".-~.'-")


class Fog:
    """Fog density = vertical band profile x drifting noise texture.

    The band is a Gaussian centred low in the forest (where the tree trunks
    disappear into mist) plus a faint high-altitude haze. Density is applied
    in three ways:

    * existing characters are blended towards the fog colour in proportion to
      their distance (``Canvas.far``) - far trees fade more than near ones;
    * a few empty cells in the densest patches receive faint mist glyphs;
    * the density map is added to the screen-space haze by the lighting system.
    """

    def __init__(self, layout: Layout, rng: np.random.Generator, strength: float = 0.62) -> None:
        h, w = layout.h, layout.w
        self.w, self.h = w, h
        self.tex_w = w * 2
        self.tex = value_noise_2d(rng, h, self.tex_w, cell=(3.0, 18.0), octaves=3)
        self.detail = value_noise_2d(rng, h, self.tex_w, cell=(1.5, 5.0), octaves=2)
        ys = np.arange(h, dtype=np.float32)
        c, s = COMPOSITION.fog_center * h, COMPOSITION.fog_width * h
        band = np.exp(-((ys - c) / s) ** 2) + 0.18 * np.exp(-((ys - 0.25 * h) / (0.2 * h)) ** 2)
        self.band = (band * strength).astype(np.float32)
        self.offset = 0.0
        self.density = np.zeros((h, w), np.float32)
        self._cols = np.arange(w)
        self._color = np.array(PALETTE.fog, np.float32)

    def update(self, dt: float, wind: float) -> None:
        self.offset = (self.offset + dt * (0.6 + 0.8 * wind)) % self.tex_w

    def compute(self, glow: np.ndarray | None) -> np.ndarray:
        o = int(self.offset)
        frac = self.offset - o
        i0 = (self._cols + o) % self.tex_w
        i1 = (i0 + 1) % self.tex_w
        tex = self.tex[:, i0] * (1 - frac) + self.tex[:, i1] * frac
        d = self.band[:, None] * (0.25 + 0.75 * tex)
        if glow is not None:                       # the fire burns the mist away
            d *= np.clip(1.0 - glow * 1.6, 0.0, 1.0)
        self.density = d.astype(np.float32)
        return self.density

    def apply(self, canvas: Canvas) -> None:
        d = self.density
        a = (d * canvas.far * 0.55)[..., None]
        canvas.colors *= (1.0 - a)
        canvas.colors += self._color * a
        # faint mist glyphs in the densest empty patches
        o = int(self.offset * 1.6)
        det = self.detail[:, (self._cols + o) % self.tex_w]
        mist = (canvas.chars == EMPTY) & ~canvas.solid & (d > 0.30) & (det > 0.72)
        if mist.any():
            ys, xs = np.nonzero(mist)
            g = FOG_GLYPHS[(xs * 7 + ys * 3 + o) % FOG_GLYPHS.size]
            col = self._color[None, :] * (d[ys, xs] * 0.85)[:, None]
            canvas.put(ys, xs, g, col, far=1.0)
