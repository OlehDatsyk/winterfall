"""Pygame character renderer.

Turns a composed Canvas into pixels:

1. the screen is cleared to the background colour;
2. the low-resolution atmosphere map (glow, moon halo, fog haze) is
   smooth-scaled to the grid's pixel size and added, giving soft light *behind*
   the characters;
3. every non-empty cell is drawn as an individual glyph.

Glyph surfaces are cached by (code point, colour quantised to 5 bits per
channel), so after the first second or two virtually every glyph is a cache
hit and drawing a frame is a single ``Surface.blits`` call.
"""

from __future__ import annotations

import os
from itertools import repeat
from pathlib import Path

import numpy as np
import pygame

from config import PALETTE, DisplayConfig
from engine.canvas import EMPTY, Canvas

FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
FALLBACK = {"·": ".", "°": "o", "✦": "*", "•": "*"}
CACHE_LIMIT = 40000
NOTDEF = "\U000F0000"          # private-use code point no font defines
LUT_SIZE = 0x2800              # coverage table covers ASCII .. Dingbats
HAZE_MAX_W = 1000              # widest intermediate haze surface (pixels)


def _bundled_font() -> Path | None:
    if FONT_DIR.is_dir():
        for p in sorted(FONT_DIR.iterdir()):
            if p.suffix.lower() in (".ttf", ".otf"):
                return p
    return None


