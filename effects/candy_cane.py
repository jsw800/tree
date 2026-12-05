import numpy as np
import colors as rgb
from BaseEffect import TimeEffect

"""
    Red and white candy-cane stripes spiralling up the tree, turning so they seem to
    climb.

    Each light's stripe comes from its angle around the trunk plus how high it is, so
    the stripes wind round the tree; subtracting a steadily growing amount moves them.
    Time-based, pure.
"""

# a warm white: equal channels look cold and bluish on these LEDs. Same total as
# colors.BRIGHT_WHITE, so it draws the same power. More blue = colder.
WARM_WHITE = [0.92, 0.75, 0.57]
STRIPE_COLORS = (rgb.RED, WARM_WHITE)
# stripes of each colour going round the tree (must be a whole number, so the stripes
# join up all the way round)
STRIPES_AROUND = 2
# how many times a stripe winds round the tree from bottom to top (negative: the other way)
TURNS_TOP_TO_BOTTOM = 1.25
# how fast the stripes move, in stripes per second
STRIPES_PER_SECOND = 0.4
# 0 = smooth gradient between colours, larger = crisper edges
SHARPNESS = 2.5
# scales both colours down. White lights all three channels, so at full brightness the
# strand draws about twice what other effects do, and the far end of it browns out
# (whites turn yellow). 0.5 keeps it to about the same power as the other effects.
BRIGHTNESS = 0.5


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        # position across the stripes: one full turn round the trunk crosses
        # 2 x STRIPES_AROUND stripes, and so does climbing TURNS_TOP_TO_BOTTOM turns' worth
        turns = self.angle / (2 * np.pi) + TURNS_TOP_TO_BOTTOM * self.rel_height
        self.across = turns * 2 * STRIPES_AROUND
        self.first, self.second = (BRIGHTNESS * np.asarray(c, dtype=np.float64) for c in STRIPE_COLORS)

    def update(self, ctx):
        s = self.across - STRIPES_PER_SECOND * ctx.t
        # 1 in the middle of a first-colour stripe, 0 in the middle of a second-colour one
        mix = np.clip(0.5 + SHARPNESS * 0.5 * np.cos(np.pi * s), 0, 1)
        self.colors = mix[:, None] * self.first + (1 - mix[:, None]) * self.second
