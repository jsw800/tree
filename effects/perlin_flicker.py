from BaseEffect import TimeEffect, ColorMode
from helpers.noise import NoiseOverTime, bounce
from helpers.seeded import FlickeringLights, new_seed

"""
    perlin, with a few lights flickering pink.

    Time-based, pure: the noise time and which lights flicker are computed from ctx.t
    (the flickering lights are random, but seeded per flicker).
"""

NUM_FLICKERING = 7
FLICKER_COLOR = (1.0, 0.0, 0.7)
# seconds between moving one of the flickering lights (frame-based: every frame at 60 fps)
FLICKER_PERIOD = 1 / 60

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
        self.flicker = FlickeringLights(len(self.points), NUM_FLICKERING, FLICKER_PERIOD, new_seed())

    def update(self, ctx):
        offset = bounce(SPEED * ctx.t, NOISE_TIME_LIMIT)
        self.colors[:, 0] = ((self.noise(offset) + 1) / 2 + offset / 10) % 1
        self.colors[:, 1] = 0.9
        self.colors[:, 2] = 0.4
        self.colors[self.flicker.lights_at(ctx.t)] = FLICKER_COLOR
