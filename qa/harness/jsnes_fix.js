// Runtime fixes for jsnes 1.2.1, applied before the first NES is created:
//   require('./jsnes_fix.js')(JSNES_DIR)
//
// 1. MMC1 (mapper 1) PRG banking. jsnes loads the PRG register as a 32 KB bank number in
//    32 KB mode (hardware ignores bit 0: 16 KB banks (v & 0xE) and (v & 0xE) + 1), applies the
//    512 KB-board outer-bank bit (CHR register bit 4) to 256 KB boards too, never maps the fixed
//    16 KB bank when the mode changes, and does not remap when the control register changes.
//    ORC INVADERS (game 13, 256 KB PRG in 32 KB mode) jumped into the wrong bank. Replaced by
//    the hardware rule; CHR banking and everything else is jsnes' own code.
// 2. An invalid opcode calls nes.stop(), which the node API lacks (TypeError); it now throws
//    "CPU crash: invalid opcode at $xxxx", so harnesses report a crash, not a harness error.
const path = require('path');

module.exports = function (jsnesDir) {
  const src = path.join(jsnesDir, 'node_modules/jsnes/src');
  const Mappers = require(path.join(src, 'mappers.js'));
  const NES = require(path.join(src, 'nes.js'));
  const MMC1 = Mappers[1].prototype;
  if (MMC1.riga8Fixed) return;
  MMC1.riga8Fixed = true;
  const setReg = MMC1.setReg;
  MMC1.riga8Prg = function () {
    const n = this.nes.rom.romCount;                          // 16 KB banks
    const outer = n > 16 ? (this.romSelectionReg0 & 1) << 4 : 0;  // SUROM: 512 KB boards only
    const bank = outer | (this.riga8PrgReg & 0xf);
    if (this.prgSwitchingSize === 0) {                        // 32 KB
      this.loadRomBank((bank & ~1) % n, 0x8000);
      this.loadRomBank((bank | 1) % n, 0xc000);
    } else if (this.prgSwitchingArea === 0) {                 // first bank fixed at $8000
      this.loadRomBank(outer % n, 0x8000);
      this.loadRomBank(bank % n, 0xc000);
    } else {                                                  // last bank fixed at $C000
      this.loadRomBank(bank % n, 0x8000);
      this.loadRomBank((outer | 0xf) % n, 0xc000);
    }
  };
  MMC1.setReg = function (reg, value) {
    if (reg === 3) {
      this.riga8PrgReg = value;
      this.riga8Prg();
      return;
    }
    setReg.call(this, reg, value);
    if (this.riga8PrgReg !== undefined && (reg === 0 || this.nes.rom.romCount > 16)) this.riga8Prg();
  };
  if (typeof NES.prototype.stop !== 'function') {
    NES.prototype.stop = function () {
      const pc = this.cpu && this.cpu.REG_PC !== undefined ? ' at $' + ((this.cpu.REG_PC + 1) & 0xffff).toString(16) : '';
      throw new Error('CPU crash: invalid opcode' + pc);
    };
  }
};
