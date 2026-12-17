/* riga8 sound v2 showcase: two songs and two sfx written in v2 notation (../songs.txt,
 * banked in MUSIC_BANK). LEFT/RIGHT: other song, A: coin, B: zap, SELECT: music ducks
 * under sfx on/off, START: fade out / back in. The screen shows each channel's note.
 * QA (qa/music-demo/check.py) reads d_song, d_duck, d_fade, music_row, snd_note. */
#include "riga8.h"
#include "tiles.h"
#include "music.h"

u8 d_song, d_duck, d_fade;
static u8 i, n, t;
static u16 secs;
static u8 sub;
static char txt[8];

static const u8 *const songs[2] = { song_bedu, song_vejini };
static const char *const titles[2] = { "B" LV_E "DU, MANU LIELU B" LV_E "DU", "P" LV_U "T, V" LV_E "JI" LV_N "I       " };
static const char *const kinds[2] = { "DRIVING GAME TUNE ", "BALLAD IN 3/4     " };
static const char notes[] = "C C#D D#E F F#G G#A BbB ";
static const char *const chans[4] = { "PULSE 1", "PULSE 2", "TRIANGLE", "NOISE" };

static const u8 palette[32] = {
    0x0F, 0x30, 0x21, 0x27, 0x0F, 0x30, 0x21, 0x27, 0x0F, 0x30, 0x21, 0x27, 0x0F, 0x30, 0x21, 0x27,
    0x0F, 0x30, 0x21, 0x27, 0x0F, 0x30, 0x21, 0x27, 0x0F, 0x30, 0x21, 0x27, 0x0F, 0x30, 0x21, 0x27,
};

static void play(void)
{
    music_play_banked(MUSIC_BANK, songs[d_song]);
    secs = 0;
    sub = 0;
    d_fade = 0;
    buf_str(NT_ADR(3, 6), titles[d_song]);
    buf_str(NT_ADR(3, 8), kinds[d_song]);
}

/* note n of channel i as text: "C#5", noise "N12" / "M 3", silent "---" */
static void note_txt(void)
{
    if (n == 0xFF) {
        txt[0] = txt[1] = txt[2] = '-';
    } else if (i == 3) {
        txt[0] = n & 0x10 ? 'M' : 'N';
        t = n & 15;
        txt[1] = t >= 10 ? '1' : ' ';
        txt[2] = '0' + (t >= 10 ? t - 10 : t);
    } else {
        t = 0;
        while (n >= 12) { n -= 12; ++t; }
        txt[0] = notes[n * 2];
        txt[1] = notes[n * 2 + 1];
        txt[2] = '2' + t;
    }
    txt[3] = 0;
}

void main(void)
{
    snd_init();
    pal_all(palette);
    put_str(NT_ADR(3, 3), "RIGA8 SOUND V2 SHOWCASE");
    put_str(NT_ADR(3, 5), "NOW PLAYING");
    for (i = 0; i < 4; ++i) put_str(NT_ADR(5, 11 + i * 2), chans[i]);
    put_str(NT_ADR(3, 21), "TIME");
    put_str(NT_ADR(3, 23), "LEFT/RIGHT SONG  START FADE");
    put_str(NT_ADR(3, 24), "A COIN  B ZAP  SELECT DUCK");
    put_str(NT_ADR(3, 26), "DUCK OFF");
    ppu_on();
    play();
    for (;;) {
        pad_poll();
        t = pad_new[0];
        if (t & (BTN_LEFT | BTN_RIGHT)) {
            d_song ^= 1;
            play();
        }
        if (t & BTN_A) sfx_play(sfx_coin);
        if (t & BTN_B) sfx_play(sfx_zap);
        if (t & BTN_SELECT) {
            d_duck ^= 1;
            snd_duck(d_duck ? 7 : 15);
            buf_str(NT_ADR(8, 26), d_duck ? "ON " : "OFF");
        }
        if (t & BTN_START) {
            d_fade ^= 1;
            snd_fade(d_fade ? 0 : 15, 4);
        }
        if (++sub == fps) {
            sub = 0;
            ++secs;
            buf_num(NT_ADR(8, 21), secs, 3);
        }
        i = frame & 3;                  /* one channel's note per frame */
        n = snd_note[i];
        note_txt();
        buf_str(NT_ADR(15, 11 + i * 2), txt);
        frame_end();
    }
}
