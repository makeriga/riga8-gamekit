#!/usr/bin/env python3
"""Template QA bot: plays the ROM headless by reading RAM through build/labels.txt.

    python3 qa/bot.py [--seed N] [--shots DIR]
    PYTHONPATH=../../qa/harness/infones/as_cynes python3 qa/bot.py     # the same on InfoNES

Checks: boot splash -> title (music playing) -> Start -> a 30 s round where a bot that
walks under each star catches most of them, the timer ends the round, Start returns to the
title; a second round left alone goes back to the title by the idle timeout. No CPU crash.
A bot proves the game works, not that it is fun: also play it by hand (qa/harness/play.py).
Exit status 0 = PASS.
"""
import argparse
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "qa", "harness"))
from cynes import NES  # noqa: E402  (InfoNES when PYTHONPATH points at the as_cynes shim)
import romlabels  # noqa: E402

BUILD = os.path.join(HERE, "..", "build")
ROM = next(os.path.join(BUILD, f) for f in sorted(os.listdir(BUILD)) if f.endswith(".nes"))
A, B, SELECT, START, UP, DOWN, LEFT, RIGHT = 0x80, 0x40, 0x20, 0x10, 0x08, 0x04, 0x02, 0x01
ST_TITLE, ST_PLAY, ST_OVER = 0, 1, 2
FAILS = []


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


class Game:
    def __init__(self, shots=None):
        self.nes = NES(ROM)
        self.lab = romlabels.load(os.path.join(BUILD, "labels.txt"))
        self.f = 0
        self.fb = None
        self.shots = shots

    def v(self, name):
        return self.nes[self.lab["_" + name]]

    def step(self, pad=0, n=1):
        for _ in range(n):
            self.nes.controller = pad
            self.fb = self.nes.step(1)
            self.f += 1
            if self.nes.has_crashed:
                raise SystemExit(f"FAIL CPU crash at frame {self.f}")

    def until(self, cond, limit, pad=0):
        for _ in range(limit):
            if cond():
                return True
            self.step(pad)
        return cond()

    def press(self, button):
        self.step(button, 3)
        self.step(0, 3)

    def shot(self, name):
        if self.shots and self.fb is not None:
            from PIL import Image
            os.makedirs(self.shots, exist_ok=True)
            Image.fromarray(self.fb[:, :, :3]).save(os.path.join(self.shots, name + ".png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--shots", default=None, help="save screenshots here")
    args = ap.parse_args()
    rng = random.Random(args.seed)
    g = Game(args.shots)

    g.step(0, 10)
    g.press(A)                                  # skip the boot splash
    check(g.until(lambda: g.f > 60 and g.v("state") == ST_TITLE, 400), "title after the boot splash")
    g.step(0, 60 + rng.randrange(60))
    notes = {g.nes[g.lab["_snd_note"] + c] for c in range(3)}
    check(notes != {0xFF}, "title music plays")
    g.shot("title")

    g.press(START)
    check(g.v("state") == ST_PLAY, "Start begins a round")
    frames = 0
    while g.v("state") == ST_PLAY and frames < 60 * 40:
        target, x = g.v("star_x") - 8, g.v("kid_x")
        pad = 0
        if rng.random() > 0.1:                  # a slightly sloppy player
            pad = RIGHT if x < target - 1 else LEFT if x > target + 1 else 0
        g.step(pad)
        frames += 1
        if frames == 600:
            g.shot("play")
    caught, missed = g.v("caught"), g.v("missed")
    print(f"     round: {frames} frames, caught {caught}, missed {missed}")
    check(g.v("state") == ST_OVER, "the timer ends the round")
    check(abs(frames - 30 * 60) <= 3, f"the round lasts 30 s ({frames} frames)")
    check(caught >= 10 and caught > 3 * missed, "a careful player catches most stars")
    g.step(0, 10)
    g.shot("over")
    g.step(0, 60)
    g.press(START)
    check(g.v("state") == ST_TITLE, "Start after game over returns to the title")

    g.press(START)                              # leave a round alone: idle timeout
    check(g.until(lambda: g.v("state") == ST_TITLE, 60 * 35), "idle timeout returns to the title")

    print("PASS" if not FAILS else f"FAIL: {len(FAILS)} check(s): " + "; ".join(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
