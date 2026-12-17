# InfoNES runner (the console's emulator core, headless)

The riga8 console is an RP2350 board running its own firmware, **riga8-fw** (a fork
of pico-infonesPlus, "Frens"), whose emulator is a fork of **InfoNES**: a
scanline-based core that is less accurate than cynes / fceux / Mesen. This
directory builds that exact core, from the firmware's repository, as a shared
library so smoke tests and game bots can run on it from Python, and catch games
that only work on accurate emulators before they reach hardware.

| File | What |
|---|---|
| `build.sh` | fetches the firmware (pinned commit) and builds `build/libriga8_infones.so` |
| `riga8_infones.cpp` | our C shim: load ROM, step one frame, pads, RAM peek/poke, RGB frame, the device's sound mix, console info, savestates |
| `../infones.py` | ctypes wrapper with the cynes API (`NES(rom)`, `controller`, `step`, `nes[a]`, `save/load`) |
| `as_cynes/cynes.py` | drop-in `cynes` module so unmodified bots run on InfoNES |

## Source and licence

- Repo: <https://github.com/makeriga/riga8-fw> (the console's firmware), branch `main`
  at commit `aed1e8721e78c850d4b7ebe60445d210e0e65ffc` (2026-12-13), with its
  `pico_shared` submodule (branch `pico_shared-riga8` of the same repository) and
  `pico_lib`. Its `infones/` is the core the console runs, with the firmware's changes:
  the APU fixes (pulse and triangle pitch, a stopped triangle holding its level, DPCM
  fetched by DMA), region detection, the per-CRC timing lists and the console info block.
  We also use its `hosttest/` host stubs (`stubs.cpp`, `hosttest/shim/*`) and `state.cpp`;
  the "Default DVI" palette is extracted from `hosttest/host_main.cpp` at build time.
  `nes.core` says which commit a library was built from. To follow the firmware, change
  `COMMIT` in `build.sh`, rebuild and re-run the bots (`make test EMUS=infones`). (Until
  2026-12-13 the harness built upstream pico-infonesPlus `f914c17`, later with a patch of
  the firmware's sound and console info changes.)
- Licence: riga8-fw and pico-infonesPlus are GPLv3, InfoNES itself GPLv2. That is not
  clearly compatible with vendoring into this repo, so **nothing is vendored**:
  `build.sh` fetches the source to `$INFONES_SRC` (default `$HOME/.cache/riga8/riga8-fw-src`).
  The built `.so` is a GPL work; keep it out of distributed artefacts.

## Build and use

```sh
qa/harness/infones/build.sh          # ~10 s; needs git + g++ (no SDL, no Pico SDK)
```

The library is replaced by a rename, so bots running during a rebuild keep the old one.
`infones.py` refuses a library not built from riga8-fw (no `rn_core`, before 2026-12-13):
rebuild.

`INFONES_SRC` / `INFONES_BUILD` override the source and output dirs (`build/` is
gitignored). `build.sh` (re)fetches the pinned commit into a checkout it made itself (or an
old pico-infonesPlus one); a source you point `INFONES_SRC` at otherwise (a firmware work
tree, say) is built as it is, with a warning if it is not the pinned commit. `smoke.py`
builds the library automatically if the `.so` is missing.

```python
sys.path.insert(0, "qa/harness")
from infones import NES
nes = NES("game.nes")                # region="ntsc" (default, = device), "pal", "dendy", "auto"
nes.controller = p1 | (p2 << 8)      # riga8 bit order A=$80 B=$40 Sel=$20 Start=$10 U=$08 D=$04 L=$02 R=$01
fb = nes.step(1)                     # (240,256,3) uint8 view, overwritten by the next step
nes[0x0300]; nes[0x6000]             # RAM, PRG-RAM, PRG-ROM; nes[a] = v pokes RAM / PRG-RAM
nes.ram(), nes.prg_ram(), nes.oam()  # bulk copies
st = nes.save(); nes.load(st)        # device savestate format
nes.reset()                          # soft reset (reset button), like cynes' reset()
nes.audio()                          # int16 mono 44100 Hz mixed since the last call, at the device's level
```

Sound is mixed as riga8-fw `main.cpp` `InfoNES_SoundOutput()` does: pulse 1 and pulse 2 at
the same level (6), triangle 5, noise 51, DMC 80, a 20 Hz DC filter and the default DVI gain.
`tools/render_music.py --mix device` models the same mix (RMS within 1 % on the music-demo
song); `qa/music/infones_audio.py` records a ROM's sound to a WAV.

Console info: like the console, the core answers reads of `$5FF8-$5FFF` with `RIGA8`, version
2, language and flags (docs/CONSOLE.md), for every mapper that leaves `$5000-$5FFF` to the
core (all of ours), so `riga8_console()` is true here. Language and flags are 0 (Latvian, ident
not played, one pad, no mode picked; the flags' bits 4-6 carry the mode picked on the game page
since version 2, e.g. `NES_CONSOLE_FLAGS=0x30` for versus) unless `NES_CONSOLE_LANG` / `NES_CONSOLE_FLAGS` are set in the
environment before `NES()`, as in riga8-fw `hosttest/host_main.cpp`. Without the block (open
bus, as on an emulator or the web player): `NES_CONSOLE_INFO=0` before `NES()`, or
`nes.console_info = False` before a reset. A check of a game's own language menu (kept over a
reset or power cycle) runs that way, through `qa/harness/console_info.py`
(`with no_console_info(nes):` / `@without_console_info`).

