#!/bin/bash
# One-time (and idempotent) setup of the RĪGA-8 game kit's toolchain on Ubuntu 24.04 / Debian 12 or later
# (on macOS or Windows: use Ubuntu in a VM, WSL or a container).
#
#   scripts/setup.sh            everything: packages, Python modules, jsnes, the InfoNES runner
#   scripts/setup.sh --no-apt   skip apt (no sudo; install the packages yourself)
#
# Installs:
#   apt     cc65 (2.19), fceux, xvfb, g++, make, git, curl, zip, ffmpeg, nodejs/npm, Python dev
#           headers
#   pip     scripts/requirements.txt (cynes, nes-py, numpy, Pillow); into the active virtualenv,
#           else with --user
#   npm     jsnes 1.2.1 into ~/.cache/riga8/jsnes  (the smoke test's jsnes column; JSNES_DIR)
#   build   the headless InfoNES runner (qa/harness/infones/build.sh; source in ~/.cache/riga8)
# Re-running it skips whatever is already there. Then: make -j4 && make test
set -euo pipefail
cd "$(dirname "$0")/.."
CACHE="${RIGA8_CACHE:-$HOME/.cache/riga8}"
mkdir -p "$CACHE"
say() { printf '\n== %s\n' "$*"; }

if [ "${1:-}" != "--no-apt" ]; then
  say "apt packages"
  PKGS="cc65 fceux xvfb g++ make git curl xz-utils zip ffmpeg nodejs npm python3 python3-pip python3-venv python3-dev"
  missing=$(for p in $PKGS; do dpkg -s "$p" >/dev/null 2>&1 || echo "$p"; done)
  if [ -n "$missing" ]; then
    SUDO=$([ "$(id -u)" = 0 ] && echo "" || echo sudo)
    $SUDO apt-get update -qq
    # shellcheck disable=SC2086
    $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends $missing
  else
    echo "all installed"
  fi
fi

say "check cc65 version (2.19 wanted)"
cc65 --version 2>&1 | head -1
cc65 --version 2>&1 | grep -q "2\.19" || echo "warning: the games are tested with cc65 2.19 (Ubuntu 24.04's package)" >&2

say "Python packages"
if python3 -c "import cynes, nes_py, numpy, PIL, yaml" 2>/dev/null; then
  echo "all installed"
elif [ -n "${VIRTUAL_ENV:-}" ]; then
  python3 -m pip install -r scripts/requirements.txt
else
  python3 -m pip install --user -r scripts/requirements.txt 2>/dev/null ||
    python3 -m pip install --user --break-system-packages -r scripts/requirements.txt
fi

say "jsnes 1.2.1 (smoke test)"
if [ -f "$CACHE/jsnes/node_modules/jsnes/package.json" ]; then
  echo "installed in $CACHE/jsnes"
else
  mkdir -p "$CACHE/jsnes"
  npm install --silent --no-audit --no-fund --prefix "$CACHE/jsnes" jsnes@1.2.1
fi

say "InfoNES runner (the console's emulator core)"
# rebuilt when missing or not built from riga8-fw (no rn_core)
if grep -q rn_core qa/harness/infones/build/libriga8_infones.so 2>/dev/null; then
  echo "built: qa/harness/infones/build/libriga8_infones.so"
else
  INFONES_SRC="$CACHE/riga8-fw-src" bash qa/harness/infones/build.sh
fi

say "done"
cat <<MSG
Your first game:  cp -r templates/mmc3-game games/01-my-game  (docs/NEW_GAME.md)
Build and test:   make -j4 && make test
Smoke test:       make smoke     (set RIGA8_CACHE=$CACHE if you changed it; JSNES_DIR=$CACHE/jsnes for smoke.py alone)
Hand play:        python3 qa/harness/play.py ROM SESSION "START*2 -*60 RIGHT*120"
MSG
