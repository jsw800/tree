import numpy as np
from BaseEffect import TimeEffect, ColorMode
from helpers.noise import NoiseOverTime, bounce

"""
    One hue at a time cycling round the colour wheel, with 3D noise varying how
    saturated each light is.

    Time-based, pure: the hue and the noise time are computed from ctx.t.
"""

# noise time units per second (frame-based: 0.05 per frame at 60 fps)
SPEED = 3.0
NOISE_TIME_LIMIT = 100
# trips round the colour wheel per second (frame-based: 0.01 per frame at 60 fps)
HUE_PER_SECOND = 0.6

# how noisy the effect is (how much we scale the points before passing them to the noise
# function), relative to the tree's width
SCALE = 0.8
DIV = 1

class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        # self.colors[:, 1] = 0.9
        self.colors[:, 2] = 0.4
        self.noise = NoiseOverTime(self.points * SCALE / self.unit)

    def update(self, ctx):
        offset = bounce(SPEED * ctx.t, NOISE_TIME_LIMIT)
        self.colors[:, 1] = np.clip((self.noise(offset) + 1) / DIV, 0, 1)
        self.colors[:, 0] = (HUE_PER_SECOND * ctx.t) % 1
