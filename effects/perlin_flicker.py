import numpy as np
import opensimplex
import random
from BaseEffect import BaseEffect, ColorMode

NUM_FLICKERING = 7
FLICKER_COLOR = (1.0, 0.0, 0.7)
SPEED = 0.05

# how noisy the effect is (how much we scale the points before passing them to the noise function)
SCALE = 1.0

class Effect(BaseEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        self.colors[:, 1] = 0.9
        self.colors[:, 2] = 0.4
        self.base_colors = self.colors.copy()
        self.direction = 1
        self.offset = 0.0
        self.points *= SCALE
        self.iteration = 0
        self.indices = [random.randint(0, len(self.points) - 1) for _ in range(NUM_FLICKERING)]

    def update(self):
        for i, point in enumerate(self.points):
            self.base_colors[i, 0] = (self.noise([point[0], point[1], point[2], self.offset]) + 1) / 2
        self.base_colors[:, 0] += self.offset / 10
        self.base_colors[:, 0] %= 1
        self.offset += self.direction * SPEED
        if abs(self.offset) > 100:
            self.direction *= -1
        
        self.colors[:, :] = self.base_colors[:, :]

        self.iteration += 1
        self.iteration %= NUM_FLICKERING
        for i in range(NUM_FLICKERING):
            if self.iteration == i:
                self.indices[i] = random.randint(0, len(self.points) - 1)
        self.colors[:, :] = self.base_colors[:, :]
        for index in self.indices:
            self.colors[index] = FLICKER_COLOR
        

    def noise(self, point):
        return opensimplex.noise4(point[0], point[1], point[2], point[3])
