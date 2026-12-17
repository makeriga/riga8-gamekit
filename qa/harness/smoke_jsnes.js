// node smoke_jsnes.js ROM INPUTFILE OUT_PREFIX REGION_ADDR
const fs = require('fs');
const path = require('path');
const { NES, Controller } = require(path.join(process.env.JSNES_DIR, 'node_modules/jsnes'));
require(path.join(__dirname, 'jsnes_fix.js'))(process.env.JSNES_DIR);  // jsnes 1.2.1 MMC1 fix
const [rom, inputFile, out, regionAdr] = process.argv.slice(2);
const inputs = fs.readFileSync(inputFile, 'utf8').trim().split('\n').map(l => l.split(' ').map(Number));
let fb = null;
const nes = new NES({ onFrame: f => { fb = f; }, onAudioSample: () => {} });
nes.loadROM(fs.readFileSync(rom).toString('binary'));
// riga8 bit order: A B Select Start Up Down Left Right = $80 .. $01
const BTN = [Controller.BUTTON_A, Controller.BUTTON_B, Controller.BUTTON_SELECT, Controller.BUTTON_START,
             Controller.BUTTON_UP, Controller.BUTTON_DOWN, Controller.BUTTON_LEFT, Controller.BUTTON_RIGHT];
for (const [a, b] of inputs) {
  [a, b].forEach((v, p) => BTN.forEach((btn, i) => {
    if (v & (0x80 >> i)) nes.buttonDown(p + 1, btn); else nes.buttonUp(p + 1, btn);
  }));
  nes.frame();
}
const rgb = Buffer.alloc(256 * 240 * 3);
for (let i = 0; i < 256 * 240; i++) { const p = fb[i]; rgb[i * 3] = p & 0xFF; rgb[i * 3 + 1] = (p >> 8) & 0xFF; rgb[i * 3 + 2] = (p >> 16) & 0xFF; }
fs.writeFileSync(out + '.rgb', rgb);
fs.writeFileSync(out + '.json', JSON.stringify({ ok: true, region: nes.cpu.mem[Number(regionAdr)] }));
