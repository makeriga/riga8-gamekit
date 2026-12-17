#!/usr/bin/env python3
"""Text music notation -> C arrays for engine/sound.s (sound v2). docs/MUSIC_GUIDE.md has
the full guide; this is the reference.

v1 notation (still valid, compiles to the same bytes as before):

    song theme bpm=132 rpb=4          # rows per beat
    0: @2,12,4 [ C5:2 E5:2 G5:4 r:4 ]  # pulse 1
    1: @1,8,0  C4:8 ...                # pulse 2
    2: [ C3:4 G2:4 ]                   # triangle (sounds an octave lower)
    3: @0,10,2 [ n12:2 m3:2 ]          # noise: nP = period, mP = short mode
    sfx coin ch=1
    @2,15,2 E6:3 B6:6

@duty,volume,decay sets the instrument, NOTE:rows plays, r:rows rests,
[ marks the loop point, ] jumps back to it. Channels without ] stop at the end.
Lines not starting with "N:" continue the previous channel (a trailing \\ is allowed).

v2 additions (any of them makes the song a v2 song):

    inst lead vol=15,13,11,|10,9,10,11 duty=2 vib=8,3,4 rel=2   # | = loop start
    inst pad  adsr=6,10,8,3 duty=1,1,2|                          # ADSR: frames, level, rel
    inst bell vol=15,12,9,7,5,4,3,2,1 arp=12,0 pitch=0          # arp in semitones
    drum kick  n12 vol=15,12,8,4,0 arp=0,-2,-4,-6               # noise drum (or mP)
    drum tkick C4  vol=15,15,15,0 pitch=-20,-40,-60              # triangle kick (+ = up)
    pat verse ...                   # a pattern: tokens on the following lines
    song x bpm=140 rpb=4 swing=60 bar=16    # swing % or groove=3,2 ; bar = rows per bar
    0: @lead call verse x2 call verse +5 label=a ... goto=a
    1: echo=0,3,8                   # channel 1 = channel 0, 3 rows later, track volume 8

Stream tokens: NOTE[:rows][/glide][!frames][~]  (C#5:4/12 glides in, !6 releases after 6
frames, ~ slurs without restarting the envelope); rows are sticky (C5:2 D5 E5 = all 2);
r = rest (release), x = hard cut, drum names (kick:2), @inst, v0-v15 channel volume,
tv0-tv15 track volume, transpose=N, tempo=BPM, label=NAME, goto=NAME, [ ], | (bar line,
ignored), call NAME [xN] [+T|-T].

Usage: music.py songs.txt out.h [--bank N]
--bank N (MMC3): songs go to out.c in segment BANKN (extern in out.h, #define MUSIC_BANK N,
play with music_play_banked(MUSIC_BANK, song_x)); sfx stay static in out.h (home ROM).
"""
import re
import sys

NOTES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

API = """#ifndef RIGA8_SOUND_V2
#define RIGA8_SOUND_V2
void __fastcall__ snd_fade(u8 target, u8 frames); /* music volume -> target, 1 step per frames */
void __fastcall__ snd_volume(u8 v);   /* music volume 0-15 now (music_play sets 15) */
void __fastcall__ snd_duck(u8 v);     /* music volume limit while an sfx plays (15 = off) */
u8 music_busy(void);                  /* nonzero while the song still has data to play */
#endif"""


def note_index(tok):
    m = re.fullmatch(r"([A-G])([#b]?)(\d)", tok)
    if not m:
        raise ValueError(f"bad note {tok}")
    n = NOTES[m[1]] + {"": 0, "#": 1, "b": -1}[m[2]] + (int(m[3]) - 2) * 12
    if not 0 <= n < 72:
        raise ValueError(f"note {tok} outside C2..B7")
    return n


def stream(tokens):
    out = []
    for t in tokens:
        if t == "[":
            out.append(0xFD)
        elif t == "]":
            out.append(0xFE)
        elif t.startswith("@"):
            duty, vol, decay = (int(x) for x in t[1:].split(","))
            out += [0xE0, (duty << 6) | vol, decay]
        else:
            what, rows = t.split(":")
            rows = int(rows)
            assert 1 <= rows <= 255, t
            if what == "r":
                out += [0x50, rows]
            elif what[0] in "nm" and what[1:].isdigit():
                out += [int(what[1:]) | (0x10 if what[0] == "m" else 0), rows]
            else:
                out += [note_index(what), rows]
    out.append(0xFF)
    return out


