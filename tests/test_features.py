"""Tests for shooting stars, melting snow, crackle, presets and saved settings."""

import argparse
import json

import numpy as np
import pytest

from config import Settings
from engine import prefs
from engine.layout import Layout
from engine.world import World
from main import parse_size
from simulation.fire import Campfire
from simulation.meteors import Meteors
from simulation.snowfall import Snowfall


def test_meteors_appear_move_and_expire():
    layout = Layout.from_grid(160, 60, 0.5)
    m = Meteors(layout, np.random.default_rng(1), rate_per_min=6000)   # force spawns
    m.update(0.05)
    assert m.pool.count >= 1
    x0 = m.pool["x"][m.pool.alive].copy()
    m.rate = 0.0
    m.update(0.05)
    still = m.pool.alive
    if still.any():
        assert not np.allclose(m.pool["x"][still], x0[: still.sum()])
    for _ in range(100):
        m.update(0.05)
    assert m.pool.count == 0
    assert m.pool.count <= m.pool.capacity


def test_snow_melts_in_the_flame_and_turns_to_steam():
    layout = Layout.from_grid(120, 60, 0.5)
    rng = np.random.default_rng(2)
    fire = Campfire(layout, rng)
    fire.prewarm(1.7, 0.0, seconds=1.0)
    snow = Snowfall(layout, rng)
    # drop near flakes straight into the hottest part of the flame
    hy, hx = np.unravel_index(np.argmax(fire.display), fire.display.shape)
    idx = snow.pool.spawn(5, x=fire.x0 + hx + 0.5, y=fire.y0 + hy + 0.5, z=0.9,
                          vy=5, freq=1, phase=0, amp=0, land=999, char=42)
    assert idx.size == 5
    xs, ys = snow.melt(fire.display, fire.y0, fire.x0)
    assert xs.size == 5 and snow.pool.count == 0
    before = fire.smoke.count
    fire.add_steam(xs, ys)
    assert fire.smoke.count == before + 5
    assert (fire.smoke["steam"][fire.smoke.alive] > 0.5).sum() >= 5


def test_far_snow_does_not_melt():
    layout = Layout.from_grid(120, 60, 0.5)
    rng = np.random.default_rng(3)
    fire = Campfire(layout, rng)
    fire.prewarm(1.7, 0.0, seconds=1.0)
    snow = Snowfall(layout, rng)
    hy, hx = np.unravel_index(np.argmax(fire.display), fire.display.shape)
    snow.pool.spawn(3, x=fire.x0 + hx + 0.5, y=fire.y0 + hy + 0.5, z=0.1,
                    vy=1, freq=1, phase=0, amp=0, land=999, char=46)
    xs, _ = snow.melt(fire.display, fire.y0, fire.x0)
    assert xs.size == 0 and snow.pool.count == 3


def test_fire_crackles_with_spark_bursts():
    layout = Layout.from_grid(120, 60, 0.5)
    fire = Campfire(layout, np.random.default_rng(4))
    peak = 0
    for i in range(24 * 30):
        fire.update(1 / 24, i / 24, 1.7, 0.0)
        peak = max(peak, fire.crackle)
    assert peak > 0.5, "at least one crackle in 30 seconds"
    assert fire.sparks.count <= fire.sparks.capacity


def test_world_runs_long_with_all_features():
    world = World(140, 55, seed=9)
    world.meteors.rate = 1.0                 # one per second on average
    for _ in range(24 * 20):
        world.update(1 / 24)
        c = world.compose()
    assert np.isfinite(c.colors).all()
    assert world.fire.smoke.count <= world.fire.smoke.capacity


@pytest.mark.parametrize("text,expected", [
    ("1080p", (1920, 1080)), ("FHD", (1920, 1080)), ("2k", (2560, 1440)),
    ("1440p", (2560, 1440)), ("4K", (3840, 2160)), ("2160p", (3840, 2160)),
    ("1280x800", (1280, 800)),
])
def test_size_presets(text, expected):
    assert parse_size(text) == expected


@pytest.mark.parametrize("bad", ["huge", "12x10", "1920*1080", "x"])
def test_bad_sizes_are_rejected(bad):
    with pytest.raises(argparse.ArgumentTypeError):
        parse_size(bad)


def test_settings_round_trip(tmp_path):
    path = tmp_path / "settings.json"
    s = Settings(speed=2.5, wind=-3.2, snow=3.0, fire=2.2, flies=0.4,
                 snow_on=False, moon_on=False, paused=True, show_help=True)
    assert prefs.save(s, path)
    loaded = Settings()
    assert prefs.load(loaded, path)
    for name in prefs.STORED:
        assert getattr(loaded, name) == getattr(s, name)
    assert loaded.paused is False and loaded.show_help is False   # never restored


def test_damaged_settings_file_is_ignored(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{not json", encoding="utf-8")
    s = Settings()
    assert prefs.load(s, path) is False
    assert s == Settings()
    path.write_text(json.dumps({"speed": 999, "wind": "strong", "snow_on": 1, "fire": -5}),
                    encoding="utf-8")
    assert prefs.load(s, path)
    assert s.speed == 4.0                    # clamped to the allowed range
    assert s.wind == Settings().wind         # wrong type ignored
    assert s.snow_on is True                 # 1 is not a bool -> ignored
    assert s.fire == 0.4                     # clamped


def test_missing_settings_file(tmp_path):
    s = Settings()
    assert prefs.load(s, tmp_path / "nope.json") is False
    assert s == Settings()
