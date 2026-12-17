# RĪGA-8 game kit: build, test and pack your games from the repository root.
#
#   make              build every game in games/NN-name/ and the template
#   make test         each game's QA bot, quick mode, on cynes and InfoNES (the console's core)
#   make smoke        qa/harness/smoke.py on every ROM: cynes, InfoNES, nes-py, jsnes, fceux NTSC/PAL/Dendy
#   make check        validate every game's metadata.txt (the console's game card)
#   make covers       covers.png: every game's box at full size and at 44 x 60, as the console shows it
#   make pack         card/: your ROMs in roms/NES/ and their metadata/, ready to copy onto the SD card
#   make clean        every build/ plus card/ and qa/results/
#
# One game only:  make test GAMES=01-my-game     Options: JOBS=N, EMUS=cynes,infones, FULL=1, RECORD=1
# First-time setup on Ubuntu/Debian: scripts/setup.sh

SHELL     := /bin/bash
GAMES     ?= $(notdir $(patsubst %/Makefile,%,$(wildcard games/[0-9]*/Makefile)))
JOBS      ?= $(shell nproc 2>/dev/null || echo 2)
EMUS      ?= cynes,infones
SUBFLAGS   = $(filter-out -j% --jobserver%,$(MAKEFLAGS))

all: $(addprefix build-,$(GAMES)) template

build-%:
	@echo "== games/$*"
	@MAKEFLAGS='$(SUBFLAGS)' $(MAKE) --no-print-directory -C games/$*

template:
	@echo "== templates/mmc3-game"
	@MAKEFLAGS='$(SUBFLAGS)' $(MAKE) --no-print-directory -C templates/mmc3-game

test: all
	python3 scripts/qa.py bots $(if $(FULL),,--quick) --emus $(EMUS) --jobs $(JOBS) $(addprefix games/,$(GAMES))

smoke: all
	python3 scripts/qa.py smoke --jobs $(JOBS) $(addprefix games/,$(GAMES))

check:
	python3 tools/metadata.py check --games $(GAMES)

covers: all
	python3 tools/metadata.py covers covers.png --games $(GAMES)

pack: check all
	bash scripts/pack.sh $(if $(RECORD),--record) $(GAMES)

clean:
	@for g in $(GAMES); do $(MAKE) --no-print-directory -s -C games/$$g clean; done
	@$(MAKE) --no-print-directory -s -C templates/mmc3-game clean
	rm -rf card qa/results covers.png

.PHONY: all template test smoke check covers pack clean