`reset()` restarts the CPU through the reset vector and clears PPUCTRL/PPUMASK; RAM,
battery WRAM and mapper state are kept (cynes and fceux do the same). The console's own
menu reset re-loads the ROM instead (RAM cleared, WRAM from the .sav file): model that with a
new `NES()` and `prg_ram()` written back to `$6000-$7FFF` before the first `step()`
(`qa/romtest-mmc3/check.py` does).

Run an existing cynes bot unchanged:

```sh
PYTHONPATH=qa/harness/infones/as_cynes python3 games/01-sprotu-karba/qa/bot.py
```

Differences from cynes: one live emulator per process (the core is C globals; a new
`NES()` invalidates the old one, whose methods then raise). Several instances one after the
other in one process are fine: every `NES()` is a clean power-on with RAM and battery WRAM
zeroed. (Before 2026-10-28 the WRAM was not cleared, so a second instance inherited the
first one's WRAM, high scores and saves included, and booted differently, e.g. a bot's
START landing in another frame.) To run two side by side, use two processes.
`has_crashed` is always False (InfoNES runs JAM opcodes as 2-cycle NOPs, so crash detection stays with cynes/fceux); `$2000-$5FFF`
cannot be peeked. Speed is ~3500 fps, 5-8x faster than cynes.

Timing of `step()`: the core stops at the start of vblank (line 241) after
latching the pads and before the NMI runs, and `controller =` also writes the
latch, so "set controller, step(1)" delivers the pads to that frame's NMI, as
in cynes. The returned frame is the one rendered during the step.

`smoke.py` has an `infones` column (NTSC expected) that feeds the same monkey
input as the other emulators.

## Known accuracy differences (what games must design around)

From the core source (`infones/InfoNES.cpp`) and the runs below:

- **Scanline renderer.** Each line is drawn in one go, after that line's
  CPU slice has run. A `$2000/$2001/$2005/$2006` write anywhere in a line's
  slice applies to that whole line. There are no mid-line changes, and a change
  can show up to a line earlier than on hardware. Raster effects only work at
  line granularity, with a line of jitter.
- **Lines 0-3 and 236-239 are never drawn.** The core skips them, so they stay
  black in this runner and presumably on the device too.
  Keep everything that matters in the usual overscan-safe area (rows 8-231).
- **Sprite-0 hit** is precomputed once per frame at line 0, from OAM and the
  background at that moment: the first line where sprite 0 has an opaque
  pixel (refined by a BG-opacity check), at a cycle of `X * 114 / 256` into that
  line. Moving sprite 0, changing its tile or changing the BG under it mid-frame
  is not seen. The flag clears on the pre-render line as on hardware. Keep the
  sprite-0 setup static during the frame; polling `$2002` bit 6 works.
- **CPU timing.** NTSC runs 114 CPU cycles per line (29868 per frame, 88 more
  than hardware), OAM DMA costs 514. Cycle-counted delay loops land up to a line
  late. Region detection by counting cycles between vblanks still yields NTSC
  for all our ROMs, but its margin is that 88 cycles.
- **Region.** The console picks the timing per ROM (`infones/InfoNES_Region.cpp`), in this
  order: an NES 2.0 header's region bits (byte 12: PAL, Dendy, NTSC or multi = NTSC); else
  the ROM's CRC in its database (taken from Mesen's: PAL, Dendy or NTSC); else a tag in the
  file name, `(Europe)`, `(E)`, `(Germany)` and the like for PAL, `(USA)`, `(Japan)`, `(U)`,
  `(J)` for NTSC; else NTSC. Our ROMs have plain iNES headers, are in no database and have
  no tags, so the console runs them as NTSC and they detect NTSC and run at 60 Hz. The
  harness defaults to `region="ntsc"`; `region="auto"` runs the console's detection (file
  name included), `"pal"` / `"dendy"` force one. The CRC (everything after the 16-byte
  header, as the console computes it) also selects the core's per-game timing fixes
  (`*_Crcs` lists in `InfoNES.cpp`), none of which are ours.
