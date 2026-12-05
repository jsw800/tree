# 3D LED Tree

This project contains all the necessary code to detect the 3D coordinates of
addressable LEDs on a Christmas tree, and run 3D effects on the lights on your tree.

## Running effects

The main entrypoint for running effects is `run.py`. You can just provide the
coordinates CSV file and which effect to run like

```bash
python run.py coords.csv perlin
```

You can also supply a `-t` flag which signals to run the effect in a point cloud
viewer rather than on the actual LEDs (good for testing things out or doing
development without access to a full LED setup).

If you're running this on a real strand of LEDs on a raspberry pi, make sure to use
`sudo` (required by neopixel).

The perlin effects play back noise from tables that are computed once per coordinates
file and saved in `cache/noise/`. There's nothing to do for this: the first run builds
the table in the background while the effect plays (a few minutes on a pi, during which
frames can be a little uneven), and later runs load it. If you'd rather the pi never
builds one, build it on your laptop first and `make deploy` copies it over:

```bash
python -m helpers.noise coords/2025_tree.csv
```

## Contributing effects

If you want to contribute an effect, there's no need to get the whole LED + rpi + tree setup,
just use the `-t` flag described above to test your effect in a point cloud viewer
rather than on a real tree setup.

Each effect is a file in the `effects` directory which contains a class named `Effect`
that sets `self.colors` (one row per LED) in an `update` method. There are two kinds
(see `BaseEffect.py`):

- **Time-based** (extend `TimeEffect`, preferred for new effects): `update(ctx)` is
  called every frame with `ctx.t`, seconds since the show started, and `ctx.dt`,
  seconds since the effect's previous frame. Speeds are per second, so the effect
  looks the same whatever the frame rate. An effect can be *pure*, computing colors
  from `ctx.t` alone (`effects/wheel.py`), or *stepped*, moving its state forward by
  `ctx.dt` (`effects/snowfall.py`).
- **Frame-based** (extend `BaseEffect`, how the older effects work): `update()`
  advances one frame, and is called `max_fps` times a second, so speeds are per frame.

Either way you can set `self.max_fps` and change the color mode to be HSV or RGB
(default RGB). `self.unit` (half the tree's width), `self.lo`/`self.hi`/`self.center`
and the per-LED `self.rel_height`, `self.angle` and `self.radius` let you size things
relative to the tree instead of assuming a scale. I would recommend using HSV with a
saturation of 0.8-0.9 and a brightness of no more than 0.5 if you're doing dynamic
colors in any way.

Run with `--show-fps` to see whether the tree keeps up with an effect's frame rate.

## Setting up the whole tree

I'm not going to explain the wiring here, I am a software person and would do a bad
job of it, but there are tutorials to get WS2811 LED strands wired up to a raspberry
pi online. Once you have that done, string your LEDs on the tree and get your pi
up and running.

### Image Capture

To detect the 3D coordinates of each LED, we need to take images of the tree with
each individual light on. I am doing this from 4 separate directions and getting
consensus between those 4 directions to get higher confidence in the LEDs being
detected correctly.

The basic concept is to have a computer with an onboard camera connect to a websocket
server on the pi and tell it which light to turn on, then take a picture with each LED
on - then rotate the tree a quarter turn and rinse and repeat until you have all 4
sides. You will end up with 4 pictures for each LED you have, one for each direction.

On the pi:

```bash
sudo python -m detection.server --count 300
```

On the camera machine, one view at a time (a preview opens first; aim, then press q):

```bash
python -m detection.capture captures/2026 x
python -m detection.check_view captures/2026/x
```

Frame the whole tree with some margin, including the bottom: if the base is cut off,
the lowest LEDs can only be guessed. The capture waits for the pi to confirm each LED
is on, throws away stale buffered camera frames, and retakes any frame where no new
light appeared or the previous LED shows again. `check_view` then lists frames worth
re-shooting; do that *before* rotating the tree:

```bash
python -m detection.capture captures/2026 x --only 20,40,64
```

Then rotate a quarter turn and do `y`, then `x_reverse`, then `y_reverse`. Capture never
deletes images: it refuses to write into a view that already has frames, and re-shot
frames are moved to `<view>/replaced/`.

### Image processing and point detection

```bash
python -m detection.detect captures/2026 coords/2026_tree.csv --report reports/2026 --overlays
```

This takes a couple of minutes. For each view it finds the few brightest point-like
spots in each frame (broad glow from LEDs behind the tree is mostly ignored), marks
frames that repeat the previous LED, and then picks one spot per LED by following the
string: neighbouring LEDs can only be so far apart, so a spot far from where the
string says the LED must be is treated as a reflection and the LED is left "not seen"
in that view. The four views are then combined: opposite views are aligned and
averaged, disagreements are settled using the string and the LED's height, stretches
where one view is off by one LED (camera lag) are relabelled, spots that don't move
when the tree is rotated are ignored, and LEDs that couldn't be measured are placed
between their neighbours on the string.

The report folder has `summary.txt` (what to re-shoot, which LEDs to check on the
tree), `leds.csv`, `plot.html` (3D view with estimated LEDs highlighted) and, with
`--overlays`, the four camera views of each flagged LED.

The old `detector.py` / `detector_camera.py` / `detector_server.py` still work as before
(images in `images/`).

### Error correction

A few points may still be off. `summary.txt` lists the LEDs worth checking first. To
correct points by hand:

- Use the `simple_plane` effect in each axis to locate and mark lights that have incorrect coordinates. Viewing the points in the point cloud viewer by running any effect with the -t flag can also be a good way of finding these, since some points may lie very obviously outside of the tree in the point cloud viewer.
- For each marked point, use the `binary` effect to take down the index of the light in binary and convert to decimal.
- Use the `single` effect with the index you got to verify you have the right point
- Find that point in your coordinate CSV file
- Manually correct the coordinates. I find `simple_plane` to be useful here to tell what needs to be fixed (i.e. `simple_plane` with AXIS=0 would show you if the x value needs adjusting, and you can look at the x values of the light's neighbors compared to its actual location on the tree and determine what adjustments need to be made).

After correcting, re-center the points so effects stay centered on the tree:

```bash
python -m detection.renormalize <input_csv> <output_csv>
```

This uses one scale for all three axes, so the tree keeps its shape. (The older
`renormalize.py` scales X and Y separately and scales Z by the wrong factor.)

Once that's done, you should be good to go!

## Note On Dependencies

I'm sure there are much better ways of handling package management with python but I am inexperienced in
python so this is currently a bit of a mess. I'm using a virtualenv with python 3.9, and the following
libraries:

- numpy
- opencv (aka cv2)
- open3d (only needed if you're running in test mode/with the point cloud viewer)
  - Note: I had trouble installing this on a MacBook with an M2 processor with python >3.9, which is why I'm
    using python 3.9 and not any of the newer python versions.
- `rpi_ws281x` and `adafruit-circuitpython-neopixel` (only needed if you're running live on the raspberry pi)
- skikit-learn
- scipy and pillow (detection)
- `websocket-client` on the camera machine, `websockets` on the pi (capture)
- plotly (optional, for the detection report plot)

I may be missing some in this list, my approach is to just start running things and as soon as you get an
ImportError, install the missing dependency ¯\\\_(ツ)\_/¯ It's a little hard to document these consistently
since in actuality different libraries may be needed on different machines (i.e. on the rpi vs on your
development machine/machine running the detector camera).

# Live videos

https://photos.app.goo.gl/k13BaMM5o8aXpEmq6
