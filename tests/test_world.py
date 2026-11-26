import numpy as np
import pytest

from config import Settings
from engine.animation import FixedStep, Smoothed, noise1
from engine.canvas import EMPTY
from engine.world import World
from ui.help_screen import help_box
from ui.status_bar import status_text


@pytest.mark.parametrize("w,h", [(60, 30), (102, 65), (200, 68), (320, 90)])
def test_world_builds_and_composes_for_many_grid_sizes(w, h):
    world = World(w, h, seed=7)
    for _ in range(12):
        world.update(1 / 24)
    c = world.compose()
    assert c.chars.shape == (h, w)
    assert c.colors.shape == (h, w, 3)
    assert np.isfinite(c.colors).all()
    assert c.colors.min() >= 0 and c.colors.max() <= 255


def test_scene_contains_every_major_element():
    world = World(160, 60, seed=1)
    assert world.stars.count > 200, "hundreds of stars"
    assert len(world.trees) > 20
    assert world.snow.pool.count > 100, "hundreds of flakes"
    c = world.compose()
    upper = c.chars[: world.layout.ground_y]
    assert (upper != EMPTY).mean() > 0.3        # forest + sky are well populated
    assert c.emissive[world.layout.h // 2:, 60:100].any()   # fire is lit


def test_same_seed_same_scene():
    a, b = World(100, 50, seed=3), World(100, 50, seed=3)
    for _ in range(10):
        a.update(1 / 24)
        b.update(1 / 24)
    assert np.array_equal(a.compose().chars, b.compose().chars)


def test_different_seed_different_forest():
    a, b = World(100, 50, seed=3), World(100, 50, seed=4)
    assert not np.array_equal(a.static.chars, b.static.chars)


def test_pause_freezes_time():
    s = Settings()
    world = World(80, 40, s)
    world.update(0.1)
    t = world.time
    s.paused = True
    world.update(0.5)
    assert world.time == t


def test_speed_scales_time():
    s = Settings(speed=2.0)
    world = World(80, 40, s)
    world.update(0.1)
    assert world.time == pytest.approx(0.2)


def test_toggles_fade_out_smoothly():
    s = Settings()
    world = World(120, 50, s)
    s.fire_on = s.glow_on = s.moon_on = s.snow_on = False
    world.update(0.05)
    assert 0 < world.fire_level.value < s.fire      # a transition, not a jump
    for _ in range(24 * 30):
        world.update(1 / 24)
    assert world.fire_level.value < 0.01
    assert world.moon_level.value < 0.01
    assert world.snow.pool.count == 0
    c = world.compose()
    assert world.fire.display.max() < 0.07
    # nothing burns any more except twinkling stars and fireflies
    lit = c.emissive & (c.chars != EMPTY)
    assert not lit[world.layout.fire_base - 3:, world.layout.fire_x - 2:world.layout.fire_x + 3].any()


def test_status_bar_reflects_settings():
    s = Settings()
    text = status_text(s, 24.2)
    for part in ("WINTER NIGHT", "speed 1.00x", "wind 2.4", "snow 1.6", "fire 1.7",
                 "flies 2.4", "glow on", "moon on", "24 fps", "(H)elp"):
        assert part in text
    s.snow_on = s.fire_on = s.glow_on = s.moon_on = False
    s.paused = True
    text = status_text(s, 12.7)
    for part in ("snow off", "fire off", "glow off", "moon off", "13 fps", "paused"):
        assert part in text


def test_help_box_is_rectangular():
    lines = help_box(120)
    assert len({len(line) for line in lines}) == 1
    assert any("SPACE" in line for line in lines)


def test_reset_restores_defaults():
    s = Settings(speed=3.0, wind=-4.0, snow_on=False)
    s.reset()
    assert s == Settings()


def test_animation_helpers():
    sm = Smoothed(0.0, rate=5.0)
    for _ in range(100):
        sm.update(0.05, 1.0)
    assert sm.value == pytest.approx(1.0, abs=1e-3)
    fs = FixedStep(20)
    assert fs.advance(0.1) == 2
    assert fs.advance(100.0) == fs.max_steps          # no spiral of death
    n = noise1(np.linspace(0, 50, 500), 3)
    assert n.min() >= 0 and n.max() < 1
    assert noise1(1.5, 3) == pytest.approx(float(noise1(np.array([1.5]), 3)[0]), abs=1e-6)
