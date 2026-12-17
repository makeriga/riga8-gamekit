#!/usr/bin/env python3
"""MMC3 profile self-test on every emulator: check.py [--frames 300] [--only cynes,jsnes,...]

Boots build/romtest-mmc3.nes (the riga8 boot splash first, ~2.5 s, then the tests), reads the results the ROM leaves in RAM (see src/main.c),
measures the two IRQ splits and the CHR switch in the screenshot, then resets (cynes, fceux:
soft reset; jsnes, InfoNES: power cycle with the battery WRAM carried over, like an
emulator's .sav file) and checks that the boot counter and high-score table survived.
"""
import argparse
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "harness"))
import romlabels  # noqa: E402
from fceux_run import run_fceux as run_fceux_private  # noqa: E402

ROM = os.path.join(HERE, "build", "romtest-mmc3.nes")
OUT = os.path.join(HERE, "build", "check")
TESTS = ["BANKED CALL", "NESTED CALLS", "BANKED DATA", "CHR BANKS", "WRAM", "IRQ SPLIT", "BANKED MUSIC"]
LAB = romlabels.load(os.path.join(HERE, "build", "labels.txt"))


def mem_from_hex(path):
    ram, wram = open(path).read().split()
    m = bytearray(0x8000)
    m[0:0x800] = bytes.fromhex(ram)
    m[0x6000:0x8000] = bytes.fromhex(wram)
    return m


def run_cynes(frames):
    from cynes import NES
    nes = NES(ROM)
    for _ in range(frames):
        fb = nes.step(1)
    if nes.has_crashed:
        raise RuntimeError("CPU crash")
    snap = lambda: bytearray(nes[a] if a < 0x800 or a >= 0x6000 else 0 for a in range(0x8000))  # noqa: E731
    m1, img = snap(), np.array(fb)
    nes.reset()
    for _ in range(frames):
        nes.step(1)
    return m1, img, snap()


def run_infones(frames):
    if not os.path.exists(os.path.join(HERE, "..", "harness", "infones", "build", "libriga8_infones.so")):
        raise RuntimeError("skipped: InfoNES not built (qa/harness/infones/build.sh)")
    from infones import NES
    nes = NES(ROM)
    for _ in range(frames):
        fb = nes.step(1)
    snap = lambda n: bytearray(n.ram()) + bytearray(0x5800) + bytearray(n.prg_ram())  # noqa: E731
    m1, img = snap(nes), np.array(fb)
    nes = NES(ROM)                       # power cycle, battery WRAM restored
    for i, b in enumerate(m1[0x6000:0x8000]):
        nes[0x6000 + i] = b
    for _ in range(frames):
        nes.step(1)
    return m1, img, snap(nes)


def run_jsnes(frames):
    out = os.path.join(OUT, "jsnes")
    subprocess.run(["node", os.path.join(HERE, "qa", "run_jsnes.js"), ROM, out, str(frames)],
                   check=True, capture_output=True, timeout=600)
    img = np.frombuffer(open(out + "1.rgb", "rb").read(), dtype=np.uint8).reshape(240, 256, 3)
    return mem_from_hex(out + "1.txt"), img, mem_from_hex(out + "2.txt")


def run_fceux(frames, mode):
    out = os.path.join(OUT, f"fceux{mode}_")
    for tag in ("1.txt", "2.txt", "1.png"):
        if os.path.exists(out + tag):
            os.remove(out + tag)
    # private HOME with the region forced (no shared ~/.fceux config or .sav, see fceux_run.py)
    run_fceux_private(ROM, os.path.join(HERE, "qa", "run_fceux.lua"), region=mode, timeout=600,
                      env={"RT_OUT": out, "RT_FRAMES": str(frames)})
    img = np.array(Image.open(out + "1.png").convert("RGB"))
    if img.shape[0] == 224:              # NTSC screenshot without the top/bottom 8 lines
        img = np.vstack([np.zeros((8, 256, 3), np.uint8), img, np.zeros((8, 256, 3), np.uint8)])
    return mem_from_hex(out + "1.txt"), img, mem_from_hex(out + "2.txt")


