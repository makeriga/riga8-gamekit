#!/usr/bin/env python3
"""The drill check, shared by every game's qa/musiccheck.py (docs/MUSIC_GUIDE.md, section 1b).

The owner on the console, December 2026: "it sounds like someone is drilling a wall". What made
it: a loud square wave low in the register (the "body" on pulse 1 at volume 15, A2-C4) playing
chords as per-frame arpeggios (arp=|0,4,7: a new pitch every frame, a 20 Hz warble). Per song,
played by the real driver (engine/sound.s on a 6502 core) frame by frame, one pass to the loop
jump (a sting to its end + 1 s):

  low     frames in which a pulse channel sounds below C4 (under 254 Hz, a quarter tone under
          C4) at volume 6 or more: the bass lives on the triangle only (must be 0)
  arp     the longest run of a per-frame arpeggio on a pulse channel: pitch steps of a
          semitone or more no more than 2 frames apart (a slow arpeggio, 3+ frames a step,
          and vibrato do not count) (<= 0.25 s)
  loud    per pulse channel, the share of the time it sounds at volume 12 or more (<= 30 %)

    python3 qa/breath.py FILE.txt [SONG ...]      # the table, exit 1 when a song fails
    python3 qa/breath.py games/NN-name            # every songs file of one game (below)
    python3 qa/breath.py --all                    # every game's songs files (the rollout list)
                                                  # (game 12's own driver: its tools/gen_sound.py voice streams)

From a game's qa/musiccheck.py (the game's own qa/breath.py has another job, so load this one
by its path):

    spec = importlib.util.spec_from_file_location("drill", os.path.join(ROOT, "qa", "breath.py"))
    drill = importlib.util.module_from_spec(spec); spec.loader.exec_module(drill)
    res = drill.measure(path); print("\\n".join(drill.table(res))); bad = drill.verdict(res)
"""
import glob
import math
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import music  # noqa: E402
import render_music as rm  # noqa: E402
import snddrv  # noqa: E402

CPU = 1789773
LOW_HZ = 254.0          # a quarter tone under C4 (261.6 Hz): vibrato on C4 stays above it
LOW_VOL = 6
ARP_MAX = 0.25          # s
ARP_STEP = 0.75         # semitones: a smaller change is vibrato or a slide
ARP_GAP = 2             # frames: steps further apart are a slow arpeggio
LOUD_VOL = 12
LOUD_MAX = 30.0         # %


def _frames(data):
    """frames of one pass (to the loop jump; a sting: to its end + 1 s)"""
    chans = [rm.walk(data, c) for c in range(4)]
    loops = [c[1] for c in chans if c[1] is not None]
    end = max([c[2] for c in chans] + [1])
    rf = rm.row_frames(data, 0, end + 1)
    end_f = rf[min(end, len(rf) - 1)]
    return (end_f if loops else end_f + 60), bool(loops)


def log_song(drv, data, frames):
    """[(freq, vol) of pulse 1, (freq, vol) of pulse 2] per frame (freq 0 = silent)"""
    drv.init(0)
    init_log = drv.cpu.log
    drv.cpu.mem[0xC000:0x10000] = bytes(0x4000)
    drv.free = snddrv.DATA
    drv.play(data)
    reg = [0] * 0x18
    ok = [False, False]

    def wr(a, v):
        r = a - 0x4000
        if 0 <= r < 0x18:
            reg[r] = v
            if r in (3, 7):
                ok[r >> 2] = True
    for a, v in init_log + drv.cpu.log:
        wr(a, v)
    log = []
    for _ in range(frames):
        for a, v in drv.frame()[0]:
            wr(a, v)
        st = []
        for c in (0, 1):
            vol = reg[c * 4] & 15
            per = reg[c * 4 + 2] | (reg[c * 4 + 3] & 7) << 8
            on = (reg[0x15] >> c & 1) and per >= 8 and ok[c] and vol
            st.append((CPU / (16 * (per + 1)), vol) if on else (0.0, 0))
        log.append(st)
    return log


def analyse(log):
    n = max(1, len(log))
    low = sum(1 for st in log if any(0 < f < LOW_HZ and v >= LOW_VOL for f, v in st))
    lowest = min((f for st in log for f, v in st if f and v >= LOW_VOL), default=0)
    arp, loud = [0, 0], [0.0, 0.0]
    for c in (0, 1):
        steps = []
        for i in range(1, len(log)):
            f0, f1 = log[i - 1][c][0], log[i][c][0]
            if f0 and f1 and abs(12 * math.log2(f1 / f0)) >= ARP_STEP:
                steps.append(i)
        best, start = 0, None
        for k, i in enumerate(steps):
            if k and i - steps[k - 1] <= ARP_GAP:
                best = max(best, i - start + 1)
            else:
                start = i
        arp[c] = best
        loud[c] = 100.0 * sum(1 for st in log if st[c][1] >= LOUD_VOL) / n
    return {"low": low, "lowest": lowest, "arp": [a / rm.FPS[0] for a in arp], "loud": loud}


