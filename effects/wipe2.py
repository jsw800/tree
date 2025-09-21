import numpy as np
from BaseEffect import BaseEffect, ColorMode
from helpers import rotate_points

SPEED = 50.0

class Effect(BaseEffect):
    def __init__(self, points):
        super().__init__(points)
        self.max_fps = 20
        self.color_mode = ColorMode.HSV
        self.rotated_points = points.copy()
        self.location = np.min(points[:, 2])
        self.hue = np.random.random()
        self.colors[:, 1] = 0.8
        self.colors[:, 2] = 0.4

    def update(self):
        max = np.max(self.rotated_points[:, 2])
        min = np.min(self.rotated_points[:, 2])
        width = max - min
        self.location += width / SPEED

        self.colors[self.rotated_points[:, 2] < self.location, 0] = self.hue

        if self.location >= max:
            self.rotated_points = self._rotate_points(self.points)
            self.location = np.min(self.rotated_points[:, 2])
            self.hue = self._new_hue(self.hue)

    def _rotate_points(self, points):
        # rotate points by a random alpha and beta and gamma
        return rotate_points(points, np.random.random() * 2 * np.pi, np.random.random() * 2 * np.pi, np.random.random() * 2 * np.pi)

    # random hue that is at least .2 away from the previous hue
    def _new_hue(self, old_hue):
        while True:
            hue = np.random.random()
            if np.abs(hue - old_hue) > 0.2:
                return hue
