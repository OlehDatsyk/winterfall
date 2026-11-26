"""Animation helpers: deterministic noise, smoothing, fixed-step timing, FPS meter."""

from __future__ import annotations

import math
from collections import deque

import numpy as np


# ---------------------------------------------------------------------------
# Deterministic hash noise
# ---------------------------------------------------------------------------

def hash01(i, seed: int = 0):
    """Hash integer(s) to pseudo-random float(s) in [0, 1).

    Works on Python ints and on NumPy integer arrays. The same input always
    produces the same output, which keeps procedural animation reproducible.
    """
    if isinstance(i, np.ndarray):
        h = (i.astype(np.int64) * 374761393 + seed * 668265263) & 0xFFFFFFFF
        h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
        h ^= h >> 16
        return (h & 0xFFFFFF).astype(np.float32) / float(0x1000000)
    h = (int(i) * 374761393 + seed * 668265263) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h ^= h >> 16
    return (h & 0xFFFFFF) / float(0x1000000)


def noise1(x, seed: int = 0):
    """Smooth 1-D value noise in [0, 1). Accepts a float or a NumPy array."""
    if isinstance(x, np.ndarray):
        i = np.floor(x)
        f = x - i
        i = i.astype(np.int64)
        u = f * f * (3.0 - 2.0 * f)
        a = hash01(i, seed)
        b = hash01(i + 1, seed)
        return a + (b - a) * u
    i = math.floor(x)
    f = x - i
    u = f * f * (3.0 - 2.0 * f)
    a = hash01(i, seed)
    b = hash01(i + 1, seed)
    return a + (b - a) * u


def value_noise_2d(rng: np.random.Generator, h: int, w: int,
                   cell: tuple[float, float] = (4.0, 16.0),
                   octaves: int = 3) -> np.ndarray:
    """Fractal value noise, tileable along x, normalised to [0, 1]."""
    out = np.zeros((h, w), np.float32)
    amp, total = 1.0, 0.0
    cy, cx = cell
    ys = np.arange(h, dtype=np.float32)
    xs = np.arange(w, dtype=np.float32)
    for _ in range(octaves):
        gh = int(math.ceil(h / cy)) + 2
        gw = max(2, int(round(w / cx)))
        grid = rng.random((gh, gw)).astype(np.float32)
        fy = ys / cy
        fx = xs * gw / w
        y0 = np.floor(fy).astype(int)
        x0 = np.floor(fx).astype(int)
        ty = fy - y0
        tx = fx - x0
        ty = ty * ty * (3 - 2 * ty)
        tx = tx * tx * (3 - 2 * tx)
        x1 = (x0 + 1) % gw  # wrap -> tileable horizontally
        x0 %= gw
        g00 = grid[y0][:, x0]
        g01 = grid[y0][:, x1]
        g10 = grid[y0 + 1][:, x0]
        g11 = grid[y0 + 1][:, x1]
        top = g00 + (g01 - g00) * tx[None, :]
        bot = g10 + (g11 - g10) * tx[None, :]
        out += amp * (top + (bot - top) * ty[:, None])
        total += amp
        amp *= 0.5
        cy = max(1.0, cy / 2)
        cx = max(1.0, cx / 2)
    out /= total
    lo, hi = float(out.min()), float(out.max())
    return (out - lo) / max(hi - lo, 1e-6)


# ---------------------------------------------------------------------------
# Smoothing and timing
# ---------------------------------------------------------------------------

class Smoothed:
    """A value that eases exponentially towards a target (frame-rate independent)."""

    def __init__(self, value: float, rate: float = 3.0) -> None:
        self.value = float(value)
        self.target = float(value)
        self.rate = rate

    def update(self, dt: float, target: float | None = None) -> float:
        if target is not None:
            self.target = float(target)
        k = 1.0 - math.exp(-self.rate * max(dt, 0.0))
        self.value += (self.target - self.value) * k
        return self.value

    def snap(self, value: float) -> None:
        self.value = self.target = float(value)


class FixedStep:
    """Accumulates delta time and reports how many fixed steps to run."""

    def __init__(self, hz: float, max_steps: int = 5) -> None:
        self.step = 1.0 / hz
        self.acc = 0.0
        self.max_steps = max_steps

    def advance(self, dt: float) -> int:
        self.acc += max(dt, 0.0)
        n = int(self.acc / self.step)
        self.acc -= n * self.step
        if n > self.max_steps:          # never spiral after a long stall
            n = self.max_steps
            self.acc = 0.0
        return n


class FpsMeter:
    """Measures the real frame rate over a sliding window of frame times."""

    def __init__(self, window: int = 24) -> None:
        self.times: deque[float] = deque(maxlen=window)

    def tick(self, dt: float) -> None:
        if dt > 0:
            self.times.append(dt)

    @property
    def fps(self) -> float:
        if not self.times:
            return 0.0
        return len(self.times) / sum(self.times)
