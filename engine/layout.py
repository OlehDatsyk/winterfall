"""Scene layout: converts the fractional composition into grid coordinates."""

from __future__ import annotations

from dataclasses import dataclass

from config import COMPOSITION, Composition


@dataclass(frozen=True)
class Layout:
    w: int              # scene columns
    h: int              # scene rows (status bar excluded)
    aspect: float       # cell width / cell height in pixels (≈ 0.5 for most fonts)
    ground_y: int
    fire_x: int
    fire_base: int      # grid row of the bottom of the flame buffer
    fire_h: int         # rows in the flame buffer
    flame_w: int        # nominal flame width in columns
    fire_w: int         # columns in the flame buffer (flame + room to lean)
    moon_x: int
    moon_y: int
    moon_r: float       # radius in rows

    @classmethod
    def from_grid(cls, w: int, h: int, aspect: float = 0.5,
                  comp: Composition = COMPOSITION) -> "Layout":
        w = max(20, int(w))
        h = max(16, int(h))
        aspect = min(max(aspect, 0.3), 1.0)
        fire_h = max(8, int(round(h * comp.fire_height)))
        flame_w = max(5, int(round(comp.flame_ratio * fire_h / aspect)))
        flame_w = min(flame_w, w // 3)
        fire_w = flame_w + 8
        return cls(
            w=w, h=h, aspect=aspect,
            ground_y=int(h * comp.ground_y),
            fire_x=int(w * comp.fire_x),
            fire_base=h - 2,
            fire_h=fire_h,
            flame_w=flame_w,
            fire_w=fire_w,
            moon_x=int(w * comp.moon_x),
            moon_y=max(2, int(h * comp.moon_y)),
            moon_r=max(1.6, h * comp.moon_radius),
        )
