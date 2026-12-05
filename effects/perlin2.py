import numpy as np
import opensimplex
from BaseEffect import BaseEffect, ColorMode

SPEED = 0.05

# how noisy the effect is (how much we scale the points before passing them to the noise function)
SCALE = 0.8
DIV = 1

class Effect(BaseEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        self.colors[:, 0] = 0.0
        # self.colors[:, 1] = 0.9
        self.colors[:, 2] = 0.4
        self.direction = 1
        self.offset = 0.0
        self.points *= SCALE

    def update(self):
        for i, point in enumerate(self.points):
            self.colors[i, 1] = np.clip((self.noise([point[0], point[1], point[2], self.offset]) + 1) / DIV, 0, 1)
        self.colors[:, 0] += .01
        self.colors[:, 0] %= 1
        self.offset += self.direction * SPEED
        if abs(self.offset) > 100:
            self.direction *= -1

    def noise(self, point):
        return opensimplex.noise4(point[0], point[1], point[2], point[3])
