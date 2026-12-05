import numpy as np
from BaseEffect import TimeEffect, ColorMode

"""
    A plane through the middle of the tree spins around CONSTANT_AXIS, splitting it into
    two halves of opposite hues, which slowly drift around the colour wheel.

    Time-based, and pure: each frame is computed from ctx.t alone, nothing is carried
    from one frame to the next.
"""

# speeds per second (the frame-based version moved 2 degrees and 0.0015 of the colour
# wheel per frame at 60 fps)
DEGREES_PER_SECOND = 120.0
HUE_PER_SECOND = 0.09
CONSTANT_AXIS = 1


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.color_mode = ColorMode.HSV
        # translate the points so they are centered around 0, this makes it easier to do the calculations
        self.points -= self.center
        axes = [a for a in [0, 1, 2] if a != CONSTANT_AXIS]
        self.across, self.along = self.points[:, axes[0]], self.points[:, axes[1]]
        # these never change
        self.colors[:, 1] = 0.9
        self.colors[:, 2] = 0.5

    def update(self, ctx):
        theta = np.radians(DEGREES_PER_SECOND * ctx.t)
        hue_1 = (HUE_PER_SECOND * ctx.t) % 1
        hue_2 = (hue_1 + 0.5) % 1
        # which side of the spinning plane each point is on
        side = self.along * np.cos(theta) - self.across * np.sin(theta) >= 0
        self.colors[:, 0] = np.where(side, hue_1, hue_2)
