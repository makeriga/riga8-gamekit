# Rules: what the console needs, what makes a good RĪGA-8 game, and our house rules

Three kinds of rule, in order of how hard they are:

1. **The console needs it**: break it and the game does not work, or looks broken, on a RĪGA-8.
2. **A good RĪGA-8 game**: the bar the console's own 31 games are held to. Not enforced, but
   people will notice.
3. **House rules**: what MAKE RIGA asks of games that go on the card it ships, or that we show.
   For your own card, your choice; we recommend them.

## 1. The console needs it

**The cartridge**
- An iNES `.nes` file. Use the engine's MMC3 profile (mapper 4) unless you have a reason not to:
  256 KB PRG in 8 KB banks, up to 256 KB CHR in 1 KB banks, 8 KB battery RAM, scanline IRQ.
  The NROM profile (mapper 0, 32 KB + 8 KB) works too. The console's core runs other common
  mappers too (1, 2, 3 and 7 among them), but the engine and this kit are tested only on MMC3 and NROM.
- One game, one ROM. The pack step refuses anything over 256 KB PRG + 256 KB CHR.

**The picture**
- Pixel rows 0-3 and 236-239 are not drawn: keep text, HUD and anything important in rows 8-231
  (nametable tile rows 1-28).
- The palette is more saturated than most emulators' (browns go orange or red, dark blues go
  violet): judge colours on InfoNES screenshots (`qa/harness/play.py` writes them).
- 8 sprites per scanline; plan the flicker.
- Sprite-0 hit is computed once per frame and there are no mid-scanline effects: split the
  screen with MMC3 IRQs, and keep the first line of a split blank.

**Time**
- The console is NTSC (60 Hz), but every speed, timer and reaction window goes through
  `fps` / `SECS()`, so the game also plays right on PAL and Dendy emulators.

**Start-up**
- `riga8_boot()` is the first call in `main()`: the RĪGA-8 logo every cartridge opens with. On the
  console it returns at once (the console already played its own ident) and the game goes
  straight to its title; in an emulator it shows the logo and plays the short "Rīga dimd!" sting.
- The console tells a game its language and which mode the player picked on the game's page
  through a small info block at `$5FF8-$5FFF`. The engine reads it (`riga8_console()`); a game
  that ignores it still works. Details: [reference/CONSOLE.md](reference/CONSOLE.md), "Console
  info for games".

**Saves**
- High scores and saves go in battery RAM (`#pragma bss-name (push, "SAVE")`); the console keeps
  it on the SD card. Check that it survives a reset.

**Text**
- The engine's font has A-Z, 0-9, punctuation and the Latvian capitals Ā Č Ē Ģ Ī Ķ Ļ Ņ Š Ū Ž.
  The game card has the same limits: printable ASCII and those letters, no typographic quotes or
  dashes ([reference/METADATA.md](reference/METADATA.md)).

## 2. A good RĪGA-8 game

The full quality bar is [reference/AGENT_BRIEF.md](reference/AGENT_BRIEF.md). In short:

- **Feel first.** Controls answer at once (buffer inputs, coyote time where it fits), hits are
  clear (flash, hit-stop, knockback, sound), damage is never unfair or unreadable.
- **Two players.** The console has two pads soldered on, and its home screen has a row for games
  for two. If two can play, make it fair: symmetric, same-frame outcomes are draws, no P1 bias from
  update order, unbiased random numbers (`rand_below`), shared sequences in versus.
- **Rounds of minutes, not hours**, unless it is a story; the title screen doubles as attract mode,
  and 30 s without input (`idle_timeout()`) goes back to it.
- **Every screen looks intentional**: one palette, readable text, no stray tiles. Read your
  screenshots. [reference/GFX_POLISH.md](reference/GFX_POLISH.md) is the checklist.
- **Every action has a sound**, the music fits the moment and loops cleanly. Low pulse-wave bass
  and per-frame arpeggios sound like a drill through a TV's speakers: put the bass on the triangle.
  [reference/MUSIC_GUIDE.md](reference/MUSIC_GUIDE.md).
- **A high-score table with Latvian initials** (`engine/hiscore.h`) where a score makes sense.
- **Latvian first.** The console speaks Latvian by default: give the game a Latvian and an English
  version (the console tells you which to start in), and its card a Latvian tagline and description.
- **A bot.** `qa/bot.py` plays the real ROM, reads its RAM and checks what could break: the game
  can be finished, scores add up, nothing gets stuck, two players are treated the same.
- **A blind playtest.** Play it by hand as someone who has never seen it, from power-on, using only
  the screen. [briefs/PASS3_BRIEF.md](briefs/PASS3_BRIEF.md).

## 3. House rules (for the card MAKE RIGA ships, and what we show)

- **Original content only.** No characters, music, logos, names or level designs from other games,
  films or brands, and no other companies' trademarks on screen or on the card. That includes the
  names of consoles: on screen it is RĪGA-8.
- **Folk music from verified scores.** Traditional Latvian melodies are public domain, but only in
  their real form: take them from [melodies/](melodies/) or another verified score, never from
  memory.
- **No orange or red-orange next to black.** It reads as a ribbon we do not want on a Latvian
  console. `python3 qa/ribbon.py games/NN-name` counts it in your screenshots.
- **No Soviet or Russian references**, no Cyrillic. Latvian and English only.
- **Credits**: our own games say MAKE RIGA and no personal names. Yours can credit whom you like.

If you would like your game considered for a future card, write to hello@makeriga.org with a link
to it. We cannot promise more than a look.
