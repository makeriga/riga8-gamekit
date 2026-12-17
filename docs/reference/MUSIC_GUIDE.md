> From MAKE RIGA's games repository, as written for the console's own collection: "this repository" there
> means that collection, and the games it names are ours. In this kit, read it for your game in `games/`.

# Composing for riga8 (sound v2)

A practical guide for rewriting a game's soundtrack. The owner played every game on the
console and asked for "much nicer soundtracks, not 3 brain-burning notes on repeat". Aim for
music a player would hum: a real tune, a real arrangement, a form that develops, and a loop
long enough that nobody notices it.

The showcase `qa/music-demo/songs.txt` has two complete songs in this notation: `bedu` (a
driving game tune from a Latvian folk song, 90 s) and `vejini` (a 3/4 ballad, 84 s). Their
renders are `qa/music-demo/bedu.wav` and `vejini.wav`. Copy from them.

## 1b. House rules: no drill (December 2026)

These replace the "melody quiet, body loud" rule of docs/briefs/CONSOLE_FIX_BRIEF_2.md section 1b
and the matching lines of FULL_PASS_3. The owner on the console, after that rule went into every
game: "it sounds like someone is drilling a wall", "the bassline is in an octave where you want
to end yourself". What drilled: a "body" on pulse 1 at volume 15, low chords and ostinati
(A2-C4) played as per-frame arpeggios (`arp=|0,4,7`: a new pitch every frame, a 20 Hz warble of a
square wave), 80-90 % of every song's RMS, with the melody kept at a quarter of the mix. A loud
square wave in the bass register is a buzz, and a per-frame chord held for seconds is a drill.

- **Bass lives only on the triangle.** No pulse note below C4, ever.
- **No held per-frame arpeggio "chords".** Arpeggios only as short stabs (well under 0.2 s) or
  slow (3 frames a step or more; better: write the broken chord as notes). Pulse envelopes decay;
  nothing sits at volume 15, and nothing at 12+ for long.
- **The melody leads again.** Clear and singable, mostly C4-C6 (best around A4-E5), never shrill
  (50 % or 25 % duty, no 12.5 % leads), at a moderate volume (10-11 with a short attack to 12).
- **Harmony is a soft second voice**, quieter than the melody: a counter-melody, thirds under a
  refrain, light offbeat stabs that die away, a slow broken chord, answers in the melody's rests.
  Never a wall.
- **The triangle bass is melodic, with rests**: roots, pickups, fifths, walks into the next chord;
  a rest in every bar or two; not a constant eighth-note pump. It breathes (0.2 s of silence at
  least every 4 s; no note over 1.2 s).
- **Drums are tasteful.** Kick and snare carry it; hats soft (volume 4-6) and only where the
  section is busy; no constant noise beds or hiss (no 16th hats for minutes, no noise drones).
- **Pleasant on loop for 10 minutes.** When in doubt, fewer notes and more space.
- **Loudness.** The old "never quieter" RMS rule is suspended for removing the drill. Aim for a
  moderate level, at most 10-15 % under the old song: the loud low square carried most of the
  old RMS, so measure what the ear hears too, the K-weighted loudness (`qa/breath.py`'s
  `loudness()`, the ITU BS.1770 filter: within 1.5 LU of the old song). Never trade the drill for
  noise and never pad out RMS.
- **Check both mixes**: `--mix device` (the console) and `--mix nes` (the web player).

Which voice is where (the pilot games, 24 RĪGAS FLIPERIS and 16 ANGĀRS): melody on pulse 1
(song option `lead=0`), the second voice on pulse 2 (the frequent sfx borrow pulse 2, so they cut
the accompaniment, not the tune), bass on the triangle, drums on noise.

**The drill check** (`qa/breath.py` at the repository root, run by each game's
`qa/musiccheck.py`): per song, on the real driver, one pass to the loop jump, it fails when a pulse
sounds below C4 at volume 6+, when a per-frame arpeggio (pitch steps of a semitone or more, at
most 2 frames apart) runs over 0.25 s, or when one pulse sits at volume 12+ over 30 % of the time.
`python3 qa/breath.py games/NN/songs.txt` prints its table; `python3 qa/breath.py --all` checks
every game's songs files (the rollout list). Hear each voice alone with
`tools/render_music.py FILE SONG --wav DIR --solo 0` (pulse 1; `1`, `2`, `3`, or `0,1`), and
`--voices` prints each channel's RMS and share of the mix.

