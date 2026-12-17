/* riga8 boot splash (MMC3 profile): the gold RĪGA-8 wordmark and IZKLAIDES SISTĒMA, speedlines
 * and the eight light-line lamps over dark water, snow; silent, ~2 s. Skipped when the console
 * says it already played its ident (riga8_console()). API in riga8.h, details in
 * engine/README.md "Boot splash".
 *
 * Code and data live in PRG bank RIGA8_BOOT_BANK; the tiles (engine/boot_kit/boot.chr) are
 * patched into the last 4 KB of CHR ROM by engine/boot/bootchr.py after the link. game.mk
 * builds this file into build/boot.lib, so a game that never calls riga8_boot() links none
 * of it (its ROM is unchanged).
 *
 * Runs its own frame loop with ppu_wait_nmi() (not frame_end) and keeps the APU silent. Time runs on an NTSC-frame clock `nf`
 * that advances 6/5 per frame on 50 Hz consoles, so PAL / Dendy see the same 2 s.
 */
#pragma code-name ("BANK28")
#pragma rodata-name ("BANK28")
#include "riga8.h"
#include "boot_kit.h"

#ifndef RIGA8_CHR_KB
#error "build through engine/game.mk (needs -D RIGA8_CHR_KB)"
#endif
#define BOOT_CHR ((u8)(RIGA8_CHR_KB - BOOT_CHR_BYTES / 1024))  /* first 1 KB bank of boot.chr */

#define POKE(a, v) (*(volatile u8 *)(a) = (v))

static u8 nf, acc, level, pal_key, skip, skip_t, done, rv, jn, tri_on, saved_ctrl;
static u8 k, v, x, y, t;
static u16 p, adr;
static const u8 *src;
static const u16 *per;
static u8 ch_vol[4], ch_dec[4], ch_dc[4], ch_duty[4];
static u16 snow_y[BOOT_SNOW];   /* 12.4 fixed point */
static u8 pal_buf[32];

/* start jingle event jn */
static void note_on(void)
{
    k = boot_j_ch[jn];
    ch_vol[k] = boot_j_vol[jn];
    v = boot_j_dec[jn];
    ch_dec[k] = v;
    ch_dc[k] = v;
    ch_duty[k] = boot_j_duty[jn];
    p = per[jn];
    if (k == 0) {
        POKE(0x4002, (u8)p);
        POKE(0x4003, (u8)(p >> 8));
    } else if (k == 1) {
        POKE(0x4006, (u8)p);
        POKE(0x4007, (u8)(p >> 8));
    } else if (k == 2) {
        tri_on = 1;
        POKE(0x4008, 0xFF);
        POKE(0x400A, (u8)p);
        POKE(0x400B, (u8)(p >> 8));
    } else {
        POKE(0x400E, BOOT_NOISE_PERIOD);
        POKE(0x400F, 0);
    }
}

static void tri_off(void)
{
    tri_on = 0;
    POKE(0x4008, 0x80);
}

/* volumes (scaled by the screen brightness, so the chime fades with the picture) */
static void apu_frame(void)
{
    t = level << 4;
    POKE(0x4000, ch_duty[0] | 0x30 | boot_vol[t + ch_vol[0]]);
    POKE(0x4004, ch_duty[1] | 0x30 | boot_vol[t + ch_vol[1]]);
    POKE(0x400C, 0x30 | boot_vol[t + ch_vol[3]]);
    if (tri_on && level < 2) tri_off();
}

static void silence(void)
{
    POKE(0x4000, 0x30);
    POKE(0x4004, 0x30);
    POKE(0x400C, 0x30);
    POKE(0x4008, 0x80);
    POKE(0x4001, 0x08);
    POKE(0x4005, 0x08);
}

/* queue the tiles of reveal `rv`: one row segment of boot_nam (rendering on) */
static void reveal(void)
{
    adr = NT_ADR(0, boot_rv_row[rv]) + boot_rv_col[rv];
    buf_write(adr, boot_nam + (adr - 0x2000), boot_rv_n[rv]);
}

/* one step of the NTSC-frame clock */
static void tick(void)
{
    while (jn < BOOT_JINGLE && boot_j_t[jn] == nf) {
        note_on();
        ++jn;
    }
    for (k = 0; k < 4; ++k) {
        if (ch_dec[k] && ch_vol[k]) {
            v = ch_dc[k] - 1;
            if (!v) {
                --ch_vol[k];
                v = ch_dec[k];
            }
            ch_dc[k] = v;
        }
    }
    if (nf == BOOT_T_TRI_OFF && tri_on) tri_off();
    while (rv < BOOT_REVEALS && boot_rv_t[rv] == nf) {
        reveal();
        ++rv;
    }
    for (k = 0; k < BOOT_SNOW; ++k) {
        snow_y[k] += boot_snow_speed[k];
        if (snow_y[k] >= (224u << 4)) snow_y[k] -= (216u << 4);   /* wrap to the top, row 8 */
    }
    if (skip) {                         /* a button: quick fade from wherever we are */
        if (++skip_t >= BOOT_SKIP_FADE) {
            skip_t = 0;
            if (level) --level;
            if (!level) done = 1;
        }
    } else if (nf < BOOT_T_FADEOUT) {
        v = nf / BOOT_FADE_STEP;
        level = v > 4 ? 4 : v;
    } else {
        v = (u8)(nf - BOOT_T_FADEOUT) / BOOT_FADE_STEP + 1;
        level = v >= 4 ? 0 : 4 - v;
    }
    if (nf >= BOOT_T_END) done = 1;
    ++nf;
}

