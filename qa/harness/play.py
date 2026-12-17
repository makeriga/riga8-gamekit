#!/usr/bin/env python3
"""Play a ROM by hand, a few button presses at a time, looking at screenshots.

For playtesting as a person would: you only see the screen and press buttons.
The session is a text log of inputs; every call appends to it, replays the whole
log from power-on (the emulators are deterministic) and writes screenshots.

    play.py ROM SESSION "START*2 -*60 RIGHT*120 RIGHT+A*10"   # append and look
    play.py ROM SESSION --undo        # drop the last appended line, look again
    play.py ROM SESSION --reset       # start over
    play.py ROM SESSION               # just replay and look

Tokens: BUTTONS*FRAMES, buttons joined with '+', '-' for none (A, B, SELECT,
START, UP, DOWN, LEFT, RIGHT; pad 2 as 2.A etc). '*FRAMES' defaults to 1.
Output: SESSION.png (the last frame, 2x) and SESSION_strip.png (up to 6 frames
spread over what this call added, so you can see motion). Prints the frame count.

--emu infones (default) shows what the riga8 console shows (its core, its palette,
rows 0-3 and 236-239 blanked as on the device); --emu cynes is the accurate PPU.
60 frames = 1 second.
"""
import os
import sys

BITS = {"A": 0x80, "B": 0x40, "SELECT": 0x20, "START": 0x10, "UP": 0x08, "DOWN": 0x04, "LEFT": 0x02, "RIGHT": 0x01}
HERE = os.path.dirname(os.path.abspath(__file__))


def parse(line):
    out = []
    for tok in line.split():
        btn, _, n = tok.partition("*")
        pads = [0, 0]
        for b in btn.split("+"):
            if b in ("-", ""):
                continue
            p = 0
            if b.startswith("2."):
                p, b = 1, b[2:]
            pads[p] |= BITS[b.upper()]
        out.append((pads[0] | (pads[1] << 8), int(n or 1)))
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    emu = "infones"
    if "--emu" in sys.argv:
        emu = sys.argv[sys.argv.index("--emu") + 1]
        args.remove(emu)
    rom, session = args[0], args[1]
    log = session + ".log"
    lines = open(log).read().splitlines() if os.path.exists(log) else []
    if "--reset" in flags:
        lines = []
    if "--undo" in flags and lines:
        lines.pop()
    new = args[2] if len(args) > 2 else ""
    if new:
        parse(new)  # validate before saving
        lines.append(new)
    with open(log, "w") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))

    if emu == "infones":
        sys.path.insert(0, os.path.join(HERE, "infones", "as_cynes"))
    from cynes import NES
    import numpy as np
    from PIL import Image

    nes = NES(rom)
    old = sum(n for ln in lines[:-1] for _, n in parse(ln)) if new else None
    steps = [s for ln in lines for s in parse(ln)]
    total = sum(n for _, n in steps)
    first_new = old if new else total
    want = set()
    if new and total > first_new:
        span = total - first_new
        k = min(6, span)
        want = {first_new + (span * (i + 1)) // k - 1 for i in range(k)}
    strip, fb, f = [], None, 0
    for pad, n in steps:
        nes.controller = pad
        for _ in range(n):
            fb = np.array(nes.step(1))
            if f in want:
                strip.append(fb.copy())
            f += 1
            if getattr(nes, "has_crashed", False):
                print("CRASH at frame", f)
                break
    if fb is None:
        fb = np.array(nes.step(1))

    def img(a):
        im = Image.fromarray(a).convert("RGB")
        if emu == "infones":  # the device does not draw these rows
            px = im.load()
            for y in list(range(0, 4)) + list(range(236, 240)):
                for x in range(256):
                    px[x, y] = (0, 0, 0)
        return im

    img(fb).resize((512, 480), Image.NEAREST).save(session + ".png")
    if strip:
        cols = 3
        rows = (len(strip) + cols - 1) // cols
        sheet = Image.new("RGB", (256 * cols, 240 * rows))
        for i, a in enumerate(strip):
            sheet.paste(img(a), (256 * (i % cols), 240 * (i // cols)))
        sheet.save(session + "_strip.png")
    print(f"frames {total} ({total / 60:.1f} s); wrote {session}.png" + (f", {session}_strip.png" if strip else ""))


if __name__ == "__main__":
    main()
