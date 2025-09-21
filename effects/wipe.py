import numpy as np
from BaseEffect import BaseEffect, ColorMode

"""
    This effect wipes a plane a randomly selected direction
    across a randomly selected axis of the tree
"""

SPEED = 50.0

class Effect(BaseEffect):
    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        self.axis = np.random.randint(0, 3)
        self.direction = np.random.randint(0, 2)
        self.location = self._starting_location(self.axis, self.direction)
        self.hue = np.random.random()
        self.colors[:, 1] = 0.8
        self.colors[:, 2] = 0.4

    def update(self):
        axis_points = self.points[:, self.axis]
        axis_max = np.max(axis_points)
        axis_min = np.min(axis_points)
        axis_size = axis_max - axis_min
        self.location += (axis_size / SPEED) * (1 if self.direction == 1 else -1)
        # get points that are above or below the location and modify the colors at those locations
        if self.direction == 0:
            self.colors[axis_points > self.location, 0] = self.hue
        else:
            self.colors[axis_points < self.location, 0] = self.hue
        # if we have reached the end of the axis, change the hue, choose a new axis and direction, and reset the location
        if self.location >= np.max(axis_points) or self.location <= np.min(axis_points):
            self.hue = self._new_hue(self.hue)
            self.axis = np.random.randint(0, 3)
            self.direction = np.random.randint(0, 2)
            self.location = self._starting_location(self.axis, self.direction)

    def _starting_location(self, axis, direction):
        axis_points = self.points[:, axis]
        max = np.max(axis_points)
        min = np.min(axis_points)
        if direction == 0:
            return max
        else:
            return min

    # random hue that is at least .2 away from the previous hue
    def _new_hue(self, old_hue):
        while True:
            hue = np.random.random()
            if np.abs(hue - old_hue) > 0.2:
                return hue
