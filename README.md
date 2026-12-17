# RĪGA-8 game kit

Make your own games for the **RĪGA-8**, the 8-bit console kit from the MAKE RIGA makerspace in Rīga.
This is the same engine, tools, test harness and rulebook that the console's own 31 games were
made with, packed so that you, or a coding agent working for you, can make a new one from an
idea to a cartridge on the console's SD card.

> **Latviski:** šī ir recepte, kā izveidot savu spēli RĪGA-8 konsolei: tas pats dzinējs, rīki,
> testi un noteikumi, ar kuriem taisīta konsoles 31 spēle. Sāc ar sadaļu „Quick start” zemāk vai ar
> [docs/RECIPE.md](docs/RECIPE.md), ja spēli taisīsi kopā ar mākslīgā intelekta aģentu.

Every game is an ordinary NES-format cartridge image (`.nes`), so it also runs in any emulator
and on flash carts. On the console it gets a box, a hero picture, a description in Latvian and
English and a looping preview on the home screen, like the games that ship with it.

## Quick start

On Ubuntu 24.04 or Debian 12 (macOS and Windows: a Linux VM, WSL or a container):

```bash
git clone https://github.com/makeriga/riga8-gamekit.git
```

```bash
cd riga8-gamekit && scripts/setup.sh
```

```bash
cp -r templates/mmc3-game games/01-my-game
```

```bash
make && make test GAMES=01-my-game
```

```bash
make pack
```

Copy what is inside `card/` to the root of the console's microSD card. Your game is on the
home screen next to ours.

The template is a tiny but complete game: boot logo, title screen, a 30-second round of catching
falling stars, music and sound effects in the engine's sound format, a game card and a bot that
plays it. Change it into yours: [docs/NEW_GAME.md](docs/NEW_GAME.md).

## With a coding agent

The kit is written so that a coding agent (Claude Code, Codex, Cursor and others) can make a
game with you. [AGENTS.md](AGENTS.md) is its entry point. It holds the rules, the console's limits,
the build and test loop and what "done" means. [docs/RECIPE.md](docs/RECIPE.md) is the recipe:
a first prompt to paste, how to steer it, and the briefs for the passes that make a game good
(a blind playtest, presentation, a soundtrack). Most of the console's own games were made this way.

## What is in the box

| Path | What |
|---|---|
| [AGENTS.md](AGENTS.md) | The guide for coding agents, and the short version of the rules for people |
| [docs/RECIPE.md](docs/RECIPE.md) | Making a game with an agent: the prompt, the loop, the passes |
| [docs/NEW_GAME.md](docs/NEW_GAME.md) | Step by step from the template to your game |
| [docs/RULES.md](docs/RULES.md) | What the console needs, what makes a good RĪGA-8 game, and our house rules |
| [docs/PACKING.md](docs/PACKING.md) | Packing requirements: the ROM, the game card, the box, the SD card layout, the checklist |
| `docs/reference/` | The full references: [game card format](docs/reference/METADATA.md), [the console's home screen and controls](docs/reference/CONSOLE.md), [music](docs/reference/MUSIC_GUIDE.md), [graphics polish](docs/reference/GFX_POLISH.md), [quality bar](docs/reference/AGENT_BRIEF.md) |
| `docs/briefs/` | Briefs for the passes: [blind playtest](docs/briefs/PASS3_BRIEF.md), [presentation](docs/briefs/PASS4_BRIEF.md), [soundtrack](docs/briefs/SOUNDTRACK_BRIEF.md) |
| `docs/melodies/` | Latvian folk melodies from verified scores, ready for the music compiler |
| `engine/` | The C runtime for cc65: `riga8.h` API, the MMC3 and NROM profiles, the sound driver, the boot logo, high scores in battery RAM. [engine/README.md](engine/README.md) |
| `tools/` | Tiles as ASCII art with the Latvian font (`chr.py`), the music compiler and renderer, the bank checker, the game card builder (`metadata.py`) |
| `templates/mmc3-game/` | The game to copy |
| `qa/harness/` | Headless emulators: cynes, **InfoNES (the console's own core)**, nes-py, jsnes, fceux NTSC/PAL/Dendy; `play.py` for playing by hand from a script |
| `games/` | Your games, one folder each: `games/01-my-game/` |

## The console in one paragraph

An RP2350 microcontroller (two cores, 252 MHz) runs the InfoNES emulator core from the
console's firmware ([makeriga/riga8-fw](https://github.com/makeriga/riga8-fw)) and loads games
from a microSD card. The engine's MMC3 profile gives a game 256 KB of program ROM, up to 256 KB of
graphics, 8 KB of battery RAM that is saved to the card, and scanline interrupts for split
screens. It has two controllers, each with a D-pad, A, B, IZVĒLE (Select) and SĀKT (Start), and
sends picture and sound to the TV over one cable. What the core cannot do is in [docs/RULES.md](docs/RULES.md).

## Licence

The engine, tools, template, harness and documentation are MAKE RIGA's, under
[CC BY-NC 4.0](LICENSE): use them, change them and share what you make, not for sale, crediting
MAKE RIGA. Your game's own code, art, music and text are yours. The emulators and compilers the
harness fetches (cc65, InfoNES and riga8-fw, cynes, nes-py, jsnes, fceux) keep their own
licences.

Made something good? Tell us: hello@makeriga.org.
