"""
Randomness for pure, time-based effects.

A pure effect computes each frame from ctx.t alone, so it can't draw a fresh random
number every frame and remember it. Instead, number the events (the k-th sweep, the
k-th flicker) and derive each event's random numbers from (seed, k): the same event
always gets the same numbers, so any moment can be rendered directly, and a different
seed per run still gives a different show.
"""
import hashlib
import random

import numpy as np


def new_seed():
    return random.randrange(2 ** 32)


def rng_for(seed, *keys):
    """Random generator that always gives the same numbers for the same seed and keys.

    A numpy RandomState (random_sample, randint, ...) seeded from a hash of seed and keys,
    which works on any numpy version (the newer default_rng needs numpy 1.17+)."""
    digest = hashlib.sha256(repr((seed,) + keys).encode()).digest()
    return np.random.RandomState(int.from_bytes(digest[:4], 'little'))


class FlickeringLights(object):
    """`slots` lights flickering at once; every `period` seconds one slot (in turn) moves
    to a new random light. lights_at(t) gives the lit indices at time t."""

    def __init__(self, num_lights, slots, period, seed):
        self.num_lights = num_lights
        self.slots = slots
        self.period = period
        self.seed = seed

    def lights_at(self, t):
        event = int(t // self.period)
        out = []
        for slot in range(self.slots):
            # most recent event that moved this slot (events go round the slots in turn)
            last = event - (event - slot) % self.slots
            if last < 0:
                rng = rng_for(self.seed, 1, slot)       # starting position
            else:
                rng = rng_for(self.seed, 0, last)
            out.append(int(rng.randint(self.num_lights)))
        return out
