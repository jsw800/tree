import matplotlib.colors
import numpy as np
from BaseEffect import TimeEffect, ColorMode
from helpers.seeded import new_seed, rng_for

"""
    Solid-colour 3D regions drifting through the tree.

    A handful of seed points wander slowly around inside the tree, each with its own
    colour, and every light takes the colour of the nearest seed (a Voronoi diagram, but
    worked out per light, so a region's colour simply belongs to its seed and can't get
    mixed up between frames).

    Colours change over time: all the regions' hues turn slowly round the colour wheel
    together (so they stay evenly spread and neighbours never end up the same colour),
    and each also wobbles a little on its own.

    Soft edges: near a boundary, a light blends the colours of the regions on either
    side (in RGB, so red and blue meet in purple rather than passing through green), so
    boundaries glide through the lights instead of flipping them one at a time.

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

# All hues turn together this many times round the colour wheel per second (0.01 = once
# every 100 s), and each region's hue also wobbles by up to +-HUE_WOBBLE (as a fraction
# of the wheel) at its own pace, over roughly 20-60 s. With 4 regions spaced a quarter of
# the wheel apart, a wobble of 0.06 keeps any two at least 0.13 apart.
HUE_TURN_PER_SECOND = 0.01
HUE_WOBBLE = 0.06

# How wide the blend at a boundary is, in units of half the tree's width: a light whose
# distances to its nearest and another seed differ by less than this mixes in some of
# that seed's colour (half and half right on the boundary). 0 for hard edges.
EDGE_WIDTH = 0.2


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.RGB
        seed = new_seed()
        rng = rng_for(seed, 0)
        # per seed, per axis, two sine waves: frequencies (cycles per second), phases, mix
        self.freqs = rng.uniform(0.03, 0.08, size=(NUM_SEEDS, 3, 2)) * 2 * np.pi
        self.phases = rng.uniform(0, 2 * np.pi, size=(NUM_SEEDS, 3, 2))
        mix = rng.uniform(0.3, 0.7, size=(NUM_SEEDS, 3, 1))
        self.weights = np.concatenate([mix, 1 - mix], axis=2)
        # colours spread evenly round the wheel, in a random order and starting point
        self.hues = (rng.permutation(NUM_SEEDS) / NUM_SEEDS + rng.uniform()) % 1
        self.wobble_freqs = rng.uniform(1 / 60, 1 / 20, size=NUM_SEEDS) * 2 * np.pi
        self.wobble_phases = rng.uniform(0, 2 * np.pi, size=NUM_SEEDS)
        self.half_height = (self.hi[2] - self.lo[2]) / 2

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

    def seed_hues(self, t):
        """(NUM_SEEDS,) hue of each region at time t."""
        wobble = HUE_WOBBLE * np.sin(self.wobble_freqs * t + self.wobble_phases)
        return (self.hues + HUE_TURN_PER_SECOND * t + wobble) % 1

    def update(self, ctx):
        self.seed_colors = matplotlib.colors.hsv_to_rgb(np.column_stack([
            self.seed_hues(ctx.t), np.full(NUM_SEEDS, SATURATION), np.full(NUM_SEEDS, BRIGHTNESS)]))
        seeds = self.seed_positions(ctx.t)
        dists = np.linalg.norm(self.points[:, None, :] - seeds[None, :, :], axis=2)
        if EDGE_WIDTH <= 0:
            self.colors = self.seed_colors[dists.argmin(axis=1)]
            return
        # each seed's share: 1 for the nearest, falling smoothly to 0 for a seed that is
        # EDGE_WIDTH further away than the nearest
        behind = (dists - dists.min(axis=1, keepdims=True)) / (EDGE_WIDTH * self.unit)
        share = np.clip(1 - behind, 0, None) ** 2
        share /= share.sum(axis=1, keepdims=True)
        self.colors = share @ self.seed_colors