## 1. Workflow

```sh
python3 tools/render_music.py games/NN/songs.txt            # analysis of every song
python3 tools/render_music.py games/NN/songs.txt boss --wav /tmp/w   # + /tmp/w/boss.wav
make -C games/NN && python3 qa/music/infones_audio.py games/NN/build/x.nes /tmp/x.wav --frames 3600
```

`render_music.py` runs the real driver (engine/sound.s on a 6502 core) and an APU model mixed
like the console. It prints, per song: length to the loop, bars, how many bars are distinct,
notes / range / idle % per channel, the key and the driver's cycles. Read it like a review:

- `length` under 60 s for in-game music, or a loop body under ~45 s: too short, write more.
- `distinct` under ~50%: too much literal repetition; vary the repeats (see A' below).
- a channel `idle` over 50% in gameplay music: the arrangement is thin.
- `key` with a low score (< 0.6) on a tonal tune: check for wrong notes.

`infones_audio.py` records what the console's emulator core plays (same mixer as the device)
and `--compare A.wav B.wav` measures how close two renders are. Before handing in, build the
game, run its bot (cynes and `PYTHONPATH=qa/harness/infones/as_cynes`), and listen to the WAVs
if you can; at least read the analysis of every song.

## 2. Notation

A `songs.txt` holds instruments, drums, patterns, songs and sfx. `#` starts a comment.
Old (v1) songs still compile to the same bytes; any v2 feature makes a song v2 and makes
game.mk link the full driver (section 7).

### Instruments

```
inst lead  vol=10,13,15,14,13,|12 duty=2 vib=10,3,5 rel=2
inst pad   adsr=6,10,8,3 duty=1
inst chord vol=9,8,8,7,|6 duty=2 arp=|0,4,7 rel=2
inst bell  vol=15,12,9,7,5,4,3,2,1,0 duty=0 arp=12,0
inst zap   vol=15,13,11,9,7,5,3,1,0 duty=1 pitch=40,30,20,10
```

All lists run one value per frame (60 per second). `|` marks where the list loops back to;
without `|` the last value stays.

| field | meaning |
|---|---|
| `vol=` | volume 0-15 per frame (attack, decay, sustain loop). `15*4` repeats a value |
| `adsr=A,D,S,R[,peak]` | shorthand: A frames up to peak, D frames down to S, hold S, release R |
| `rel=N` | after the note is released (`r`), volume drops 1 every N frames (0 = cut) |
| `duty=` | pulse width per frame: 0 = 12.5% (thin, nasal), 1 = 25% (classic lead), 2 = 50% (round, flute), 3 = 75% (= 25%) |
| `arp=` | semitones added per frame: `|0,4,7` major chord, `|0,3,7` minor, `12,0` octave pop, `0,7` power fifth |
| `pitch=` | pitch slide per frame in period units, + = up (`-30,-50,-70` = drop: kicks, falls) |
| `vib=delay,depth,speed` | vibrato after `delay` frames; depth 0-15 (1-2 subtle, 3-4 singer, 6+ wobble), speed 1-32 (4-6 = 4-6 Hz) |

The triangle has no volume: any value above 0 sounds, 0 is silent (use it for staccato bass:
`vol=15*7,0`). On noise, `arp` moves the noise period (+ = lower).

### Drums

A drum is an instrument plus a fixed note; play it by name on any channel.

```
drum kick  n12 vol=15,13,10,6,3,0 arp=0,1,2,3      # noise: nP = period 0-15 (0 = hiss)
drum snare n6  vol=15,12,10,8,6,5,4,3,2,1,0 arp=0,0,1
drum hat   n1  vol=8,5,2,0                          # mP = metallic short mode
drum crash n3  vol=14,13,12,11,10,9,8,8,7,7,6,6,5,5,4,4,3,3,2,2,1,1,0
drum tkick C5  vol=15,15,15,15,0 pitch=-30,-50,-70,-90   # triangle kick
3: kick:2 hat snare hat kick kick snare hat:1 hat
2: @bass tkick:2 F3 F3 F4                         # a kick on the bass channel, then bass again
```

After a drum the channel goes back to its own instrument. Up to 16 drums per song.

### Notes and effects

```
C5:4  C#5  Bb4:2  r  x:8  kick:2  n12:1  m3:1
```

- `NOTE:rows`; rows are sticky (`C5:2 D5 E5` are all 2). Notes C2-B7; the triangle sounds an
  octave lower than written. `r` = rest (releases the note: the `rel` tail plays),
  `x` = hard cut. `|` is a bar line for your eyes (ignored).
- `C6:4/40` glides into C6 from the previous note, 40 period units per frame (8 slow, 40 fast).
- `G5:4!6` releases the note after 6 frames (staccato without a rest).
- `E6:4~` slurs into E6: new pitch, the envelope keeps going (legato).
- `@lead` instrument, `@2,10,3` v1 instrument, `v12` channel volume 0-15 (dynamics),
  `tv9` track volume (scales the whole channel, used by echo), `transpose=2`.
- `tempo=150` changes the tempo (and keeps the swing).

### Patterns, calls, jumps

```
pat verse   F5:4 F5 A5 G5:2 F5 | E5:4 D5 C5:6 C5:2
pat bF      @bass F3:2 F4 F3 F4 F3 F4 C4 F4
0: call verse x2 call verse +5 label=top ... goto=top
2: call bF call bF x2 -5 call bF +5
```

A pattern is one channel's worth of tokens, stored once and called from any channel and song:
`call NAME [xN] [+T|-T]` plays it N times, transposed by T semitones (drums are not
transposed). A pattern can't call another pattern or hold `[ ]` / labels. `label=NAME` and
`goto=NAME` jump within a channel (several loop points, codas); `[ ... ]` is the v1 loop.
Every channel loops on its own: keep the channel lengths equal (the analysis prints them).

### Songs

```
song bedu bpm=132 rpb=4 swing=54 bar=16
0: @lead ...
1: echo=0,3,9          # pulse 2 = channel 0 again, 3 rows later, track volume 9
```

`rpb` = rows per beat (4 = 16th notes), `swing=54` makes even rows 54% of each pair (55-60 =
shuffle), `groove=3,2,2` any row-length pattern, `bar` = rows per bar for the analysis
(default 4 beats; 12 for 3/4 at rpb 4).

### Sfx

```
inst coin vol=14,12,10,8,6,4,2,0 duty=2 arp=0,0,0,5,5,5,12
sfx coin ch=1
@coin B5:8
```

Sfx run one row per frame on the channel `ch` and can use instruments (not drums or patterns).
While an sfx plays, the music on that channel keeps running silently and comes back.

### From C

```c
music_play_banked(MUSIC_BANK, song_bedu);   /* or music_play(song_x) for home songs */
sfx_play(sfx_coin);
snd_fade(0, 4);            /* fade the music out, 1 step every 4 frames (~1 s) */
snd_volume(15);            /* music volume now; music_play resets it to 15 */
snd_duck(9);               /* music volume limit while an sfx plays */
if (!music_busy()) ...     /* a jingle without goto/[ ] has ended */
```

## 3. A full NES sound

The four channels are a small band: lead singer, second voice, bass, drummer. Each one should
be busy and shaped.

- **Lead (pulse 1)**: an envelope with a little attack and a sustain level below the peak
  (`vol=11,12,12,11,|11`), 25% or 50% duty, vibrato with a delay so short notes stay clean
  (`vib=10,3,5`), `rel=2` so notes end softly. Use a brighter second lead (25%, `arp=12,12,0`
  octave pop) for the repeat of a section.
- **Pulse 2**: a soft second voice (section 1b): offbeat stabs on the chord's third and fifth
  with an envelope that dies in a fifth of a second (`x:2 C#5:4 E5:4 C#5:4 E5:2`, transposed per
  chord with `call hM -5`), a harmony line a third or sixth below the melody (refrains), a
  counter-melody, broken chords written as eighth notes, or **echo** (`1: echo=0,3,9`: the lead
  3 rows later and quieter, great for slow songs). Pulse 2 is as loud as pulse 1 (on the
  console and on a NES), so keep it under the lead: volume 7-9 against the lead's 11. No
  per-frame arpeggio chords (`arp=|0,4,7` held), nothing under C4.
- **Triangle bass**: melodic, with rests: a root and a pickup, the fifth below, walks into the
  next chord, a rest in every bar or two; long notes only in intros and breakdowns (under 1.2 s).
  Not a constant eighth-note pump. Triangle kicks (`tkick`) on beat 1 in breakdowns. The
  triangle is loud on the console: it carries the low end alone.
- **Drums (noise)**: kick / snare from the kit, soft hats (volume 4-6) on eighths only in the
  busier sections, a variation every 2-4 bars, a fill in the last bar of every 8, a crash on
  each new section, softer (`v10`) in intros and breakdowns. No noise beds.
- **Dynamics**: `v` per section (intro 10, verse 12, refrain 15), drop instruments out and
  bring them back, a breakdown before the last chorus, a key change up (+1 or +2) for the
  final round.

## 4. Song form

Never loop 4 bars. In-game music loops after **60-150 s**; menus and title 30-60 s; stings
2-6 s and do not loop.

A good gameplay form (`bedu`, 50 bars at 132 bpm = 90 s):

| part | bars | what changes |
|---|---|---|
| intro | 4 | pads + sparse drums, a pickup into the tune |
| A | 8 | the melody, full groove |
| B | 8 | refrain: harmony on pulse 2, busier drums |
| bridge | 8 | new key (relative minor), new melody built on a motif of A |
| breakdown | 4 | bass + drums, stabs, tension, pickup |
| A' | 8 | A transposed (+2), brighter lead, ornaments, slides |
| B' | 8 | refrain transposed, everything in |
| turnaround | 2 | dominant chord, back to A (`goto=top` after the intro) |

Ways to make a repeat new without new bytes: `call verse +2`, another instrument before the
call, `v` up, a different pulse 2 part under the same melody, drums with fills.

## 5. One identity per scene

| scene | length | character |
|---|---|---|
| title | 30-60 s loop | the game's main theme, confident, full band |
| gameplay | 60-150 s per level, several tracks | driving groove, the theme's motif in new settings |
| tense / danger / timer | 30-60 s | minor, faster or halved bass, ostinato, low pulse 2 |
| boss | 60-90 s | heavy: a 25% duty lead, chromatic bass, kick on every beat |
| victory sting | 2-4 s, no loop | rising arpeggio, major chord, a crash |
| game over | 3-6 s, no loop | falling line, minor, slow release |
| ending / credits | 90-180 s | the themes again, slower and warmer, a ballad section |

Give a game a motif (3-5 notes) and reuse it: in the title, in a level, slowed down in the
game-over sting. Use `music_busy()` to wait for a sting before the next screen.

## 6. Latvian folk material

`docs/melodies/*.abc` are verified transcriptions (melody only); the README there names
sources and what a native listener should check. ABC to our notation: `L:1/8` with `rpb=4`
means an eighth = 2 rows; `K:F` turns B into Bb; lower-case `c` is one octave above `C`
(ABC `C` = our C4; play leads an octave up, in octave 5).

- **Modes**: many Latvian tunes are major or natural minor, some dorian (minor with a raised
  6th) or mixolydian (major with a flat 7th); keep the tune's mode in the harmony (dorian:
  i - IV; mixolydian: I - bVII).