def check_splash(emu):
    """the boot splash (engine/boot) on cynes / InfoNES: wordmark + red 8 + skyline on screen
    mid-splash, the tests start right after it, and START skips it"""
    if emu == "infones":
        from infones import NES
    else:
        from cynes import NES

    def boot(press):
        nes = NES(ROM)
        img, ready = None, None
        for f in range(400):
            nes.controller = 0x10 if f == press else 0
            fb = nes.step(1)
            if f == 100:
                img = np.array(fb).astype(int)
            if ready is None and nes[LAB["_t_ready"]] == 0xA5:
                ready = f
                break
        return img, ready
    img, ready = boot(-1)
    white = (img[50:62, 64:120].min(2) > 180).sum()           # "riga" (its white upper half)
    red = ((img[56:88, 160:192, 0] > 120) & (img[56:88, 160:192, 1] < 80)).sum()   # the 8
    sky = (img[100:190].sum(2) > 90).sum()                     # skyline, windows, snow
    _, ready_skip = boot(30)
    r = {"wordmark": int(white), "red8": int(red), "skyline": int(sky), "ready": ready, "ready_skip": ready_skip}
    r["ok"] = bool(white > 200 and red > 100 and sky > 2000 and ready and 150 < ready < 260
                   and ready_skip and ready_skip < ready - 80)
    return r


def evaluate(m1, img, m2, region):
    g = lambda m, n, i=0: m[LAB["_" + n] + i]  # noqa: E731
    r = {"ready": g(m1, "t_ready") == 0xA5}
    fails = [f"{TESTS[i]}({g(m1, 't_code', i)})" for i in range(len(TESTS)) if g(m1, "t_res", i) != 1]
    r["tests"] = "all pass" if not fails else "FAIL " + " ".join(fails)
    r["region"] = g(m1, "region") if "_region" in LAB else None
    # persistence: the boot counter in battery WRAM went up by one, the high-score marker came back
    r["boots"] = (g(m1, "t_boots"), g(m2, "t_boots"))
    r["persist"] = g(m2, "t_boots") == g(m1, "t_boots") + 1 and g(m2, "t_hs") == 1 and g(m2, "t_ready") == 0xA5
    # splits: lines 96..143 should be the solid right nametable, the block row below split 2 green
    lum = img.astype(int).sum(2)
    full = [y for y in range(60, 200) if lum[y, 8:248].min() > 300]  # jsnes blanks the edges
    r["white_rows"] = (full[0], full[-1]) if full else None
    red, green = img[20, 64].astype(int), img[180, 64].astype(int)
    r["chr_split"] = bool(red[0] > red[1] + 40 and green[1] > green[0] + 40)
    r["split_ok"] = bool(full and 96 <= full[0] <= 99 and 143 <= full[-1] <= 146 and r["chr_split"])
    r["ok"] = r["ready"] and not fails and r["persist"] and r["split_ok"] and r["region"] == region
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", type=int, default=300)
    ap.add_argument("--only", default="")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    runs = [("cynes", lambda: run_cynes(args.frames), 0), ("infones", lambda: run_infones(args.frames), 0),
            ("jsnes", lambda: run_jsnes(args.frames), 0)]
    runs += [(f"fceux-{n}", (lambda m: lambda: run_fceux(args.frames, m))(m), m)
             for m, n in ((0, "ntsc"), (1, "pal"), (2, "dendy"))]
    results, bad = {}, []
    for name, fn, region in runs:
        if args.only and name.split("-")[0] not in args.only.split(","):
            continue
        try:
            m1, img, m2 = fn()
            res = evaluate(m1, img, m2, region)
            Image.fromarray(np.asarray(img, np.uint8)).save(os.path.join(OUT, name + ".png"))
        except Exception as e:  # noqa: BLE001
            res = {"ok": str(e).startswith("skipped"), "error": str(e)[:200]}
        results[name] = res
        if not res["ok"]:
            bad.append(name)
        print(f"{name:12s} {'ok  ' if res['ok'] else 'FAIL'} {res}")
    for emu in ("cynes", "infones"):
        if args.only and emu not in args.only.split(","):
            continue
        try:
            res = check_splash(emu)
        except Exception as e:  # noqa: BLE001
            res = {"ok": False, "error": str(e)[:200]}
        results["splash-" + emu] = res
        if not res["ok"]:
            bad.append("splash-" + emu)
        print(f"{'splash-' + emu:12s} {'ok  ' if res['ok'] else 'FAIL'} {res}")
    json.dump(results, open(os.path.join(OUT, "summary.json"), "w"), indent=1)
    print("FAIL: " + ", ".join(bad) if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
