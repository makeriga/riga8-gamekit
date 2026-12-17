# Packing: from a ROM to the console's SD card

What a game must hand in, how it is laid out on the card, and the checklist before you copy it.

## What a game folder hands in

| File | Required | What it becomes on the console |
|---|---|---|
| `build/NAME.nes` | yes | the game. One ROM per folder; iNES, MMC3 (mapper 4) or NROM (mapper 0) from the engine's profiles, at most 256 KB PRG + 256 KB CHR |
| `metadata.txt` | yes | the game card: title, tagline, genre, players, modes, home-screen row, description in English and Latvian ([reference/METADATA.md](reference/METADATA.md)) |
| `docs/hero.png` | recommended | the home screen's hero picture, 256 x 144: a scene with no HUD, menus or text, the subject in the right half (the left half sits under the title). Name it in `metadata.txt` as `hero-shot: docs/hero.png`; without that line the tools cut one from the first gameplay screenshot |
| `docs/cover.png` | recommended | the box in the cover strip, 160 px wide, up to 224 tall, readable at 44 x 60. Without it one is generated from the title screen |
| `docs/title.png`, `docs/*.png` | recommended | 256 x 240 screenshots: the preview's thumbnail and slideshow (`slides:` picks and orders them) |

`make check` validates `metadata.txt`: required fields, the name in two lines of 24 characters,
the tagline in 48, a description of 300-1200 characters, only characters the console can draw.

## The SD card

`make pack` writes `card/`. Copy **what is inside it** to the root of the card; the folders merge
with what is already there:

```
roms/NES/01-my-game.nes                    your game (the console also finds games in /NES, /roms and the card's root)
metadata/NES/descr/<C>/<CRC>.txt           the card's text, with the Latvian and RĪGA-8 tags
metadata/NES/images/160/<C>/<CRC>.555      the box (and .444)
metadata/NES/images/hero/<C>/<CRC>.555     the hero picture, 256 x 144
metadata/NES/video/<C>/<CRC>.r8m           the preview: a thumbnail and a slideshow or a 4 s clip
```

The metadata files are named after the ROM's **CRC-32 without its 16-byte header**, so they follow
the game whatever its file name or folder. **Every change to the game changes its CRC**: copy the ROM
and the metadata from the same `make pack`, and delete the old metadata if you want a tidy card (stale
files do no harm; nothing points at them).

`make pack RECORD=1` records a real 4-second clip for the preview (from the frame `clip:` names in
`metadata.txt`) instead of a slideshow. It needs cynes, which `scripts/setup.sh` installs.

On the console the game appears in VISAS SPĒLES (all games, A-Z), in the row its `shelf:` names,
in DIVIEM if its `modes:` say two can play, and in the hero when it is the newest or the last
played. You do not register it anywhere: the console scans the card when it starts.

Your own `.nes` files without a `metadata.txt` work too: they show in VISAS SPĒLES with their file
name and no box.

## Checklist before you copy

- [ ] `make` is green; `make test GAMES=...` passes on cynes **and** InfoNES.
- [ ] `make smoke GAMES=...` passes (nes-py skips MMC3; fceux needs `fceux` and `xvfb` installed).
- [ ] You played it from power-on with `qa/harness/play.py` and read the screenshots: nothing in
      pixel rows 0-3 or 236-239, colours as InfoNES shows them.
- [ ] The title screen shows the game's name and a press-start prompt; 30 s idle returns to it.
- [ ] `make check` passes; `make covers` shows a box you can read at 44 x 60.
- [ ] High scores or saves survive a reset (battery RAM).
- [ ] The Latvian text is proofread; the card has `tagline-lv` and a `[lv]` description.
- [ ] Everything in it is yours, or public domain and verified ([RULES.md](RULES.md), house rules).

## Check it on the console's own menu without a console

The console's firmware has a PC build of its home screen that reads a card folder the same way the
console does ([makeriga/riga8-fw](https://github.com/makeriga/riga8-fw), `hosttest/covers/`,
`home_host`; build steps in its README). Point it at `card/` and it draws your game's hero, box and
rows exactly as the console will.

## Sharing it

A `.nes` file and its `metadata.txt` are everything someone else needs: with this kit, `make pack`
rebuilds the card files from them. The ROM alone runs in any NES-format emulator. Licence: your
game's own work is yours; the engine inside it is CC BY-NC 4.0 (MAKE RIGA), so a game built with
this kit can be shared freely but not sold without asking us.
