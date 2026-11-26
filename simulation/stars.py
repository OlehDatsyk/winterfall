"""Star field with natural twinkling, and the ASCII moon."""

from __future__ import annotations

import numpy as np

from config import PALETTE, PHYSICS
from engine.animation import hash01
from engine.canvas import Canvas, codes
from engine.layout import Layout

# Brightness classes -> candidate glyphs (dim .. brilliant).
STAR_GLYPHS = (
    ".'`",        # faint
    ".·'",        # dim
    "+·*°",       # medium
    "*+✦",        # bright
)


class StarField:
    """Hundreds of stars with individual brightness and twinkle behaviour.

    * positions use a jittered blue-noise-like scatter (no visible grid)
    * brightness follows a power law: many faint stars, a few brilliant ones
    * ~70 % of stars shimmer gently, ~20 % twinkle strongly, ~10 % occasionally
      vanish completely for a moment
    """

    def __init__(self, layout: Layout, rng: np.random.Generator,
                 sky_mask: np.ndarray, glyph_ok=None) -> None:
        sky_rows = max(1, layout.ground_y)
        # Every visible sky cell gets a star with a probability that fades
        # towards the horizon. Sampling per cell avoids any grid pattern and
        # guarantees the density is independent of how many trees there are.
        cy, cx = np.nonzero(sky_mask[:sky_rows])
        p = PHYSICS.star_density * (1.25 - 0.75 * (cy / sky_rows)) if cy.size else cy
        keep = rng.random(cy.size) < p
        self.ys, self.xs = cy[keep].astype(np.int64), cx[keep].astype(np.int64)
        m = self.ys.size

        self.base = (0.32 + 0.68 * rng.random(m) ** 1.9).astype(np.float32)
        cls = np.digitize(self.base, (0.38, 0.55, 0.78))
        glyphs = []
        for c in cls:
            options = STAR_GLYPHS[c]
            if glyph_ok is not None:
                options = "".join(g for g in options if glyph_ok(g)) or "."
            glyphs.append(options[int(rng.integers(len(options)))])
        self.chars = codes("".join(glyphs)) if glyphs else np.zeros(0, np.int32)

        kind = rng.random(m)
        self.amp = np.where(kind < 0.7, 0.12, np.where(kind < 0.9, 0.45, 0.9)).astype(np.float32)
        self.vanish = kind >= 0.9
        self.freq = (0.4 + 2.6 * rng.random(m)).astype(np.float32)
        self.phase = (rng.random(m) * np.pi * 2).astype(np.float32)
        warm = rng.random(m) < 0.18
        cold = np.array(PALETTE.star_cold, np.float32)
        hot = np.array(PALETTE.star_warm, np.float32)
        self.tint = np.where(warm[:, None], hot, cold).astype(np.float32)
        self.seed = int(rng.integers(1 << 30))

    @property
    def count(self) -> int:
        return int(self.ys.size)

    def brightness(self, t: float) -> np.ndarray:
        s = np.sin(t * self.freq + self.phase)
        # a second, slower wave makes the pattern non-periodic
        s2 = np.sin(t * self.freq * 0.37 + self.phase * 1.7)
        b = self.base * (1.0 - self.amp * (0.5 + 0.5 * s) * (0.6 + 0.4 * s2))
        # stars of the "vanish" class drop out when both waves dip
        gone = self.vanish & (s < -0.55) & (s2 < 0.1)
        return np.where(gone, 0.0, np.clip(b, 0.0, 1.0)).astype(np.float32)

    def draw(self, canvas: Canvas, t: float) -> None:
        b = self.brightness(t)
        vis = b > 0.06
        if not vis.any():
            return
        canvas.put(self.ys[vis], self.xs[vis], self.chars[vis],
                   self.tint[vis] * b[vis, None], emissive=True, far=1.0,
                   only_free=True)


class Moon:
    """A small moon made of 0/O characters with a softly glowing limb."""

    def __init__(self, layout: Layout, rng: np.random.Generator) -> None:
        r_rows = layout.moon_r
        r_cols = r_rows / layout.aspect  # cells are ~2x taller than wide
        cy, cx = layout.moon_y, layout.moon_x
        ys, xs, chars, shade = [], [], [], []
        for y in range(int(cy - r_rows - 1), int(cy + r_rows + 2)):
            for x in range(int(cx - r_cols - 2), int(cx + r_cols + 3)):
                dy = (y - cy) / r_rows
                dx = (x - cx) / r_cols
                d = (dx * dx + dy * dy) ** 0.5
                if d > 1.0:
                    continue
                crater = hash01(x * 92821 + y * 68917, 5) < 0.22 and d < 0.8
                if d > 0.86:
                    ch = "o" if abs(dy) > 0.6 else ("(" if dx < 0 else ")")
                elif crater:
                    ch = "." if hash01(x + y * 31, 9) < 0.5 else "o"
                else:
                    ch = "0" if hash01(x * 7 + y * 13, 3) < 0.55 else "O"
                ys.append(y)
                xs.append(x)
                chars.append(ord(ch))
                # light from the upper right; soft limb darkening
                shade.append(max(0.45, 1.0 - 0.45 * d ** 2 + 0.15 * (dx - dy)))
        self.ys = np.array(ys, np.int64)
        self.xs = np.array(xs, np.int64)
        self.chars = np.array(chars, np.int32)
        col = np.array(PALETTE.moon, np.float32)
        self.colors = np.clip(np.array(shade, np.float32)[:, None] * col, 0, 255)

    def draw(self, canvas: Canvas, level: float) -> None:
        if level <= 0.02 or self.ys.size == 0:
            return
        canvas.put(self.ys, self.xs, self.chars, self.colors * level,
                   emissive=True, far=1.0, only_free=True)
