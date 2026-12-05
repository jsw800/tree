import argparse
from . import available_effects

def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument('-t', '--test', action='store_true', help='Run in test mode (using point cloud viewer, requires open3d)')
    parser.add_argument('--show-fps', action='store_true', help='Print the achieved frame rate every 5 seconds')
    parser.add_argument('coords_file', help='Path to a csv containing coords of the output tree')
    parser.add_argument('effect', help='Name of the effect to run, (one of ' + ', '.join(available_effects()) + ')')
    return parser.parse_args()
