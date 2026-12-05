"""
Runs on the machine with the camera. Replacement for detector_camera.py.

Differences from the old capture:
  * waits for the pi to confirm each LED is lit (needs detection/server.py on the pi)
    instead of sleeping a fixed 0.2s
  * throws away frames OpenCV has buffered, so the saved frame is taken after the LED
    changed, not before
  * takes an all-off frame first (dark.png) and checks every frame as it goes: if no new
    light appeared, or the frame looks the same as the previous LED's, it retakes it
  * never deletes images: it refuses to write into a view folder that already has frames,
    and when re-shooting (--only / --overwrite) the old frame is moved to <view>/replaced/

Usage:
    python -m detection.capture captures/2026 x             # front
    python -m detection.capture captures/2026 y             # rotate a quarter turn
    python -m detection.capture captures/2026 x_reverse     # another quarter turn
    python -m detection.capture captures/2026 y_reverse     # and another

    # after each view it prints the LEDs worth re-shooting. Before rotating the tree:
    python -m detection.capture captures/2026 x --only 20,40,64-66

A preview window opens first; aim the camera, then focus the window and press q.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import sys
import time

import cv2
import numpy as np
from websocket import create_connection

from . import imageproc

DEFAULT_HOST = 'jesseraspberrypi.local'  # same host make deploy uses
VIEWS = ('x', 'y', 'x_reverse', 'y_reverse')

# frame checks
SAME_AS_PREVIOUS_CORRELATION = 0.97  # above this, the frame shows the previous LED again
                                     # (adjacent LEDs close together can reach ~0.9)
NOT_LIT_FRACTION = 0.25              # peak below this fraction of the usual peak = nothing lit
MIN_PEAK = 15.0                      # absolute floor before a usual peak is known


def parse_indices(spec: str) -> list[int]:
    out = []
    for part in spec.split(','):
        part = part.strip()
        if not part:
            continue
        if '-' in part:
            a, b = part.split('-')
            out.extend(range(int(a), int(b) + 1))
        else:
            out.append(int(part))
    return sorted(set(out))


class Tree:
    """Websocket client for detection/server.py."""

    def __init__(self, host: str, port: int, timeout: float = 5.0):
        self.url = f'ws://{host}:{port}'
        self.timeout = timeout
        self.ws = None

    def _connect(self):
        self.ws = create_connection(self.url, timeout=self.timeout)

    def send(self, message: str):
        for attempt in range(3):
            try:
                if self.ws is None:
                    self._connect()
                self.ws.send(message)
                reply = self.ws.recv()
                if reply != f'ok {message}':
                    raise RuntimeError(f'pi replied {reply!r} to {message!r}')
                return
            except Exception as e:  # websocket-client raises a variety of types
                print(f'  websocket problem ({e}), reconnecting', file=sys.stderr)
                self.close()
                time.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f'could not get the pi to do {message!r}; is detection/server.py running?')

    def close(self):
        if self.ws is not None:
            try:
                self.ws.close()
            except Exception:
                pass
        self.ws = None


class Camera:
    def __init__(self, index: int, flush: int, settle: float):
        self.cam = cv2.VideoCapture(index)
        if not self.cam.isOpened():
            raise RuntimeError(f'could not open camera {index}')
        # ignored by some backends (e.g. macOS), which is why we also flush frames
        self.cam.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        self.flush = flush
        self.settle = settle

    def preview(self):
        print('Aim the camera at the tree, then focus the preview window and press q.')
        while True:
            ok, frame = self.cam.read()
            if ok:
                cv2.imshow('aim camera, q to start', frame)
            if cv2.waitKey(1) & 0xFF == ord('q'):
                break
        cv2.destroyAllWindows()
        cv2.waitKey(1)

    def try_lock_exposure(self):
        """Best effort: stop auto exposure from changing brightness between frames."""
        current = self.cam.get(cv2.CAP_PROP_EXPOSURE)
        ok = self.cam.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25) and self.cam.set(cv2.CAP_PROP_EXPOSURE, current)
        if not ok:
            print('Note: this camera/backend would not lock exposure; frames are checked anyway.')

    def fresh_frame(self) -> np.ndarray:
        """A frame captured after this call started (older buffered frames are discarded)."""
        time.sleep(self.settle)
        for _ in range(self.flush):
            self.cam.grab()
        ok, frame = self.cam.read()
        if not ok:
            raise RuntimeError('camera read failed')
        return frame

    def release(self):
        self.cam.release()


def save_frame(frame: np.ndarray, path: str, replaced_dir: str):
    if os.path.exists(path):
        os.makedirs(replaced_dir, exist_ok=True)
        stem = os.path.splitext(os.path.basename(path))[0]
        shutil.move(path, os.path.join(replaced_dir, f'{stem}_{time.strftime("%Y%m%d-%H%M%S")}.png'))
    # write to a temp name first so an interrupted run never leaves a half-written png
    tmp = path + '.partial.png'
    cv2.imwrite(tmp, frame)
    os.replace(tmp, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('out_dir', help='capture folder, e.g. captures/2026 (one subfolder per view)')
    parser.add_argument('view', choices=VIEWS)
    parser.add_argument('--count', type=int, default=300, help='number of LEDs')
    parser.add_argument('--only', help='re-shoot just these LEDs, e.g. "20,40,64-66"')
    parser.add_argument('--overwrite', action='store_true',
                        help='re-shoot every LED in a view that already has frames (old frames are kept in replaced/)')
    parser.add_argument('--host', default=DEFAULT_HOST)
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--camera', type=int, default=0)
    parser.add_argument('--settle', type=float, default=0.05, help='seconds to wait after the pi confirms')
    parser.add_argument('--flush', type=int, default=4, help='buffered frames to throw away before each grab')
    parser.add_argument('--retries', type=int, default=3, help='retakes for a frame that fails its check')
    parser.add_argument('--no-preview', action='store_true')
    args = parser.parse_args()

    view_dir = os.path.join(args.out_dir, args.view)
    replaced_dir = os.path.join(view_dir, 'replaced')
    os.makedirs(view_dir, exist_ok=True)
    existing = imageproc.frame_paths(view_dir)
    if existing and not (args.only or args.overwrite):
        sys.exit(f'{view_dir} already has {len(existing)} frames. Use --only to re-shoot some LEDs, '
                 f'--overwrite to redo them all (old frames are moved to {replaced_dir}), or pick another folder.')

    indices = parse_indices(args.only) if args.only else list(range(args.count))

    tree = Tree(args.host, args.port)
    cam = Camera(args.camera, args.flush, args.settle)
    log_path = os.path.join(view_dir, 'capture_log.jsonl')
    try:
        if not args.no_preview:
            cam.preview()
        cam.try_lock_exposure()

        # background: everything off. Taken fresh each run so it matches current lighting.
        tree.send('off')
        dark_frame = cam.fresh_frame()
        save_frame(dark_frame, os.path.join(view_dir, 'dark.png'), replaced_dir)
        dark = imageproc.gray_from_bgr(dark_frame).astype(np.float32)

        peaks: list[float] = []
        prev_sig = None
        prev_index = None
        problems = {}
        with open(log_path, 'a') as log:
            for i in indices:
                attempts = []
                for attempt in range(args.retries + 1):
                    tree.send(str(i))
                    frame = cam.fresh_frame()
                    sig = imageproc.signal_image(imageproc.gray_from_bgr(frame), dark)
                    peak = float(sig.max())
                    usual = statistics.median(peaks) if len(peaks) >= 10 else None
                    lit = peak >= (NOT_LIT_FRACTION * usual if usual else MIN_PEAK)
                    same_as_prev = (prev_sig is not None and prev_index == i - 1 and lit
                                    and imageproc.correlation(sig, prev_sig) > SAME_AS_PREVIOUS_CORRELATION)
                    status = 'ok' if lit and not same_as_prev else ('same_as_previous' if same_as_prev else 'not_lit')
                    attempts.append(status)
                    if status == 'ok':
                        break
                    # give the camera a little longer before the retake
                    time.sleep(0.2 * (attempt + 1))
                save_frame(frame, os.path.join(view_dir, f'{i}.png'), replaced_dir)
                if status == 'ok':
                    peaks.append(peak)
                else:
                    problems[i] = status
                prev_sig, prev_index = sig, i
                log.write(json.dumps({'time': time.time(), 'index': i, 'attempts': attempts, 'peak': peak}) + '\n')
                print(f'{i}: {status}' + (f' after {len(attempts)} tries' if len(attempts) > 1 else ''))
        tree.send('off')
    finally:
        tree.close()
        cam.release()

    print()
    if problems:
        # not_lit after retries is usually an LED hidden behind branches from this side,
        # which is fine: the other views cover it. same_as_previous is a timing problem.
        print('Still failing after retries:')
        for status in ('same_as_previous', 'not_lit'):
            idx = [i for i, s in problems.items() if s == status]
            if idx:
                print(f'  {status}: {",".join(map(str, idx))}')
    print(f'Next: python -m detection.check_view {view_dir}   (before rotating the tree)')


if __name__ == '__main__':
    main()
