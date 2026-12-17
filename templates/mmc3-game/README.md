# NN · MANA SPĒLE (template)

A minimal riga8 game to copy: boot splash, title with the MAKE RIGA credit, a 30-second
round of catching falling stars, a sound v2 song with two sfx, and a QA bot. It is here to be
replaced; [docs/NEW_GAME.md](../../docs/NEW_GAME.md) walks through turning it into your game.

Replace this README with your game's: the pitch, how to play, design notes, QA results.

## Controls

| Button | Action |
|---|---|
| ←/→ | walk |
| Start | start a round (title), back to the title (game over) |

## Build and test

```sh
make                                                            # -> build/mmc3-game.nes
python3 qa/bot.py                                               # bot on cynes
PYTHONPATH=../../qa/harness/infones/as_cynes python3 qa/bot.py  # bot on InfoNES (the console's core)
python3 ../../qa/harness/smoke.py build/mmc3-game.nes           # every emulator, NTSC/PAL/Dendy
```

## Files

| File | What |
|---|---|
| `Makefile` | `NAME`, `PROFILE = mmc3`, `CHR_KB`, then `include ../../engine/game.mk` |
| `art.py` | tiles as ASCII art (`tools/chr.py`) -> `build/game.chr`, `build/tiles.h` |
| `songs.txt` | music and sfx in sound v2 notation ([docs/reference/MUSIC_GUIDE.md](../../docs/reference/MUSIC_GUIDE.md)) -> `build/music.h` |
| `src/main.c` | the game |
| `qa/bot.py` | plays the ROM through RAM (labels from `build/labels.txt`) and checks it |
| `PROGRESS.md` | what is done, what is next, QA numbers |

## QA

| Run | Result |
|---|---|
| `qa/bot.py` cynes / InfoNES | PASS / PASS (16 stars caught, 0 missed, round 1797 frames) |
