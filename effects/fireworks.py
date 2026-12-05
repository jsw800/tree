import matplotlib.colors
import numpy as np
from BaseEffect import TimeEffect
from helpers.seeded import new_seed, rng_for

"""
    Fireworks bursting inside the tree.

    Every so often a firework goes off somewhere inside the tree: a quick flash at its
    centre, then a glowing shell that expands outwards, slowing down and fading as it
    goes, with the lights in the shell sparkling. Bursts overlap, and where they do their
    colours add up.

    Time-based, pure: burst k starts at about k x INTERVAL seconds, and everything about
    it (exactly when, where, its colour and size) comes from rng_for(seed, k), so any
    moment can be drawn straight from ctx.t.
"""

# a new burst about every INTERVAL seconds (each one up to JITTER x INTERVAL late)
INTERVAL = 1.2
JITTER = 0.7
# how long a burst lasts, in seconds
DURATION = 2.5
# how far a shell spreads, in units of half the tree's width
SIZE_MIN = 0.7
SIZE_MAX = 1.2
# thickness of the glowing shell, in the same units (lights are roughly 0.17 apart on a
# 300-light tree, so much thinner and a shell is just a few scattered dots)
SHELL_WIDTH = 0.3
# inside the shell, the glow fades out over TRAIL x SHELL_WIDTH: the burst's trail
TRAIL = 2.5
# how bright a burst is at its start (1 = full brightness)
BRIGHTNESS = 1.0
SATURATION = 0.85
# 0 = shells glow evenly, 1 = lights in the shell twinkle all the way down to off
SPARKLE = 0.4
# the flash when a burst goes off: its radius (in units) and how long it takes to fade (s)
FLASH_RADIUS = 0.3
FLASH_TIME = 0.15


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.seed = new_seed()
        self.bursts = {}

    def burst(self, k):
        """Everything about burst k: start time, centre, size, colour, sparkle."""
        if k not in self.bursts:
            rng = rng_for(self.seed, k)
            start = (k + JITTER * rng.uniform()) * INTERVAL
            # a random spot inside the cone of the tree, away from the very top and bottom
            h = rng.uniform(0.2, 0.9)
            r = self.unit * (1 - 0.7 * h) * 0.6 * np.sqrt(rng.uniform())
            a = rng.uniform(0, 2 * np.pi)
            center = np.array([
                self.center[0] + r * np.cos(a),
                self.center[1] + r * np.sin(a),
                self.lo[2] + h * (self.hi[2] - self.lo[2]),
            ])
            size = self.unit * rng.uniform(SIZE_MIN, SIZE_MAX)
            color = matplotlib.colors.hsv_to_rgb([rng.uniform(), SATURATION, 1.0])
            # per light: how fast and from where it twinkles while in this shell
            twinkle_freq = rng.uniform(8, 16, size=len(self.points))
            twinkle_phase = rng.uniform(0, 2 * np.pi, size=len(self.points))
            dists = np.linalg.norm(self.points - center, axis=1)
            self.bursts[k] = (start, size, color, twinkle_freq, twinkle_phase, dists)
            # forget bursts long finished (seeking backwards just recomputes them)
            for old in [j for j in self.bursts if j < k - 10]:
                del self.bursts[old]
        return self.bursts[k]

    def update(self, ctx):
        t = ctx.t
        total = np.zeros((len(self.points), 3))
        # bursts that could be going: started at most DURATION ago (allowing for jitter)
        first = max(0, int(np.floor((t - DURATION) / INTERVAL)) - 1)
        for k in range(first, int(np.floor(t / INTERVAL)) + 1):
            start, size, color, freq, phase, dists = self.burst(k)
            age = t - start
            if not 0 <= age < DURATION:
                continue
            progress = age / DURATION
            # fast at first, slowing down as it reaches full size
            shell = size * (1 - (1 - progress) ** 2)
            fade = (1 - progress) ** 1.5
            behind = dists - shell
            width = SHELL_WIDTH * self.unit * np.where(behind < 0, TRAIL, 1)
            glow = np.exp(-(behind / width) ** 2) * fade
            if SPARKLE > 0:
                glow *= 1 - SPARKLE * 0.5 * (1 + np.sin(freq * age + phase))
            flash = np.exp(-age / FLASH_TIME) * np.clip(1 - dists / (FLASH_RADIUS * self.unit), 0, 1)
            total += BRIGHTNESS * (glow[:, None] * color + flash[:, None])
        self.colors = total
