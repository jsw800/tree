from BaseEffect import TimeEffect, ColorMode
from helpers.noise import NoiseTable, bounce

"""
    Hues from 3D noise drifting through the tree.

    Time-based, pure: the noise time is computed from ctx.t, bouncing between -100 and
    100 so it stays in a range the noise handles well.
"""

# noise time units per second. The frame-based version moved 0.05 per frame, but only
# managed a handful of frames a second on the pi, so this is about a fifth of the 60 fps
# equivalent (3.0), closer to how it actually looked.
SPEED = 0.6
NOISE_TIME_LIMIT = 100

# how noisy the effect is (how much we scale the points before passing them to the noise
# function), relative to the tree's width
SCALE = 1.0

class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        self.colors[:, 1] = 0.9
        self.colors[:, 2] = 0.4
        # precomputed (and cached) for every noise time the bounce can reach
        self.noise = NoiseTable(self.points * SCALE / self.unit, NOISE_TIME_LIMIT)

    def update(self, ctx):
        offset = bounce(SPEED * ctx.t, NOISE_TIME_LIMIT)
        self.colors[:, 0] = ((self.noise(offset) + 1) / 2 + offset / 10) % 1
