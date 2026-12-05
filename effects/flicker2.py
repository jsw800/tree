import numpy as np
import random
from BaseEffect import BaseEffect, ColorMode

NUM_FLICKERING = 7
FLICKER_COLOR = (1.0, 0.0, 0.7)

class Effect(BaseEffect):
    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        self.max_fps = 20
        self.iteration = 0
        self.base_colors = np.zeros((points.shape[0], 3), dtype=np.float64)
        self.base_colors[:, 1] = 0.9
        self.base_colors[:, 2] = 0.5
        hues = np.linspace(0, 1, len(points))
        # np.random.shuffle(hues)
        self.base_colors[:, 0] = hues
        self.colors[:, :] = self.base_colors[:, :]
        self.indices = [random.randint(0, len(self.points) - 1) for _ in range(NUM_FLICKERING)]

    def update(self):
        self.iteration += 1
        self.iteration %= NUM_FLICKERING * 3
        # replace one flickering light every 3 frames, cycling through them
        if self.iteration % 3 == 0:
            self.indices[self.iteration // 3] = random.randint(0, len(self.points) - 1)
        self.base_colors = np.roll(self.base_colors, 3, axis=0)
        self.colors[:, :] = self.base_colors[:, :]
        for index in self.indices:
            self.colors[index] = FLICKER_COLOR
