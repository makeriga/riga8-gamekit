#!/usr/bin/env python3
"""Template art: one 8 KB CHR page (the shared font + a few tiles), drawn as ASCII art.

    python3 art.py build      -> build/game.chr + build/tiles.h (T_GROUND, S_STAR, S_KID_TL ...)

'.' = colour 0 (transparent / backdrop), '1' '2' '3' = palette colours 1-3.
tools/chr.py has the full API (bg16/spr16 for 2x2 tiles, more pages for CHR banking).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from chr import ChrRom  # noqa: E402

OUT = sys.argv[1] if len(sys.argv) > 1 else "build"

rom = ChrRom()
c = rom.page("GAME")          # page 0: mapped at boot

c.bg("GROUND", [
    "33333333",
    "21212121",
    "12121212",
    "11111111",
    "11111111",
    "11111111",
    "11111111",
    "11111111",
])

c.spr("STAR", [
    "...3....",
    "...3....",
    ".33333..",
    "..333...",
    "..3.3...",
    ".3...3..",
    "........",
    "........",
])

c.spr16("KID", [               # a kid in a red hat holding up a mitten
    "......1111......",
    ".....111111.....",
    "....11111111....",
    "....33333333....",
    "....3.3333.3....",
    "....33333333....",
    ".....333333.....",
    "...2222222222...",
    "..222222222222..",
    ".3322222222223..",
    ".33.22222222.33.",
    "....22222222....",
    "....222..222....",
    "....222..222....",
    "...1111..1111...",
    "...1111..1111...",
])

rom.write(OUT)
