// riga8 headless InfoNES runner: a small C ABI around the console's InfoNES core
// (makeriga/riga8-fw, a pico-infonesPlus fork), loaded from Python by
// qa/harness/infones.py.  Replaces the firmware's hosttest/host_main.cpp;
// links against that repo's infones/*.cpp, state.cpp and hosttest/stubs.cpp.
//
// Frame stepping: InfoNES_Cycle() loops forever and leaves only when
// InfoNES_PadState() reports PAD_SYS_QUIT, which it reads at the start of
// vblank (scanline 241) right before the NMI is raised.  We always report
// QUIT, so one InfoNES_Cycle() call = one frame, returning with lines 0-239
// drawn and the NMI pending.  Calling it again resumes on the next scanline;
// all emulator state lives in globals, so re-entry is seamless.
//
// One emulator per process (the core is all globals).

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>

#include "InfoNES.h"
#include "InfoNES_Mapper.h"
#include "InfoNES_System.h"
#include "InfoNES_Region.h"
#include "K6502.h"
#include "FrensHelpers.h"
#include "settings.h"
#include "state.h"
#include "InfoNES_pAPU.h"

uintptr_t ROM_FILE_ADDR = 0;

// NesPalette: the "Default DVI" table, extracted at build time from the
// firmware's hosttest/host_main.cpp (see build.sh) so this file stays ours.
#include "palette.inc"

static uint8_t *g_rom = nullptr;
static bool     g_loaded = false;
static uint8_t  g_pad[2];          // InfoNES order: A=$01 ... Right=$80
static int      g_frames = 0;
static bool     g_sound = true;    // the device renders sound; DMC timing depends on it
static uint8_t  g_rgb[240 * 256 * 3];

static inline uint8_t rev8(uint8_t b)
{
    b = (uint8_t)((b & 0xF0) >> 4 | (b & 0x0F) << 4);
    b = (uint8_t)((b & 0xCC) >> 2 | (b & 0x33) << 2);
    return (uint8_t)((b & 0xAA) >> 1 | (b & 0x55) << 1);
}

static uint32_t crc32_buf(const uint8_t *p, size_t n)
{
    static uint32_t table[256];
    if (!table[1])
        for (uint32_t i = 0; i < 256; i++) {
            uint32_t c = i;
            for (int j = 0; j < 8; j++) c = (c & 1) ? (0xEDB88320u ^ (c >> 1)) : (c >> 1);
            table[i] = c;
        }
    uint32_t c = 0xFFFFFFFFu;
    for (size_t i = 0; i < n; i++) c = (c >> 8) ^ table[(c ^ p[i]) & 0xFF];
    return c ^ 0xFFFFFFFFu;
}

// ---- InfoNES callbacks --------------------------------------------------
void InfoNES_PreDrawLine(int line)
{
    InfoNES_SetLineBuffer(&Frens::framebuffer[line * SCREENWIDTH] + 32, (WORD)(SCREENWIDTH - 32));
}
void InfoNES_PostDrawLine(int) {}
int  InfoNES_LoadFrame() { return 0; }
void InfoNES_PadState(DWORD *pad1, DWORD *pad2, DWORD *sys)
{
    *pad1 = g_pad[0];
    *pad2 = g_pad[1];
    *sys  = PAD_SYS_QUIT;
}
int  InfoNES_GetSoundBufferSize() { return g_sound ? 4096 : 0; }

// Sound: the console's mix, mono s16 at 44.1 kHz (the core's sample rate), kept until
// rn_audio() takes it. Mirrors riga8-fw main.cpp InfoNES_SoundOutput() (the same in its
// hosttest/host_main.cpp): pulse 1 = pulse 2 = 6, triangle 5, noise 51, DMC 80, expansion
// 18; DcBlocker::process2x() of riga8-fw dc_blocker.h (20 Hz, x2); the default DVI gain
// (DVI_AUDIO_GAIN_Q8, x4) and clipping as in host_main.cpp.
static int32_t g_dc;
static int16_t g_audio[2 * 44100]; // 2 s; when full and unread, it starts over
static int     g_audio_n = 0;

static inline int dc_process2x(int32_t &dc_q12, int raw)   // riga8-fw dc_blocker.h
{
    const int32_t x = raw * (1 << 12);
    dc_q12 += (int32_t)(((int64_t)(x - dc_q12) * 187 + 32768) >> 16);
    return (x - dc_q12) >> 11;
}

