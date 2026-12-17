> From MAKE RIGA's games repository, as written for the console's own collection: "this repository" there
> means that collection, and the games it names are ours. In this kit, read it for your game in `games/`.

# Brief for agents working on riga8 games

For coding agents given one game by a coordinator session. The general repository guide
(layout, house rules, build and test) is [AGENTS.md](../../AGENTS.md); pass-specific briefs
are in [briefs/](../briefs/).

The riga8 console is an **RP2350 NES emulator that loads ROMs from an SD card**, running
the InfoNES core (pico-infonesPlus). Cartridge size is no longer a limit: the engine has
an MMC3 profile (`PROFILE = mmc3`) with 256 KB PRG, up to 256 KB CHR, 8 KB battery RAM
(high scores and saves persist on the SD card) and scanline IRQ splits.

Read first: `engine/README.md` (NROM + "MMC3 profile" sections, compiler traps),
`engine/riga8.h`, `qa/harness/infones/README.md` (what the real core can't do),
`qa/romtest-mmc3/` (a working MMC3 example), then your game's own README and code.

## Rules

- Work only inside your own folder(s) under `games/`. `engine/`, `tools/`, `qa/` and
  other games are shared: don't edit them. If the engine needs a fix or feature, work
  around it in your folder and describe it in your final report.
- No git commands. The coordinator commits and pushes.
- No package installs; everything needed is installed (cc65 2.19, cynes, nes-py, jsnes in
  ~/.cache/riga8/jsnes, fceux, xvfb, the InfoNES runner).
- Other agents run at the same time on 4 CPU cores. Use cynes or InfoNES for bots; run the
  full `qa/harness/smoke.py` (slow fceux columns) only at milestones and at the end.
- Be economical with tokens: don't dump big files, generated assembly or long logs.
- Keep a short `PROGRESS.md` in your game folder (what's done, what's next, QA numbers),
  updated at each milestone. The coordinator reads it to commit your work as you go,
  so keep the build green at milestones.

## Must hold on the real console

- Test every build on InfoNES (`PYTHONPATH=qa/harness/infones/as_cynes python3 qa/bot.py`
  runs a cynes bot on InfoNES unchanged) as well as cynes.
- InfoNES: no mid-scanline effects; sprite-0 hit is computed once per frame; keep content
  in rows 8-231; its palette is more saturated (browns turn orange/red, dark blues violet),
  so check colours on its screenshots.
- MMC3 split rows: the first line of a split is half old/half new, so keep it blank.
- Region: the console is NTSC, but keep `fps`-based timing so PAL/Dendy still work.

## Quality bar

- Feel first: controls responsive (input buffering, coyote time where it fits), clear
  hit feedback (flash, hit-stop, knockback, sound), no unfair or unreadable damage.
- Every screen should look intentional: consistent palette, readable text, no stray
  tiles, no flicker you didn't plan for. Read your screenshots and fix what looks off.
- Sound: every action has a sound; music fits the moment and loops cleanly.
- Persistence: high scores (and saves, where relevant) in battery RAM via the MMC3 profile.
- Latvian text proofread as well as you can; list anything you're unsure of.
- QA: your `qa/bot.py` keeps passing and covers your new content; smoke.py PASS on all
  columns (nes-py is skipped for MMC3); results recorded in README.md.

## Final report (under 250 words)

What changed and why, QA results (cynes + InfoNES + smoke), engine issues you worked
around, and open questions for the user.

## Playing by hand (blind playtest)

`qa/harness/play.py ROM SESSION "START*2 -*60 RIGHT*120"` appends inputs to a session log,
replays it from power-on and writes `SESSION.png` (last frame, as the console shows it) and
`SESSION_strip.png` (motion). Use it to play as a first-time player who sees only the screen:
bots that read RAM prove a game works, not that a person can understand or enjoy it. Keep
sessions in your scratch folder, not in the repo.