def speed(bpm, rpb, fps):
    v = round(bpm * rpb / 60 / fps * 256)
    if not 1 <= v <= 255:
        raise ValueError(f"tempo {bpm}x{rpb} too fast for {fps} fps")
    return v


def song_rows(chans):
    """Length of each channel in rows (ignoring loops), for rhythm charts."""
    return {ch: sum(int(t.split(':')[1]) for t in toks if ':' in t) for ch, toks in chans.items()}


DEFS = ("inst", "drum", "pat")


def parse(text):
    items, cur = [], None
    for raw in text.splitlines():
        line = re.sub(r"(^|\s)#.*", "", raw).strip()   # keep sharps like C#5
        if not line:
            continue
        head = line.split()[0]
        if head in ("song", "sfx"):
            parts = line.split()
            kind, name = parts[0], parts[1]
            opts = dict(p.split("=") for p in parts[2:])
            cur = {"kind": kind, "name": name, "opts": opts, "chans": {}, "tokens": []}
            items.append(cur)
        elif head in DEFS:
            parts = line.rstrip("\\").split()
            if len(parts) < 2:
                raise ValueError(f"{head} needs a name: {raw}")
            cur = {"kind": head, "name": parts[1], "opts": {}, "chans": {}, "tokens": parts[2:]}
            items.append(cur)
        elif cur is None:
            raise ValueError(f"line outside a song: {raw}")
        elif cur["kind"] == "song":
            line = line.rstrip("\\").strip()
            m = re.match(r"^(\d):(.*)$", line)
            if m:
                cur["ch"] = int(m[1])
                line = m[2]
            cur["chans"].setdefault(cur["ch"], []).extend(line.split())
        else:
            cur["tokens"].extend(line.rstrip("\\").split())
    return items


# ---------------------------------------------------------------- v2
V1_TOKEN = re.compile(r"^(\[|\]|@\d+,\d+,\d+|(?:[A-G][#b]?\d|r|[nm]\d+):\d+)$")


def is_v1(it):
    toks = it["tokens"] if it["kind"] == "sfx" else [t for c in it["chans"].values() for t in c]
    allowed = {"ch"} if it["kind"] == "sfx" else {"bpm", "rpb"}
    return set(it["opts"]) <= allowed and all(V1_TOKEN.match(t) for t in toks) \
        and all(0 <= c <= 3 for c in it["chans"])


def parse_list(s, lo, hi, what):
    """'15,12,|10,9*2' -> (values, loop index or None)"""
    vals, loop = [], None
    for part in s.split(","):
        part = part.strip()
        if part == "|":
            loop = len(vals)
            continue
        if part.startswith("|"):
            loop = len(vals)
            part = part[1:]
        if part.endswith("|"):           # "2|" = loop from here too (common typo-friendly form)
            part = part[:-1]
            loop = len(vals)
        if not part:
            continue
        n = 1
        if "*" in part:
            part, n = part.split("*")
            n = int(n)
        v = int(part)
        if not lo <= v <= hi:
            raise ValueError(f"{what} value {v} outside {lo}..{hi}")
        vals += [v] * n
    if not vals:
        raise ValueError(f"empty {what} list")
    if loop is not None and loop >= len(vals):
        loop = None
    return vals, loop


