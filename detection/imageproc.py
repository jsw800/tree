"""Image helpers shared by capture (live checks) and detection."""
from __future__ import annotations

import os

import numpy as np
from PIL import Image
from scipy import ndimage

# Work on images shrunk by this factor (1920x1080 -> 960x540). Blob centroids are
# sub-pixel, so precision at full resolution is still around a pixel.
DOWNSAMPLE = 2
# Gaussian blur (in downsampled pixels) applied to the background-subtracted image.
# Suppresses single hot pixels; LEDs and their glow are much larger than this.
BLUR_SIGMA = 2.0
# Blobs are found on (blur BLUR_SIGMA) - (blur GLOW_SIGMA): a difference of Gaussians.
# A visible LED is a small bright point and survives this; an LED behind the tree only
# lights up the wall/branches as a broad glow, which this mostly cancels out.
GLOW_SIGMA = 10.0
# Two candidate blobs closer than this (downsampled px) are treated as one blob.
MIN_BLOB_SEPARATION = 12
# Radius (downsampled px) used for the weighted centroid of a blob.
CENTROID_RADIUS = 6


def load_gray(path: str, downsample: int = DOWNSAMPLE) -> np.ndarray:
    with Image.open(path) as im:
        im = im.convert('L')
        if downsample > 1:
            im = im.reduce(downsample)
        return np.asarray(im, dtype=np.uint8)


def gray_from_bgr(frame: np.ndarray, downsample: int = DOWNSAMPLE) -> np.ndarray:
    """Grayscale + downsample a frame straight from cv2 (BGR uint8)."""
    gray = frame.astype(np.float32).mean(2)
    if downsample > 1:
        h = gray.shape[0] // downsample * downsample
        w = gray.shape[1] // downsample * downsample
        gray = gray[:h, :w].reshape(h // downsample, downsample, w // downsample, downsample).mean((1, 3))
    return gray.astype(np.uint8)


def median_background(stack: np.ndarray, chunk_rows: int = 64) -> np.ndarray:
    """Per-pixel median over all frames of a view.

    Each LED is lit in only one frame, so the median is the scene with every LED off,
    including any constant light sources (which the old mean-based background only
    partly removed). Done in row chunks to keep memory down.
    """
    out = np.empty(stack.shape[1:], dtype=np.float32)
    for r in range(0, stack.shape[1], chunk_rows):
        out[r:r + chunk_rows] = np.median(stack[:, r:r + chunk_rows], axis=0)
    return out


def signal_image(gray: np.ndarray, background: np.ndarray) -> np.ndarray:
    """Background-subtracted, blurred brightness. LEDs show up as bright blobs."""
    diff = np.clip(gray.astype(np.float32) - background, 0, None)
    return ndimage.gaussian_filter(diff, BLUR_SIGMA)


def blob_image(gray: np.ndarray, background: np.ndarray) -> np.ndarray:
    """Point-like brightness: small blur minus large blur of the background-subtracted image."""
    diff = np.clip(gray.astype(np.float32) - background, 0, None)
    return ndimage.gaussian_filter(diff, BLUR_SIGMA) - ndimage.gaussian_filter(diff, GLOW_SIGMA)


def find_candidates(sig: np.ndarray, max_candidates: int = 4, floor: float = 0.0):
    """Return up to max_candidates blobs as (row, col, strength), brightest first.

    row/col are sub-pixel and in the downsampled frame.
    """
    peaks = (sig == ndimage.maximum_filter(sig, size=2 * MIN_BLOB_SEPARATION + 1)) & (sig > floor)
    rows, cols = np.nonzero(peaks)
    if len(rows) == 0:
        return []
    strengths = sig[rows, cols]
    order = np.argsort(strengths)[::-1]
    out = []
    for k in order:
        r, c, s = int(rows[k]), int(cols[k]), float(strengths[k])
        # plateaus can produce several equal maxima next to each other
        if any(abs(r - o[0]) < MIN_BLOB_SEPARATION and abs(c - o[1]) < MIN_BLOB_SEPARATION for o in out):
            continue
        cr, cc = _centroid(sig, r, c)
        out.append((cr, cc, s))
        if len(out) >= max_candidates:
            break
    return out


def _centroid(sig: np.ndarray, r: int, c: int):
    rad = CENTROID_RADIUS
    r0, r1 = max(0, r - rad), min(sig.shape[0], r + rad + 1)
    c0, c1 = max(0, c - rad), min(sig.shape[1], c + rad + 1)
    win = sig[r0:r1, c0:c1]
    # only the bright core, so a lopsided glow on the branches doesn't drag the centroid
    w = np.clip(win - 0.5 * sig[r, c], 0, None)
    total = w.sum()
    if total <= 0:
        return float(r), float(c)
    rr, cc = np.mgrid[r0:r1, c0:c1]
    return float((rr * w).sum() / total), float((cc * w).sum() / total)


def correlation(a: np.ndarray, b: np.ndarray) -> float:
    """Normalized correlation of two signal images (1.0 = same picture)."""
    a = a.ravel() - a.mean()
    b = b.ravel() - b.mean()
    denom = np.linalg.norm(a) * np.linalg.norm(b)
    return float(a @ b / denom) if denom > 0 else 0.0


def frame_paths(view_dir: str):
    """Numbered frames in a view directory, as {index: path}."""
    out = {}
    for name in os.listdir(view_dir):
        stem, ext = os.path.splitext(name)
        if ext.lower() == '.png' and stem.isdigit():
            out[int(stem)] = os.path.join(view_dir, name)
    return dict(sorted(out.items()))