void InfoNES_SoundOutput(int samples, BYTE *w1, BYTE *w2, BYTE *w3, BYTE *w4, BYTE *w5, BYTE *w6)
{
    for (int i = 0; i < samples; i++) {
        const int raw = w1[i] * 6 + w2[i] * 6 + w3[i] * 5 + w4[i] * 51 + w5[i] * 80 +
                        (w6 ? w6[i] : 0) * 18;
        int v = dc_process2x(g_dc, raw) * 1024 >> 8;
        v = v > 32767 ? 32767 : v < -32768 ? -32768 : v;
        if (g_audio_n == (int)(sizeof g_audio / sizeof *g_audio)) g_audio_n = 0;
        g_audio[g_audio_n++] = (int16_t)v;
    }
}
int  InfoNES_Menu() { return 0; }
int  InfoNES_ReadRom(const char *) { return -1; }
void InfoNES_ReleaseRom() {}

// ---- C ABI ----------------------------------------------------------------
extern "C" {

void rn_unload()
{
    if (g_loaded) InfoNES_Fin();
    g_loaded = false;
    free(g_rom);
    g_rom = nullptr;
}

static BYTE g_lang, g_flags;

// on = 1: the console info block as on the console (above); 0: none, the game reads what the
// core returns without it (Map0_ReadApu's dummy read, $5F), as on an emulator or the web
// player. Bots switch it with qa/harness/console_info.py; the game reads it at boot.
void rn_console_info(int on)
{
    // "RIGA8" and the version as the core sets them (riga8-fw InfoNES_Mapper_000.cpp; version 2
    // since riga8-fw c902eb0), copied before anything here overwrites them.
    static BYTE info[6];
    static bool have_info = false;
    if (!have_info) memcpy(info, InfoNES_ConsoleInfo, sizeof info), have_info = true;
    memcpy(InfoNES_ConsoleInfo, info, sizeof info);
    InfoNES_ConsoleInfo[6] = g_lang;
    InfoNES_ConsoleInfo[7] = g_flags;
    if (!on) memset(InfoNES_ConsoleInfo, 0x5F, sizeof InfoNES_ConsoleInfo);
}

// region: -1 = the console's detection (NES 2.0 header, CRC database, file name tags;
// unknown ROMs -> NTSC), 0 NTSC, 1 PAL, 2 Dendy.
// Returns the mapper number, or a negative error.
int rn_load(const char *path, int region, int sprite_limit, int sound)
{
    rn_unload();
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    fseek(f, 0, SEEK_END);
    long size = ftell(f);
    fseek(f, 0, SEEK_SET);
    g_rom = (uint8_t *)malloc(size);
    if (!g_rom || fread(g_rom, 1, size, f) != (size_t)size) { fclose(f); return -2; }
    fclose(f);
    if (size < 16 || memcmp(g_rom, "NES\x1A", 4)) return -3;
    ROM_FILE_ADDR = (uintptr_t)g_rom;
    setenv("NES_FAT_ROOT", "/", 0);
    settings.flags.removeSpriteLimit = !sprite_limit;
    g_sound = sound != 0;

    // The console info at $5FF8-$5FFF: "RIGA8", version 2 (riga8-fw InfoNES_Mapper_000.cpp,
    // InfoNES_ConsoleInfo), language and flags as riga8-fw main.cpp updateConsoleInfo() sets
    // them on the device. Here they come from the environment, as in riga8-fw
    // hosttest/host_main.cpp main(): NES_CONSOLE_LANG (0 Latvian, 1 English) and
    // NES_CONSOLE_FLAGS (bit 0 ident played, bit 1 two pads, bits 4-6 the mode picked on the
    // game page: 1 solo, 2 coop, 3 versus, 4 turns, 5 cpu; decimal or 0x hex), both 0 by default.
    // NES_CONSOLE_INFO=0 starts without the block (rn_console_info below).
    const char *e;
    g_lang = (BYTE)((e = getenv("NES_CONSOLE_LANG")) ? strtol(e, nullptr, 0) : 0);
    g_flags = (BYTE)((e = getenv("NES_CONSOLE_FLAGS")) ? strtol(e, nullptr, 0) : 0);
    rn_console_info(!(e = getenv("NES_CONSOLE_INFO")) || atoi(e));
    g_dc = 0;
    g_audio_n = 0;

    // The CRC of everything after the header, as the console computes it: the region
    // detection uses it, and so do the core's per-CRC timing lists (InfoNES.cpp).
    uint32_t crc = crc32_buf(g_rom + 16, size - 16);
    InfoNES_RomCrc = crc;
    if (region < 0)
        region = InfoNES_DetectRegion((uintptr_t)g_rom, crc, path);
    InfoNES_SetRegion(region);
    InfoNES_Init();
    g_loaded = true;
    // InfoNES_Init() mallocs the battery RAM without clearing it (the device fills it from
    // the .sav file), so a run would start with whatever the heap held, and a second
    // emulator in the same process with the first one's WRAM. Start blank, like cynes.
    memset(SRAM, 0, SRAM_SIZE);

    memcpy(&NesHeader, g_rom, sizeof(NesHeader));
    uint8_t *p = g_rom + 16 + ((NesHeader.byInfo1 & 4) ? 512 : 0);
    ROM = p;
    p += NesHeader.byRomSize * 0x4000;
    VROM = NesHeader.byVRomSize ? p : nullptr;
    IsFDS = IsNSF = false;
    if (InfoNES_Reset() < 0) return -4;
    memset(Frens::framebuffer, 0, SCREENWIDTH * SCREENHEIGHT * sizeof(WORD));
    g_pad[0] = g_pad[1] = 0;
    g_frames = 0;
    return MapperNo;
}

// Soft reset, like the NES reset button (and cynes' reset()): the CPU restarts through the
// reset vector with interrupts masked, PPUCTRL/PPUMASK and the $2005/$2006 toggle are
// cleared, a pending NMI/IRQ is dropped. RAM, battery WRAM, VRAM and mapper state are kept.
// (The console's own "reset" menu re-loads the ROM instead: RAM cleared, WRAM from .sav.)
void rn_reset()
{
    if (!g_loaded) return;
    PPU_R0 = PPU_R1 = 0;
    PPU_Latch_Flag = 0;
    K6502_Reset();
    ApuDmcIrqReset();
}

// Pads in riga8 bit order (A=$80 B=$40 Sel=$20 Start=$10 U=$08 D=$04 L=$02 R=$01).
// Also written straight into the latches: rn_step() stops right after the
// vblank latch and before the NMI runs, so the next frame sees the new pads
// (same timing as cynes: set controller, step(1), game reads it this frame).
void rn_set_pads(int p1, int p2)
{
    g_pad[0] = rev8((uint8_t)p1);
    g_pad[1] = rev8((uint8_t)p2);
    PAD1_Latch = g_pad[0];
    PAD2_Latch = g_pad[1];
}

int rn_step(int frames)
{
    if (!g_loaded) return -1;
    for (int i = 0; i < frames; i++) {
        InfoNES_Cycle();
        g_frames++;
    }
    return g_frames;
}

// 240x256 RGB888, unpacked like the picoDVI CC() macro (RGB444 on the wire).
const uint8_t *rn_frame_rgb()
{
    uint8_t *o = g_rgb;
    for (int y = 0; y < 240; y++) {
        const uint16_t *row = &Frens::framebuffer[y * SCREENWIDTH + 32];
        for (int x = 0; x < 256; x++) {
            uint16_t px = row[x];
            *o++ = (uint8_t)(((px >> 11) & 0xF) * 17);
            *o++ = (uint8_t)(((px >> 6) & 0xF) * 17);
            *o++ = (uint8_t)(((px >> 1) & 0xF) * 17);
        }
    }
    return g_rgb;
}

// Side-effect-free CPU-bus peek: RAM, PRG-RAM ($6000-$7FFF), PRG-ROM; -1 elsewhere.
int rn_peek(int a)
{
    if (!g_loaded) return -1;
    a &= 0xFFFF;
    if (a < 0x2000) return RAM[a & 0x7FF];
    if (a >= 0x6000 && a < 0x8000) return SRAMBANK[a & 0x1FFF];
    if (a >= 0x8000) return ROMBANK[(a >> 13) & 3][a & 0x1FFF];
    return -1;
}

void rn_poke(int a, int v)
{
    if (!g_loaded) return;
    a &= 0xFFFF;
    if (a < 0x2000) RAM[a & 0x7FF] = (BYTE)v;
    else if (a >= 0x6000 && a < 0x8000) SRAMBANK[a & 0x1FFF] = (BYTE)v;
}

uint8_t *rn_ram() { return RAM; }
uint8_t *rn_prgram() { return SRAMBANK; }
uint8_t *rn_ppuram() { return PPURAM; }
uint8_t *rn_oam() { return SPRRAM; }
// Savestates via the firmware's state.cpp (the device's own format).
// Paths go through the stub FatFs, which prefixes $NES_FAT_ROOT; rn_load sets it to "/".
int rn_save_state(const char *path) { return g_loaded ? Emulator_SaveState(path) : -1; }
int rn_load_state(const char *path) { return g_loaded ? Emulator_LoadState(path) : -1; }

// The samples mixed since the last call (mono s16, 44100 Hz, see InfoNES_SoundOutput);
// *n gets their count. The buffer is valid until the next rn_step().
const int16_t *rn_audio(int *n)
{
    *n = g_audio_n;
    g_audio_n = 0;
    return g_audio;
}

int rn_region() { return InfoNES_GetRegion(); }
// The core this library was built from (build.sh passes the riga8-fw commit).
const char *rn_core() { return "riga8-fw " RIGA8_FW_COMMIT; }
int rn_frames() { return g_frames; }
int rn_pc() { return PC; }

} // extern "C"
