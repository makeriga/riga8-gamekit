# Making a new RĪGA-8 game

Step by step from an idea to a cartridge on the console's SD card. The starting point is
[templates/mmc3-game/](../templates/mmc3-game/): a tiny but complete game (boot logo, title, a
30-second round, a sound v2 song with sfx, a game card, a QA bot) that builds and passes its bot
on cynes and InfoNES. Read [RULES.md](RULES.md) for what the console needs and
[engine/README.md](../engine/README.md) for the API. Working with a coding agent:
[RECIPE.md](RECIPE.md).

## 1. Pick the number and the name

The folder is `games/NN-short-name`: a two-digit number of your own (01 for your first game) and a
short name in lower-case ASCII (`01-kurzemes-kuge`). The tools find games by that pattern. The
game's title on screen and on its card can use Latvian letters.

## 2. Copy the template

```sh
cp -r templates/mmc3-game games/01-kurzemes-kuge
cd games/01-kurzemes-kuge
rm -rf build
sed -i 's/^NAME = .*/NAME = kurzemes-kuge/' Makefile
make && python3 qa/bot.py          # still the template, now under its new name
```

## 3. Choose the profile

| Profile | When | What you get |
|---|---|---|
| `PROFILE = mmc3` (template default) | almost always | 256 KB PRG in 8 KB banks, up to 256 KB CHR in 1 KB banks, 8 KB battery RAM (high scores and saves on the SD card), scanline IRQ splits, the boot splash, room for sound v2 |
| `PROFILE = nrom` (delete the `PROFILE` and `CHR_KB` lines) | a deliberately tiny game | 32 KB PRG, 8 KB CHR, no mapper. No boot splash (no CHR room), only 1 KB of BSS so the full sound v2 driver does not fit next to a game: v1 songs only |
| own toolchain (a few of our games use NESFab or plain assembly) | only with a good reason | you maintain the build; port the boot splash from `engine/boot_kit` (engine/README, "Asset kit") |

MMC3 settings in the `Makefile`: `CHR_KB` = your 8 KB CHR pages x 8, **plus 8** (the boot
splash takes the last 4 KB); `MUSIC_BANK = N` moves the songs out of HOME ROM when they grow
(then `music_play_banked(MUSIC_BANK, song_x)`). Banked code and data: engine/README,
"Banked code and data"; `tools/bankcheck.py` reports bank use after every link.

## 4. Boot splash, title and credits

- `riga8_boot()` is the **first** call in `main()`, once per power-on (keep it as in the
  template). Every cartridge opens with the same riga8 logo.
- A **title screen** with the game's name and "SPIED START" (PRESS START in English). Make it
  alive (animation, music) and let it double as attract mode when idle. The template's title says
  MAKE RIGA 2026: put your own credit there.
- An **ending or credits screen**.
- `idle_timeout()` every frame: 30 s without input returns to the title (cabinet mode).
- Keep text and HUD in tile rows 1-28: the console doesn't draw pixel rows 0-3 and 236-239.
- Every speed and timer through `fps` / `SECS()` (the template's falling star shows how).

## 5. Art

`art.py` draws tiles as ASCII art with `tools/chr.py` (font with Latvian capitals included).
Tiles get names (`T_GROUND`, `S_KID_TL`) in `build/tiles.h`. Several 8 KB pages
(`rom.page(...)`) give you CHR banking for animation and different scenes. Check colours on
InfoNES screenshots: its palette is more saturated than most emulators'.

## 6. Music and sound (sound v2)

Write songs and sfx in `songs.txt` in sound v2 notation (instruments, drums, patterns):
[reference/MUSIC_GUIDE.md](reference/MUSIC_GUIDE.md). Every action has a sound; music fits the moment and
loops cleanly (`label=`/`goto=`). Listen without a ROM:
`python3 ../../tools/render_music.py songs.txt --wav /tmp/out`.
Latvian folk tunes: only from [melodies/](melodies/README.md) (verified scores); no
copyrighted music.

## 7. High scores and saves

`engine/hiscore.h` gives a 5-entry table with Latvian initials and a rude-word filter; keep it
in battery RAM (`#pragma bss-name (push, "SAVE")`, engine/README "Persistent high scores and
saves"). Bots should check that it survives a reset.

## 8. The QA bot

`qa/bot.py` plays the ROM headless through RAM and exits 0 on PASS. The template's bot shows
the pattern: load `build/labels.txt`, read non-static globals as `_name`, skip the boot splash
(press a button around frame 10), drive the game with `nes.controller`, `check()` invariants.

- Make the globals the bot needs **non-static** so they appear in `labels.txt`.
- Run it on both emulators:
  `python3 qa/bot.py` and `PYTHONPATH=../../qa/harness/infones/as_cynes python3 qa/bot.py`.
- Default arguments go in `qa/bot.args` (one line); a short CI-sized run (a minute or two)
  in `qa/bot.quick`. `make test` and CI use them.
- Then the smoke test: `python3 ../../qa/harness/smoke.py build/*.nes` (all columns PASS).
- And **play it by hand** with `qa/harness/play.py` as a first-time player. Fix what confuses.

## 9. README.md and PROGRESS.md

- `README.md`: the pitch, controls, design notes, Latvian words worth explaining, QA results.
- `PROGRESS.md`: what is done, what is next, QA numbers. Update it at each milestone.

## 10. The game card

Your `metadata.txt` is what the console shows on its home screen: the name, a tagline, genre,
players, how two play (`modes`), its home-screen row (`shelf`) and a 300-1200 character
description, in English and, after a `[lv]` line, in Latvian. The template has one to edit.
Draw a `docs/cover.png` box if you can (else one is generated from your title screen) and a
`docs/hero.png` (256 x 144, a scene with no text) for the home screen's hero; name it in
`metadata.txt` as `hero-shot: docs/hero.png`, or the tools take a gameplay screenshot instead. Rules and examples:
[reference/METADATA.md](reference/METADATA.md).

```sh
make check GAMES=01-kurzemes-kuge     # the card: fields, lengths, characters
make covers GAMES=01-kurzemes-kuge    # covers.png: the box at full size and at 44 x 60
```

## 11. Pack it and put it on the console

```sh
cd ../.. && make test GAMES=01-kurzemes-kuge && make smoke GAMES=01-kurzemes-kuge
make pack GAMES=01-kurzemes-kuge
```

Copy what is inside `card/` to the root of the SD card: [PACKING.md](PACKING.md) has the layout
and the checklist.
