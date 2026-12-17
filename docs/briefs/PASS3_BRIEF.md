> From MAKE RIGA's games repository, as written for the console's own collection: "this repository" there
> means that collection, and the games it names are ours. In this kit, read it for your game in `games/`.

# Pass 3 brief: blind first-time-player playtest, then fix

Rules: docs/reference/AGENT_BRIEF.md (only your game folder, no git, no installs, kill only PIDs you
started, test on InfoNES, keep PROGRESS.md; see its "Playing by hand" section). cc65 2.19 traps:
engine/README.md (read before touching C in an engine game).

Why this pass: the last two passes were code review plus RAM-reading bots. Another game in
this repo passed every bot and the owner still found it "not really playable". Bots prove a
game works; they don't prove a person can understand or enjoy it. This pass looks through a
first-time player's eyes.

## Step 1: play blind (before opening src/, qa/, PROGRESS.md or the README)
Play by hand with `python3 qa/harness/play.py ROM SESSION "tokens"` (read its docstring; it
shows the screen as the console shows it; look at SESSION.png / SESSION_strip.png with the
Read tool; steps of 1-5 seconds). About 6-10 minutes of game time over 2-3 sessions from
power-on: (a) naive: press what a curious person would; (b) determined: try hard to do well,
using only what the screen tells you; (c) for 2-player games, a short 2P session (pad 2 is
`2.A`, `2.LEFT`, ...). After the first naive minutes you may read the README's controls
section, as a player would read a manual. Session files go in your scratch folder, not the repo.

Write down, ranked by damage: could you tell what to do and how; could you read every text
(rows 0-3 and 236-239 are not drawn on the console; InfoNES colours are saturated); was the
first minute fun; where were you stuck, bored, lost, or killed without a fair chance; actions
without feedback; ugly, empty or confusing screens; menus that trap you. Put the list in
PROGRESS.md under "Playtest (pass 3)".

## Step 2: fix what a player would feel
Now read the code. Fix the most damaging findings first: understanding and onboarding (a
person who has read nothing must know what to do within seconds), readability, feel and
feedback, fairness, pacing, looks. No big new features and no rewrites of things that work.
Don't weaken a bot check unless the check is wrong (say so).

## Step 3: confirm by hand, then QA
Replay from power-on by hand and confirm each fix as a first-timer would see it. Then: clean
build from scratch; the game's bot/tests pass on cynes and InfoNES; smoke.py PASS (run it only
at the end; other agents share the 4 CPU cores); README and PROGRESS.md updated.

Be economical: a focused session, modest token use, no big dumps.

## Final report (under 220 words)
What a first-time player hit (top findings), what you changed, what you chose not to change
and why, QA numbers (cynes, InfoNES, smoke), open questions for the owner.
