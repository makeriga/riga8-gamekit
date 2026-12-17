"""Headless fceux runs that do not depend on (or change) ~/.fceux.

    from fceux_run import run_fceux
    r = run_fceux(rom, lua_script, region=1, env={"RIGA8_OUT": ...}, timeout=900)

Every run gets a private, throw-away HOME with its own fceux.cfg that sets the region
explicitly (SDL.PAL = 0 NTSC / 1 PAL / 2 Dendy, SDL.AutoDetectPAL = 0, so the ROM's file
name no longer decides PAL: no "(E)" copies needed). So
  - a Dendy/PAL setting left in the shared ~/.fceux/fceux.cfg by an earlier run cannot leak in,
  - the battery save (~/.fceux/sav/NAME.sav) of an earlier run cannot carry over: the
    cartridge starts blank, as in cynes / InfoNES / jsnes,
  - nothing is written back to the shared config.
Pass home=DIR to keep one HOME across several runs on purpose (e.g. to test that a .sav
survives); it is created and given the config if needed, and not deleted.
"""
import os
import shutil
import subprocess
import tempfile

FCEUX = "/usr/games/fceux" if os.path.exists("/usr/games/fceux") else (shutil.which("fceux") or "fceux")
REGIONS = {"ntsc": 0, "pal": 1, "dendy": 2}


def fceux_home(region=0, home=None):
    """Create (or reuse) a HOME whose fceux.cfg forces `region` (0/1/2 or ntsc/pal/dendy)."""
    region = REGIONS.get(region, region)
    home = home or tempfile.mkdtemp(prefix="riga8-fceux-")
    os.makedirs(os.path.join(home, ".fceux"), exist_ok=True)
    with open(os.path.join(home, ".fceux", "fceux.cfg"), "w") as f:
        f.write(f"SDL.AutoDetectPAL = 0\nSDL.PAL = {region}\nSDL.Sound = 0\n")
    return home


def fceux_env(region=0, home=None, env=None):
    """os.environ + env, with HOME pointing at a private fceux home (see fceux_home)."""
    e = {**os.environ, **(env or {})}
    e.pop("FCEUX_HOME", None)
    e["HOME"] = fceux_home(region, home)
    return e


def run_fceux(rom, lua, region=0, env=None, timeout=900, args=(), home=None):
    """xvfb-run fceux --loadlua LUA ROM with a private HOME; returns the CompletedProcess.
    Raises subprocess.TimeoutExpired like subprocess.run."""
    region = REGIONS.get(region, region)
    e = fceux_env(region, home, env)
    try:
        return subprocess.run(["xvfb-run", "-a", FCEUX, "--sound", "0", "--pal", str(region), *args,
                               "--loadlua", lua, rom], capture_output=True, timeout=timeout, env=e)
    finally:
        if home is None:
            shutil.rmtree(e["HOME"], ignore_errors=True)
