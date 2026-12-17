// node run_jsnes.js ROM OUT_PREFIX SCHEDULE_FILE
const fs = require('fs');
const path = require('path');
const { NES, Controller } = require(path.join(process.env.JSNES_DIR || require('os').homedir() + '/.cache/riga8/jsnes', 'node_modules/jsnes'));
require(path.join(__dirname, 'jsnes_fix.js'))(process.env.JSNES_DIR || require('os').homedir() + '/.cache/riga8/jsnes');  // jsnes 1.2.1 MMC1 fix
const [rom, out, schedFile] = process.argv.slice(2);
const sched = fs.readFileSync(schedFile, 'utf8');
let fb = null;
const nes = new NES({ onFrame: f => { fb = Array.from(f); }, onAudioSample: () => {} });
nes.loadROM(fs.readFileSync(rom).toString('binary'));
const ram = a => nes.cpu.mem[a];
let boot = 0;
while (ram(0x300) !== 0xA5) { nes.frame(); if (++boot > 900) throw new Error('never ready'); }
const SPRITE_Y = 204, XS = [...Array(12).keys()].map(i => 24 + 18 * i + 4);
const hits = [];
for (let t = 0; t < sched.length; t++) {
  if (sched[t] === '1') nes.buttonDown(1, Controller.BUTTON_A); else nes.buttonUp(1, Controller.BUTTON_A);
  nes.frame();
  if (t >= sched.length - 2) hits.push(XS.map(x => { const p = fb[SPRITE_Y * 256 + x] & 0xFFFFFF; return p !== 0 && ((p & 0xFF) + ((p >> 8) & 0xFF) + (p >> 16)) > 60 ? 1 : 0; }));
}
fs.writeFileSync(out + '.rgb', Buffer.from(fb.flatMap(p => [p & 0xFF, (p >> 8) & 0xFF, (p >> 16) & 0xFF])));
const ramHex = Buffer.from([...Array(0x800).keys()].map(ram)).toString('hex');
fs.writeFileSync(out + '.json', JSON.stringify({ emulator: 'jsnes', boot_frames: boot, ram: ramHex, sprite_hits: hits }));
