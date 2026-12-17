/* riga8 template game: boot splash -> title -> 30 s "catch the falling stars" -> game over.
 *
 * Small on purpose: it shows the pieces every riga8 game has (boot splash, title with the
 * MAKE RIGA credit, a v2 song and sfx, fps-based timing for NTSC/PAL/Dendy, the idle timeout
 * back to the title, QA-readable globals) and nothing else. Replace the game, keep the shape.
 * cc65 2.19 traps to avoid: engine/README.md, "Rules learned the hard way".
 */
#include "riga8.h"
#include "tiles.h"
#include "music.h"

#define ST_TITLE 0
#define ST_PLAY  1
#define ST_OVER  2

#define KID_Y    191            /* sprite y of the kid's top row (feet on the ground row 26) */
#define GROUND_Y 208            /* the ground row in pixels */
#define GAME_SECS 30

/* QA globals: non-static, so qa/bot.py finds them in build/labels.txt as _state, _kid_x ... */
u8 state;
u8 kid_x;
u8 star_x, star_y;
u8 caught, missed;
u8 secs_left;

static u16 star_y16;            /* 8.8 fixed point */
static u16 star_step;           /* per frame: the same speed in pixels per second on 50 and 60 Hz */
static u8 tick, wait;

/* BG palettes 0-3, then sprite palettes 0-3. InfoNES (the console) is more saturated than
   most emulators: check colours on its screenshots (qa/harness/play.py). */
static const u8 PAL[32] = {
    0x0F, 0x07, 0x17, 0x30,  0x0F, 0x11, 0x21, 0x30,  0x0F, 0x0F, 0x0F, 0x0F,  0x0F, 0x0F, 0x0F, 0x0F,
    0x0F, 0x16, 0x12, 0x37,  0x0F, 0x28, 0x38, 0x30,  0x0F, 0x0F, 0x0F, 0x0F,  0x0F, 0x0F, 0x0F, 0x0F,
};

static void screen_clear(void)
{
    ppu_off();
    vram_read_flush();          /* drop buf_* writes queued before ppu_off */
    vram_adr(0x2000);
    vram_fill(0, 0x400);        /* nametable 0 + its attributes */
    oam_clear();
}

static void title(void)
{
    screen_clear();
    /* keep text in tile rows 1-28: the console does not draw pixel rows 0-3 and 236-239 */
    put_str(NT_ADR(11, 8), "MANA SP" LV_E "LE");
    put_str(NT_ADR(8, 12), "NOGR" LV_U "B ZVAIGZNES!");
    put_str(NT_ADR(10, 17), "SPIED START");
    put_str(NT_ADR(9, 24), "MAKE RIGA 2026");
    pal_all(PAL);
    ppu_on();
    music_play(song_tema);
    state = ST_TITLE;
}

static void new_star(void)
{
    star_x = 16 + rand_below(112) + rand_below(112);    /* 16..238 */
    star_y16 = 24 << 8;
    star_y = 24;
}

static void start_game(void)
{
    set_seed(frame);            /* never a constant seed: mix the frame at "press start" */
    screen_clear();
    vram_adr(NT_ADR(0, 26));
    vram_fill(T_GROUND, 32 * 3);
    put_str(NT_ADR(2, 2), "ZVAIGZNES 00");
    put_str(NT_ADR(22, 2), "LAIKS 30");
    ppu_on();
    kid_x = 120;
    caught = 0;
    missed = 0;
    secs_left = GAME_SECS;
    tick = 0;
    star_step = fps == 60 ? 0x0180 : 0x01CD;   /* 1.5 px/frame at 60 Hz = 1.8 at 50 Hz */
    new_star();
    state = ST_PLAY;
}

static void game_over(void)
{
    buf_str(NT_ADR(9, 12), "LAIKS BEIGAS!");
    buf_str(NT_ADR(10, 15), "SPIED START");
    wait = fps;                 /* 1 s before Start counts, so a held button doesn't skip it */
    state = ST_OVER;
}

static void play_frame(void)
{
    static u8 d;
    if ((pad[0] & BTN_LEFT) && kid_x > 8) kid_x -= 2;
    if ((pad[0] & BTN_RIGHT) && kid_x < 232) kid_x += 2;

    star_y16 += star_step;
    star_y = star_y16 >> 8;
    if (star_y >= KID_Y && star_y < KID_Y + 8) {
        d = star_x > kid_x + 8 ? star_x - (kid_x + 8) : (kid_x + 8) - star_x;
        if (d < 10) {
            ++caught;
            sfx_play(sfx_catch);
            buf_num(NT_ADR(12, 2), caught, 2);
            new_star();
        }
    } else if (star_y >= GROUND_Y - 6) {
        ++missed;
        sfx_play(sfx_miss);
        new_star();
    }

    if (++tick >= fps) {        /* one second, on any region */
        tick = 0;
        --secs_left;
        buf_num(NT_ADR(28, 2), secs_left, 2);
        if (secs_left == 0) game_over();
    }

    oam_clear();
    oam_spr(kid_x, KID_Y, S_KID_TL, 0);
    oam_spr(kid_x + 8, KID_Y, S_KID_TR, 0);
    oam_spr(kid_x, KID_Y + 8, S_KID_BL, 0);
    oam_spr(kid_x + 8, KID_Y + 8, S_KID_BR, 0);
    if (state == ST_PLAY) oam_spr(star_x - 3, star_y, S_STAR, 1);
}

void main(void)
{
    riga8_boot();               /* the shared riga8 logo, once per power-on */
    snd_init();
    title();
    for (;;) {
        pad_poll();
        if (state == ST_TITLE) {
            if (pad_new[0] & BTN_START) start_game();
        } else if (state == ST_PLAY) {
            play_frame();
        } else {
            if (wait) --wait;
            else if (pad_new[0] & (BTN_START | BTN_A)) title();
        }
        if (idle_timeout() && state != ST_TITLE) title();   /* cabinet: 30 s untouched */
        frame_end();
    }
}
