"""The World owns every simulation system and composes them into one Canvas."""

from __future__ import annotations

import numpy as np

from config import PHYSICS, SEED, Settings
from engine.animation import Smoothed, noise1
from engine.canvas import Canvas
from engine.layout import Layout
from engine.lighting import Lighting
from simulation.fire import Campfire
from simulation.fireflies import Fireflies
from simulation.fog import Fog
from simulation.meteors import Meteors
from simulation.forest import build_landscape
from simulation.snowfall import Snowfall
from simulation.stars import Moon, StarField


class Wind:
    """User wind setting plus slow natural gusts, eased so changes are smooth."""

    def __init__(self, base: float) -> None:
        self.base = Smoothed(base, rate=1.5)
        self.now = base

    def update(self, dt: float, t: float, target: float) -> float:
        b = self.base.update(dt, target)
        gust = 0.75 + 0.45 * noise1(t * 0.35, 7) + 0.25 * (noise1(t * 1.4, 11) - 0.5)
        self.now = b * gust
        return self.now


class World:
    """Holds the full scene state for a grid of ``w`` x ``h`` cells.

    ``update(dt)`` advances the simulation (delta-time based);
    ``compose()`` draws every layer into a Canvas in back-to-front order.
    The World knows nothing about Pygame, so it can be unit-tested headless.
    """

    def __init__(self, w: int, h: int, settings: Settings | None = None,
                 seed: int = SEED, aspect: float = 0.5, glyph_ok=None) -> None:
        self.settings = settings or Settings()
        self.seed = seed
        self.layout = Layout.from_grid(w, h, aspect)
        L = self.layout
        rng = np.random.default_rng(seed)
        self.rng = rng

        self.static = Canvas(L.w, L.h)
        self.trees = build_landscape(self.static, L, rng)
        self._carve_fire_pocket(rng)
        sky_mask = self.static.free_mask()
        sky_mask[L.ground_y:] = False

        self.stars = StarField(L, rng, sky_mask, glyph_ok)
        self.moon = Moon(L, rng)
        self.snow = Snowfall(L, rng, glyph_ok)
        self.fire = Campfire(L, rng)
        self.flies = Fireflies(L, rng)
        self.meteors = Meteors(L, rng, PHYSICS.meteors_per_minute)
        self.fog = Fog(L, rng)
        self.lighting = Lighting(L)
        self.canvas = Canvas(L.w, L.h)

        s = self.settings
        self.time = 0.0
        self.wind = Wind(s.wind)
        self.fire_level = Smoothed(s.fire if s.fire_on else 0.0, rate=1.2)
        self.snow_level = Smoothed(1.0 if s.snow_on else 0.0, rate=2.0)
        self.glow_level = Smoothed(1.0 if s.glow_on else 0.0, rate=3.0)
        self.moon_level = Smoothed(1.0 if s.moon_on else 0.0, rate=2.5)
        self.flies_level = Smoothed(s.flies, rate=2.0)
        self.glow_now = 0.0
        self.atmosphere_rgb = np.zeros((L.h, L.w, 3), np.float32)

        if s.snow_on:
            self.snow.prewarm(s.snow)
        if s.fire_on:
            self.fire.prewarm(s.fire, s.wind)
        self._update_derived()

    def _carve_fire_pocket(self, rng: np.random.Generator) -> None:
        """Clear landscape cells right around the flame (dithered ellipse).

        In the reference the fire burns in a dark gap; without this the flame
        would sit on top of busy tree/ground texture and lose its contrast.
        """
        L, st = self.layout, self.static
        cy = L.fire_base - L.fire_h * 0.45
        ry = L.fire_h * 0.62
        rx = L.flame_w * 0.75 + 2
        y0, y1 = int(cy - ry), min(L.h - 2, int(cy + ry))
        x0, x1 = int(L.fire_x - rx - 1), int(L.fire_x + rx + 2)
        ys, xs = np.mgrid[max(0, y0):y1, max(0, x0):min(L.w, x1)]
        d = ((xs - L.fire_x) / rx) ** 2 + ((ys - cy) / ry) ** 2
        clear = rng.random(d.shape) < (1.0 - d) * 1.4
        st.chars[ys[clear], xs[clear]] = 32
        st.solid[ys[clear], xs[clear]] = False

    # ------------------------------------------------------------------
    @property
    def w(self) -> int:
        return self.layout.w

    @property
    def h(self) -> int:
        return self.layout.h

    @property
    def wind_now(self) -> float:
        return self.wind.now

    def update(self, dt: float) -> None:
        """Advance the simulation by ``dt`` real seconds (scaled by speed)."""
        s = self.settings
        if s.paused:
            return
        dt = min(max(dt, 0.0), 0.25) * s.speed
        self.time += dt
        t = self.time
        wind = self.wind.update(dt, t, s.wind)
        fire = self.fire_level.update(dt, s.fire if s.fire_on else 0.0)
        snow = self.snow_level.update(dt, 1.0 if s.snow_on else 0.0)
        self.glow_level.update(dt, 1.0 if s.glow_on else 0.0)
        self.moon_level.update(dt, 1.0 if s.moon_on else 0.0)
        self.flies_level.update(dt, s.flies)

        self.snow.update(dt, t, wind, s.snow, snow)
        self.fire.update(dt, t, fire, wind)
        # snowflakes that drift into the flames hiss away as steam
        mx, my = self.snow.melt(self.fire.display, self.fire.y0, self.fire.x0)
        self.fire.add_steam(mx, my)
        self.meteors.update(dt)
        self.fog.update(dt, wind)
        self._update_derived()

    def _update_derived(self) -> None:
        f = self.fire
        self.glow_now = self.glow_level.value * f.flicker * 0.95

    # ------------------------------------------------------------------
    def compose(self) -> Canvas:
        """Draw every layer, back to front, and return the finished canvas."""
        c, t = self.canvas, self.time
        c.copy_from(self.static)                      # forest, ground, fallen logs
        self.moon.draw(c, self.moon_level.value)      # behind trees
        self.stars.draw(c, t)                         # only in open sky
        self.meteors.draw(c)                          # shooting stars, behind trees
        self.snow.draw(c, behind=True)                # distant flakes behind trees
        self.fire.draw_smoke(c)
        self.flies.draw(c, t, self.flies_level.value)
        self.fire.draw_logs(c, self.fire_level.value)
        self.fire.draw_flame(c)
        self.fire.draw_sparks(c)
        self.snow.draw(c, behind=False)               # near flakes in front
        glow = self.lighting.glow(self.glow_now)
        density = self.fog.compute(glow)
        self.fog.apply(c)
        self.lighting.apply(c, self.glow_now, self.moon_level.value)
        self.atmosphere_rgb = self.lighting.atmosphere(self.glow_now, self.moon_level.value, density)
        np.clip(c.colors, 0.0, 255.0, out=c.colors)
        return c
