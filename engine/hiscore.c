#include "hiscore.h"

#ifdef RIGA8_MMC3
/* battery-backed WRAM ($7F00, segment HISCORE): survives power-off, never cleared at boot */
#pragma bss-name (push, "HISCORE")
hs_entry hs_table[HS_COUNT];
static u8 hs_magic[2];
static u16 hs_check;
#pragma bss-name (pop)
u8 hs_loaded;

void hs_save(void)
{
    hs_magic[0] = 'R';
    hs_magic[1] = '8';
    hs_check = save_sum(hs_table, sizeof(hs_table));
}
#else
hs_entry hs_table[HS_COUNT];
#endif

void (*hs_frame)(void);

/* A-Z, Latvian capitals, dot */
static const u8 alphabet[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ" LV_A LV_C LV_E LV_G LV_I LV_K LV_L LV_N LV_S LV_U LV_Z ".";
#define ALPHA_N (sizeof(alphabet) - 1)

/* three-letter initials we never show at a family fundraiser */
static const u8 blocked[][3] = {
    "ASS", "FUK", "FUC", "FCK", "SEX", "DIK", "KKK", "NIG", "CUM", "TIT",
    "PIZ", "PIS", "DIR", "XUJ", "HUJ", "SUK", "FAG", "GAY", "NAZ", "SS.",
};

static u8 is_blocked(const u8 *n)
{
    u8 i;
    for (i = 0; i < sizeof(blocked) / 3; ++i)
        if (n[0] == blocked[i][0] && n[1] == blocked[i][1] && n[2] == blocked[i][2]) return 1;
    return 0;
}

void __fastcall__ hs_init(const char *default_name)
{
    u8 i, j;
#ifdef RIGA8_MMC3
    hs_loaded = 0;
    if (hs_magic[0] == 'R' && hs_magic[1] == '8') {
        if (hs_check == save_sum(hs_table, sizeof(hs_table))) {
            hs_loaded = 1;
            return;
        }
    }
#endif
    for (i = 0; i < HS_COUNT; ++i) {
        for (j = 0; j < 3; ++j) hs_table[i].name[j] = default_name[j];
        for (j = 0; j < 6; ++j) hs_table[i].score[j] = 0;
        hs_table[i].score[2] = 5 - i;       /* 5000, 4000, ... */
    }
#ifdef RIGA8_MMC3
    hs_save();
#endif
}

u8 __fastcall__ hs_qualifies(const u8 *score6)
{
    return score_cmp(score6, hs_table[HS_COUNT - 1].score);
}

void __fastcall__ hs_draw(u16 adr)
{
    u8 i, j;
    for (i = 0; i < HS_COUNT; ++i) {
        vram_adr(adr);
        vram_put('1' + i);
        vram_put('.');
        vram_put(' ');
        vram_write(hs_table[i].name, 3);
        vram_put(' ');
        for (j = 0; j < 6; ++j) vram_put('0' + hs_table[i].score[j]);
        adr += 64;
    }
}

u8 __fastcall__ hs_enter(u16 adr, const u8 *score6, u8 padn)
{
    static u8 idx[3], pos, slot, i, j, blink;
    static u8 name[3];
    idx[0] = idx[1] = idx[2] = 0;
    pos = 0;
    blink = 0;
    buf_str(adr, "V" LV_A "RDS:    ");
    for (;;) {
        pad_poll();
        if (idle_timeout()) break;
        if (pad_new[padn] & BTN_UP) idx[pos] = idx[pos] + 1 == ALPHA_N ? 0 : idx[pos] + 1;
        if (pad_new[padn] & BTN_DOWN) idx[pos] = idx[pos] ? idx[pos] - 1 : ALPHA_N - 1;
        if ((pad_new[padn] & (BTN_A | BTN_RIGHT)) && pos < 3) ++pos;
        if ((pad_new[padn] & (BTN_B | BTN_LEFT)) && pos) --pos;
        if (pad_new[padn] & BTN_START) pos = 3;
        if (pos == 3) break;
        ++blink;
        for (i = 0; i < 3; ++i) name[i] = alphabet[idx[i]];
        if (blink & 16) name[pos] = '_';
        buf_write(adr + 7, name, 3);
        if (hs_frame) hs_frame();
        else frame_end();
    }
    for (i = 0; i < 3; ++i) name[i] = alphabet[idx[i]];
    if (is_blocked(name)) { name[0] = 'L'; name[1] = 'V'; name[2] = '!'; }
    for (slot = 0; slot < HS_COUNT; ++slot)
        if (score_cmp(score6, hs_table[slot].score)) break;
    if (slot < HS_COUNT) {
        for (i = HS_COUNT - 1; i > slot; --i) hs_table[i] = hs_table[i - 1];
        for (j = 0; j < 3; ++j) hs_table[slot].name[j] = name[j];
        for (j = 0; j < 6; ++j) hs_table[slot].score[j] = score6[j];
    }
#ifdef RIGA8_MMC3
    hs_save();
#endif
    return slot;
}
