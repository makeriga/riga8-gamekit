#!/usr/bin/env python3
"""Run QA over many games and print a summary table (used by `make test` / `make smoke` and CI).

    scripts/qa.py bots  [--quick] [--emus cynes,infones] [--jobs N] [--timeout S] [--shard K/N] [DIR ...]
    scripts/qa.py smoke [--frames 3000] [--jobs N] [--timeout S] [--shard K/N] [DIR ...]

DIR is a game folder (games/NN-name, tv/NAME, templates/x); default: every games/NN-name and tv/NAME.
--shard K/N keeps every Nth folder starting at the Kth (CI splits the games over N runners).

bots: runs DIR/qa/bot.py from DIR once per emulator. InfoNES (the riga8 console's core) runs
the same bot through the drop-in `cynes` module in qa/harness/infones/as_cynes. Arguments:
  full mode   DIR/qa/bot.args (one line), else none
  --quick     DIR/qa/bot.quick (one line) if the game has one, else QUICK below, else bot.args
A game without qa/bot.py is skipped with a note.

smoke: qa/harness/smoke.py on DIR/build/*.nes (monkey input on every emulator, NTSC/PAL/Dendy),
or `make smoke` in DIR when its Makefile has that target (games whose labels need converting).

Logs: qa/results/qa/<game>.<emu>.log (gitignored). Exit status 1 if anything failed.
"""
import argparse
import glob
import os
import shlex
import signal
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "qa", "results", "qa")
INFONES_SHIM = os.path.join(ROOT, "qa", "harness", "infones", "as_cynes")
INFONES_LIB = os.environ.get("INFONES_LIB", os.path.join(ROOT, "qa", "harness", "infones", "build",
                                                         "libriga8_infones.so"))

# Quick-mode bot arguments for games that have no qa/bot.quick of their own: a short but real
# run of each game's main check (a few minutes at most on one core). New games: put a
# qa/bot.quick file in the game folder instead of editing this table.
QUICK = {
    "01-sprotu-karba": "--frames 6000",
    "02-riga-type": "--mode play --frames 6000",
    "03-pirma-egle": "cpu --seeds 1",
    "04-bluka-vilksana": "--frames 8000",
    "05-saluts": "fair --rounds 2",
    "07-trolejbuss": "--games 1",
    "08-kaijas": "--test duel --rounds 2 --short 20",
    "09-egle-pari-ielai": "--frames 7200 --need-level 2",
    "10-brainrot-balzams": "--rounds 20",
    "11-dziesmu-svetki": "--quick",
    "12-novuss-86": "demo --shots 30",
    "13-orc-invaders": "--quick",
    "14-zupas-maris": "--quick",
    "15-lacplesis-un-koknesis": "moves --frames 3000",
    "16-hangars": "--frames 3000",
    "18-kebab": "play --frames 6000",
    "19-varnas": "--days 1 --quiet",
    "20-majup": "--only 1",
    "21-saules-kauja": "saves specials combo finish ladder --quick",   # pairs/mirror: full run
    "22-vaveru-kars": "cpu 1",
}


def default_env():
    env = dict(os.environ)
    if "JSNES_DIR" not in env:   # where scripts/setup.sh puts jsnes (smoke.py's own default last)
        cache = os.environ.get("RIGA8_CACHE", os.path.expanduser("~/.cache/riga8"))
        for d in (os.path.join(cache, "jsnes"),):
            if os.path.isdir(os.path.join(d, "node_modules", "jsnes")):
                env["JSNES_DIR"] = d
                break
    env.setdefault("BOT_CKPT", os.path.join(OUT, "ckpt"))
    env["PYTHONUNBUFFERED"] = "1"
    return env


def one_line(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def bot_args(d, quick):
    name = os.path.basename(os.path.normpath(d))
    full = one_line(os.path.join(d, "qa", "bot.args")) or ""
    if not quick:
        return full
    own = one_line(os.path.join(d, "qa", "bot.quick"))
    if own is not None:
        return own
    return QUICK.get(name, full)


def has_target(d, target):
    try:
        with open(os.path.join(d, "Makefile")) as f:
            return any(ln.startswith(target + ":") for ln in f)
    except OSError:
        return False


def run(cmd, cwd, env, log, timeout):
    t0 = time.time()
    with open(log, "w") as f:
        f.write(f"$ (cd {os.path.relpath(cwd, ROOT)} && {cmd})\n")
        f.flush()
        p = subprocess.Popen(cmd, shell=True, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT,
                             start_new_session=True)
        try:
            rc = p.wait(timeout=timeout)
            status = "PASS" if rc == 0 else f"FAIL({rc})"
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)   # the bot and everything it started
            p.wait()
            status = f"TIMEOUT({timeout}s)"
    return status, time.time() - t0


