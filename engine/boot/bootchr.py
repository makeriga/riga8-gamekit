#!/usr/bin/env python3
"""Put the boot splash tiles into an MMC3 ROM: bootchr.py ROM LABELS BOOT_CHR

game.mk runs this after every link. When the game calls riga8_boot() (`_riga8_boot_splash` is in
build/labels.txt) the 4 KB of engine/boot_kit/boot.chr go into the last 4 KB of CHR ROM
(1 KB banks CHR_KB-4 .. CHR_KB-1, where riga8_boot.c maps them). Those bytes must be empty
(the CHR fill) or already hold the splash; otherwise the build fails instead of
overwriting the game's art. A game that does not call riga8_boot() is left untouched.
"""
import sys


def main(rom_path, labels_path, chr_path):
    if not any(line.rstrip().endswith("._riga8_boot_splash") for line in open(labels_path)):
        return 0
    boot = open(chr_path, "rb").read()
    rom = bytearray(open(rom_path, "rb").read())
    prg, chr_size = rom[4] * 16384, rom[5] * 8192
    if chr_size < 2 * len(boot):
        print(f"bootchr: ERROR CHR ROM is {chr_size // 1024} KB; the splash needs CHR_KB >= 16", file=sys.stderr)
        return 1
    off = 16 + prg + chr_size - len(boot)
    old = bytes(rom[off:off + len(boot)])
    if old != boot and any(old):
        used = sum(1 for i in range(0, len(old), 16) if any(old[i:i + 16]))
        kb = chr_size // 1024
        print(f"bootchr: ERROR riga8_boot() needs the last {len(boot) // 1024} KB of CHR ROM (1 KB banks "
              f"{kb - len(boot) // 1024}-{kb - 1}) for its tiles, but the game has {used} tiles there: "
              f"raise CHR_KB to {kb + 8} (max 256) or keep art out of them", file=sys.stderr)
        return 1
    rom[off:off + len(boot)] = boot
    open(rom_path, "wb").write(rom)
    print(f"bootchr: splash tiles in CHR banks {chr_size // 1024 - len(boot) // 1024}-{chr_size // 1024 - 1}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:4]))
