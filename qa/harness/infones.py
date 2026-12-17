"""ctypes wrapper for the headless InfoNES runner (the console's emulator core, from riga8-fw).

Mirrors the cynes API used by smoke.py and the game bots:

    from infones import NES
    nes = NES("game.nes")             # NTSC, 8-sprite limit, like the device defaults
    nes.controller = p1 | (p2 << 8)   # riga8 bit order: A=$80 B=$40 Sel=$20 Start=$10 U D L R
    fb = nes.step(1)                  # (240, 256, 3) uint8 view, overwritten by the next step
    nes[0x0300], nes[0x6000]          # CPU RAM / PRG-RAM (and PRG-ROM) reads; nes[a] = v writes RAM
    s = nes.save(); nes.load(s)        # savestates (device format, via temp files)
    nes.reset()                       # soft reset (reset button), like cynes' reset()
    nes.has_crashed                   # always False: InfoNES runs JAM opcodes as NOPs

Build the library first with qa/harness/infones/build.sh.  The core is a set of
C globals, so only one NES can be live per process: creating a new one replaces
the old (whose methods then raise).  Each NES() starts from a clean power-on
(RAM and battery WRAM zeroed, pads released), so a second instance in the same
process runs exactly like a fresh process.  To run an unmodified cynes bot on InfoNES,
put qa/harness/infones/as_cynes first on PYTHONPATH (see qa/harness/infones/README.md).
"""
import ctypes
import os
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = os.environ.get("INFONES_LIB", os.path.join(HERE, "infones", "build", "libriga8_infones.so"))
REGIONS = {"auto": -1, "ntsc": 0, "pal": 1, "dendy": 2}

_lib = None


def _load():
    global _lib
    if _lib is None:
        if not os.path.exists(LIB):
            raise RuntimeError(f"{LIB} missing: run qa/harness/infones/build.sh")
        lib = ctypes.CDLL(LIB)
        if not hasattr(lib, "rn_core"):
            raise RuntimeError(f"{LIB} is out of date (not built from riga8-fw): run qa/harness/infones/build.sh")
        lib.rn_core.restype = ctypes.c_char_p
        lib.rn_load.argtypes = [ctypes.c_char_p, ctypes.c_int, ctypes.c_int, ctypes.c_int]
        lib.rn_set_pads.argtypes = [ctypes.c_int, ctypes.c_int]
        lib.rn_step.argtypes = [ctypes.c_int]
        lib.rn_peek.argtypes = [ctypes.c_int]
        lib.rn_poke.argtypes = [ctypes.c_int, ctypes.c_int]
        lib.rn_audio.argtypes = [ctypes.POINTER(ctypes.c_int)]
        lib.rn_audio.restype = ctypes.POINTER(ctypes.c_int16)
        lib.rn_console_info.argtypes = [ctypes.c_int]
        lib.rn_save_state.argtypes = lib.rn_load_state.argtypes = [ctypes.c_char_p]
        for fn in ("rn_frame_rgb", "rn_ram", "rn_prgram", "rn_ppuram", "rn_oam"):
            getattr(lib, fn).restype = ctypes.POINTER(ctypes.c_uint8)
        _lib = lib
    return _lib


class NES:
    _current = None

    def __init__(self, rom, region="ntsc", sprite_limit=True, sound=True):
        lib = _load()
        if NES._current is not None:
            NES._current._alive = False
        r = lib.rn_load(os.fsencode(rom), REGIONS[region] if isinstance(region, str) else region,
                        int(sprite_limit), int(sound))
        if r < 0:
            raise RuntimeError(f"InfoNES could not load {rom} (error {r})")
        self.mapper = r
        self._lib, self._alive, self._controller = lib, True, 0
        self.has_crashed = False
        self._console_info = os.environ.get("NES_CONSOLE_INFO", "1").strip() not in ("0", "")
        NES._current = self
        self._fb = np.ctypeslib.as_array(lib.rn_frame_rgb(), shape=(240, 256, 3))

    def _check(self):
        if not self._alive:
            raise RuntimeError("this InfoNES instance was replaced by a newer NES()")

    @property
    def controller(self):
        return self._controller

    @controller.setter
    def controller(self, v):
        self._check()
        self._controller = v & 0xFFFF
        self._lib.rn_set_pads(v & 0xFF, (v >> 8) & 0xFF)

    def step(self, frames=1):
        self._check()
        self._lib.rn_step(frames)
        self._lib.rn_frame_rgb()
        return self._fb

    def reset(self):
        """Soft reset (the NES reset button, like cynes' reset()): CPU through the reset
        vector, PPUCTRL/PPUMASK cleared; RAM, battery WRAM and mapper state kept. For the
        console's menu reset / a power cycle with the .sav kept, make a new NES() and
        write the old prg_ram() back into $6000-$7FFF before the first step()."""
        self._check()
        self._lib.rn_reset()

    def __getitem__(self, addr):
        self._check()
        v = self._lib.rn_peek(addr)
        if v < 0:
            raise IndexError(f"InfoNES peek: ${addr:04X} is not RAM/PRG-RAM/PRG-ROM")
        return v

    def __setitem__(self, addr, v):
        self._check()
        self._lib.rn_poke(addr, v)

    def save(self):
        """Savestate as a uint8 array (pico-infonesPlus state.cpp format), like cynes' save()."""
        self._check()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.state")
            if self._lib.rn_save_state(os.fsencode(path)) != 0:
                raise RuntimeError("InfoNES savestate failed")
            return np.fromfile(path, dtype=np.uint8)

    def load(self, state):
        self._check()
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "s.state")
            np.asarray(state, dtype=np.uint8).tofile(path)
            if self._lib.rn_load_state(os.fsencode(path)) != 0:
                raise RuntimeError("InfoNES loadstate failed")

    def ram(self):
        """Copy of $0000-$07FF."""
        return bytes(np.ctypeslib.as_array(self._lib.rn_ram(), shape=(0x800,)))

    def prg_ram(self):
        """Copy of the PRG-RAM bank mapped at $6000-$7FFF."""
        return bytes(np.ctypeslib.as_array(self._lib.rn_prgram(), shape=(0x2000,)))

    def oam(self):
        return bytes(np.ctypeslib.as_array(self._lib.rn_oam(), shape=(256,)))

    @property
    def console_info(self):
        return self._console_info

    @console_info.setter
    def console_info(self, on):
        """the console info block at $5FF8-$5FFF (on at power-on unless NES_CONSOLE_INFO=0);
        off = open bus as on an emulator. Games read it at boot: set it before a reset."""
        self._check()
        self._console_info = bool(on)
        self._lib.rn_console_info(int(bool(on)))

    def audio(self):
        """The sound mixed since the last call, as the console mixes it: mono int16, 44100 Hz."""
        self._check()
        n = ctypes.c_int()
        p = self._lib.rn_audio(ctypes.byref(n))
        return np.ctypeslib.as_array(p, shape=(n.value,)).copy() if n.value else np.zeros(0, np.int16)

    @property
    def frame(self):
        return self._lib.rn_frames()

    @property
    def region(self):
        return {0: "NTSC", 1: "PAL", 2: "DENDY"}.get(self._lib.rn_region())

    @property
    def core(self):
        """the core the library was built from, e.g. "riga8-fw aed1e8721e78\""""
        return self._lib.rn_core().decode()
