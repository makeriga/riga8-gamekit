/* riga8 engine API. Include this from every game; link riga8.s, sound.c, text.c. */
#ifndef RIGA8_H
#define RIGA8_H

typedef unsigned char u8;
typedef signed char s8;
typedef unsigned int u16;
typedef signed int s16;
typedef unsigned long u32;

/* zero-page state maintained by the runtime */
extern u16 frame;
extern u8 region;               /* REGION_NTSC / REGION_PAL / REGION_DENDY */
extern u8 fps;                  /* 60 on NTSC, 50 on PAL and Dendy */
extern u8 ppu_ctrl, ppu_mask, scroll_x, scroll_y, oam_pos, vram_len;
extern u8 pad[4], pad_new[4];
#pragma zpsym("frame")
#pragma zpsym("region")
#pragma zpsym("fps")
#pragma zpsym("ppu_ctrl")
#pragma zpsym("ppu_mask")
#pragma zpsym("scroll_x")
#pragma zpsym("scroll_y")
#pragma zpsym("oam_pos")
#pragma zpsym("vram_len")
#pragma zpsym("pad")
#pragma zpsym("pad_new")

#define REGION_NTSC  0
#define REGION_PAL   1
#define REGION_DENDY 2

/* buttons, as read by pad_poll */
#define BTN_A      0x80
#define BTN_B      0x40
#define BTN_SELECT 0x20
#define BTN_START  0x10
#define BTN_UP     0x08
#define BTN_DOWN   0x04
#define BTN_LEFT   0x02
#define BTN_RIGHT  0x01

/* PPU */
void ppu_wait_nmi(void);        /* waits for the next frame; pushes OAM + queued VRAM */
void ppu_off(void);
void ppu_on(void);
void __fastcall__ vram_adr(u16 adr);              /* rendering off only */
void __fastcall__ vram_put(u8 b);
void __fastcall__ vram_fill(u8 b, u16 len);
void __fastcall__ vram_write(const u8 *src, u8 len);
void __fastcall__ pal_all(const u8 *pal32);
void vram_read_flush(void);

/* queued writes, applied during the next NMI (rendering on). <= ~64 bytes per frame */
void __fastcall__ buf_put(u16 adr, u8 b);
void __fastcall__ buf_write(u16 adr, const u8 *src, u8 len);

#define NT_ADR(x, y) (0x2000 + ((u16)(y) << 5) + (x))
#define NT_ADR_B(x, y) (0x2400 + ((u16)(y) << 5) + (x))

/* sprites */
void oam_clear(void);
void oam_hide_rest(void);
void __fastcall__ oam_spr(u8 x, u8 y, u8 tile, u8 attr);
#define OAM_FLIP_H 0x40
#define OAM_FLIP_V 0x80
#define OAM_BEHIND 0x20

/* split screen: sprite 0 must overlap an opaque BG pixel above the split line */
void __fastcall__ split_x(u8 x);

/* input */
u8 pad_poll(void);              /* pads 1+2, DPCM-safe */
u8 pad_poll4(void);             /* Four Score; returns 0 and fills pads 1+2 when absent */

/* random (16-bit Galois LFSR, bit-exact model in qa/sims/riga8rng.py) */
u8 rand8(void);
u8 __fastcall__ rand_below(u8 n);  /* unbiased, n 1..128 */
void __fastcall__ set_seed(u16 s);
u8 bag_next7(void);             /* 7-bag shuffle */

/* text (font tiles = ASCII $20-$5F, Latvian capitals below) */
#define LV_A "\x60"
#define LV_E "\x61"
#define LV_I "\x62"
#define LV_U "\x63"
#define LV_S "\x64"
#define LV_Z "\x65"
#define LV_C "\x66"
#define LV_L "\x67"
#define LV_N "\x68"
#define LV_K "\x69"
#define LV_G "\x6A"
void __fastcall__ put_str(u16 adr, const char *s);    /* rendering off */
void __fastcall__ buf_str(u16 adr, const char *s);    /* queued */
void __fastcall__ buf_num(u16 adr, u16 n, u8 digits); /* queued, zero padded */
void __fastcall__ put_num(u16 adr, u16 n, u8 digits); /* rendering off */

/* 6-digit score, one digit per byte, clamps at 999999 */
void __fastcall__ score_add(u8 *score6, u16 points);
void __fastcall__ buf_score(u16 adr, const u8 *score6);
u8 __fastcall__ score_cmp(const u8 *a, const u8 *b);  /* 1 if a > b */

/* frames <-> time, region aware */
#define SECS(s) ((u16)(s) * fps)

