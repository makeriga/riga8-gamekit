#!/usr/bin/env python3
"""Record what the console's emulator core (InfoNES) plays: run a ROM on the harness's
InfoNES library (qa/harness/infones), take its sound output, write a WAV.

    python3 qa/music/infones_audio.py ROM OUT.wav [--frames N] [--press FRAME:BUTTONS ...]
    python3 qa/music/infones_audio.py --compare A.wav B.wav    # envelope + spectrum match

The samples are mixed like the device (riga8-fw main.cpp InfoNES_SoundOutput: pulse 1 = pulse 2
= 6, triangle 5, noise 51, DMC 80, 20 Hz DC filter, the default x4 DVI gain), mono, 44100 Hz:
the core and mixer of the console, as tools/render_music.py --mix device models them.
Use it to check tools/render_music.py against the real core, or DPCM (wave 5) on it.
"""
import os
import subprocess
import sys
import wave

import numpy as np

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
HARNESS = os.path.join(ROOT, "qa", "harness")


def build():
    """the harness library (it has the console's sound output): build it if it is missing"""
    sys.path.insert(0, HARNESS)
    import infones
    if not os.path.exists(infones.LIB):
        subprocess.run([os.path.join(HARNESS, "infones", "build.sh")], check=True)
    return infones.LIB


BUTTONS = {"A": 0x80, "B": 0x40, "SELECT": 0x20, "START": 0x10, "UP": 0x08, "DOWN": 0x04, "LEFT": 0x02, "RIGHT": 0x01}


def record(rom, frames, presses=(), region="ntsc"):
    """presses: [(frame, mask)], each held for 4 frames. Returns (samples int16, nes)."""
    build()
    import infones
    nes = infones.NES(rom, region=region)
    out = []
    press = dict(presses)
    hold = 0
    for f in range(frames):
        if f in press:
            nes.controller, hold = press[f], 4
        elif hold:
            hold -= 1
            if not hold:
                nes.controller = 0
        nes.step(1)
        out.append(nes.audio())
    return np.concatenate(out), nes


def write_wav(path, x, rate=44100):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.asarray(x, dtype="<i2").tobytes())


def read_wav(path):
    with wave.open(path) as w:
        return np.frombuffer(w.readframes(w.getnframes()), dtype="<i2").astype(np.float64)


def compare(a, b, rate=44100):
    """align b to a (best lag within 1 s by envelope), then: envelope correlation and the
    mean correlation of 50 ms magnitude spectra"""
    win = rate // 20
    hp = lambda x: x - np.convolve(x, np.ones(2048) / 2048, "same")   # what the 20 Hz filter leaves
    a, b = hp(a), hp(b)
    env = lambda x: np.sqrt(np.convolve(x * x, np.ones(win) / win, "valid")[::win // 4])
    ea, eb = env(a), env(b)
    n = min(len(ea), len(eb)) - 160
    best = max(range(-80, 80), key=lambda L: np.corrcoef(ea[80:80 + n], eb[80 + L:80 + L + n])[0, 1])
    lag = best * (win // 4)
    if lag >= 0:
        b = b[lag:]
    else:
        a = a[-lag:]
    m = min(len(a), len(b))
    a, b = a[:m], b[:m]
    ec = np.corrcoef(env(a), env(b))[0, 1]
    cs = []
    for i in range(0, m - win, win):
        fa = np.abs(np.fft.rfft(a[i:i + win] * np.hanning(win)))
        fb = np.abs(np.fft.rfft(b[i:i + win] * np.hanning(win)))
        if fa.sum() > 1e3 and fb.sum() > 1e3:
            cs.append(np.corrcoef(fa, fb)[0, 1])
    return lag / rate, ec, float(np.mean(cs)) if cs else 0.0, np.sqrt(np.mean(a * a)), np.sqrt(np.mean(b * b))


def main():
    a = sys.argv[1:]
    if a and a[0] == "--compare":
        lag, ec, sc, ra, rb = compare(read_wav(a[1]), read_wav(a[2]))
        print(f"lag {lag:.3f} s, envelope correlation {ec:.3f}, spectrum correlation {sc:.3f}, "
              f"rms {ra:.0f} vs {rb:.0f}")
        return
    if len(a) < 2:
        sys.exit(__doc__)
    frames, presses = 1800, []
    i = 2
    while i < len(a):
        if a[i] == "--frames":
            frames = int(a[i + 1])
            i += 2
        elif a[i] == "--press":
            f, btn = a[i + 1].split(":")
            presses.append((int(f), sum(BUTTONS[x] for x in btn.split("+"))))
            i += 2
        else:
            sys.exit(f"unknown option {a[i]}")
    x, _ = record(a[0], frames, presses)
    write_wav(a[1], x)
    print(f"{a[1]}: {len(x) / 44100:.1f} s, peak {np.max(np.abs(x)) / 32767:.2f}")


if __name__ == "__main__":
    main()
