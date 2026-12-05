"""
Detect 3D LED positions from captured images. Replacement for detector.py (left as it was).

    python -m detection.detect images coords/2026_tree.csv --report reports/2026

images/ must contain x, y, x_reverse and y_reverse folders of numbered frames (0.png,
1.png, ...). Only reads the images; writes the CSV and, with --report, a folder with:
    summary.txt  counts, frames to re-shoot per view, LEDs worth checking on the tree
    leds.csv     every LED with its status and notes
    plot.html    3D plot, flagged LEDs highlighted (hover for notes)
    overlays/    with --overlays: the four views of each flagged LED
Refuses to overwrite an existing CSV unless --force.
"""
import argparse
import os
import sys
import time

import numpy as np

from . import fuse, view
from .normalize import normalize
from .report import write_report

VIEWS = ('x', 'x_reverse', 'y', 'y_reverse')


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('images_root', help='folder holding the x, y, x_reverse, y_reverse folders')
    parser.add_argument('out_csv')
    parser.add_argument('--report', help='folder to write the report to')
    parser.add_argument('--overlays', action='store_true', help='also save images of flagged LEDs (needs --report)')
    parser.add_argument('--count', type=int, help='number of LEDs (default: highest frame number + 1)')
    parser.add_argument('--max-step', type=float,
                        help='string-length limit between neighbouring LEDs in pixels (default: measured)')
    parser.add_argument('--cache', help='folder to cache per-view detection in (speeds up re-runs)')
    parser.add_argument('--no-shift-fix', action='store_true', help="don't relabel off-by-one camera timing")
    parser.add_argument('--force', action='store_true', help='overwrite out_csv if it exists')
    args = parser.parse_args()

    if os.path.exists(args.out_csv) and not args.force:
        sys.exit(f'{args.out_csv} exists; pick another name or pass --force')
    for v in VIEWS:
        if not os.path.isdir(os.path.join(args.images_root, v)):
            sys.exit(f'missing folder {os.path.join(args.images_root, v)}')

    views = {}
    for v in VIEWS:
        t = time.time()
        res = view.detect_view(os.path.join(args.images_root, v), v, args.count, args.cache)
        views[v] = view.track(res, args.max_step)
        seen = sum(c is not None for c in res.chosen.values())
        print(f'{v}: {seen}/{len(res.frames)} LEDs located ({time.time() - t:.0f}s)')
    count = args.count or max(len(r.frames) for r in views.values())

    fused = fuse.fuse(views, count, fix_shifts=not args.no_shift_fix)
    measured = np.array([s == 'measured' for s in fused.status])
    points = normalize(fused.points, measured if measured.sum() >= 10 else None)

    out_dir = os.path.dirname(os.path.abspath(args.out_csv))
    os.makedirs(out_dir, exist_ok=True)
    np.savetxt(args.out_csv, points, delimiter=',', fmt='%.6f')
    print(f'wrote {args.out_csv}: {fused.status.count("measured")} measured, '
          f'{fused.status.count("partial")} partly estimated, {fused.status.count("estimated")} estimated')

    if args.report:
        flagged = write_report(args.report, fused, points, views, args.images_root, args.overlays)
        print(f'report in {args.report} ({len(flagged)} LEDs worth a look)')


if __name__ == '__main__':
    main()
