import numpy as np
from BaseEffect import BaseEffect, ColorMode
from scipy.spatial import ConvexHull
import networkx as nx
import itertools

FRAMES_PER_CYCLE = 1
NUM_ON_TO_START = 100

class Effect(BaseEffect):
    def __init__(self, points):
        super().__init__(points)
        self.max_fps = 10
        self.color_mode = ColorMode.HSV
        self.convex_hull = ConvexHull(points).vertices

    def update(self):
        # for all points on the convex hull, set their color to white
        self.colors[:, 0] = 0
        self.colors[:, 1] = 0
        self.colors[:, 2] = 0
        for i in self.convex_hull:
            self.colors[i] = (0, 0, 1.0)