class Inst:
    """An instrument: header + macros, position independent (offsets from its start)."""
    KEYS = {"vol", "duty", "arp", "pitch", "vib", "rel", "adsr"}

    def __init__(self, name, tokens):
        self.name = name
        self.macros = [None] * 4
        self.vib = (0, 0, 0)
        self.rel = 0
        for t in tokens:
            if "=" not in t:
                raise ValueError(f"inst {name}: bad field {t} (use key=value)")
            k, v = t.split("=", 1)
            if k not in self.KEYS:
                raise ValueError(f"inst {name}: unknown field {k}")
            if k == "vol":
                self.macros[0] = parse_list(v, 0, 15, "vol")
            elif k == "duty":
                self.macros[1] = parse_list(v, 0, 3, "duty")
            elif k == "arp":
                self.macros[2] = parse_list(v, -60, 60, "arp")
            elif k == "pitch":
                vals, loop = parse_list(v, -126, 126, "pitch")
                self.macros[3] = ([-x for x in vals], loop)     # + = up = shorter period
            elif k == "vib":
                d, dep, spd = (int(x) for x in v.split(","))
                if not (0 <= d <= 127 and 0 <= dep <= 15 and 0 <= spd <= 32):
                    raise ValueError(f"inst {name}: vib=delay(0-127),depth(0-15),speed(0-32)")
                self.vib = (d, dep, spd)
            elif k == "rel":
                self.rel = int(v)
            elif k == "adsr":
                p = [int(x) for x in v.split(",")]
                a, d, s, r = p[:4]
                peak = p[4] if len(p) > 4 else 15
                env = [round(peak * (i + 1) / a) for i in range(a)] if a else [peak]
                env += [round(peak - (peak - s) * (i + 1) / d) for i in range(d)]
                self.macros[0] = (env + [s], None)
                self.rel = r
        if self.macros[0] is None:
            self.macros[0] = ([15], None)

    def encode(self):
        """[vol, duty, arp, pitch macro offsets, vib delay, depth, speed, rel, vol0, duty0]
        + macros: values then $80,loop (loop) or $81 (end, the last value stays)"""
        body, offs = [], []
        vol0, duty0 = 15, 0xFF
        for i, m in enumerate(self.macros):
            if m is None:
                offs.append(0)
                continue
            vals, loop = m
            if i == 0:
                vol0 = vals[0]
            if i == 1:
                duty0 = vals[0]
            if loop is None and len(vals) == 1 and i < 2:   # constant volume / duty
                offs.append(0)
                continue
            if loop is None and i >= 2 and vals[-1] != 0:  # arp / pitch hold a non-zero value
                loop = len(vals) - 1
            start = 10 + len(body)
            offs.append(start)
            body += [v & 0xFF for v in vals]
            body += [0x81] if loop is None else [0x80, start + loop]
        data = offs + [self.vib[0], self.vib[1], self.vib[2], self.rel, vol0, duty0] + body
        if len(data) > 255:
            raise ValueError(f"inst {self.name} is longer than 255 bytes")
        return data


EVENT = re.compile(r"^(?P<what>[A-G][#b]?\d|r|x|[nm]\d+|[a-z_][a-z0-9_]*)(?::(?P<len>\d+))?"
                   r"(?P<fx>(?:/\d+|!\d+|~)*)$")


