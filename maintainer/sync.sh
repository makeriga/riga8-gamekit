#!/bin/bash
# Maintainers only: refresh this kit from MAKE RIGA's games repository (makeriga/riga8-games, private).
#
#   maintainer/sync.sh [path to riga8-games]        default ../riga8-games
#
# Copies the shared parts every game is built on (engine, tools, QA harness, template, the
# reference docs and the agent briefs) at the games repository's current commit, swaps the
# harness's scratch paths for ~/.cache/riga8, and writes the commit to maintainer/SOURCE.
# The kit's own files (README.md, AGENTS.md, Makefile, docs/RECIPE.md, docs/NEW_GAME.md,
# docs/PACKING.md, docs/RULES.md, scripts/setup.sh, scripts/pack.sh, maintainer/overlay/) are not touched;
# the overlay is copied on top at the end.
set -euo pipefail
cd "$(dirname "$0")/.."
G=${1:-../riga8-games}
[ -d "$G/engine" ] || { echo "no games repo at $G" >&2; exit 2; }

files() { git -C "$G" ls-files "$@"; }           # tracked files only: no build output, no caches
copy() { for f in $(files "$@"); do mkdir -p "$(dirname "$f")"; cp "$G/$f" "$f"; done; }

rm -rf engine tools qa templates docs/reference docs/briefs docs/melodies
copy engine tools templates/mmc3-game
copy qa/harness qa/romtest qa/romtest-mmc3 qa/music qa/music-demo qa/breath.py qa/ribbon.py
rm -f qa/music-demo/*.mp3                         # recordings, 3.5 MB: the songs.txt is the reference
rm -f tools/book.py                               # books are the reading room's, not games'
mkdir -p docs/reference docs/briefs docs/melodies
for d in METADATA CONSOLE MUSIC_GUIDE GFX_POLISH AGENT_BRIEF; do cp "$G/docs/$d.md" docs/reference/; done
for b in PASS3_BRIEF PASS4_BRIEF SOUNDTRACK_BRIEF; do cp "$G/docs/briefs/$b.md" docs/briefs/; done
copy docs/melodies
mkdir -p scripts
cp "$G/scripts/qa.py" "$G/scripts/requirements.txt" scripts/

# the harness's defaults point at an agent's scratch folder: use the cache setup.sh fills
grep -rl '/tmp/claude-0' qa | while read -r f; do
  sed -i -e 's#/tmp/claude-0/riga8-fw-src#$HOME/.cache/riga8/riga8-fw-src#g' \
         -e "s#'/tmp/claude-0/emu'#require('os').homedir() + '/.cache/riga8/jsnes'#g" \
         -e 's#"/tmp/claude-0/emu"#os.path.expanduser("~/.cache/riga8/jsnes")#g' "$f"
done
sed -i 's#SRC="${INFONES_SRC:-$HOME/.cache/riga8/riga8-fw-src}"#SRC="${INFONES_SRC:-$HOME/.cache/riga8/riga8-fw-src}"#' qa/harness/infones/build.sh
sed -i 's#, "/tmp/claude-0/emu")#,)#' scripts/qa.py
sed -i -e 's#/tmp/claude-0/emu#~/.cache/riga8/jsnes#g' -e 's#/tmp/claude-0/soundtracks/#a scratch folder such as ~/riga8-soundtracks/#g' docs/reference/*.md docs/briefs/*.md
! grep -rn '/tmp/claude' . --include=* -I | grep -v maintainer/ || { echo "scratch paths left" >&2; exit 1; }

# docs copied from the games repo link to its own files; point those links at the kit's
sed -i -e 's#(\.\./AGENTS\.md)#(../../AGENTS.md)#g' -e 's#(\.\./engine/README\.md#(../../engine/README.md#g' \
       -e 's#(\.\./tv/README\.md)#(https://github.com/makeriga/riga8-fw)#g' -e 's#(melodies/#(../melodies/#g' \
       -e 's#(MUSIC_GUIDE\.md)#(MUSIC_GUIDE.md)#g' -e 's#(\.\./books/README\.md)#(https://github.com/makeriga/riga8-fw)#g' docs/reference/*.md
cp -r maintainer/overlay/. .                     # the kit's own additions on top (the template's game card)
# briefs and references name each other at their old places in docs/
sed -i -e 's#docs/\(AGENT_BRIEF\|MUSIC_GUIDE\|METADATA\|CONSOLE\|GFX_POLISH\)\.md#docs/reference/\1.md#g' docs/briefs/*.md docs/reference/*.md
sed -i -e 's#docs/\(AGENT_BRIEF\|MUSIC_GUIDE\|METADATA\|CONSOLE\|GFX_POLISH\)\.md#docs/reference/\1.md#g' engine/README.md templates/mmc3-game/README.md
sed -i 's#\](briefs/)#](../briefs/)#g' docs/reference/AGENT_BRIEF.md
# CONSOLE.md shows the design mockups (docs/console/ in the games repo, outdated): link the firmware's own screens
python3 - <<'PY'
import re
p = 'docs/reference/CONSOLE.md'
s = open(p, encoding='utf-8').read()
s = re.sub(r'Mockups \(320 x 240.*?\n\n\| \| \|\n.*?\n\n', 'The screens as the console draws them (320 x 240, from the firmware\'s own code): '
           '[riga8-fw docs/screens](https://github.com/makeriga/riga8-fw/tree/main/docs/screens).\n\n', s, count=1, flags=re.S)
s = s.replace('`docs/console/heroes-today.png`\n  shows what the default picks today; about half land on menus. ', '')
open(p, 'w', encoding='utf-8').write(s)
PY
for f in docs/reference/*.md docs/briefs/*.md; do
  { printf '> From MAKE RIGA'"'"'s games repository, as written for the console'"'"'s own collection: "this repository" there\n> means that collection, and the games it names are ours. In this kit, read it for your game in `games/`.\n\n'; cat "$f"; } > "$f.tmp" && mv "$f.tmp" "$f"
done
git -C "$G" log -1 --format='riga8-games %H %cs' > maintainer/SOURCE
echo "synced from $(cat maintainer/SOURCE)"
