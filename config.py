"""Central configuration for Winterfall.

Everything that shapes the look of the scene lives here so that the visual
appearance can be tuned without touching the simulation code.

Colours are (R, G, B) tuples in the 0-255 range.
"""

from __future__ import annotations

from dataclasses import dataclass, fields


# ---------------------------------------------------------------------------
# Runtime-adjustable simulation settings (shown in the status bar)
# ---------------------------------------------------------------------------

@dataclass
class Settings:
    """Values the user can change at runtime with the keyboard."""

    speed: float = 1.0      # global animation speed multiplier
    wind: float = 2.4       # wind strength; sign gives direction (+ = blowing right)
    snow: float = 1.6       # snowfall density
    fire: float = 1.7       # fire intensity
    flies: float = 2.4      # firefly density
    snow_on: bool = True
    fire_on: bool = True
    glow_on: bool = True
    moon_on: bool = True
    paused: bool = False
    show_help: bool = False

    def reset(self) -> None:
        """Restore every field to its default value."""
        defaults = Settings()
        for f in fields(self):
            setattr(self, f.name, getattr(defaults, f.name))


# Limits and step sizes for the keyboard controls.
LIMITS = {
    "speed": (0.25, 4.0, 0.25),
    "wind": (-6.0, 6.0, 0.4),
    "snow": (0.2, 4.0, 0.2),
    "fire": (0.4, 3.0, 0.1),
    "flies": (0.0, 6.0, 0.4),
}


# ---------------------------------------------------------------------------
# Display
# ---------------------------------------------------------------------------

@dataclass
class DisplayConfig:
    window_size: tuple[int, int] = (1200, 900)
    fullscreen: bool = False
    target_fps: int = 24
    # Approximate number of character rows (incl. status bar) on screen.
    # The font size is chosen so the grid lands close to this value, which keeps
    # the composition identical on every monitor.
    target_rows: int = 66
    min_font_px: int = 7
    max_font_px: int = 40
    # Monospaced system fonts in order of preference.  A TTF placed in
    # assets/fonts/ always takes precedence (see assets/fonts/README.md).
    font_names: tuple[str, ...] = (
        "consolas", "menlo", "sfmono", "dejavusansmono", "liberationmono",
        "cascadiamono", "ubuntumono", "couriernew", "courier", "monospace",
    )
    background: tuple[int, int, int] = (5, 6, 8)
    # Soft screen-space glow around bright characters (0 = off, 1 = normal,
    # up to 2 = strong). Imitates the luminous look of the reference display.
    bloom: float = 1.3
    title: str = "Winterfall"


SEED = 2026


# ---------------------------------------------------------------------------
# Scene composition (fractions of the scene grid)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Composition:
    ground_y: float = 0.74          # first row of the snowy clearing
    fire_x: float = 0.50            # horizontal centre of the campfire
    fire_height: float = 0.29       # height of the fire simulation buffer
    flame_ratio: float = 0.28       # flame width / height (in pixels)
    moon_x: float = 0.84
    moon_y: float = 0.13
    moon_radius: float = 0.045      # in rows
    fog_center: float = 0.64        # fog band centre (fraction of height)
    fog_width: float = 0.14


COMPOSITION = Composition()


# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Palette:
    star_cold: tuple[int, int, int] = (205, 215, 255)
    star_warm: tuple[int, int, int] = (255, 240, 215)
    moon: tuple[int, int, int] = (236, 232, 208)
    snow: tuple[int, int, int] = (210, 220, 240)

    # Forest layers: (needles, edge, snow)
    tree_far: tuple = ((58, 72, 84), (74, 90, 104), (118, 130, 150))
    tree_mid: tuple = ((98, 120, 118), (124, 146, 146), (192, 202, 218))
    tree_near: tuple = ((142, 164, 156), (172, 192, 186), (232, 238, 248))
    trunk: tuple[int, int, int] = (96, 80, 66)

    ground_far: tuple[int, int, int] = (78, 86, 102)
    ground_near: tuple[int, int, int] = (146, 152, 166)
    wood: tuple[int, int, int] = (112, 74, 46)
    wood_end: tuple[int, int, int] = (138, 100, 66)
    wood_grey: tuple[int, int, int] = (92, 86, 80)
    log_snow: tuple[int, int, int] = (176, 182, 196)

    # Fire colour ramp: (heat, colour) stops, from embers to white-hot core.
    fire_ramp: tuple = (
        (0.00, (90, 14, 4)),
        (0.12, (172, 34, 8)),
        (0.25, (232, 72, 14)),
        (0.40, (255, 120, 22)),
        (0.58, (255, 170, 34)),
        (0.76, (255, 212, 60)),
        (0.95, (255, 238, 136)),
        (1.15, (255, 255, 230)),
    )
    ember: tuple[int, int, int] = (255, 96, 24)
    smoke: tuple[int, int, int] = (118, 112, 106)
    steam: tuple[int, int, int] = (200, 204, 212)
    firefly: tuple[int, int, int] = (226, 220, 84)

    glow: tuple[int, int, int] = (255, 140, 52)
    glow_haze: tuple[int, int, int] = (70, 30, 9)
    moon_haze: tuple[int, int, int] = (14, 16, 24)
    fog: tuple[int, int, int] = (56, 70, 82)
    fog_haze: tuple[int, int, int] = (14, 18, 22)

    ui_text: tuple[int, int, int] = (150, 150, 152)
    ui_title: tuple[int, int, int] = (196, 196, 198)
    ui_dim: tuple[int, int, int] = (78, 80, 84)
    ui_panel: tuple[int, int, int] = (8, 9, 12)


PALETTE = Palette()


# ---------------------------------------------------------------------------
# Densities and physics
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Physics:
    star_density: float = 0.16      # stars per sky cell
    snow_per_cell: float = 0.028     # flakes per cell per unit of "snow"
    flies_per_cell: float = 1 / 1200  # fireflies per cell per unit of "flies"
    fire_step_hz: float = 22.0       # heat-propagation steps per second
    spark_rate: float = 9.0          # sparks per second at fire 1.0
    smoke_rate: float = 5.0          # smoke puffs per second at fire 1.0
    crackle_rate: float = 0.22       # spark bursts per second at fire 1.0
    meteors_per_minute: float = 2.5  # average shooting stars per minute
    max_sparks: int = 220
    max_smoke: int = 160


PHYSICS = Physics()