- **Meters**: 2/4 polka and 4/4 dance tunes (drive them, swing 52-58), 3/4 waltzes and songs
  (`bar=12`, waltz bass root-fifth-octave, brushes on 2 and 3), 7/8 or 5/8 dance tunes are
  rarer (group rows 2+2+3; use `groove=` to make the long beat audible).
- **Arranging, not looping**: the tune is A (and maybe a refrain B). Build the form of
  section 4 around it: intro from its last phrase, A, B, a bridge in the relative minor made
  from its opening motif, A' up a tone with ornaments, B', turnaround. Harmonise simply
  (I, IV, V, vi; minor: i, iv, v, VI, VII) and change chords per bar, not per note.
- Respect the tune: don't change its notes in the A sections; ornament (slides, grace notes,
  octave pops) only in the repeats.

## 7. Budgets

- **Bytes**: `bedu` (90 s, 50 bars) is 1251 bytes, `vejini` (84 s) 641. Patterns and calls are
  what make this small; a 2-minute song should be 1-2 KB. Instruments are copied into each song
  that uses them (10 bytes + their lists).
- **Banks**: put songs in a bank with `MUSIC_BANK = n` (MMC3, 8 KB per bank, several songs per
  bank); sfx always stay in HOME.
- **HOME ROM**: the full v2 driver is ~3.1 KB of HOME, the lean v1 driver ~1.4 KB, so the
  first v2 song costs ~1.7 KB of HOME. Check `bankcheck: HOME used/24512` in the build output.
  Pirmā Egle (03) and Rīgas Pagrīde (17) must move code to a bank before switching.
