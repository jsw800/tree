"""
3D noise that changes over time, for the perlin effects, without computing 300 noise
values every frame.

    NoiseTable     for noise time that stays within +-limit (the perlin effects bounce
                   it between -100 and 100): every keyframe is computed once, saved to
                   cache/noise/, and running is just a table lookup. Build the tables on
                   a fast machine and deploy them with the code:

                       python -m helpers.noise coords/2025_tree.csv

    NoiseOverTime  for noise time that can be anything: keyframes computed as needed.
"""
import hashlib
import math
import os
import sys
import time

import numpy as np
import opensimplex

CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'cache', 'noise')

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


class NoiseTable(object):
    """opensimplex.noise4(x, y, z, t) at fixed points, for any t within +-limit.

    Every keyframe (every `step` of t) is computed up front and interpolated linearly in
    between, the same as NoiseOverTime but with no noise computed while running. The
    table is saved in cache/noise/, named after the points and settings, so it is built
    once per coordinates file. About 1000 keyframes x 300 lights: a few seconds on a
    laptop, minutes on a pi (it prints progress).
    """

    def __init__(self, points, limit, step=KEY_STEP):
        points = np.ascontiguousarray(points, dtype=np.float64)
        self.step = step
        half = math.ceil(limit / step) + 1
        self.first = -half
        count = 2 * half + 1
        name = hashlib.sha1(points.tobytes() + repr((step, self.first, count)).encode()).hexdigest()[:16]
        path = os.path.join(CACHE_DIR, name + '.npy')
        if os.path.exists(path):
            self.table = np.load(path)
        else:
            self.table = self._build(points, count)
            os.makedirs(CACHE_DIR, exist_ok=True)
            tmp = path + '.tmp.npy'
            np.save(tmp, self.table)
            os.replace(tmp, path)

    def _build(self, points, count):
        print(f'building noise table ({count} keyframes x {len(points)} lights, saved for next time)...',
              file=sys.stderr, flush=True)
        start = time.time()
        table = np.empty((count, len(points)), dtype=np.float32)
        pts = [tuple(p) for p in points.tolist()]
        for i in range(count):
            t = (self.first + i) * self.step
            table[i] = [opensimplex.noise4(x, y, z, t) for x, y, z in pts]
            if i % max(1, count // 10) == 0 and i:
                print(f'  {100 * i // count}% ({time.time() - start:.0f}s)', file=sys.stderr, flush=True)
        print(f'  done in {time.time() - start:.0f}s', file=sys.stderr, flush=True)
        return table

    def __call__(self, t):
        x = t / self.step - self.first
        i = min(max(int(math.floor(x)), 0), len(self.table) - 2)
        frac = min(max(x - i, 0.0), 1.0)
        a, b = self.table[i], self.table[i + 1]
        return a + (b - a) * frac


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


if __name__ == '__main__':
    # build the noise tables for every effect that uses one, for the given coordinates
    from helpers import load_coords, get_effect, available_effects
    if len(sys.argv) != 2:
        sys.exit('usage: python -m helpers.noise <coords.csv>')
    coords = load_coords(sys.argv[1])
    for name in ('perlin', 'perlin2', 'perlin_flicker'):
        if name in available_effects():
            print(name, file=sys.stderr)
            get_effect(name)(coords)
    print(f'tables are in {CACHE_DIR}', file=sys.stderr)
