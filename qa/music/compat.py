#!/usr/bin/env python3
"""Sound driver compatibility check: every song and sfx of every engine game in games/ played
by a reference copy of the driver (e.g. the last committed engine/sound.s) and by the current
engine/sound.s on the 6502 core, comparing every APU register write frame by frame (NTSC and
PAL), with sfx fired over the music (interrupting each other), music_stop and a replay; plus
a second run per song that also drives snd_volume / snd_fade / snd_duck. Also qa/music-demo.

    python3 qa/music/compat.py REF_ENGINE_DIR [--tree TREE] [-v] [games...]

Songs come from the games' built sources (run make first): every file the game build
generates with tools/music.py (all songs*.txt of the Makefiles: banks, kits, stage songs),
tools/songbanks.py or gen_songs.py, i.e. exactly the bytes in the ROMs. Each song is played
on the driver build its game uses (full when music.h says MUSIC_V2, else lean); v1 songs and
all sfx also on the other build. Reports driver cycles (avg / max per frame, JSR..RTS of
snd_update) of both drivers per game; -v per song."""
import glob
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import snddrv     # noqa: E402

FRAMES = int(os.environ.get("FRAMES", "1500"))
GENERATORS = ("tools/music.py", "tools/songbanks.py", "gen_songs.py")


def arrays(text):
    return {m[1]: [int(x, 0) for x in m[2].replace("\n", "").split(",") if x.strip()]
            for m in re.finditer(r"(\w+)\s*\[\s*\d*\s*\]\s*=\s*\{([^}]*)\}", text)
            if re.fullmatch(r"[\d\s,xXa-fA-F]*", m[2])}


def collect(gdir):
    """(full driver?, {song name: bytes}, [sfx bytes]) of a built game, None if it has no
    sound-engine music"""
    data, found = {}, False
    for f in sorted(glob.glob(os.path.join(gdir, "build", "*.[ch]")) + glob.glob(os.path.join(gdir, "src", "songs_b*.c"))):
        text = open(f, errors="replace").read()
        if not any(g in text[:200] for g in GENERATORS):
            continue
        found = True
        data.update({k: v for k, v in arrays(text).items() if k.startswith(("song_", "mus_", "sfx_"))})
    if not found:
        return None
    try:
        full = "#define MUSIC_V2" in open(os.path.join(gdir, "build", "music.h")).read()
    except OSError:
        full = True
    songs = {k: v for k, v in data.items() if not k.startswith("sfx_")}
    sfx = [v for k, v in data.items() if k.startswith("sfx_")]
    return full, songs, sfx


def run(drv, song, sfx, region, frames, vol=False):
    drv.init(region)
    drv.cpu.mem[0xC000:0x10000] = bytes(0x4000)
    drv.free = snddrv.DATA
    a_song = drv.load(song)
    a_sfx = [drv.load(s) for s in sfx]
    drv.play(a_song)
    log, cyc = [], []
    for f in range(frames):
        if a_sfx and f >= 60 and f % 37 == 5:
            drv.sfx(a_sfx[(f // 37) % len(a_sfx)])
        if vol:                     # volume API: duck, set, fade out / in, odd rates
            if f == 30:
                drv._call("snd_duck", 6)
            if f == 120:
                drv._call("snd_volume", 9)
            if f == 200:
                drv.fade(0, 3)
            if f == 260:
                drv.fade(15, 2)
            if f == 330:
                drv._call("snd_duck", 15)
                drv.fade(4, 1)
            if f == 400:
                drv._call("snd_duck", 11)
                drv._call("snd_volume", 13)
        if f == frames - 300:
            drv._call("music_stop")
        if f == frames - 240:
            drv.play(a_song)
        w, c = drv.frame()
        log.append(w)
        cyc.append(c)
    return log, cyc


def main():
    args = sys.argv[1:]
    verbose = "-v" in args
    args = [a for a in args if a != "-v"]
    tree = ROOT
    if "--tree" in args:
        i = args.index("--tree")
        tree = args[i + 1]
        del args[i:i + 2]
    ref_dir, only = args[0], args[1:]
    drv = {}
    for full in (False, True):
        drv["ref", full] = snddrv.Driver(engine=ref_dir, v2=full)
        drv["new", full] = snddrv.Driver(v2=full)
    fails = 0
    tot = {k: [0, 0, 0] for k in ("ref", "new")}
    for gdir in sorted(glob.glob(os.path.join(tree, "games", "[0-9]*"))) + [os.path.join(tree, "qa", "music-demo")]:
        game = os.path.basename(gdir)
        if only and not any(game.startswith(o) for o in only):
            continue
        got = collect(gdir)
        if got is None:
            continue
        full, songs, sfx = got
        if not songs and not sfx:
            continue
        bad, gt = [], {k: [0, 0, 0] for k in ("ref", "new")}
        for name, song in songs.items():
            v1 = song[0] != 0
            builds = (full, not full) if v1 else (True,)
            st = {k: [0, 0, 0] for k in ("ref", "new")}
            for b in builds:
                for region, n, vol in ((0, FRAMES, False), (1, 600, False), (0, 600, True)):
                    lr, cr = run(drv["ref", b], song, sfx, region, n, vol)
                    ln, cn = run(drv["new", b], song, sfx, region, n, vol)
                    diff = [i for i in range(n) if lr[i] != ln[i]]
                    if diff:
                        bad.append(f"{name}/{'full' if b else 'lean'}/{('ntsc', 'pal')[region]}"
                                   f"{'/vol' if vol else ''} frame {diff[0]}")
                    if b == full and not vol:   # cycles: the game's own build, plain playback
                        for k, c in (("ref", cr), ("new", cn)):
                            for t in (st[k], gt[k], tot[k]):
                                t[0] += sum(c)
                                t[1] += len(c)
                                t[2] = max(t[2], max(c))
            if verbose:
                print(f"    {name:24s} " + "  ".join(f"{k} {s // max(m, 1):5d}/{x:5d}" for k, (s, m, x) in st.items()))
        fails += bool(bad)
        cyc = "  ".join(f"{k} {s // max(m, 1)}/{x}" for k, (s, m, x) in gt.items())
        print(f"{'FAIL' if bad else 'PASS'} {game} ({'full' if full else 'lean'}): {len(songs)} songs, {len(sfx)} sfx;"
              f" cycles avg/max {cyc}" + (f"; writes differ: {', '.join(bad[:4])}" if bad else ""))
    for k, (s, n, mx) in tot.items():
        print(f"{k} driver: avg {s // max(n, 1)} cycles/frame, max {mx}")
    print("compat:", "PASS" if not fails else f"FAIL ({fails})")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
