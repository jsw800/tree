"""
One camera view: find candidate blobs in each frame, label bad frames, then choose one
candidate (or "not seen") per LED by tracking along the string.

Positions are (row, col) in full-resolution image pixels; col is NOT mirrored here.
"""
from __future__ import annotations

import os
import pickle
from dataclasses import dataclass, field

import numpy as np

from . import imageproc

MAX_CANDIDATES = 4
# candidates weaker than this fraction of the view's typical peak are ignored
CANDIDATE_FLOOR_FRACTION = 0.12
# A frame showing the previous LED again (camera lag) matches the previous frame both in
# overall glow and in point-like detail. Neighbouring LEDs that sit close together can
# match the glow (~0.9) but differ in detail (blob correlation mostly 0.6-0.9), so both
# are required. Measured on the 2025 images: clear repeats were >= 0.94 on both.
REPEAT_CORRELATION = 0.95
REPEAT_BLOB_CORRELATION = 0.93
# candidate within this many full-res px of the previous frame's brightest blob is
# probably the previous LED still lit (frame caught mid-change)
NEAR_PREVIOUS_PX = 16

# tracking costs (unitless; only their relative sizes matter)
COST_NOT_SEEN = 1.5          # per LED left unassigned
COST_RANK = 1.0              # x (1 - strength / strongest in frame)
COST_WEAK = 1.0              # x how far below half the typical peak a candidate is
COST_NEAR_PREVIOUS = 1.5     # candidate sits where the previous LED was
COST_OVER_LIMIT = 6.0        # x (excess distance / max step), on top of a flat
COST_OVER_LIMIT_FLAT = 2.0   # penalty for any step past the string-length limit
COST_DISTANCE = 0.1          # x (distance / allowed distance): mild preference for short steps
STEP_SLACK = 1.6             # max step = this x 75th percentile of clean steps (a high percentile
                             # is thrown off by a single wrong-but-clean-looking detection)


@dataclass
class Frame:
    index: int
    peak: float
    candidates: list            # [(row, col, strength, near_prev)], brightest first
    status: str = 'lit'         # lit | not_visible | repeat | missing_file
    corr_prev: float = 0.0


@dataclass
class ViewResult:
    name: str
    width: int
    height: int
    frames: dict                # index -> Frame
    max_step: float = 0.0       # string-length limit between consecutive LEDs, px
    typical_peak: float = 0.0   # median brightest-blob strength over the view
    chosen: dict = field(default_factory=dict)   # index -> (row, col, strength) or None
    notes: dict = field(default_factory=dict)    # index -> short reason


def detect_view(view_dir: str, name: str, count: int | None = None, cache_dir: str | None = None) -> ViewResult:
    """Find candidate blobs in every frame of one view and label bad frames."""
    cache_path = None
    if cache_dir:
        cache_path = os.path.join(cache_dir, f'{name}_candidates.pkl')
        if os.path.exists(cache_path):
            with open(cache_path, 'rb') as f:
                return pickle.load(f)

    paths = imageproc.frame_paths(view_dir)
    if not paths:
        raise FileNotFoundError(f'no numbered .png frames in {view_dir}')
    if count is None:
        count = max(paths) + 1
    ds = imageproc.DOWNSAMPLE

    first = imageproc.load_gray(next(iter(paths.values())))
    stack = np.empty((len(paths),) + first.shape, dtype=np.uint8)
    for k, p in enumerate(paths.values()):
        stack[k] = imageproc.load_gray(p)
    background = imageproc.median_background(stack)
    pos = {idx: k for k, idx in enumerate(paths)}

    # sigs: plain blurred difference, used to compare whole frames (repeat check)
    # blobs: point-like part only, used to find the LED itself
    sigs, blobs, peaks = {}, {}, {}
    for idx, k in pos.items():
        sigs[idx] = imageproc.signal_image(stack[k], background)
        blobs[idx] = imageproc.blob_image(stack[k], background)
        peaks[idx] = float(blobs[idx].max())
    typical = float(np.median(list(peaks.values())))
    floor = CANDIDATE_FLOOR_FRACTION * typical

    frames = {}
    for i in range(count):
        if i not in sigs:
            frames[i] = Frame(i, 0.0, [], 'missing_file')
            continue
        cands = imageproc.find_candidates(blobs[i], MAX_CANDIDATES, floor)
        frames[i] = Frame(i, peaks[i], [(r * ds, c * ds, s, False) for r, c, s in cands])
        if not cands:
            frames[i].status = 'not_visible'

    # timing problems: compare with the previous frame
    for i in range(1, count):
        cur, prev = frames[i], frames[i - 1]
        if cur.status != 'lit' or prev.status not in ('lit', 'repeat'):
            continue
        cur.corr_prev = imageproc.correlation(sigs[i], sigs[i - 1])
        if (cur.corr_prev > REPEAT_CORRELATION
                and imageproc.correlation(blobs[i], blobs[i - 1]) > REPEAT_BLOB_CORRELATION):
            # same picture as the previous LED: this LED was never photographed
            cur.status = 'repeat'
            continue
        pr, pc = prev.candidates[0][:2]
        cur.candidates = [(r, c, s, bool(np.hypot(r - pr, c - pc) < NEAR_PREVIOUS_PX))
                          for r, c, s, _ in cur.candidates]

    height, width = (first.shape[0] * ds, first.shape[1] * ds)
    result = ViewResult(name, width, height, frames, typical_peak=typical)
    if cache_path:
        os.makedirs(cache_dir, exist_ok=True)
        with open(cache_path, 'wb') as f:
            pickle.dump(result, f)
    return result


