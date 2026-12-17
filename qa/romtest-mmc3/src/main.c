/* riga8 MMC3 profile self-test and example (home code: $A000-$FFFF, always mapped).
 *
 * Results in internal RAM (labels _t_*), read by qa/romtest-mmc3/check.py:
 *   t_ready = 0xA5 when all tests ran; t_res[i] = 1 pass / 2 fail (see names[] below);
 *   t_code[i] = detail on failure; t_boots = boot count kept in battery WRAM (2 after a reset);
 *   t_hs = 1 if the high-score table came back from WRAM with the marker written last boot.
 * Screen: results + two IRQ splits: lines 96-143 show the right nametable (solid white),
 * from line 144 the left nametable again with BG slot 1 switched to CHR page 1 (green block).
 */
#include "riga8.h"
#include "hiscore.h"
#include "tiles.h"
#include "music.h"
#include "banks.h"

enum { T_CALL, T_NEST, T_DATA, T_CHR, T_WRAM, T_IRQ, T_MUSIC, T_COUNT };
static const char *const names[T_COUNT] = {
    "BANKED CALL", "NESTED CALLS", "BANKED DATA", "CHR BANKS", "WRAM", "IRQ SPLIT", "BANKED MUSIC"
};

#pragma bss-name (push, "LOWRAM")
u8 t_ready, t_pass, t_fail, t_boots, t_hs;
u8 t_res[T_COUNT], t_code[T_COUNT];
u8 t_chr[18];                           /* CHR bytes read back, 3 configs x 6 slots */
#pragma bss-name (pop)

/* battery WRAM: survives reset / power-off; checksum decides whether it is valid */
#pragma bss-name (push, "SAVE")
u8 sv_boots;
u16 sv_sum;
#pragma bss-name (pop)

u8 d_init = 0x5A;                       /* DATA: copied to WRAM at boot */
u8 b_zero;                              /* BSS in WRAM: zeroed at boot */

static const u8 palette[32] = {
    0x0F, 0x16, 0x1A, 0x30, 0x0F, 0x16, 0x1A, 0x30, 0x0F, 0x16, 0x1A, 0x30, 0x0F, 0x16, 0x1A, 0x30,
    0x0F, 0x16, 0x1A, 0x30, 0x0F, 0x16, 0x1A, 0x30, 0x0F, 0x16, 0x1A, 0x30, 0x0F, 0x16, 0x1A, 0x30,
};

static void result(u8 t, u8 code)
{
    t_code[t] = code;
    t_res[t] = code ? 2 : 1;
}

static u8 i, j, k, v;

/* CHR read-back: the first byte of each slot's SIG tile is page << 4 | slot */
static const u16 sig_adr[6] = { 0x07F0, 0x0810, 0x11F0, 0x17F0, 0x1810, 0x1C10 };

static u8 check_chr(u8 cfg, const u8 *pages)
{
    static u8 bad;
    ppu_wait_nmi();                     /* the NMI writes chr_bank[] to the mapper */
    bad = 0;
    for (j = 0; j < 6; ++j) {
        vram_adr(sig_adr[j]);
        v = *(volatile u8 *)0x2007;     /* dummy read */
        v = *(volatile u8 *)0x2007;
        t_chr[cfg * 6 + j] = v;
        if (v != ((pages[j] << 4) | j)) bad = 1;
    }
    return bad;
}
static const u8 cfg_page0[6] = { 0, 0, 0, 0, 0, 0 };
static const u8 cfg_page2[6] = { 2, 2, 2, 2, 2, 2 };
static const u8 cfg_mixed[6] = { 1, 3, 2, 3, 1, 0 };

static void test_chr(void)
{
    k = 0;
    chr_page(0);
    if (check_chr(0, cfg_page0)) k |= 1;
    chr_page(CHR_PAGE_P2);
    if (check_chr(1, cfg_page2)) k |= 2;
    chr_bg(0, CHR_BG_LO(1));
    chr_bg(1, CHR_BG_HI(3));
    chr_spr(0, CHR_SPR(2, 0));
    chr_spr(1, CHR_SPR(3, 1));
    chr_spr(2, CHR_SPR(1, 2));
    chr_spr(3, CHR_SPR(0, 3));
    if (check_chr(2, cfg_mixed)) k |= 4;
    chr_page(0);
    result(T_CHR, k);
}

