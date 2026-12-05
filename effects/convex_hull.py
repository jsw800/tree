import numpy as np
from BaseEffect import BaseEffect, ColorMode
from scipy.spatial import ConvexHull


class Effect(BaseEffect):
    def __init__(self, points):
        super().__init__(points)
        self.max_fps = 10
        self.color_mode = ColorMode.HSV
        self.convex_hull = ConvexHull(points).vertices

    def update(self):
        # for all points on the convex hull, set their color to white
        self.colors[:] = 0
        self.colors[self.convex_hull] = (0, 0, 1.0)