def read_songs(path):
    """the text of a songs file as the game's Makefile compiles it: songsN.txt (N >= 2) comes
    after the kit of the game's songs.txt (everything up to its "# ---- end kit" line), if the
    file does not hold its own kit"""
    text = open(path).read()
    base = os.path.join(os.path.dirname(path), "songs.txt")
    if re.fullmatch(r"songs\d+\.txt", os.path.basename(path)) and os.path.exists(base) \
            and not re.search(r"^# ---- end kit", text, re.M):
        kit = open(base).read()
        m = re.search(r"^# ---- end kit.*\n", kit, re.M)
        if m:
            return kit[:m.end()] + text
    return text


prepare = read_songs   # the name an earlier version used


def measure(path, want=None):
    """{song: analysis} for the songs of a songs file"""
    items = music.parse(read_songs(path))
    lib = music.library(items)
    drv = snddrv.Driver()
    out = {}
    for it in items:
        if it["kind"] != "song" or (want and it["name"] not in want):
            continue
        data = music.compile_item(it, lib)
        frames, _ = _frames(data)
        out[it["name"]] = analyse(log_song(drv, data, frames))
    return out


def own_engine(game):
    """games with their own sound driver (12: src/sound.s, songs in tools/gen_sound.py): the module
    pair gen_sound / music_check of the game's tools folder, or None"""
    d = os.path.join(game, "tools")
    if os.path.exists(os.path.join(d, "gen_sound.py")) and os.path.exists(os.path.join(d, "music_check.py")):
        return d
    return None


def log_own(G, mc, voices, frames):
    """[(freq, vol) of pulse 1, (freq, vol) of pulse 2] per frame from the voice streams, played the way
    the game's driver plays them (music_check.play: note, rest, volume, decay, gate, frame by frame)"""
    pl = [mc.play(v, frames)[0] if v else [(0, 0, 0, 0)] * frames for v in voices]
    log = []
    for i in range(frames):
        st = []
        for k in (0, 1):
            on, ni, vol, _duty = pl[k][i]
            st.append((G.freq(G.BASE + ni), vol) if on and vol else (0.0, 0))
        log.append(st)
    return log


def measure_own(game, want=None):
    """{song: analysis} for a game with its own engine; one pass to the loop jump (a sting to its end + 1 s).
    The melody is voice 0 (pulse 1) and the second voice voice 2 (pulse 2), as in tools/gen_sound.py SONGS"""
    d = own_engine(game)
    sys.path.insert(0, d)
    import gen_sound as G  # noqa: E402
    import music_check as mc  # noqa: E402
    out = {}
    for name, a, b, c, dr in G.SONGS:
        if want and name not in want:
            continue
        _, mark, end = mc.play(a, 20000)
        total = end if a[-1] == 0xFE else end + 60
        out[name] = analyse(log_own(G, mc, (a, c), total))
    return out


