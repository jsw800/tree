import numpy as np
from BaseEffect import TimeEffect, ColorMode
from helpers.noise import NoiseTable, bounce

"""
    One hue at a time cycling round the colour wheel, with 3D noise varying how
    saturated each light is.

    Time-based, pure: the hue and the noise time are computed from ctx.t.
"""

# noise time units per second. The frame-based version moved 0.05 per frame, but only
# managed a handful of frames a second on the pi, so this is about a fifth of the 60 fps
# equivalent (3.0), closer to how it actually looked.
SPEED = 0.6
NOISE_TIME_LIMIT = 100
# trips round the colour wheel per second (frame-based: 0.01 per frame; slowed like SPEED)
HUE_PER_SECOND = 0.12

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
        # precomputed (and cached) for every noise time the bounce can reach
        self.noise = NoiseTable(self.points * SCALE / self.unit, NOISE_TIME_LIMIT)

    def update(self, ctx):
        offset = bounce(SPEED * ctx.t, NOISE_TIME_LIMIT)
        self.colors[:, 1] = np.clip((self.noise(offset) + 1) / DIV, 0, 1)
        self.colors[:, 0] = (HUE_PER_SECOND * ctx.t) % 1
