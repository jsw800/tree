"""
Re-center and re-scale a coordinates CSV, e.g. after fixing points by hand.
Replacement for the top-level renormalize.py (left as it was), which distorts the tree.

    python -m detection.renormalize coords/2025_tree.csv coords/2025_tree_renormalized.csv

Never writes over the input, and refuses to overwrite an existing output unless --force.
"""
import argparse
import os
import sys

import numpy as np

from .normalize import normalize


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('input_csv')
    parser.add_argument('output_csv')
    parser.add_argument('--force', action='store_true', help='overwrite output_csv if it exists')
    args = parser.parse_args()

    if os.path.abspath(args.input_csv) == os.path.abspath(args.output_csv):
        sys.exit('output must be a different file from the input')
    if os.path.exists(args.output_csv) and not args.force:
        sys.exit(f'{args.output_csv} exists; pick another name or pass --force')

    points = np.loadtxt(args.input_csv, delimiter=',', encoding='utf-8-sig', ndmin=2)
    np.savetxt(args.output_csv, normalize(points), delimiter=',', fmt='%.6f')
    print(f'wrote {len(points)} points to {args.output_csv}')


if __name__ == '__main__':
    main()
