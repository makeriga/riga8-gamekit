#!/usr/bin/env python3
"""riga8 CHR builder: shared 5x7 font (ASCII $20-$5F + Latvian capitals $60-$6A)
plus per-game tiles drawn as ASCII art.

    from chr import Chr
    c = Chr()
    c.bg("BRICK", ["11111111", "1..2..2.", ...])   # 8 rows of '.123'
    c.bg16("TIN", rows16)                           # 2x2 tiles -> TIN_TL/TR/BL/BR
    c.spr("FISH", rows) ; c.spr16("GULL", rows16)
    c.write("build")   # build/game.chr + build/tiles.h (#define T_x / S_x)

Background tiles live in pattern table 0, sprites in table 1 ($88 in PPUCTRL).
Tile $00 is blank, $01 solid colour 3 in both tables. Game tiles start at $80,
then use $02-$1F and $6B-$7F when $80-$FF is full. bg()/spr() take at=TILE to place
a tile at a fixed number instead.

MMC3 profile (PROFILE = mmc3): build several 8 KB pages, each a Chr as above:

    from chr import ChrRom
    rom = ChrRom()
    base = rom.page("BASE")                 # page 0, mapped at boot
    base.bg("WALL", rows)
    forest = rom.page("FOREST", like=base)  # copy of BASE (same tile numbers so far)
    forest.bg("TREE", rows)                 # next free tile in this page only
    for f in range(4):                      # animation: same name + number, other pixels
        rom.page(f"WATER{f}", like=base).bg("WATER", frames[f], at=0xF0)
    rom.write("build")   # game.chr = all pages; tiles.h adds CHR_PAGE_<NAME> and CHR_PAGES

Page p is 1 KB banks p*8 .. p*8+7: BG tiles $00-$7F, $80-$FF, then sprite tiles in four
64-tile quarters. In C: chr_page(CHR_PAGE_FOREST), or chr_bg(1, CHR_BG_HI(CHR_PAGE_FOREST))
for just tiles $80-$FF. A name used in several pages must have the same number in all.
"""
import copy
import os

