#include "riga8.h"

static u8 tbuf[8];

void __fastcall__ put_str(u16 adr, const char *s)
{
    vram_adr(adr);
    while (*s) vram_put(*s++);
}

void __fastcall__ buf_str(u16 adr, const char *s)
{
    u8 n = 0;
    while (s[n]) ++n;
    if (n) buf_write(adr, (const u8 *)s, n);   /* buf_write with 0 would queue 256 bytes */
}

static void fmt_num(u16 n, u8 digits)
{
    u8 i = digits;
    while (i) {
        --i;
        tbuf[i] = '0' + (n % 10);
        n /= 10;
    }
}

void __fastcall__ buf_num(u16 adr, u16 n, u8 digits)
{
    fmt_num(n, digits);
    buf_write(adr, tbuf, digits);
}

void __fastcall__ put_num(u16 adr, u16 n, u8 digits)
{
    fmt_num(n, digits);
    vram_adr(adr);
    vram_write(tbuf, digits);
}

static const u16 pow10[5] = { 10000, 1000, 100, 10, 1 };

#pragma bss-name (push, "ZEROPAGE")
static u8 sa_i, sa_j, sa_d;
#pragma bss-name (pop)

/* digits by repeated subtraction, each rippled straight into the score:
 * no 16-bit division (that cost ~9000 cycles) and no scratch RAM */
void __fastcall__ score_add(u8 *score6, u16 points)
{
    for (sa_i = 0; sa_i < 5; ++sa_i) {
        sa_d = 0;
        while (points >= pow10[sa_i]) { points -= pow10[sa_i]; ++sa_d; }
        sa_j = sa_i + 1;
        score6[sa_j] += sa_d;
        while (score6[sa_j] >= 10) {
            score6[sa_j] -= 10;
            if (!sa_j) {
                for (sa_i = 0; sa_i < 6; ++sa_i) score6[sa_i] = 9;
                return;
            }
            --sa_j;
            ++score6[sa_j];
        }
    }
}

void __fastcall__ buf_score(u16 adr, const u8 *score6)
{
    u8 i;
    for (i = 0; i < 6; ++i) tbuf[i] = '0' + score6[i];
    buf_write(adr, tbuf, 6);
}

u8 __fastcall__ score_cmp(const u8 *a, const u8 *b)
{
    u8 i;
    for (i = 0; i < 6; ++i) {
        if (a[i] != b[i]) return a[i] > b[i];
    }
    return 0;
}

/* idle time in whole seconds + frames: no 16-bit multiply per call (SECS() multiplies) */
static u8 idle_sub, idle_secs;

u8 idle_timeout(void)
{
    if (pad[0] | pad[1] | pad[2] | pad[3]) {
        idle_sub = 0;
        idle_secs = 0;
        return 0;
    }
    if (++idle_sub >= fps) {
        idle_sub = 0;
        if (idle_secs != 255) ++idle_secs;
    }
    return idle_secs >= 30;
}

void frame_end(void)
{
    snd_update();
    ppu_wait_nmi();
}
