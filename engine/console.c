/* riga8 console info: the console answers CPU reads of $5FF8-$5FFF (docs/CONSOLE.md):
 * "RIGA8", version, language, flags. Read once; see riga8_console() in riga8.h (MMC3: in bank 28). Built into
 * build/console.lib by game.mk, so a game that never calls it links none of it. */
#include "riga8.h"
#ifdef RIGA8_MMC3
#pragma code-name ("BANK28")        /* beside the boot splash: no room is taken in HOME */
#pragma rodata-name ("BANK28")
#endif

u8 console_on, console_version, console_lang, console_flags;
static u8 checked, i;
static const u8 sig[5] = { 'R', 'I', 'G', 'A', '8' };

void riga8_console_read(void)
{
    if (!checked) {
        checked = 1;
        console_on = 1;
        for (i = 0; i < 5; ++i)
            if (*(volatile u8 *)(0x5FF8 + i) != sig[i]) console_on = 0;
        if (console_on) {
            console_version = *(volatile u8 *)0x5FFD;
            console_lang = *(volatile u8 *)0x5FFE ? 1 : 0;
            console_flags = *(volatile u8 *)0x5FFF;
        }
    }
}
