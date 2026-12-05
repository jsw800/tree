from abc import ABC, abstractmethod
from enum import Enum
import numpy as np
import matplotlib.colors


class ColorMode(Enum):
    RGB = 0
    HSV = 1


def to_rgb(frame, color_mode):
    """Effect output -> RGB in [0, 1], without touching the effect's own array.

    Out-of-range values would otherwise wrap around when the tree converts them to
    bytes (1.01 -> 1, -0.01 -> 253): hue wraps around the colour wheel, everything
    else is clipped.
    """
    frame = np.array(frame, dtype=np.float64)
    if color_mode == ColorMode.HSV:
        frame[:, 0] %= 1
        frame[:, 1:] = np.clip(frame[:, 1:], 0, 1)
        frame = matplotlib.colors.hsv_to_rgb(frame)
    return np.clip(frame, 0, 1)


class BaseEffect(ABC):

    def __init__(self, points):
        # Own copy: several effects shift or scale their points in place, which used to
        # change the coordinates for every other effect running in rotate. Copying 300
        # points once at startup costs nothing measurable.
        self.points = np.array(points, dtype=np.float64)
        self._measure_tree()
        self.colors = np.zeros((self.points.shape[0], 3))
        self.__started = False
        self.color_mode = ColorMode.RGB
        self.max_fps = 60

    def __iter__(self):
        return self

    def __next__(self):
        if self.__started:
            self.update()
        self.__started = True
        return self.colors

    def _measure_tree(self):
        """Tree geometry, so effects don't have to assume how the coordinates are scaled.

        lo, hi      per-axis min and max of the points
        center      middle of the bounding box
        unit        half the tree's width. Express sizes and speeds as multiples of this and
                    an effect looks the same on any coordinates file (it is about 1 for
                    files normalized to [-1, 1])
        rel_height  per point: 0 at the lowest LED, 1 at the highest
        angle       per point: radians around the trunk, from the +X direction
        radius      per point: distance from the trunk in units (0 at the trunk, ~1 at the
                    widest branches)
        """
        p = self.points
        self.lo = p.min(axis=0)
        self.hi = p.max(axis=0)
        self.center = (self.lo + self.hi) / 2
        extent = self.hi - self.lo
        self.unit = max(extent[0], extent[1]) / 2 or 1.0
        self.rel_height = (p[:, 2] - self.lo[2]) / (extent[2] or 1.0)
        dx = p[:, 0] - self.center[0]
        dy = p[:, 1] - self.center[1]
        self.angle = np.arctan2(dy, dx)
        self.radius = np.hypot(dx, dy) / self.unit

    @abstractmethod
    def update(self):
        pass
