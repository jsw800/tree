"""
LED position detection, v2.

Pipeline (each stage is its own module so it can be checked on its own):

    capture.py   laptop side: light each LED, grab a verified frame, retry bad ones
    server.py    pi side: light the requested LED and acknowledge it
    imageproc.py image helpers shared by capture and detection
    view.py      per camera view: find candidate blobs per frame, label bad frames,
                 then pick one candidate per LED by tracking along the string
    fuse.py      combine the four views into 3D: align views, fix off-by-one runs,
                 resolve disagreements, clean up with the string-length limit
    normalize.py center and scale coordinates (shared by detect and renormalize)
    report.py    flags, re-shoot lists and a 3D plot of the result

The old detector.py / renormalize.py are left untouched.
"""
