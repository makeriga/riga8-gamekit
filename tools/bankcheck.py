#!/usr/bin/env python3
"""MMC3 profile link check (game.mk runs it after ld65): bankcheck.py BUILD_DIR NAME

Reads the ld65 debug file and the assembly of every module, then fails when
  - a BANKED(n) / banked_call(n, f) bank number is not the bank f was linked into,
  - code calls (jsr/jmp) a function in a bank other than its own without the trampoline,
  - a cc65 function starts with data: a function-local `static const` in a file whose
    rodata-name equals its code-name is emitted at the function's entry point, so a call
    would execute the table (keep such tables at file scope).
Prints how full HOME and every used bank is.

Symbols are resolved like the assembler and linker do: a name the calling module defines
itself (cc65's Lxxxx labels, static functions, labels of hand-written .s files) is that
module's own label, in the segment the module puts it in; anything else is looked up among
the symbols other modules export. So module-local labels with the same name in different
files (and same-named static functions) no longer look like cross-bank calls, whether or
not the files were built with -g.
"""
import glob
import os
import re
import sys

HOME_SIZE = 0x5FC0
BANK_SIZE = 0x2000

SEG_SHORT = {".code": "CODE", ".rodata": "RODATA", ".data": "DATA", ".bss": "BSS", ".zeropage": "ZEROPAGE"}


def read_dbg(path):
    """segs {id: (name, size)}, exported {name: seg}, by_name {name: set(seg)} (every label),
    mods {object file names linked from the build, not from libraries}."""
    segs, syms, exp_ids, mods = {}, [], set(), set()
    for line in open(path):
        kind, _, rest = line.rstrip("\n").partition("\t")
        if kind not in ("seg", "sym", "mod"):
            continue
        f = dict(kv.split("=", 1) for kv in rest.split(",") if "=" in kv)
        if kind == "mod":
            if "lib" not in f:
                mods.add(f["name"].strip('"'))
        elif kind == "seg":
            segs[f["id"]] = (f["name"].strip('"'), int(f["size"], 16))
        elif f.get("type") == "imp" and "exp" in f:
            exp_ids.add(f["exp"])
        elif f.get("type") == "lab" and "seg" in f:
            syms.append((f["id"], f["name"].strip('"'), f["seg"]))
    exported, by_name = {}, {}
    for sid, name, seg in syms:
        seg = segs[seg][0]
        by_name.setdefault(name, set()).add(seg)
        if sid in exp_ids:
            exported[name] = seg
    return segs, exported, by_name, mods


def read_module(path):
    """Instructions (line number, text, segment) of one assembly file and the labels it
    defines (name -> segment). Comments, .dbg lines and label prefixes are stripped."""
    seg, stack = "CODE", []
    local, code = {}, []
    for n, raw in enumerate(open(path, errors="replace")):
        l = raw.split(";")[0].strip()
        if not l or l.startswith(".dbg"):
            continue
        m = re.match(r'\.segment\s+"(\w+)"', l)
        if m:
            seg = m[1]
            continue
        low = l.split()[0].lower()
        if low in SEG_SHORT:
            seg = SEG_SHORT[low]
            continue
        if low == ".pushseg":
            stack.append(seg)
            continue
        if low == ".popseg":
            seg = stack.pop() if stack else seg
            continue
        m = re.match(r"\.proc\s+(\w+)", l)
        if m:
            local.setdefault(m[1], seg)
            code.append((n, l, seg))       # kept: the entry-data check needs it
            continue
        m = re.match(r"(\w+):(?!=)", l)
        if m:
            local.setdefault(m[1], seg)
            l = l[m.end():].strip()
            if not l:
                continue
        code.append((n, l, seg))
    return local, code


def main(build, name):
    segs, exported, by_name, mods = read_dbg(os.path.join(build, name + ".dbg"))

    def seg_of(sym, local):
        if sym in local:
            return local[sym]
        if sym in exported:
            return exported[sym]
        s = by_name.get(sym, ())
        return next(iter(s)) if len(s) == 1 else None   # ambiguous static names: unknown

    errors = []
    sources = glob.glob(os.path.join(build, "*.s")) + glob.glob(os.path.join(build, "..", "src", "*.s"))
    # only modules that were linked (a stale build/old.s of a deleted source is not checked)
    sources = [p for p in sources if not mods or os.path.basename(p)[:-2] + ".o" in mods]
    for path in sources:
        local, code = read_module(path)
        lines = [c[1] for c in code]
        for i, (num, l, seg) in enumerate(code):
            where = f"{os.path.relpath(path)}:{num + 1}"
            # cc65 function whose first statement is data in its own code segment
            m = re.match(r"\.proc\s+(\w+):\s*near", l)
            if m:
                j = i + 1                  # first statement in the function's own segment
                while j < len(code) and code[j][2] != seg and code[j][1] != ".endproc":
                    j += 1
                if j < len(code) and code[j][2] == seg and re.match(r"\.(byte|word|addr|dword|res)\b", code[j][1]):
                    errors.append(f"{where}: {m[1]} starts with data in {seg} (a function-local "
                                  f"static const; move it to file scope)")
                continue
            # cc65 wrapped-call: ldy #N / sty tmp4 / ldy #<(_f)
            m = re.match(r"ldy\s+#\$?(\w+)$", l)
            if m and i + 2 < len(lines) and re.match(r"sty\s+tmp4$", lines[i + 1]):
                f = re.match(r"ldy\s+#<\((\w+)\)", lines[i + 2])
                n = int(m[1], 16) if l.split("#")[1].startswith("$") else int(m[1])
                fseg = f and seg_of(f[1], local)
                if fseg and fseg != f"BANK{n}":
                    errors.append(f"{where}: {f[1]} is declared BANKED({n}) but linked in {fseg}")
            # banked_call(N, _f): lda #N / jsr pusha / lda #<(_f) / ldx #>(_f) / jsr _banked_call
            m = re.match(r"lda\s+#\$?(\w+)$", l)
            if m and i + 4 < len(lines) and re.match(r"jsr\s+pusha$", lines[i + 1]) \
                    and re.match(r"j(sr|mp)\s+_banked_call$", lines[i + 4]):
                f = re.match(r"lda\s+#<\((\w+)\)", lines[i + 2])
                n = int(m[1], 16) if l.split("#")[1].startswith("$") else int(m[1])
                fseg = f and seg_of(f[1], local)
                if fseg and fseg != f"BANK{n}":
                    errors.append(f"{where}: banked_call({n}, {f[1]}) but it is linked in {fseg}")
            # direct call into another bank
            m = re.match(r"j(sr|mp)\s+(\w+)$", l)
            if m:
                tseg = seg_of(m[2], local)
                if tseg and tseg.startswith("BANK") and tseg != seg:
                    errors.append(f"{where}: {seg} code calls {m[2]} in {tseg} directly "
                                  f"(declare it between BANKED(n) and BANKED_END)")

    used = {}
    for sname, size in segs.values():
        key = sname if sname.startswith("BANK") else "HOME" if sname in (
            "STARTUP", "LOWCODE", "ONCE", "INIT", "CODE", "RODATA", "DATA") else None
        if key:
            used[key] = used.get(key, 0) + size
    report = [f"HOME {used.pop('HOME', 0)}/{HOME_SIZE}"]
    report += [f"{k} {v}/{BANK_SIZE}" for k, v in sorted(used.items(), key=lambda kv: int(kv[0][4:]))]
    print("bankcheck:", ", ".join(report))
    for e in sorted(set(errors)):
        print("bankcheck: ERROR", e, file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
