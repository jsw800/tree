import numpy as np
from BaseEffect import BaseEffect, ColorMode
from helpers.noise import NoiseOverTime

SPEED = 0.05

# how noisy the effect is (how much we scale the points before passing them to the noise
# function), relative to the tree's width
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
        self.noise = NoiseOverTime(self.points * SCALE / self.unit)

    def update(self):
        self.colors[:, 1] = np.clip((self.noise(self.offset) + 1) / DIV, 0, 1)
        self.colors[:, 0] += .01
        self.colors[:, 0] %= 1
        self.offset += self.direction * SPEED
        if abs(self.offset) > 100:
            self.direction *= -1
