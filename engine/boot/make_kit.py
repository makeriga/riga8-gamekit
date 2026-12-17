#!/usr/bin/env python3
"""riga8 boot splash: draws the screen, cuts it into tiles and writes the asset kit.

    python3 engine/boot/make_kit.py              # -> engine/boot_kit/*
    python3 engine/boot/make_kit.py --preview DIR   # also DIR/preview_<frame>.png (InfoNES palette)

Everything the splash shows comes from here: engine/boot/riga8_boot.c includes the generated
boot_kit/boot_kit.h, and games with their own toolchain use the same files (engine/README.md,
"Boot splash"). Edit this script, never the generated files.

Screen (256x240, content in rows 8-231), the console's own look (brand pack v2): black ground,
the gold R1 block wordmark RIGA-8 with IZKLAIDES SISTEMA (cut from the brand pack's NES logo
asset in engine/boot/brand/, never typed), speedlines sweeping in as it lands, and the light
line: eight lamps in the eight light-line colours (#8cd9ff .. #f2c2ff) lighting one after
another over dark water that ripples and shimmers. Night, snow, twinkling stars. No sound.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
KIT = os.path.normpath(os.path.join(HERE, "..", "boot_kit"))
BRAND = os.path.join(HERE, "brand")
W, H = 256, 240

# ------------------------------------------------------------------------------ palettes
# Brand palette on the console's NES column: ground $0F, ENIG gold $38, silk / glow $20,
# glow halo $32, light line $31 $31 $32 $32 $33 $33 $34 $34. Nothing orange or red.
PAL = [
    0x0F, 0x38, 0x20, 0x32,     # BG0 wordmark, speedlines, stars: black, gold, silk, halo
    0x0F, 0x31, 0x32, 0x01,     # BG1 left four lamps + water: light line 1-4, ripples (shimmer)
    0x0F, 0x33, 0x34, 0x13,     # BG2 right four lamps + water: light line 5-8, ripples (shimmer)
    0x0F, 0x10, 0x10, 0x10,     # BG3 credit line: silicone grey
    0x0F, 0x30, 0x31, 0x10,     # SPR0 snow
    0x0F, 0x32, 0x20, 0x31,     # SPR1 star: halo, white core, light rays
    0x0F, 0x20, 0x32, 0x31,     # SPR2 sky twinkles
    0x0F, 0x30, 0x31, 0x10,     # SPR3 = SPR0
]
PAL_B = list(PAL)               # shimmer phase 2: the ripples of the two water halves swap
PAL_B[7], PAL_B[11] = 0x11, 0x03
P_WORD, P_L, P_R, P_TEXT = 0, 1, 2, 3

pix = [[0] * W for _ in range(H)]          # colour 0-3 within the block's palette
attr = [[P_WORD] * 16 for _ in range(15)]  # palette per 16x16 block


def put(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        pix[y][x] = c


def rect(x0, y0, x1, y1, c=1):
    for y in range(y0, y1):
        for x in range(x0, x1):
            put(x, y, c)


def block_empty(tx, ty):
    return not any(pix[ty * 8 + r][tx * 8 + i] for r in range(8) for i in range(8))


reveals = []                    # (frame, tile row, first tile col, tile columns): shown at `frame`


def reveal(t, row, col, n):
    if any(pix[row * 8 + r][c * 8 + i] for r in range(8) for c in range(col, col + n) for i in range(8)):
        reveals.append((t, row, col, n))


# ------------------------------------------------------------------------------ timeline
# all times in NTSC frames (1/60 s); the engine scales them by fps (PAL / Dendy 50 Hz)
FADE_STEP = 4                    # frames per brightness step (4 steps in, 4 out)
T_FADEIN = 0                     # scene fades in: 0, 4, 8, 12 -> full at 16
T_GROUPS = [10, 24, 38]          # RI, GA, -8 appear
T_STAR = 38                      # glint on the 8 as the wordmark lands
T_SWEEP = 38                     # speedlines sweep in
T_SUB = 54                       # IZKLAIDES SISTEMA
T_LAMP = 50                      # first lamp; one more every LAMP_STEP frames
LAMP_STEP = 4
T_CREDIT = 96
T_FADEOUT = 104                  # fade out 104..120
T_END = 122                      # ~2 s: screen off, return
SKIP_FADE = 2                    # a button press: fade out at 2 frames per step
SHIMMER = 8                      # water: ripple colours swap every 8 frames
BLINK = 0x20                     # sky twinkles: off while (frame & BLINK) != 0
GLINT_T = 8                      # frames of the big 16x16 glint when the wordmark lands
TWINKLE = 0x1F                   # then a small twinkle when ((frame - T_STAR) & 31) < 3
DRIFT = [0, 1, 1, 2, 2, 2, 1, 1, 0, -1, -1, -2, -2, -2, -1, -1]   # snow x sway, index (f + phase) >> 3 & 15

# ------------------------------------------------------------------------------ wordmark
# The brand pack's NES logo (120x56, colour 1 gold wordmark, 2 glow drop line + subtitle),
# placed so that IZKLAIDES SISTEMA fills tile row LOGO_ROW+6 and the logo is centred.
from PIL import Image
logo = Image.open(os.path.join(BRAND, "riga8-logo-nes-large.png")).convert("RGB")
OX, OY = 69, 42
LOGO_ROW = OY // 8              # first tile row touched (5)
for y in range(logo.height):
    for x in range(logo.width):
        r, g, b = logo.getpixel((x, y))
        c = 0 if (r + g + b) < 60 else (2 if r > 240 and g > 240 and b > 240 else 1)
        if c:
            put(OX + x, OY + y, c)
logo_c0 = OX // 8                                  # tile columns 8..23
logo_c1 = (OX + logo.width - 1) // 8
# groups by tile column: R I | G A | - 8 (the italic letters overlap, so shared columns go left)
G_EDGE = [(OX + 37) // 8, (OX + 80) // 8]          # last column of group 1, of group 2
G_COLS = [(logo_c0, G_EDGE[0]), (G_EDGE[0] + 1, G_EDGE[1]), (G_EDGE[1] + 1, logo_c1)]
SUB_ROW = (OY + 46) // 8                           # the subtitle's tile row (letters 46..52)
for gi, (c0, c1) in enumerate(G_COLS):
    for row in range(LOGO_ROW, SUB_ROW):
        reveal(T_GROUPS[gi], row, c0, c1 - c0 + 1)
for k, (c0, c1) in enumerate(((logo_c0, logo_c0 + 5), (logo_c0 + 6, logo_c0 + 10), (logo_c0 + 11, logo_c1))):
    reveal(T_SUB + 3 * k, SUB_ROW, c0, c1 - c0 + 1)

# ------------------------------------------------------------------------------ stars
import random
rnd = random.Random(8)
STAR_PAT = [(3, 3, 3), (5, 2, 2), (2, 5, 3), (6, 6, 2)]   # (x, y, colour) inside a tile
placed = 0
tries = 0
while placed < 30 and tries < 2000:
    tries += 1
    tx, ty = rnd.randrange(0, 32), rnd.randrange(1, 20)
    if not block_empty(tx, ty) or (8 <= tx <= 23 and 4 <= ty <= 12):
        continue
    if 13 <= ty <= 19 and tx % 2:       # keep the speedline band calm
        continue
    px, py, c = STAR_PAT[rnd.randrange(4)]
    put(tx * 8 + px, ty * 8 + py, c)
    placed += 1

# ------------------------------------------------------------------------------ speedlines
# The console's speedline band: rows run solid silk to a break point, then gold dashes whose
# length shrinks and gaps grow to the right (bars 2 px on a 5 px pitch).
def speedline(y, x0, x_break, x_end):
    rect(x0, y, x_break, y + 2, 2)
    x, L, gap = x_break + 4, 30, 4
    while x < x_end:
        rect(x, y, min(x + L, x_end), y + 2, 1)
        x += L + gap
        L = max(1, int(L * 0.62))
        gap += 1


SPEED_ROWS = (14, 17)
for k, (b, e) in enumerate(((84, 200), (90, 190), (100, 205))):
    speedline(112 + 5 * k, 0, b, e)
for k, (b, e) in enumerate(((164, 256), (168, 256), (174, 256))):
    speedline(132 + 5 * k, 100, b, e)
for k in range(8):
    for row in range(SPEED_ROWS[0], SPEED_ROWS[1] + 1):
        reveal(T_SWEEP + 2 * k, row, k * 4, 4)

# ------------------------------------------------------------------------------ lamps, water
# Eight lamps, the console's light line, one per 32 px column, lit left to right; their
# reflections and the ripples fill the water below. Left half uses BG1, right half BG2.
LY = 168                        # lamp bar y .. y+3
WATER = 175                     # reflections start here, to y 223
for ay in range(10, 14):
    for ax in range(16):
        attr[ay][ax] = P_L if ax < 8 else P_R
attr[14][:] = [P_TEXT] * 16
for y in range(WATER, 224):                    # ripples, every 32 px, thinning with depth
    d = y - WATER
    if d % 4 == 1:
        for x in range(W):
            if (x + d * 7 + (d // 4) * 11) % 32 < max(2, 9 - d // 6):
                put(x, y, 3)
for i in range(8):
    cx = 16 + 32 * i
    hue = 1 if (i % 4) < 2 else 2
    rect(cx - 10, LY - 1, cx + 10, LY, 3)      # glow above and below
    rect(cx - 10, LY + 4, cx + 10, LY + 5, 3)
    for r in range(4):                         # the bar, ends cut at 12 degrees
        s = 1 if r < 2 else 0
        rect(cx - 12 + s, LY + r, cx + 12 + s, LY + r + 1, hue)
    for d in range(0, 49):                     # wobbling reflection, dimming with depth
        if d % 2 or d % 8 == 6:
            continue
        w = 24 - d // 5
        j = (0, 1, 0, -1)[(d // 2) % 4]
        c = hue if (d < 14 or (d < 30 and (d // 2) % 3 == 0)) else 3
        if d >= 30 and d % 4:
            continue
        rect(cx - w // 2 + j, WATER + d, cx - w // 2 + j + w, WATER + d + 1, c)
    t0 = T_LAMP + LAMP_STEP * i
    c0 = cx // 8 - 2
    reveal(t0, LY // 8 - 1, c0, 4)
    reveal(t0, LY // 8, c0, 4)
    for k, row in enumerate(range(LY // 8 + 1, 28)):
        reveal(t0 + 2 * (k + 1), row, c0, 4)

# ------------------------------------------------------------------------------ credit line
font = open(os.path.join(BRAND, "r8-pixel-font.chr"), "rb").read()
CREDIT = "MAKE RIGA 2026"
for k, ch in enumerate(CREDIT):
    o = (ord(ch) - 32) * 16
    for r in range(8):
        for i in range(8):
            if (font[o + r] >> (7 - i)) & 1:
                put((9 + k) * 8 + i, 28 * 8 + r, 1)
reveal(T_CREDIT, 28, 9, len(CREDIT))

# ------------------------------------------------------------------------------ sprites
SPRITES = {
    "FLAKE1": ["........", "........", "........", "...1....", "........", "........", "........", "........"],
    "FLAKE2": ["........", "........", "...12...", "...21...", "........", "........", "........", "........"],
    "FLAKE3": ["........", "...2....", "..212...", "...2....", "........", "........", "........", "........"],
    "STAR": ["...3....", "...3....", "..323...", "3322233.", "..323...", "...3....", "...3....", "........"],
    "STAR_S": ["........", "...3....", "..323...", ".32123..", "..323...", "...3....", "........", "........"],
    "LIGHT": ["........", "........", "...2....", "..212...", "...2....", "........", "........", "........"],
}
GLINT16 = [
    ".......2........", ".......3........", ".......3........", ".......3........",
    "......323.......", "......323.......", ".....32223......", "23333221223333..",
    ".....32223......", "......323.......", "......323.......", ".......3........",
    ".......3........", ".......3........", ".......2........", "................",
]
for i, (ox, oy) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
    SPRITES[f"GLINT{i}"] = [GLINT16[oy + r][ox:ox + 8] for r in range(8)]


def tile_bytes(rows):
    """8 rows of '.123' -> 16 bytes of NES 2bpp"""
    lo, hi = [], []
    for r in rows:
        a = b = 0
        for i, ch in enumerate(r):
            v = 0 if ch == "." else int(ch)
            a |= (v & 1) << (7 - i)
            b |= (v >> 1) << (7 - i)
        lo.append(a)
        hi.append(b)
    return bytes(lo + hi)


# ------------------------------------------------------------------------------ tiles
tiles = [bytes(16)]                          # tile 0 blank
index = {tiles[0]: 0}
nam = [0] * 960
for ty in range(30):
    for tx in range(32):
        rows = ["".join(".123"[pix[ty * 8 + r][tx * 8 + i]] for i in range(8)) for r in range(8)]
        t = tile_bytes(rows)
        if t not in index:
            index[t] = len(tiles)
            tiles.append(t)
        nam[ty * 32 + tx] = index[t]
bg_count = len(tiles)
spr_tile = {}
for name, rows in SPRITES.items():
    t = tile_bytes(rows)
    if t not in index:
        index[t] = len(tiles)
        tiles.append(t)
    spr_tile[name] = index[t]
CHR_SIZE = 4096
assert len(tiles) <= CHR_SIZE // 16, f"{len(tiles)} tiles > {CHR_SIZE // 16}"
att = []
for ay in range(8):
    for ax in range(8):
        v = 0
        for q, (dy, dx) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
            by, bx = ay * 2 + dy, ax * 2 + dx
            v |= (attr[by][bx] if by < 15 else 0) << (q * 2)
        att.append(v)
NAM = bytes(nam + att)

reveals.sort()
frames = {}
for (t, row, col, n) in reveals:
    frames.setdefault(t, []).append(n + 3)
assert max(sum(v) for v in frames.values()) <= 64, "too many bytes queued in one frame"
assert max(r[0] for r in reveals) < T_FADEOUT

STAR_XY = (182, 36)              # 8x8 star sprite position (top-left), above the 8
LIGHTS_XY = [(22, 20), (212, 17), (236, 66)]     # sky twinkles, sprite top-left

# snow: 14 flakes (x, y, tile, speed in 1/16 px per frame, drift phase)
SNOW = []
seed = 0x5EED
for i in range(14):
    seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
    x = (i * 37 + (seed >> 8) % 23) % 248
    y = 10 + (seed >> 16) % 170
    kind = ("FLAKE1", "FLAKE2", "FLAKE3")[i % 3]
    speed = (6, 10, 14)[i % 3] + (seed >> 4) % 4
    SNOW.append((x, y, spr_tile[kind], speed, (seed >> 12) & 63))

# No sound: the splash is musicless. The engine's note player stays (games with their own port
# share the code), fed one silent event that never fires (frame 255 > T_END).
JINGLE = [(255, 0, None, 0, 0, 0)]
T_TRI_OFF = 255
NOISE_PERIOD = 0x03


# ------------------------------------------------------------------------------ output
def fade(c, level):
    """brightness level 0 (black) .. 4 (full). Each step darkens a colour by one PPU row
    ($10) but never below row 0, so dark colours stay while highlights dim; 0 is black."""
    if level >= 4:
        return c
    if level == 0 or (c & 0x0F) >= 0x0D:
        return 0x0F
    return max(0, (c >> 4) - (4 - level)) * 16 + (c & 0x0F)


def write_kit():
    os.makedirs(KIT, exist_ok=True)
    chr_data = b"".join(tiles) + bytes(CHR_SIZE - 16 * len(tiles))
    open(os.path.join(KIT, "boot.chr"), "wb").write(chr_data)
    open(os.path.join(KIT, "boot.nam"), "wb").write(NAM)
    open(os.path.join(KIT, "boot.pal"), "wb").write(bytes(PAL))
    fades = b"".join(bytes(fade(c, lv) for c in PAL) for lv in range(5))
    fades_b = b"".join(bytes(fade(c, lv) for c in PAL_B) for lv in range(5))
    open(os.path.join(KIT, "boot_fade.pal"), "wb").write(fades)
    open(os.path.join(KIT, "boot_fade_b.pal"), "wb").write(fades_b)
    for stale in ("jingle.txt",):
        if os.path.exists(os.path.join(KIT, stale)):
            os.remove(os.path.join(KIT, stale))

    events = [(f, ch, n, duty, vol, dec, {r: 0 for r in ("ntsc", "pal", "dendy")})
              for (f, ch, n, duty, vol, dec) in JINGLE]

    def carr(name, data, per=16, typ="unsigned char"):
        if typ == "unsigned int":
            body = ", ".join(str(b) for b in data)
            return f"static const {typ} {name}[{len(data)}] = {{ {body} }};\n"
        body = ",".join(("\n    " if i % per == 0 else "") + f"0x{b & 0xFF:02X}" for i, b in enumerate(data))
        return f"static const {typ} {name}[{len(data)}] = {{{body}\n}};\n"

    vol = [(v * lv + 2) // 4 for lv in range(5) for v in range(16)]
    h = ["/* generated by engine/boot/make_kit.py -- do not edit. riga8 boot splash data (C).",
         " * Times are NTSC frames (1/60 s): on 50 Hz advance the clock by 6/5 per frame. */",
         "#ifndef BOOT_KIT_H", "#define BOOT_KIT_H", ""]
    consts = dict(BOOT_FADE_STEP=FADE_STEP, BOOT_T_FADEIN=T_FADEIN, BOOT_T_STAR=T_STAR,
                  BOOT_T_FADEOUT=T_FADEOUT, BOOT_T_END=T_END, BOOT_SKIP_FADE=SKIP_FADE,
                  BOOT_SHIMMER=SHIMMER, BOOT_BLINK=BLINK, BOOT_GLINT_T=GLINT_T, BOOT_TWINKLE=TWINKLE,
                  BOOT_T_TRI_OFF=T_TRI_OFF, BOOT_STAR_X=STAR_XY[0], BOOT_STAR_Y=STAR_XY[1],
                  BOOT_REVEALS=len(reveals), BOOT_SNOW=len(SNOW), BOOT_JINGLE=len(events),
                  BOOT_LIGHTS=len(LIGHTS_XY), BOOT_NOISE_PERIOD=NOISE_PERIOD,
                  BOOT_TILES=len(tiles), BOOT_CHR_BYTES=CHR_SIZE)
    for k, v in consts.items():
        h.append(f"#define {k} {v}")
    for k in ("STAR", "STAR_S", "GLINT0", "GLINT1", "GLINT2", "GLINT3", "LIGHT"):
        h.append(f"#define BOOT_SPR_{k} 0x{spr_tile[k]:02X}")
    h.append("")
    h.append("/* nametable $2000 (960 tiles + 64 attribute bytes); tile n = boot.chr tile n */")
    h.append(carr("boot_nam", NAM, 32))
    h.append("/* the 32 palette bytes at brightness level 0 (black) .. 4 (full), shimmer phase 0 and 1 */")
    h.append(carr("boot_pal", fades, 16))
    h.append(carr("boot_pal_b", fades_b, 16))
    h.append("/* APU volume at brightness level L: boot_vol[L * 16 + v] */")
    h.append(carr("boot_vol", vol, 16))
    h.append("/* reveals, sorted by frame: at frame t, tile row, first tile column, tile columns of")
    h.append(" * boot_nam are written to the nametable (rendering on). All start hidden (tile 0). */")
    for nm, i in (("t", 0), ("row", 1), ("col", 2), ("n", 3)):
        h.append(carr(f"boot_rv_{nm}", [r[i] for r in reveals]))
    h.append("/* snow sprites: x, screen y, tile, speed (1/16 px per frame), drift phase; sway in px */")
    for i, nm in enumerate(("x", "y", "tile", "speed", "phase")):
        h.append(carr(f"boot_snow_{nm}", [s[i] for s in SNOW]))
    h.append(carr("boot_drift", DRIFT))
    h.append("/* sky twinkles (sprite palette 2), screen x / y */")
    h.append(carr("boot_light_x", [p[0] for p in LIGHTS_XY]))
    h.append(carr("boot_light_y", [p[1] for p in LIGHTS_XY]))
    h.append("/* note events (unused: the splash is silent; one event that never fires) */")
    h.append(carr("boot_j_t", [e[0] for e in events]))
    h.append(carr("boot_j_ch", [e[1] for e in events]))
    h.append(carr("boot_j_duty", [e[3] << 6 for e in events]))
    h.append(carr("boot_j_vol", [e[4] for e in events]))
    h.append(carr("boot_j_dec", [e[5] for e in events]))
    for r in ("ntsc", "pal", "dendy"):
        h.append(carr(f"boot_j_{r}", [e[6][r] for e in events], typ="unsigned int"))
    h.append("#endif")
    open(os.path.join(KIT, "boot_kit.h"), "w").write("\n".join(h) + "\n")

    inc = ["; generated by engine/boot/make_kit.py -- do not edit. riga8 boot splash data (ca65).",
           "; .incbin boot.nam / boot.chr / boot_fade.pal / boot_fade_b.pal yourself; tables and timing below.", ""]
    for k, v in consts.items():
        inc.append(f"{k} = {v}")
    for k in ("STAR", "STAR_S", "GLINT0", "GLINT1", "GLINT2", "GLINT3", "LIGHT"):
        inc.append(f"BOOT_SPR_{k} = ${spr_tile[k]:02X}")

    def ib(name, data):
        return f"{name}: .byte " + ", ".join(f"${b & 0xFF:02X}" for b in data)

    for nm, i in (("t", 0), ("row", 1), ("col", 2), ("n", 3)):
        inc.append(ib(f"boot_rv_{nm}", [r[i] for r in reveals]))
    for i, nm in enumerate(("x", "y", "tile", "speed", "phase")):
        inc.append(ib(f"boot_snow_{nm}", [s[i] for s in SNOW]))
    inc.append(ib("boot_drift", DRIFT))
    inc.append(ib("boot_vol", vol))
    inc.append(ib("boot_light_x", [p[0] for p in LIGHTS_XY]))
    inc.append(ib("boot_light_y", [p[1] for p in LIGHTS_XY]))
    inc.append(ib("boot_j_t", [e[0] for e in events]))
    inc.append(ib("boot_j_ch", [e[1] for e in events]))
    inc.append(ib("boot_j_duty", [e[3] << 6 for e in events]))
    inc.append(ib("boot_j_vol", [e[4] for e in events]))
    inc.append(ib("boot_j_dec", [e[5] for e in events]))
    for r in ("ntsc", "pal", "dendy"):
        inc.append(f"boot_j_{r}: .word " + ", ".join(str(e[6][r]) for e in events))
    open(os.path.join(KIT, "boot_kit.inc"), "w").write("\n".join(inc) + "\n")
    print(f"boot kit: {len(tiles)} tiles ({bg_count} BG), CHR {CHR_SIZE} B, {len(reveals)} reveals -> {KIT}")


# ------------------------------------------------------------------------------ preview
def infones_rgb():
    src = os.path.join(HERE, "..", "..", "qa", "harness", "infones", "build", "palette.inc")
    vals = [int(v, 16) for v in open(src).read().split("{")[1].split("}")[0].replace(",", " ").split()]
    return [(((v >> 10) & 31) * 255 // 31, ((v >> 5) & 31) * 255 // 31, (v & 31) * 255 // 31) for v in vals]


def preview(path, nf=120, level=4):
    rgb = infones_rgb()
    pal = [fade(c, level) for c in (PAL_B if (nf // SHIMMER) & 1 else PAL)]
    img = Image.new("RGB", (W, H))
    px = img.load()
    hidden = set()
    for (t, row, col, n) in reveals:
        if t > nf:
            hidden |= {(row, c) for c in range(col, col + n)}
    for y in range(H):
        for x in range(W):
            c = pix[y][x]
            if (y // 8, x // 8) in hidden:
                c = 0
            p = attr[y // 16][x // 16]
            px[x, y] = rgb[pal[p * 4 + c] if c else pal[0]]

    def spr(name, sx, sy, sp):
        rows = SPRITES[name]
        for r in range(8):
            for i in range(8):
                ch = rows[r][i]
                if ch != ".":
                    px[sx + i, sy + r] = rgb[pal[16 + sp * 4 + int(ch)]]
    for (x, y, t, s, ph) in SNOW:
        spr(next(k for k, v in spr_tile.items() if v == t), x, y, 0)
    if nf >= T_STAR:
        spr("STAR", STAR_XY[0], STAR_XY[1], 1)
    for (x, y) in LIGHTS_XY:
        spr("LIGHT", x, y, 2)
    img.resize((W * 3, H * 3), Image.NEAREST).save(path)


if __name__ == "__main__":
    write_kit()
    if "--preview" in sys.argv:
        out = sys.argv[sys.argv.index("--preview") + 1]
        os.makedirs(out, exist_ok=True)
        for f in (30, 60, 120):
            preview(os.path.join(out, f"preview_{f}.png"), f)
