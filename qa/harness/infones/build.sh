#!/bin/bash
# Build the headless InfoNES runner (libriga8_infones.so) used by qa/harness/infones.py.
#
#   qa/harness/infones/build.sh            # fetch (if needed) + build
#
# The core is the console's own: makeriga/riga8-fw (the RĪGA-8 firmware, a fork of
# pico-infonesPlus), at a pinned commit. It is GPL (InfoNES: GPLv2, pico-infonesPlus and
# riga8-fw: GPLv3) and is NOT vendored into this repo: it is fetched into $INFONES_SRC.
# Output: $INFONES_BUILD/libriga8_infones.so (default qa/harness/infones/build/,
# gitignored via the repo-wide "build/" rule).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO=https://github.com/makeriga/riga8-fw.git
COMMIT=aed1e8721e78c850d4b7ebe60445d210e0e65ffc   # riga8-fw main, 2026-12-13 (console info version 2)
SRC="${INFONES_SRC:-$HOME/.cache/riga8/riga8-fw-src}"
OUT="${INFONES_BUILD:-$HERE/build}"

have=$(git -C "$SRC" rev-parse HEAD 2>/dev/null || echo none)
# The default source dir, a checkout this script made (it leaves .git/riga8-harness), an old
# one of upstream pico-infonesPlus, or none yet: (re)fetch the pinned commit into it. Any other
# source (INFONES_SRC pointed at a firmware work tree, say) is built as it is, with a warning.
managed=0
if [ -z "${INFONES_SRC:-}" ] || [ ! -e "$SRC/.git" ] || [ -e "$SRC/.git/riga8-harness" ] ||
   git -C "$SRC" remote get-url origin 2>/dev/null | grep -q pico-infonesPlus; then
    managed=1
fi
if [ "$have" != "$COMMIT" ] && [ $managed = 1 ]; then
    echo "fetching riga8-fw $COMMIT into $SRC"
    mkdir -p "$SRC"
    git -C "$SRC" init -q
    touch "$SRC/.git/riga8-harness"
    git -C "$SRC" remote remove origin 2>/dev/null || true
    git -C "$SRC" remote add origin "$REPO"
    git -C "$SRC" fetch -q --depth 1 origin "$COMMIT"
    git -C "$SRC" checkout -q --force FETCH_HEAD
    git -C "$SRC" submodule sync -q
    # pico_shared (the firmware's branch pico_shared-riga8) and pico_lib give the headers
    git -C "$SRC" submodule update -q --init --depth 1 pico_lib pico_shared 2>/dev/null ||
        git -C "$SRC" submodule update -q --init pico_lib pico_shared
    have=$(git -C "$SRC" rev-parse HEAD)
fi
[ -f "$SRC/infones/InfoNES.cpp" ] || { echo "no InfoNES core in $SRC" >&2; exit 1; }
[ "$have" = "$COMMIT" ] || echo "warning: $SRC is at $have, tested with $COMMIT" >&2

mkdir -p "$OUT"
# The firmware's "Default DVI" palette (RGB444), from its host harness.
awk '/^WORD NesPalette\[64\] = \{/,/^\};/' "$SRC/hosttest/host_main.cpp" > "$OUT/palette.inc"
[ -s "$OUT/palette.inc" ] || { echo "could not extract NesPalette" >&2; exit 1; }

# Same defines as the firmware's hosttest/build.sh (RP2350 + framebuffer configuration,
# INFONES_CONSOLE_INFO: the console info block at $5FF8-$5FFF, set by rn_console_info).
g++ -O2 -fPIC -shared -std=gnu++17 -w \
  -DPICO_RP2350=1 -DNDEBUG -DPICO_NO_HARDWARE=1 -DINFONES_CONSOLE_INFO=1 \
  -DRIGA8_FW_COMMIT="\"${have:0:12}\"" \
  -I "$OUT" -I "$SRC/hosttest/shim" -I "$SRC/infones" -I "$SRC/pico_lib" -I "$SRC/pico_shared" -I "$SRC" \
  -o "$OUT/libriga8_infones.so.tmp.$$" \
  "$HERE/riga8_infones.cpp" "$SRC/hosttest/stubs.cpp" "$SRC/state.cpp" \
  "$SRC"/infones/{InfoNES,K6502,InfoNES_Mapper,InfoNES_pAPU,InfoNES_pAPU_Vrc7,InfoNES_Region,InfoNES_NSF,InfoNES_FDS}.cpp
# rename, never overwrite in place: running bots keep the old library mapped
mv -f "$OUT/libriga8_infones.so.tmp.$$" "$OUT/libriga8_infones.so"
echo "built: $OUT/libriga8_infones.so (riga8-fw @ ${have:0:12})"