- **CPU**: ~0.8k cycles a frame with v1 songs, ~1.0-1.2k on average with four busy v2
  channels (all the games' songs: 1.04k), peaks ~4-5k on frames where every channel starts a
  pattern and a note (section starts, the loop jump: stagger the channels' pattern starts).
  What costs every frame is what is still moving: a running volume list, a looping arpeggio,
  vibrato, a glide, a pitch list (~50-150 cycles each per channel). A note whose lists have
  ended, or whose volume list sits on a one-value loop (`vol=15,13,|11`), costs only its
  register writes (~100 cycles). **Volume is free**: channel volume `v`, track volume `tv`,
  echo, `snd_volume`, `snd_fade` and `snd_duck` cost the same as full volume (one table
  lookup); a fade step ~200 cycles once. Lag-sensitive games: measure (`render_music.py`
  prints avg/max cycles per song).
- **RAM**: full driver 791 bytes (WRAM on MMC3; 512 of them are the volume and vibrato tables)
  + 13 zero page; lean 88 + 9.

## 8. The console's mix (InfoNES)

The device (riga8-fw `main` since 2026-12-10) mixes linearly
`pulse1*6 + pulse2*6 + triangle*5 + noise*51 (+ DPCM*80)` and removes DC with a 20 Hz filter.
So compared with a real NES: the two pulses are equally loud (as on the chip), the triangle is
louder (a strong bass), noise at volume 15 is very loud (keep hats at 4-8, snares 12-15), and a
stopped triangle holds its level as on the chip (no click). Before 2026-12-10 the console played
pulse 2 at half level; `--mix olddevice` renders that. `render_music.py` uses the console's mix by
default (`--mix device`), and the QA harness's InfoNES records it (`qa/music/infones_audio.py`).
The **web player** (jsnes) uses the real NES's non-linear mixer, like `--mix nes`: quieter
triangle and noise there, so check the balance in both.

**DPCM samples play** on the console and on the InfoNES harness (both are the firmware's core,
which fetches the sample bytes by DMA from `$C000-$FFFF`: a looping 33 kHz test sample comes
out at the right pitch). The engine's sound driver has no DPCM channel, though, and samples
are costly: they must sit in `$C000-$FFFF` (HOME on our MMC3 profile, the fullest bank in
most games), a second of 33 kHz sample is 4 KB, the console mixes them at 80 per step
(louder than anything else: keep `$4011` levels and sample swing small), and on a real NES the
DMA steals CPU cycles and can corrupt pad reads (`pad_poll()` re-reads, so use it). Ask before
building a game on them; a `$4011` write for a click or kick is cheap.

## 9. Checklist before handing in

1. Every song: `render_music.py` analysis read, lengths and loop points as planned, all
   channels the same length, distinct bars > 50% in long songs.
2. WAVs rendered for the songs you changed; listened or at least spot-checked.
3. The game builds (HOME fits), its bot passes on cynes and InfoNES.
4. Sfx still audible over the music (try `snd_duck(10)` if not) and every action has one.
5. The README of the game lists the songs, their form and length.
