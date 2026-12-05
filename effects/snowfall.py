import numpy as np
import random
from BaseEffect import TimeEffect, ColorMode


"""
    Glowing balls of snow drift down through the tree.

    Time-based, and stepped: the flakes' positions are state, moved by velocity x ctx.dt
    each frame, so they fall at the same speed whatever the frame rate.
"""

# Sizes are in units of half the tree's width (self.unit) and speeds in units per
# second, so the effect looks the same on any coordinates file. (The frame-based version
# used the same numbers per frame at 60 fps: 0.002 sideways, 0.03-0.08 down.)
VELOCITY_MIN = -0.12
VELOCITY_MAX = 0.12

VELOCITY_Z_MIN = -1.8
VELOCITY_Z_MAX = -4.8

RADIUS_MIN = 0.35
RADIUS_MAX = 0.5

NUM_SPHERES = 10

"""
self.spheres = [
    [x, y, z, r, x_vel, y_vel, z_vel],
    ...
]
"""


class Effect(TimeEffect):
    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        self.spheres = np.zeros((NUM_SPHERES, 7), dtype=np.float64)
        for i in range(NUM_SPHERES):
            self.spheres[i] = self._gen_random_sphere()

    def _gen_random_sphere(self):
        u = self.unit
        r = random.uniform(RADIUS_MIN, RADIUS_MAX) * u
        return np.array([
            self.center[0] + random.uniform(-1, 1) * u,
            self.center[1] + random.uniform(-1, 1) * u,
            # start just above the top of the tree
            self.hi[2] + r,
            r,
            random.uniform(VELOCITY_MIN, VELOCITY_MAX) * u,
            random.uniform(VELOCITY_MIN, VELOCITY_MAX) * u,
            random.uniform(VELOCITY_Z_MIN, VELOCITY_Z_MAX) * u,
        ], dtype=np.float64)

    def update(self, ctx):
        # update spheres
        self.spheres[:, :3] += self.spheres[:, 4:7] * ctx.dt

        # recycle once completely below the lowest light
        for i, sphere in enumerate(self.spheres):
            if sphere[2] + sphere[3] < self.lo[2]:
                self.spheres[i] = self._gen_random_sphere()

        # render out the colors: each sphere lights the points inside it, brightest at
        # its center. All spheres x all points at once.
        dists = np.linalg.norm(self.points[None, :, :] - self.spheres[:, None, :3], axis=2)
        radii = self.spheres[:, 3:4]
        glow = np.clip((radii - dists) / radii, 0, None).sum(axis=0)
        self.colors[:, :] = 0.0
        self.colors[:, 2] = np.clip(glow, 0, 0.4)
