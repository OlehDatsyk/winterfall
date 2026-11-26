"""The character canvas: a grid of code points plus per-cell colour and metadata.

Every scene layer draws into a Canvas. The renderer only ever sees the final
composed Canvas, so the simulation stays completely independent of Pygame.
"""

from __future__ import annotations

import numpy as np

EMPTY = 32  # ord(" ")


def codes(text: str) -> np.ndarray:
    """Convert a string of characters into an int32 array of code points."""
    return np.array([ord(c) for c in text], dtype=np.int32)


class Canvas:
    """Structure-of-arrays character grid.

    chars    (h, w) int32   - Unicode code point per cell (32 = empty)
    colors   (h, w, 3) f32  - RGB colour, 0-255 (may exceed before clipping)
    emissive (h, w) bool    - cell emits its own light (fire, stars, UI);
                              the lighting pass leaves these untouched
    far      (h, w) f32     - 0 = foreground, 1 = far away; scales fog
    solid    (h, w) bool    - cell belongs to an opaque silhouette (trees);
                              background particles never draw here
    """

    def __init__(self, w: int, h: int) -> None:
        self.w, self.h = w, h
        self.chars = np.full((h, w), EMPTY, np.int32)
        self.colors = np.zeros((h, w, 3), np.float32)
        self.emissive = np.zeros((h, w), bool)
        self.far = np.ones((h, w), np.float32)
        self.solid = np.zeros((h, w), bool)

    # -- whole-canvas operations -------------------------------------------
    def clear(self) -> None:
        self.chars.fill(EMPTY)
        self.colors.fill(0.0)
        self.emissive.fill(False)
        self.far.fill(1.0)
        self.solid.fill(False)

    def copy_from(self, other: "Canvas") -> None:
        np.copyto(self.chars, other.chars)
        np.copyto(self.colors, other.colors)
        np.copyto(self.emissive, other.emissive)
        np.copyto(self.far, other.far)
        np.copyto(self.solid, other.solid)

    def free_mask(self) -> np.ndarray:
        return (self.chars == EMPTY) & ~self.solid

    # -- drawing -----------------------------------------------------------
    def put(self, ys, xs, chars, colors, *, emissive: bool = False,
            far=0.0, solid: bool | None = None, only_free: bool = False,
            skip_emissive: bool = False, min_far: float | None = None) -> None:
        """Write many cells at once.

        ys, xs    integer index arrays (out-of-range entries are ignored)
        chars     scalar code point or array matching ys
        colors    (3,) colour or (n, 3) array
        only_free draw only into empty, non-solid cells (things *behind* the scene)
        skip_emissive  never overwrite a light source (e.g. snow over flames)
        min_far   draw only over cells at least this far away
        """
        ys = np.asarray(ys, dtype=np.int64)
        xs = np.asarray(xs, dtype=np.int64)
        if ys.size == 0:
            return
        ok = (ys >= 0) & (ys < self.h) & (xs >= 0) & (xs < self.w)
        if only_free or skip_emissive or min_far is not None:
            yc = np.clip(ys, 0, self.h - 1)
            xc = np.clip(xs, 0, self.w - 1)
            if only_free:
                ok &= (self.chars[yc, xc] == EMPTY) & ~self.solid[yc, xc]
            if skip_emissive:
                ok &= ~self.emissive[yc, xc]
            if min_far is not None:
                ok &= (self.far[yc, xc] >= min_far) | (self.chars[yc, xc] == EMPTY)
        if not ok.any():
            return
        y, x = ys[ok], xs[ok]
        ch = np.asarray(chars)
        self.chars[y, x] = ch[ok] if ch.ndim else ch
        col = np.asarray(colors, dtype=np.float32)
        self.colors[y, x] = col[ok] if col.ndim == 2 else col
        self.emissive[y, x] = emissive
        f = np.asarray(far, dtype=np.float32)
        self.far[y, x] = f[ok] if f.ndim else f
        if solid is not None:
            self.solid[y, x] = solid

    def text(self, y: int, x: int, s: str, color, *, emissive: bool = True) -> None:
        """Write a string horizontally (used by UI overlays and tests)."""
        n = len(s)
        self.put(np.full(n, y), np.arange(x, x + n), codes(s), color,
                 emissive=emissive, far=0.0)
