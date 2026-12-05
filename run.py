import time
import signal
import numpy as np
import matplotlib.colors
from helpers import load_coords, get_effect, parse_args
from BaseEffect import ColorMode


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


def main():
    args = parse_args()
    coords = load_coords(args.coords_file)
    Effect = get_effect(args.effect)
    if args.test:
        from TestTree import TestTree
        tree = TestTree(coords)
    else:
        from LEDTree import LEDTree
        tree = LEDTree(coords)

    def sigint_handler(sig, frame):
        tree.off()
        print('Goodbye!')
        exit(0)

    signal.signal(signal.SIGINT, sigint_handler)
    effect = Effect(coords)

    # Each frame has a deadline one frame period after the previous one. Sleeping until
    # the deadline (rather than for "period minus however long the last frame took")
    # keeps the rate steady, and work time is absorbed automatically. max_fps is read
    # every frame because rotate changes it when it switches effects.
    next_frame = time.monotonic()
    stats_start, stats_frames = next_frame, 0
    for frame in effect:
        tree.render_frame(to_rgb(frame, effect.color_mode))
        next_frame += 1 / effect.max_fps
        now = time.monotonic()
        if next_frame > now:
            time.sleep(next_frame - now)
        else:
            # running behind (effect or LED update slower than max_fps): carry on from
            # now instead of rushing extra frames out to catch up
            next_frame = now

        if args.show_fps:
            stats_frames += 1
            elapsed = time.monotonic() - stats_start
            if elapsed >= 5:
                print(f'{stats_frames / elapsed:.1f} fps (target {effect.max_fps})')
                stats_start, stats_frames = time.monotonic(), 0


if __name__ == '__main__':
    main()