def loudness(audio, rate=rm.RATE):
    """K-weighted loudness of a render in LU (the ITU BS.1770 filter, without gating; a level
    the ear agrees with better than plain RMS: low notes count less, the presence region more)"""
    import numpy as np
    x = np.asarray(audio, dtype=np.float64) / 32768.0
    if not len(x):
        return -99.0
    f0, G, Q = 1681.974450955533, 3.999843853973347, 0.7071752369554196
    K = math.tan(math.pi * f0 / rate)
    Vh = 10 ** (G / 20)
    Vb = Vh ** 0.4996667741545416
    a0 = 1 + K / Q + K * K
    b1 = [(Vh + Vb * K / Q + K * K) / a0, 2 * (K * K - Vh) / a0, (Vh - Vb * K / Q + K * K) / a0]
    a1 = [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    f0, Q = 38.13547087602444, 0.5003270373238773
    K = math.tan(math.pi * f0 / rate)
    a0 = 1 + K / Q + K * K
    b2, a2 = [1, -2, 1], [1, 2 * (K * K - 1) / a0, (1 - K / Q + K * K) / a0]
    X = np.fft.rfft(x)
    z = np.exp(-1j * np.pi * np.arange(len(X)) / (len(X) - 1 if len(X) > 1 else 1))
    h = lambda b, a: (b[0] + b[1] * z + b[2] * z * z) / (a[0] + a[1] * z + a[2] * z * z)
    w = np.abs(X * h(b1, a1) * h(b2, a2)) ** 2
    w[1:-1] *= 2
    ms = w.sum() / len(x) ** 2
    return -0.691 + 10 * math.log10(ms + 1e-12)


def _note(f):
    return rm.note_name(round(12 * math.log2(f / 65.406))) if f else "-"


def problems(m):
    p = []
    if m["low"]:
        p.append(f"pulse below C4 at volume {LOW_VOL}+ for {m['low']} frames (down to {_note(m['lowest'])})")
    for c in (0, 1):
        if m["arp"][c] > ARP_MAX:
            p.append(f"pulse {c + 1}: a per-frame arpeggio held {m['arp'][c]:.2f} s")
        if m["loud"][c] > LOUD_MAX:
            p.append(f"pulse {c + 1} at volume {LOUD_VOL}+ {m['loud'][c]:.0f} % of the time")
    return p


def table(res):
    lines = [f"drill: {'song':12} {'low':>5} {'lowest':>6} {'arp1 s':>6} {'arp2 s':>6} {'loud1%':>6} {'loud2%':>6}  verdict"]
    for k, m in res.items():
        lines.append(f"drill: {k:12} {m['low']:5d} {_note(m['lowest']):>6} {m['arp'][0]:6.2f} {m['arp'][1]:6.2f} "
                     f"{m['loud'][0]:6.0f} {m['loud'][1]:6.0f}  {'ok' if not problems(m) else 'DRILL'}")
    return lines


def verdict(res):
    """['song: problem', ...] (empty = no drill)"""
    return [f"{k}: {p}" for k, m in res.items() for p in problems(m)]


def game_files(game):
    """a game's songs files: songs*.txt and music/songs*.txt, plus the songs files its build
    generated (build/*.txt that hold songs, e.g. 10's microgame cues from cues.py: run make first)"""
    files = sorted(glob.glob(os.path.join(game, "songs*.txt")) + glob.glob(os.path.join(game, "music", "songs*.txt")))
    for f in sorted(glob.glob(os.path.join(game, "build", "*.txt"))):
        if re.fullmatch(r"s\d+\.txt", os.path.basename(f)):      # a songsN.txt behind its kit (the Makefile's copy)
            continue
        try:
            if any(ln.startswith("song ") for ln in open(f)):
                files.append(f)
        except (OSError, UnicodeDecodeError):
            pass
    return files


def _game(game):
    bad = []
    if own_engine(game):
        res = measure_own(game)
        print("== tools/gen_sound.py (the game's own sound driver)")
        print("\n".join(table(res)))
        bad += [f"gen_sound.py: {q}" for q in verdict(res)]
    for f in game_files(game):
        res = measure(f)
        print(f"== {os.path.relpath(f, game)}")
        print("\n".join(table(res)))
        bad += [f"{os.path.relpath(f, game)}: {q}" for q in verdict(res)]
    for q in bad:
        print("DRILL", q)
    print(f"drill check: {'pass' if not bad else f'{len(bad)} problem(s)'}")
    return bool(bad)


def _all():
    files = sorted(glob.glob(os.path.join(ROOT, "games", "*", "songs*.txt")) +
                   glob.glob(os.path.join(ROOT, "games", "*", "music", "songs*.txt")))
    games = {}
    for f in files:
        g = os.path.relpath(f, os.path.join(ROOT, "games")).split(os.sep)[0]
        try:
            res = measure(f)
        except Exception as e:                       # noqa: BLE001 (a file that needs its game's build)
            print(f"{os.path.relpath(f, ROOT)}: not measured ({type(e).__name__}: {e})")
            continue
        bad = [k for k, m in res.items() if problems(m)]
        games.setdefault(g, [0, 0, []])
        games[g][0] += len(res)
        games[g][1] += len(bad)
        games[g][2] += bad
        print(f"{os.path.relpath(f, ROOT)}: {len(bad)}/{len(res)} songs drill" + (f" ({', '.join(bad)})" if bad else ""))
        sys.stdout.flush()
    for gdir in sorted(glob.glob(os.path.join(ROOT, "games", "*"))):      # games with their own sound driver
        if own_engine(gdir):
            res = measure_own(gdir)
            bad = [k for k, m in res.items() if problems(m)]
            g = os.path.basename(gdir)
            games[g] = [len(res), len(bad), bad]
            print(f"{g}/tools/gen_sound.py: {len(bad)}/{len(res)} songs drill" + (f" ({', '.join(bad)})" if bad else ""))
    print("\nper game (songs that drill / songs):")
    for g, (n, b, _) in games.items():
        print(f"  {g:28} {b:2d}/{n:2d}  {'DRILL' if b else 'ok'}")
    return any(b for _, b, _ in games.values())


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args[0] == "--all":
        sys.exit(1 if _all() else 0)
    if os.path.isdir(args[0]):
        sys.exit(1 if _game(args[0]) else 0)
    res = measure(args[0], set(args[1:]) or None)
    print("\n".join(table(res)))
    bad = verdict(res)
    for q in bad:
        print("DRILL", q)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
