#!/usr/bin/env python3
"""romtest-mmc3 art: four 8 KB CHR pages (ChrRom) with a signature tile in every 1 KB bank.

BG tile $80 is a solid block whose colour depends on the page (page 0 colour 1, page 1
colour 2, ...), so a split that switches BG slot 1 is visible on screen. The SIG tiles
hold (page << 4 | slot) in their first byte so main.c can read them back through $2007.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from chr import ChrRom  # noqa: E402

# (table, tile) of one signature tile per CHR slot: BG $0000, BG $0800, sprites $1000-$1C00
SIG = [("bg", 0x7F), ("bg", 0x81), ("spr", 0x1F), ("spr", 0x7F), ("spr", 0x81), ("spr", 0xC1)]


def byte_rows(v):
    """first row = v in plane 0 (colour 1 pixels), rest blank"""
    return ["".join("1" if v & (0x80 >> i) else "." for i in range(8))] + ["........"] * 7


rom = ChrRom()
for p in range(4):
    c = rom.page(f"P{p}")
    c.bg("BLOCK", [str(p % 3 + 1) * 8] * 8, at=0x80)
    for slot, (table, tile) in enumerate(SIG):
        getattr(c, table)(f"SIG{slot}", byte_rows(p << 4 | slot), at=tile)
    c.spr("BALL", ["..3333..", ".333333.", "33333333", "33333333", "33333333", "33333333", ".333333.", "..3333.."])
rom.write(sys.argv[1] if len(sys.argv) > 1 else "build")