class Song:
    """Compiles one v2 song or sfx to bytes with symbolic references, then lays it out."""

    def __init__(self, lib, it):
        self.lib, self.it = lib, it
        self.kind = it["kind"]
        self.out = []              # ints, ("ref", sym), ("def", sym)
        self.insts, self.drums, self.pats, self.grooves = [], [], [], []
        o = it["opts"]
        self.rpb = int(o.get("rpb", 4))
        self.bpm = float(o.get("bpm", 120))
        if "groove" in o:
            self.groove = [float(x) for x in o["groove"].split(",")]
        elif "swing" in o:
            s = float(o["swing"])
            self.groove = [s, 100 - s]
        else:
            self.groove = [1.0]

    # symbols
    def inst_sym(self, name):
        if name not in self.lib["inst"]:
            raise ValueError(f"unknown instrument @{name}")
        if name not in self.insts:
            self.insts.append(name)
        return ("ref", "i:" + name)

    def groove_sym(self, bpm):
        g = (bpm, tuple(self.groove))
        if g not in self.grooves:
            self.grooves.append(g)
        return ("ref", f"g:{self.grooves.index(g)}")

    def groove_bytes(self, g):
        bpm, w = g
        w = [x * len(w) / sum(w) for x in w]
        out = [len(w)]
        for fps in (60, 50):
            base = bpm * self.rpb / 60 / fps * 256
            for x in w:
                v = round(base / x)
                if not 1 <= v <= 255:
                    raise ValueError(f"tempo {bpm} with rpb={self.rpb} too fast or slow at {fps} fps")
                out.append(v)
        return out

    # streams
    def events(self, toks, where, chan):
        """tokens -> list of ops: ('ev', kind, value, rows, fx) or ('b', [bytes/refs])"""
        ops, rows, i = [], self.rpb, 0
        drums = self.lib["drum"]
        while i < len(toks):
            t = toks[i]
            i += 1
            if t == "|":
                continue
            if t in "[]":
                if where == "pat":
                    raise ValueError("[ ] loops are not allowed inside a pattern (use call xN)")
                ops.append(("b", [0xFD if t == "[" else 0xFE], t))
                continue
            if t == "call":
                if where == "pat":
                    raise ValueError("a pattern can't call a pattern; call both from the channel")
                if self.kind == "sfx":
                    raise ValueError("sfx can't call patterns")
                name = toks[i]
                i += 1
                n, tr = 1, 0
                while i < len(toks) and re.fullmatch(r"x\d+|[+-]\d+", toks[i]):
                    if toks[i][0] == "x":
                        n = int(toks[i][1:])
                    else:
                        tr = int(toks[i])
                    i += 1
                if name not in self.lib["pat"]:
                    raise ValueError(f"unknown pattern {name}")
                if not 1 <= n <= 255:
                    raise ValueError(f"call {name} x{n}: 1-255 times")
                if name not in self.pats:
                    self.pats.append(name)
                ops.append(("b", [0xE7, ("ref", "p:" + name), n, tr & 0xFF], "call"))
                continue
            if t.startswith("@"):
                if re.fullmatch(r"@\d+,\d+,\d+", t):
                    duty, vol, decay = (int(x) for x in t[1:].split(","))
                    ops.append(("b", [0xE0, (duty << 6) | vol, decay], t))
                else:
                    ops.append(("b", [0xE1, self.inst_sym(t[1:])], t))
                continue
            m = re.fullmatch(r"(t?v)(\d+)", t)
            if m:
                v = int(m[2])
                if not 0 <= v <= 15:
                    raise ValueError(f"{t}: volume 0-15")
                ops.append(("b", [0xE3 if m[1] == "v" else 0xEB, v], t))
                continue
            if "=" in t:
                k, v = t.split("=", 1)
                if k == "transpose":
                    ops.append(("b", [0xE9, int(v) & 0xFF], t))
                elif k == "tempo":
                    if self.kind == "sfx":
                        raise ValueError("sfx can't change the tempo")
                    ops.append(("b", [0xEA, self.groove_sym(float(v))], t))
                elif k == "label":
                    if where == "pat":
                        raise ValueError("labels are not allowed inside patterns")
                    ops.append(("b", [("def", f"l{chan}:{v}")], t))
                elif k == "goto":
                    ops.append(("b", [0xE6, ("ref", f"l{chan}:{v}")], t))
                else:
                    raise ValueError(f"unknown command {t}")
                continue
            m = EVENT.match(t)
            if not m:
                raise ValueError(f"bad token {t}")
            what, fx = m["what"], m["fx"]
            if m["len"]:
                rows = int(m["len"])
            if not 1 <= rows <= 255:
                raise ValueError(f"{t}: 1-255 rows")
            if what in ("r", "x"):
                ops.append(("ev", "rest" if what == "r" else "cut", 0, rows, ""))
            elif re.fullmatch(r"[nm]\d+", what):
                v = int(what[1:])
                if v > 15:
                    raise ValueError(f"{t}: noise period 0-15")
                ops.append(("ev", "note", v | (0x10 if what[0] == "m" else 0), rows, fx))
            elif what[0].isupper():
                ops.append(("ev", "note", note_index(what), rows, fx))
            else:
                if what not in drums:
                    raise ValueError(f"unknown drum or token {t}")
                if self.kind == "sfx":
                    raise ValueError("sfx can't use drums; use @inst and a note")
                if what not in self.drums:
                    if len(self.drums) == 16:
                        raise ValueError("a song can use at most 16 drums")
                    self.drums.append(what)
                ops.append(("ev", "drum", self.drums.index(what), rows, fx))
        return ops

    @staticmethod
    def barrier(op):
        """after this op the default length the driver holds is unknown"""
        return op[0] == "b" and (op[2] in ("[", "]", "call") or
                                 (isinstance(op[1][0], tuple) and op[1][0][0] == "def"))

    def encode(self, ops, dlen):
        """ops -> bytes; dlen = known default length (None = unknown)"""
        out = []
        for k, op in enumerate(ops):
            if op[0] == "b":
                out += op[1]
                if self.barrier(op):
                    dlen = None
                continue
            _, kind, val, rows, fx = op
            for f in re.findall(r"/\d+|!\d+|~", fx):
                if f == "~":
                    out.append(0xEC)
                elif f[0] == "/":
                    out += [0xE4, min(255, int(f[1:]))]
                else:
                    out += [0xE5, min(255, int(f[1:]))]
            if rows != dlen:
                run = 0
                for o in ops[k:]:
                    if o[0] == "ev" and o[3] == rows:
                        run += 1
                    elif o[0] == "ev" or self.barrier(o):
                        break
                if run >= 3:
                    out += [0xE2, rows]
                    dlen = rows
            short = rows == dlen
            if kind == "note":
                out += [0x80 + val] if short else [val, rows]
            elif kind == "drum":
                out += [0x68 + val] if short else [0x58 + val, rows]
            else:
                b = 0x51 if kind == "rest" else 0x50
                out += [b + 2] if short else [b, rows]
        return out

    def chan_tokens(self, ch):
        toks = self.it["chans"][ch]
        if len(toks) == 1 and toks[0].startswith("echo="):
            src, delay, level = (int(x) for x in toks[0][5:].split(","))
            if src == ch or src not in self.it["chans"]:
                raise ValueError(f"echo: channel {src} has no music")
            return ["tv%d" % level, "x:%d" % delay] + self.chan_tokens(src)
        return toks

    def compile(self):
        it = self.it
        if self.kind == "sfx":
            ch = int(it["opts"]["ch"])
            body = self.encode(self.events(it["tokens"], "sfx", 4), 1) + [0xFF]
            head = [ch]
            chunks = [("s", body)]
        else:
            head = [0, 2]
            chunks = []
            for ch in range(4):
                if ch in it["chans"]:
                    head.append(("ref", f"c:{ch}"))
                    chunks.append((f"c:{ch}", self.encode(self.events(self.chan_tokens(ch), "chan", ch), 1) + [0xFF]))
                else:
                    head.append(0)
            head.append(self.groove_sym(self.bpm))
            head.append(("ref", "d:"))
            for p in self.pats:          # (patterns can't add patterns)
                ops = self.events(self.lib["pat"][p], "pat", None)
                lens = [o[3] for o in ops if o[0] == "ev"]
                dl = max(set(lens), key=lens.count) if lens else 1
                chunks.append(("p:" + p, [dl] + self.encode(ops, dl) + [0xE8]))
        for name in list(self.insts):
            chunks.append(("i:" + name, self.lib["inst"][name].encode()))
        if self.kind == "song":
            dt = []
            for d in self.drums:
                dt += [("ref", "di:" + d), self.lib["drum"][d][1]]
                chunks.append(("di:" + d, self.lib["drum"][d][0].encode()))
            chunks.append(("d:", dt))
            for i, g in enumerate(self.grooves):
                chunks.append((f"g:{i}", self.groove_bytes(g)))
        # layout
        syms, pos, flat = {}, 0, []
        for name, data in [(None, head)] + chunks:
            if name:
                syms[name] = pos
            for b in data:
                if isinstance(b, tuple) and b[0] == "def":
                    syms[b[1]] = pos
                    continue
                flat.append(b)
                pos += 2 if isinstance(b, tuple) else 1
        out = []
        for b in flat:
            if isinstance(b, tuple):
                if b[1] not in syms:
                    raise ValueError(f"undefined {b[1].split(':', 1)[1]}")
                v = syms[b[1]]
                out += [v & 0xFF, v >> 8]
            else:
                out.append(b & 0xFF)
        if len(out) > 0xFFFF:
            raise ValueError("song too big")
        return out


