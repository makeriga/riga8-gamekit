> From MAKE RIGA's games repository, as written for the console's own collection: "this repository" there
> means that collection, and the games it names are ours. In this kit, read it for your game in `games/`.

# Graphics polish pass

Goal: when people discuss the best-looking NES games, these should give them something to
marvel at. Late-era NES craft (rich tile work, clever palettes, split-scroll parallax where a
game already scrolls, expressive sprites with strong silhouettes, atmospheric backgrounds,
lovely title screens) inside real NES limits and the console's (rows 0-3 and 236-239 not
drawn, 8 sprites a line, no new flicker, no new lag).

Rules for every change: gameplay, collision, hitboxes, timings and text stay as they are;
CHR and bank budgets (bankcheck) hold; art is made by each game's generators (improve those,
never hand-edited CHR). House rules: no orange or red-orange next to black, no Soviet symbols,
no swastika-like or fire-cross shapes, no religious objects the scene doesn't need, no brands,
no real city skylines on titles; Latvian folk ornament welcome. 31 PĪNUPS stays sober.
13 ORC INVADERS is not touched.

Per game: make, quick bot on cynes and InfoNES, `scripts/qa.py smoke`, `tools/metadata.py check`,
docs screenshots and hero regenerated, a before/after sheet judged honestly. One commit per game.

## Survey (December 2026, from each game's docs screenshots)

Ranking: how much a polish pass would improve the game (weak look x how much it is played).
Status is updated as games are done.

