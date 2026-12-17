> From MAKE RIGA's games repository, as written for the console's own collection: "this repository" there
> means that collection, and the games it names are ours. In this kit, read it for your game in `games/`.

# The RĪGA-8 console experience (UI v2)

The console is becoming an *izklaides sistēma* in full: games, a reading room (books), TV
channels and music behind one home screen. This page is the contract between the console
firmware ([makeriga/riga8-fw](https://github.com/makeriga/riga8-fw)) and this repository,
which supplies **everything on the SD card**: ROMs, metadata, books and the TV channels.
The firmware holds no content; flash holds only the firmware.

The screens as the console draws them (320 x 240, from the firmware's own code): [riga8-fw docs/screens](https://github.com/makeriga/riga8-fw/tree/main/docs/screens).

## Look

Cues from the hardware's brand pack (`05-design/brand-pack/` in the hardware repository),
not its menus: the black ground of the circuit-board face, the gold RĪGA-8 wordmark (always
the logo asset, never typed), the **light-line gradient** (#8cd9ff to #f2c2ff, the 8 LEDs on
the console's front edge) as the one "this is selected" colour, speedlines as texture, 12 and
45 degree angles. The R8 pixel font (capitals) for UI text. No orange on black, no "HDMI"
(the port is VIDEO), no "NES" on screen, Latvian or English only.

## Navigation: one rule set everywhere

Built for a first-time player of any age with a two-button pad. It is the TV-remote model
(D-pad + OK + Back) that smart TVs, set-top boxes and streaming apps use, so many people
already have it in their thumbs; the hint bar teaches it to the rest.

| Button | Always means |
|---|---|
| D-pad | move the focus. UP / DOWN between rows, LEFT / RIGHT along a row. Nothing else moves. |
| **A** | start the focused thing: a game plays at once, a channel, a book or a song starts |
| **B** | back. Never deletes, never quits a game without asking. Held for 1 s: home. |
| **SĀKT** (Start) | play, as A; on a game's page it plays the first mode button |
| **IZVĒLE** (Select) | the focused thing's page: a game's page (modes, KĀ SPĒLĒT), a book's SATURS, a channel's PROGRAMMA |
| IZVĒLE + SĀKT in a game | **PAUZE**: TURPINĀT (first, and B), SĀKT NO JAUNA, SAGLABĀT, IELĀDĒT, IESTATĪJUMI, UZ SĀKUMU (asks first); every menu wraps both ways, so UP from TURPINĀT reaches UZ SĀKUMU in one press |

- Exactly one thing has focus, drawn with the light-line ring; the hero always shows it.
- The hero is two lines: the name (2x when it fits) with details beside it (pad icons, mode
  and year for a game; author, year and % read for a book; TIEŠRAIDE for a channel), then one
  line of description (the tagline, or a book's `about:`). Nothing on the home screen is ever
  cropped: a row is drawn only when all of it fits above the hint bar.
- The focused row's label is a gold bookmark tab from the left edge, with its count. The only
  focusable thing at the top is **LV | EN** (UP from the hero).
- A hint bar at the bottom draws the controller's own buttons (round A and B caps, the
  white IZVĒLE / SĀKT pills) with what they do on this screen.
- Game page: big art, the description, then the game's `modes` as buttons (SPĒLĒT DIVATĀ,
  SPĒLĒT KOPĀ, PA KĀRTAI, VIENS PRET CPU, VIENAM; the two-player ones first when two pads are
  in; none known: SPĒLĒT), then KĀ SPĒLĒT. The button picked reaches the game in `$5FFF`
  bits 4-6 (Console info, below): a game that reads it starts in that mode, one that does not
  shows its own menu as usual.
- First boot: language (LV, EN), then a **SĀC ŠEIT** card first in the top row: one page
  with the controller drawn and labelled.
- Rows: SĀKUMS, then TURPINĀT once something has been played (recently played and reading;
  the hero's featured game is the last one played, else the newest by `releasedate`), DIVIEM
  (games for two; first when two pads are plugged in), one row per shelf, VISAS SPĒLES (every game A-Z, with or without
  metadata), LASĪTAVA, TV, MŪZIKA (only when `/music` holds `.wav` files; A plays or stops one), KONSOLE
  (IESTATĪJUMI; SD KARTE: every folder and file on the card; TITRI: the credits roll, with
  the backers' names from `/titri.txt` on the card, one per line). The cards show the game's
  hero picture, scaled down, not its box art; LASĪTAVA shows portrait book covers.

## Language

One global switch, **LV by default**, EN beside it; saved on the card. The firmware shows
`tagline_lv` / `desc_lv` when set to LV (falling back to English), and tells the games
(below). Games keep their own language menu for emulators and the browser.

## Console info for games

So a game launched from the console can start in the console's language and skip what the
console already did, the firmware answers CPU reads of **$5FF8-$5FFF** (unused by our
mappers; open bus on a real NES):

| Address | Value |
|---|---|
| $5FF8-$5FFC | `R` `I` `G` `A` `8` (ASCII): the signature. Anything else: not on the console |
| $5FFD | version, 2 (1 before riga8-fw `c902eb0`, which added the mode) |
| $5FFE | language: 0 Latvian, 1 English |
| $5FFF | bit 0: the console played its ident at power-on (skip your splash and sting, go to the title); bit 1: two pads connected; bits 4-6 (version 2): the mode picked on the game page, 1 solo, 2 coop, 3 versus, 4 turns, 5 cpu, 0 none |

The firmware (riga8-fw `main`) answers these reads for every mapper that leaves $4020-$5FFF
to the core: mappers 0-4, 7 and the like, which is all of ours (NROM, MMC3). Mappers with
their own handler there do not get the block: 5 (MMC5), 19, 20 (FDS), 43, 83, 90, 187, 208,
255 and NSF files. The values are refreshed every frame, before the game's first read.

`engine/` gets `riga8_console()` (checks the signature once at boot) and the boot splash
uses it. A game without the check works as before.

## Sound: "Rīga dimd!"

The opening of *Rīga dimd!* (traditional; `docs/melodies/riga-dimd.abc`): A, A, C#,
"Rī-ga dimd!", once, slow and soft, the C# held and blooming over a low A, like a console
waking up. Nothing sharp or loud. Everything is in `docs/console/` (`riga_dimd.py` makes it,
`riga_dimd_check.py` measures it):

- **Ident** (`riga-dimd-ident.wav`, 7.5 s): played by the firmware at power-on under the
  wordmark, from flash (82,688 bytes: 4-bit IMA ADPCM, 22.05 kHz, 165,375 samples). A round chip lead doubled one and
  two octaves lower, warm and slightly worn like tape, over a bouncing, growling bassline
  on A that settles into one long low A at the end; echo and a small room. Made by
  `riga_dimd_bass.py` on top of `riga_dimd_variations.py` (lente) and `riga_dimd.py`.
- **Sting** (`riga-dimd-sting.txt`, preview `.wav`, 4.3 s): the same phrase on the NES sound
  chip, for games: pulse 1 the melody, pulse 2 the melody an octave lower, triangle a low A. The
  table gives the volume for every frame (soft attacks need it), NTSC / PAL / Dendy periods.
  A game plays it in its boot splash only off the console (emulators, the web player). On
  the console nothing plays when a game starts: the ident at power-on was enough, so the
  game skips straight to its title screen (console info bit 0).

UI sounds (move, open, back) come from one shared table: `ui_snd_move()`, `ui_snd_open()`, `ui_snd_back()` ([engine/README.md, Console UI conventions](../../engine/README.md#console-ui-conventions)).

## What every game provides (metadata.txt, docs/reference/METADATA.md)

- `modes:` how it plays for two (solo, coop, versus, turns, cpu) and `shelf:` its home row
  (action, shooter, racing, platform, puzzle, table, story, party, music-quiz). Filled in
  for all 30 games from their READMEs: review yours.
- `tagline-lv:` and a Latvian description after a `[lv]` line (the console speaks Latvian
  first).
- `hero-shot:` the hero picture, 256 x 144: a scene, **no HUD, menus or text**, the subject
  in the right half (the left half sits under the title). Best: a drawn
  `docs/hero.png`.
- Title screens keep their own art; menus use the light-line colours for the cursor
  (NES $31-$34), the R8 pixel font, and SĀKT / IZVĒLE / A / B as on the pad.

## What else comes from this repository

| Content | Where | On the SD card |
|---|---|---|
| Games | `games/` | `*.nes` at the card's root (the release zip); your own also in `/roms/NES`, `/NES` or `/roms` |
| Game cards, covers, previews, heroes | `metadata.txt`, `docs/` | `/metadata/NES/...` (`make metadata`) |
| Books | `books/` ([books/README.md](https://github.com/makeriga/riga8-fw)) | `/books/<slug>/` |
| TV channels | `tv/NAME/`, one NES ROM per channel ([tv/README.md](https://github.com/makeriga/riga8-fw)) | `/tv/*.nes` (in the release zip) |
| Menu music | `.wav` | `/music/` |

How the firmware finds each kind (it only scans folders; nothing is registered by hand):

- **Games**: every `.nes` at the card's root (where the release zip puts ours) and in
  `/roms/NES`, `/NES` and `/roms`, all together in VISAS SPĒLES, so your own `.nes` files can
  go in any of them; FDS games (`.fds`) also need the BIOS at `/bios/fds-bios.rom`. The card
  is `/metadata/NES/.../<CRC>` as today.
  `shelf` and `modes` put it in its rows.
- **TV channels**: every `.nes` in `/tv`. They get their card the same way as games (a
  `metadata.txt` with `shelf: tv`, built by `tools/metadata.py` into `/metadata/NES` by CRC),
  but they live in their own folder, so they show only in the TV row (KANĀLI), never among the
  games. Two RĪGA-8 tags fill the TV screen: `ticker:` (the hero's ticker band, short
  headlines with `|` between them, under 200 bytes) and `programme:` (the channel's line in
  PROGRAMMA, what it shows, `|` between items, two lines of 36), each with a `-lv` Latvian
  version (`ticker-lv:`, `programme-lv:` in metadata.txt; `tools/metadata.py` writes them as
  `<ticker>`, `<ticker_lv>`, `<programme>`, `<programme_lv>`). A channel starts like a game; B (held) or PAUZE goes back home. In this repository a
  channel is a game folder in `tv/NAME/` (same engine, Makefile, bot and `metadata.txt` as a
  game, but no number and `shelf: tv`): `make` builds it, `make dist` puts its ROM in the zip's
  `tv/` folder (never in the games at the zip root, which stay at the card's root), its card in
  `metadata/NES`, and the web player and every game list leave it out ([tv/README.md](https://github.com/makeriga/riga8-fw)). Idle on the home
  screen for 3 minutes (not reading, no music playing) and a random channel starts full-screen;
  any button comes back home. Without channels in `/tv` the screensaver starts after 2 minutes
  instead.
- **Books**: every `/books/<slug>/book.txt`. No CRC and no metadata build: the header lines
  of `book.txt` (title, author, year, and an optional `about:` line, one sentence the book's
  hero shows on two lines of 30 characters) are the card, `cover.555` the cover (the LASĪTAVA row
  draws its own portrait cover: a cloth colour picked by the slug, the title on it), and the `@plate`
  lines point at `plates/<NAME>.555`. The firmware keeps the reading place in its own save
  folder, never inside `/books`, so updating the books never loses a place.
- **Music**: every `.wav` in `/music`, titled by file name (`.wav` only).
