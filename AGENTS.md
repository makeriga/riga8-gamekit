# AGENTS.md: guide for coding agents

This repository is the **RĪGA-8 game kit**: the engine, tools, test harness and rules for making
NES-format games for the RĪGA-8 console (MAKE RIGA makerspace, Rīga). You are here to make or
improve one game in `games/NN-name/` for the person you work with. Read this file before you
change anything; it is short on purpose and points to the rest.

## The console, and what its core cannot do

RĪGA-8 is an RP2350 board running the **InfoNES** core (firmware: makeriga/riga8-fw) that loads
`.nes` ROMs from a microSD card. A game is an ordinary cartridge image. The engine's MMC3 profile
gives 256 KB PRG, up to 256 KB CHR, 8 KB battery RAM (saved to the card) and scanline IRQ splits.

Do not depend on what the core cannot do:

- **Pixel rows 0-3 and 236-239 are not drawn.** Keep HUD, text and anything important in rows
  8-231 (nametable tile rows 1-28).
- **Its palette is more saturated** than most emulators' (browns turn orange or red, dark blues
  violet). Judge colours on InfoNES screenshots, not only cynes or fceux.
- **8 sprites per scanline.** Plan flicker (rotate the draw order) where crowds happen.
- **Sprite-0 hit is computed once per frame**, and there are no mid-scanline effects. Use MMC3 IRQ
  splits, and keep the first line of a split blank (it is half old, half new).
- The console is NTSC, but write every speed and timer through `fps` / `SECS()` so PAL and Dendy
  machines play at the same real-time speed.

Details: [qa/harness/infones/README.md](qa/harness/infones/README.md). The full rules:
[docs/RULES.md](docs/RULES.md).

## Layout

| Path | What |
|---|---|
| `games/NN-name/` | One game, one ROM: `make` there gives `build/*.nes`. Its `metadata.txt` is the console's game card ([docs/reference/METADATA.md](docs/reference/METADATA.md)). |
| `templates/mmc3-game/` | A minimal complete game to copy ([docs/NEW_GAME.md](docs/NEW_GAME.md)) |
| `engine/` | The shared C runtime for cc65: `riga8.h` API, MMC3 and NROM profiles, sound v2, boot logo, high scores. [engine/README.md](engine/README.md), including "Rules learned the hard way" |
| `tools/` | CHR builder with the Latvian font (`chr.py`), music compiler (`music.py`), music renderer, bank checker, game card builder (`metadata.py`) |
| `qa/harness/` | `smoke.py` (cynes, InfoNES, nes-py, jsnes, fceux NTSC/PAL/Dendy), `play.py` (hand play from a script), the InfoNES runner |
| `qa/romtest-mmc3/` | A working MMC3 example and engine self-test |
| `docs/` | [RULES.md](docs/RULES.md), [NEW_GAME.md](docs/NEW_GAME.md), [PACKING.md](docs/PACKING.md), [RECIPE.md](docs/RECIPE.md); `reference/` (game card, console, music, graphics, quality bar); `briefs/` (playtest, presentation, soundtrack passes); `melodies/` (verified Latvian folk scores) |

## Rules for you

1. **Work inside the game folder you were given.** `engine/`, `tools/`, `qa/` and the template are
   shared: do not edit them unless the person asks. If the engine needs a fix, work around it in
   the game folder and say so in your report.
2. **Test on InfoNES**, the console's core, as well as cynes. Every bot runs on both.
3. **Play it by hand.** A bot that reads RAM proves the game works, not that a person understands
   it or enjoys it. Use `qa/harness/play.py` as a first-time player who sees only the screen, read
   the screenshots, and fix what confuses you.
4. **Keep `PROGRESS.md`** in the game folder: what is done, what is next, QA numbers. Keep the
   build green at every milestone.
5. **Original content only.** No characters, music, logos, names or level designs from other games
   or media, and no other companies' trademarks on screen. Latvian folk tunes only from
   [docs/melodies/](docs/melodies/) or other verified public-domain scores.
6. **Latvian text**: the font has the Latvian capitals (Ā Č Ē Ģ Ī Ķ Ļ Ņ Š Ū Ž). Proofread as well
   as you can and list what you are unsure of.
7. **Keep generated files out of git**: `build/`, `card/`, `qa/results/`, `covers.png`.
8. **Be economical**: do not dump big files, generated assembly or long logs into your context.
9. **Ask the person** about the idea, the name and anything that changes what the game is. Decide
   the technical details yourself.

## Build and test

First-time setup: `scripts/setup.sh` (Ubuntu or Debian; idempotent). Then from the root:

```sh
make -j4                          # build every game and the template
make test GAMES=01-my-game        # its bot, quick mode, on cynes and InfoNES
make test FULL=1 GAMES=01-my-game # the full bot (qa/bot.args)
make smoke GAMES=01-my-game       # every emulator, NTSC/PAL/Dendy
make check GAMES=01-my-game       # the game card (metadata.txt)
make covers GAMES=01-my-game      # covers.png: the box at full size and at 44 x 60
make pack                         # card/: ROMs and metadata for the SD card
```

In the game folder:

```sh
make                                                            # -> build/NAME.nes, build/labels.txt
python3 qa/bot.py                                               # its bot on cynes
PYTHONPATH=../../qa/harness/infones/as_cynes python3 qa/bot.py  # the same bot on InfoNES
python3 ../../qa/harness/play.py build/NAME.nes /tmp/s1 "START*2 -*60 RIGHT*120"   # play by hand
```

`play.py` appends the inputs to a session, replays it from power-on and writes `/tmp/s1.png` (the
last frame, as the console shows it) and `/tmp/s1_strip.png` (motion). Keep sessions outside the
repository.

## Done means

- `make` is green; the bot passes on cynes **and** InfoNES; `smoke.py` passes on every column
  (nes-py skips MMC3).
- You played it by hand from power-on as a stranger would, and read your screenshots: InfoNES
  colours, nothing in rows 0-3 or 236-239, no stray tiles, no flicker you did not plan.
- It has the boot logo, a title screen with the game's name and a press-start prompt, an idle
  timeout back to the title, and an ending or credits screen.
- Every action has a sound; the music loops cleanly.
- `metadata.txt` describes the game as it is now, `make check` passes, the box reads at 44 x 60.
- README.md (pitch, controls, QA results) and PROGRESS.md are up to date.
- `make pack` builds `card/` ([docs/PACKING.md](docs/PACKING.md)).

Then report in under 250 words: what changed and why, QA results (cynes, InfoNES, smoke), engine
issues you worked around, and open questions for the person.
