// node run_jsnes.js ROM OUT FRAMES: boot, dump, power off/on keeping the battery WRAM, dump
const fs = require('fs');
const path = require('path');
const { NES } = require(path.join(process.env.JSNES_DIR || require('os').homedir() + '/.cache/riga8/jsnes', 'node_modules/jsnes'));
const [rom, out, frames] = process.argv.slice(2);
const data = fs.readFileSync(rom).toString('binary');
let fb = null;
const hex = (a, n, nes) => Array.from({ length: n }, (_, i) => (nes.cpu.mem[a + i] & 0xFF).toString(16).padStart(2, '0')).join('');
function boot(wram) {
  const nes = new NES({ onFrame: f => { fb = f; }, onAudioSample: () => {} });
  nes.loadROM(data);
  if (wram) for (let i = 0; i < 0x2000; i++) nes.cpu.mem[0x6000 + i] = wram[i];
  for (let i = 0; i < +frames; i++) nes.frame();
  return nes;
}
let nes = boot(null);
fs.writeFileSync(out + '1.txt', hex(0, 0x800, nes) + '\n' + hex(0x6000, 0x2000, nes) + '\n');
const rgb = Buffer.alloc(256 * 240 * 3);
for (let i = 0; i < 256 * 240; i++) { const p = fb[i]; rgb[i * 3] = p & 0xFF; rgb[i * 3 + 1] = (p >> 8) & 0xFF; rgb[i * 3 + 2] = (p >> 16) & 0xFF; }
fs.writeFileSync(out + '1.rgb', rgb);
const wram = nes.cpu.mem.slice(0x6000, 0x8000);
nes = boot(wram);
fs.writeFileSync(out + '2.txt', hex(0, 0x800, nes) + '\n' + hex(0x6000, 0x2000, nes) + '\n');
