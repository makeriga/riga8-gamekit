/* riga8 MMC3 profile helpers in C (linked only when PROFILE = mmc3; asm side in mmc3.s) */
#include <string.h>
#include "riga8.h"

/* irq_clear / irq_split / irq_split_chr / irq_split_scroll are in mmc3.s */

void __fastcall__ bank_copy(void *dst, u8 bank, const void *src, u16 len)
{
    bank_push(bank);
    memcpy(dst, src, len);
    bank_pop();
}

/* Fletcher-style 16-bit sum; seeded so that all-zero or all-$FF WRAM does not validate */
u16 __fastcall__ save_sum(const void *p, u8 len)
{
    static const u8 *q;
    static u8 a, b;
    q = (const u8 *)p;
    a = 0x5A;
    b = 0xA5;
    while (len) {
        a += *q;
        ++q;
        b += a;
        --len;
    }
    return a | ((u16)b << 8);
}
