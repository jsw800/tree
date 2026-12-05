import numpy as np
from BaseEffect import TimeEffect, ColorMode
from helpers import rotate_points
from helpers.seeded import new_seed, rng_for

"""
    A plane sweeps through the tree at a random angle, painting it a new hue; then
    another, at another angle.

    Time-based, pure: which sweep is running, how far it has got, and each sweep's angle
    and hue are computed from ctx.t (the angles and hues are random, but seeded per sweep).
"""

# seconds per sweep (frame-based: 50 frames at 20 fps)
SWEEP_SECONDS = 2.5

# Each sweep's hue is the previous one plus about 0.62 of the way round the colour wheel
# (the golden ratio), give or take HUE_JITTER: always clearly different from the last
# one, and spread evenly over time.
HUE_STEP = 0.618034
HUE_JITTER = 0.08


class Effect(TimeEffect):
    def __init__(self, points):
        super().__init__(points)
        self.max_fps = 60
        self.color_mode = ColorMode.HSV
        self.seed = new_seed()
        self.start_hue = rng_for(self.seed, 1).random_sample()
        self._heights = {}
        self.colors[:, 1] = 0.8
        self.colors[:, 2] = 0.4

    def update(self, ctx):
        sweep = int(ctx.t // SWEEP_SECONDS)
        progress = ctx.t / SWEEP_SECONDS - sweep
        heights = self._sweep_heights(sweep)
        # how far the plane has got, from the lowest point to the highest along the sweep
        lo, hi = heights.min(), heights.max()
        reached = heights < lo + progress * (hi - lo)
        self.colors[:, 0] = np.where(reached, self._hue(sweep), self._hue(sweep - 1))

    def _sweep_heights(self, sweep):
        """Each point's height along this sweep's direction (the first sweep goes straight up)."""
        if sweep not in self._heights:
            if sweep == 0:
                rotated = self.points
            else:
                # rotate points by a random alpha and beta and gamma
                angles = rng_for(self.seed, 0, sweep).random_sample(3) * 2 * np.pi
                rotated = rotate_points(self.points, *angles)
            # keep just this sweep and its neighbours cached
            self._heights = {k: v for k, v in self._heights.items() if abs(k - sweep) <= 1}
            self._heights[sweep] = rotated[:, 2]
        return self._heights[sweep]

    def _hue(self, sweep):
        if sweep < 0:
            return 0.0   # the colour before the first sweep
        jitter = (rng_for(self.seed, 2, sweep).random_sample() * 2 - 1) * HUE_JITTER
        return (self.start_hue + sweep * HUE_STEP + jitter) % 1
