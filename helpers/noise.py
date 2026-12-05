"""
3D noise that changes over time, for the perlin effects, without computing 300 noise
values every frame.

    NoiseTable     for noise time that stays within +-limit (the perlin effects bounce
                   it between -100 and 100): every keyframe is computed once and saved to
                   cache/noise/, and running is just a table lookup. Nothing to run by
                   hand: the first time, the table builds in the background while the
                   effect is already playing. (Optionally, build tables on a faster
                   machine and deploy them: python -m helpers.noise coords/2025_tree.csv)

    NoiseOverTime  for noise time that can be anything: keyframes computed as needed.
"""
import hashlib
import math
import os
import sys
import threading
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


_tables = {}
_tables_lock = threading.Lock()


def NoiseTable(points, limit, step=KEY_STEP):
    """opensimplex.noise4(x, y, z, t) at fixed points, for any t within +-limit, as a
    function noise(t) -> one value in [-1, 1] per point.

    Every keyframe (every `step` of t) is computed once and interpolated linearly in
    between, the same as NoiseOverTime but with no noise computed while running. The
    table is saved in cache/noise/, named after the points and settings, so it is built
    once per coordinates file. Effects asking for the same table share one.
    """
    points = np.ascontiguousarray(points, dtype=np.float64)
    half = math.ceil(limit / step) + 1
    name = hashlib.sha1(points.tobytes() + repr((step, -half, 2 * half + 1)).encode()).hexdigest()[:16]
    with _tables_lock:
        if name not in _tables:
            _tables[name] = _NoiseTable(points, step, half, os.path.join(CACHE_DIR, name + '.npy'))
        return _tables[name]


class _NoiseTable(object):
    """Loaded from the cache file if there is one. If not, a background thread fills it
    in, starting at t = 0 and working outward in the order the perlin effects' bounce
    reaches (up to +limit, then down to -limit), and saves it when complete. A keyframe
    needed before the thread has got to it is computed on the spot, so the effect plays
    from the first frame either way. (About 1000 keyframes x 300 lights: seconds on a
    laptop, minutes on a pi.)"""

    def __init__(self, points, step, half, path):
        self.points = [tuple(p) for p in points.tolist()]
        self.step = step
        self.first = -half
        self.path = path
        count = 2 * half + 1
        if os.path.exists(path):
            self.table = np.load(path)
            self.done = np.ones(count, dtype=bool)
        else:
            self.table = np.zeros((count, len(self.points)), dtype=np.float32)
            self.done = np.zeros(count, dtype=bool)
            threading.Thread(target=self._fill, daemon=True).start()

    def __call__(self, t):
        x = t / self.step - self.first
        i = min(max(int(math.floor(x)), 0), len(self.table) - 2)
        frac = min(max(x - i, 0.0), 1.0)
        for row in (i, i + 1):
            if not self.done[row]:
                self._compute(row)
        a, b = self.table[i], self.table[i + 1]
        return a + (b - a) * frac

    def _compute(self, row):
        # the background thread and a frame may occasionally both compute the same row;
        # they get the same values, so that's harmless
        t = (self.first + row) * self.step
        self.table[row] = [opensimplex.noise4(x, y, z, t) for x, y, z in self.points]
        self.done[row] = True

    def _fill(self):
        zero = -self.first
        order = list(range(zero, len(self.table))) + list(range(zero - 1, -1, -1))
        print(f'building noise table in the background ({len(order)} keyframes x {len(self.points)} lights)',
              file=sys.stderr, flush=True)
        start = time.time()
        for row in order:
            if not self.done[row]:
                self._compute(row)
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            tmp = self.path + '.tmp.npy'
            np.save(tmp, self.table)
            os.replace(tmp, self.path)
            print(f'noise table built in {time.time() - start:.0f}s and saved for next time', file=sys.stderr, flush=True)
        except OSError as e:
            print(f'noise table built but not saved ({e}); it will be rebuilt next time', file=sys.stderr, flush=True)

    def wait(self):
        """Block until the table is complete (and saved)."""
        while not self.done.all():
            time.sleep(0.1)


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
    # Optional: build (and save) the noise tables for the given coordinates now, e.g. on
    # a laptop before deploying, rather than in the background on the first run.
    from helpers import load_coords, get_effect, available_effects
    if len(sys.argv) != 2:
        sys.exit('usage: python -m helpers.noise <coords.csv>')
    coords = load_coords(sys.argv[1])
    for name in ('perlin', 'perlin2', 'perlin_flicker'):
        if name in available_effects():
            get_effect(name)(coords)
    for table in list(_tables.values()):
        table.wait()
    # let the background threads finish saving
    while any(t.name != 'MainThread' for t in threading.enumerate() if t.is_alive() and t.daemon):
        time.sleep(0.1)
    print(f'tables are in {CACHE_DIR}', file=sys.stderr)
