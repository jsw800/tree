import numpy as np
import random
from BaseEffect import BaseEffect, ColorMode

# how fast a ripple grows, in units of half the tree's width per frame
MIN_VELOCITY = 0.03
MAX_VELOCITY = 0.05


"""
    [x, y, z, r, r_velocity, hue]
"""


class Effect(BaseEffect):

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

    def update(self):
        self.sphere[3] += self.sphere[4]
        if self.sphere[3] > self.max_r or self.sphere[4] == 0:
            self.sphere = self._gen_random_sphere()
        dists = np.linalg.norm(self.points - self.sphere[:3], axis=1)
        self.colors[dists < self.sphere[3], 0] = self.sphere[5]
