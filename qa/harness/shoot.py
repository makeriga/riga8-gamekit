#!/usr/bin/env python3
"""Quick look: run a ROM in cynes with a button script and save screenshots.

    shoot.py ROM OUT_PREFIX "60:START 61: 200:shot 300:A 400:shot" [--pal]

Each token is FRAME:BUTTONS (held from that frame on, '+'-joined; empty = release)
or FRAME:shot. P2 buttons use a 2. prefix (2.START). Screenshots are OUT_PREFIX_FRAME.png.
"""
import sys
from cynes import NES
from PIL import Image

BITS = {"A": 0x80, "B": 0x40, "SELECT": 0x20, "START": 0x10, "UP": 0x08, "DOWN": 0x04, "LEFT": 0x02, "RIGHT": 0x01}


def main():
    rom, out, script = sys.argv[1:4]
    events = {}
    for tok in script.split():
        f, what = tok.split(":", 1)
        events.setdefault(int(f), []).append(what)
    nes = NES(rom)
    pads = [0, 0]
    last = max(events)
    for f in range(last + 1):
        for what in events.get(f, []):
            if what == "shot":
                continue
            if what.startswith("2."):
                pads[1] = sum(BITS[b] for b in what[2:].split("+") if b)
            else:
                pads[0] = sum(BITS[b] for b in what.split("+") if b)
        nes.controller = pads[0] | (pads[1] << 8)
        fb = nes.step(1)
        if "shot" in events.get(f, []):
            Image.fromarray(fb).save(f"{out}_{f}.png")
        if nes.has_crashed:
            print("CRASH at frame", f)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
