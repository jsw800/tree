import numpy as np
import colors as rgb
from BaseEffect import TimeEffect

"""
    A lighthouse: beams of warm light sweep round the tree over a dim blue sea.

    Each light's brightness comes from how far its angle round the trunk is from the
    nearest beam, so the beam is a vertical wedge that turns round the trunk. The beam
    also tilts gently, so the brightest band drifts up and down the tree as it turns.
    Time-based, pure.
"""

BEAM_COLOR = np.array([1.0, 0.75, 0.35])
BACKGROUND_COLOR = np.array([0.0, 0.02, 0.12])
# beams, evenly spaced round the tree
NUM_BEAMS = 2
# turns per second
ROTATIONS_PER_SECOND = 0.15
# half the beam's width, as a fraction of a full turn (0.08 = about 30 degrees either side)
HALF_WIDTH = 0.08
# how strongly the beam favours one height: 0 = the whole height of the tree lights
# evenly, 1 = only a band around the beam's current height is fully lit
TILT = 0.5
# the band moves up and down once every this many rotations
TILT_ROTATIONS = 3


class Effect(TimeEffect):

    def __init__(self, points):
        super().__init__(points)
        self.turn = self.angle / (2 * np.pi)   # angle as a fraction of a turn

    def update(self, ctx):
        beam = ROTATIONS_PER_SECOND * ctx.t
        # distance (in turns) from each light to the nearest beam, in [0, 0.5 / NUM_BEAMS]
        offset = (self.turn - beam) * NUM_BEAMS
        off = np.abs(offset - np.round(offset)) / NUM_BEAMS
        brightness = np.clip(1 - off / HALF_WIDTH, 0, 1) ** 2
        if TILT > 0:
            band = 0.5 + 0.4 * np.sin(2 * np.pi * beam / TILT_ROTATIONS)
            brightness *= 1 - TILT * np.clip(np.abs(self.rel_height - band) * 2, 0, 1)
        b = brightness[:, None]
        self.colors = b * BEAM_COLOR + (1 - b) * BACKGROUND_COLOR
