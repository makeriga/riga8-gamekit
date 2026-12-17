/* entry points of the banked files. Calls go through the engine trampoline, which maps
 * the bank, calls, and maps the caller's bank back (nesting works, args/returns work). */
#include "riga8.h"

BANKED(1)
u16 __fastcall__ b1_mix(u8 a, u16 b);   /* a + b + (bank_cur << 12) */
u8 b1_nest(void);                       /* bank 1 -> bank 3 -> bank 1 -> pointer call to bank 5 */
u8 b1_leaf(void);
BANKED_END

BANKED(3)
u8 __fastcall__ b3_mid(u16 v);
void __fastcall__ b3_frames(u8 n);      /* a frame loop running in a bank */
BANKED_END

void b5_target(void);                   /* in bank 5, reached with banked_call(5, b5_target) */
extern u8 b5_hit;
extern const u8 b5_table[4];            /* "BNK5" in bank 5 */
extern const u8 b6_table[4];            /* "BNK6" in bank 6 */
