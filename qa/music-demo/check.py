#!/usr/bin/env python3
"""music-demo self-test on cynes and InfoNES (the console's core), plus an audio check on
InfoNES: python3 qa/music-demo/check.py [--shot out.png]

Checks: the song plays (music_row advances, every channel plays notes), A / B fire sfx,
RIGHT switches songs, START fades the music out (InfoNES audio level drops) and back in."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "qa", "harness"))
sys.path.insert(0, os.path.join(ROOT, "qa", "music"))
import romlabels  # noqa: E402

ROM = os.path.join(HERE, "build", "music-demo.nes")
LAB = romlabels.load(os.path.join(HERE, "build", "labels.txt"))
A, B, START, RIGHT = 0x80, 0x40, 0x10, 0x01


def run(nes, name):
    ok = True

    def check(c, msg):
        nonlocal ok
        print(f"  {'ok  ' if c else 'FAIL'} {msg}")
        ok &= bool(c)

    rd16 = lambda n: nes[LAB[n]] | nes[LAB[n] + 1] << 8
    seen = [set() for _ in range(5)]

    def frames(n, pad=0):
        for _ in range(n):
            nes.controller = pad
            nes.step(1)
            for c in range(5):
                seen[c].add(nes[LAB["_snd_note"] + c])
    print(name)
    frames(60 * 20)
    check(rd16("_music_row") > 150, f"song 1 plays (row {rd16('_music_row')} after 20 s)")
    check(all(len(seen[c] - {0xFF}) >= 3 for c in range(4)), "all four channels play notes")
    frames(2, A)
    frames(3)
    check(nes[LAB["_snd_note"] + 4] != 0xFF, "A plays the coin sfx")
    frames(30)
    frames(2, B)
    frames(3)
    check(nes[LAB["_snd_note"] + 4] != 0xFF, "B plays the zap sfx")
    frames(30)
    frames(2, RIGHT)
    frames(2)
    check(nes[LAB["_d_song"]] == 1 and rd16("_music_row") < 4, "RIGHT starts song 2")
    frames(60 * 10)
    check(rd16("_music_row") > 40, f"song 2 plays (row {rd16('_music_row')} after 10 s)")
    return ok


def main():
    import cynes
    import infones_audio
    os.environ["INFONES_LIB"] = infones_audio.build()     # the core + its sound output
    import infones
    ok = run(cynes.NES(ROM), "cynes")
    ok &= run(infones.NES(ROM), "InfoNES")
    # audio on InfoNES: START fades out (4 frames a step: ~1 s), START again fades back in
    x, nes = infones_audio.record(ROM, 60 * 14, [(60 * 6, START), (60 * 10, START)])
    x = x.astype(np.float64)
    x -= np.convolve(x, np.ones(2048) / 2048, "same")
    rms = lambda t0, t1: float(np.sqrt(np.mean(x[int(t0 * 44100):int(t1 * 44100)] ** 2)))
    before, faded, back = rms(3, 6), rms(8, 10), rms(12, 14)
    good = before > 1000 and faded < before * 0.05 and back > before * 0.5
    print(f"InfoNES audio: rms {before:.0f} playing, {faded:.0f} faded out, {back:.0f} faded in: {'ok' if good else 'FAIL'}")
    ok &= good
    if "--shot" in sys.argv:
        from PIL import Image
        Image.fromarray(nes.step(1)).save(sys.argv[sys.argv.index("--shot") + 1])
    print("music-demo:", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