def library(items):
    lib = {"inst": {}, "drum": {}, "pat": {}}
    for it in items:
        if it["kind"] == "inst":
            lib["inst"][it["name"]] = Inst(it["name"], it["tokens"])
        elif it["kind"] == "drum":
            if not it["tokens"]:
                raise ValueError(f"drum {it['name']} needs a note (nP, mP or C4)")
            nt = it["tokens"][0]
            if re.fullmatch(r"[nm]\d+", nt):
                note = int(nt[1:]) | (0x10 if nt[0] == "m" else 0)
            else:
                note = note_index(nt)
            if re.fullmatch(r"[nm]\d+|r|x|t?v\d+", it["name"]) or not re.fullmatch(r"[a-z_][a-z0-9_]*", it["name"]):
                raise ValueError(f"drum name {it['name']}: lower case letters, not n12/m3/r/x/v5")
            lib["drum"][it["name"]] = (Inst(it["name"], it["tokens"][1:]), note)
        elif it["kind"] == "pat":
            lib["pat"][it["name"]] = it["tokens"]
    return lib


def compile_item(it, lib):
    """bytes of one song or sfx (v1 encoding when it only uses v1 notation)"""
    if is_v1(it):
        if it["kind"] == "song":
            bpm, rpb = int(it["opts"]["bpm"]), int(it["opts"].get("rpb", 4))
            body, offs = [], []
            for ch in range(4):
                if ch in it["chans"]:
                    offs.append(10 + len(body))
                    body += stream(it["chans"][ch])
                else:
                    offs.append(0)
            data = [speed(bpm, rpb, 60), speed(bpm, rpb, 50)]
            for o in offs:
                data += [o & 0xFF, o >> 8]
            return data + body
        return [int(it["opts"]["ch"])] + stream(it["tokens"])
    try:
        return Song(lib, it).compile()
    except ValueError as e:
        raise ValueError(f"{it['kind']} {it['name']}: {e}") from None


