from BaseEffect import BaseEffect, ColorMode
from helpers.noise import NoiseOverTime

SPEED = 0.05

# how noisy the effect is (how much we scale the points before passing them to the noise
# function), relative to the tree's width
SCALE = 1.0

class Effect(BaseEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        self.colors[:, 1] = 0.9
        self.colors[:, 2] = 0.4
        self.direction = 1
        self.offset = 0.0
        self.noise = NoiseOverTime(self.points * SCALE / self.unit)

    def update(self):
        self.colors[:, 0] = (self.noise(self.offset) + 1) / 2
        self.colors[:, 0] += self.offset / 10
        self.colors[:, 0] %= 1
        self.offset += self.direction * SPEED
        if abs(self.offset) > 100:
            self.direction *= -1
