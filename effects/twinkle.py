import numpy as np
from BaseEffect import TimeEffect
from helpers.seeded import new_seed, rng_for

"""
    Old-fashioned twinkling Christmas lights.

    Every light glows softly in its own colour and now and then twinkles up to full
    brightness and back, each at its own pace, so a few lights are always twinkling
    somewhere on the tree. With MULTICOLOR off, all lights are warm white.

    Time-based, pure: each light's twinkle is a sharpened sine wave with its own random
    period and starting point.
"""

MULTICOLOR = True
# the classic bulb colours (red, green, blue, orange, warm yellow)
BULB_COLORS = np.array([
    [1.0, 0.0, 0.0],
    [0.0, 0.8, 0.0],
    [0.0, 0.15, 1.0],
    [1.0, 0.35, 0.0],
    [1.0, 0.7, 0.15],
])
WARM_WHITE = np.array([1.0, 0.7, 0.35])
# brightness between twinkles, and at the peak of one
LOW = 0.15
HIGH = 0.8
# each light twinkles once every PERIOD_MIN to PERIOD_MAX seconds
PERIOD_MIN = 3.0
PERIOD_MAX = 8.0
# higher = shorter, sharper twinkles (the light spends more time at LOW)
SHARPNESS = 6


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        rng = rng_for(new_seed(), 0)
        n = len(self.points)
        if MULTICOLOR:
            self.bulbs = BULB_COLORS[rng.randint(len(BULB_COLORS), size=n)]
        else:
            self.bulbs = np.tile(WARM_WHITE, (n, 1))
        self.freq = 2 * np.pi / rng.uniform(PERIOD_MIN, PERIOD_MAX, size=n)
        self.phase = rng.uniform(0, 2 * np.pi, size=n)

    def update(self, ctx):
        # 0 most of the time, rising smoothly to 1 at each twinkle
        twinkle = (0.5 + 0.5 * np.sin(self.freq * ctx.t + self.phase)) ** SHARPNESS
        brightness = LOW + (HIGH - LOW) * twinkle
        self.colors = brightness[:, None] * self.bulbs