def emit(items, bank=None):
    out = ["/* generated by tools/music.py */"]
    banked = ["/* generated by tools/music.py */", '#include "riga8.h"',
              f'#pragma rodata-name ("BANK{bank}")']
    if bank is not None:
        out.append(f"#define MUSIC_BANK {bank}")
    lib = library(items)
    for it in items:
        if it["kind"] not in ("song", "sfx"):
            continue
        data = compile_item(it, lib)
        if it["kind"] == "song" and is_v1(it):
            rows = song_rows(it["chans"])
            out.append(f"/* rows per channel: {rows} */")
        elif it["kind"] == "song":
            out.append(f"/* sound v2 song, {len(data)} bytes */")
        body = f"{it['kind']}_{it['name']}[{len(data)}] = {{" + ",".join(str(b) for b in data) + "};"
        if bank is not None and it["kind"] == "song":
            out.append(f"extern const u8 {it['kind']}_{it['name']}[{len(data)}];")
            banked.append("const u8 " + body)
        else:
            out.append("static const u8 " + body)
    if any(not is_v1(it) for it in items if it["kind"] in ("song", "sfx")):
        out.append("#define MUSIC_V2 1  /* game.mk builds the full sound v2 driver */")
    out.append(API)
    if bank is None:
        return "\n".join(out) + "\n"
    return "\n".join(out) + "\n", "\n".join(banked) + "\n"


def compile_text(text):
    """{'song_x' / 'sfx_y': bytes} for tools (render_music.py, QA)"""
    items = parse(text)
    lib = library(items)
    return {f"{it['kind']}_{it['name']}": compile_item(it, lib) for it in items if it["kind"] in ("song", "sfx")}


if __name__ == "__main__":
    try:
        items = parse(open(sys.argv[1]).read())
        if len(sys.argv) > 4 and sys.argv[3] == "--bank":
            h, c = emit(items, int(sys.argv[4]))
            with open(sys.argv[2][:-2] + ".c", "w") as f:
                f.write(c)
        else:
            h = emit(items)
    except ValueError as e:
        sys.exit(f"{sys.argv[1]}: {e}")
    with open(sys.argv[2], "w") as f:
        f.write(h)
