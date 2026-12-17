import json, sys
import numpy as np
from nes_py import NESEnv
from schedule import READY_ADDR, READY, RUN_FRAMES, MAX_BOOT_FRAMES, a_pressed
from shots import save_png, sprite_hits

rom, out = sys.argv[1], sys.argv[2]
env = NESEnv(rom)
env.reset()
boot = 0
while env.ram[READY_ADDR] != READY:
    env.step(0); boot += 1
    assert boot < MAX_BOOT_FRAMES, "cart never became ready"
frames = []
for t in range(RUN_FRAMES):
    env.step(0x01 if a_pressed(t) else 0)
    if t >= RUN_FRAMES - 2:
        frames.append(np.array(env.screen))
save_png(frames[-1], out + ".png")
json.dump({"emulator": "nes-py", "boot_frames": boot,
           "ram": bytes(int(x) for x in env.ram[:0x800]).hex(),
           "sprite_hits": [sprite_hits(f) for f in frames]}, open(out + ".json", "w"))
