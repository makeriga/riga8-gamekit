#!/usr/bin/env python3
"""Orange next to black (the St George ribbon look): count it in screenshots.

    python3 qa/ribbon.py games/20-majup                  # the game's docs/shots/*.png (else docs/*.png)
    python3 qa/ribbon.py shot1.png shot2.png ...         # any frames
    python3 qa/ribbon.py --all                           # every game, one line each
    options: --max N (allowed pixels per frame, default 8), --quiet (totals only), --red (count $16 too)

House rule (docs/briefs/FULL_PASS_3.md): no orange or red-orange next to black. A frame is
read the way the console shows it: every colour is first snapped to the nearest colour of the
console's palette (InfoNES, qa/harness/infones/build/palette.inc, when it is built; frames from
cynes or fceux have other RGB values for the same NES colours), then
  orange / red-orange = hue 15-40 degrees, saturation >= 0.55, value >= 0.6 (on the console:
                        $17 $27, not the deep red $06, the dark brown $07, pink $26 or gold $28)
                        --red also counts the brick red $16 (hue 11): plain NES red next to black
                        (bricks and mortar, a red coat with an outline) is not the ribbon's look,
                        so by default it is not counted; --red shows it for a closer look
  black               = every channel <= 24 ($0F $0D $1D and the other blacks)
and an orange pixel counts when one of its 4 neighbours is black. Frames larger than 256x240 by an
exact factor (512x480 shots) are scaled back first. Contact sheets (overview*, sheet*), box art
(cover*, box*) and other emulators' crosscheck* images of old builds are skipped.

Threshold: a frame fails above 8 such pixels (--max). That lets a stray pixel or two through (an
outlined orange letter, a single dithered dot) and catches any stripe: the raft's cliffs that
started this check had 232 in one picture. Exit status 1 when any frame fails. Needs only PIL.
"""
import colorsys
import glob
import os
import re
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SKIP = re.compile(r"^(overview|sheet|cover|box|crosscheck)", re.I)


def console_palette():
    path = os.path.join(HERE, "harness", "infones", "build", "palette.inc")
    try:
        vals = [int(v, 16) for v in re.findall(r"0x([0-9a-fA-F]{4})", open(path).read())]
    except OSError:
        return None
    if len(vals) != 64:
        return None
    return [(((v >> 10) & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, (v & 31) * 255 // 31) for v in vals]


PAL = console_palette()
_snap = {}


def snap(c):
    """the console's colour nearest to c (c itself when no palette is built)"""
    if PAL is None:
        return c
    if c not in _snap:
        _snap[c] = min(PAL, key=lambda p: (p[0] - c[0]) ** 2 + (p[1] - c[1]) ** 2 + (p[2] - c[2]) ** 2)
    return _snap[c]


HUE_LO = 15


def is_orange(c):
    h, s, v = colorsys.rgb_to_hsv(c[0] / 255, c[1] / 255, c[2] / 255)
    return HUE_LO <= h * 360 <= 40 and s >= 0.55 and v >= 0.6


def is_black(c):
    return max(c) <= 24


def count(path):
    im = Image.open(path).convert("RGB")
    w, h = im.size
    for k in (4, 3, 2):
        if w == 256 * k and h in (240 * k, 224 * k):
            im = im.resize((w // k, h // k), Image.NEAREST)
            break
    w, h = im.size
    px = im.load()
    cls = {}
    grid = [[0] * w for _ in range(h)]          # 1 orange, 2 black
    for y in range(h):
        row = grid[y]
        for x in range(w):
            c = px[x, y]
            if c not in cls:
                d = snap(c)
                cls[c] = 1 if is_orange(d) else (2 if is_black(d) else 0)
            row[x] = cls[c]
    n = 0
    for y in range(h):
        for x in range(w):
            if grid[y][x] != 1:
                continue
            if (x > 0 and grid[y][x - 1] == 2) or (x + 1 < w and grid[y][x + 1] == 2) or \
               (y > 0 and grid[y - 1][x] == 2) or (y + 1 < h and grid[y + 1][x] == 2):
                n += 1
    return n


def frames_of(arg):
    if os.path.isdir(arg):
        shots = sorted(glob.glob(os.path.join(arg, "docs", "shots", "*.png")))
        if not shots:
            shots = sorted(glob.glob(os.path.join(arg, "docs", "*.png")))
        return [p for p in shots if not SKIP.match(os.path.basename(p))]
    return [arg]


def main(argv):
    limit = 8
    if "--max" in argv:
        limit = int(argv[argv.index("--max") + 1])
        del argv[argv.index("--max"):argv.index("--max") + 2]
    quiet = "--quiet" in argv
    global HUE_LO
    if "--red" in argv:
        HUE_LO = 8
    argv = [a for a in argv if a not in ("--quiet", "--red")]
    if "--all" in argv:
        argv = sorted(glob.glob(os.path.join(ROOT, "games", "*")))
        quiet = True
    bad = 0
    for arg in argv:
        tot, worst, nf, nbad = 0, (0, ""), 0, 0
        for p in frames_of(arg):
            n = count(p)
            nf += 1
            tot += n
            worst = max(worst, (n, os.path.basename(p)))
            if n > limit:
                nbad += 1
            if not quiet and n:
                print(f"  {'FAIL' if n > limit else 'ok  '} {n:5d}  {p}")
        bad += nbad
        if os.path.isdir(arg):
            print(f"{os.path.basename(arg.rstrip('/')):28s} frames {nf:3d}  orange-next-to-black px {tot:6d}"
                  f"  frames over {limit}: {nbad:3d}" + (f"  worst {worst[1]} ({worst[0]})" if worst[0] else ""))
    if PAL is None:
        print("note: qa/harness/infones/build/palette.inc not built: colours read as they are in the files")
    print("ribbon:", "FAIL" if bad else "PASS", f"({bad} frames over {limit})")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