# 5x7 glyphs, one string of '#'/'.' per row, drawn in columns 1-5 of the 8x8 tile.
FONT = {
    " ": ["....."] * 7,
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "\"": [".#.#.", ".#.#.", ".....", ".....", ".....", ".....", "....."],
    "#": [".#.#.", "#####", ".#.#.", ".#.#.", "#####", ".#.#.", "....."],
    "'": ["..#..", "..#..", ".....", ".....", ".....", ".....", "....."],
    "(": ["...#.", "..#..", ".#...", ".#...", ".#...", "..#..", "...#."],
    ")": [".#...", "..#..", "...#.", "...#.", "...#.", "..#..", ".#..."],
    "*": [".....", "#.#.#", ".###.", "#####", ".###.", "#.#.#", "....."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    ",": [".....", ".....", ".....", ".....", "..##.", "..#..", ".#..."],
    "-": [".....", ".....", ".....", "#####", ".....", ".....", "....."],
    ".": [".....", ".....", ".....", ".....", ".....", ".##..", ".##.."],
    "/": ["....#", "...#.", "...#.", "..#..", ".#...", ".#...", "#...."],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": ["..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."],
    ":": [".....", ".##..", ".##..", ".....", ".##..", ".##..", "....."],
    "<": ["...#.", "..#..", ".#...", "#....", ".#...", "..#..", "...#."],
    "=": [".....", ".....", "#####", ".....", "#####", ".....", "....."],
    ">": [".#...", "..#..", "...#.", "....#", "...#.", "..#..", ".#..."],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["###..", "#..#.", "#...#", "#...#", "#...#", "#..#.", "###.."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", "#...#", ".#.#.", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "[": [".###.", ".#...", ".#...", ".#...", ".#...", ".#...", ".###."],
    "]": [".###.", "...#.", "...#.", "...#.", "...#.", "...#.", ".###."],
    "_": [".....", ".....", ".....", ".....", ".....", ".....", "#####"],
}

# Latvian capitals built from a base glyph plus a mark.
# 'top' marks squash the base into rows 2-7; 'cedilla' moves the base up one row.
LATVIAN = [
    ("Ā", "A", "macron"), ("Ē", "E", "macron"), ("Ī", "I", "macron"), ("Ū", "U", "macron"),
    ("Š", "S", "caron"), ("Ž", "Z", "caron"), ("Č", "C", "caron"),
    ("Ļ", "L", "cedilla"), ("Ņ", "N", "cedilla"), ("Ķ", "K", "cedilla"), ("Ģ", "G", "cedilla"),
]
LATVIAN_BASE_TILE = 0x60


def rows_to_tile(rows8):
    """rows8: 8 strings of 8 chars -> 16 bytes of CHR (plane0 then plane1, colour 3)."""
    plane = []
    for r in rows8:
        b = 0
        for i, ch in enumerate(r):
            if ch == "#":
                b |= 0x80 >> i
        plane.append(b)
    return bytes(plane + plane)


def glyph8(rows7):
    # place 5x7 glyph at columns 1..5, rows 0..6
    return ["." + r + ".." for r in rows7] + ["........"]


def squash(g):
    """7 rows -> 6 by dropping a row that repeats its neighbour (keeps A's crossbar)."""
    for i in (2, 1, 4, 5, 3):
        if g[i] == g[i - 1] or g[i] == g[i + 1]:
            return g[:i] + g[i + 1:]
    return g[:3] + g[4:]


def latvian_glyph(base, mark):
    g = FONT[base]
    if mark in ("macron", "caron"):
        squashed = squash(g)
        top = {"macron": [".###.", "....."], "caron": [".#.#.", "..#.."]}[mark]
        rows = top + squashed
        return ["." + r + ".." for r in rows]
    # cedilla / comma below
    squashed = squash(g)
    rows = squashed + [".....", "..#.."]
    return ["." + r + ".." for r in rows]



def rows_to_tile(rows8):
    """8 rows of 8 chars ('.', '1', '2', '3') -> 16 bytes of CHR."""
    assert len(rows8) == 8 and all(len(r) == 8 for r in rows8), rows8
    p0, p1 = [], []
    for r in rows8:
        a = b = 0
        for i, ch in enumerate(r):
            v = "0123".index(ch) if ch in "0123" else 0
            if v & 1:
                a |= 0x80 >> i
            if v & 2:
                b |= 0x80 >> i
        p0.append(a)
        p1.append(b)
    return bytes(p0 + p1)


def glyph8(rows7):
    return ["." + r.replace("#", "3") + ".." for r in rows7] + ["........"]


def squash(g):
    """7 rows -> 6 by dropping a row that repeats its neighbour (keeps A's crossbar)."""
    for i in (2, 1, 4, 5, 3):
        if g[i] == g[i - 1] or g[i] == g[i + 1]:
            return g[:i] + g[i + 1:]
    return g[:3] + g[4:]


def latvian_glyph(base, mark):
    sq = squash(FONT[base])
    if mark == "macron":
        rows = [".###.", "....."] + sq
    elif mark == "caron":
        rows = [".#.#.", "..#.."] + sq
    else:
        rows = sq + [".....", "..#.."]
    return ["." + r.replace("#", "3") + ".." for r in rows]


FREE_ORDER = list(range(0x80, 0x100)) + list(range(0x02, 0x20)) + list(range(0x6B, 0x80))


class Chr:
    def __init__(self):
        self.data = bytearray(8192)
        self.free = [list(FREE_ORDER), list(FREE_ORDER)]
        self.names = []
        for t in (0, 1):
            self._put(t, 0x01, rows_to_tile(["33333333"] * 8))
            for ch, rows in FONT.items():
                self._put(t, ord(ch), rows_to_tile(glyph8(rows)))
            for i, (_, base, mark) in enumerate(LATVIAN):
                self._put(t, LATVIAN_BASE_TILE + i, rows_to_tile(latvian_glyph(base, mark)))

    def _put(self, table, tile, data):
        off = table * 4096 + tile * 16
        self.data[off:off + 16] = data

    def _add(self, table, prefix, name, rows, at=None):
        if at is None:
            tile = self.free[table].pop(0)
        else:
            tile = at
            if tile in self.free[table]:
                self.free[table].remove(tile)
        self._put(table, tile, rows_to_tile(rows))
        self.names.append((f"{prefix}_{name}", tile))
        return tile

    def bg(self, name, rows, at=None):
        return self._add(0, "T", name, rows, at)

    def spr(self, name, rows, at=None):
        return self._add(1, "S", name, rows, at)

    def _quad(self, add, name, rows16):
        assert len(rows16) == 16 and all(len(r) == 16 for r in rows16), name
        for suf, y, x in (("TL", 0, 0), ("TR", 0, 8), ("BL", 8, 0), ("BR", 8, 8)):
            add(f"{name}_{suf}", [r[x:x + 8] for r in rows16[y:y + 8]])

    def bg16(self, name, rows16):
        self._quad(self.bg, name, rows16)

    def spr16(self, name, rows16):
        self._quad(self.spr, name, rows16)

    def write(self, out):
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "game.chr"), "wb") as f:
            f.write(self.data)
        with open(os.path.join(out, "tiles.h"), "w") as f:
            f.write("/* generated by art.py */\n")
            for n, t in self.names:
                f.write(f"#define {n} 0x{t:02X}\n")


class ChrRom:
    """MMC3 CHR ROM made of 8 KB pages (see the module docstring)."""

    def __init__(self):
        self.pages = []

    def page(self, name, like=None):
        c = copy.deepcopy(like) if like is not None else Chr()
        c.page_name = name
        self.pages.append(c)
        return c

    def write(self, out):
        names = {}
        for c in self.pages:
            for n, t in c.names:
                if names.setdefault(n, t) != t:
                    raise ValueError(f"{n} is tile ${names[n]:02X} in one page and ${t:02X} in {c.page_name}")
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "game.chr"), "wb") as f:
            for c in self.pages:
                f.write(c.data)
        with open(os.path.join(out, "tiles.h"), "w") as f:
            f.write("/* generated by art.py (ChrRom, MMC3) */\n")
            f.write(f"#define CHR_PAGES {len(self.pages)}\n")
            for i, c in enumerate(self.pages):
                f.write(f"#define CHR_PAGE_{c.page_name} {i}\n")
            for n, t in names.items():
                f.write(f"#define {n} 0x{t:02X}\n")
