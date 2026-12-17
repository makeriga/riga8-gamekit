"""Drop-in `cynes` replacement that runs InfoNES instead.

    PYTHONPATH=qa/harness/infones/as_cynes python3 games/01-sprotu-karba/qa/bot.py

The bot's `from cynes import NES` then gets qa/harness/infones.py's NES (NTSC).
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from infones import NES  # noqa: E402,F401
