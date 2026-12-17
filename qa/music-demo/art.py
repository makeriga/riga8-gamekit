#!/usr/bin/env python3
"""music-demo art: the engine font and a bar tile for the channel meters."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
from chr import ChrRom  # noqa: E402

rom = ChrRom()
c = rom.page("MAIN")
for i in range(1, 9):                       # meter tiles: i/8 of the cell filled from the left
    c.bg(f"BAR{i}", [("2" * i).ljust(8, ".")] * 8)
rom.write(sys.argv[1] if len(sys.argv) > 1 else "build")
