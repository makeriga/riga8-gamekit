#pragma code-name ("BANK5")
#pragma rodata-name ("BANK5")
#include "banks.h"

const u8 b5_table[4] = { 'B', 'N', 'K', '5' };
u8 b5_hit;                              /* BSS is in WRAM, not banked */

void b5_target(void)
{
    b5_hit = bank_cur;
}
