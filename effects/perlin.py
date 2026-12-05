from BaseEffect import TimeEffect, ColorMode
from helpers.noise import NoiseOverTime, bounce

"""
    Hues from 3D noise drifting through the tree.

    Time-based, pure: the noise time is computed from ctx.t, bouncing between -100 and
    100 so it stays in a range the noise handles well.
"""

# noise time units per second (frame-based: 0.05 per frame at 60 fps)
SPEED = 3.0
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
        self.noise = NoiseOverTime(self.points * SCALE / self.unit)

    def update(self, ctx):
        offset = bounce(SPEED * ctx.t, NOISE_TIME_LIMIT)
        self.colors[:, 0] = ((self.noise(offset) + 1) / 2 + offset / 10) % 1
