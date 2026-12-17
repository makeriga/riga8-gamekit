"""The console info block ($5FF8-$5FFF, docs/CONSOLE.md) in bots.

The InfoNES harness answers it like the console (on by default), so a game there starts in the
console's language. A check of the emulator / web player case (the game's own language menu,
kept in battery RAM over a reset or power cycle) runs without it:

    from console_info import no_console_info, without_console_info
    with no_console_info(nes):      # this NES (set before its reset) and every NES() made inside
        ...
    @without_console_info           # a check function that makes its own NES()
    def check_english(): ...

It sets NES_CONSOLE_INFO=0 while it runs (read by the InfoNES library at each NES()) and
switches a running InfoNES off with nes.console_info. cynes, fceux and the other emulators never
answer those reads, so it changes nothing there.
"""
import contextlib
import functools
import os


@contextlib.contextmanager
def no_console_info(nes=None):
    old = os.environ.get("NES_CONSOLE_INFO")
    live = nes is not None and hasattr(nes, "console_info")
    was = nes.console_info if live else None
    os.environ["NES_CONSOLE_INFO"] = "0"
    if live:
        nes.console_info = False
    try:
        yield
    finally:
        if old is None:
            os.environ.pop("NES_CONSOLE_INFO", None)
        else:
            os.environ["NES_CONSOLE_INFO"] = old
        if live and nes._alive:
            nes.console_info = was


def without_console_info(fn):
    """decorator: run fn (and every NES() it makes) with no_console_info()"""
    @functools.wraps(fn)
    def run(*a, **k):
        with no_console_info():
            return fn(*a, **k)
    return run