class Renderer:
    def __init__(self, cfg: DisplayConfig) -> None:
        self.cfg = cfg
        self.cache: dict[int, pygame.Surface] = {}
        self.font: pygame.font.Font | None = None
        self.font_px = 0
        self.cell_w = self.cell_h = 1
        self.cols = self.rows = 0
        self.ox = self.oy = 0
        self._font_path = _bundled_font()
        self._font_name = None
        if self._font_path is None:
            available = set(pygame.font.get_fonts())
            for name in cfg.font_names:
                if name in available:
                    self._font_name = name
                    break
        self._glyph_ok: dict[str, bool] = {}

    # ------------------------------------------------------------------
    # font & grid
    # ------------------------------------------------------------------
    def _make_font(self, px: int) -> pygame.font.Font:
        if self._font_path is not None:
            return pygame.font.Font(str(self._font_path), px)
        if self._font_name is not None:
            return pygame.font.SysFont(self._font_name, px)
        return pygame.font.Font(None, px)   # last resort: pygame's default font

    def configure(self, size: tuple[int, int]) -> None:
        """Pick a font size for the window and compute the character grid."""
        W, H = max(160, size[0]), max(120, size[1])
        target = self.cfg.target_rows
        chosen = None
        for px in range(self.cfg.max_font_px, self.cfg.min_font_px - 1, -1):
            f = self._make_font(px)
            if H // max(1, f.get_linesize()) >= target:
                chosen = (px, f)
                break
        if chosen is None:
            px = self.cfg.min_font_px
            chosen = (px, self._make_font(px))
        self.font_px, self.font = chosen
        self.cell_w = max(1, self.font.size("M")[0])
        self.cell_h = max(1, self.font.get_linesize())
        self.cols = max(20, W // self.cell_w)
        self.rows = max(17, H // self.cell_h)
        self.ox = (W - self.cols * self.cell_w) // 2
        self.oy = (H - self.rows * self.cell_h) // 2
        self.cache.clear()
        self._glyph_ok.clear()
        xs = self.ox + np.arange(self.cols) * self.cell_w
        ys = self.oy + np.arange(self.rows) * self.cell_h
        gx, gy = np.meshgrid(xs, ys)
        self._px = gx.ravel().astype(np.int64)
        self._py = gy.ravel().astype(np.int64)
        self._build_coverage()
        # intermediate haze surface: exactly 1/2 of the grid's pixel
        # size on large screens (Pygame has a fast path for integer nearest
        # scaling), none (direct smooth scale) on small ones
        gw, gh = self.cols * self.cell_w, (self.rows - 1) * self.cell_h
        k = 1
        while gw // k > HAZE_MAX_W and k < 2:      # 2x has a fast path; 4x does not
            k *= 2
        self._haze_mid = None
        if k > 1 and gw % k == 0 and gh % k == 0:
            self._haze_mid = pygame.Surface((gw // k, gh // k))
        elif k > 1:
            self._haze_mid = pygame.Surface((max(1, round(gw / k)), max(1, round(gh / k))))
        self._text_cache: dict[tuple, pygame.Surface] = {}
        self._bg = np.array(self.cfg.background, np.float32)

    def _build_coverage(self) -> None:
        """Ink coverage (0..1) of every glyph, used to weight the bloom."""
        lut = np.full(LUT_SIZE, 0.25, np.float32)
        lut[EMPTY] = 0.0
        area = float(self.cell_w * self.cell_h)
        for cp in list(range(33, 127)) + [ord(c) for c in "·°✦•"]:
            ch = chr(cp)
            if cp >= 128 and not self.glyph_ok(ch):
                ch = FALLBACK.get(ch, "?")
            surf = self.font.render(ch, True, (255, 255, 255))
            alpha = pygame.surfarray.array_alpha(surf)
            lut[cp] = float(alpha.sum()) / (255.0 * area) if alpha.size else 0.0
        # normalise so a dense glyph such as '#' or '@' is about 1.0
        lut /= max(1e-3, float(np.percentile(lut[33:127], 95)))
        self._coverage = np.clip(lut, 0.0, 1.5)

    @property
    def scene_rows(self) -> int:
        return self.rows - 1          # last row is the status bar

    @property
    def aspect(self) -> float:
        return self.cell_w / self.cell_h

    def glyph_ok(self, ch: str) -> bool:
        """True when the current font has a real glyph for ``ch``."""
        ok = self._glyph_ok.get(ch)
        if ok is None:
            if ord(ch) < 128:
                ok = True
            else:
                try:
                    m = self.font.metrics(ch)
                    ok = bool(m) and m[0] is not None and m[0][4] > 0
                    if ok:
                        # fonts often return a valid metric for the .notdef box;
                        # compare the pixels with a code point that is never defined
                        a = pygame.image.tobytes(self.font.render(ch, False, (255, 255, 255)), "RGBA")
                        b = pygame.image.tobytes(self.font.render(NOTDEF, False, (255, 255, 255)), "RGBA")
                        ok = a != b
                except (pygame.error, TypeError, ValueError):
                    ok = False
            self._glyph_ok[ch] = ok
        return ok

    # ------------------------------------------------------------------
    # drawing
    # ------------------------------------------------------------------
    def _glyph(self, key: int) -> tuple:
        """Render, crop and premultiply one glyph; returns (surface, dx, dy).

        Cropping to the ink bounds roughly halves the number of pixels each
        blit has to blend, and premultiplied alpha uses Pygame's fastest
        blending path - together this is what keeps 1440p/4K at full speed.
        """
        cp = key >> 15
        r = ((key >> 10) & 31) * 8 + 4
        g = ((key >> 5) & 31) * 8 + 4
        b = (key & 31) * 8 + 4
        ch = chr(cp)
        if not self.glyph_ok(ch):
            ch = FALLBACK.get(ch, "?")
        if len(self.cache) > CACHE_LIMIT:
            self.cache.clear()
        surf = self.font.render(ch, True, (r, g, b))
        box = surf.get_bounding_rect()
        if box.w == 0 or box.h == 0:
            entry = (None, 0, 0)
        else:
            entry = (surf.subsurface(box).copy().premul_alpha(), box.x, box.y)
        self.cache[key] = entry
        return entry

    def _draw_haze(self, screen: pygame.Surface, canvas: Canvas,
                   atmosphere: np.ndarray | None) -> None:
        """Soft light behind the characters.

        The world's atmosphere (fire halo, moon halo, fog) plus a bloom computed
        at grid resolution, so bright glyphs glow softly like characters on a
        real display at night. The map has one pixel per cell; it is smooth-
        scaled to an intermediate size and then enlarged with a cheap nearest-
        neighbour scale straight into the screen. The map is a smooth gradient,
        so the second step is invisible but saves ~70 % of the cost at 4K.
        """
        h, w = canvas.h, canvas.w
        area = self._scene_rect(screen, h, w)
        atm = np.zeros((h, w, 3), np.float32) if atmosphere is None else atmosphere.copy()
        if self.cfg.bloom > 0:
            atm += self._cell_bloom(canvas)
        atm += self._bg
        np.clip(atm, 0, 255, out=atm)
        small = pygame.surfarray.make_surface(np.ascontiguousarray(atm.astype(np.uint8).transpose(1, 0, 2)))
        dest = screen.subsurface(area)
        mid = self._haze_mid
        if mid is None:
            pygame.transform.smoothscale(small, area.size, dest)
        else:
            pygame.transform.smoothscale(small, mid.get_size(), mid)
            pygame.transform.scale(mid, area.size, dest)

    def _scene_rect(self, screen: pygame.Surface, h: int, w: int) -> pygame.Rect:
        return pygame.Rect(self.ox, self.oy, w * self.cell_w, h * self.cell_h).clip(screen.get_rect())

    def draw(self, screen: pygame.Surface, canvas: Canvas, atmosphere: np.ndarray | None,
             status: list[tuple[str, tuple[int, int, int]]], help_box: list[str] | None) -> None:
        h, w = canvas.h, canvas.w
        # the haze repaints the whole scene area, so only the margins and the
        # status row need clearing (saves a full-screen fill at 4K)
        area = self._scene_rect(screen, h, w)
        sw, sh = screen.get_size()
        bg = self.cfg.background
        screen.fill(bg, (0, 0, sw, area.top))
        screen.fill(bg, (0, area.bottom, sw, sh - area.bottom))
        screen.fill(bg, (0, area.top, area.left, area.h))
        screen.fill(bg, (area.right, area.top, sw - area.right, area.h))

        # 1) background haze + bloom
        self._draw_haze(screen, canvas, atmosphere)

        # 2) the character grid
        q = np.clip(canvas.colors, 0, 255).astype(np.int64) >> 3
        keys = (canvas.chars.astype(np.int64) << 15) | (q[..., 0] << 10) | (q[..., 1] << 5) | q[..., 2]
        # glyphs dimmer than ~12/255 are invisible against the haze; skip them
        visible = (canvas.chars != EMPTY) & (q.max(axis=-1) > 1)
        flat = np.flatnonzero(visible.ravel())
        # canvas rows map 1:1 onto the first ``h`` grid rows
        cols = self.cols
        if w != cols:
            fy, fx = np.divmod(flat, w)
            grid_idx = fy * cols + fx
        else:
            grid_idx = flat
        # Group the cells by glyph key so the Python-level work is done once
        # per *distinct* glyph (a few thousand) instead of once per cell
        # (10-20 thousand); positions are computed with NumPy and the blit
        # sequence is assembled by C-level zip().
        if flat.size:
            uk, inv = np.unique(keys.ravel()[flat], return_inverse=True)
            cache, make = self.cache, self._glyph
            entries = [cache.get(k) or make(k) for k in uk.tolist()]
            surfs = [e[0] for e in entries]
            ok = np.fromiter((s is not None for s in surfs), bool, len(surfs))
            dxy = np.array([(e[1], e[2]) for e in entries], np.int64).reshape(-1, 2)
            keep = ok[inv]
            inv, gi = inv[keep], grid_idx[keep]
            xs = (self._px[gi] + dxy[inv, 0]).tolist()
            ys = (self._py[gi] + dxy[inv, 1]).tolist()
            seq = [surfs[j] for j in inv.tolist()]
            screen.blits(zip(seq, zip(xs, ys, strict=True), repeat(None),  # noqa: B905 - repeat() is endless
                             repeat(pygame.BLEND_PREMULTIPLIED)),
                         doreturn=False)

        # 3) status bar on the last row
        self._draw_status(screen, status)
        # 4) help overlay
        if help_box:
            self._draw_help(screen, help_box)

    def _cell_bloom(self, canvas: Canvas) -> np.ndarray:
        """Light emitted by each glyph = colour x ink coverage, slightly blurred."""
        cov = self._coverage[np.minimum(canvas.chars, LUT_SIZE - 1)]
        b = canvas.colors * cov[..., None]
        # brighter glyphs bloom disproportionately (soft threshold)
        lum = b.max(axis=-1, keepdims=True) * (1.0 / 255.0)
        b *= np.clip(lum * lum * 2.2, 0.08, 1.0)
        # separable blur: cells are ~2x taller than wide, so blur wider in x
        out = b * 0.40
        out[:, 1:] += b[:, :-1] * 0.22
        out[:, :-1] += b[:, 1:] * 0.22
        out[:, 2:] += b[:, :-2] * 0.08
        out[:, :-2] += b[:, 2:] * 0.08
        v = out * 0.6
        v[1:] += out[:-1] * 0.2
        v[:-1] += out[1:] * 0.2
        return v * (0.42 * self.cfg.bloom)

    def _text(self, screen, x_cell: int, y_cell: int, text: str, color) -> None:
        key = (text, color)
        surf = self._text_cache.get(key)
        if surf is None:
            if len(self._text_cache) > 512:
                self._text_cache.clear()
            surf = self._text_cache[key] = self.font.render(text, True, color)
        screen.blit(surf, (self.ox + x_cell * self.cell_w, self.oy + y_cell * self.cell_h))

    def _draw_status(self, screen, segments) -> None:
        y = self.rows - 1
        x = 0
        for text, color in segments:
            if x >= self.cols:
                break
            text = text[: self.cols - x]
            self._text(screen, x, y, text, color)
            x += len(text)

    def _draw_help(self, screen, lines: list[str]) -> None:
        bw = max(len(s) for s in lines)
        bh = len(lines)
        x0 = max(0, (self.cols - bw) // 2)
        y0 = max(0, (self.scene_rows - bh) // 3)
        rect = pygame.Rect(self.ox + x0 * self.cell_w - self.cell_w // 2,
                           self.oy + y0 * self.cell_h,
                           (bw + 1) * self.cell_w, bh * self.cell_h)
        screen.fill(PALETTE.ui_panel, rect)
        for i, line in enumerate(lines):
            framed = line.startswith("+")
            color = PALETTE.ui_dim if framed else PALETTE.ui_text
            self._text(screen, x0, y0 + i, line, color)
            if i == 1:  # title row highlighted
                self._text(screen, x0 + 2, y0 + i, line[2:12], PALETTE.ui_title)


def set_dpi_awareness() -> None:
    """Prevent Windows from bitmap-scaling the window (keeps glyphs crisp)."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001 - best effort only
            pass
