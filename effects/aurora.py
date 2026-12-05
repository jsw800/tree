import numpy as np
from BaseEffect import TimeEffect, ColorMode
from helpers.seeded import new_seed, rng_for

"""
    Northern lights: curtains of light hanging in the tree, rippling slowly.

    Like a real aurora, each curtain has a sharp, bright lower edge that billows up and
    down as it goes round the trunk, and above it vertical rays stream upwards and fade
    out. It is green at the lower edge, shading to violet higher up. Brighter surges
    travel round each curtain, and below the lowest edge the tree stays dark.

    The curtains' lower edges are spread up the tree, so the whole height takes part.

    Time-based, pure.
"""

NUM_CURTAINS = 2
# lower edge of the lowest and highest curtain, as a fraction of the tree's height (the
# others are spaced evenly between), and how far an edge billows up and down
EDGE_LOWEST = 0.1
EDGE_HIGHEST = 0.55
WANDER = 0.1
# how fast the edges billow (radians per second)
SPEED = 0.25
# above its edge a curtain fades out over about this fraction of the tree's height;
# below it, it drops to nothing over EDGE_SOFTNESS
FADE_HEIGHT = 0.35
EDGE_SOFTNESS = 0.04
# rays: how many round the tree, how fast they drift (turns per second), how narrow
# (higher = narrower) and how dark the gaps between them are (0 = no rays, 1 = black)
RAYS_AROUND = 11
RAY_SPEED = 0.015
RAY_NARROWNESS = 3
RAY_STRENGTH = 0.65
# surges of brightness travelling round each curtain: turns per second, and depth
SURGE_SPEED = 0.06
SURGE_STRENGTH = 0.5
# colours: hue at the lower edge, and how far it shifts by the top of the curtain
HUE_EDGE = 0.36      # green
HUE_SHIFT = 0.45     # to violet
SATURATION = 0.85
BRIGHTNESS = 0.5
SKY = (0.62, 0.9, 0.03)   # hue, saturation, brightness of the background


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        rng = rng_for(new_seed(), 0)
        self.edges = np.linspace(EDGE_LOWEST, EDGE_HIGHEST, NUM_CURTAINS)
        # each edge's height round the tree: two sines in angle, each moving in time
        self.waves = rng.randint(1, 4, size=(NUM_CURTAINS, 2))
        self.speeds = SPEED * rng.uniform(0.6, 1.4, size=(NUM_CURTAINS, 2)) * rng.choice([-1, 1], size=(NUM_CURTAINS, 2))
        self.phases = rng.uniform(0, 2 * np.pi, size=(NUM_CURTAINS, 2))
        self.ray_phase = rng.uniform(0, 2 * np.pi, NUM_CURTAINS)
        self.ray_dir = rng.choice([-1, 1], NUM_CURTAINS)
        self.surge_phase = rng.uniform(0, 2 * np.pi, NUM_CURTAINS)
        self.surge_dir = rng.choice([-1, 1], NUM_CURTAINS)

    def update(self, ctx):
        t = ctx.t
        a = self.angle
        glow = np.zeros(len(self.points))
        height_in = np.zeros(len(self.points))   # how far up its curtain, weighted by glow
        for c in range(NUM_CURTAINS):
            edge = self.edges[c] + WANDER * 0.5 * (
                np.sin(self.waves[c, 0] * a + self.speeds[c, 0] * t + self.phases[c, 0])
                + np.sin(self.waves[c, 1] * a + self.speeds[c, 1] * t + self.phases[c, 1]))
            above = self.rel_height - edge
            profile = np.where(above < 0,
                               np.exp(-(above / EDGE_SOFTNESS) ** 2),
                               np.exp(-np.maximum(above, 0) / FADE_HEIGHT))
            ray = (0.5 + 0.5 * np.sin(RAYS_AROUND * (a - self.ray_dir[c] * 2 * np.pi * RAY_SPEED * t)
                                      + self.ray_phase[c])) ** RAY_NARROWNESS
            rays = 1 - RAY_STRENGTH + RAY_STRENGTH * ray
            # rays matter above the edge; the edge itself stays a continuous bright line
            rays = np.where(above < 0.05, np.maximum(rays, 1 - np.clip(above / 0.05, 0, 1)), rays)
            surge = 1 - SURGE_STRENGTH * 0.5 * (1 + np.sin(
                a - self.surge_dir[c] * 2 * np.pi * SURGE_SPEED * t + self.surge_phase[c]))
            g = profile * rays * surge
            glow += g
            height_in += g * np.clip(above / FADE_HEIGHT, 0, 1)
        glow = np.clip(glow, 0, 1)
        up = height_in / np.maximum(glow, 1e-9)
        hue_curtain = HUE_EDGE + HUE_SHIFT * np.clip(up, 0, 1)
        # blend from sky to curtain colour by glow (hues are close enough to interpolate)
        self.colors[:, 0] = SKY[0] + (hue_curtain - SKY[0]) * np.minimum(1, glow * 3)
        self.colors[:, 1] = SKY[1] + (SATURATION - SKY[1]) * glow
        self.colors[:, 2] = SKY[2] + (BRIGHTNESS - SKY[2]) * glow
