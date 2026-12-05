import random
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

    Each effect keeps its own timing while two are blended during a fade (rotate itself
    runs at the faster of the two then): frame-based effects step at their own max_fps,
    time-based ones get the real time. Each picks up where it left off the next time it
    comes round. Output is always RGB, so effects in different colour modes can be blended.
    """

    def __init__(self, points):
        super().__init__(points)
        self.effects = [(get_effect(name)(points), seconds) for (name, seconds) in EFFECTS]
        random.shuffle(self.effects)
        self.effect_index = 0
        self.last_swap = None
        self.fading_from = None
        self.max_fps = self.effects[0][0].max_fps

    def render(self, ctx):
        if self.last_swap is None:
            self.last_swap = ctx.t
        effect, seconds = self.effects[self.effect_index]
        if ctx.t - self.last_swap > seconds:
            self.fading_from = effect
            self.effect_index = (self.effect_index + 1) % len(self.effects)
            effect, _ = self.effects[self.effect_index]
            self.last_swap = ctx.t

        rgb = to_rgb(effect.render(ctx), effect.color_mode)
        self.max_fps = effect.max_fps
        if self.fading_from is not None:
            progress = (ctx.t - self.last_swap) / FADE_SECONDS
            if progress >= 1:
                self.fading_from = None
            else:
                eased = progress * progress * (3 - 2 * progress)  # smoothstep: no sudden start or stop
                old = to_rgb(self.fading_from.render(ctx), self.fading_from.color_mode)
                rgb = (1 - eased) * old + eased * rgb
                self.max_fps = max(effect.max_fps, self.fading_from.max_fps)
        self.colors = rgb
        return rgb

    def update(self):
        pass
