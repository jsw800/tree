import numpy as np
from BaseEffect import TimeEffect, ColorMode
from helpers.seeded import FlickeringLights, new_seed

"""
    A rainbow running along the string, with a few lights flickering pink.

    Time-based, pure: both the rainbow's position and which lights flicker are computed
    from ctx.t (the flickering lights are random, but seeded per flicker).
"""

NUM_FLICKERING = 7
FLICKER_COLOR = (1.0, 0.0, 0.7)
# how fast the rainbow runs along the string, in lights per second
# (frame-based: 3 lights per frame at 20 fps, now smooth one-light steps at 60 fps)
LIGHTS_PER_SECOND = 60
# seconds between moving one of the flickering lights (frame-based: every 3rd frame at 20 fps)
FLICKER_PERIOD = 0.15

class Effect(TimeEffect):
    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        self.max_fps = 60
        self.base_colors = np.zeros((points.shape[0], 3), dtype=np.float64)
        self.base_colors[:, 1] = 0.9
        self.base_colors[:, 2] = 0.5
        hues = np.linspace(0, 1, len(points))
        # np.random.shuffle(hues)
        self.base_colors[:, 0] = hues
        self.flicker = FlickeringLights(len(self.points), NUM_FLICKERING, FLICKER_PERIOD, new_seed())

    def update(self, ctx):
        shift = int(LIGHTS_PER_SECOND * ctx.t) % len(self.points)
        self.colors[:, :] = np.roll(self.base_colors, shift, axis=0)
        self.colors[self.flicker.lights_at(ctx.t)] = FLICKER_COLOR