def last_line(log):
    try:
        with open(log, errors="replace") as f:
            lines = [ln.strip() for ln in f if ln.strip()]
        return lines[-1][:70] if len(lines) > 1 else ""
    except OSError:
        return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["bots", "smoke"])
    ap.add_argument("dirs", nargs="*")
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--emus", default="cynes,infones")
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    ap.add_argument("--timeout", type=int, default=0, help="seconds per run (default: smoke 900, quick bots 1800, full bots 3600)")
    ap.add_argument("--frames", type=int, default=3000, help="smoke: frames of monkey input")
    ap.add_argument("--shard", default="1/1", help="K/N: run every Nth folder, starting at the Kth")
    a = ap.parse_args()
    dirs = a.dirs or sorted(glob.glob(os.path.join(ROOT, "games", "[0-9]*"))) + sorted(glob.glob(os.path.join(ROOT, "tv", "*")))
    dirs = [os.path.abspath(d) for d in dirs if os.path.isdir(d)]
    k, n = (int(x) for x in a.shard.split("/"))
    dirs = dirs[k - 1::n]
    timeout = a.timeout or (900 if a.what == "smoke" else 1800 if a.quick else 3600)
    env = default_env()
    os.makedirs(OUT, exist_ok=True)

    jobs, skipped = [], []
    for d in dirs:
        name = os.path.basename(d)
        if a.what == "smoke":
            roms = glob.glob(os.path.join(d, "build", "*.nes"))
            if not roms:
                skipped.append((name, "smoke", "no build/*.nes (run make)"))
                continue
            if has_target(d, "smoke"):   # games with their own label format (13, 14) wrap smoke.py
                cmd = "make -s smoke"
            else:
                cmd = f"{shlex.quote(sys.executable)} {shlex.quote(os.path.join(ROOT, 'qa', 'harness', 'smoke.py'))} " \
                      f"{shlex.quote(roms[0])} --frames {a.frames}"
            jobs.append((name, "smoke", cmd, d, env))
            continue
        if not os.path.isfile(os.path.join(d, "qa", "bot.py")):
            skipped.append((name, "-", "no qa/bot.py"))
            continue
        args = bot_args(d, a.quick)
        for emu in a.emus.split(","):
            e = dict(env)
            if emu == "infones":
                if not os.path.isfile(INFONES_LIB):
                    skipped.append((name, emu, "no InfoNES runner: bash qa/harness/infones/build.sh"))
                    continue
                e["PYTHONPATH"] = INFONES_SHIM + (os.pathsep + e["PYTHONPATH"] if e.get("PYTHONPATH") else "")
            elif emu != "cynes":
                sys.exit(f"unknown emulator {emu} (cynes, infones)")
            jobs.append((name, emu, f"{shlex.quote(sys.executable)} qa/bot.py {args}".strip(), d, e))

    def work(job):
        name, emu, cmd, d, e = job
        log = os.path.join(OUT, f"{name}.{emu}.log")
        status, secs = run(cmd, d, e, log, timeout)
        print(f"  {status:13s} {name} [{emu}] {secs:.0f}s", flush=True)
        return name, emu, status, secs, log

    print(f"{a.what}: {len(jobs)} runs, {a.jobs} at a time, logs in {os.path.relpath(OUT, ROOT)}/", flush=True)
    t0 = time.time()
    # longest-first would need history; games are roughly sorted by size, so start from the end
    with ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        results = list(ex.map(work, list(reversed(jobs))))
    results.sort()

    print(f"\n{'game':28s} {'run':8s} {'result':13s} {'time':>6s}  last line of the log")
    for name, emu, status, secs, log in results:
        print(f"{name:28s} {emu:8s} {status:13s} {secs:5.0f}s  {last_line(log)}")
    for name, emu, why in skipped:
        print(f"{name:28s} {emu:8s} {'SKIP':13s} {'':6s}  {why}")
    bad = [r for r in results if r[2] != "PASS"]
    print(f"\n{len(results) - len(bad)}/{len(results)} passed, {len(skipped)} skipped, "
          f"{time.time() - t0:.0f}s wall")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
            f.write(f"### {a.what}{' (quick)' if a.quick else ''}\n\n| game | run | result | time |\n|---|---|---|---|\n")
            for name, emu, status, secs, _ in results:
                f.write(f"| {name} | {emu} | {status} | {secs:.0f}s |\n")
            for name, emu, why in skipped:
                f.write(f"| {name} | {emu} | skipped: {why} | |\n")
            f.write("\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