| # | Game | Status | Main weakness today | Plan |
|---|---|---|---|---|
| 1 | 01 ŠPROTU KĀRBA | done 0f3b4dc | Black void around and inside the tin; gold frame and gold fish sit on black (reads as orange on black); flat title | Deep-sea backdrop (dithered water gradient, kelp, bubbles) behind the HUD; dark oily-blue tin interior instead of black; tin frame with rivets and a lip; title with a tin, sea and gentle light-line accents |
| 2 | 18 KEBAB | done b1f162f (title) | Title "looks like it was made in '72" (owner); it shows a real skyline (St Peter's, TV tower) | New title: shaded logo with depth, a night street scene of invented buildings, kebab kiosk glowing, the courier mid-ride; no real skyline |
| 3 | 16 ANGĀRS | done b06bc3c | Large black voids in play; flat platforms; orange crates and enemies on black | Night sky gradient and distant hangar vaults behind play, textured girders and walls, warmer lamplight pools, enemies recoloured off orange |
| 4 | 30 SPAGETI | done 2219205 | Black workshop, orange shelves and boat on black; text-only title | Workshop wall (pegboard, shelves with shading), printer frame with metal highlights, title with a printer drawing the logo |
| 5 | 10 BRAINROT BALZAMS | done (gfxB) | Microgame backdrops are flat fills (grey road, red wall); purple title | Texture and depth per microgame (asphalt grain, brick, sky gradients), title backdrop with vortex dither |
| 6 | 25 KAS? KUR? KAD? | done 594a1c3 | Text-only title on black; studio is bare | Studio title card (lights, stage, logo plate), studio backdrop with spotlights and audience |
| 7 | 05 SALŪTS | done 1a64f4a | Garish cyan blocks, flat arena; dark title | Snowy courtyard arena with brick, frosted crates, lamp glow; title with fireworks over invented roofs |
| 8 | 04 BLUĶA VILKŠANA | done 15f5270 | Text-only title; maze walls are flat red brick | Title with the log, ropes and folk ornament band; maze walls with mortar shading, snow caps |
| 9 | 23 ZOLE | done 0ef92fc (logo) | Flat green felt, blocky logo | Felt with subtle weave dither, wooden table rim, logo with bevel and folk ornament |
| 10 | 08 KAIJAS | done (gfxB) | Lower half of the market is black | Market floor, stall fronts, lamp light; seagull sprites with more shading |
| 11 | 29 BUNKURS | title done (gfxB) | Wireframe style is intentional but thin | Keep the vector look; add depth fog dither, glowing HUD frame, title with scanline glow |
| 12 | 14 ZUPAS MĀRIS | done 269f915 | Flat sky and tower walls (own ca65 toolchain) | Sky gradient, stone texture, clouds |
| 13 | 27 JŪRMALAS ŠOSEJA | redrawn (gfxF) | Roadside is flat; sky bands | Dithered sky gradients, pines and dunes with depth, road texture |
| 14 | 26 SIGULDAS TRASE | done 1925b96 | Busy stripes, hard to read | Calmer ice and snow palette, cleaner track walls |
| 15 | 02 RĪGA-TYPE | done 7a20415 | Space stages sparse; real skyline on the title | Starfield layers, invented skyline on the title |
| 16 | 12 NOVUSS '86 | done (gfxC) | Good; board is flat | Wood grain on the board |
| 17 | 09 EGLE PĀRI IELAI | done (gfxC) | Good | Small touches only |
| 18 | 11 DZIESMU SVĒTKI | done (gfxC); redrawn (gfxD) | Busy but rich | Small touches only; round 2: the game screen and the title painted anew |
| 19 | 03 PIRMĀ EGLE | done (gfxC); redrawn (gfxD) | Good | Small touches only; round 2: the fir drawn anew, a logo |
| 20 | 07 TROLEJBUSS NR.15 | done (gfxC); redrawn (gfxD) | Good | Small touches only; round 2: split-scroll far layer, winter pavement |
| 21 | 20 MĀJUP | done (gfxE) | Good, some flat interiors | Interior texture |
| 22 | 28 GALDA RALLIJS | | Good | Small touches only |
| 23 | 19 VĀRNAS | done (gfxE) | Good | Small touches only |
| 24 | 22 VĀVERU KARŠ | done (gfxE) | Good | Small touches only |
| 25 | 21 SAULES KAUJA | done (gfxE); HUD, select, versus (gfxG) | Good | Small touches only |
| 26 | 24 RĪGAS FLIPERIS | | Good (neon) | Small touches only |
| 27 | 15 LĀČPLĒSIS UN KOKNESIS | done (gfxG) | Good; real skyline, orange on black | Invented skylines, cave backdrops, title, heroes |
| 28 | 32 SĒNES | redrawn (gfxF) | Good | Small touches only |
| 29 | 31 PĪNUPS | redrawn (gfxF) | Sober and fitting | Leave unless something reads wrong |
| 30 | 17 RĪGAS PAGRĪDE | | Plain, but the owner may remove the game | Wait for the owner's decision |
| - | 13 ORC INVADERS | skip | | Not touched |

## What was done (first session)

Common moves that worked: replace a black backdrop with a dark scene colour (slate `$0C`,
studio blue `$01`) wherever gold, orange or red art sat on black; give flat areas a material
(granite, ice, pegboard, sea floor); redraw logos with bold strokes, outlines, extrusion or
snow caps; keep every collision map, timing and text as it was. Bots that tested "black"
for a blank screen or rendering off now test "one colour".

- 01: deep-water slate backdrop, a sea behind every screen (bubbles, kelp, sand), new logo,
  silver-bellied sprats, rippling oil, shaded frames. art.py split into common/game/title sets.
- 18: new title picture (invented Jugendstil street at dusk, light-line sky, glowing stand,
  wet street; no real skyline), extruded logo.
- 30: slate night workshop, pegboard wall, title set in the printer and on the bench.
- 25: the whole show in the studio blue, gold marquee bulbs (no red-brown on black).
- 05: Daugava arena in granite/ice/snow instead of saturated cyan, water holes; night slate
  backdrop for the other two arenas.
- 04: night slate streets, red snow-capped logo, red-and-white folk band on the title.
- 23: new title logo (rounded lit block letters, slanted Z, gold-to-amber, extrusion), also on
  the box art. The felt and the cards are as they were; a felt weave would be the next step.

## What was done (second session)

- 16: levels.py got backdrops: a stage's `backdrop(x, y, ch)` fills its empty cells with
  EMPTY metatiles, and metas in its `COMPOSE` set are redrawn over the backdrop (one composite
  per pair, `BD_MAP` maps backdrop colours into the foreground's palette; giving palette 0's
  dark grey the backdrop's slate made lamps, fences and masts composable). Stage 1 warehouse
  front with lancet windows and lamplight, canal trees, pavilion shutters; stage 2 night river
  with light streaks and a granite balustrade; stage 8 bone/steel instead of orange on black
  with the hangar's far wall; stages 3, 4, 6 palette fixes; invented water tower and skyline in
  the bands (real landmarks out); title with steel logo, stars and a full moon behind a silver
  airship. Limits that bit: the metatile RAM tables hold 64 per stage (asserted now), stage 1
  BG page 121/128; the title's CHR split at line 76 needs row 9 drawn with the same tile numbers
  on both title pages. Docs screenshots use a standard palette ($0C reads dark teal there,
  slate blue on the console).
- Not done in 16 (room left): stages 5 and 7 (red warning paint on dark, a backdrop for the
  tower's black grid), a backdrop for stage 3's black ceiling band, nicer canal trees.

## What was done (third session, branch gfxC)

- 12: title redrawn as a picture (rail frame with brass corners, gold extruded logo, diamond
  bands, arched window onto the snowy night, night-slate wall), streamed through the scene
  pipeline over the board's tiles and reloaded on leaving; board with birch-ply grain, bevelled
  mitred rails and deep pockets; disc gloss; club and lamp-room scenes on night slate (no
  black void, no orange on black), Zelma's star-like badge made a round pin.
- 09: no black skies/HUD (blue, storm grey, violet nights; slate title and how-to), granite
  slabs and kerbs, cracked asphalt, snowy cornices and sills; the market scene's real church
  towers replaced by invented houses; the little one no longer an all-dark figure.
- 11: everything on night slate instead of black (game, menus, how-to, every picture), so the
  orange wood bands, the choir and the stage lights never sit on black; St Peter's spire in
  the parade picture is an invented tall house.
- 03: denser fir interior (drooping needle sprays) behind the branches, Mežaparks on a deep
  blue night instead of black, St Peter's spire and the Dome replaced by invented houses.
- 07: night roads in dark grey asphalt (no red bus on black), deep blue sky and river at the
  Stone Bridge, slate title / depot / card / hall, the driver behind the windscreen has a face.

## What was done (third session, branch gfxA)

- 14: tools/backdrop.py draws three layers behind each stage (white clouds, a far skyline as a
  white/sky checker fading to haze, light grey buildings from an 8x8 tile vocabulary) and a
  sky colour per stage (morning, noon, late afternoon, dusk). The stage's 48 backdrop tiles
  are a CHR-RAM overlay at tiles 208-255; metatile tables moved to bank 1 to make room. Title:
  slate night, woven-belt borders, pavilions with gold windows, logo with a drop shadow.
  Cutscene panels can stand on slate; the ending's skyline is invented. Limits that bit:
  48 tiles a stage (draw from a tile vocabulary, align far shapes to 8 px), level column
  definitions (keep the far layer's period at 8 columns), a background tile cannot overlap
  another (features only where their whole box is free or hidden).

- 02: new title (river-blue night, a big leaning chrome-gold logo, the town over its river),
  an invented river town in the night sky band and the cutscenes (no landmarks, no steeples),
  dawn, dusk and boss pictures on slate, far-water light on the Daugava, clouds behind the
  market and the masts, more kinds of stars and the Earth's glowing air in space. Limits: the
  space stage's play field scrolls with the boss, so only uniform decoration works there; a
  title picture can spill into BG slot 0 when the title maps its own page there.

- 26: the ice shaded with whole pixel lines (no shimmer when it scrolls sideways), a pale blue
  floor between azure walls, a snow bank with posts, snow margins without the black row lines,
  round firs, a thin red rail, signs on white boards, the title's name cut from ice. Same
  times and lag frames as before, to the frame.

## Round 2: real redraws (branch gfxD)

A palette change does not count in this round: tiles and sprites are drawn again.

- 11: game screen and title are painted pictures with animation frames in the CHR pages
  (`stagepic.py`, `titlepic.py`): a choir of 16x16 singers in folk costume on staggered tiers
  (they sway and open their mouths), lantern swags, the conductor's stand, lanes with cord
  borders, a woven-belt stage front, an audience of 16x16 people seen from behind; the title has
  a drawn gold logo, the lit shell of the bandstand under a halo of stage light, the midsummer
  glow behind pines. Conductor, notes and meter redrawn.
- 03: the fir is drawn again: a 16x32 picture of boughs per branch layer (dark under the branch,
  needle fans rising to the snow of the next one, lit tips), four outline tiles, branch blocks
  with a dripping cap of snow and a longer fringe, a trunk with furrowed bark and branch collars,
  candle-lit windows, a drawn "PIRMĀ EGLE 1510" logo in the title's frame.
- 07: split-scroll parallax. Rows 4-7 are a far layer, a 256x32 picture per street in a tile
  table of its own (`far.py`: dusk town with golden windows, hazy roofs and clouds, the far bank
  under a full moon, snowed-in roofs with chimney smoke, sunrise behind pines), scrolled at a
  quarter speed between two IRQ splits; the street is rows 8-29. A winter pavement, slush and
  wet streaks on the road, stone fronts, the trolleybus and the minibus redrawn; the depot
  picture's TV tower is an invented water tower. How it is done so that it costs no lag: the
  far rows hold tiles $80-$FF in order and are never streamed, and the far split is moved only
  when it changes.

## Notes for the next session

- Round 2 leftovers: 11 the cutscene pictures and the song cards are as they were; 03 the climbers'
  sprites and the cutscene pictures are as they were; 07 the title has no far layer yet, the wooden
  house tiles and the passengers are as they were.
- 10 BRAINROT BALZAMS (next): flat fills per microgame (grey road, white snow, purple and red
  walls); give each a texture and a sky gradient; the title is flat purple with text only
  (vortex dither backdrop, a bigger logo). "GODA SARDZE" shows a real monument: consider an
  invented one.

## What was done (third session)

- 10: every microgame got a painted backdrop (`art_bd.py`: one picture per microgame in NES
  colours, quantised per 16x16 block with the microgame's palettes from `src/main.c`, cut into its
  page; a colour a block's palette lacks is an error). Room: a microgame page keeps only the big-font
  tiles of its own instruction word. GODA SARDZE now has an invented monument (stele, folk band,
  eight-pointed star, oak crown). Title on its own pages: 24x24 extruded logo, dithered vortex.
  Not done: the interlude/host cards and the intro are as they were.
- 08: the halls are slate, not black, with a dim brick end wall in the empty cells (two tiles:
  the hall pages had 17-30 tiles free); the title on its own CHR page with an outlined gold logo.
  Not done: lamps and light pools, gull sprite shading, the black round/winner cards.

- 29: the title only: extruded wireframe logo and corridor with a phosphor bloom on scanlines.
  Not done: depth fog and a glowing view frame in play (the game BG set has no spare tiles).

## Notes for the next session

- 08 KAIJAS, 29 BUNKURS, 14 ZUPAS MĀRIS, 27, 26, 02 and the rest as in the table.

## What was done (fourth session, branch gfxE)

- 20: title redrawn as a dawn picture (Tian Shan in alpenglow, backlit grass and tulips, bevelled
  logo, cross-stitch tulip sprigs and a woven belt around the menu, slate instead of black; four CHR
  bands); invented old town and water tower in the Brīvības and market bands (St Peter's, the
  Academy of Sciences and the Freedom Monument out); kitchen wallpaper, stove and glazed tiles;
  raised panels under the stairs. Limits: level hi sets are full (stairs and kitchen at 127-128/128),
  so texture must repeat on a 16 px grid.
- 19: title redrawn as a picture (street-name plate, glossy crow-black logo with a crow on it, a
  weeping birch with hooded crows, a lamp, the yard with the slabs, pavilion and firs) in four
  CHR bands; text screens on night slate. Split lines sit on pixel rows of one colour (cynes and
  fceux repeat the start of a split line at its end: invisible there).
- 22: title redrawn on night slate (moon, invented park and bandstand, the hero on an oak branch;
  no real skyline, nothing orange on black); invented towers and a memorial column in the
  Bastejkalns band, a chimney and water tower for the TV tower over the roofs; menus on slate.
  Not done: the battle bands are still flat one-palette silhouettes (128 tiles each, CHR at
  95/252 KB: a second band bank needs a split on a one-colour line).
- 21: title on night slate (steel logo, a band of folk sun signs round the year, the sunrise over
  the swamp; the black fighter silhouettes are gone), story pictures on slate with lit figures
  (indigo bodies, a rim of the scene's light) instead of black ones, a violet dusk over the
  burning fort instead of red over black, the Order's banner and Volkwin's tabard show a red sword
  instead of a cross; UI screens on slate. Not done: the fight HUD stays on black; the select and
  versus screens stay black (portrait outlines are the backdrop colour).
- 15 LĀČPLĒSIS UN KOKNESIS (not done this session): real Old Rīga skyline (St Peter's, the Dome,
  St Jacob's, the TV tower) in gfx/prologue.py, gfx/tilesets.py skyline_metas and the city tiles;
  orange hero on black caves and screens. Needs an invented skyline and slate/teal backdrops.

## Round 3: the last NES games (branch gfxF)

- 27: a painted far sky per place on its own split (parallax at half speed with a drift), haze
  rows, two-depth skylines (an invented town instead of the real spires), a gravel shoulder,
  Scots pines, birches, the car and the traffic redrawn, a drawn title logo with speedlines.
- 28: surfaces painted as materials by position (table boards, glazed tiles, grass and deck,
  steel plates and a cutting mat, snow ripples), lit edges and fading shadows, object shadows,
  deep blue instead of black under the table and on every menu, a drawn logo with flags and a
  woven gingham on the title. Terrain per cell identical.
- 24: the name as neon tubes in a neon-sign frame with stars (title, cover), the lower table's
  guides and slingshots glow onto the floor. The table's bands are full (128/122/121/116 tiles):
  more glow on the upper table needs tiles taken from somewhere else.
- 32: the flat mist band became a misty dawn with three depths of spruces, mist and a glow; shafts
  of light through the forest; the picker with a face and a folk-band cap; foliage beside the
  title's frame (the title shows palette 1 in palette 3's colours).
- 31 (sober): a quiet winter-night farmstead on the title (lit window, smoke, footprints, snowy
  spruces), the day wall as round logs with daylight in the chinks. Not done: the night maps.

## What was done (fifth session, branch gfxG)

- 15: nothing on black (stages, HUD, manual, story, text screens on night slate; $3F10 repeats the
  universal colour or it turns black again); invented towns instead of Old Rīga in stage 1, the far
  banks of stages 2 and 8 and the prologue; stage 1's caves get a far wall of rock strata with moss,
  wet ledges, flickering torches and dripping icicles (backdrop metatiles in the empty cells,
  static tiles in a per-stage copy of BG slot 0); stage 2's dark river with the town's lights,
  stage 8's dithered dawn; the title painted anew in five CHR bands (bevelled logo, aurora over a
  hillfort and an oak, the frozen river, a woven belt); the brothers' heads and torsos redrawn, far
  limbs in shadow. Not done: split-scroll parallax for stage 2, boss sprites.
- 21: the leftovers: fights on night slate (the arenas' black shades too, so no sunset or fire over
  black), the HUD in a painted frame (its own slot-1 set for lines 0-47: a cord along the top, carved
  posts round the timer, a star, a woven band between the tags), select, versus and the VS card on
  slate with woven bands in every portrait bank. Portrait outlines are now the slate (no colour left
  for a separate outline).
