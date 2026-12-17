#pragma code-name ("BANK3")
#pragma rodata-name ("BANK3")
#include "banks.h"

u8 __fastcall__ b3_mid(u16 v)
{
    static u8 r;
    if (bank_cur != 3 || v != 0x1234) return 0x91;
    r = b1_leaf();                      /* back into bank 1 from bank 3 */
    if (bank_cur != 3) return 0x92;
    banked_call(5, b5_target);          /* function pointer form */
    if (bank_cur != 3 || b5_hit != 5) return 0x93;
    return r;
}

void __fastcall__ b3_frames(u8 n)
{
    while (n) {
        frame_end();                    /* sound driver maps the music bank and back */
        if (bank_cur != 3) return;
        --n;
    }
}
