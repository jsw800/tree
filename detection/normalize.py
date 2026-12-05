"""
Center and scale tree coordinates. Used by both detection and renormalize.

Same conventions as the old detector: X/Y roughly in [-1, 1], Z up from 0 at the
lowest LED. Differences from the old code:
  * one scale for all three axes, so the tree keeps its shape (the old renormalize.py
    stretched X and Y separately and scaled Z by the X/Y range ratio)
  * center and scale come from percentiles, not min/max, so a few stray points don't
    shift the whole tree off-center
"""
from __future__ import annotations

import numpy as np

# percentiles used as the "edges" of the tree in X/Y
EDGE_PERCENTILE = 1.0


def normalize(points: np.ndarray, use: np.ndarray | None = None) -> np.ndarray:
    """Return a centered, uniformly scaled copy of points (n, 3).

    use: optional boolean mask of points to compute the center/scale from (for example,
    only measured points). All points are transformed either way.
    """
    pts = np.asarray(points, dtype=np.float64)
    ref = pts if use is None else pts[use]
    lo = np.percentile(ref[:, :2], EDGE_PERCENTILE, axis=0)
    hi = np.percentile(ref[:, :2], 100 - EDGE_PERCENTILE, axis=0)
    center = (lo + hi) / 2
    half_width = float(np.max((hi - lo) / 2))
    if half_width <= 0:
        raise ValueError('points have no horizontal extent')
    out = pts.copy()
    out[:, :2] -= center
    out[:, 2] -= ref[:, 2].min()
    return out / half_width
