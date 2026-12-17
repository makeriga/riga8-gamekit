#!/bin/bash
# Pack your games for the console's SD card (docs/PACKING.md):
#   card/roms/NES/NN-name.nes      every game's ROM
#   card/metadata/NES/...          its game card, box, hero picture and preview, named by the ROM's CRC
# Copy the *contents* of card/ to the root of the SD card. Folders merge with what is there.
#
#   scripts/pack.sh [--record] [NN-name ...]     (make pack runs make check and make first)
set -euo pipefail
cd "$(dirname "$0")/.."
REC=()
[ "${1:-}" = "--record" ] && { REC=(--record); shift; }
GAMES=("$@")
[ ${#GAMES[@]} -gt 0 ] || mapfile -t GAMES < <(cd games && ls -d [0-9]*/ 2>/dev/null | tr -d /)
[ ${#GAMES[@]} -gt 0 ] || { echo "pack: no games in games/ (docs/NEW_GAME.md)" >&2; exit 1; }
rm -rf card
mkdir -p card/roms/NES
for n in "${GAMES[@]}"; do
  roms=(games/"$n"/build/*.nes)
  [ -f "${roms[0]}" ] || { echo "pack: no ROM in games/$n/build (run make)" >&2; exit 1; }
  [ ${#roms[@]} -eq 1 ] || { echo "pack: more than one ROM in games/$n/build" >&2; exit 1; }
  size=$(stat -c %s "${roms[0]}")
  [ "$size" -le $((16 + 256*1024 + 256*1024)) ] || { echo "pack: games/$n ROM is $size bytes, over the MMC3 profile's 256 KB PRG + 256 KB CHR" >&2; exit 1; }
  cp "${roms[0]}" "card/roms/NES/$n.nes"
done
python3 tools/metadata.py build card --games "${GAMES[@]}" "${REC[@]}"
echo
echo "card/ is ready: copy what is inside it to the root of the SD card."
find card -type f | sort | sed 's/^/  /' | head -40