static void test_wram(void)
{
    k = 0;
    if (d_init != 0x5A) k |= 1;
    if (b_zero) k |= 2;
    d_init = 0;
    b_zero = 0x77;                      /* a reset must re-initialise both */
    if (save_sum(&sv_boots, 1) == sv_sum) ++sv_boots;
    else sv_boots = 1;
    sv_sum = save_sum(&sv_boots, 1);
    t_boots = sv_boots;
    if (save_sum(&sv_boots, 1) != sv_sum) k |= 4;
    hs_init("TST");
    if (hs_loaded) {
        t_hs = hs_table[0].name[0] == 'M' && hs_table[0].score[0] == 7 ? 1 : 2;
    } else {
        hs_table[0].name[0] = 'M';      /* marker for the next boot */
        hs_table[0].score[0] = 7;
        hs_save();
    }
    result(T_WRAM, k);
}

static void test_data(void)
{
    static u8 buf[4];
    k = 0;
    bank_push(5);
    if (b5_table[3] != '5') k |= 1;
    bank_push(6);
    if (b6_table[3] != '6' || bank_cur != 6) k |= 2;
    bank_pop();
    if (b5_table[0] != 'B' || bank_cur != 5) k |= 4;
    bank_pop();
    bank_copy(buf, 6, b6_table, 4);
    if (buf[2] != 'K' || buf[3] != '6') k |= 8;
    if ((u16)b5_table < 0x8000 || (u16)b5_table >= 0xA000) k |= 16;
    result(T_DATA, k);
}

static void draw_screen(void)
{
    vram_adr(0x2000);
    vram_fill(0, 0x400);
    vram_adr(0x2400);
    vram_fill(0x01, 0x3C0);             /* right nametable: solid colour 3 */
    vram_fill(0, 0x40);
    put_str(NT_ADR(2, 1), "RIGA8 MMC3 TEST");
    for (i = 0; i < T_COUNT; ++i) {
        put_str(NT_ADR(4, 4 + i), names[i]);
        put_str(NT_ADR(20, 4 + i), t_res[i] == 1 ? "OK" : "FAIL");
    }
    put_str(NT_ADR(2, 18), "BOOTS");
    put_num(NT_ADR(10, 18), t_boots, 3);
    vram_adr(NT_ADR(2, 2));
    for (i = 0; i < 28; ++i) vram_put(T_BLOCK);   /* page 0 block: colour 1 */
    vram_adr(NT_ADR(2, 22));
    for (i = 0; i < 28; ++i) vram_put(T_BLOCK);   /* below split 2: page 1 block, colour 2 */
}

void main(void)
{
    riga8_boot();                       /* the console's boot splash, once at power-on */
    snd_init();
    test_wram();
    test_chr();
    test_data();

    /* banked call with arguments and a 16-bit return; we come back to our own bank */
    k = bank_cur;
    v = 0;
    if (b1_mix(0x12, 0x3456) != 0x4468) v = 1;
    if (bank_cur != k) v |= 2;
    result(T_CALL, v);
    v = b1_nest();
    if (v == 0x22 && bank_cur == k) v = 0;
    result(T_NEST, v);

    pal_all(palette);
    draw_screen();
    irq_split(96, 256, 96);             /* right nametable from line 96 */
    irq_split(144, 0, 144);             /* back to the left one... */
    irq_split_chr(CHR_BG_HI(CHR_PAGE_P1)); /* ...with tiles $80-$FF from page 1 */
    ppu_on();

    music_play_banked(MUSIC_BANK, song_test);
    k = 0;
    j = 0;
    for (i = 0; i < 30; ++i) {          /* home frame loop */
        frame_end();
        if (irq_fired != 2) ++j;
        if (snd_note[0] != 0xFF) k = 1;
    }
    b3_frames(30);                      /* banked frame loop, music still from bank 2 */
    v = bank_cur == 0 ? 0 : 4;          /* home code runs with bank 0 mapped since boot */
    if (!k) v |= 1;
    if (music_row < 8) v |= 2;
    result(T_MUSIC, v);
    if (j < 2) j = 0;                   /* the first frame may not have splits yet */
    result(T_IRQ, j);
    sfx_play(sfx_blip);

    for (i = 0; i < T_COUNT; ++i) {
        if (t_res[i] == 1) ++t_pass;
        else ++t_fail;
    }
    t_ready = 0xA5;
    ppu_off();
    draw_screen();
    ppu_on();
    for (;;) frame_end();
}
