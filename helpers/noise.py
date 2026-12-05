import math
import numpy as np
import opensimplex

# Time between noise keyframes. Between keyframes the noise is interpolated linearly; at
# 0.2 the result is within ~1% of the colour wheel of the exact noise (worst case),
# which an 8-bit LED can't show, and with the perlin effects' speed of 0.05 per frame
# only every 4th frame needs new noise.
KEY_STEP = 0.2


class NoiseOverTime(object):
    """opensimplex.noise4(x, y, z, t) at fixed points, for any t, without paying for
    300 noise calls every frame.

    The noise is computed exactly at keyframes every KEY_STEP of t and interpolated in
    between. The next keyframe (in whichever direction t is moving) is computed a slice
    at a time over the frames before it is needed, so no single frame pays for a whole
    keyframe. Called as noise(t), returns an array with one value in [-1, 1] per point.
    """

    def __init__(self, points, step=KEY_STEP, frames_to_prefetch=3):
        self.points = [tuple(map(float, p)) for p in points]
        self.step = step
        self.chunk = max(1, math.ceil(len(self.points) / frames_to_prefetch))
        self.keys = {}
        self.pending = None   # [key index, values, how many points done]
        self.last_t = None

    def __call__(self, t):
        k = math.floor(t / self.step)
        a = self._key(k)
        b = self._key(k + 1)
        moving_up = self.last_t is None or t >= self.last_t
        self.last_t = t
        self._prefetch(k + 2 if moving_up else k - 1)
        for old in [j for j in self.keys if j < k - 1 or j > k + 2]:
            del self.keys[old]
        frac = t / self.step - k
        return a + (b - a) * frac

    def _key(self, k):
        if k not in self.keys:
            if self.pending is not None and self.pending[0] == k:
                self._advance(len(self.points))
            else:
                self.keys[k] = self._compute(k, 0, len(self.points))
        return self.keys[k]

    def _prefetch(self, k):
        if k in self.keys:
            return
        if self.pending is None or self.pending[0] != k:
            self.pending = [k, np.empty(len(self.points)), 0]
        self._advance(self.chunk)

    def _advance(self, count):
        k, values, done = self.pending
        end = min(len(self.points), done + count)
        values[done:end] = self._compute(k, done, end)
        if end == len(self.points):
            self.keys[k] = values
            self.pending = None
        else:
            self.pending[2] = end

    def _compute(self, k, start, end):
        t = k * self.step
        return np.array([opensimplex.noise4(x, y, z, t) for x, y, z in self.points[start:end]])


def bounce(x, limit):
    """Triangle wave: rises from 0 to +limit, falls to -limit, rises back to 0, and repeats
    every 4 * limit. Keeps a steadily increasing value (like speed * t) in a bounded range
    without jumping, e.g. for noise time, which shouldn't grow forever."""
    phase = x % (4 * limit)
    if phase <= limit:
        return phase
    if phase <= 3 * limit:
        return 2 * limit - phase
    return phase - 4 * limit