/* sound */
void snd_init(void);
void snd_update(void);
void __fastcall__ music_play(const u8 *song);
void music_stop(void);
void __fastcall__ sfx_play(const u8 *sfx);
extern u16 music_row;           /* rows played since music_play, for rhythm sync */
extern u8 music_sub;            /* fractional row, 0-255 */
extern u8 snd_note[5];          /* current note of channels 0-3 and the sfx (0xFF = silent) */

/* one frame: update sound, wait for vblank */
void frame_end(void);

/* fundraiser cabinet: returns 1 when no input for SECS(30) (go back to attract).
 * Call once per frame; cheap (no multiply). */
u8 idle_timeout(void);

#ifdef RIGA8_MMC3
/* ---- MMC3 profile (PROFILE = mmc3 in the Makefile). Details: engine/README.md ---- */

/* PRG banking. $8000-$9FFF is the switchable window (banks 0-28, segments "BANK0".."BANK28");
 * $A000-$FFFF is the 24 KB home area (CODE/RODATA, the engine, nes.lib) and is always mapped.
 * Put a file in a bank with   #pragma code-name ("BANK3")  +  #pragma rodata-name ("BANK3")
 * and declare its entry points for other files between BANKED(3) ... BANKED_END:
 *     BANKED(3)
 *     void __fastcall__ level_load(u8 n);   // called like any function, args/returns work
 *     BANKED_END
 * tools/bankcheck.py (run by game.mk) fails the build if a bank number is wrong or home code
 * calls into a bank without the trampoline. */
extern u8 bank_cur;                     /* bank currently at $8000 */
#pragma zpsym("bank_cur")
void banked_tramp(void);                /* wrapped-call target; never call it directly */
#define RIGA8_PRAGMA_(x) _Pragma(#x)
#define BANKED(n) RIGA8_PRAGMA_(wrapped-call(push, banked_tramp, n))
#define BANKED_END RIGA8_PRAGMA_(wrapped-call(pop))
void __fastcall__ banked_call(u8 bank, void (*fn)(void));   /* via a function pointer */
void __fastcall__ bank_push(u8 bank);  /* HOME CODE ONLY: map a data bank, max 15 deep */
void bank_pop(void);                    /* ...and restore the previous one */
void __fastcall__ bank_copy(void *dst, u8 bank, const void *src, u16 len); /* from anywhere */

/* CHR banking, applied by the next NMI (frame_end/ppu_wait_nmi/ppu_on).
 * Units are 1 KB banks. BG: slot 0 = tiles $00-$7F, slot 1 = $80-$FF (2 KB, even numbers);
 * sprites: slot 0-3 = tiles $00-$3F, $40-$7F, $80-$BF, $C0-$FF (1 KB). An 8 KB art.py page p
 * holds banks p*8 .. p*8+7 in that order; chr_page(p) maps all six slots from page p. */
extern u8 chr_bank[6];
void __fastcall__ chr_page(u8 page);
#define chr_bg(slot, bank) (chr_bank[(slot)] = (bank))
#define chr_spr(slot, bank) (chr_bank[2 + (slot)] = (bank))
#define CHR_BG_LO(page) ((u8)((page) * 8))
#define CHR_BG_HI(page) ((u8)((page) * 8 + 2))
#define CHR_SPR(page, n) ((u8)((page) * 8 + 4 + (n)))

#define MIRROR_VERTICAL   0             /* horizontal scrolling (MIRRORING = 1, the default) */
#define MIRROR_HORIZONTAL 1             /* vertical scrolling */
void __fastcall__ set_mirroring(u8 m); /* immediate */

/* Scanline IRQ splits (replace sprite-0 split_x). The list is kept and re-armed every frame;
 * changes take effect at the next frame_end. From screen line `line` on, the screen shows
 * nametable pixel (x, y) of the 512x480 nametable space (x 256-511 / y 240-479 = the right /
 * lower nametable). Lines 1..IRQ_LAST_LINE, increasing, at least 8 apart; max IRQ_MAX. */
