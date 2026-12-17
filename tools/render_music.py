#!/usr/bin/env python3
"""Listen without ears: render songs of a songs.txt to WAV and print what they are made of.

    python3 tools/render_music.py games/16-hangars/songs.txt            # analysis of every song
    python3 tools/render_music.py songs.txt stage1 boss --wav out/       # + out/stage1.wav ...
    options: --wav DIR  --mix device|nes  --pal  --seconds N (render length, default: one full
             pass to the loop point + 4 s, max 240)  --sfx (also render sfx)  --rate 22050
             --solo 0,2 (only these channels: 0 pulse 1, 1 pulse 2, 2 triangle, 3 noise; the WAV
             gets the suffix -solo02)  --voices (also print each channel's RMS alone and its share)

The audio is exact for the driver: engine/sound.s runs on a 6502 core (tools/nes6502.py),
its APU writes feed an APU model. --mix device (default) mixes like the console's InfoNES
core as fixed on riga8-fw main 2026-12-10 (pulse 1 and pulse 2 at the same level, as on the
chip; loud triangle and noise, 20 Hz DC filter). Until then the console played pulse 2 at half level;
--mix olddevice renders that;
--mix nes uses the NES's own non-linear mixer.

Analysis per song: length until the loop and loop length (s), bars, distinct bars and how
much repeats, notes per channel, range, idle %, estimated key, bytes, driver cycles.
"""
import math
import os
import re
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import music      # noqa: E402
import snddrv     # noqa: E402

CPU = {0: 1789773, 1: 1662607}
FPS = {0: 1789773 / 29780.5, 1: 1662607 / 33247.5}
RATE = 44100
NOISE_P = [4, 8, 16, 32, 64, 96, 128, 160, 202, 254, 380, 508, 762, 1016, 2034, 4068]
NOISE_P_PAL = [4, 8, 14, 30, 60, 88, 118, 148, 188, 236, 354, 472, 708, 944, 1890, 3778]
DUTY = [[0, 1, 0, 0, 0, 0, 0, 0], [0, 1, 1, 0, 0, 0, 0, 0], [0, 1, 1, 1, 1, 0, 0, 0], [1, 0, 0, 1, 1, 1, 1, 1]]
NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]


def note_name(n):
    return f"{NAMES[n % 12]}{n // 12 + 2}"


# ---------------------------------------------------------------- row-level reading
def walk(data, ch, region=0, max_rows=20000):
    """One pass through channel ch of a compiled song: (events, loop_row, end_row).
    events = [(row, rows, kind, note)] with kind 'note' / 'drum' / 'rest'."""
    v2 = data[0] == 0
    o = data[2 + 2 * ch] | data[3 + 2 * ch] << 8
    if not o:
        return [], None, 0
    rd16 = lambda p: data[p] | data[p + 1] << 8
    pos, row, tr, trb, dlen = o, 0, 0, 0, 1
    loop_pt, call = None, None
    seen = {}
    ev = []
    dt = rd16(12) if v2 else 0
    while row < max_rows:
        seen.setdefault((pos, call), row)
        b = data[pos]
        pos += 1
        n = None
        if b < 0x48:
            n, ln = b + tr, data[pos]; pos += 1; kind = "note"
        elif 0x80 <= b < 0xC8:
            n, ln = b - 0x80 + tr, dlen; kind = "note"
        elif 0x50 <= b <= 0x53:
            kind = "rest"
            if b & 2:
                ln = dlen
            else:
                ln = data[pos]; pos += 1
        elif 0x58 <= b < 0x78:
            k = (b - 0x58) & 15
            ln = dlen if b >= 0x68 else data[pos]
            if b < 0x68:
                pos += 1
            n = data[dt + 3 * k + 2]; kind = "drum"
        elif b == 0xE0:
            pos += 2; continue
        elif b in (0xE1, 0xEA):
            pos += 2; continue
        elif b == 0xE2:
            dlen = data[pos]; pos += 1; continue
        elif b in (0xE3, 0xE4, 0xE5, 0xEB):
            pos += 1; continue
        elif b == 0xEC:
            continue
        elif b == 0xE9:
            trb = tr = (data[pos] ^ 0x80) - 0x80; pos += 1; continue
        elif b == 0xE6:
            tgt = rd16(pos)
            if (tgt, call) in seen:
                return ev, seen[(tgt, call)], row
            pos = tgt; continue
        elif b == 0xE7:
            tgt, cnt, t = rd16(pos), data[pos + 2], (data[pos + 3] ^ 0x80) - 0x80
            call = [pos + 4, tgt, cnt]
            call = tuple(call)
            tr = trb + t
            pos, dlen = tgt + 1, data[tgt]
            continue
        elif b == 0xE8:
            ret, tgt, cnt = call
            if cnt > 1:
                call = (ret, tgt, cnt - 1); pos, dlen = tgt + 1, data[tgt]
            else:
                call, pos, tr = None, ret, trb
            continue
        elif b == 0xFD:
            loop_pt = (pos, row); continue
        elif b == 0xFE and loop_pt:
            return ev, loop_pt[1], row
        else:
            return ev, None, row
        ev.append((row, ln, kind, n))
        row += ln
    return ev, None, row


