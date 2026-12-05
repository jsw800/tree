import numpy as np
from BaseEffect import TimeEffect, ColorMode
from helpers.seeded import new_seed, rng_for

"""
    Solid-colour 3D regions drifting through the tree.

    A handful of seed points wander slowly around inside the tree, each with its own
    colour, and every light takes the colour of the nearest seed (a Voronoi diagram, but
    worked out per light, so a region's colour simply belongs to its seed and can't get
    mixed up between frames).

    Time-based, pure: each seed's position is a fixed smooth path (a couple of slow sine
    waves per axis, with random frequencies and phases per run), computed from ctx.t.
"""

NUM_SEEDS = 4

# How fast the seeds wander: their sine waves have periods of roughly
# 1 / (SPEED x 0.03..0.08) seconds, i.e. about 15-35 s at SPEED 1.
SPEED = 1.0

# How far seeds roam from the middle of the tree: sideways as a fraction of the tree's
# half-width (narrowing towards the top, like the tree), up and down as a fraction of
# its half-height.
REACH_SIDEWAYS = 0.8
REACH_VERTICAL = 0.9
TOP_NARROWING = 0.7       # at the top, sideways reach is (1 - this) of what it is at the bottom

SATURATION = 0.9
BRIGHTNESS = 0.5


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        seed = new_seed()
        rng = rng_for(seed, 0)
        # per seed, per axis, two sine waves: frequencies (cycles per second), phases, mix
        self.freqs = rng.uniform(0.03, 0.08, size=(NUM_SEEDS, 3, 2)) * 2 * np.pi
        self.phases = rng.uniform(0, 2 * np.pi, size=(NUM_SEEDS, 3, 2))
        mix = rng.uniform(0.3, 0.7, size=(NUM_SEEDS, 3, 1))
        self.weights = np.concatenate([mix, 1 - mix], axis=2)
        # colours spread evenly round the wheel, in a random order and starting point
        self.hues = (rng.permutation(NUM_SEEDS) / NUM_SEEDS + rng.uniform()) % 1
        self.half_height = (self.hi[2] - self.lo[2]) / 2
        self.colors[:, 1] = SATURATION
        self.colors[:, 2] = BRIGHTNESS

    def seed_positions(self, t):
        """(NUM_SEEDS, 3) seed positions at time t."""
        # each coordinate wanders in [-1, 1]
        wave = (np.sin(self.freqs * SPEED * t + self.phases) * self.weights).sum(axis=2)
        height = self.center[2] + wave[:, 2] * REACH_VERTICAL * self.half_height
        rel_height = (height - self.lo[2]) / (2 * self.half_height)
        sideways = REACH_SIDEWAYS * self.unit * (1 - TOP_NARROWING * np.clip(rel_height, 0, 1))
        return np.column_stack([
            self.center[0] + wave[:, 0] * sideways,
            self.center[1] + wave[:, 1] * sideways,
            height,
        ])

    def update(self, ctx):
        seeds = self.seed_positions(ctx.t)
        dists = np.linalg.norm(self.points[:, None, :] - seeds[None, :, :], axis=2)
        self.colors[:, 0] = self.hues[dists.argmin(axis=1)]
