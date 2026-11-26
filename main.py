"""Winterfall - an ASCII winter night simulation.

Run:  python main.py            (windowed)
      python main.py --fullscreen
      python main.py --help     (all options)
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import warnings
from pathlib import Path

os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
warnings.filterwarnings("ignore", message="pkg_resources is deprecated")

import pygame  # noqa: E402

from config import LIMITS, SEED, DisplayConfig, Settings  # noqa: E402
from engine.animation import FpsMeter  # noqa: E402
from engine.renderer import Renderer, set_dpi_awareness  # noqa: E402
from engine.world import World  # noqa: E402
from ui.help_screen import help_box  # noqa: E402
from ui.status_bar import status_segments  # noqa: E402

ROOT = Path(__file__).resolve().parent


def adjust(settings: Settings, name: str, direction: int) -> None:
    lo, hi, step = LIMITS[name]
    value = getattr(settings, name) + direction * step
    setattr(settings, name, round(min(hi, max(lo, value)), 2))


class App:
    def __init__(self, cfg: DisplayConfig, seed: int) -> None:
        self.cfg = cfg
        self.seed = seed
        self.settings = Settings()
        self.fps = FpsMeter(window=cfg.target_fps)
        self.fullscreen = cfg.fullscreen
        self.windowed_size = cfg.window_size
        self.clock = pygame.time.Clock()
        self.renderer = Renderer(cfg)
        self.screen = self._open_window()
        self.world: World | None = None
        self.rebuild()
        self.running = True

    # ------------------------------------------------------------------
    def _open_window(self) -> pygame.Surface:
        if self.fullscreen:
            screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            screen = pygame.display.set_mode(self.windowed_size, pygame.RESIZABLE)
        pygame.display.set_caption(self.cfg.title)
        return screen

    def rebuild(self) -> None:
        """(Re)create the character grid and the world for the current window."""
        self.screen = pygame.display.get_surface()
        r = self.renderer
        r.configure(self.screen.get_size())
        self.world = World(r.cols, r.scene_rows, self.settings, seed=self.seed,
                           aspect=r.aspect, glyph_ok=r.glyph_ok)

    def toggle_fullscreen(self) -> None:
        if not self.fullscreen:
            self.windowed_size = self.screen.get_size()
        self.fullscreen = not self.fullscreen
        self.screen = self._open_window()
        self.rebuild()

    def screenshot(self, path: Path | None = None) -> Path:
        if path is None:
            folder = ROOT / "screenshots"
            folder.mkdir(exist_ok=True)
            path = folder / time.strftime("winterfall-%Y%m%d-%H%M%S.png")
        pygame.image.save(self.screen, str(path))
        return path

    # ------------------------------------------------------------------
    def handle_key(self, key: int, mod: int) -> None:
        s = self.settings
        if key == pygame.K_ESCAPE:
            self.running = False
        elif key == pygame.K_SPACE:
            s.paused = not s.paused
        elif key == pygame.K_UP:
            adjust(s, "speed", +1)
        elif key == pygame.K_DOWN:
            adjust(s, "speed", -1)
        elif key == pygame.K_RIGHT:
            adjust(s, "wind", +1)
        elif key == pygame.K_LEFT:
            adjust(s, "wind", -1)
        elif key == pygame.K_s:
            s.snow_on = not s.snow_on
        elif key == pygame.K_f:
            s.fire_on = not s.fire_on
        elif key == pygame.K_g:
            s.glow_on = not s.glow_on
        elif key == pygame.K_m:
            s.moon_on = not s.moon_on
        elif key == pygame.K_h:
            s.show_help = not s.show_help
        elif key in (pygame.K_1, pygame.K_KP1):
            adjust(s, "snow", -1)
        elif key in (pygame.K_2, pygame.K_KP2):
            adjust(s, "snow", +1)
        elif key in (pygame.K_3, pygame.K_KP3):
            adjust(s, "fire", -1)
        elif key in (pygame.K_4, pygame.K_KP4):
            adjust(s, "fire", +1)
        elif key in (pygame.K_5, pygame.K_KP5):
            adjust(s, "flies", -1)
        elif key in (pygame.K_6, pygame.K_KP6):
            adjust(s, "flies", +1)
        elif key == pygame.K_r:
            help_open = s.show_help
            s.reset()
            s.show_help = help_open
            self.rebuild()
        elif key == pygame.K_F11 or (key == pygame.K_RETURN and mod & pygame.KMOD_ALT):
            self.toggle_fullscreen()
        elif key == pygame.K_F12:
            print(f"screenshot saved: {self.screenshot()}")

    def process_events(self) -> None:
        resized = False
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                self.handle_key(event.key, event.mod)
            elif event.type == pygame.VIDEORESIZE and not self.fullscreen:
                resized = True
        if resized:
            self.rebuild()

    def frame(self, dt: float) -> None:
        world = self.world
        world.update(dt)
        canvas = world.compose()
        status = status_segments(self.settings, self.fps.fps, self.renderer.cols)
        box = help_box(self.renderer.cols) if self.settings.show_help else None
        self.renderer.draw(self.screen, canvas, world.atmosphere_rgb, status, box)
        pygame.display.flip()

    def run(self) -> None:
        self.clock.tick()
        while self.running:
            dt = self.clock.tick(self.cfg.target_fps) / 1000.0
            self.fps.tick(dt)
            self.process_events()
            if not self.running:
                break
            self.frame(dt)

    def run_headless(self, seconds: float, capture: Path | None, keys: list[str]) -> dict:
        """Simulate ``seconds`` at the target frame rate without waiting (tests/docs)."""
        dt = 1.0 / self.cfg.target_fps
        for k in keys:
            self.handle_key(getattr(pygame, f"K_{k}"), 0)
        frames = max(1, int(seconds * self.cfg.target_fps))
        t0 = time.perf_counter()
        for _ in range(frames):
            self.fps.tick(dt)
            self.frame(dt)
        elapsed = time.perf_counter() - t0
        if capture:
            self.screenshot(capture)
        return {"frames": frames, "ms_per_frame": 1000 * elapsed / frames,
                "grid": (self.renderer.cols, self.renderer.rows),
                "font_px": self.renderer.font_px}


def parse_args(argv=None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Winterfall - ASCII winter night simulation")
    p.add_argument("--fullscreen", action="store_true", help="start in fullscreen mode")
    p.add_argument("--size", default=None, help="window size, e.g. 1280x800")
    p.add_argument("--fps", type=int, default=None, help="target frame rate (default 24)")
    p.add_argument("--rows", type=int, default=None, help="approximate character rows on screen")
    p.add_argument("--seed", type=int, default=SEED, help="random seed for the scene layout")
    p.add_argument("--bloom", type=float, default=None,
                   help="soft glow strength around bright characters, 0-2 (default 1.3)")
    p.add_argument("--capture", type=Path, default=None,
                   help="render offscreen for --seconds, save a PNG here and exit")
    p.add_argument("--seconds", type=float, default=4.0, help="simulated time for --capture")
    p.add_argument("--keys", default="", help="comma separated keys to press before --capture, e.g. f,g")
    return p.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    cfg = DisplayConfig()
    if args.size:
        w, h = (int(v) for v in args.size.lower().split("x"))
        cfg.window_size = (w, h)
    if args.fps:
        cfg.target_fps = max(5, args.fps)
    if args.rows:
        cfg.target_rows = max(20, args.rows)
    if args.bloom is not None:
        cfg.bloom = min(2.0, max(0.0, args.bloom))
    cfg.fullscreen = args.fullscreen and args.capture is None

    if args.capture is not None:
        os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    else:
        set_dpi_awareness()
    pygame.init()
    try:
        app = App(cfg, args.seed)
        if args.capture is not None:
            keys = [k.strip() for k in args.keys.split(",") if k.strip()]
            info = app.run_headless(args.seconds, args.capture, keys)
            print(f"captured {args.capture}  {info}")
        else:
            app.run()
    finally:
        pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
