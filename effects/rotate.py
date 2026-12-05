import random
import time
from helpers import get_effect
from BaseEffect import BaseEffect, to_rgb

# effect to how long it should display (seconds)
EFFECTS = [
    ('wheel', 100),
    ('stripes', 180),
    ('flicker', 180),
    ('ripples', 100),
    ('snowfall', 180),
    ('strand', 90),
    ('perlin', 180),
    ('flicker2', 60),
    ('wipe2', 90),
]


# seconds to blend from one effect into the next
FADE_SECONDS = 2.0


# rotate is a higher order effect which rotates between a few effects
class Effect(BaseEffect):
    """Plays each effect in EFFECTS for its time, in random order, crossfading between them.

    Each effect keeps running at its own max_fps, even while two are blended during a
    fade (rotate itself runs at the faster of the two then), and picks up where it left
    off the next time it comes round. Output is always RGB, so effects in different
    colour modes can be blended.
    """

    def __init__(self, points):
        super().__init__(points)
        self.effects = [(get_effect(name)(points), seconds) for (name, seconds) in EFFECTS]
        random.shuffle(self.effects)
        self.effect_index = 0
        self.last_swap = time.monotonic()
        self.fading_from = None
        self.latest = {}    # effect -> its latest frame, as RGB
        self.due = {}       # effect -> when its next frame is due
        self.max_fps = self.effects[0][0].max_fps

    def update(self):
        now = time.monotonic()
        effect, seconds = self.effects[self.effect_index]
        if now - self.last_swap > seconds:
            self.fading_from = effect
            self.effect_index = (self.effect_index + 1) % len(self.effects)
            effect, _ = self.effects[self.effect_index]
            self.due.pop(effect, None)
            self.last_swap = now

        rgb = self._frame(effect, now)
        self.max_fps = effect.max_fps
        if self.fading_from is not None:
            progress = (now - self.last_swap) / FADE_SECONDS
            if progress >= 1:
                self.fading_from = None
            else:
                eased = progress * progress * (3 - 2 * progress)  # smoothstep: no sudden start or stop
                rgb = (1 - eased) * self._frame(self.fading_from, now) + eased * rgb
                self.max_fps = max(effect.max_fps, self.fading_from.max_fps)
        self.colors = rgb

    def _frame(self, effect, now):
        """The effect's latest frame, stepping it forward if its next frame is due."""
        period = 1 / effect.max_fps
        due = self.due.get(effect)
        # half a period of slack, so an effect running at rotate's own rate steps
        # every frame despite small timing jitter
        if due is None or now >= due - period / 2:
            self.latest[effect] = to_rgb(next(effect), effect.color_mode)
            due = now if due is None else due + period
            self.due[effect] = max(due, now - period)   # don't build up a backlog
        return self.latest[effect]
