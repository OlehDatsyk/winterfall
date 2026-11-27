"""Procedural lighting: warm campfire glow, moonlight and the screen-space haze."""

from __future__ import annotations

import numpy as np

from config import PALETTE
from engine.canvas import EMPTY, Canvas
from engine.layout import Layout


class Lighting:
    """Pre-computes light fields for a layout and applies them every frame.

    Two outputs are produced:

    * ``apply()`` re-colours the characters themselves: non-emissive cells are
      dimmed by the ambient (moon) level and tinted by the fire glow.
    * ``atmosphere()`` returns a low-resolution RGB haze (one pixel per cell)
      that the renderer smooth-scales and adds *behind* the glyphs. This is what
      gives the fire its soft halo without making the whole screen bright.
    """

    def __init__(self, layout: Layout) -> None:
        self.layout = layout
        h, w = layout.h, layout.w
        ys, xs = np.mgrid[0:h, 0:w].astype(np.float32)

        # --- fire glow field (distances measured in "row" units) ---------
        fy = layout.fire_base - layout.fire_h * 0.30
        dx = (xs - layout.fire_x) * layout.aspect
        dy = ys - fy
        dy = np.where(dy > 0, dy * 1.35, dy * 0.85)       # light spreads up more
        radius = max(6.0, layout.fire_h * 1.55)
        d2 = (dx * dx + dy * dy) / (radius * radius)
        self.glow_field = (0.80 * np.exp(-d2 * 1.6) + 0.30 / (1.0 + 9.0 * d2)).astype(np.float32)
        self.halo_field = (np.exp(-d2 * 2.4) ** 1.2).astype(np.float32)

        # --- moon halo -----------------------------------------------------
        mdx = (xs - layout.moon_x) * layout.aspect
        mdy = ys - layout.moon_y
        md2 = (mdx * mdx + mdy * mdy) / max(1.0, (layout.moon_r * 3.2) ** 2)
        self.moon_field = np.exp(-md2).astype(np.float32)

        self._glow_rgb = np.array(PALETTE.glow, np.float32) / 255.0
        self._haze_rgb = np.array(PALETTE.glow_haze, np.float32)
        self._moon_rgb = np.array(PALETTE.moon_haze, np.float32)
        self._fog_rgb = np.array(PALETTE.fog_haze, np.float32)
        self._atm = np.zeros((h, w, 3), np.float32)

    def glow(self, level: float) -> np.ndarray:
        """Current glow strength per cell (0 .. ~1.1)."""
        return self.glow_field * level

    def apply(self, canvas: Canvas, glow_level: float, moon_level: float) -> None:
        lit = (~canvas.emissive) & (canvas.chars != EMPTY)
        if not lit.any():
            return
        ambient = 0.74 + 0.26 * moon_level
        g = (self.glow_field * glow_level)[..., None]
        col = canvas.colors
        # multiplicative term brightens reflective surfaces (snow) more than dark
        # bark; the additive term guarantees even dark wood picks up warm light.
        warm = g * self._glow_rgb                        # (h, w, 3)
        lit_col = (1.0 + 1.6 * warm) * ambient
        lit_col *= col
        lit_col += 90.0 * warm
        np.copyto(col, lit_col, where=lit[..., None])

    def atmosphere(self, glow_level: float, moon_level: float,
                   fog_density: np.ndarray | None) -> np.ndarray:
        atm = self._atm
        np.multiply(self.halo_field[..., None], self._haze_rgb * glow_level, out=atm)
        if moon_level > 0.01:
            atm += self.moon_field[..., None] * (self._moon_rgb * moon_level)
        if fog_density is not None:
            atm += fog_density[..., None] * self._fog_rgb
        return atm
