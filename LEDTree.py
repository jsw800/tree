from time import sleep
import numpy as np


class LEDTree(object):
    def __init__(self, points):
        import board
        import neopixel
        self.points = points
        self.num_pixels = len(points)
        self.neopixel = neopixel.NeoPixel(board.D18, self.num_pixels, auto_write=False, brightness=0.4, pixel_order=neopixel.RGB)
        self.off()
        sleep(1)


    def off(self):
        self.neopixel.fill((0, 0, 0))
        self.neopixel.show()

    def render_frame(self, colors):
        # clip again here so anything calling render_frame directly can't wrap around
        # (1.01 * 255 as a byte is 1, not 255)
        rgb = np.round(np.clip(colors, 0, 1) * 255).astype(np.uint8)
        self._set_rgb_pixels(rgb)

    def _set_rgb_pixels(self, pixels):
        # one slice assignment of plain int tuples instead of 300 separate assignments of
        # numpy arrays: far fewer Python calls per frame on the pi
        values = [tuple(p) for p in pixels[:self.num_pixels].tolist()]
        self.neopixel[:len(values)] = values
        self.neopixel.show()
