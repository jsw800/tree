import numpy as np
from BaseEffect import TimeEffect
from helpers.seeded import new_seed, rng_for

"""
    The tree on fire: flames licking up from the bottom.

    Each light gets a "heat": hottest at the bottom of the tree, cooling towards the
    top, plus a flickering pattern made of sine waves that travel upwards (so tongues of
    flame rise through the tree) and slant in random directions round it. Heat is turned
    into colour along a fire palette: black, deep red, orange, yellow.

    Time-based, pure.
"""

# how far up the tree the flames reach on average (0 = bottom, 1 = top)
FLAME_HEIGHT = 0.55
# how much the flicker moves the heat around (0 = a steady glow)
FLICKER = 0.45
# how fast flames rise, in units of half the tree's width per second
RISE_SPEED = 0.7
NUM_WAVES = 5
# horizontal and vertical wavelengths of the flicker, in units of half the tree's width
WAVELENGTH_MIN = 0.6
WAVELENGTH_MAX = 1.6
# brightness of the hottest flames
MAX_BRIGHTNESS = 0.8

# heat -> colour, interpolated between these stops
PALETTE_HEAT = np.array([0.0, 0.25, 0.55, 0.8, 1.0])
PALETTE_RGB = np.array([
    [0.0, 0.0, 0.0],
    [0.5, 0.0, 0.0],
    [1.0, 0.25, 0.0],
    [1.0, 0.6, 0.05],
    [1.0, 0.9, 0.5],
])


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        rng = rng_for(new_seed(), 0)
        rel = (self.points - self.center) / self.unit
        # waves: a random horizontal direction and a vertical part, moving upwards
        a = rng.uniform(0, 2 * np.pi, NUM_WAVES)
        kh = 2 * np.pi / rng.uniform(WAVELENGTH_MIN, WAVELENGTH_MAX, NUM_WAVES)
        self.kz = 2 * np.pi / rng.uniform(WAVELENGTH_MIN, WAVELENGTH_MAX, NUM_WAVES)
        self.wave_phase = (np.outer(rel[:, 0], kh * np.cos(a)) + np.outer(rel[:, 1], kh * np.sin(a))
                           - np.outer(rel[:, 2], self.kz) + rng.uniform(0, 2 * np.pi, NUM_WAVES))
        # each wave rises at a slightly different speed, so the pattern never repeats exactly
        self.wave_speed = self.kz * RISE_SPEED * rng.uniform(0.7, 1.3, NUM_WAVES)
        # base heat: 1 at the bottom, 0 at FLAME_HEIGHT x 1.6, fading smoothly
        self.base = np.clip(1 - self.rel_height / (FLAME_HEIGHT * 1.6), 0, 1) ** 1.2

    def update(self, ctx):
        flicker = np.sin(self.wave_phase + self.wave_speed * ctx.t).mean(axis=1)
        # waves average out, so scale back up to roughly [-1, 1]
        flicker *= np.sqrt(NUM_WAVES / 2) * 0.8
        # flicker matters most in the middle of the flames, not where it's already
        # white-hot or where the fire has died out
        heat = np.clip(self.base + FLICKER * flicker * np.sqrt(self.base), 0, 1)
        self.colors = MAX_BRIGHTNESS * np.column_stack(
            [np.interp(heat, PALETTE_HEAT, PALETTE_RGB[:, c]) for c in range(3)])
