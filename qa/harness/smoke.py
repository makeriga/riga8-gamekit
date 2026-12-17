#!/usr/bin/env python3
"""Multi-emulator smoke test for any riga8 ROM.

    smoke.py ROM [--frames 3000] [--seed 1] [--out DIR]

Feeds the same monkey input (random holds + periodic START/A so menus advance,
P1 and P2) to cynes, InfoNES, nes-py, jsnes (with jsnes_fix.js) and fceux (NTSC, PAL, Dendy;
each run with a private HOME and an explicit region, see fceux_run.py). Fails on CPU
crashes or emulators that stop producing frames; reports the detected region
(_region) and writes a contact sheet of the final frames.
"""
import argparse
import json
import os
import random
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import romlabels  # noqa: E402
from fceux_run import run_fceux as run_fceux_private  # noqa: E402

JSNES_DIR = os.environ.get("JSNES_DIR", os.path.expanduser("~/.cache/riga8/jsnes"))
REGIONS = {0: "NTSC", 1: "PAL", 2: "DENDY"}


def monkey(frames, seed):
    """riga8 bit order (A=$80 ... Right=$01) for P1 and P2."""
    rng = random.Random(seed)
    out = []
    held = [0, 0]
    for f in range(frames):
        for p in range(2):
            if rng.random() < 0.08:
                held[p] = rng.choice([0, 0x80, 0x40, 0x08, 0x04, 0x02, 0x01, 0x82, 0x81, 0x41, 0x0A, 0x09])
        a, b = held
        if f % 150 == 0:
            a |= 0x10           # START now and then: menus, pause/unpause
        if f % 150 == 75:
            a &= ~0x10
        out.append((a, b))
    return out


def rev8(b):
    return int(f"{b:08b}"[::-1], 2)


def run_cynes(rom, inputs, lab):
    from cynes import NES
    nes = NES(rom)
    fb = None
    for f, (a, b) in enumerate(inputs):
        nes.controller = a | (b << 8)
        fb = nes.step(1)
        if nes.has_crashed:
            return {"ok": False, "error": f"CPU crash at frame {f}"}, fb
    # copy: cynes returns a view into the emulator's buffer, freed with the emulator
    return {"ok": True, "region": nes[lab["_region"]]}, np.array(fb)


def run_infones(rom, inputs, lab):
    """InfoNES, the RP2350 console's core (NTSC, 8-sprite limit); see qa/harness/infones/README.md."""
    if not os.path.exists(os.path.join(HERE, "infones", "build", "libriga8_infones.so")):
        subprocess.run([os.path.join(HERE, "infones", "build.sh")], check=True, capture_output=True)
    from infones import NES as InfoNES
    nes = InfoNES(rom)
    fb = None
    for a, b in inputs:
        nes.controller = a | (b << 8)
        fb = nes.step(1)
    return {"ok": True, "region": nes[lab["_region"]]}, np.array(fb)


def run_nespy(rom, inputs, lab):
    hdr = open(rom, "rb").read(8)
    mapper = (hdr[6] >> 4) | (hdr[7] & 0xF0)
    if mapper > 3:               # nes-py only has mappers 0-3 (MMC3 profile ROMs are mapper 4)
        return {"ok": True, "skipped": f"mapper {mapper}"}, None
    from nes_py import NESEnv
    env = NESEnv(rom)
    env.reset()
    for a, _ in inputs:          # nes-py only drives P1, LSB = A
        env.step(rev8(a))
    return {"ok": True, "region": int(env.ram[lab["_region"]])}, np.array(env.screen)


def run_jsnes(rom, inputfile, out, lab):
    r = subprocess.run(["node", os.path.join(HERE, "smoke_jsnes.js"), rom, inputfile, out, str(lab["_region"])],
                       capture_output=True, text=True, timeout=600, env={**os.environ, "JSNES_DIR": JSNES_DIR})
    if r.returncode:
        return {"ok": False, "error": r.stderr.strip()[-300:]}, None
    res = json.load(open(out + ".json"))
    raw = np.frombuffer(open(out + ".rgb", "rb").read(), dtype=np.uint8).reshape(240, 256, 3)
    return res, raw


def run_fceux(rom, inputfile, out, lab, mode):
    # private HOME per run (fceux_run.py): region forced by its own fceux.cfg, no battery
    # save or Dendy/PAL setting carried over from earlier runs, ~/.fceux left alone
    for ext in (".json", ".png"):
        if os.path.exists(out + ext):
            os.remove(out + ext)
    env = {"RIGA8_IN": inputfile, "RIGA8_OUT": out, "RIGA8_REGION_ADR": str(lab["_region"])}
    try:
        run_fceux_private(rom, os.path.join(HERE, "smoke_fceux.lua"), region=mode, env=env, timeout=900)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "fceux timed out"}, None
    if not os.path.exists(out + ".json"):
        return {"ok": False, "error": "fceux produced no result"}, None
    res = json.load(open(out + ".json"))
    img = np.array(Image.open(out + ".png").convert("RGB")) if os.path.exists(out + ".png") else None
    return res, img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("rom")
    ap.add_argument("--frames", type=int, default=3000)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    rom = os.path.abspath(args.rom)
    lab = romlabels.load(os.path.join(os.path.dirname(rom), "labels.txt"))
    out = os.path.abspath(args.out or os.path.join(os.path.dirname(rom), "smoke"))
    os.makedirs(out, exist_ok=True)
    inputs = monkey(args.frames, args.seed)
    inputfile = os.path.join(out, "input.txt")
    with open(inputfile, "w") as f:
        f.write("\n".join(f"{a} {b}" for a, b in inputs) + "\n")

    results, shots = {}, []
    for name, fn in [
        ("cynes", lambda: run_cynes(rom, inputs, lab)),
        ("infones", lambda: run_infones(rom, inputs, lab)),
        ("nes-py", lambda: run_nespy(rom, inputs, lab)),
        ("jsnes", lambda: run_jsnes(rom, inputfile, os.path.join(out, "jsnes"), lab)),
        ("fceux-ntsc", lambda: run_fceux(rom, inputfile, os.path.join(out, "fceux0"), lab, 0)),
        ("fceux-pal", lambda: run_fceux(rom, inputfile, os.path.join(out, "fceux1"), lab, 1)),
        ("fceux-dendy", lambda: run_fceux(rom, inputfile, os.path.join(out, "fceux2"), lab, 2)),
    ]:
        try:
            res, img = fn()
        except Exception as e:  # an emulator falling over is a finding, not a harness crash
            res, img = {"ok": False, "error": repr(e)[:300]}, None
        if "region" in res:
            res["region"] = REGIONS.get(res["region"], res["region"])
        results[name] = res
        if img is not None:
            shots.append((name, np.asarray(img, dtype=np.uint8)[:, :, :3]))
        print(f"{name:12s} {res}")

    sheet = Image.new("RGB", (len(shots) * 264, 240))
    for i, (_, img) in enumerate(shots):
        sheet.paste(Image.fromarray(img), (i * 264, 0))
    sheet.save(os.path.join(out, "sheet.png"))
    expect = {"fceux-pal": "PAL", "fceux-dendy": "DENDY", "fceux-ntsc": "NTSC", "cynes": "NTSC", "infones": "NTSC", "nes-py": "NTSC", "jsnes": "NTSC"}
    bad = [n for n, r in results.items() if not r.get("ok") or (r.get("region") != expect[n] and "skipped" not in r)]
    json.dump(results, open(os.path.join(out, "summary.json"), "w"), indent=1)
    print("FAIL:" if bad else "PASS", ", ".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
