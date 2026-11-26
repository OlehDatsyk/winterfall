import numpy as np

from engine.canvas import EMPTY, Canvas
from engine.layout import Layout
from simulation.fire import Campfire


def make_fire(seed=1, w=120, h=60):
    layout = Layout.from_grid(w, h, 0.5)
    return layout, Campfire(layout, np.random.default_rng(seed))


def test_heat_is_bounded_and_non_negative():
    _, fire = make_fire()
    for _ in range(300):
        fire.step(2.5, 3.0)
    assert fire.heat.min() >= 0.0
    assert fire.heat.max() <= 1.6 + 1e-6
    assert np.isfinite(fire.display).all()


def test_flame_rises_from_the_base():
    _, fire = make_fire()
    fire.prewarm(1.7, 0.0, seconds=2.0)
    rows_hot = (fire.display > 0.07).any(axis=1)
    assert rows_hot[-1], "bottom row must burn"
    # a lively flame occupies a good part of its buffer
    assert rows_hot.sum() >= fire.Fh // 2


def test_flame_shape_changes_over_time():
    _, fire = make_fire()
    fire.prewarm(1.7, 0.0, seconds=1.0)
    a = fire.display.copy()
    for _ in range(10):
        fire.step(1.7, 0.0)
        fire.t += 1 / 22
    assert not np.allclose(a, fire.display), "fire must animate"


def test_fire_dies_when_switched_off():
    _, fire = make_fire()
    fire.prewarm(1.7, 0.0, seconds=1.0)
    for _ in range(200):
        fire.step(0.0, 0.0)
    assert fire.heat.max() < 0.01


def test_same_seed_gives_identical_fire():
    _, a = make_fire(seed=42)
    _, b = make_fire(seed=42)
    a.prewarm(1.7, 1.0, seconds=1.0)
    b.prewarm(1.7, 1.0, seconds=1.0)
    assert np.array_equal(a.heat, b.heat)


def test_wind_leans_the_flame():
    def centroid(wind):
        _, fire = make_fire(seed=3)
        acc = np.zeros(fire.Fw)
        for _ in range(400):
            fire.step(1.7, wind)
            fire.t += 1 / 22
            acc += fire.heat[: fire.Fh // 2].sum(axis=0)
        return (acc * np.arange(fire.Fw)).sum() / acc.sum()

    assert centroid(4.0) > centroid(-4.0)


def test_particle_pools_never_overflow():
    layout, fire = make_fire()
    for i in range(2000):
        fire.update(1 / 24, i / 24, 3.0, 2.0)
    assert fire.sparks.count <= fire.sparks.capacity
    assert fire.smoke.count <= fire.smoke.capacity


def test_draw_writes_emissive_flame_cells():
    layout, fire = make_fire()
    fire.prewarm(1.7, 0.0, seconds=1.0)
    c = Canvas(layout.w, layout.h)
    fire.draw_flame(c)
    fire.draw_logs(c, 1.7)
    lit = c.emissive & (c.chars != EMPTY)
    assert lit.sum() > 20
    ys, xs = np.nonzero(lit)
    assert abs(xs.mean() - layout.fire_x) < 3, "flame is centred"
    assert ys.mean() > layout.h * 0.6, "flame sits in the lower part of the scene"
