import numpy as np
from BaseEffect import TimeEffect, ColorMode
from helpers.seeded import new_seed, rng_for

"""
    Northern lights: glowing curtains wrapped round the tree, rippling slowly.

    Each curtain is a band whose height wanders as it goes round the trunk and changes
    over time, so it billows. Along the band, fine vertical rays drift sideways. A light
    near a curtain glows green at the curtain's lower edge, shading through teal into
    violet above it, over a dim night-blue sky.

    Time-based, pure.
"""

NUM_CURTAINS = 2
# where the curtains sit, as a fraction of the tree's height, and how far they wander
HEIGHT_MIN = 0.3
HEIGHT_MAX = 0.75
WANDER = 0.12
# thickness of a curtain, as a fraction of the tree's height
THICKNESS = 0.12
# how fast the curtains billow (radians per second)
SPEED = 0.25
# rays: how many round the tree, how fast they drift (turns per second), and how
# strongly they show (0 = a smooth band)
RAYS_AROUND = 9
RAY_SPEED = 0.02
RAY_STRENGTH = 0.5
# colours: hue at the curtain's lower edge and how far it shifts above
HUE_LOW = 0.36       # green
HUE_SHIFT = 0.42     # to violet
SATURATION = 0.85
BRIGHTNESS = 0.5
SKY = (0.62, 0.9, 0.04)   # hue, saturation, brightness of the background


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        rng = rng_for(new_seed(), 0)
        self.base = rng.uniform(HEIGHT_MIN, HEIGHT_MAX, NUM_CURTAINS)
        # each curtain's height round the tree: two sines in angle, each moving in time
        self.waves = rng.randint(1, 4, size=(NUM_CURTAINS, 2))
        self.speeds = SPEED * rng.uniform(0.6, 1.4, size=(NUM_CURTAINS, 2)) * rng.choice([-1, 1], size=(NUM_CURTAINS, 2))
        self.phases = rng.uniform(0, 2 * np.pi, size=(NUM_CURTAINS, 2))
        self.ray_phase = rng.uniform(0, 2 * np.pi, NUM_CURTAINS)

    def update(self, ctx):
        t = ctx.t
        glow = np.zeros(len(self.points))
        above = np.zeros(len(self.points))   # where in the curtain, weighted by glow
        for c in range(NUM_CURTAINS):
            centre = self.base[c] + WANDER * 0.5 * (
                np.sin(self.waves[c, 0] * self.angle + self.speeds[c, 0] * t + self.phases[c, 0])
                + np.sin(self.waves[c, 1] * self.angle + self.speeds[c, 1] * t + self.phases[c, 1]))
            offset = (self.rel_height - centre) / THICKNESS
            band = np.exp(-offset ** 2)
            rays = 1 - RAY_STRENGTH * 0.5 * (1 + np.sin(
                RAYS_AROUND * (self.angle - 2 * np.pi * RAY_SPEED * t) + self.ray_phase[c]))
            g = band * rays
            glow += g
            above += g * np.clip(0.5 + offset / 2, 0, 1)
        glow = np.clip(glow, 0, 1)
        where = above / np.maximum(glow, 1e-9)
        hue_curtain = HUE_LOW + HUE_SHIFT * np.clip(where, 0, 1)
        # blend from sky to curtain colour by glow (hues are close enough to interpolate)
        self.colors[:, 0] = SKY[0] + (hue_curtain - SKY[0]) * np.minimum(1, glow * 3)
        self.colors[:, 1] = SKY[1] + (SATURATION - SKY[1]) * glow
        self.colors[:, 2] = SKY[2] + (BRIGHTNESS - SKY[2]) * glow