def row_frames(data, region, rows):
    """frame at which each row 0..rows starts (groove and tempo changes of channel 0 ignored
    except the start groove)"""
    if data[0] == 0:
        g = data[10] | data[11] << 8
        n = data[g]
        sp = data[g + 1 + (n if region else 0): g + 1 + (n if region else 0) + n]
    else:
        sp = [data[region]]
    out, sub, f, r = [0], 0, 0, 0
    while r < rows:
        f += 1
        sub += sp[r % len(sp)]
        if sub >= 256:
            sub -= 256
            r += 1
            out.append(f)
    return out


KS_MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
KS_MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def key_of(hist):
    if not sum(hist):
        return "-"
    best = None
    for tonic in range(12):
        for mode, prof in (("major", KS_MAJ), ("minor", KS_MIN)):
            p = prof[-tonic:] + prof[:-tonic]
            c = np.corrcoef(hist, p)[0, 1]
            if best is None or c > best[0]:
                best = (c, f"{NAMES[tonic]} {mode}")
    return f"{best[1]} ({best[0]:.2f})"


def analyse(name, data, opts, region=0):
    rpb = int(opts.get("rpb", 4))
    bar = int(opts.get("bar", 4 * rpb))
    chans = [walk(data, c) for c in range(4)]
    loops = [c[1] for c in chans if c[1] is not None]
    end = max([c[2] for c in chans] + [1])
    looping = bool(loops)
    rf = row_frames(data, region, end + 1)
    sec = lambda r: rf[min(r, len(rf) - 1)] / FPS[region]
    lines = [f"== {name}: {len(data)} bytes, {'loops' if looping else 'no loop'}"]
    if looping:
        ls = min(loops)
        lines.append(f"   length {sec(end):.1f} s to the loop jump; loop back to {sec(ls):.1f} s "
                     f"(loop body {sec(end) - sec(ls):.1f} s), {end} rows, {end / bar:.1f} bars of {bar} rows")
    else:
        lines.append(f"   length {sec(end):.1f} s ({end} rows, {end / bar:.1f} bars)")
    ends = [c[2] for c in chans if c[0]]
    if len(set(ends)) > 1:
        lines.append("   channel lengths differ (rows): " + ", ".join(
            f"{n} {c[2]}" for n, c in zip(("pulse1", "pulse2", "tri", "noise"), chans) if c[0]))
    nbars = max(1, math.ceil(end / bar))
    sigs = []
    for b in range(nbars):
        sig = []
        for evs, _, _ in chans:
            sig.append(tuple((r - b * bar, ln, k, n) for r, ln, k, n in evs if b * bar <= r < (b + 1) * bar))
        sigs.append(tuple(sig))
    distinct = len(set(sigs))
    lines.append(f"   bars: {nbars}, distinct {distinct} ({100 * distinct // nbars}%), "
                 f"repeated {100 - 100 * distinct // nbars}%")
    hist = [0.0] * 12
    names = ["pulse1", "pulse2", "tri", "noise"]
    for c, (evs, _, cend) in enumerate(chans):
        notes = [e for e in evs if e[2] != "rest"]
        if not evs:
            lines.append(f"   {names[c]:6}: unused")
            continue
        sound = sum(ln for r, ln, k, n in notes)
        idle = 100 - 100 * sound // max(end, 1)
        pitched = [n for r, ln, k, n in notes if k == "note"]
        rng = f"{note_name(min(pitched))}-{note_name(max(pitched))}" if pitched and c < 3 else "-"
        dist = len(set((k, n) for r, ln, k, n in notes))
        lines.append(f"   {names[c]:6}: {len(notes):4} notes, {dist:2} distinct, range {rng:9} idle {idle:3}%")
        if c < 3:
            for r, ln, k, n in notes:
                if k == "note":
                    hist[n % 12] += ln
    lines.append(f"   key: {key_of(hist)}")
    return lines, rf[min(end, len(rf) - 1)]


# ---------------------------------------------------------------- APU model
def one_pole(x, a, state):
    """y = lowpass(x) with y[n] = y[n-1] + a*(x[n]-y[n-1]); returns (y, last)"""
    n = len(x)
    r = 1 - a
    k = np.arange(n)
    pw = r ** k
    y = r * pw * state + a * pw * np.cumsum(x / pw)
    return y, y[-1] if n else state


