/* PRG bank 1: code and its read-only data/strings (the pragmas cover the whole file) */
#pragma code-name ("BANK1")
#pragma rodata-name ("BANK1")
#include "banks.h"

static const u8 leaf_val[2] = { 0x11, 0x22 };   /* lives in bank 1 too */

u16 __fastcall__ b1_mix(u8 a, u16 b)
{
    return a + b + ((u16)bank_cur << 12);
}

u8 b1_leaf(void)
{
    return bank_cur == 1 ? leaf_val[1] : 0;
}

u8 b1_nest(void)
{
    static u8 r;
    if (bank_cur != 1) return 0x81;
    r = b3_mid(0x1234);                 /* -> bank 3 -> bank 1 (b1_leaf) -> bank 5 */
    if (bank_cur != 1) return 0x82;     /* trampoline mapped us back */
    if (leaf_val[0] != 0x11) return 0x83;
    return r;
}
