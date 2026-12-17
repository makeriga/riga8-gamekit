> From MAKE RIGA's games repository, as written for the console's own collection: "this repository" there
> means that collection, and the games it names are ours. In this kit, read it for your game in `games/`.

# Soundtrack pass brief (sound v2)

Rules: docs/reference/AGENT_BRIEF.md (only the game folders you were given, no git, no installs, kill
only PIDs you started, test on InfoNES, keep each game's PROGRESS.md). Read
docs/reference/MUSIC_GUIDE.md first: notation, instruments, drums, patterns, budgets, the console's mix,
the hand-in checklist. Reference songs: qa/music-demo/songs.txt.

## What the owner wants
"All games need much nicer soundtracks, not three brain-burning notes on repeat."
After hearing the two v2 demos: **the folk game tune ("Bēdu manu lielu bēdu") is better, more
chiptuney; the slow "Pūt, vējiņi" ballad could start to feel like being head-drilled. Do some
drum and bass or breakcore somewhere. Neat, rich and intentional.**

So:
- **Chiptune energy is the house style**: driving bass, real drum grooves with fills, arpeggiated
  chords, a lead with character, echo, key changes, breakdowns. Think classic NES soundtracks
  at their best, not background beeps.
- **Slow pieces must move**: changing harmony, a countermelody, a new section every 8-16 bars,
  texture that grows and thins out, and modest length. A slow loop that repeats one idea for a
  minute is the "head drill". When in doubt, shorter and more varied.
- **Drum and bass / breakcore** where the game earns it (fast action, chaos, a boss, a hidden
  level, a microgame frenzy): 160-180 BPM breakbeats on noise + triangle kicks, chopped and
  stuttered beats, fills that roll across bars, heavy bass lines on triangle, pulse stabs. Make
  it sound deliberate and great, not like noise.
- **Intentional**: each game's soundtrack is a set, not a playlist. Give every game a main theme
  (a leitmotif) that comes back transformed: full and bright on the title, driving in play,
  minor or broken on game over, slow and warm in the ending, triumphant as a victory sting.
  Each scene gets music that fits what the player is doing and feeling there; intensity follows
  the game (calm exploring vs danger vs boss). Silence or a sparse ambience is allowed where it
  serves the moment.
- Latvian folk tunes (docs/melodies/*.abc, verified transcriptions) are welcome where they fit
  the game's world: arrange them (new harmony, groove, sections), never loop them bare.
  Original tunes are just as welcome.
- No famous copyrighted melodies; no Christmas standards from other countries.

## Per game
1. **Listen first**: render the current songs (tools/render_music.py) and read the game's
   README and code paths that start music (which scene plays which song, sfx).
2. **Plan** (in the game's PROGRESS.md, "Soundtrack pass"): one line per song: scene, mood,
   tempo, key/mode, style, length before loop, how the main theme appears.
3. **Compose** in sound v2 notation. In-game loops 60-150 s with form (intro, A, A', B, bridge,
   breakdown, turnaround); stings 2-6 s; title, ending and credits as their scenes need.
   Check every song's render_music.py report: length, distinct material, repetition.
4. **Keep the games healthy**:
   - CPU: v2 peaks come from all four channels starting a pattern on the same frame. Stagger
     section starts, keep macros cheap in action games, and measure lag with the game's bots
     before and after (no new lag frames worth noticing; report the numbers).
   - Bytes: songs go in a PRG bank (music.py --bank N) where the game is MMC3; HOME ROM must
     still fit (v2 driver costs ~1.6 KB more HOME than v1: if a game is short of HOME, move
     code or data to a bank first, carefully, and re-run its bots).
   - Sound effects must stay audible and clear over the new music (ducking, channel choice).
   - Gameplay that depends on music timing (rhythm games, beat-synced events) must keep its
     timing: check the code before changing tempo or song length.
5. **Check on InfoNES**: record or play a scene with the song on the InfoNES harness and
   confirm it sounds as rendered (the console mixes both pulses at the same level and the
   triangle and noise loud: balance for that, see MUSIC_GUIDE section 8).
6. **QA**: clean build; the game's bots pass on cynes and InfoNES (as qa/bot.args or the
   README says); qa/harness/smoke.py PASS; README gets a short "Music" section (song list).
7. **Owner's listening copies**: render each new song to MP3 at 128 kbit
   (`ffmpeg -loglevel error -y -i x.wav -b:a 128k x.mp3`) into
   a scratch folder such as ~/riga8-soundtracks/<game-folder>/ (not into the repo), named `NN-scene.mp3`.

Be economical: focused work, modest token use, no big dumps.

## Final report (under 250 words)
Per game: songs written (scene, style, length), where the DnB/breakcore went, lag before and
after, bytes left, anything you could not do, open questions.