class APU:
    def __init__(self, region=0, mix="device", solo=None):
        self.solo = solo                   # None, or the channels (0-3) that sound
        self.clk = CPU[region]
        self.fps = FPS[region]
        self.mix = mix
        self.reg = [0] * 0x18
        self.ph = [0.0, 0.0, 0.0, 0.0]
        self.tri_on = False
        self.len_ok = [False] * 4
        self.noise_p = NOISE_P if region == 0 else NOISE_P_PAL
        self.acc = 0.0
        self.dc = 0.0
        lfsr = []
        for short, ln in ((False, 32767), (True, 93)):
            sr, seq = 1, []
            for _ in range(ln):
                seq.append(0 if sr & 1 else 1)
                fb = (sr ^ (sr >> (6 if short else 1))) & 1
                sr = (sr >> 1) | (fb << 14)
            seq = np.array(seq, dtype=np.float64)
            lfsr.append((seq, np.concatenate([[0], np.cumsum(seq)])))
        self.lfsr = lfsr
        tri = list(range(15, -1, -1)) + list(range(16))
        self.tri_nes = np.array(tri, dtype=np.float64)
        dev = [i * 16 for i in range(16)] + [0xFF] + [0xEF - i * 16 for i in range(15)]
        self.tri_dev = np.array(dev, dtype=np.float64)

    def write(self, a, v):
        r = a - 0x4000
        self.reg[r] = v
        if r in (3, 7):
            self.ph[r >> 2] = 0.0
            self.len_ok[r >> 2] = True
        elif r == 0x0B:
            self.len_ok[2] = True
        elif r == 0x0F:
            self.len_ok[3] = True

    @staticmethod
    def integ(phase, step, table, cum, n):
        """box-filtered samples of a stepped periodic table"""
        L = len(table)
        x0 = phase + step * np.arange(n)
        x1 = x0 + step

        def F(x):
            q = np.floor(x / L)
            t = x - q * L
            i = np.minimum(np.floor(t).astype(np.int64), L - 1)
            return q * cum[L] + cum[i] + table[i] * (t - i)
        out = (F(x1) - F(x0)) / step
        return out, (phase + step * n) % L

    def frame(self, writes):
        for a, v in writes:
            if 0x4000 <= a < 0x4018:
                self.write(a, v)
        self.acc += RATE / self.fps
        n = int(self.acc)
        self.acc -= n
        reg = self.reg
        en = reg[0x15]
        out = []
        for c in (0, 1):
            vol = reg[c * 4] & 15
            per = reg[c * 4 + 2] | (reg[c * 4 + 3] & 7) << 8
            if not (en >> c & 1) or per < 8 or not self.len_ok[c] or not vol:
                out.append(np.zeros(n))
                continue
            t = np.array(DUTY[reg[c * 4] >> 6], dtype=np.float64)
            w, self.ph[c] = self.integ(self.ph[c], self.clk / (2 * (per + 1)) / RATE, t,
                                       np.concatenate([[0], np.cumsum(t)]), n)
            out.append(w * vol)
        # triangle
        per = reg[0x0A] | (reg[0x0B] & 7) << 8
        tab = self.tri_dev if self.mix in ("device", "olddevice") else self.tri_nes
        on = (en & 4) and self.len_ok[2] and (reg[8] & 0x7F) and per >= 2
        if on:
            w, self.ph[2] = self.integ(self.ph[2], self.clk / (per + 1) / RATE, tab,
                                       np.concatenate([[0], np.cumsum(tab)]), n)
        else:
            hold = 0.0 if self.mix == "olddevice" else tab[int(self.ph[2]) % 32]
            w = np.full(n, hold)
        out.append(w)
        # noise
        vol = reg[0x0C] & 15
        if (en & 8) and self.len_ok[3] and vol:
            seq, cum = self.lfsr[1 if reg[0x0E] & 0x80 else 0]
            L = len(seq)
            step = self.clk / self.noise_p[reg[0x0E] & 15] / RATE
            k0 = np.floor(self.ph[3] + step * np.arange(n + 1)).astype(np.int64)
            c = (k0 // L) * cum[L] + cum[k0 % L]
            d = np.diff(c)
            cnt = np.diff(k0)
            w = np.where(cnt > 0, d / np.maximum(cnt, 1), seq[k0[:-1] % L])
            self.ph[3] = (self.ph[3] + step * n) % L
            out.append(w * vol)
        else:
            out.append(np.zeros(n))
        if self.solo is not None:
            out = [w if c in self.solo else np.zeros(n) for c, w in enumerate(out)]
        p1, p2, tr, no = out
        if self.mix in ("device", "olddevice"):
            raw = p1 * 17 * 6 + p2 * 17 * (6 if self.mix == "device" else 3) + tr * 5 + no * 51
            dc, self.dc = one_pole(raw, 1 / 1024, self.dc)
            return (raw - dc) * 5.0
        ps = p1 + p2
        pulse = np.where(ps > 0, 95.88 / (8128 / np.maximum(ps, 1e-9) + 100), 0)
        t = tr / 8227 + no / 12241
        tnd = np.where(t > 0, 159.79 / (1 / np.maximum(t, 1e-9) + 100), 0)
        raw = (pulse + tnd) * 40000
        dc, self.dc = one_pole(raw, 1 / 300, self.dc)
        return raw - dc


def render(drv, data, frames, region=0, mix="device", is_sfx=False, solo=None):
    drv.init(region)
    init_log = drv.cpu.log
    drv.cpu.mem[0xC000:0x10000] = bytes(0x4000)
    drv.free = snddrv.DATA
    if is_sfx:
        drv.sfx(data)
    else:
        drv.play(data)
    apu = APU(region, mix, solo)
    for a, v in init_log + drv.cpu.log:   # snd_init / music_play writes ($4015, sweeps)
        apu.write(a, v)
    chunks, cyc = [], []
    for _ in range(frames):
        w, c = drv.frame()
        cyc.append(c)
        chunks.append(apu.frame(w))
    return np.concatenate(chunks), cyc


def write_wav(path, x, rate=RATE):
    if rate == RATE // 2:                  # half rate: average pairs (a small low-pass)
        x = x[:len(x) // 2 * 2].reshape(-1, 2).mean(axis=1)
    x = np.clip(x, -32767, 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(x.tobytes())


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    opt = {"--wav": None, "--mix": "device", "--seconds": None, "--rate": str(RATE), "--solo": None}
    flags = set()
    pos = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in opt:
            opt[a] = args[i + 1]
            i += 2
            continue
        if a.startswith("--"):
            flags.add(a)
        else:
            pos.append(a)
        i += 1
    region = 1 if "--pal" in flags else 0
    solo = None if opt["--solo"] is None else {int(c) for c in opt["--solo"].split(",")}
    src, want = pos[0], pos[1:]
    items = music.parse(open(src).read())
    lib = music.library(items)
    drv = snddrv.Driver()
    for it in items:
        if it["kind"] not in ("song", "sfx") or (it["kind"] == "sfx" and "--sfx" not in flags):
            continue
        if want and it["name"] not in want:
            continue
        data = music.compile_item(it, lib)
        if it["kind"] == "song":
            lines, end_frame = analyse(it["name"], data, it["opts"], region)
            frames = end_frame + int(4 * FPS[region])
        else:
            lines, frames = [f"== sfx {it['name']}: {len(data)} bytes"], int(2 * FPS[region])
        if opt["--seconds"]:
            frames = int(float(opt["--seconds"]) * FPS[region])
        frames = min(frames, int(240 * FPS[region]))
        need_audio = opt["--wav"] is not None
        if need_audio or it["kind"] == "song":
            n = frames if need_audio else min(frames, 3600)
            audio, cyc = render(drv, data, n, region, opt["--mix"], it["kind"] == "sfx", solo)
            lines.append(f"   driver: avg {sum(cyc) // len(cyc)} cycles/frame, max {max(cyc)}")
            if "--voices" in flags:
                rms = lambda x: float(np.sqrt(np.mean(x.astype(np.float64) ** 2))) if len(x) else 0.0
                whole = rms(render(drv, data, n, region, opt["--mix"], it["kind"] == "sfx")[0])
                parts = []
                for c, nm in enumerate(("pulse1", "pulse2", "tri", "noise")):
                    r = rms(render(drv, data, n, region, opt["--mix"], it["kind"] == "sfx", {c})[0])
                    parts.append(f"{nm} {r:.0f} ({100 * r / max(whole, 1):.0f} %)")
                lines.append(f"   voices ({opt['--mix']}): mix {whole:.0f} | " + ", ".join(parts))
            if need_audio:
                os.makedirs(opt["--wav"], exist_ok=True)
                sfx_ = "" if solo is None else "-solo" + "".join(str(c) for c in sorted(solo))
                path = os.path.join(opt["--wav"], f"{it['name']}{sfx_}.wav")
                write_wav(path, audio, int(opt["--rate"]))
                peak = np.max(np.abs(audio)) / 32767
                lines.append(f"   wav: {path} ({len(audio) / RATE:.1f} s, peak {peak:.2f})")
        print("\n".join(lines))


if __name__ == "__main__":
    main()
