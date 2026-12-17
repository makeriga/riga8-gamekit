import json, sys
import numpy as np
from cynes import NES
from schedule import READY_ADDR, READY, RUN_FRAMES, MAX_BOOT_FRAMES, a_pressed, SPRITE_Y, SPRITE_XS
from shots import save_png, sprite_hits

rom, out = sys.argv[1], sys.argv[2]
nes = NES(rom)
boot = 0
while nes[READY_ADDR] != READY:
    nes.step(1); boot += 1
    assert boot < MAX_BOOT_FRAMES, "cart never became ready"
frames = []
for t in range(RUN_FRAMES):
    nes.controller = 0x80 if a_pressed(t) else 0  # cynes: bit 7 = A
    fb = nes.step(1)
    if t >= RUN_FRAMES - 2:
        frames.append(np.array(fb))
save_png(frames[-1], out + ".png")
json.dump({"emulator": "cynes", "boot_frames": boot,
           "ram": bytes(nes[a] for a in range(0x800)).hex(),
           "sprite_hits": [sprite_hits(f) for f in frames]}, open(out + ".json", "w"))
