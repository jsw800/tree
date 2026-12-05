"""
Check one freshly captured view before rotating the tree, and print what to re-shoot.

    python -m detection.check_view captures/2026/x
    # then, if it lists timing problems:
    python -m detection.capture captures/2026 x --only <the listed LEDs>

Only "repeat of previous frame" is a definite timing problem. "not visible" and
"rejected" from a single side are often just LEDs hidden behind branches, which the
other views cover; re-shooting them is cheap, so it doesn't hurt to try.
"""
import argparse
import os

from . import view


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('view_dir')
    parser.add_argument('--count', type=int)
    args = parser.parse_args()

    name = os.path.basename(os.path.normpath(args.view_dir))
    res = view.track(view.detect_view(args.view_dir, name, args.count))
    seen = sum(c is not None for c in res.chosen.values())
    print(f'{name}: {seen}/{len(res.frames)} LEDs located, string-length limit {res.max_step:.0f}px')
    lists = view.reshoot_list(res)
    if not lists:
        print('nothing to re-shoot')
        return
    for reason, idx in lists.items():
        print(f'  {reason} ({len(idx)}): {",".join(map(str, idx))}')
    retake = sorted(i for idx in lists.values() for i in idx)
    print(f'\nto re-shoot all of these:\n  python -m detection.capture {os.path.dirname(os.path.normpath(args.view_dir)) or "."} '
          f'{name} --only {",".join(map(str, retake))}')


if __name__ == '__main__':
    main()
