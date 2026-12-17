#!/usr/bin/env python3
"""Edit engine/sound.s only if both driver builds still assemble (other games build from it).

    safe_edit.py EDITS.py   # EDITS.py defines EDITS = [(old, new), ...]
"""
import os
import runpy
import subprocess
import sys
import tempfile

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "engine", "sound.s")
edits = runpy.run_path(sys.argv[1])["EDITS"]
s = open(SRC).read()
for old, new in edits:
    if s.count(old) != 1:
        sys.exit(f"edit not unique ({s.count(old)}x): {old[:60]!r}")
    s = s.replace(old, new)
with tempfile.TemporaryDirectory() as d:
    tmp = os.path.join(d, "sound.s")
    open(tmp, "w").write(s)
    for flags in ([], ["-D", "SND_V2"], ["-D", "MMC3=1"], ["-D", "MMC3=1", "-D", "SND_V2"]):
        r = subprocess.run(["ca65", "-t", "nes", *flags, "-o", os.path.join(d, "x.o"), tmp],
                           capture_output=True, text=True)
        if r.returncode:
            sys.exit(f"not applied, {' '.join(flags) or 'lean'}: {r.stderr.strip()}")
open(SRC + ".tmp", "w").write(s)
os.replace(SRC + ".tmp", SRC)
print(f"applied {len(edits)} edits")
