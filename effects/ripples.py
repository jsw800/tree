import numpy as np
import random
from BaseEffect import TimeEffect, ColorMode

"""
    A sphere grows from a random point until it covers the tree, repainting every light
    it reaches in a new hue; then another starts.

    Time-based, stepped: the sphere's radius is state, grown by speed x ctx.dt each frame.

    self.sphere = [x, y, z, r, r_velocity, hue]
"""

# how fast a ripple grows, in units of half the tree's width per second
# (frame-based: 0.03-0.05 per frame at 60 fps)
MIN_VELOCITY = 1.8
MAX_VELOCITY = 3.0


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        # big enough to cover the whole tree from any starting point
        self.max_r = np.linalg.norm(self.hi - self.lo)
        self.sphere = self._gen_random_sphere()
        self.colors = np.zeros((self.points.shape[0], 3))
        self.colors[:, 1] = 0.9
        self.colors[:, 2] = 0.4

    def _gen_random_sphere(self):
        return np.array([
                random.uniform(self.lo[0], self.hi[0]),
                random.uniform(self.lo[1], self.hi[1]),
                random.uniform(self.lo[2], self.hi[2]),
                0,
                random.uniform(MIN_VELOCITY, MAX_VELOCITY) * self.unit,
                random.uniform(0, 1),
        ], dtype=np.float64)

    def update(self, ctx):
        self.sphere[3] += self.sphere[4] * ctx.dt
        if self.sphere[3] > self.max_r or self.sphere[4] == 0:
            self.sphere = self._gen_random_sphere()
        dists = np.linalg.norm(self.points - self.sphere[:3], axis=1)
        self.colors[dists < self.sphere[3], 0] = self.sphere[5]
