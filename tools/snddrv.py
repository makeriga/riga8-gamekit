"""Run the riga8 sound driver (engine/sound.s, or the v1 C driver for comparisons) on the
6502 core in tools/nes6502.py: frame-by-frame APU register writes and cycle counts.

    d = Driver()                      # builds engine/sound.s with ca65/ld65 (cached per run)
    d.init(region=0)
    d.play(song_bytes)                # bytes from music.compile_bytes()
    writes, cycles = d.frame()        # one snd_update()
"""
import os
import subprocess
import tempfile

import nes6502

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(HERE, "..", "engine")
DATA = 0xC000           # song data goes here, sfx after it

CFG = """MEMORY {
  ZP:  start = $0000, size = $0100, type = rw, define = yes;
  RAM: start = $0200, size = $0600, type = rw, file = %O, fill = yes;
  PRG: start = $8000, size = $4000, type = ro, file = %O, fill = yes, fillval = $FF;
}
SEGMENTS {
  ZEROPAGE: load = ZP,  type = zp;
  DATA:     load = RAM, type = rw;
  BSS:      load = RAM, type = bss, define = yes;
  CODE:     load = PRG, type = ro;
  RODATA:   load = PRG, type = ro;
  ONCE:     load = PRG, type = ro, optional = yes;
  INIT:     load = PRG, type = ro, optional = yes;
  STARTUP:  load = PRG, type = ro, optional = yes;
}
"""
STUB = """.exportzp _region
.segment "ZEROPAGE"
_region: .res 1
"""


def build(engine=ENGINE, c_driver=False, v2=True):
    """Assemble the driver (engine/sound.s full or lean, or engine/sound.c with c_driver)
    into a flat image: $0200-$07FF RAM image + $8000-$BFFF code. Returns (image, labels)."""
    with tempfile.TemporaryDirectory(prefix="snddrv") as out:
        return _build(engine, out, c_driver, v2)


def _build(engine, out, c_driver, v2):
    run = lambda *a: subprocess.run(a, check=True, cwd=out, capture_output=True, text=True)
    open(os.path.join(out, "h.cfg"), "w").write(CFG)
    open(os.path.join(out, "stub.s"), "w").write(STUB)
    run("ca65", "-t", "nes", "-o", "stub.o", "stub.s")
    if c_driver:
        run("cc65", "-t", "nes", "-Oirs", "-I", engine, "-o", "drv.s", os.path.join(engine, "sound.c"))
        run("ca65", "-t", "nes", "-o", "drv.o", "drv.s")
    else:
        run("ca65", "-g", "-t", "nes", *(["-D", "SND_V2"] if v2 else []), "-o", "drv.o",
            os.path.join(engine, "sound.s"))
    run("ld65", "-C", "h.cfg", "-o", "drv.bin", "-Ln", "drv.lbl", "-m", "drv.map", "stub.o", "drv.o", "nes.lib")
    return open(os.path.join(out, "drv.bin"), "rb").read(), nes6502.labels(os.path.join(out, "drv.lbl"))


class Driver:
    def __init__(self, engine=ENGINE, c_driver=False, v2=True):
        raw, self.lab = build(engine, c_driver, v2)
        self.cpu = nes6502.CPU()
        self.cpu.mem[0x200:0x800] = raw[:0x600]
        self.cpu.mem[0x8000:0xC000] = raw[0x600:0x4600]
        sp = self.lab.get("sp", self.lab.get("c_sp"))
        if sp is not None:          # cc65 C stack for popa
            self.cpu.mem[sp] = 0x00
            self.cpu.mem[sp + 1] = 0x08
        self.sp = sp
        self.free = DATA

    def sym(self, name):
        return self.lab["_" + name]

    def load(self, data):
        """Copy bytes into ROM space and return their address."""
        a = self.free
        self.cpu.mem[a:a + len(data)] = bytes(data)
        self.free += len(data)
        assert self.free <= 0xFFF0, "song data too big for the harness"
        return a

    def init(self, region=0):
        self.cpu.mem[self.lab["_region"]] = region
        self.cpu.log = []
        return self.cpu.call(self.sym("snd_init"))

    def _call(self, name, a=0, x=0):
        return self.cpu.call(self.sym(name), a, x)

    def play(self, data):
        a = data if isinstance(data, int) else self.load(data)
        return self._call("music_play", a & 0xFF, a >> 8)

    def sfx(self, data):
        a = data if isinstance(data, int) else self.load(data)
        return self._call("sfx_play", a & 0xFF, a >> 8)

    def push(self, v):
        """push one byte on the cc65 C stack (first argument of a 2-argument fastcall)"""
        lo = self.cpu.mem[self.sp] | self.cpu.mem[self.sp + 1] << 8
        lo -= 1
        self.cpu.mem[lo & 0x7FF] = v
        self.cpu.mem[self.sp] = lo & 0xFF
        self.cpu.mem[self.sp + 1] = lo >> 8

    def fade(self, target, frames):
        self.push(target)
        return self._call("snd_fade", frames)

    def frame(self):
        self.cpu.log = []
        cyc = self._call("snd_update")
        return self.cpu.log, cyc

    def peek(self, name, n=1):
        a = self.lab["_" + name]
        return list(self.cpu.mem[a:a + n]) if n > 1 else self.cpu.mem[a]
