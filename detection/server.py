"""
Runs on the raspberry pi. Replacement for detector_server.py that acknowledges each
command, so the camera side knows the LED is actually lit before it grabs a frame.

Protocol (one websocket text message per command, one reply each):
    "<index>"  -> only LED <index> on   -> reply "ok <index>"
    "off"      -> all LEDs off          -> reply "ok off"
    anything else                       -> reply "error <message>"

Usage (on the pi):
    sudo python -m detection.server [--count 300] [--port 8765]

Like the old server this is NOT secure; it is only meant to be run while capturing.
"""
import argparse
import asyncio

import board
import neopixel
import websockets


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, default=300, help='number of LEDs on the string')
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--brightness', type=int, default=255, help='0-255, white level of the lit LED')
    args = parser.parse_args()

    pixels = neopixel.NeoPixel(board.D18, args.count, auto_write=False)
    on = (args.brightness,) * 3
    connected = False

    def all_off():
        pixels.fill((0, 0, 0))
        pixels.show()

    async def handler(websocket, path=None):
        nonlocal connected
        # only one client at a time - we only have one tree
        if connected:
            await websocket.close()
            return
        connected = True
        print('Connected!')
        try:
            async for message in websocket:
                message = message.strip()
                try:
                    if message == 'off':
                        all_off()
                    else:
                        index = int(message)
                        if not 0 <= index < args.count:
                            raise ValueError(f'index out of range 0-{args.count - 1}')
                        pixels.fill((0, 0, 0))
                        pixels[index] = on
                        pixels.show()
                    # show() has latched the data by the time it returns
                    await websocket.send(f'ok {message}')
                except Exception as e:  # report bad commands instead of dropping the connection
                    await websocket.send(f'error {e}')
        finally:
            connected = False
            print('Disconnected!')
            all_off()

    async def run():
        async with websockets.serve(handler, '0.0.0.0', args.port):
            print(f'Listening on port {args.port}')
            await asyncio.Future()

    try:
        asyncio.run(run())
    except KeyboardInterrupt:
        print('Goodbye!')
    finally:
        all_off()


if __name__ == '__main__':
    main()
