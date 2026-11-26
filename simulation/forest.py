"""The static landscape: layered pine forest, snowy clearing and fallen logs.

The landscape is generated once per layout (deterministically from the seed)
into a "static" Canvas. Every frame starts from a copy of it, and the dynamic
layers (stars, snow, fire, fog ...) are drawn on top or behind it.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from config import PALETTE
from engine.canvas import EMPTY, Canvas
from engine.layout import Layout

FAR, MID, NEAR = 0, 1, 2

# Interior "needle" textures per depth layer. Spaces make far trees airy.
NEEDLES = {
    FAR: "  ^ .' /\\ ^ .  ",
    MID: "Am ^/\\ #. m ^ M  A ",
    NEAR: "#HAm@M%#mAH8#&A",
}
SNOW_GLYPHS = "*=~-*\"'="
LAYER_FAR = {FAR: 1.0, MID: 0.6, NEAR: 0.22}


@dataclass
class Tree:
    cx: float
    apex: float       # row of the tip (may be above the screen)
    base: int         # row where the trunk meets the snow
    hw: float         # half-width (columns) at the bottom of the foliage
    tiers: int
    layer: int
    phase: float


def plan_trees(layout: Layout, rng: np.random.Generator) -> list[Tree]:
    """Decide where every tree goes. Far trees first, near trees last."""
    w, h, gy, a = layout.w, layout.h, layout.ground_y, layout.aspect
    keep_clear = layout.flame_w * 0.8 + 2          # never hide the fire
    trees: list[Tree] = []

    def add(cx, height, base, slope, layer):
        tiers = int(np.clip(height / rng.uniform(3.6, 5.2), 3, 14))
        trees.append(Tree(cx=cx, apex=base - height, base=int(base),
                          hw=height * slope / (a * 2.0) * 1.0,
                          tiers=tiers, layer=layer, phase=rng.random()))

    # far layer: a dense, low, misty tree line
    for _ in range(int(w / 6.5)):
        add(rng.uniform(-4, w + 4), h * rng.uniform(0.20, 0.42),
            gy + rng.integers(0, 2), rng.uniform(0.26, 0.38), FAR)

    # middle layer: tall slender pines, some directly behind the fire
    for _ in range(int(w / 9)):
        add(rng.uniform(-4, w + 4), h * rng.uniform(0.45, 0.80),
            gy + rng.integers(0, 3), rng.uniform(0.22, 0.32), MID)

    # near layer: big trees framing the clearing, kept away from the fire
    near_slots = max(2, int(w / 34))
    for i in range(near_slots):
        side = -1 if i % 2 == 0 else 1
        dist = rng.uniform(0.16, 0.40) * w
        cx = layout.fire_x + side * dist
        height = h * rng.uniform(0.66, 0.90)
        slope = rng.uniform(0.28, 0.36)
        hw = height * slope / (a * 2.0)
        if abs(cx - layout.fire_x) - hw * 0.55 < keep_clear:
            continue
        add(cx, height, gy + rng.integers(2, 5), slope, NEAR)

    # two giants at the edges whose tips leave the top of the screen
    for cx in (rng.uniform(-0.03, 0.04) * w, w - rng.uniform(-0.03, 0.04) * w):
        add(cx, h * rng.uniform(1.0, 1.12), int(h * 0.93), rng.uniform(0.40, 0.46), NEAR)
    return trees


def draw_tree(canvas: Canvas, tree: Tree, rng: np.random.Generator, moon_side: int) -> None:
    w, h = canvas.w, canvas.h
    needle_col, edge_col, snow_col = {
        FAR: PALETTE.tree_far, MID: PALETTE.tree_mid, NEAR: PALETTE.tree_near
    }[tree.layer]
    needle_col = np.array(needle_col, np.float32)
    edge_col = np.array(edge_col, np.float32)
    snow_col = np.array(snow_col, np.float32)
    trunk_col = np.array(PALETTE.trunk, np.float32) * (0.55 + 0.25 * tree.layer)
    needles = NEEDLES[tree.layer]
    far = LAYER_FAR[tree.layer]
    snow_p = {FAR: 0.10, MID: 0.22, NEAR: 0.32}[tree.layer]

    height = tree.base - tree.apex
    trunk_h = max(1, int(round(height * 0.07)))
    fol_bottom = tree.base - trunk_h
    span = max(1.0, fol_bottom - tree.apex)
    cx = tree.cx

    for y in range(max(0, int(math.ceil(tree.apex))), min(h, fol_bottom + 1)):
        t = (y - tree.apex) / span
        u = (t * tree.tiers + tree.phase) % 1.0          # position inside a tier
        envelope = 0.10 + 0.90 * t ** 0.92
        width = tree.hw * envelope * (0.58 + 0.42 * u) + rng.uniform(-0.45, 0.45)
        lx = int(round(cx - width))
        rx = int(round(cx + width))
        tier_bottom = u > 0.80
        if rx - lx < 1:
            x = int(round(cx))
            if 0 <= x < w:
                canvas.chars[y, x] = ord("A" if tree.layer else "^")
                canvas.colors[y, x] = edge_col * rng.uniform(0.9, 1.2)
                canvas.far[y, x] = far
                canvas.solid[y, x] = True
            continue
        for x in range(lx, rx + 1):
            if not 0 <= x < w:
                continue
            col = needle_col
            if x == lx:
                ch = "/"
                col = edge_col * (1.15 if moon_side < 0 else 0.9)
            elif x == rx:
                ch = "\\"
                col = edge_col * (1.15 if moon_side > 0 else 0.9)
            elif tier_bottom and (x == lx + 1 or x == rx - 1) and tree.layer > FAR:
                ch = "_"
                col = snow_col * 0.8
            else:
                ch = needles[int(rng.integers(len(needles)))]
                # snow settles on the upper surface of each branch tier
                if (tier_bottom or u < 0.18) and rng.random() < snow_p * (1.6 if tier_bottom else 0.7):
                    ch = SNOW_GLYPHS[int(rng.integers(len(SNOW_GLYPHS)))]
                    col = snow_col
                elif rng.random() < snow_p * 0.35:
                    ch = "*" if rng.random() < 0.5 else "."
                    col = snow_col * 0.85
            if ch == " ":
                if tree.layer == FAR:
                    continue          # far trees let the sky show through
                canvas.chars[y, x] = EMPTY
            else:
                canvas.chars[y, x] = ord(ch)
            canvas.colors[y, x] = col * rng.uniform(0.82, 1.15)
            canvas.far[y, x] = far
            canvas.solid[y, x] = True

    # trunk
    tw = 0 if tree.layer < NEAR else 1
    for y in range(max(0, fol_bottom + 1), min(h, tree.base + 1)):
        for dx in range(-tw, tw + 1):
            x = int(round(cx)) + dx
            if 0 <= x < w:
                canvas.chars[y, x] = ord("|" if dx != 0 or tw == 0 else "#")
                canvas.colors[y, x] = trunk_col * rng.uniform(0.85, 1.15)
                canvas.far[y, x] = far
                canvas.solid[y, x] = True


def draw_ground(canvas: Canvas, layout: Layout, rng: np.random.Generator) -> None:
    """Snow-covered clearing with perspective: sparse far rows, dense near rows."""
    w, h, gy = layout.w, layout.h, layout.ground_y
    far_c = np.array(PALETTE.ground_far, np.float32)
    near_c = np.array(PALETTE.ground_near, np.float32)
    rows = max(1, h - gy)
    for y in range(gy, h):
        f = (y - gy) / rows                       # 0 = horizon, 1 = bottom
        dens = 0.50 + 0.45 * f
        glyphs = "_~-.~_" if y == gy else ("._-',~" if f < 0.45 else "._-~=:o.")
        col = far_c + (near_c - far_c) * f
        for x in range(w):
            if rng.random() > dens:
                continue
            canvas.chars[y, x] = ord(glyphs[int(rng.integers(len(glyphs)))])
            canvas.colors[y, x] = col * rng.uniform(0.75, 1.15)
            canvas.far[y, x] = 0.55 * (1.0 - f)


def draw_ground_logs(canvas: Canvas, layout: Layout, rng: np.random.Generator) -> None:
    """Long fallen logs lying in the snow on both sides of the fire."""
    w, h, gy = layout.w, layout.h, layout.ground_y
    wood = np.array(PALETTE.wood, np.float32)
    grey = np.array(PALETTE.wood_grey, np.float32)
    end = np.array(PALETTE.wood_end, np.float32)
    snow = np.array(PALETTE.log_snow, np.float32)
    gap = layout.flame_w // 2 + 3
    rows = max(1, h - gy)

    def log(y, x0, length):
        f = (y - gy) / rows
        body = wood + (grey - wood) * rng.random()
        for i in range(length):
            x = x0 + i
            if not 0 <= x < w or abs(x - layout.fire_x) < gap:
                continue
            if i == 0:
                ch, col = ("(" if rng.random() < 0.5 else "O"), end
            elif i == length - 1:
                ch, col = (")" if rng.random() < 0.5 else "O"), end
            else:
                r = rng.random()
                ch = "=" if r < 0.78 else ("-" if r < 0.9 else "#")
                col = body
            canvas.chars[y, x] = ord(ch)
            canvas.colors[y, x] = col * (0.55 + 0.45 * f) * rng.uniform(0.85, 1.1)
            canvas.far[y, x] = 0.3 * (1 - f)
            # snow resting on top of the log
            if y - 1 > gy and 0 < i < length - 1 and rng.random() < 0.55:
                canvas.chars[y - 1, x] = ord("_" if rng.random() < 0.6 else "~")
                canvas.colors[y - 1, x] = snow * (0.6 + 0.4 * f)

    # seating logs right next to the fire (strongly lit)
    for side in (-1, 1):
        length = int(rng.integers(8, 14)) + layout.flame_w // 2
        y = h - 3 - (0 if side < 0 else 1)
        x0 = layout.fire_x + side * (gap + 2) - (length if side < 0 else 0)
        log(y, x0, length)
    # scattered logs further out
    for _ in range(max(4, w // 16)):
        y = int(rng.integers(gy + 2, h - 1))
        f = (y - gy) / rows
        length = int(rng.integers(5, 12) * (0.7 + 1.2 * f))
        x0 = int(rng.integers(-4, w))
        log(y, x0, length)


def build_landscape(canvas: Canvas, layout: Layout, rng: np.random.Generator) -> list[Tree]:
    """Generate the full static landscape into *canvas*; returns the tree plan."""
    canvas.clear()
    draw_ground(canvas, layout, rng)
    trees = plan_trees(layout, rng)
    moon_side = 1 if layout.moon_x > layout.fire_x else -1
    for tree in sorted(trees, key=lambda t: (t.layer, t.base)):
        draw_tree(canvas, tree, rng, moon_side)
    draw_ground_logs(canvas, layout, rng)
    return trees
