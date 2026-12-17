"""Small 6502 core (official opcodes, cycle exact incl. page crossings and branches) for
running the riga8 sound driver outside a full emulator: tools/render_music.py and
qa/music/compat.py call driver entry points directly, log every APU register write and
count the cycles of each call. No PPU, no interrupts, no decimal mode (the 2A03 has none)."""

STOP = 0xFFF0          # return address sentinel: call() pushes STOP-1


class CPU:
    def __init__(self):
        self.mem = bytearray(0x10000)
        self.a = self.x = self.y = 0
        self.s = 0xFD
        self.p = 0x24
        self.pc = 0
        self.cycles = 0
        self.log = []                  # (reg, value) of APU writes ($4000-$4017)
        self._build()

    # -- memory
    def wr(self, a, v):
        if a < 0x2000:
            self.mem[a & 0x7FF] = v
        elif 0x4000 <= a < 0x4018:
            self.log.append((a, v))
        elif a >= 0x6000 and a < 0x8000:
            self.mem[a] = v
        # PPU / mapper writes are ignored

    def rd(self, a):
        if a < 0x2000:
            return self.mem[a & 0x7FF]
        return self.mem[a]

    def call(self, addr, a=0, x=0, y=0, limit=2_000_000):
        """Run the subroutine at addr until it returns; returns the cycles it took
        (JSR and RTS included, as a real call from game code would cost)."""
        self.a, self.x, self.y = a, x, y
        ret = STOP - 1
        self.mem[0x100 + self.s] = ret >> 8
        self.s = (self.s - 1) & 0xFF
        self.mem[0x100 + self.s] = ret & 0xFF
        self.s = (self.s - 1) & 0xFF
        self.pc = addr
        start = self.cycles
        ops = self.ops
        while self.pc != STOP:
            op = self.mem[self.pc]
            ops[op]()
            if self.cycles - start > limit:
                raise RuntimeError(f"call ${addr:04X} did not return (pc ${self.pc:04X})")
        return self.cycles - start + 6

    # -- core
    def _build(self):
        cpu = self
        mem = self.mem
        rd = self.rd
        wr = self.wr

        def nz(v):
            cpu.p = (cpu.p & 0x7D) | (v & 0x80) | (0 if v else 2)

        # addressing: return (address, page_crossed); pc points after the opcode
        def imm():
            a = cpu.pc; cpu.pc += 1; return a, 0
        def zp():
            a = mem[cpu.pc]; cpu.pc += 1; return a, 0
        def zpx():
            a = (mem[cpu.pc] + cpu.x) & 0xFF; cpu.pc += 1; return a, 0
        def zpy():
            a = (mem[cpu.pc] + cpu.y) & 0xFF; cpu.pc += 1; return a, 0
        def ab():
            a = mem[cpu.pc] | mem[cpu.pc + 1] << 8; cpu.pc += 2; return a, 0
        def abx():
            b = mem[cpu.pc] | mem[cpu.pc + 1] << 8; cpu.pc += 2
            a = (b + cpu.x) & 0xFFFF; return a, (a ^ b) >> 8 != 0
        def aby():
            b = mem[cpu.pc] | mem[cpu.pc + 1] << 8; cpu.pc += 2
            a = (b + cpu.y) & 0xFFFF; return a, (a ^ b) >> 8 != 0
        def izx():
            z = (mem[cpu.pc] + cpu.x) & 0xFF; cpu.pc += 1
            return mem[z] | mem[(z + 1) & 0xFF] << 8, 0
        def izy():
            z = mem[cpu.pc]; cpu.pc += 1
            b = mem[z] | mem[(z + 1) & 0xFF] << 8
            a = (b + cpu.y) & 0xFFFF; return a, (a ^ b) >> 8 != 0
        modes = dict(imm=imm, zp=zp, zpx=zpx, zpy=zpy, ab=ab, abx=abx, aby=aby, izx=izx, izy=izy)

        def adc(v):
            c = cpu.p & 1
            r = cpu.a + v + c
            ov = (~(cpu.a ^ v) & (cpu.a ^ r) & 0x80)
            cpu.p = (cpu.p & 0xBE) | (1 if r > 0xFF else 0) | (0x40 if ov else 0)
            cpu.a = r & 0xFF; nz(cpu.a)

        def cmp(r, v):
            d = r - v
            cpu.p = (cpu.p & 0xFE) | (1 if d >= 0 else 0); nz(d & 0xFF)

        def push(v):
            mem[0x100 + cpu.s] = v; cpu.s = (cpu.s - 1) & 0xFF

        def pull():
            cpu.s = (cpu.s + 1) & 0xFF; return mem[0x100 + cpu.s]

        # read-type operations: f(value)
        def op_lda(v): cpu.a = v; nz(v)
        def op_ldx(v): cpu.x = v; nz(v)
        def op_ldy(v): cpu.y = v; nz(v)
        def op_and(v): cpu.a &= v; nz(cpu.a)
        def op_ora(v): cpu.a |= v; nz(cpu.a)
        def op_eor(v): cpu.a ^= v; nz(cpu.a)
        def op_adc(v): adc(v)
        def op_sbc(v): adc(v ^ 0xFF)
        def op_cmp(v): cmp(cpu.a, v)
        def op_cpx(v): cmp(cpu.x, v)
        def op_cpy(v): cmp(cpu.y, v)
        def op_bit(v):
            cpu.p = (cpu.p & 0x3D) | (v & 0xC0) | (0 if cpu.a & v else 2)
        reads = dict(lda=op_lda, ldx=op_ldx, ldy=op_ldy, and_=op_and, ora=op_ora, eor=op_eor,
                     adc=op_adc, sbc=op_sbc, cmp=op_cmp, cpx=op_cpx, cpy=op_cpy, bit=op_bit)

        # read-modify-write: f(value) -> value
        def asl(v): cpu.p = (cpu.p & 0xFE) | (v >> 7); v = (v << 1) & 0xFF; nz(v); return v
        def lsr(v): cpu.p = (cpu.p & 0xFE) | (v & 1); v >>= 1; nz(v); return v
        def rol(v):
            c = cpu.p & 1; cpu.p = (cpu.p & 0xFE) | (v >> 7); v = ((v << 1) | c) & 0xFF; nz(v); return v
        def ror(v):
            c = cpu.p & 1; cpu.p = (cpu.p & 0xFE) | (v & 1); v = (v >> 1) | (c << 7); nz(v); return v
        def inc(v): v = (v + 1) & 0xFF; nz(v); return v
        def dec(v): v = (v - 1) & 0xFF; nz(v); return v
        rmws = dict(asl=asl, lsr=lsr, rol=rol, ror=ror, inc=inc, dec=dec)

        ops = [None] * 256

        def bad():
            raise RuntimeError(f"illegal opcode ${mem[cpu.pc]:02X} at ${cpu.pc:04X}")
        for i in range(256):
            ops[i] = bad

        def mk_read(f, m, cyc, pen):
            def run():
                cpu.pc += 1
                a, x = m()
                f(rd(a))
                cpu.cycles += cyc + (x if pen else 0)
            return run

        def mk_store(reg, m, cyc):
            def run():
                cpu.pc += 1
                a, _ = m()
                wr(a, getattr(cpu, reg))
                cpu.cycles += cyc
            return run

        def mk_rmw(f, m, cyc):
            def run():
                cpu.pc += 1
                a, _ = m()
                wr(a, f(rd(a)))
                cpu.cycles += cyc
            return run

        def mk_rmw_a(f):
            def run():
                cpu.pc += 1; cpu.a = f(cpu.a); cpu.cycles += 2
            return run

        R = [  # mnemonic, {mode: (opcode, cycles)}, page penalty
            ("lda", dict(imm=(0xA9, 2), zp=(0xA5, 3), zpx=(0xB5, 4), ab=(0xAD, 4), abx=(0xBD, 4), aby=(0xB9, 4), izx=(0xA1, 6), izy=(0xB1, 5))),
            ("ldx", dict(imm=(0xA2, 2), zp=(0xA6, 3), zpy=(0xB6, 4), ab=(0xAE, 4), aby=(0xBE, 4))),
            ("ldy", dict(imm=(0xA0, 2), zp=(0xA4, 3), zpx=(0xB4, 4), ab=(0xAC, 4), abx=(0xBC, 4))),
            ("and_", dict(imm=(0x29, 2), zp=(0x25, 3), zpx=(0x35, 4), ab=(0x2D, 4), abx=(0x3D, 4), aby=(0x39, 4), izx=(0x21, 6), izy=(0x31, 5))),
            ("ora", dict(imm=(0x09, 2), zp=(0x05, 3), zpx=(0x15, 4), ab=(0x0D, 4), abx=(0x1D, 4), aby=(0x19, 4), izx=(0x01, 6), izy=(0x11, 5))),
            ("eor", dict(imm=(0x49, 2), zp=(0x45, 3), zpx=(0x55, 4), ab=(0x4D, 4), abx=(0x5D, 4), aby=(0x59, 4), izx=(0x41, 6), izy=(0x51, 5))),
            ("adc", dict(imm=(0x69, 2), zp=(0x65, 3), zpx=(0x75, 4), ab=(0x6D, 4), abx=(0x7D, 4), aby=(0x79, 4), izx=(0x61, 6), izy=(0x71, 5))),
            ("sbc", dict(imm=(0xE9, 2), zp=(0xE5, 3), zpx=(0xF5, 4), ab=(0xED, 4), abx=(0xFD, 4), aby=(0xF9, 4), izx=(0xE1, 6), izy=(0xF1, 5))),
            ("cmp", dict(imm=(0xC9, 2), zp=(0xC5, 3), zpx=(0xD5, 4), ab=(0xCD, 4), abx=(0xDD, 4), aby=(0xD9, 4), izx=(0xC1, 6), izy=(0xD1, 5))),
            ("cpx", dict(imm=(0xE0, 2), zp=(0xE4, 3), ab=(0xEC, 4))),
            ("cpy", dict(imm=(0xC0, 2), zp=(0xC4, 3), ab=(0xCC, 4))),
            ("bit", dict(zp=(0x24, 3), ab=(0x2C, 4))),
        ]
        for name, md in R:
            for mode, (opc, cyc) in md.items():
                ops[opc] = mk_read(reads[name], modes[mode], cyc, True)
        for reg, md in (("a", dict(zp=(0x85, 3), zpx=(0x95, 4), ab=(0x8D, 4), abx=(0x9D, 5), aby=(0x99, 5), izx=(0x81, 6), izy=(0x91, 6))),
                        ("x", dict(zp=(0x86, 3), zpy=(0x96, 4), ab=(0x8E, 4))),
                        ("y", dict(zp=(0x84, 3), zpx=(0x94, 4), ab=(0x8C, 4)))):
            for mode, (opc, cyc) in md.items():
                ops[opc] = mk_store(reg, modes[mode], cyc)
        for name, base in (("asl", 0x00), ("rol", 0x20), ("lsr", 0x40), ("ror", 0x60)):
            ops[base + 0x0A] = mk_rmw_a(rmws[name])
            for mode, off, cyc in (("zp", 0x06, 5), ("zpx", 0x16, 6), ("ab", 0x0E, 6), ("abx", 0x1E, 7)):
                ops[base + off] = mk_rmw(rmws[name], modes[mode], cyc)
        for name, base in (("dec", 0xC0), ("inc", 0xE0)):
            for mode, off, cyc in (("zp", 0x06, 5), ("zpx", 0x16, 6), ("ab", 0x0E, 6), ("abx", 0x1E, 7)):
                ops[base + off] = mk_rmw(rmws[name], modes[mode], cyc)

        def implied(opc, fn, cyc=2):
            def run():
                cpu.pc += 1; fn(); cpu.cycles += cyc
            ops[opc] = run

        def setr(r, v):
            setattr(cpu, r, v & 0xFF); nz(v & 0xFF)
        implied(0xAA, lambda: setr("x", cpu.a))
        implied(0x8A, lambda: setr("a", cpu.x))
        implied(0xA8, lambda: setr("y", cpu.a))
        implied(0x98, lambda: setr("a", cpu.y))
        implied(0xBA, lambda: setr("x", cpu.s))
        implied(0x9A, lambda: setattr(cpu, "s", cpu.x))
        implied(0xE8, lambda: setr("x", cpu.x + 1))
        implied(0xCA, lambda: setr("x", cpu.x - 1))
        implied(0xC8, lambda: setr("y", cpu.y + 1))
        implied(0x88, lambda: setr("y", cpu.y - 1))
        implied(0x18, lambda: setattr(cpu, "p", cpu.p & 0xFE))
        implied(0x38, lambda: setattr(cpu, "p", cpu.p | 1))
        implied(0x58, lambda: setattr(cpu, "p", cpu.p & 0xFB))
        implied(0x78, lambda: setattr(cpu, "p", cpu.p | 4))
        implied(0xB8, lambda: setattr(cpu, "p", cpu.p & 0xBF))
        implied(0xD8, lambda: setattr(cpu, "p", cpu.p & 0xF7))
        implied(0xF8, lambda: setattr(cpu, "p", cpu.p | 8))
        implied(0xEA, lambda: None)
        implied(0x48, lambda: push(cpu.a), 3)
        implied(0x08, lambda: push(cpu.p | 0x30), 3)
        implied(0x68, lambda: setr("a", pull()), 4)
        implied(0x28, lambda: setattr(cpu, "p", (pull() & 0xCF) | 0x20), 4)

        def jmp():
            cpu.pc = mem[cpu.pc + 1] | mem[cpu.pc + 2] << 8; cpu.cycles += 3
        def jmpi():
            p = mem[cpu.pc + 1] | mem[cpu.pc + 2] << 8
            cpu.pc = mem[p] | mem[(p & 0xFF00) | ((p + 1) & 0xFF)] << 8; cpu.cycles += 5
        def jsr():
            t = mem[cpu.pc + 1] | mem[cpu.pc + 2] << 8
            r = cpu.pc + 2
            push(r >> 8); push(r & 0xFF)
            cpu.pc = t; cpu.cycles += 6
        def rts():
            lo = pull(); hi = pull()
            cpu.pc = ((hi << 8) | lo) + 1; cpu.cycles += 6
        def rti():
            cpu.p = (pull() & 0xCF) | 0x20; lo = pull(); hi = pull()
            cpu.pc = (hi << 8) | lo; cpu.cycles += 6
        ops[0x4C] = jmp; ops[0x6C] = jmpi; ops[0x20] = jsr; ops[0x60] = rts; ops[0x40] = rti

        def branch(opc, mask, want):
            def run():
                off = mem[cpu.pc + 1]
                cpu.pc += 2
                if (cpu.p & mask != 0) == want:
                    t = (cpu.pc + (off - 256 if off & 0x80 else off)) & 0xFFFF
                    cpu.cycles += 3 + ((t ^ cpu.pc) >> 8 != 0)
                    cpu.pc = t
                else:
                    cpu.cycles += 2
            ops[opc] = run
        branch(0x10, 0x80, False); branch(0x30, 0x80, True)
        branch(0x50, 0x40, False); branch(0x70, 0x40, True)
        branch(0x90, 0x01, False); branch(0xB0, 0x01, True)
        branch(0xD0, 0x02, False); branch(0xF0, 0x02, True)
        self.ops = ops


def labels(path):
    """ld65 -Ln file -> {name: address}"""
    out = {}
    for line in open(path):
        p = line.split()
        if len(p) >= 3 and p[0] == "al":
            out[p[2].lstrip(".")] = int(p[1], 16)
    return out
