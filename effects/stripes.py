import math
import numpy as np
import colors as rgb
from BaseEffect import TimeEffect


"""
    Diagonal red and green bands scrolling across the tree.

    Time-based, pure: the bands' position is computed from ctx.t.
"""

THETA = 45
STRIPES_AT_ONCE = 1
# how fast the bands move, in band widths per second (frame-based: 0.015 per frame at 50 fps)
BANDS_PER_SECOND = 0.75


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.max_fps = 50
        theta_rad = math.radians(THETA)
        rotation_matrix = np.array([
            [math.cos(theta_rad), 0, math.sin(theta_rad)],
            [0, 1, 0],
            [-math.sin(theta_rad), 0, math.cos(theta_rad)],
        ])
        self.points = np.dot(points, rotation_matrix)
        self.zs = self.points[:, 2]
        # move and scale to between 0 and STRIPES_AT_ONCE
        self.zs -= np.min(self.zs)
        self.zs *= STRIPES_AT_ONCE * 2 / np.max(self.zs)

    def update(self, ctx):
        shift = (BANDS_PER_SECOND * ctx.t) % (STRIPES_AT_ONCE * 2)
        # alternate bands: red where the band number is even, green where it is odd
        even = np.floor(self.zs + shift) % 2 == 0
        self.colors[:] = np.where(even[:, None], rgb.RED, rgb.GREEN)

