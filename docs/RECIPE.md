# The recipe: a RĪGA-8 game with a coding agent

Most of the console's 31 games were made by people working with coding agents: a person with
an idea and the taste, an agent with the patience for 6502 banks and sprite flicker. This is how.
It works with any agent that can run shell commands in this repository (Claude Code, Codex, Cursor
and others). [AGENTS.md](../AGENTS.md) is what the agent reads; this page is for you.

## What you need

- This repository, set up once with `scripts/setup.sh` (Ubuntu or Debian; a VM, WSL or a
  container elsewhere).
- An idea that fits on a postcard. The good ones on the console are small, specific and local: a
  trolleybus that must keep its poles on the wires, seagulls jousting over the Central Market, a
  sprat tin as a falling-block puzzle, an old moped climbing Latvia's 312-metre "mountain".
- Patience. A first playable version comes quickly; a game people come back to takes the passes
  below.

## 1. The first prompt

Start the agent in the repository's root and give it something like this. Change the parts in
capitals:

```text
Read AGENTS.md, docs/RULES.md and docs/NEW_GAME.md.

Make a new RĪGA-8 game in games/01-SHORT-NAME from templates/mmc3-game.

The idea: ONE OR TWO SENTENCES. Who you are, what you do, why it is fun.
Players: 1 / 1-2 together / 1-2 against each other.
Setting: A PLACE, A SEASON, A FEW LATVIAN DETAILS.

First a plan: the core loop, the controls on a D-pad with A and B, what a round looks like,
what gets harder, the screens (title, game, game over, high scores). Wait for my answer.
Then build the smallest playable version: one level, placeholder art, sound for every action.
Keep PROGRESS.md. Give it a bot, run it on cynes and InfoNES, play it with qa/harness/play.py
and show me the screenshots.
```

Answer the plan. This is where the game is decided: cut anything that is not the core, and say
what would make you smile.

## 2. The loop

Each round with the agent ends with screenshots and a short report. Look at the pictures, then
ask for one thing at a time:

- **"It feels wrong when..."** Feel is yours to judge. Say what you saw: "the jump is floaty", "I
  could not tell I was hit".
- **"Play it as a stranger."** Ask it to play from power-on with `play.py`, using only the screen,
  and to fix what confused it.
- **"Show me on InfoNES."** The console's colours are louder than most emulators'.
- **"Run the full bot."** `make test FULL=1 GAMES=...` before every milestone.

Keep sessions short and the build green; `PROGRESS.md` is how the next session picks up.

## 3. The passes that make it good

When the game plays, give the agent these briefs one at a time. The console's own games went
through the same passes:

| Pass | Brief | What it does |
|---|---|---|
| Blind playtest | [briefs/PASS3_BRIEF.md](briefs/PASS3_BRIEF.md) | Plays it as a first-timer, notes every moment of confusion and fixes it |
| Presentation | [briefs/PASS4_BRIEF.md](briefs/PASS4_BRIEF.md) | Title, intro, endings, transitions: the game looks finished |
| Soundtrack | [briefs/SOUNDTRACK_BRIEF.md](briefs/SOUNDTRACK_BRIEF.md) | Music for every scene and a sound for every action, in the engine's sound format |
| Graphics polish | [reference/GFX_POLISH.md](reference/GFX_POLISH.md) | Palette, readability, flicker, the console's saturated colours |
| Quality bar | [reference/AGENT_BRIEF.md](reference/AGENT_BRIEF.md) | Feel, fairness, persistence, the final report |

The briefs were written for our collection, so they name our games as examples and talk about
a coordinator. Tell the agent: "Follow the brief for games/01-SHORT-NAME only; ignore the parts
about other games and git."

## 4. The card and the box

```text
Write metadata.txt for the game as it is now (docs/reference/METADATA.md): a tagline, the
modes and shelf, a 300-1200 character description in English and Latvian. Draw docs/hero.png
(256 x 144, a scene with no text, named in metadata.txt as hero-shot) and docs/cover.png
(160 wide, readable at 44 x 60).
Run make check and make covers and show me covers.png.
```

Proofread the Latvian yourself, or ask someone who writes it well. Agents are good at Latvian, not
perfect.

## 5. Onto the console

```bash
make pack GAMES=01-SHORT-NAME
```

Copy what is inside `card/` to the root of the SD card, put the card back in the console, switch
it on. [PACKING.md](PACKING.md) has the checklist.

## What the agent should not do

- Edit `engine/`, `tools/` or `qa/` to make its game work: it works around it and tells you.
- Take music, characters or names from other games or films. Original only; Latvian folk tunes from
  [melodies/](melodies/).
- Declare it done without InfoNES, without playing it, or without reading its own screenshots.