def usable(frame: Frame):
    return frame.candidates if frame.status == 'lit' else []


def estimate_max_step(view: ViewResult) -> float:
    """String-length limit in px, from consecutive LEDs that each have one clear blob."""
    def clear(f):
        c = usable(f)
        return len(c) > 0 and (len(c) == 1 or c[1][2] < 0.5 * c[0][2]) and not c[0][3]

    steps = []
    for i in range(1, len(view.frames)):
        a, b = view.frames[i - 1], view.frames[i]
        if clear(a) and clear(b):
            steps.append(np.hypot(a.candidates[0][0] - b.candidates[0][0], a.candidates[0][1] - b.candidates[0][1]))
    if len(steps) < 10:
        raise RuntimeError(f'view {view.name}: too few clear frames to estimate LED spacing; pass max_step')
    return float(np.percentile(steps, 75) * STEP_SLACK)


def track(view: ViewResult, max_step: float | None = None) -> ViewResult:
    """Pick one candidate (or none) per LED, keeping consecutive LEDs within reach.

    Dynamic programming over "last LED that was seen": a step from LED i to LED j skips
    j-i-1 LEDs (each costs COST_NOT_SEEN) and may cover at most (j-i) * max_step. An LED
    hidden behind branches or lost to a timing problem is left unassigned rather than
    forced onto a reflection.
    """
    view.max_step = max_step or estimate_max_step(view)
    n = len(view.frames)
    typical = view.typical_peak

    # per LED: candidate positions and emission costs
    pos, emit = [], []
    for i in range(n):
        cands = usable(view.frames[i])
        if not cands:
            pos.append(np.zeros((0, 2)))
            emit.append(np.zeros(0))
            continue
        top = cands[0][2]
        p = np.array([[c[0], c[1]] for c in cands])
        e = np.array([
            COST_RANK * (1 - s / top)
            + COST_WEAK * max(0.0, 1 - s / (0.5 * typical))
            + (COST_NEAR_PREVIOUS if near else 0.0)
            for _, _, s, near in cands
        ])
        pos.append(p)
        emit.append(e)

    # best[j][b]: cheapest assignment of LEDs 0..j where LED j is candidate b
    best = [None] * n
    back = [None] * n
    for j in range(n):
        if len(emit[j]) == 0:
            continue
        # start here: all earlier LEDs unseen
        cost = np.full(len(emit[j]), j * COST_NOT_SEEN)
        arg = [None] * len(emit[j])
        for i in range(j):
            if best[i] is None:
                continue
            gap = j - i
            allowed = gap * view.max_step
            d = np.linalg.norm(pos[i][:, None, :] - pos[j][None, :, :], axis=2)  # (a, b)
            over = np.clip(d - allowed, 0, None)
            trans = (COST_DISTANCE * d / allowed
                     + np.where(over > 0, COST_OVER_LIMIT_FLAT + COST_OVER_LIMIT * over / view.max_step, 0.0))
            total = best[i][:, None] + trans + (gap - 1) * COST_NOT_SEEN
            a = total.argmin(0)
            t = total[a, np.arange(len(a))]
            better = t < cost
            cost = np.where(better, t, cost)
            for b in np.nonzero(better)[0]:
                arg[b] = (i, int(a[b]))
        best[j] = cost + emit[j]
        back[j] = arg

    # end: everything after the last seen LED is unseen
    end_best, end_state = (n * COST_NOT_SEEN, None)
    for j in range(n):
        if best[j] is None:
            continue
        b = int(best[j].argmin())
        c = best[j][b] + (n - 1 - j) * COST_NOT_SEEN
        if c < end_best:
            end_best, end_state = c, (j, b)

    view.chosen = {i: None for i in range(n)}
    state = end_state
    while state is not None:
        j, b = state
        r, c = pos[j][b]
        view.chosen[j] = (float(r), float(c), float(view.frames[j].candidates[b][2]))
        if b != 0:
            view.notes[j] = f'picked blob #{b + 1}'
        state = back[j][b]

    for i in range(n):
        f = view.frames[i]
        if view.chosen[i] is None:
            view.notes[i] = {'lit': 'rejected (no blob fits the string)', 'not_visible': 'not visible',
                             'repeat': 'repeat of previous frame', 'missing_file': 'no image'}[f.status]
    # flag steps that still break the limit (kept, but worth a look)
    last = None
    for i in range(n):
        if view.chosen[i] is None:
            continue
        if last is not None:
            d = np.hypot(view.chosen[i][0] - view.chosen[last][0], view.chosen[i][1] - view.chosen[last][1])
            if d > (i - last) * view.max_step:
                view.notes[i] = (view.notes.get(i, '') + f'; {d:.0f}px from LED {last}').lstrip('; ')
        last = i
    return view


def reshoot_list(view: ViewResult):
    """LEDs worth re-photographing from this view, grouped by reason."""
    out = {'repeat of previous frame': [], 'not visible': [], 'rejected (no blob fits the string)': [], 'no image': []}
    for i, note in view.notes.items():
        if view.chosen.get(i) is None and note in out:
            out[note].append(i)
    return {k: sorted(v) for k, v in out.items() if v}