#define IRQ_MAX 4
#define IRQ_LAST_LINE 232
void irq_clear(void);
void __fastcall__ irq_split(u8 line, u16 x, u16 y);   /* ~150 cycles: rebuilding the list every frame is fine */
void __fastcall__ irq_split_chr(u8 bank); /* last added split also maps BG slot 1 (1 KB units) */
void __fastcall__ irq_split_scroll(u8 i, u16 x, u16 y); /* move split i (< spl_n) to (x, y), keeps line + CHR */
/* The pending list is API too (asm or hot C may patch it in place; read by the NMI after the
 * next frame_end, like irq_split). Split i < spl_n, for nametable pixel (x, y):
 *   spl_x[i] = x & 255;  spl_y[i] = y < 240 ? y : y - 240;
 *   spl_nt[i] = (x >= 256 ? 4 : 0) | (y >= 240 ? 8 : 0);
 *   spl_lo[i] = ((spl_y[i] & 0xF8) << 2) | (spl_x[i] >> 3);   (all u8)
 *   spl_chr[i] = BG slot 1 bank in 1 KB units, or 0xFF = keep.
 * Lines (spl_n, spl_line, spl_delta) only through irq_clear/irq_split. */
extern u8 spl_n, spl_x[], spl_y[], spl_nt[], spl_lo[], spl_chr[];
extern u8 irq_fired;                    /* splits that fired during the last frame (QA) */
#pragma zpsym("irq_fired")

/* battery WRAM: game BSS is at $6000; variables placed with  #pragma bss-name ("SAVE")
 * ($7F40-$7FFF, 192 bytes) survive reset and power-off. Guard them with a checksum: */
u16 __fastcall__ save_sum(const void *p, u8 len);

void __fastcall__ music_play_banked(u8 bank, const u8 *song); /* song data in a PRG bank */

/* Boot splash: the gold RĪGA-8 wordmark, speedlines and the light-line lamps over dark water,
 * silent, ~2 s, any button skips; not shown at all when the console already played its ident
 * (riga8_console(), below).
 * Call riga8_boot() once, first thing in main() (power-on and reset alike). It returns with
 * the screen off, palettes black, nametables $2000-$2FFF zeroed, OAM buffer hidden, CHR page
 * 0, scroll 0, splits cleared, APU channels silent; PPUCTRL restored. Code + data in PRG bank
 * 28 (none in HOME), tiles in the last 4 KB of CHR ROM (keep them empty: the build checks).
 * Linked only when called. Details: engine/README.md "Boot splash".
 * (A plain prototype + banked_call, not BANKED(): a wrapped-call pragma in this header
 * would renumber cc65's labels in every file and change every game's bytes.) */
#define RIGA8_BOOT_BANK 28
void riga8_boot_splash(void);           /* in bank 28: call it through riga8_boot() */
#define riga8_boot() banked_call(RIGA8_BOOT_BANK, riga8_boot_splash)
#else
#define riga8_boot() ((void)0)          /* NROM profile: no splash (no room for its CHR) */
#endif

/* Console info: the RĪGA-8 console answers CPU reads of $5FF8-$5FFF (docs/CONSOLE.md). Call
 * riga8_console() once at boot (the boot splash does; it reads $5FF8-$5FFF only the first time).
 * It is an expression: 1 on the console (signature "RIGA8" found), 0 on an emulator, flash cart or the web
 * player. Then:  console_lang  0 Latvian, 1 English (the console's language switch);
 * console_flags  CONSOLE_IDENT_PLAYED (the console played its ident at power-on: skip your
 * splash and go to the title), CONSOLE_TWO_PADS; console_version  1. Without the signature:
 * Latvian, no flags (splash on). Linked only when called (build/console.lib). */
#define CONSOLE_IDENT_PLAYED 1
#define CONSOLE_TWO_PADS     2
extern u8 console_on, console_version, console_lang, console_flags;
void riga8_console_read(void);          /* MMC3: in bank 28 (RIGA8_BOOT_BANK) */
#ifdef RIGA8_MMC3
#define riga8_console() (banked_call(RIGA8_BOOT_BANK, riga8_console_read), console_on)
#else
#define riga8_console() (riga8_console_read(), console_on)
#endif

/* Console UI conventions (engine/README.md): the shared menu sounds, the light-line cursor
 * colour and the console language default. All in engine/console_ui.c -> build/console_ui.lib, linked only
 * when called. Both profiles. */
void ui_snd_move(void);                 /* cursor step (UP / DOWN / LEFT / RIGHT in a menu) */
void ui_snd_open(void);                 /* A / START: open, confirm, play */
void ui_snd_back(void);                 /* B: back */
u8 ui_cursor_col(void);                 /* NES $31..$34, a slow 2 s breath along the light-line gradient */
void __fastcall__ ui_cursor_pal(u16 adr); /* buf_put(adr, ui_cursor_col()): e.g. ui_cursor_pal(0x3F11) */
/* the language a game should start in: the console's switch on the console, else the game's own
 * (saved) choice `own`. Evaluate once at boot. */
#define ui_lang(own) (riga8_console() ? console_lang : (own))

#endif
