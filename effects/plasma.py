import numpy as np
from BaseEffect import TimeEffect, ColorMode
from helpers.seeded import new_seed, rng_for

"""
    Plasma: smooth, slowly swirling bands of colour through the whole tree.

    The classic demoscene plasma in 3D: a few sine waves travelling through the tree in
    different directions, plus one rippling out from a point that wanders around inside
    it, are added together, and the sum picks each light's hue. The whole palette also
    drifts slowly round the colour wheel.

    Time-based, pure. Directions, wavelengths and speeds are random per run.
"""

NUM_WAVES = 3
# wavelengths, in units of half the tree's width
WAVELENGTH_MIN = 1.5
WAVELENGTH_MAX = 3.0
# how fast the waves move: radians of phase per second
SPEED_MIN = 0.4
SPEED_MAX = 0.9
# how much of the colour wheel the pattern spans at any moment (0.5 = half of it)
HUE_RANGE = 0.5
# the whole palette turns this many times round the colour wheel per second
HUE_DRIFT = 0.01
SATURATION = 0.9
BRIGHTNESS = 0.5


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        rng = rng_for(new_seed(), 0)
        # random directions in 3D, scaled to the wavenumber (radians per unit)
        dirs = rng.normal(size=(NUM_WAVES, 3))
        dirs /= np.linalg.norm(dirs, axis=1, keepdims=True)
        k = 2 * np.pi / rng.uniform(WAVELENGTH_MIN, WAVELENGTH_MAX, size=NUM_WAVES)
        rel = (self.points - self.center) / self.unit
        # each wave's phase at each light is fixed; only the time term changes
        self.wave_phase = rel @ (dirs * k[:, None]).T + rng.uniform(0, 2 * np.pi, NUM_WAVES)
        self.wave_speed = rng.uniform(SPEED_MIN, SPEED_MAX, NUM_WAVES) * rng.choice([-1, 1], NUM_WAVES)
        self.rel = rel
        self.ripple_k = 2 * np.pi / rng.uniform(WAVELENGTH_MIN, WAVELENGTH_MAX)
        self.ripple_speed = rng.uniform(SPEED_MIN, SPEED_MAX)
        # the ripple's centre wanders on slow sines (periods 30-60 s), within the tree
        self.wander_freq = rng.uniform(1 / 60, 1 / 30, 3) * 2 * np.pi
        self.wander_phase = rng.uniform(0, 2 * np.pi, 3)
        self.wander_reach = np.array([0.5, 0.5, 0.5 * (self.hi[2] - self.lo[2]) / 2 / self.unit])
        self.base_hue = rng.uniform()

    def update(self, ctx):
        t = ctx.t
        v = np.sin(self.wave_phase + self.wave_speed * t).sum(axis=1)
        middle = self.wander_reach * np.sin(self.wander_freq * t + self.wander_phase)
        d = np.linalg.norm(self.rel - middle, axis=1)
        v += np.sin(self.ripple_k * d - self.ripple_speed * t)
        v /= NUM_WAVES + 1   # now in [-1, 1]
        self.colors[:, 0] = (self.base_hue + HUE_DRIFT * t + HUE_RANGE / 2 * v) % 1
        self.colors[:, 1] = SATURATION
        self.colors[:, 2] = BRIGHTNESS