static void draw(void)
{
    /* palette: brightness level, water shimmer (the two ripple colours swap) */
    t = (nf / BOOT_SHIMMER) & 1;
    v = level | (t << 3);
    if (v != pal_key) {
        pal_key = v;
        src = (t ? boot_pal_b : boot_pal) + (level << 5);
        for (k = 0; k < 32; ++k) pal_buf[k] = src[k];
        buf_write(0x3F00, pal_buf, 32);
    }
    oam_clear();
    /* the star: big glint when the wordmark lands, then a little twinkle now and then */
    if (nf >= BOOT_T_STAR) {
        t = nf - BOOT_T_STAR;
        if (t < BOOT_GLINT_T) {
            oam_spr(BOOT_STAR_X - 4, BOOT_STAR_Y - 5, BOOT_SPR_GLINT0, 1);
            oam_spr(BOOT_STAR_X + 4, BOOT_STAR_Y - 5, BOOT_SPR_GLINT1, 1);
            oam_spr(BOOT_STAR_X - 4, BOOT_STAR_Y + 3, BOOT_SPR_GLINT2, 1);
            oam_spr(BOOT_STAR_X + 4, BOOT_STAR_Y + 3, BOOT_SPR_GLINT3, 1);
        } else {
            v = ((u8)(t & BOOT_TWINKLE) < 3) ? BOOT_SPR_STAR_S : BOOT_SPR_STAR;
            oam_spr(BOOT_STAR_X, BOOT_STAR_Y - 1, v, 1);
        }
    }
    if (!(nf & BOOT_BLINK)) {
        for (k = 0; k < BOOT_LIGHTS; ++k) oam_spr(boot_light_x[k], boot_light_y[k] - 1, BOOT_SPR_LIGHT, 2);
    }
    for (k = 0; k < BOOT_SNOW; ++k) {
        t = ((nf + boot_snow_phase[k]) >> 3) & 15;
        x = boot_snow_x[k] + boot_drift[t];
        y = (u8)(snow_y[k] >> 4) - 1;
        oam_spr(x, y, boot_snow_tile[k], 0);
    }
}

void riga8_boot_splash(void)
{
    riga8_console_read();
    if (console_on && (console_flags & CONSOLE_IDENT_PLAYED)) return;   /* the console just showed its ident */
    saved_ctrl = ppu_ctrl;
    ppu_off();
    vram_read_flush();
    irq_clear();
    oam_clear();
    ppu_ctrl = 0x88;                    /* NMI, BG $0000, 8x8 sprites $1000, nametable $2000 */
    scroll_x = 0;
    scroll_y = 0;
    chr_bg(0, BOOT_CHR);                /* boot tiles 0-127 */
    chr_bg(1, BOOT_CHR + 2);            /* 128-255 */
    for (k = 0; k < 4; ++k) chr_spr(k, BOOT_CHR + k);   /* sprite tile n = boot tile n */
    per = region == REGION_PAL ? boot_j_pal : region == REGION_DENDY ? boot_j_dendy : boot_j_ntsc;
    POKE(0x4015, 0x0F);
    silence();
    for (k = 0; k < 4; ++k) {
        ch_vol[k] = 0;
        ch_dec[k] = 0;
        ch_duty[k] = 0;
    }
    for (k = 0; k < BOOT_SNOW; ++k) snow_y[k] = (u16)boot_snow_y[k] << 4;

    pal_all(boot_pal);                  /* level 0: all black */
    vram_adr(0x2000);
    for (p = 0; p < 960; ++p) vram_put(boot_nam[p]);   /* the screen, then what appears later hidden */
    vram_write(boot_nam + 960, 64);
    for (rv = 0; rv < BOOT_REVEALS; ++rv) {
        vram_adr(NT_ADR(0, boot_rv_row[rv]) + boot_rv_col[rv]);
        vram_fill(0, boot_rv_n[rv]);
    }
    nf = 0;
    acc = 0;
    level = 0;
    pal_key = 0;
    skip = 0;
    done = 0;
    rv = 0;
    jn = 0;
    tri_on = 0;
    draw();
    ppu_on();

    while (!done) {
        pad_poll();
        if (!skip && (pad_new[0] | pad_new[1])) {
            skip = 1;
            skip_t = 0;
        }
        acc += fps == 60 ? 5 : 6;       /* NTSC frames: 1 per frame at 60 Hz, 1.2 at 50 Hz */
        while (acc >= 5) {
            acc -= 5;
            tick();
        }
        if (done) break;
        draw();
        apu_frame();
        ppu_wait_nmi();
    }

    /* leave the machine as reset did: screen off, black palette, empty nametables,
     * sprites hidden, CHR page 0, scroll 0, APU silent */
    silence();
    ppu_off();
    vram_read_flush();
    pal_all(boot_pal);
    vram_adr(0x2000);
    vram_fill(0, 0x1000);
    oam_clear();
    chr_page(0);
    scroll_x = 0;
    scroll_y = 0;
    ppu_ctrl = saved_ctrl;
    pad_new[0] = 0;
    pad_new[1] = 0;
    ppu_wait_nmi();                     /* the NMI maps CHR page 0 again */
}
