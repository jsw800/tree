import numpy as np


def load_coords(filename):
    """Read an (n, 3) array of x, y, z from a coordinates CSV (tolerates a byte-order mark)."""
    return np.loadtxt(filename, delimiter=',', encoding='utf-8-sig', ndmin=2)
