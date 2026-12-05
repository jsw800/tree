"""
Combine the four tracked views into one 3D point per LED.

Views and what they measure (orthographic, perspective ignored on purpose):
    x, x_reverse : horizontal -> X, vertical -> Z
    y, y_reverse : horizontal -> Y, vertical -> Z
The reverse views are mirrored so their horizontal axis points the same way as their
partner's. Output axes match the old detector: X from the x view, Y from the y view,
Z up.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .view import ViewResult

PARTNER = {'x': 'x_reverse', 'x_reverse': 'x', 'y': 'y_reverse', 'y_reverse': 'y'}
AXIS = {'x': 0, 'x_reverse': 0, 'y': 1, 'y_reverse': 1}

# off-by-one detection
SHIFT_SWITCH_COST = 3.0      # cost of starting/ending a shifted stretch
SHIFT_PRIOR = 0.05           # per-frame cost of any shift (so "no shift" wins ties)
SHIFT_CAP = 2.0              # per-frame mismatch cost is capped (one bad detection can't dominate)
MIN_SHIFT_RUN = 4            # shorter shifted stretches are ignored
BLAME_RATIO = 1.3            # with no repeated frame to go on, a view is only blamed for a
                             # shift if it fits the other pair this much worse than its partner

# fusion
AGREE_FRACTION = 1.0         # opposite views agree on a coordinate if within this x max step.
                             # Perspective alone makes opposite views differ by up to ~100px
                             # for LEDs near the edge; averaging the two cancels most of it.
OUTLIER_FRACTION = 1.5       # a fused point further than this x max step from both
                             # neighbours (per LED of gap) is treated as wrong


@dataclass
class Fused:
    points: np.ndarray                   # (n, 3) X, Y, Z in image pixels (Z up)
    status: list                         # per LED: measured | partial | estimated
    notes: list                          # per LED: list of short strings
    used: list                           # per LED: views used
    max_step: float
    shifts: dict = field(default_factory=dict)  # view -> [(start, end, shift)]


def _arrays(view: ViewResult, n: int, mirror: bool = True):
    r = np.full(n, np.nan)
    c = np.full(n, np.nan)
    for i, p in view.chosen.items():
        if p is not None and i < n:
            r[i], c[i] = p[0], p[1]
    if mirror and view.name.endswith('_reverse'):
        c = (view.width - 1) - c
    return r, c


def _robust_fit(target, source):
    """scale, offset so that scale * source + offset ~ target, ignoring outliers."""
    m = ~np.isnan(target) & ~np.isnan(source)
    t, s = target[m], source[m]
    if len(t) < 10:
        return 1.0, float(np.median(t - s)) if len(t) else 0.0
    keep = np.ones(len(t), bool)
    scale, offset = 1.0, float(np.median(t - s))
    for _ in range(5):
        A = np.column_stack([s[keep], np.ones(keep.sum())])
        scale, offset = np.linalg.lstsq(A, t[keep], rcond=None)[0]
        res = np.abs(t - (scale * s + offset))
        keep = res < 2.5 * np.median(res) + 1
    return float(scale), float(offset)


def align(R: dict, C: dict):
    """Scale and shift each view to line up with the others (in place).

    Fits a scale too, because the camera rarely ends up at exactly the same distance
    after the tree is rotated (2025: about 3% difference between views).
    """
    for rev, base in (('x_reverse', 'x'), ('y_reverse', 'y')):
        a, b = _robust_fit(C[base], C[rev])
        C[rev] = a * C[rev] + b
    for v in ('x_reverse', 'y', 'y_reverse'):
        a, b = _robust_fit(R['x'], R[v])
        R[v] = a * R[v] + b


def _shift_costs(R, C, v, step):
    """cost[i, k]: how badly frame i of view v fits LED i + (k - 1) of its partner view.

    Compares the step from the previous frame to this one, not the positions
    themselves: opposite views disagree by up to ~100px from perspective, about the
    distance between neighbouring LEDs, but that error changes little from one LED to
    the next, so it cancels out of the step. Falls back to positions when the previous
    frame is missing.
    """
    n = len(R[v])
    p = PARTNER[v]
    cost = np.zeros((n, 3))
    for k, s in enumerate((-1, 0, 1)):
        for i in range(n):
            j = i + s
            if np.isnan(R[v][i]):
                continue
            if not 0 <= j < n or np.isnan(R[p][j]):
                continue  # no evidence either way
            if i > 0 and j > 0 and not np.isnan(R[v][i - 1]) and not np.isnan(R[p][j - 1]):
                dv = (R[v][i] - R[v][i - 1], C[v][i] - C[v][i - 1])
                dp = (R[p][j] - R[p][j - 1], C[p][j] - C[p][j - 1])
                d = np.hypot(dv[0] - dp[0], dv[1] - dp[1]) / step
            else:
                d = np.hypot(R[v][i] - R[p][j], C[v][i] - C[p][j]) / step
            cost[i, k] = min(d, SHIFT_CAP)
        if s != 0:
            cost[:, k] += SHIFT_PRIOR
    return cost


def _best_shift_path(cost):
    n = cost.shape[0]
    switch = SHIFT_SWITCH_COST * (1 - np.eye(3))
    total = cost[0] + np.array([SHIFT_SWITCH_COST, 0, SHIFT_SWITCH_COST])
    back = np.zeros((n, 3), dtype=int)
    for i in range(1, n):
        cand = total[:, None] + switch
        back[i] = cand.argmin(0)
        total = cand.min(0) + cost[i]
    k = int(total.argmin())
    path = np.zeros(n, dtype=int)
    for i in range(n - 1, -1, -1):
        path[i] = k
        k = back[i, k]
    return path - 1  # -1, 0, +1


def find_shifts(R, C, step, views: dict):
    """Find stretches where one view is off by one LED relative to its partner.

    A camera that lags shows LED i-1 in frame i. Within a pair (x / x_reverse), a
    stretch where one view fits the other better shifted by one is a timing problem in
    one of them. Which one: the one whose heights fit the other pair clearly worse,
    or failing that, the one that repeated a frame where the stretch starts (a lag
    starts with the camera repeating a frame). Returns ({view: [(start, end, shift)]}, [(v, p, start, end)]);
    the second list holds stretches where it could not tell which view is off.
    """
    found, unresolved = {}, []
    for v, p in (('x', 'x_reverse'), ('y', 'y_reverse')):
        path = _best_shift_path(_shift_costs(R, C, v, step))
        i, n = 0, len(path)
        while i < n:
            if path[i] == 0:
                i += 1
                continue
            s, j = path[i], i
            while j < n and path[j] == s:
                j += 1
            if j - i >= MIN_SHIFT_RUN:
                # path says: frame t of v matches LED t+s of p. Either v lags/leads, or p does.
                def repeat_near(name, start):
                    return any(views[name].frames[t].status == 'repeat' for t in range(max(0, start - 2), start + 3)
                               if t in views[name].frames)
                guess = _guess_by_height(R, v, p, i, j, s)
                if guess is None:
                    # heights can't tell: fall back to which view repeated a frame where
                    # the stretch starts (a lagging camera starts by repeating a frame)
                    if repeat_near(v, i) and not repeat_near(p, i):
                        guess = (v, s)
                    elif repeat_near(p, i) and not repeat_near(v, i):
                        guess = (p, -s)
                if guess is None:
                    unresolved.append((v, p, i, j))
                    i = j
                    continue
                culprit, shift = guess
                found.setdefault(culprit, []).append((i, j, int(shift)))
            i = j
    return found, unresolved


def _guess_by_height(R, v, p, start, end, s):
    """Which of v / p is the shifted one, judged by the other pair of views.

    Only heights are comparable across pairs. Like the shift search, this compares the
    height change from one frame to the next, which cancels small alignment errors.
    Returns (view, shift) or None when the two are too close to call.
    """
    others = [o for o in R if o not in (v, p)]
    def mismatch(name):
        diffs = []
        for t in range(max(start, 1), end):
            if np.isnan(R[name][t]) or np.isnan(R[name][t - 1]):
                continue
            dz = [R[o][t] - R[o][t - 1] for o in others if not np.isnan(R[o][t]) and not np.isnan(R[o][t - 1])]
            if dz:
                diffs.append(abs((R[name][t] - R[name][t - 1]) - np.median(dz)))
        return float(np.mean(diffs)) if len(diffs) >= 3 else np.nan
    mv, mp = mismatch(v), mismatch(p)
    if np.isnan(mv) or np.isnan(mp):
        return None
    if mv > BLAME_RATIO * mp:
        return v, s
    if mp > BLAME_RATIO * mv:
        return p, -s
    return None


def apply_shifts(R, C, shifts):
    """Relabel shifted stretches: frame t of a view shifted by s shows LED t+s."""
    for v, runs in shifts.items():
        r_new, c_new = R[v].copy(), C[v].copy()
        for start, end, s in runs:
            r_new[start:end] = np.nan
            c_new[start:end] = np.nan
            for t in range(start, end):
                j = t + s
                if 0 <= j < len(r_new):
                    r_new[j], c_new[j] = R[v][t], C[v][t]
        R[v], C[v] = r_new, c_new


def _interp_missing(values: np.ndarray) -> np.ndarray:
    idx = np.arange(len(values))
    ok = ~np.isnan(values)
    if ok.sum() == 0:
        return np.zeros_like(values)
    return np.interp(idx, idx[ok], values[ok])


def _drop_fixed_spots(R, C, raw, step, notes):
    """Ignore detections of things that don't turn with the tree.

    A lamp, a box next to the tree, a reflection on the floor, or LEDs on the lead
    before it reaches the tree stay at the same place in the raw image while the tree
    is rotated. A real LED can only do that if it sits on the tree's axis, so a spot
    that stays put away from the axis, in two opposite views or in three or more views,
    is not where the LED is. (2025: LEDs 0-6 at the bottom right of every view.)
    """
    names = list(R)
    axis_col = {v: float(np.nanmedian(raw[v])) for v in names}
    off_axis = lambda v, i: abs(raw[v][i] - axis_col[v]) > step
    near = lambda v, w, i: np.hypot(R[v][i] - R[w][i], raw[v][i] - raw[w][i]) < step
    for i in range(len(R['x'])):
        seen = [v for v in names if not np.isnan(raw[v][i])]
        drop = set()
        for v in seen:
            group = [w for w in seen if near(v, w, i)]
            if not all(off_axis(w, i) for w in group):
                continue
            opposite = any(PARTNER[v] == w for w in group)
            if len(group) >= 3 or (opposite and abs(C[v][i] - C[PARTNER[v]][i]) > AGREE_FRACTION * step):
                drop.update(group)
        if drop:
            for v in drop:
                R[v][i] = C[v][i] = np.nan
            notes[i].append(f'{"/".join(sorted(drop))} see a spot that does not turn with the tree; ignored')


def fuse(views: dict, n: int | None = None, fix_shifts: bool = True) -> Fused:
    names = ('x', 'x_reverse', 'y', 'y_reverse')
    missing = [v for v in names if v not in views]
    if missing:
        raise ValueError(f'missing views: {missing}')
    if n is None:
        n = len(views['x'].frames)
    step = float(np.median([views[v].max_step for v in names]))

    R, C, raw = {}, {}, {}
    for v in names:
        R[v], C[v] = _arrays(views[v], n)
        raw[v] = _arrays(views[v], n, mirror=False)[1]
    align(R, C)

    shifts, unresolved = {}, []
    if fix_shifts:
        shifts, unresolved = find_shifts(R, C, step, views)
        if shifts:
            apply_shifts({v: R[v].copy() for v in names}, raw, shifts)
            apply_shifts(R, C, shifts)
            align(R, C)

    notes = [[] for _ in range(n)]
    for v, runs in shifts.items():
        for start, end, s in runs:
            for t in range(start, end):
                if 0 <= t + s < n:
                    notes[t + s].append(f'{v} frames off by {s:+d} here, relabelled')

    for v, p, start, end in unresolved:
        for t in range(start, end):
            notes[t].append(f'{v}/{p} look one LED apart here (camera timing?) but unclear which; not fixed')

    _drop_fixed_spots(R, C, raw, step, notes)

    # pass 1: horizontal coordinate per axis where the pair agrees
    H = np.full((n, 2), np.nan)   # X, Y
    chosen_views = [set() for _ in range(n)]
    conflicts = {0: [], 1: []}
    for axis, (a, b) in enumerate((('x', 'x_reverse'), ('y', 'y_reverse'))):
        for i in range(n):
            ca, cb = C[a][i], C[b][i]
            if np.isnan(ca) and np.isnan(cb):
                continue
            if np.isnan(cb) or np.isnan(ca):
                H[i, axis] = ca if np.isnan(cb) else cb
                chosen_views[i].add(a if np.isnan(cb) else b)
            elif abs(ca - cb) <= AGREE_FRACTION * step:
                H[i, axis] = (ca + cb) / 2
                chosen_views[i].update((a, b))
            else:
                conflicts[axis].append(i)

    # pass 2: settle disagreements with the string: pick the view closer to where the
    # neighbours (from pass 1) say this LED should be, using height too
    Zref = np.array([np.nanmedian([R[v][i] for v in names]) if any(not np.isnan(R[v][i]) for v in names)
                     else np.nan for i in range(n)])
    for axis, (a, b) in enumerate((('x', 'x_reverse'), ('y', 'y_reverse'))):
        ref = _interp_missing(H[:, axis])
        for i in conflicts[axis]:
            def miss(v):
                dz = abs(R[v][i] - Zref[i]) if not np.isnan(Zref[i]) else 0.0
                return abs(C[v][i] - ref[i]) + dz
            pick, drop = (a, b) if miss(a) <= miss(b) else (b, a)
            H[i, axis] = C[pick][i]
            chosen_views[i].add(pick)
            notes[i].append(f'{a}/{b} disagree by {abs(C[a][i] - C[b][i]):.0f}px, used {pick}')

    # height: median over the views that were used (or all available, if none chosen yet)
    Z = np.full(n, np.nan)
    for i in range(n):
        vs = chosen_views[i] or {v for v in names if not np.isnan(R[v][i])}
        zs = [R[v][i] for v in vs if not np.isnan(R[v][i])]
        if zs:
            Z[i] = np.median(zs)

    measured = ~np.isnan(np.column_stack([H, Z]))
    status = []
    for i in range(n):
        k = measured[i].sum()
        status.append('measured' if k == 3 else ('partial' if k > 0 else 'estimated'))
        if k < 3 and k > 0:
            notes[i].append('missing ' + '/'.join(ax for ax, m in zip('XYZ', measured[i]) if not m) + ', estimated from neighbours')
        if k == 0:
            notes[i].append('not seen in any view, estimated from neighbours')

    P = np.column_stack([_interp_missing(H[:, 0]), _interp_missing(H[:, 1]), _interp_missing(Z)])

    # clean up with the string-length limit in 3D: a point far from both neighbours is wrong
    for _ in range(3):
        changed = False
        good = np.array([s != 'estimated' for s in status])
        for i in range(n):
            if not good[i]:
                continue
            prev = next((j for j in range(i - 1, -1, -1) if good[j]), None)
            nxt = next((j for j in range(i + 1, n) if good[j]), None)
            if prev is None or nxt is None:
                continue
            dp = np.linalg.norm(P[i] - P[prev]) / ((i - prev) * step)
            dn = np.linalg.norm(P[i] - P[nxt]) / ((nxt - i) * step)
            dpn = np.linalg.norm(P[nxt] - P[prev]) / ((nxt - prev) * step)
            if dp > OUTLIER_FRACTION and dn > OUTLIER_FRACTION and dpn <= OUTLIER_FRACTION:
                t = (i - prev) / (nxt - prev)
                P[i] = P[prev] + t * (P[nxt] - P[prev])
                status[i] = 'estimated'
                notes[i].append('too far from both neighbours on the string, estimated from them')
                good[i] = False
                changed = True
        if not changed:
            break

    # image rows grow downward; Z should grow upward
    P[:, 2] = -P[:, 2]
    return Fused(P, status, notes, [sorted(s) for s in chosen_views], step, shifts)
