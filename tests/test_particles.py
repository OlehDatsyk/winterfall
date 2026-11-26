import numpy as np

from engine.layout import Layout
from engine.particles import ParticlePool
from simulation.snowfall import Snowfall


def test_pool_spawn_and_kill():
    p = ParticlePool(10, ("x", "y"))
    idx = p.spawn(4, x=np.arange(4), y=1.0)
    assert p.count == 4
    assert np.array_equal(p["x"][idx], np.arange(4, dtype=np.float32))
    p.kill(p["x"] < 2)
    assert p.count == 2


def test_pool_respects_capacity():
    p = ParticlePool(5, ("x",))
    got = p.spawn(50, x=np.zeros(50))
    assert got.size == 5 and p.count == 5
    assert p.spawn(1, x=0.0).size == 0


def make_snow(w=100, h=50, seed=0):
    layout = Layout.from_grid(w, h, 0.5)
    return layout, Snowfall(layout, np.random.default_rng(seed))


def test_snow_reaches_target_density_and_stays_bounded():
    layout, snow = make_snow()
    snow.prewarm(1.6)
    target = snow.target_count(1.6, 1.0)
    for i in range(24 * 30):          # 30 simulated seconds
        snow.update(1 / 24, i / 24, 2.4, 1.6, 1.0)
        assert snow.pool.count <= snow.pool.capacity
    assert abs(snow.pool.count - target) <= max(5, target * 0.1)


def test_snow_particles_stay_on_screen_horizontally():
    layout, snow = make_snow()
    snow.prewarm(2.0)
    for i in range(240):
        snow.update(1 / 24, i / 24, 6.0, 2.0, 1.0)
    x = snow.pool["x"][snow.pool.alive]
    assert (x >= 0).all() and (x < layout.w).all()


def test_snow_falls_downwards():
    layout, snow = make_snow()
    snow.prewarm(1.0)
    alive = snow.pool.alive.copy()
    y0 = snow.pool["y"].copy()
    snow.update(0.1, 0.0, 0.0, 0.0, 1.0)      # density 0: no respawns this step
    still = alive & snow.pool.alive
    assert (snow.pool["y"][still] > y0[still]).all()


def test_disabling_snow_empties_the_sky():
    layout, snow = make_snow()
    snow.prewarm(1.6)
    for i in range(24 * 40):
        snow.update(1 / 24, i / 24, 2.4, 1.6, 0.0)
    assert snow.pool.count == 0


def test_wind_pushes_snow():
    def mean_dx(wind):
        layout, snow = make_snow(seed=5)
        snow.prewarm(1.0)
        x0 = snow.pool["x"].copy()
        snow.update(0.05, 0.0, wind, 1.0, 1.0)
        a = snow.pool.alive
        d = snow.pool["x"][a] - x0[a]
        d = (d + layout.w / 2) % layout.w - layout.w / 2   # undo wrapping
        return d.mean()

    assert mean_dx(5.0) > 0 > mean_dx(-5.0)
