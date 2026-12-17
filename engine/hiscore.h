/* riga8 high-score table (5 entries; RAM on NROM, battery-backed on MMC3) + initials entry with a rude-word filter */
#ifndef HISCORE_H
#define HISCORE_H
#include "riga8.h"

#define HS_COUNT 5
typedef struct { u8 name[3]; u8 score[6]; } hs_entry;
extern hs_entry hs_table[HS_COUNT];

void __fastcall__ hs_init(const char *default_name);           /* fills with demo scores */
u8 __fastcall__ hs_qualifies(const u8 *score6);                 /* 1 if it makes the table */
void __fastcall__ hs_draw(u16 adr);                              /* rendering off; 5 rows */
/* Runs its own frame loop (rendering on), read from pad padn. Draws "VĀRDS: ___" at adr
 * (10 tiles). Inserts the entry and returns its slot (HS_COUNT if it no longer fits). */
u8 __fastcall__ hs_enter(u16 adr, const u8 *score6, u8 padn);
/* hs_enter() ends each of its frames with hs_frame() when set, frame_end() otherwise
 * (frame_end runs the engine sound driver). A game with its own sound driver sets it to its
 * own "update sound + ppu_wait_nmi" so its music keeps playing during initials entry.
 * MMC3: a home (non-banked) function. Default 0. */
extern void (*hs_frame)(void);

#ifdef RIGA8_MMC3
/* MMC3: hs_table lives in battery WRAM. hs_init() keeps a table whose checksum is valid
 * (hs_loaded = 1) and only writes the defaults otherwise; hs_enter() saves by itself.
 * Call hs_save() after changing hs_table directly. */
extern u8 hs_loaded;
void hs_save(void);
#endif
#endif
