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
        axis_min, axis_max = self.lo[self.axis], self.hi[self.axis]
        axis_size = axis_max - axis_min
        self.location += (axis_size / SPEED) * (1 if self.direction == 1 else -1)
        # get points that are above or below the location and modify the colors at those locations
        if self.direction == 0:
            self.colors[axis_points > self.location, 0] = self.hue
        else:
            self.colors[axis_points < self.location, 0] = self.hue
        # if we have reached the end of the axis, change the hue, choose a new axis and direction, and reset the location
        if self.location >= axis_max or self.location <= axis_min:
            self.hue = self._new_hue(self.hue)
            self.axis = np.random.randint(0, 3)
            self.direction = np.random.randint(0, 2)
            self.location = self._starting_location(self.axis, self.direction)

    def _starting_location(self, axis, direction):
        return self.hi[axis] if direction == 0 else self.lo[axis]

    # random hue that is at least .2 away from the previous hue
    def _new_hue(self, old_hue):
        while True:
            hue = np.random.random()
            if np.abs(hue - old_hue) > 0.2:
                return hue
