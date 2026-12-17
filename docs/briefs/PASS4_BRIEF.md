> From MAKE RIGA's games repository, as written for the console's own collection: "this repository" there
> means that collection, and the games it names are ours. In this kit, read it for your game in `games/`.

# Pass 4 brief: presentation (and the blind playtest where it hasn't happened)

Rules: docs/reference/AGENT_BRIEF.md (only your game folder, no git, no installs, kill only PIDs you
started, test on InfoNES, keep PROGRESS.md; "Playing by hand" section). cc65 2.19 traps:
engine/README.md.

The owner: "if there's really no memory limit, add cutscenes, nice graphics and stuff like
that ... something at the start of the game, a boot screen ... all of these games would be
awesome if they're made more detailed." The MMC3 profile gives 256 KB PRG and up to 256 KB
CHR; most games use a fraction of it. Spend it on presentation that makes the game feel like
a finished, loved cartridge. Quality over quantity: a few beautiful, well-paced scenes beat
many rough ones.

## 0. If your game has not had pass 3 (blind playtest)
Do docs/briefs/PASS3_BRIEF.md step 1 first (play blind by hand before reading code or docs, record
findings in PROGRESS.md), and fold its most damaging fixes into this pass.

## 1. Boot
Every game starts with the shared riga8 boot splash (engine/boot: see engine/README.md,
"Boot splash"); call it once at power-on before your title. Games with their own toolchain
(12, 13, 14) port the same splash from the asset kit described there so all 20 cartridges
open the same way. If engine/boot doesn't exist yet when you start, leave a clearly marked
hook and the coordinator will connect it.

## 2. Presentation checklist (pick what fits your game; do the best ones well)
- **Intro / story cutscene** after the title or on first start: who, where, why, in a few
  wordless or short-text panels. Skippable (Start), never forced twice in a row.
- **Title screen** with life: animated logo, scene, music; attract mode (demo play, how-to,
  high scores) cycling when idle.
- **Stage / round intros** (cards with art, place names), **boss intros**, **victory and
  game-over scenes** that feel earned.
- **Ending and credits**: a real ending scene for games that can be finished; a credits roll
  ("riga8 makerspace, Ziemassvētki 2026" and the game's name).
- **Graphics**: richer backgrounds, more animation frames for the hero, enemies and effects,
  CHR bank animation (water, lights, crowds), scanline-split parallax, palette fades.
- **Sound**: music for every scene added, short stings for intros/victories.

Cutscene technique that reads well on NES and InfoNES: big close-ups and panels drawn in
background tiles (own CHR pages), sprites for small moving parts, CHR bank swaps for
animation, palette fades between panels, text in a clean box. Keep every scene in rows 8-231,
check colours on InfoNES screenshots, and keep split lines blank (see AGENT_BRIEF).

## 3. Don't break the game
Gameplay changes only where the playtest calls for them. Cutscenes must not trap players
(Start skips; attract mode returns to the title; idle returns to the title). Bots must still
pass: update their title/menu navigation for new screens, don't weaken checks.

## 4. Confirm by hand, then QA
Play from power-on by hand and watch every new scene as a player would (pacing, readability,
skip). Clean build; bot/tests on cynes and InfoNES; smoke.py PASS at the end; README
(screenshots of the new scenes in docs/) and PROGRESS.md updated.

Be economical: focused work, modest token use, no big dumps.

## Final report (under 220 words)
What you added (scenes, graphics, sound), playtest fixes if any, QA numbers (cynes, InfoNES,
smoke), open questions for the owner.
