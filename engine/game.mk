# Shared build for every riga8 game. A game's Makefile is:
#   NAME = sprotu-karba
#   include ../../engine/game.mk
# Expects src/*.c (and optional src/*.s), art.py (writes build/game.chr + build/tiles.h), songs.txt.
# songs.txt -> build/music.h (tools/music.py); the sound driver is engine/sound.s, full or lean
# depending on whether a song uses sound v2 notation (docs/MUSIC_GUIDE.md).
#
# PROFILE = mmc3 (before the include) builds the MMC3 "big cartridge" layout instead of NROM:
#   CHR_KB = 128     CHR ROM size in KB (8..256, multiple of 8)
#   MUSIC_BANK = 2   optional: songs.txt songs go to PRG bank 2 (play with music_play_banked)
ENGINE := ../../engine
TOOLS  := ../../tools
MIRRORING ?= 1
PROFILE ?= nrom
ROM    := build/$(NAME).nes
CSRC   := $(wildcard src/*.c) $(ENGINE)/text.c $(ENGINE)/hiscore.c
CFLAGS := -g -t nes -Oirs -I $(ENGINE) -I build
CFG    := $(ENGINE)/nes.cfg
R8FLAGS :=
LDEXTRA :=
POSTLINK :=
MUSICOBJ :=
BOOTLIB :=
CONSOLELIB := build/console.lib
UILIB := build/console_ui.lib

ifeq ($(PROFILE),mmc3)
CHR_KB ?= 128
CSRC    += $(ENGINE)/mmc3.c
CFLAGS  += -D RIGA8_MMC3
CFG     := $(ENGINE)/mmc3.cfg
R8FLAGS := -D MMC3=1 -D CHR_KB=$(CHR_KB)
LDEXTRA := -D __CHR_SIZE__=$(shell echo $$(($(CHR_KB) * 1024))) --dbgfile build/$(NAME).dbg
POSTLINK = python3 $(TOOLS)/bankcheck.py build $(NAME) && \
	python3 $(ENGINE)/boot/bootchr.py $@ build/labels.txt $(ENGINE)/boot_kit/boot.chr || { rm -f $@; exit 1; }
BOOTLIB := build/boot.lib
ifneq ($(MUSIC_BANK),)
MUSICOBJ := build/music.o
endif
else ifneq ($(PROFILE),nrom)
$(error PROFILE must be nrom or mmc3)
endif

COBJ   := $(patsubst %.c,build/%.o,$(notdir $(CSRC)))
SOBJ   := $(patsubst src/%.s,build/%.o,$(wildcard src/*.s))
SNDOBJ := build/snd_engine.o

vpath %.c src $(ENGINE)

$(ROM): $(COBJ) $(SOBJ) $(SNDOBJ) $(MUSICOBJ) $(BOOTLIB) $(CONSOLELIB) $(UILIB) build/riga8.o build/chr.o $(CFG)
	ld65 -C $(CFG) -o $@ build/riga8.o $(COBJ) $(SOBJ) $(SNDOBJ) $(MUSICOBJ) build/chr.o $(BOOTLIB) $(CONSOLELIB) $(UILIB) nes.lib -m build/map.txt -Ln build/labels.txt $(LDEXTRA)
	$(POSTLINK)

# build/vars.stamp holds the variables that change what gets built (profile, mirroring, CHR
# size, music bank, flags). It is rewritten only when they change, so switching PROFILE or
# CHR_KB rebuilds the objects, riga8.o (iNES header) and the link instead of keeping a stale
# header. Game rules added after the include get it through the explicit list below.
BUILDVARS = PROFILE=$(PROFILE) MIRRORING=$(MIRRORING) CHR_KB=$(CHR_KB) MUSIC_BANK=$(MUSIC_BANK) \
	CFLAGS=$(CFLAGS) R8FLAGS=$(R8FLAGS) LDEXTRA=$(LDEXTRA) CFG=$(CFG)
build/vars.stamp: FORCE | build
	@echo '$(BUILDVARS)' | cmp -s - $@ || echo '$(BUILDVARS)' > $@

$(COBJ) $(SOBJ) $(SNDOBJ) $(MUSICOBJ) $(BOOTLIB) $(CONSOLELIB) $(UILIB) build/riga8.o build/music.h $(ROM): build/vars.stamp

# engine/sound.s: the full sound v2 driver when music.h says MUSIC_V2 (a songs.txt song uses
# v2 notation), else the lean v1 driver (~1.5 KB less HOME ROM, less RAM)
$(SNDOBJ): $(ENGINE)/sound.s build/music.h | build
	ca65 -g -t nes $(R8FLAGS) $$(grep -q '^#define MUSIC_V2' build/music.h && echo -D SND_V2) -o $@ $<

build/%.o: src/%.s | build
	ca65 -g -t nes -I $(ENGINE) -o $@ $<

build/%.o: %.c build/tiles.h build/music.h $(wildcard src/*.h) $(wildcard $(ENGINE)/*.h) | build
	cc65 $(CFLAGS) -o build/$*.s $<
	ca65 -g -t nes -o $@ build/$*.s

# MMC3: the boot splash (engine/boot) as a library, so it is linked only when a game calls
# riga8_boot(); bootchr.py (POSTLINK) then puts its tiles in the last 4 KB of CHR ROM.
# riga8_console() (engine/console.c) the same way: a library, linked only when called.
build/console.lib: $(ENGINE)/console.c $(ENGINE)/riga8.h | build
	cc65 $(CFLAGS) -o build/console.s $<
	ca65 -g -t nes -o build/console.o build/console.s
	rm -f $@ && ar65 a $@ build/console.o

# the shared menu sounds + cursor colour (engine/console_ui.c): the same
build/console_ui.lib: $(ENGINE)/console_ui.c $(ENGINE)/riga8.h | build
	cc65 $(CFLAGS) -o build/console_ui.s $<
	ca65 -g -t nes -o build/console_ui.o build/console_ui.s
	rm -f $@ && ar65 a $@ build/console_ui.o

build/boot.lib: $(ENGINE)/boot/riga8_boot.c $(ENGINE)/boot_kit/boot_kit.h $(ENGINE)/riga8.h | build
	cc65 $(CFLAGS) -D RIGA8_CHR_KB=$(CHR_KB) -I $(ENGINE)/boot_kit -o build/riga8_boot.s $<
	ca65 -g -t nes -o build/riga8_boot.o build/riga8_boot.s
	rm -f $@ && ar65 a $@ build/riga8_boot.o

build/riga8.o: $(wildcard $(ENGINE)/*.s) | build
	ca65 -g -t nes -D MIRRORING=$(MIRRORING) $(R8FLAGS) -I $(ENGINE) -o $@ $(ENGINE)/riga8.s

build/chr.o: build/game.chr | build
	printf '.segment "CHARS"\n.incbin "build/game.chr"\n' > build/chr.s
	ca65 -o $@ build/chr.s

build/game.chr build/tiles.h: art.py $(TOOLS)/chr.py | build
	python3 art.py build

ifeq ($(MUSICOBJ),)
build/music.h: songs.txt $(TOOLS)/music.py | build
	python3 $(TOOLS)/music.py songs.txt $@
else
build/music.h build/music.c: songs.txt $(TOOLS)/music.py | build
	python3 $(TOOLS)/music.py songs.txt build/music.h --bank $(MUSIC_BANK)

build/music.o: build/music.c build/music.h $(wildcard $(ENGINE)/*.h)
	cc65 $(CFLAGS) -o build/music.s build/music.c
	ca65 -g -t nes -o $@ build/music.s
endif

build:
	mkdir -p build

clean:
	rm -rf build

FORCE:

.PHONY: clean FORCE
