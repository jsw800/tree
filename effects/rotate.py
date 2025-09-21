import random
import time
from helpers import get_effect
from BaseEffect import BaseEffect

# effect to how long it should display (seconds)
EFFECTS = [
    ('wheel', 100),
    ('stripes', 180),
    ('flicker', 180),
    ('ripples', 120),
    ('snowfall', 120),
    ('strand', 90),
    ('perlin', 180),
    ('flicker2', 180),
    ('wipe2', 90),
]


# rotate is a higher order effect which rotates between a few effects
class Effect(BaseEffect):
    def __init__(self, points):
        super().__init__(points)
        self.points = points
        self.effects = [(get_effect(effect)(points), time) for (effect, time) in EFFECTS]
        random.shuffle(self.effects)
        self.last_swap = time.time()
        self.effect_index = 0
        self.max_fps = self.effects[0][0].max_fps
        self.color_mode = self.effects[0][0].color_mode

    def rotate(self):
        self.effect_index += 1
        self.effect_index %= len(self.effects)
        (effect, _) = self.effects[self.effect_index]
        self.max_fps = effect.max_fps
        self.color_mode = effect.color_mode

    def update(self):
        now = time.time()
        (effect, time_to_rotate) = self.effects[self.effect_index]
        if now - self.last_swap > time_to_rotate:
            self.rotate()
            self.last_swap = now
        self.colors = next(effect)
