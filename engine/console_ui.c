/* riga8 console UI conventions (engine/README.md "Console UI conventions", docs/CONSOLE.md):
 * the three shared menu sounds and the light-line cursor colour. Built into build/console_ui.lib by
 * game.mk, so a game that never calls any of it links none of it (its ROM bytes do not change).
 *
 * The sounds are sound-v1 sfx streams (they play on the lean and the full driver alike):
 * pulse 2 (the channel the games' sfx use), duty 50 %, volume 8-9, 3-9 frames, soft decay.
 * Written in tools/music.py v1 notation:
 *   sfx ui_move ch=1   @2,8,2 A5:3
 *   sfx ui_open ch=1   @2,9,2 E5:2 A5:3 C6:4
 *   sfx ui_back ch=1   @2,9,2 C6:2 G5:2 D5:4                                                */
#include "riga8.h"

static const u8 sfx_ui_move[7]  = { 1, 224, 136, 2, 45, 3, 255 };
static const u8 sfx_ui_open[11] = { 1, 224, 137, 2, 40, 2, 45, 3, 48, 4, 255 };
static const u8 sfx_ui_back[11] = { 1, 224, 137, 2, 48, 2, 43, 2, 38, 4, 255 };

void ui_snd_move(void) { sfx_play(sfx_ui_move); }
void ui_snd_open(void) { sfx_play(sfx_ui_open); }
void ui_snd_back(void) { sfx_play(sfx_ui_back); }

/* the light-line gradient (#8cd9ff .. #f2c2ff) is NES $31 $32 $33 $34 (light blue, periwinkle,
 * lilac, pink); there and back, one step per 16 frames: a 2 s breath, never on/off */
static const u8 ui_cur_tab[8] = { 0x31, 0x32, 0x33, 0x34, 0x34, 0x33, 0x32, 0x31 };

u8 ui_cursor_col(void) { return ui_cur_tab[(frame >> 4) & 7]; }

void __fastcall__ ui_cursor_pal(u16 adr)
{
    buf_put(adr, ui_cur_tab[(frame >> 4) & 7]);
}
