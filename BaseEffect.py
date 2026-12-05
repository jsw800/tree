"""
Effects, and how the runner drives them.

The runner calls effect.render(ctx) once per frame, where ctx.t is seconds since the
show started, and gets back colours in the effect's color_mode. There are two kinds of
effect behind that one call:

  BaseEffect   frame-based (every effect written before time-based ones existed).
               update() advances the effect by one frame; render() calls it whenever a
               frame is due at the effect's own max_fps and repeats the last frame in
               between. Speeds are "per frame".

  TimeEffect   time-based. render() calls update(ctx) on every frame with ctx.t and
               ctx.dt (seconds since this effect's previous frame), so speeds are per
               second and don't depend on the frame rate. Either:
                 * pure: colours computed from ctx.t alone, no state carried between
                   frames (see effects/wheel.py), or
                 * stepped: state moved forward by ctx.dt each frame (effects/snowfall.py)

max_fps is how often a frame is wanted: for a frame-based effect it also sets its speed,
for a time-based one only how smooth it looks.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, replace
from enum import Enum
import numpy as np
import matplotlib.colors


class ColorMode(Enum):
    RGB = 0
    HSV = 1


def to_rgb(frame, color_mode):
    """Effect output -> RGB in [0, 1], without touching the effect's own array.

    Out-of-range values would otherwise wrap around when the tree converts them to
    bytes (1.01 -> 1, -0.01 -> 253): hue wraps around the colour wheel, everything
    else is clipped.
    """
    frame = np.array(frame, dtype=np.float64)
    if color_mode == ColorMode.HSV:
        frame[:, 0] %= 1
        frame[:, 1:] = np.clip(frame[:, 1:], 0, 1)
        frame = matplotlib.colors.hsv_to_rgb(frame)
    return np.clip(frame, 0, 1)


# longest step a time-based effect is asked to take: after a hiccup, or when rotate
# brings an effect back after minutes, it continues smoothly instead of jumping
MAX_DT = 0.1


@dataclass(frozen=True)
class Context:
    """What an effect gets each frame. More (e.g. music features) can be added later
    without changing effects that don't use it."""
    t: float           # seconds since the show started
    dt: float = 0.0    # seconds since this effect's previous frame (time-based effects only)


class BaseEffect(ABC):
    """Frame-based effect: implement update(), which advances one frame."""

    def __init__(self, points):
        # Own copy: several effects shift or scale their points in place, which used to
        # change the coordinates for every other effect running in rotate. Copying 300
        # points once at startup costs nothing measurable.
        self.points = np.array(points, dtype=np.float64)
        self._measure_tree()
        self.colors = np.zeros((self.points.shape[0], 3))
        self.__started = False
        self.color_mode = ColorMode.RGB
        self.max_fps = 60
        self._next_due = None

    def render(self, ctx: Context):
        """Colours for time ctx.t, stepping the effect if its next frame is due.

        Half a frame period of slack, so an effect rendered at its own max_fps steps on
        every frame despite small timing jitter; when it falls behind (or comes back in
        rotate) it carries on from now rather than catching up.
        """
        period = 1 / self.max_fps
        if self._next_due is None or ctx.t >= self._next_due - period / 2:
            next(self)
            this_frame = ctx.t if self._next_due is None else self._next_due
            self._next_due = max(this_frame + period, ctx.t)
        return self.colors

    # stepping one frame at a time, as before: the first frame is the initial colours
    def __iter__(self):
        return self

    def __next__(self):
        if self.__started:
            self.update()
        self.__started = True
        return self.colors

    def _measure_tree(self):
        """Tree geometry, so effects don't have to assume how the coordinates are scaled.

        lo, hi      per-axis min and max of the points
        center      middle of the bounding box
        unit        half the tree's width. Express sizes and speeds as multiples of this and
                    an effect looks the same on any coordinates file (it is about 1 for
                    files normalized to [-1, 1])
        rel_height  per point: 0 at the lowest LED, 1 at the highest
        angle       per point: radians around the trunk, from the +X direction
        radius      per point: distance from the trunk in units (0 at the trunk, ~1 at the
                    widest branches)
        """
        p = self.points
        self.lo = p.min(axis=0)
        self.hi = p.max(axis=0)
        self.center = (self.lo + self.hi) / 2
        extent = self.hi - self.lo
        self.unit = max(extent[0], extent[1]) / 2 or 1.0
        self.rel_height = (p[:, 2] - self.lo[2]) / (extent[2] or 1.0)
        dx = p[:, 0] - self.center[0]
        dy = p[:, 1] - self.center[1]
        self.angle = np.arctan2(dy, dx)
        self.radius = np.hypot(dx, dy) / self.unit

    @abstractmethod
    def update(self):
        pass


class TimeEffect(BaseEffect):
    """Time-based effect: implement update(ctx), using ctx.t and/or ctx.dt (seconds)."""

    def __init__(self, points):
        super().__init__(points)
        self._last_t = None

    def render(self, ctx: Context):
        dt = 0.0 if self._last_t is None else min(max(ctx.t - self._last_t, 0.0), MAX_DT)
        self._last_t = ctx.t
        self.update(replace(ctx, dt=dt))
        return self.colors

    def __next__(self):
        raise TypeError(f'{type(self).__module__} is time-based: call render(ctx) instead of next()')

    @abstractmethod
    def update(self, ctx: Context):
        pass
