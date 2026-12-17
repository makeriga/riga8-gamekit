"""Shared input script for every emulator harness.

Frame t counts from the first frame after the cart sets READY ($0300 = $A5).
The cart counts P1 A presses in 60-frame windows starting at t=0, so each
pattern sits in the middle of one window.
"""
READY_ADDR = 0x0300
READY = 0xA5
RUN_FRAMES = 500
MAX_BOOT_FRAMES = 900  # RNG period test takes ~5 s on NTSC, longer on PAL/Dendy

# (window, frames held, frames released, label)
PATTERNS = [
    (1, 3, 4, "human mash ~8.5/s"),
    (3, 1, 1, "30 Hz turbo"),
    (5, 2, 3, "fast human ~12/s"),
]


def a_pressed(t):
    for win, on, off, _ in PATTERNS:
        start, end = win * 60 + 5, win * 60 + 55
        if start <= t < end:
            return (t - start) % (on + off) < on
    return False


SPRITE_Y = 204
SPRITE_XS = [24 + 18 * i + 4 for i in range(12)]


def write_schedule(path):
    with open(path, "w") as f:
        f.write("".join("1" if a_pressed(t) else "0" for t in range(RUN_FRAMES)))


if __name__ == "__main__":
    import sys
    write_schedule(sys.argv[1])
