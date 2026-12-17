> From MAKE RIGA's games repository, as written for the console's own collection: "this repository" there
> means that collection, and the games it names are ours. In this kit, read it for your game in `games/`.

# Game metadata: the card, the box and the preview

The riga8 console's rom browser shows every game as a box in a cover strip, with a card
under it (title, tagline, players, year, genre and a description that scrolls by itself),
a details page (START on a game) and a looping preview. It reads all of it from the SD
card's `/metadata/NES/` folder, in the format the firmware's
[METADATA.md](https://github.com/makeriga/riga8-fw/blob/main/METADATA.md) specifies (the
pico-infonesPlus metadata standard, keyed by the ROM's CRC, plus a RĪGA-8 preview clip).

You never write those files by hand. Every game folder has a **`metadata.txt`** (and may
have a hand-drawn **`docs/cover.png`**); `tools/metadata.py` builds the rest from them, the
built ROM and the game's screenshots.

## What every game provides

(A TV channel in `tv/NAME/` provides the same, with `shelf: tv`, `players: 1` and a `hero-shot`; `tools/metadata.py` finds `tv/*` as well as `games/*`.)

| File | Required | What |
|---|---|---|
| `games/NN-name/metadata.txt` | yes | the card's text, below |
| `games/NN-name/docs/cover.png` | no | hand-drawn box art; without it a cover is generated |
| `games/NN-name/docs/title.png` | no | the title screen (256x240); the preview's thumbnail and, without a `cover-shot`, the generated cover's picture |
| `games/NN-name/docs/*.png` | no | screenshots (256x240; 2x captures, 256x224 and contact sheets of 256x240 shots are fine): the preview slideshow |

## `metadata.txt`

```
name: ŠPROTU KĀRBA
tagline: Falling-block puzzle in a sprat tin
genre: Puzzle
players: 1-2
year: 2026
developer: MAKE RIGA
publisher: MAKE RIGA
clip: 1400

Falling blocks with a Latvian twist: every block is a sprat (šprote), packed into a Riga
sprat tin. ...

There is a catch: sunflower oil rises from the bottom of the tin ...
```

`key: value` lines, then a blank line, then the description. In the description a blank
line starts a new paragraph; the lines of one paragraph are joined, so wrap them as you like.

| Key | Required | Rules |
|---|---|---|
| `name` | yes | The exact title as the game shows it, Latvian letters included (`web/index.html` has it). It must fit **2 lines of 24 characters**: the card shows capitals only. |
| `tagline` | no | Under the title: it must wrap (at word breaks) into **2 lines of 24 characters**, so about 40-48 characters; `check` shows where it breaks. What the game is, in a few words: "Falling-block puzzle in a sprat tin". Without it the card shows the genre. |
| `genre` | yes | One or two words: Puzzle, Shooter, Platformer, Party, Fighting, Strategy, Adventure... |
| `players` | yes | `1`, `1-2`, `1-4` (the card says "1-2 PLAYERS"). |
| `modes` | no | How it plays, any of `solo coop versus turns cpu`: alone, together, against each other, taking turns, against the computer. The home screen's DIVIEM row and the game page's buttons use it ([CONSOLE.md](CONSOLE.md)). A game for more than one player needs `coop`, `versus` or `turns`. |
| `shelf` | no | The home-screen row: `action`, `shooter`, `racing`, `platform`, `puzzle`, `table` (cards, board, pinball, novuss), `story`, `party`, `music-quiz`; `tv` for a TV channel (`tv/NAME/`, shipped to `/tv`: [../tv/README.md](https://github.com/makeriga/riga8-fw)). One. |
| `tagline-lv` | no | The tagline in Latvian (the console's default language), same limits as `tagline`. |
| `ticker`, `ticker-lv` | TV only | The TV hero's ticker band: short made-up headlines with `|` between them, at most 199 bytes (UTF-8) each. |
| `programme`, `programme-lv` | TV only | The channel's line in PROGRAMMA (IZVĒLE on a channel): what it shows, `|` between items, on two lines of 36 characters (`tools/metadata.py check` wraps it as the console does). |
| `year` | no | The release year, `2026`. |
| `developer`, `publisher` | yes / no | `MAKE RIGA`. No personal names, as everywhere. |
| `rating` | no | `0.0` to `1.0`, stars on the details page. **Leave it out** for our own games. |

**The description**: 300-1200 characters of English plain text (no Markdown), in 2-4 short
paragraphs. The card scrolls it on its own after a moment on a game, so the first sentence
must hook. Say:

1. the pitch: the situation, the hero, why it matters (as the game's story tells it);
2. what you actually do, and the twist that makes this game different;
3. modes and players (versus, co-op, campaign, saves);
4. what makes it fun, or Latvian: places, customs, words. Explain Latvian words the first
   time, briefly: "the bluķis, the solstice log".

Not a controls table, no build notes, no QA numbers, and nothing the game does not do.

**Latvian**: after the English description, a line `[lv]` and the same in Latvian (same
length limits). The console shows it when its language is LV (the default) and falls back to
English without it.

**Characters**: only what the console font draws: printable ASCII and the Latvian letters
Ā Č Ē Ģ Ī Ķ Ļ Ņ Š Ū Ž (lower case is fine and shown as capitals). No typographic quotes or
dashes, no `·`, no accented letters of other languages: write `-`, `'`, `"`.

### Hints for the generator (optional, never shown)

| Key | Example | What |
|---|---|---|
| `cover-shot` | `docs/intro3.png`, `docs/scenes.png#2`, `frame 400` | The picture framed on the generated cover. `#N` is the Nth 256x240 shot of a contact sheet (from 0), `frame N [SCRIPT]` a capture from the ROM. Default: `docs/title.png`, else a shot named `*title*`, else the first screenshot. Pick a picture that reads at a glance: a character, a scene, the logo art. |
| `hero-shot` | `docs/race.png@60`, `docs/scenes.png#1` | The home screen's hero banner, 256 x 144, as in `cover-shot`, then `@Y` for the top row to cut from (default: centred). Pick a scene with **no HUD, menus or text**, the subject in the right half. Default: the first gameplay slide. Written to `images/hero/<C>/<CRC>.555`. |
| `clip` | `1400`, `600 300:START 304:` | Where `--record` starts the 4 s preview clip: a frame number from power-on, then button presses like `qa/harness/shoot.py` (`FRAME:BUTTONS`, empty = release). Point it at the attract-mode demo or the story. Default 1200. |
| `slides` | `docs/a.png docs/b.png#1` | The slideshow's screenshots, in order. Default: the title screen, then the README's screenshots and the rest of `docs/`, without credits, how-to, result and story pages (up to 8). |

## Box art

**Hand-drawn** (`docs/cover.png`, the better choice): a portrait box, **160 px wide** (or
320, 480: an exact multiple is scaled down cleanly) and **up to 224 tall** (216 is a good
height). The strip shows it at **44 x 60**, so design for that:

- a **big title**: at least 14 px tall letters at 160 wide, ideally 20 or more, high
  contrast, outlined;
- one clear picture: a character or a scene, not a screenful of small things;
- strong colours; the console's palette is saturated, so avoid muddy browns;
- original art only (rule 6 of [AGENTS.md](../../AGENTS.md)): your game's own characters
  and places, no logos, no traced box art, nothing from other games.

Look at it at 44 x 60 before you commit it: `metadata.py covers sheet.png --games NN-name`.

**Generated** (no `docs/cover.png`): 160 x 216, a background in the colours of the
picture, the game's name in big letters of the repository's own font (`tools/chr.py`, with
the Latvian capitals), the `cover-shot` picture framed in the middle and a RĪGA-8 / MAKE
RIGA band at the bottom.

## Preview

`video/<C>/<CRC>.r8m`: a 64 x 60 thumbnail (from the title screen) and either

- **a clip** (`make metadata RECORD=1`, `make publish` does this): 4 s of the game recorded at 10 fps
  with the cynes emulator from the `clip` frame. A recording that hardly moves (a still
  title screen) falls back to the slideshow; or
- **a slideshow**: up to 8 screenshots, 2.5 s each, cross-faded.

## Make it and check it

```sh
make metadata-check                 # every metadata.txt: fields, lengths, characters
make metadata                       # build, then dist-roms/metadata/ (slideshow previews)
make metadata RECORD=1              # the same with recorded clips (needs cynes)
make metadata GAMES=05-saluts       # one game

python3 tools/metadata.py covers /tmp/covers.png      # all covers, full size and 44x60
python3 tools/metadata.py show dist-roms/metadata/NES/images/160/1/1A2B3C4D.555
python3 tools/metadata.py show dist-roms/metadata/NES/video/1/1A2B3C4D.r8m   # thumbnail + frames
```

`check` fails (non-zero exit, a list of problems) on a missing field, a name that does not
fit two lines, a tagline over 48 characters, a description outside 300-1200 characters or
a character the console cannot draw. `make publish` runs it; run it yourself before pushing.

## On the SD card

The files are named after the ROM's CRC (CRC-32 of the `.nes` without its 16-byte header),
so they follow the game whatever its file name or folder on the card:

```
metadata/NES/descr/<C>/<CRC>.txt
metadata/NES/images/160/<C>/<CRC>.555   (and .444)
metadata/NES/video/<C>/<CRC>.r8m
metadata/NES/images/hero/<C>/<CRC>.555   (RĪGA-8 home screen, 256 x 144)
```

The text file also carries the RĪGA-8 tags `<tagline_lv>`, `<desc_lv>`, `<modes>` and
`<shelf>`; other readers ignore them.

`make dist` and the release zip (`riga8-roms.zip`) carry the `metadata/` folder at the
zip's root next to the ROMs: unzip it to the **root of the SD card**. It can sit next to
the upstream metadata packs for other games. Every rebuild of a ROM changes its CRC, so
copy the metadata of the same build as the ROMs.
