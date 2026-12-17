# riga8 engine

Shared runtime for every riga8 game. Games are C (cc65 2.19) on NROM-256:
32 KB PRG, 8 KB CHR ROM, no mapper, so they run on a real NES, any Famiclone/Dendy,
flash carts and every emulator. Games that outgrow that switch to the
[MMC3 profile](#mmc3-profile-big-cartridge) (256 KB PRG, up to 256 KB CHR, 8 KB battery WRAM,
scanline IRQ) with one Makefile line.

## Files

| File | What |
|---|---|
| `riga8.s` | reset, NMI, region detection, VRAM queue, OAM, pads (+Four Score), RNG wrappers, sprite-0 split |
| `rng.s`, `bag.s`, `input.s`, `score.s` | asm building blocks (also used by `qa/romtest`) |
| `riga8.h` | the C API — read this first |
| `sound.s` | [sound v2](#sound-v2): 4-channel music + sfx driver (instruments, patterns, drums); `notes.h` = the C pitch tables |
| `text.c` | text, numbers, 6-digit clamped score, idle timeout, `frame_end()` |
| `hiscore.c/h` | 5-entry table, initials entry with Latvian letters and a rude-word filter |
| `nes.cfg` | linker layout (BSS $0300-$06FF, C stack $0700-$07FF, VRAM queue $0100) |
| `game.mk` | shared Makefile (`PROFILE = nrom` default, or `mmc3`) |
| `mmc3.s`, `mmc3.c`, `mmc3.cfg` | MMC3 profile: banking trampoline, CHR banks, IRQ splits, WRAM layout |
| `../tools/bankcheck.py` | MMC3 link check + bank usage report (game.mk runs it) |
| `boot/`, `boot_kit/` | the shared [boot splash](#boot-splash): `riga8_boot()` and its asset kit |
| `console.c` | [`riga8_console()`](#console-info-riga8_console): language and flags from the console |
| `console_ui.c` | [Console UI conventions](#console-ui-conventions): shared menu sounds, light-line cursor colour (`build/console_ui.lib`) |

## A game folder

```
games/NN-name/
  Makefile      NAME = name / MIRRORING = 1 (vertical) or 0 / include ../../engine/game.mk
  art.py        draws tiles with tools/chr.py -> build/game.chr + build/tiles.h
  songs.txt     music/sfx in tools/music.py notation -> build/music.h
  src/*.c       the game
  qa/bot.py     game-specific QA: plays the ROM in cynes via RAM, checks invariants and fairness
  docs/*.png    screenshots
  README.md     design, controls, QA results
```

`make` produces `build/NAME.nes`, `build/labels.txt` (symbols for bots) and `build/map.txt`.

## Frame loop

```c
for (;;) {
    pad_poll();                 /* or pad_poll4() for 4 players */
    ...update...
    oam_clear(); oam_spr(...);  /* rebuild sprites every frame */
    buf_write(...);             /* queue nametable changes, <= ~64 bytes per frame */
    frame_end();                /* sound tick + wait for NMI (which uploads OAM + queue) */
}
```

Big screen changes: `ppu_off()`, `vram_adr()/vram_put()/vram_fill()/put_str()`, `pal_all()`, `ppu_on()`.

The NMI only uploads OAM and the queue on frames where `frame_end()` was reached,
so a slow (lag) frame never shows a half-built queue.

## Region (Latvia is PAL, Famiclones are Dendy)

`region` is detected at boot; `fps` is 60 or 50. Express every speed, timer and
reaction window through `fps` / `SECS()` so the game plays the same in real time on
NTSC, PAL and Dendy. Music tempo and pitch are corrected by the sound driver.

## Rules learned the hard way

- **cc65 2.19 miscompiles post-increment through a struct pointer used as an index or
  dereference**: `seq[p->pos++]`, `*c->ptr++`. Write `x = seq[p->pos]; ++p->pos;`.
- More cc65 2.19 traps the games hit: a comparison passed straight as an argument
  (`f(r == WIN)`) can reuse stale flags — compare into a variable first; `s16 > u8`
  compares as unsigned; `s8 + u8` goes 16-bit — use unsigned step tables or casts.
  `if (--x)` with a 16-bit `x` gives the wrong result for some values: write `--x; if (x)`.
  `(u16)a - b` with `u8 a, b` can be computed in 8 bits: widen both into `u16` variables first.
  Signed division by a power of two (`s / 128`) is compiled as an arithmetic shift, which
  rounds towards minus infinity (-1 / 128 = -1), not towards zero as C requires.
  `s.arr[f >> 3]` with a `u8` parameter `f` used a stale X as the index high byte
  (Rīgas Pagrīde): compute the index into a `u8` variable first.
- MMC3 banked files: keep `static const` tables at file scope. With `code-name` = `rodata-name`
  cc65 emits a function-local one at the function's entry point, so a call runs the table;
  `tools/bankcheck.py` fails the build when it sees one ("starts with data").
- `oam_hide_rest()` hides nothing when `oam_pos` is 0 (nothing drawn): use `oam_clear()` on
  screens without sprites. A `buf_*` write queued just before `ppu_off()` stays queued and is
  applied by the first NMI after `ppu_on()`, over what you drew with rendering off: call
  `vram_read_flush()` after `ppu_off()` (or `frame_end()` first).
- Struct-pointer code is slow in cc65. Hot loops: flat arrays indexed by a zero-page
  global (see `sound.c`), or a small `src/*.s` routine (game.mk assembles them).
- Prefer `static`/global variables to locals and `u8` to `int` (much smaller/faster code).
- Globals a QA bot needs must be non-static so they appear in `build/labels.txt` as `_name`.
- Max 8 sprites per scanline: plan flicker (rotate draw order each frame) where crowds happen.
  jsnes does not emulate this limit; cynes, nes-py and fceux do.
- 2A03 has no decimal mode; use `score_add()` (clamps at 999999, never wraps; ~1k cycles).
- `vram_write(src, 0)` writes 256 bytes. `oam_spr()` silently drops sprites past 64.
- Budget: the sound driver is ~0.8k cycles/frame with v1 songs, ~1.0-1.2k with dense v2 songs
  (see [Sound v2](#sound-v2)), pad_poll4 ~1.6k (only call it when a Four Score is present). An NTSC frame is ~29.8k cycles, PAL/Dendy more.
- Never seed the RNG from a constant at game start; mix `frame` at "press start".
  For versus games give both players the same sequence (see Šprotu Kārba `seq[]`).
- Same-frame events between players (deaths, finish lines) must not favour P1:
  update everyone, then resolve, and call ties a draw.
- Cabinet: `idle_timeout()` returns 1 after 30 s without input; go back to the title. Call it
  once per frame (~70 cycles).

## Sound v2

`sound.s` plays one song (pulse 1, pulse 2, triangle, noise) and one sfx that borrows a
channel. Songs and sfx come from `songs.txt` through `tools/music.py`; how to write them is in
[docs/reference/MUSIC_GUIDE.md](../docs/reference/MUSIC_GUIDE.md) (instruments with volume / duty / arpeggio /
pitch envelopes, vibrato, release, glides, patterns with repeat and transpose, labels and
jumps, swing, named drums, echo, channel and track volume). v1 notation still compiles to
the same bytes, and v1 data plays with the same APU writes, frame by frame, as the old C driver
(checked when sound v2 was written). Since then `qa/music/compat.py REF_ENGINE_DIR` keeps every
change honest: every song and sfx of every game's built sources (all songs*.txt banks, stage
songs, generated tables) and qa/music-demo, played by a reference copy of the driver and by
engine/sound.s, NTSC and PAL, with sfx, music_stop, replay, snd_volume / snd_fade / snd_duck:
the APU writes must be identical frame by frame.

Two builds of the same file: game.mk assembles the **full** driver (`-D SND_V2`) only when
`build/music.h` says `MUSIC_V2` (some song or sfx uses v2 notation), else the **lean** v1-only
driver. Measured on the 6502 core (`tools/snddrv.py`, JSR to RTS of `snd_update`):

| | HOME ROM | RAM (BSS+DATA / ZP) | cycles/frame avg / max |
|---|---|---|---|
| old C driver (sound.c), v1 songs | 2070 B | 68 / 5 | 1050 / 4063 |
| lean, v1 songs | 1422 B | 88 / 9 | ~800 / ~1900 |
| full | 3126 B | 791 / 13 | |
| full, all 242 v2 game songs with sfx (compat.py) | | | 1039 / 5575 (first v2 driver 1269 / 5950) |
| full, the two v2 showcase songs (qa/music-demo) | | | 1175 / 4390 (was 1446 / 4369) |

Where the time goes (full driver, per frame): each channel ticks its envelopes, then writes
its registers. A channel whose timers, volume and duty lists have all ended (or sit on a
one-value loop such as `vol=15,12,|10`) skips its volume half; one with no arpeggio, pitch list,
glide or vibrato running keeps its period from the last frame (`actv` / `actp` flags; start,
release and legato notes set them again). So a held or finished note costs ~100 cycles a frame
(the register writes), a note with a running list ~150-250. Volume scaling is one table
lookup (`vtab`, built in RAM by `snd_init`), so channel volume (`v`), track volume (`tv`),
`snd_volume`, fades and ducking cost the same as full volume; a fade step costs ~200 cycles
once. Vibrato uses a second RAM table (`vibt`) instead of a multiply. The two tables are 512
bytes of BSS: on MMC3 that is WRAM, where every current game still has over 1 KB free; the
full driver does not fit NROM's 1 KB of BSS next to a game.

The peaks are row frames where several channels start a pattern (call, return, instrument)
and a note at once (section starts, the loop jump): ~300-400 cycles per note start, so a
4-channel section start is ~4-5k. Stagger patterns (as 16-hangars does) to keep them apart.

Moving a game to v2 music costs ~1.7 KB of HOME ROM over
the lean driver: Pirmā Egle (03) and Rīgas Pagrīde (17) have to move code to a bank first.

API (`riga8.h`, plus the v2 calls declared in `build/music.h`):

```c
snd_init(); snd_update();             /* frame_end() calls snd_update */
music_play(song_x);                   /* or music_play_banked(MUSIC_BANK, song_x) */
music_stop(); sfx_play(sfx_y);
u8 music_busy(void);                  /* 0 when a non-looping song (jingle) has ended */
snd_fade(0, 4);                       /* music volume to 0, one step every 4 frames (fade out) */
snd_volume(15);                       /* set it now; music_play resets it to 15 */
snd_duck(8);                          /* music volume limit while an sfx plays (15 = off) */
music_row, music_sub, snd_note[5]     /* rhythm sync and QA, as before */
```

Listen without ears: `python3 tools/render_music.py songs.txt [song...] [--wav DIR]` renders
through the driver itself and an APU model mixed like the console (`--mix device`, riga8-fw
`main` since 2026-12-10: both pulses at the same level, a loud triangle and noise, 20 Hz DC
filter; the web player's jsnes sounds like the real NES mixer, `--mix nes`).
`qa/music/infones_audio.py ROM out.wav` records the console's InfoNES core with that mixer
(the render matches it: RMS within 1% on the showcase).
`qa/music-demo` is a ROM with both showcase songs. The driver has no DPCM channel; the console
plays samples, but see the guide (section 8) for what they cost.

## Buttons

`pad[n]` / `pad_new[n]`, bits `BTN_A $80, BTN_B $40, BTN_SELECT $20, BTN_START $10,
BTN_UP $08, BTN_DOWN $04, BTN_LEFT $02, BTN_RIGHT $01`. In cynes the same byte is
written to `nes.controller` (P2 in the high byte).

## QA

- `qa/harness/smoke.py build/NAME.nes` — monkey input on cynes, nes-py, jsnes and fceux
  (NTSC/PAL/Dendy); fails on crashes or wrong region detection; writes a contact sheet.
- `qa/harness/shoot.py ROM PREFIX "60:START 62: 300:shot"` — scripted screenshots.
- `games/NN/qa/bot.py` — game-specific: plays via RAM, checks invariants and fairness.
- `qa/run_all.sh` — rebuilds every game, runs its default bot and the smoke test.

## MMC3 profile (big cartridge)

The console is an RP2350 NES emulator (InfoNES core) loading ROMs from SD card, so size is
free. `PROFILE = mmc3` builds an iNES mapper 4 ROM: 256 KB PRG, `CHR_KB` (default 128,
max 256) of CHR ROM, 8 KB battery-backed WRAM. Working example and self-test:
`qa/romtest-mmc3/` (`make -C qa/romtest-mmc3 && python3 qa/romtest-mmc3/check.py`).

```make
NAME = my-game
PROFILE = mmc3      # before the include
CHR_KB = 64         # optional, multiple of 8
MUSIC_BANK = 2      # optional: songs.txt songs go to PRG bank 2
include ../../engine/game.mk
```

An unchanged NROM game builds and plays as MMC3 (its BSS just moves to WRAM); then grow it.
Changing `PROFILE`, `CHR_KB`, `MUSIC_BANK` or `MIRRORING` rebuilds what depends on them
(`build/vars.stamp`), so the iNES header never keeps a stale CHR size.
Everything in the NROM API keeps working. `riga8.h` defines `RIGA8_MMC3` for `#ifdef`s.

### Memory map

| CPU | What |
|---|---|
| $0000-$00FF | zero page: engine, cc65 runtime, `#pragma bss-name("ZEROPAGE")` |
| $0100 / $0200 | VRAM queue / OAM (as NROM) |
| $0300-$06FF | `LOWRAM` segment, 1 KB free: `#pragma bss-name (push, "LOWRAM")` (zeroed at reset) |
| $0700-$07FF | C stack (256 B, same as NROM) |
| $6000-$7EFF | WRAM: `BSS` + `DATA` (7.75 KB; zeroed / initialised at boot like NROM BSS) |
| $7F00-$7F3F | `HISCORE`: the persistent high-score table (never cleared) |
| $7F40-$7FFF | `SAVE`: 192 B of game save data (never cleared, guard with `save_sum`) |
| $8000-$9FFF | switchable window: PRG banks 0-28, segments `BANK0`..`BANK28` (8 KB each) |
| $A000-$FFFF | HOME (24 KB, always mapped): `CODE`, `RODATA`, engine, nes.lib, NMI/IRQ |

ROM = 16 B header + 256 KB PRG + CHR. Bank 29 is mapped at $A000 once at reset and never
switched, banks 30-31 are the mapper's fixed $C000-$FFFF, so HOME is one 24 KB area.
`make` prints `bankcheck: HOME 16758/24512, BANK1 ...` (bytes used / size; Šprotu Kārba
as-is needs 16.7 KB of HOME). PRG size is fixed at 256 KB (`PRG_BANKS` in mmc3.s plus the
`PRGn`/`BANKn` lines of mmc3.cfg if a game ever needs more).
QA bots keep working: cynes `nes[0x6xxx]`, jsnes `cpu.mem`, fceux and InfoNES read WRAM.

### Banked code and data

A C file goes to a bank with two pragmas at the top; everything it defines (code, `const`
data, string literals) lands in that bank. Its BSS/DATA still go to WRAM.

```c
/* src/stage3.c */
#pragma code-name ("BANK3")
#pragma rodata-name ("BANK3")
#include "game.h"
static const u8 map[] = { ... };              /* bank 3 */
void __fastcall__ stage3_draw(u8 col) { ... }
```

Declare the entry points that other files call (header shared by everyone):

```c
BANKED(3)
void __fastcall__ stage3_draw(u8 col);        /* any prototype: args, fastcall, returns */
u16 stage3_score(void);
BANKED_END
```

Calls to them go through `banked_tramp` (cc65 `#pragma wrapped-call`): it saves the current
bank, maps bank 3, calls, maps the caller's bank back. Nesting works (home -> 1 -> 3 -> 1),
banked code may call home code and other banks freely. Cost ~120 cycles per call.

- `banked_call(bank, fn)` calls a `void fn(void)` through a function pointer (a raw pointer
  to a banked function called directly would jump into whatever bank is mapped).
- Home code reads banked data with `bank_push(b); ...; bank_pop();` (max 15 deep).
  **Never call `bank_push` from banked code** — it would unmap the caller. From anywhere:
  `bank_copy(dst, bank, src, len)` copies banked data to RAM.
- Banked code may pass pointers to its own `const` data/strings to home functions
  (`buf_str`, `vram_write`, `put_str`, `bank_copy`...): its bank stays mapped while they run.
- Anything read later, outside the call, must be in HOME: sfx, songs played with
  `music_play`, tables used by home code, data the NMI uploads (the VRAM queue copies at
  `buf_write` time, so that one is fine). Include `music.h` only from home files.
- `bank_cur` is the bank at $8000. Only the engine writes mapper registers ($8000-$FFFF).
- `tools/bankcheck.py` (after every link) fails the build when a `BANKED(n)` / `banked_call(n, f)`
  number does not match the bank `f` was linked into, when code calls a function in
  another bank directly (missing `BANKED`), or when a function starts with data (see the
  `static const` rule above). It resolves names per module like ld65: cc65's `Lxxxx` labels and
  static functions are the calling file's own, with or without `-g`, so no local copies,
  label renaming or `-g` stripping are needed. It cannot see data pointers — that part is on you.
- Calling convention is unchanged (cc65 C stack, A/X fastcall arg, A/X/sreg return; the
  trampoline passes A/X/Y in and A/X/sreg out untouched, so variadic functions work too). The C stack and zero page are not banked.
- Keep the main loop, `main()` and anything hot in HOME; banks are for stages, cutscenes,
  level data, big tables, text.

### CHR banking

The NMI writes `chr_bank[6]` (1 KB units) to the mapper every frame, so changes show at the
next `frame_end()` / `ppu_on()`:

| slot | tiles | set with |
|---|---|---|
| BG 0 ($0000, 2 KB) | BG $00-$7F (font) | `chr_bg(0, CHR_BG_LO(page))` |
| BG 1 ($0800, 2 KB) | BG $80-$FF | `chr_bg(1, CHR_BG_HI(page))` |
| SPR 0-3 ($1000-$1C00, 1 KB) | sprites $00-$3F, $40-$7F, $80-$BF, $C0-$FF | `chr_spr(n, CHR_SPR(page, n))` |

`chr_page(p)` maps all six from one 8 KB page (page 0 at boot). In art.py use `ChrRom`
(an `8 KB Chr()` per page, same drawing API, font in every page):

```python
from chr import ChrRom
rom = ChrRom()
base = rom.page("BASE")                    # CHR_PAGE_BASE = 0
base.bg("WALL", rows)
ice = rom.page("ICE", like=base)           # copy: same numbers for what BASE already had
ice.bg("ICICLE", rows)                     # T_ICICLE, allocated in this page only
for f in range(4):                         # animated tile: same name/number, 4 pages
    rom.page(f"WAVE{f}", like=base).bg("WAVE", frames[f], at=0xFE)
rom.write("build")                         # tiles.h: T_/S_ names, CHR_PAGE_<NAME>, CHR_PAGES
```

Animate with `chr_bg(1, CHR_BG_HI(CHR_PAGE_WAVE0 + (frame >> 3 & 3)))`. A single `Chr()`
with `c.write()` still works (one page). New tiles fill $80-$FF first, so a stage tileset
fits the switchable BG slot 1 and keeps the font in slot 0.

### Scanline IRQ splits

```c
irq_clear();
irq_split(24, cam_x, 0);          /* from line 24: playfield, scrolled */
irq_split(200, 256, 200);         /* from line 200: status bar = rows 25-29 of the right nametable */
irq_split_chr(CHR_BG_HI(CHR_PAGE_HUD));   /* ...with the HUD tiles in BG slot 1 */
```

`irq_split(line, x, y)`: from screen line `line` the PPU shows nametable pixel (x, y) of the
512x480 nametable space (x >= 256 right nametable, y >= 240 lower one). The list stays
active every frame (also on lag frames) until changed; edits apply from the next
`frame_end()`. Lines above the first split use `scroll_x/scroll_y/ppu_ctrl` as before.
`irq_fired` = splits that fired in the last frame. `irq_split` costs ~275 cycles with the
call (asm), so `irq_clear()` + `irq_split()`s every frame is fine. To only scroll an existing
split, `irq_split_scroll(i, x, y)` keeps its line and CHR. Hot code may also patch the pending
list directly (`spl_x[]`, `spl_y[]`, `spl_nt[]`, `spl_lo[]`, `spl_chr[]`, declared in `riga8.h`
with the formulas): that is a supported API, read by the NMI after the next `frame_end()`.
Rules:

- Up to `IRQ_MAX` (4) splits, lines 1..232, increasing, at least 8 apart (others are ignored).
- The split line itself is drawn half old/half new (the registers change mid-line): make it
  a row of plain background colour. Emulators differ by one line (romtest-mmc3 split at 96:
  first full line 97 on cynes, fceux, jsnes; 96 on InfoNES).
- The MMC3 counter needs BG at $0000 and sprites at $1000 (`ppu_ctrl` $88, the default) and
  rendering on. Do not change PPUCTRL bits 3-5. 8x16 sprites only if every sprite tile
  number is odd ($1000 side). InfoNES counts scanlines instead of A12 edges, so other
  setups may work there and break elsewhere.
- Don't combine with `split_x()` (sprite-0 polling) in the same frame.

### Persistent high scores and saves

`hs_enter()` runs its own frame loop and ends each frame with `frame_end()` (engine sound
driver). A game with its own driver sets `hs_frame = my_frame;` (a home function doing its
sound update + `ppu_wait_nmi()`), so its music keeps playing during initials entry.

`hs_table` lives in battery WRAM. `hs_init(name)` keeps a table whose checksum is valid
(sets `hs_loaded = 1`) and writes the defaults otherwise; `hs_enter()` saves itself. After
editing `hs_table` by hand (custom demo scores), call `hs_save()` — and only when
`!hs_loaded`, or you overwrite the saved scores at every boot. Call `hs_init` once at boot.
Own save data:

```c
#pragma bss-name (push, "SAVE")
u8 unlocked[8]; u16 unlocked_sum;
#pragma bss-name (pop)
if (save_sum(unlocked, 8) != unlocked_sum) { memset(unlocked, 0, 8); unlocked_sum = save_sum(unlocked, 8); }
```

The SD-card emulator writes WRAM to a .sav file; emulators differ in when (on exit, on
reset, periodically), so save right after the data changes.

### Music from a bank

`MUSIC_BANK = n` puts the songs of `songs.txt` in PRG bank n (sfx stay in HOME) and defines
`MUSIC_BANK`; play them with `music_play_banked(MUSIC_BANK, song_x)`. The driver maps the
bank for each `snd_update()` (from home or banked code, ~50 cycles a frame: v2 instruments are
read every frame). Hand-placed songs in other banks work too: `music_play_banked(bank, ptr)`.

### QA

`smoke.py` runs MMC3 ROMs on cynes, InfoNES, jsnes and fceux (NTSC/PAL/Dendy) and reports
nes-py as `skipped: mapper 4`. Every fceux run gets a private HOME whose `fceux.cfg` sets the
region (`qa/harness/fceux_run.py`): no battery save or Dendy/PAL setting carries over from an
earlier run, and `~/.fceux` is left alone; use `run_fceux()` from there in game scripts too.
jsnes 1.2.1's MMC1 PRG banking is fixed at runtime (`qa/harness/jsnes_fix.js`). `qa/romtest-mmc3/check.py` tests banked calls (nested, pointer),
banked data, CHR banks (read back via $2007), WRAM init and persistence across a reset or
power cycle, the IRQ splits (measured in the screenshot) and banked music on every emulator.
A game converted with only `PROFILE = mmc3` plays frame-for-frame like its NROM build
(checked on Šprotu Kārba, 8000 frames), but the NMI is ~170 cycles longer, so a bot that
samples RAM at frame ends of lag frames can catch the main loop mid-update at a different
point (e.g. a score digit of 10 during `score_add`): treat one-frame glitches as sampling.

## Console info: `riga8_console()`

On the RĪGA-8 console the firmware answers CPU reads of `$5FF8-$5FFF` (layout in
[docs/reference/CONSOLE.md](../docs/reference/CONSOLE.md)): `RIGA8`, version, language, flags. `riga8_console()`
reads them **once** (the first call; later calls return the cached answer) and is linked only
when called (`engine/console.c` -> `build/console.lib`, so other games' ROMs are unchanged):

```c
if (riga8_console()) {      /* 1 on the console, 0 on an emulator, flash cart or the web player */
    lang = console_lang;    /* 0 Latvian, 1 English: start in the console's language */
}
if (console_flags & CONSOLE_IDENT_PLAYED) { /* the console showed its ident: skip splash + sting */ }
if (console_flags & CONSOLE_TWO_PADS)     { /* two pads connected: offer the 2-player mode first */ }
```

`console_version` (2; 1 on firmware before the mode in bits 4-6 of `console_flags`), `console_lang`, `console_flags` are valid after the first call. Without
the signature they stay 0: Latvian, flags clear (splash on). `riga8_boot()` calls it itself, so
a game that boots through the splash can read `console_lang` / `console_flags` right after.
Games 12 and 14 (own toolchains) read the `RIGA8` signature and flag bit 0 inline in their
`boot.c` / `boot.s`.

## Console UI conventions

Menus inside games should feel like the console's (docs/reference/CONSOLE.md "Navigation", GitHub issue
#8 items 2 and 6): the same three sounds, the light-line colour on the cursor, the console's
language. `engine/console_ui.c` (-> `build/console_ui.lib`, linked only when called, so untouched games keep
their bytes) and `ui_lang()` in `riga8.h` give all three. Per game, in this order:

**1. Sounds.** `ui_snd_move()` (cursor step), `ui_snd_open()` (A / START: open, confirm, play),
`ui_snd_back()` (B). Soft pulse-2 blips, 3-9 frames, sound-v1 streams (play on the lean and the
full driver), in HOME ROM (~100 bytes). Replace the game's own cursor / confirm / back sfx at their
call sites, or, when the game has a `sfx(id)` wrapper with SFX_MOVE / SFX_OK / SFX_BACK ids,
branch inside it (the QA counters and priorities keep working) and delete the three sfx from
`songs.txt` (and their table entries) so the data does not ship twice. Use them in every menu
(title, mode select, pause, how-to), not in play. Other sounds stay the game's.

**2. Cursor colour.** `ui_cursor_col()` returns NES `$31 $32 $33 $34` (the light line #8cd9ff ..
#f2c2ff) as a slow 2 s there-and-back breath (one step per 16 frames, never on/off).
`ui_cursor_pal(adr)` queues it into one palette entry (`buf_put`): call it every frame the menu
runs, e.g. `ui_cursor_pal(0x3F1F)` = sprite palette 3, colour 3 (`0x3F10 + 4 * attr + colour`;
BG palettes from `0x3F00`). One entry, so find a *sprite palette entry that only the cursor uses
on that screen* and draw the cursor with that attribute. When no palette is free:
- re-point the one other sprite sharing it (09: the title scooter moves from palette 3 to 2);
- or use a palette whose colours are already blue/pink and cycle only its highlight colour
  (24: the pinball cursor moved to sprite palette 1 = `$11 $21 $31`, entry 3 breathes);
- or cycle a BG palette copy for a text row: copy the text's palette to an unused BG palette
  and point the selected row's 16 x 16 attribute cells at it (32: `title_hilite()`);
- or cycle a palette on screens where the cursor is the only sprite (32's mode screen).
A game whose cursor is a coloured picture (32's mushroom) keeps its drawing; only the cycling entry
changes. Palette fades that rewrite all 32 entries (30) overwrite it: it comes back at the next
`ui_cursor_pal` call, so call it each frame after the fade. Light-line colours are pale on
InfoNES, so the cursor reads as "white to lilac to pink": check it on an InfoNES screenshot.

**3. Language.** At boot, after the save is loaded: `lang = ui_lang(lang);` (or, for a save with
a checksum, the explicit form in 32 / 30 / 24, which also rewrites the checksum). On the console
(`riga8_console()` = 1) the console's switch wins over the saved choice every start; off it
nothing changes. The game's own language menu still works during the session. Games whose
language is a first-run default only (32 had its own reader) drop their own `$5FF8` code.

**Asm and custom drivers (12, 13, 14, 21).** Port the byte tables, not the C. Pulse 2, duty 2
(`$4004` high bits `10`), constant-volume, one row per frame; volume steps down one every 2 frames
(NTSC periods; PAL / Dendy: recompute for 1662607 / 1773448 Hz, `period = clock / (16 * f) - 1`),
then `$4004 = $30` (silent). Frame tables (`$4004 value : $4006/$4007 period`):

| sound | frames |
|---|---|
| move | B8:07E B8:07E B7:07E |
| open | B9:0A9 B9:0A9 B8:07E B8:07E B7:07E B7:06A B6:06A B6:06A B5:06A |
| back | B9:06A B9:06A B8:08E B8:08E B7:0BD B7:0BD B6:0BD B6:0BD |

The same as sound-v1 sfx streams: move `1,224,136,2,45,3,255`; open `1,224,137,2,40,2,45,3,48,4,255`;
back `1,224,137,2,48,2,43,2,38,4,255` (in `console_ui.c`). The cursor colour is a PPU palette write in
vblank: one of `$31 $32 $33 $34 $34 $33 $32 $31`, index `(frame >> 4) & 7`. Language: the
inline `RIGA8` check at `$5FF8`, then byte `$5FFE`, as boot.s / boot.c already do.

**Does not apply:** games with no menu (arcade attract only), menus drawn only in BG with no
sprite or palette to spare (use the BG palette copy above, or skip the colour and keep the
sounds), and any game on a mapper whose handler owns `$5FF8` (not ours).

Pilot diffs (examples): `games/32-senes` (`title_hilite()`, `sfx()` branch, console language
with checksum), `games/09-egle-pari-ielai` (sprite re-pointed, `ui_lang`), `games/24-rigas-fliperis`
(`sfx()` branch, ball cursor to the blue palette), `games/30-spageti` (arrow in its own palette,
`sfx_now()` branch). Test the language off-hardware by answering the block: run the ROM on InfoNES and write
`console_on = 1`, `console_lang = 0 / 1`, `console_flags` (labels in `build/labels.txt`) after the
splash has read `$5FF8` (about frame 40), then screenshot the title.

## Boot splash

Every riga8 cartridge opens with the same ~2 s, silent splash in the console's own style (brand
pack v2): the gold **RĪGA-8** block wordmark with *IZKLAIDES SISTĒMA* under it (cut from the
brand pack's NES logo asset, `boot/brand/`, never typed), speedlines sweeping in as it lands,
then the light line: eight lamps in the eight light-line colours (#8cd9ff to #f2c2ff) lighting
left to right over dark water whose ripples shimmer, snow falling, twinkling stars, a glint on
the 8, and the credit line MAKE RIGA 2026. Black, gold, silk white and the light-line blues to
pinks only (no red, no orange, no skyline). Any button (pad 1 or 2) fades out early.
Reference: `boot_kit/reference.png`, `boot_kit/reference_strip.png` (InfoNES, frames 12, 28, 44,
60, 84, 108); the previous splash is in `docs/console/boot-before.png` next to
`boot-after.png`.

**On the console** (`riga8_console()` and flag bit 0, "ident played") **the splash is skipped
entirely** and `riga8_boot()` returns at once: the firmware has already played its ident.
Emulators, flash carts and the web player show it. There is no sound: the *Rīga dimd!* sting
(`docs/console/riga-dimd-sting.txt`) is not used by the games.

```c
void main(void)
{
    static u8 r;                /* declarations first (C89) */
    riga8_boot();               /* MMC3 profile; a no-op under PROFILE = nrom */
    snd_init();
    ...
```

- **Once per boot**, first thing in `main()`. Power-on and soft reset both show it (the
  console's menu reset reloads the ROM anyway, and a cabinet reset should look like a
  power-on); don't call it again when returning to the title.
- **Leaves the machine as reset did**: rendering off, all 32 palette entries $0F,
  nametables $2000-$2FFF zeroed, OAM buffer hidden (`oam_clear`), VRAM queue empty, CHR page
  0, `scroll_x/y` 0, IRQ splits cleared, `PPUCTRL` (`ppu_ctrl`) restored to what it was at the
  call, APU pulse/triangle/noise silent ($4015 = $0F), `pad_new[]` cleared (a held skip
  button does not register as a new press). The game's music driver is untouched. `frame` has
  advanced ~120 (on the console, not at all).
- **Region**: timing runs on an NTSC-frame clock that advances 6/5 per frame at 50 Hz, so
  NTSC, PAL and Dendy all see the same 2 s.
- **Bots**: off the console the title now comes ~125 frames later on NTSC. Press any button
  around frame 10 to skip (the splash then ends ~10 frames later), or wait ~130 frames.

### Cost and placement (MMC3 only)

| | |
|---|---|
| PRG | ~3.9 KB in **bank 28** (`RIGA8_BOOT_BANK`): code ~2 KB + nametable, palettes, tables. HOME: only the 12-byte `banked_call` at the call site |
| CHR | **the last 4 KB of CHR ROM** (1 KB banks `CHR_KB-4` .. `CHR_KB-1`), mapped only during the splash |
| RAM | 100 bytes of WRAM BSS |

`game.mk` compiles `boot/riga8_boot.c` into `build/boot.lib`, so a game that never calls
`riga8_boot()` links none of it and its ROM is byte-for-byte unchanged. After the link,
`boot/bootchr.py` copies `boot_kit/boot.chr` into the last 4 KB of CHR ROM when the game calls
it, and fails the build if those bytes already hold the game's tiles
(`raise CHR_KB to N or keep art out of them`). On 2026-11-26 the last 4 KB were free in 02, 04,
06, 07, 09, 10, 15, 16, 17, 18, 19; 01, 03, 05, 08 and 11 fill their CHR exactly and need
`CHR_KB` + 8. Bank 28 must have 4 KB free (every game had it). `riga8_boot()` is a macro
for `banked_call(28, riga8_boot_splash)` (bankcheck checks the bank): a `BANKED()` pragma in
`riga8.h` would renumber cc65's labels in every file and change every game's bytes.
NROM: `riga8_boot()` compiles to nothing (no CHR room in 8 KB; no engine game is NROM now).

### Asset kit for games with their own toolchain (12, 13, 14)

`boot_kit/` holds the whole splash as data, generated by `boot/make_kit.py` (the single
source: edit the script, run it, rebuild; `riga8_boot.c` itself includes `boot_kit.h`).
The C reference implementation is `boot/riga8_boot.c` (~260 lines, only NES basics: vblank
queue, OAM, pads, APU writes); porting it is the easiest way to reproduce the exact splash.

| File | What |
|---|---|
| `boot.chr` | 4 KB = 256 tiles (198 used). BG and sprites use the **same** tile numbers |
| `boot.nam` | nametable for $2000: 960 tile bytes + 64 attribute bytes |
| `boot.pal` | the 32 palette bytes at full brightness |
| `boot_fade.pal`, `boot_fade_b.pal` | 5 x 32 bytes each: brightness levels 0 (all $0F) .. 4 (= boot.pal); `_b` is the water-shimmer phase 2 (ripple colours of BG1 / BG2 swapped) |
| `boot_kit.h` | C: every table and constant below (+ nametable, palettes) as `static const` arrays |
| `boot_kit.inc` | ca65: the same constants and tables (`.incbin` the binaries yourself) |
| `reference*.png` | how it must look (InfoNES) |

There is no sound (`boot_j_*` holds one silent event that never fires, so a port of the old
note player still links; you can drop it). Games with their own toolchain check the console
info themselves (`RIGA8` at `$5FF8`, bit 0 of `$5FFF`) and skip the splash when it is set.

**Pattern tables.** CHR-RAM games (12 novuss-86, 14 zupas-maris; UNROM): upload `boot.chr` to
PPU $0000-$0FFF and set PPUCTRL = $80 for the splash (NMI on, BG and sprites both from $0000,
8x8 sprites); upload your own tiles afterwards. CHR-ROM (13 orc-invaders, MMC1): append
`boot.chr` twice as one 8 KB CHR bank (or once in 4 KB mode, mapped at $0000 and $1000) and
keep PPUCTRL = $88; map it only during the splash.

**Setup** (rendering off): palettes = `boot_fade.pal` level 0; nametable $2000 = `boot.nam`
with every reveal segment hidden: for each `i < BOOT_REVEALS`, tile row `boot_rv_row[i]`,
columns `boot_rv_col[i]` .. +`boot_rv_n[i]`-1 written as tile 0; scroll 0, nametable 0;
sprites hidden; $4015 = $0F, $4001 = $4005 = $08, all volumes 0. Then turn rendering on
(BG + sprites + left 8 px).

**Clock.** `nf` counts NTSC frames from 0. Per real frame add 5 (60 Hz) or 6 (50 Hz) to an
accumulator and run one *tick* per 5 (so PAL runs ~1.2 ticks per frame). Each tick, in order:

1. Reveals: for every `i` with `boot_rv_t[i] == nf` (sorted; the wordmark in three groups at
   10, 24 and 38, speedlines from 38, subtitle from 54, the eight lamps from 50 every 4,
   the credit at 96) copy that row segment of `boot.nam` to the nametable (vblank queue,
   at most 64 bytes in one frame).
2. Snow: `y += boot_snow_speed[i]` in 1/16 px (start `boot_snow_y[i] << 4`); at y >= 224 subtract 216.
3. Brightness level: `min(4, nf / 4)` before 104, then `4 - ((nf - 104) / 4 + 1)` (0 from
   116); end at `BOOT_T_END` (122). After a button press: one level down every 2 ticks from
   the current level, end at 0.
4. `++nf`.

**Each frame** after the ticks (palette and OAM in vblank as usual):

- Palette = `boot_fade.pal[level]` while `(nf / 8) & 1` is 0, `boot_fade_b.pal[level]` while it
  is 1 (water shimmer). Upload when it changes.
- Sprites (OAM y = screen y - 1; tiles `BOOT_SPR_*` are boot.chr tiles), in this order:
  the star from `nf >= 38`: for 8 ticks the 16x16 glint (GLINT0..3, palette 1) at
  (`BOOT_STAR_X` - 4, `BOOT_STAR_Y` - 4) / (+8, +8), then `BOOT_SPR_STAR` at
  (`BOOT_STAR_X`, `BOOT_STAR_Y`), `BOOT_SPR_STAR_S` while `((nf - 38) & 31) < 3`; the three sky
  twinkles (`BOOT_SPR_LIGHT`, palette 2, at `boot_light_x/y`) while `(nf & 32) == 0`;
  the 14 flakes (palette 0) at x = `boot_snow_x[i]` + `boot_drift[((nf + boot_snow_phase[i]) >> 3) & 15]`.

**End**: screen off, palettes $0F, silence the APU, restore your own CHR / PPUCTRL.