- **8 sprites per line** (the device's default "Sprite Limit ON"), like hardware.
  Flicker multiplexing works.
- **Mappers.** MMC3 (mapper 4) IRQs are clocked once per scanline by
  `MapperHSync`, not by PPU A12 edges, so the IRQ fires at the end of the line
  (no partial-line timing, no odd sprite/BG pattern-table set-ups). Most of our
  games are MMC3 (the engine's `mmc3` profile) and their split screens are tested here.
- **Palette.** The device draws with its "Default DVI" palette, cut to RGB444.
  Compared with cynes it is more saturated: `$x7`/`$x6` browns and dark reds
  show as orange/bright red (Lāčplēsis' bear, Blukis' bricks, Egle's houses,
  Kaijas' floor), and `$x2`/`$x3` blues lean violet (Rīga-Type sea, Saluts).
  Nothing breaks, but art tuned on cynes looks hotter on the console.
- No CPU crash detection (see above). Unofficial opcodes: the stable ones are
  implemented; unstable ones (`$8B`, `$93`, `$9B`, `$9C`, `$9E`, `$9F`) and JAM are NOPs.

## Per-game results (2026-10-24)

These were run on the core the harness built then, upstream pico-infonesPlus `f914c17`. On
riga8-fw `aed1e87` (2026-12-13, console info block on) every game's and TV channel's quick
bot passes: `make test EMUS=infones`, 33 of 33.

Method: (1) the smoke.py monkey input (seed 1, 3000 frames) on cynes and
InfoNES side by side, screenshots at frames 200/700/1500/2999 compared by eye;
(2) per-frame RAM diff against cynes over the same run; (3) each game's
`qa/bot.py` run unmodified on InfoNES via `as_cynes` (with `bot.args`) and on cynes.
RAM differences were confined to cc65 temporaries (`sp`, `regsave`, `ptr4`)
caught at a different point of the frame, plus RNG seeds that drift with
input timing, so games diverge after a while. That is expected and harmless.

| Game | Mapper | InfoNES | Evidence |
|---|---|---|---|
| 01 Šprotu Kārba | 0 | works | monkey frames identical; bot 30000 fr, problems none, seq_mismatch 0 |
| 02 Rīga-Type | 0 | works | sprite-0 split, HUD and boss X/Y split correct; bot seeds 1-3 problems none; lag 0.7-1.5 % vs 0.6-1.6 % on cynes (noise) |
| 03 Pirmā Egle | 0 | works | bot `mirror --seeds 6` summary identical to cynes |
| 04 Blukis Vilkšana | 0 | works | bot stats identical to cynes (26 mazes, lag 61 vs 60) |
| 05 Saluts | 0 | works | bot `all` output identical to cynes |
| 06 Lāčplēsis | 0 | works | bot 0 lag frames in fights, problems none |
| 07 Trolejbuss | 0 | works | bot problems none, lag 0 |
| 08 Kaijas | 0 | works | bot 246604 frames, lag 0, problems none |
| 09 Egle pāri ielai | 0 | works | bot output identical to cynes |
| 10 Brainrot Balzams | 0 | works | bot output identical to cynes |
| 11 Dziesmu Svētki | 0 | works | bot 100 % on all songs and regions; NTSC scores equal to cynes |
| 12 Novuss '86 | 2 (CHR-RAM) | works | monkey frames match cynes (title, board, aiming); no bot.py |
| 13 Orc Invaders (`dist/`, not yet in `build/`) | 1 | works | monkey frames match. Dialogue portrait colours match fceux; cynes alone shows a different (green) palette there |
| 14 Zupas Māris | 2 | works | its `qa/bot.py` suite: all blocking checks pass on InfoNES |

Only differences seen in any game: the 4 black rows top and bottom, and the
palette. No game was broken or glitched by sprite-0 timing, scroll splits,
status bars, flicker or scroll seams.

Not covered: sound (rendered, since DMC timing depends on it, but not
compared at the time; see above for the mix since), and the device's real speed (the RP2350 can drop frames on heavy
mappers, which a host build cannot show). `smoke.py` itself needs a `_region`
label, so it cannot run on 12, 13 or 14, whose builds have none. Those three
were checked with the scratch comparison scripts.
