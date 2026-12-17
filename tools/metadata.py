#!/usr/bin/env python3
"""riga8 game metadata for the console's cover browser (docs/METADATA.md).

Every game has games/NN-name/metadata.txt (and every TV channel tv/NAME/metadata.txt, with
`shelf: tv`: it ships to /tv, its card is built here like a game's) (name, tagline, genre, players, ... and a
description) and may have a hand-drawn docs/cover.png. This tool turns them, with the built
ROMs and the games' screenshots, into the SD card's /metadata/NES tree:

    metadata/NES/descr/<C>/<CRC>.txt          text (standard tags)
    metadata/NES/images/160/<C>/<CRC>.555     box art, RGB555
    metadata/NES/images/160/<C>/<CRC>.444     box art, RGB444
    metadata/NES/video/<C>/<CRC>.r8m          preview clip or slideshow (RIGA-8 extension)

<CRC> is the CRC-32 of the ROM without its 16-byte iNES header (%08X), <C> its first digit.

    metadata.py build OUT_DIR [--games NN-name ...] [--record]
        OUT_DIR/metadata/... for every game with a built ROM (games/NN-name/build/*.nes).
        --record records the preview from the ROM's attract mode with cynes; without it
        (or if recording fails) the preview is a slideshow of the game's screenshots.
    metadata.py check [--games ...]      validate every metadata.txt; non-zero exit on problems
    metadata.py show FILE [PNG]          decode a .555 / .444 / .r8m back to a PNG
    metadata.py covers PNG [--games ...] [--rom-shots]
        a contact sheet of the covers at full size and at 44x60, to look at

metadata.txt: "key: value" lines, then a blank line, then the description (a blank line
starts a new paragraph; lines inside a paragraph are joined). Besides the card's fields
it takes optional hints for this tool (never written to the card):

    cover-shot: docs/menu.png        the screenshot framed on the generated cover
    cover-shot: docs/overview.png#2  the 3rd 256x240 shot of a contact sheet
    cover-shot: frame 700 [SCRIPT]   captured from the ROM with cynes at frame 700
    clip: 900 [SCRIPT]               --record starts at frame 900 (default 1200)
    slides: docs/a.png docs/b.png    the slideshow's screenshots, in order

SCRIPT presses buttons like qa/harness/shoot.py: "60:START 61: 200:A 201:".
"""
import argparse
import colorsys
import glob
import os
import re
import struct
import sys
import zlib

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from chr import FONT, LATVIAN  # noqa: E402  the repository's 5x7 font and Latvian capitals

# ------------------------------------------------------------------ the formats (METADATA.md)
COVER_W, COVER_H, COVER_MAX_H = 160, 216, 224
PREVIEW_W, PREVIEW_H = 128, 120
THUMB_W, THUMB_H = 64, 60
MAX_FRAMES = 64
FLAG_XFADE = 1
NES_W, NES_H = 256, 240
HEADER = 16

FIELDS = ("name", "tagline", "tagline-lv", "genre", "players", "modes", "shelf", "year", "developer", "publisher", "rating",
          "ticker", "ticker-lv", "programme", "programme-lv")
# TV channels only: the hero's ticker band and the channel's line in PROGRAMMA, `|` between items. The firmware
# keeps up to this many bytes (UTF-8) of each and cuts the rest (riga8-fw pico_shared/riga8home.cpp TvText).
TV_TEXT_MAX = {"ticker": 199, "ticker-lv": 199, "programme": 239, "programme-lv": 239}
HINTS = ("cover-shot", "hero-shot", "clip", "slides")
# RĪGA-8 home screen (docs/CONSOLE.md): how two people play it, and the row the game sits in
MODES = ("solo", "coop", "versus", "turns", "cpu")
SHELVES = {"action": "ASA SIŽETA", "shooter": "ŠAUŠANA", "racing": "SACĪKSTES", "platform": "PLATFORMAS",
           "puzzle": "PUZLES", "table": "GALDA SPĒLES", "story": "STĀSTI", "party": "BALLĪTE",
           "music-quiz": "DZIESMAS UN VIKTORĪNAS",
           # TV channels (tv/NAME/): the TV row, never among the games (docs/CONSOLE.md)
           "tv": "TV"}
HERO_W, HERO_H = 256, 144
REQUIRED = ("name", "players", "genre", "developer")
NAME_W, NAME_LINES, TAGLINE_MAX = 24, 2, 48
DESC_MIN, DESC_MAX = 300, 1200
LATVIAN_LETTERS = "ĀČĒĢĪĶĻŅŠŪŽāčēģīķļņšūž"

RECORD_START, RECORD_SECONDS, RECORD_FPS = 1200, 4, 10
SLIDE_HOLD, MAX_SLIDES = 2.5, 8
# screenshots that make poor slides (text pages, credits, results)
SKIP_SLIDES = ("title", "credits", "howto", "legend", "result", "summary", "records", "card",
               "contact", "crosscheck", "boot", "intro", "overview", "scenes")

BUTTONS = {"A": 0x80, "B": 0x40, "SELECT": 0x20, "START": 0x10,
           "UP": 0x08, "DOWN": 0x04, "LEFT": 0x02, "RIGHT": 0x01}


def crc_of(rom):
    with open(rom, "rb") as f:
        data = f.read()
    return "%08X" % (zlib.crc32(data[HEADER:]) & 0xFFFFFFFF)


def pack16(img, bits):
    """width, height, then the pixels: RGB555 (bits 5) or RGB444 (bits 4), little endian."""
    img = img.convert("RGB")
    sh = 8 - bits
    raw = img.tobytes()
    px = [((raw[i] >> sh) << (2 * bits)) | ((raw[i + 1] >> sh) << bits) | (raw[i + 2] >> sh)
          for i in range(0, len(raw), 3)]
    return struct.pack("<HH", *img.size) + struct.pack(f"<{len(px)}H", *px)


def rgb555(img):
    return pack16(img, 5)[4:]


def unpack16(raw, w, h, bits):
    px = struct.unpack(f"<{w * h}H", raw[: w * h * 2])
    m, sh = (1 << bits) - 1, 8 - bits
    rep = (lambda v: (v << sh) | (v >> (bits - sh)))  # 31 -> 255, 15 -> 255
    im = Image.new("RGB", (w, h))
    im.putdata([(rep((v >> 2 * bits) & m), rep((v >> bits) & m), rep(v & m)) for v in px])
    return im


def write_r8m(path, thumb, frames, ticks, xfade):
    frames = frames[:MAX_FRAMES]
    hdr = struct.pack("<4sHHHHBBHH14s", b"R8M1", PREVIEW_W, PREVIEW_H, len(frames), ticks,
                      FLAG_XFADE if xfade else 0, 0, THUMB_W, THUMB_H, bytes(14))
    assert len(hdr) == 32
    with open(path, "wb") as f:
        f.write(hdr)
        f.write(rgb555(fit(thumb, THUMB_W, THUMB_H)))
        for fr in frames:
            f.write(rgb555(fit(fr, PREVIEW_W, PREVIEW_H)))
    return os.path.getsize(path)


def xml(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ------------------------------------------------------------------ images
def fit(img, w, h):
    """Crop to w:h around the centre, then scale. An exact 2x or 4x reduction is box
    filtered (keeps the pixel art clean), anything else Lanczos."""
    img = img.convert("RGB")
    sw, sh = img.size
    if sw * h != sh * w:
        if sw * h > sh * w:
            nw = sh * w // h
            img = img.crop(((sw - nw) // 2, 0, (sw - nw) // 2 + nw, sh))
        else:
            nh = sw * h // w
            img = img.crop((0, (sh - nh) // 2, sw, (sh - nh) // 2 + nh))
    sw, sh = img.size
    if (sw, sh) == (w, h):
        return img
    if sw % w == 0 and sh % h == 0 and sw // w == sh // h:
        return img.reduce(sw // w)
    return img.resize((w, h), Image.LANCZOS)


def split_sheet(img):
    """A contact sheet of 256x240 shots with even gaps -> the shots. Anything else -> [img]."""
    w, h = img.size

    def tiles(total, size):
        for gap in range(0, 33):
            for n in range(1, 9):
                if n * size + (n - 1) * gap == total:
                    return n, gap
        return None

    tx, ty = tiles(w, NES_W), tiles(h, NES_H)
    if not tx or not ty or (tx[0] == 1 and ty[0] == 1):
        return [img]
    out = []
    for j in range(ty[0]):
        for i in range(tx[0]):
            x, y = i * (NES_W + tx[1]), j * (NES_H + ty[1])
            tile = img.crop((x, y, x + NES_W, y + NES_H))
            if tile.convert("L").getextrema()[1] > 8:  # skip empty cells
                out.append(tile)
    return out


def open_shot(p):
    img = Image.open(p).convert("RGB")
    if img.size == (2 * NES_W, 2 * NES_H):
        img = img.reduce(2)  # 2x capture
    if img.size == (NES_W, NES_H - 16):  # the visible 224 rows only: pad back to 240
        full = Image.new("RGB", (NES_W, NES_H))
        full.paste(img, (0, 8))
        img = full
    return img


def nes_shots(path):
    """The 256x240 screenshots in a file (one, or the cells of a contact sheet)."""
    try:
        return [s for s in split_sheet(open_shot(path)) if s.size == (NES_W, NES_H)]
    except OSError:
        return []


def moving(frames):
    """Fraction of the clip's pixels that change at some point (0 = a still picture)."""
    from PIL import ImageChops
    first, changed = frames[0].convert("L"), Image.new("L", frames[0].size, 0)
    for fr in frames[1:]:
        changed = ImageChops.lighter(changed, ImageChops.difference(first, fr.convert("L")).point(lambda v: 255 if v > 24 else 0))
    return sum(changed.histogram()[255:]) / (changed.size[0] * changed.size[1])


def run_rom(rom, frames, script=""):
    """Run a ROM in cynes from power-on; return {frame: Image} for the frames asked for."""
    from cynes import NES  # imported here: only recording and ROM captures need it
    events = {}
    for tok in script.split():
        f, what = tok.split(":", 1)
        events[int(f)] = sum(BUTTONS[b] for b in what.split("+") if b)
    want, out, pad = set(frames), {}, 0
    nes = NES(rom)
    for f in range(max(frames) + 1):
        pad = events.get(f, pad)
        nes.controller = pad
        fb = nes.step(1)
        if f in want:
            out[f] = Image.fromarray(fb).convert("RGB")
        if nes.has_crashed:
            raise RuntimeError(f"crashed at frame {f}")
    return out


# ------------------------------------------------------------------ metadata.txt
def parse_meta(path):
    """-> (fields, description, problems). Description paragraphs joined with a blank line."""
    meta, problems = {}, []
    with open(path, encoding="utf-8") as f:
        lines = f.read().replace("\r\n", "\n").split("\n")
    i = 0
    while i < len(lines) and lines[i].strip():
        m = re.match(r"([A-Za-z-]+)\s*:\s*(.*)$", lines[i])
        if not m:
            problems.append(f"line {i + 1}: not 'key: value' (the description starts after a blank line)")
        else:
            k = m.group(1).lower()
            if k not in FIELDS and k not in HINTS:
                problems.append(f"line {i + 1}: unknown key '{k}'")
            if k in meta:
                problems.append(f"line {i + 1}: '{k}' given twice")
            meta[k] = m.group(2).strip()
        i += 1
    texts, paras, cur = {}, [], []
    lang = "en"
    for ln in lines[i:] + [""]:
        if ln.strip().lower() in ("[lv]", "[en]"):
            if cur:
                paras.append(" ".join(cur))
                cur = []
            if paras:
                texts[lang] = "\n\n".join(paras)
            lang, paras = ln.strip().lower()[1:-1], []
            continue
        if ln.strip():
            cur.append(ln.strip())
        elif cur:
            paras.append(" ".join(cur))
            cur = []
    if paras:
        texts[lang] = "\n\n".join(paras)
    meta["_desc_lv"] = texts.get("lv", "")
    return meta, texts.get("en", ""), problems


def wrap(text, width):
    lines, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    if cur:
        lines.append(cur)
    return lines


def drawable(ch):
    return " " <= ch <= "~" or ch in LATVIAN_LETTERS


def check_game(gdir):
    path = os.path.join(gdir, "metadata.txt")
    if not os.path.exists(path):
        return ["no metadata.txt"]
    meta, desc, problems = parse_meta(path)
    for k in REQUIRED:
        if not meta.get(k):
            problems.append(f"'{k}' is missing")
    desc_lv = meta.pop("_desc_lv", "")
    for k, v in list(meta.items()) + [("description", desc), ("description [lv]", desc_lv)]:
        bad = sorted({c for c in v if not drawable(c) and c != "\n"})
        if bad:
            problems.append(f"{k}: the console font cannot draw " + " ".join(f"'{c}' (U+{ord(c):04X})" for c in bad))
    name = meta.get("name", "")
    if name and (len(wrap(name, NAME_W)) > NAME_LINES or max(len(w) for w in name.split()) > NAME_W):
        problems.append(f"name: does not fit {NAME_LINES} lines of {NAME_W} characters")
    # the card wraps the tagline at word breaks into 2 lines of 24 (the console cuts the rest)
    for tk in ("tagline", "tagline-lv"):
        tag = meta.get(tk, "")
        if tag and (len(tag) > TAGLINE_MAX or len(wrap(tag, NAME_W)) > 2):
            problems.append(f"{tk}: wraps to {len(wrap(tag, NAME_W))} lines of {NAME_W} on the card, at most 2: "
                            + " / ".join(wrap(tag, NAME_W)))
    for k, cap in TV_TEXT_MAX.items():
        v = meta.get(k, "")
        if v and meta.get("shelf") != "tv":
            problems.append(f"{k}: only TV channels (shelf: tv) have one")
        if len(v.encode("utf-8")) > cap:
            problems.append(f"{k}: {len(v.encode('utf-8'))} bytes, the console keeps {cap}")
        # PROGRAMMA shows it on 2 lines of 36, '|' drawn as " - " (riga8home.cpp guideRow)
        if v and k.startswith("programme") and len(wrap(v.replace("|", " - "), 36)) > 2:
            problems.append(f"{k}: wraps to {len(wrap(v.replace('|', ' - '), 36))} lines of 36 in PROGRAMMA, at most 2")
    modes = meta.get("modes", "").split()
    bad_modes = [m for m in modes if m not in MODES]
    if bad_modes:
        problems.append(f"modes: unknown {' '.join(bad_modes)} (use {', '.join(MODES)})")
    if meta.get("players", "1") != "1" and modes and not set(modes) & {"coop", "versus", "turns"}:
        problems.append("modes: a game for more than 1 player needs coop, versus or turns")
    if meta.get("shelf") and meta["shelf"] not in SHELVES:
        problems.append(f"shelf: '{meta['shelf']}' is not one of {', '.join(SHELVES)}")
    if meta.get("players") and not re.fullmatch(r"[1-8](-[1-8])?", meta["players"]):
        problems.append(f"players: '{meta['players']}' should look like 1, 1-2 or 1-4")
    if meta.get("year") and not re.fullmatch(r"(19|20)\d\d", meta["year"]):
        problems.append(f"year: '{meta['year']}' is not a year")
    if meta.get("rating"):
        try:
            if not 0 <= float(meta["rating"]) <= 1:
                raise ValueError
        except ValueError:
            problems.append("rating: a number from 0.0 to 1.0 (and none for our own games)")
    if not DESC_MIN <= len(desc) <= DESC_MAX:
        problems.append(f"description: {len(desc)} characters, write {DESC_MIN}-{DESC_MAX}")
    if desc_lv and not DESC_MIN <= len(desc_lv) <= DESC_MAX:
        problems.append(f"description [lv]: {len(desc_lv)} characters, write {DESC_MIN}-{DESC_MAX}")
    if re.search(r"\*\*|`|\]\(|^#|^\s*[-*] ", desc, re.M):
        problems.append("description: plain text only (no Markdown)")
    for k in ("cover-shot", "hero-shot", "slides"):
        for p in meta.get(k, "").split():
            p = p.split("#")[0].split("@")[0]
            if k in ("cover-shot", "hero-shot") and p == "frame":
                break
            if not os.path.exists(os.path.join(gdir, p)):
                problems.append(f"{k}: {p} not found")
    cover = os.path.join(gdir, "docs", "cover.png")
    if os.path.exists(cover):
        w, h = Image.open(cover).size
        if w < COVER_W or h * COVER_W > COVER_MAX_H * w or h < w:
            problems.append(f"docs/cover.png: {w}x{h}, draw it 160 px wide (or a multiple), portrait, up to 224 tall")
    return problems


# ------------------------------------------------------------------ the game's pictures
def game_shots(gdir):
    """Every 256x240 screenshot of a game as (name, image): README order first, then docs/,
    docs/*/, dist/ and artifacts/screenshots/ (sorted)."""
    paths = []
    readme = os.path.join(gdir, "README.md")
    if os.path.exists(readme):
        text = open(readme, encoding="utf-8").read()
        paths += [os.path.join(gdir, m) for m in re.findall(r"!\[[^]]*\]\(([^)\s]+\.png)\)", text)]
    for pat in ("docs/*.png", "docs/*/*.png", "dist/*.png", "artifacts/screenshots/cynes/*.png"):
        paths += sorted(glob.glob(os.path.join(gdir, pat)))
    seen, out = set(), []
    for p in paths:
        p = os.path.normpath(p)
        if p in seen or not os.path.exists(p) or os.path.basename(p) == "cover.png":
            continue
        seen.add(p)
        for i, s in enumerate(nes_shots(p)):
            out.append((os.path.relpath(p, gdir) + (f"#{i}" if i else ""), s))
    return out


def pick(gdir, spec, rom):
    """A 'cover-shot' hint -> an image."""
    if spec.startswith("frame"):
        parts = spec.split(None, 2)
        if not rom:
            return None
        f = int(parts[1])
        return run_rom(rom, [f], parts[2] if len(parts) > 2 else "")[f]
    p, _, n = spec.partition("#")
    shots = nes_shots(os.path.join(gdir, p))
    return shots[int(n or 0)] if shots else None


def named_title(shots):
    """docs/title.png, else a screenshot named *title*, else None."""
    for n, s in shots:
        if n == "docs/title.png":
            return s
    return next((s for n, s in shots if "title" in os.path.basename(n).lower()), None)


def title_shot(gdir, meta, shots, rom):
    """The picture for the generated cover: the cover-shot hint, else the title screen."""
    if meta.get("cover-shot"):
        try:
            img = pick(gdir, meta["cover-shot"], rom)
        except Exception as e:  # noqa: BLE001  (no cynes, a crash): the default picture
            print(f"  {os.path.basename(gdir)}: cover-shot {meta['cover-shot']}: {e}")
            img = None
        if img is not None:
            return img
    if named_title(shots) is not None:
        return named_title(shots)
    if shots:
        return shots[0][1]
    if rom:
        try:
            return run_rom(rom, [600])[600]
        except Exception as e:  # noqa: BLE001
            print(f"  {os.path.basename(gdir)}: no screenshot and no capture ({e})")
    return None


def slides(gdir, meta, shots, title):
    if meta.get("slides"):
        out = []
        for spec in meta["slides"].split():
            img = pick(gdir, spec, None)
            if img is None:
                print(f"  {os.path.basename(gdir)}: slides: no 256x240 screenshot in {spec}")
            else:
                out.append(img)
        return out
    keep = [s for n, s in shots if not any(k in os.path.basename(n).lower() for k in SKIP_SLIDES)]
    if len(keep) < 3:  # few plain shots: take the cells of contact sheets as well
        keep += [s for n, s in shots if not any(k in os.path.basename(n).lower() for k in SKIP_SLIDES[:-2])
                 and all(s is not k for k in keep)]
    frames = ([title] if title is not None else []) + keep[: MAX_SLIDES - 1]
    return frames


# ------------------------------------------------------------------ the generated cover
def glyph(ch):
    """A character of the repository's font as rows of '#'/'.', with the Latvian marks put
    above (macron, caron) or below (cedilla) the full 7-row letter: (rows, top) where top
    is how many rows sit above the cap line."""
    up = ch.upper()
    if up in FONT:
        return FONT[up], 0
    for lv, base, mark in LATVIAN:
        if lv == up:
            g = FONT[base]
            if mark == "macron":
                return [".###.", "....."] + g, 2
            if mark == "caron":
                return [".#.#.", "..#..", "....."] + g, 3
            return g + [".....", "..#.."], 0
    return FONT["?"], 0


def text_mask(text, sx, sy, gap=1):
    """1-bit mask of a line of text at sx x sy pixels per font pixel; (mask, cap_top_y)."""
    gl = [glyph(c) for c in text]
    top = max(t for _, t in gl)
    bottom = max(len(r) - t for r, t in gl)
    adv = 5 * sx + gap * sx
    w = len(text) * adv - gap * sx
    m = Image.new("1", (w, (top + bottom) * sy), 0)
    d = ImageDraw.Draw(m)
    for i, (rows, t) in enumerate(gl):
        for y, row in enumerate(rows):
            for x, c in enumerate(row):
                if c == "#":
                    X, Y = i * adv + x * sx, (top - t + y) * sy
                    d.rectangle((X, Y, X + sx - 1, Y + sy - 1), fill=1)
    return m, top * sy


def dilate(mask, r):
    from PIL import ImageFilter
    return mask.convert("L").filter(ImageFilter.MaxFilter(2 * r + 1)).point(lambda v: 255 if v else 0).convert("1")


def palette_of(img):
    """(accent, second) colours: the most frequent clearly coloured colours of a screenshot."""
    if img is None:
        return (200, 40, 40), (40, 60, 160)
    q = img.convert("RGB").resize((64, 60)).quantize(16, method=Image.MEDIANCUT)
    pal = q.getpalette()
    cols = []
    for count, idx in sorted(q.getcolors(), reverse=True):
        r, g, b = pal[idx * 3: idx * 3 + 3]
        h, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
        if 0.15 < l < 0.85 and s > 0.35:
            cols.append((count * (0.5 + s), (r, g, b), h))
    cols.sort(reverse=True)
    if not cols:
        return (150, 40, 40), (40, 40, 120)
    acc = cols[0]
    sec = next((c for c in cols[1:] if min(abs(c[2] - acc[2]), 1 - abs(c[2] - acc[2])) > 0.12), None)
    return acc[1], (sec[1] if sec else acc[1])


def shade(rgb, light, sat=None):
    h, l, s = colorsys.rgb_to_hls(*(v / 255 for v in rgb))
    r, g, b = colorsys.hls_to_rgb(h, light, s if sat is None else sat)
    return tuple(int(v * 255 + 0.5) for v in (r, g, b))


SCALES = ((4, 5), (3, 4), (3, 3), (2, 3), (2, 2), (1, 2), (1, 1))


def splits(words, n):
    """Every way to break the words into n lines."""
    if n == 1:
        yield [" ".join(words)]
        return
    for i in range(1, len(words) - n + 2):
        for rest in splits(words[i:], n - 1):
            yield [" ".join(words[:i])] + rest


def layout_title(name, width, max_h):
    """Line breaks and a font scale per line: the smallest letters as big as possible, then
    as much lettering as possible -> [(mask, cap_top)], gap, scales."""
    words, best = name.split(), None
    for n in range(1, min(3, len(words)) + 1):
        for lines in splits(words, n):
            scales = []
            for ln in lines:
                sc = next(((sx, sy) for sx, sy in SCALES if len(ln) * 6 * sx - sx <= width), None)
                if sc is None:
                    break
                scales.append(sc)
            else:
                # lines may differ by one size step at most (a logo, not a ransom note)
                low = min(sy for _, sy in scales)
                scales = [next(c for c in SCALES if c[1] <= low + 1 and c[0] <= sc[0]) for sc in scales]
                while True:
                    masks = [text_mask(ln, sx, sy) for ln, (sx, sy) in zip(lines, scales)]
                    gap = 2 * min(sy for _, sy in scales)
                    h = sum(m.size[1] for m, _ in masks) + gap * (n - 1)
                    if h <= max_h:
                        break
                    i = max(range(n), key=lambda k: scales[k][1])  # shrink the biggest line
                    k = SCALES.index(scales[i])
                    if k + 1 == len(SCALES):
                        break
                    scales[i] = SCALES[k + 1]
                if h > max_h:
                    continue
                score = (min(sy for _, sy in scales), min(sx for sx, _ in scales),
                         sum(len(ln.replace(" ", "")) * sx * sy for ln, (sx, sy) in zip(lines, scales)), -n)
                if best is None or score > best[0]:
                    best = (score, masks, gap, scales)
    if best is None:
        raise ValueError(f"title '{name}' does not fit")
    return best[1:]


def compose_cover(name, shot):
    W, H = COVER_W, COVER_H
    acc, sec = palette_of(shot)
    cover = Image.new("RGB", (W, H))
    px = cover.load()
    top, bot = shade(acc, 0.34, 0.75), shade(acc, 0.07, 0.6)
    stripe = shade(sec, 0.42, 0.7)
    for y in range(H):
        t = y / (H - 1)
        base = tuple(int(top[i] * (1 - t) + bot[i] * t) for i in range(3))
        hi = tuple(int(base[i] * 0.72 + stripe[i] * 0.28) for i in range(3))
        for x in range(W):
            px[x, y] = hi if (x + y) % 12 < 4 else base  # diagonal stripes
    d = ImageDraw.Draw(cover)

    band_h = 16
    d.rectangle((0, H - band_h, W - 1, H - 1), fill=(12, 10, 16))
    d.line((0, H - band_h, W - 1, H - band_h), fill=shade(acc, 0.6, 0.8))
    d.rectangle((0, 0, W - 1, H - band_h - 1), outline=shade(acc, 0.62, 0.85))
    d.rectangle((1, 1, W - 2, H - band_h - 2), outline=(12, 10, 16))

    # the picture: the screenshot's visible area (rows 8-231, columns 8-247) at half size
    pic = None
    if shot is not None:
        pic = shot.crop((8, 8, 248, 232)).reduce(2)  # 120 x 112
    masks, gap, _ = layout_title(name, W - 12, 78 if pic else 150)
    title_h = sum(m.size[1] for m, _ in masks) + gap * (len(masks) - 1)
    area_top, area_bot = 4, H - band_h - 4
    pic_h = 0
    if pic:
        room = area_bot - area_top - title_h - 6 - 8  # frame and spacing
        if room < pic.size[1]:
            s = max(room, 80) / pic.size[1]
            pic = pic.resize((int(pic.size[0] * s), int(pic.size[1] * s)), Image.LANCZOS)
        pic_h = pic.size[1] + 6
    free = area_bot - area_top - title_h - pic_h
    ty = area_top + max(2, free // 3) if pic else area_top + free // 2
    # title: gradient fill, dark outline, drop shadow
    fill_top, fill_bot = (255, 252, 214), shade(sec if sec != acc else acc, 0.72, 1.0)
    ink = (14, 10, 20)
    y = ty
    for m, _ in masks:
        mw, mh = m.size
        x = (W - mw) // 2
        out = dilate(m, 2)
        shadow = Image.new("RGB", out.size, ink)
        cover.paste(shadow, (x + 2, y + 3), out)
        cover.paste(shadow, (x, y), out)
        grad = Image.new("RGB", (mw, mh))
        gp = grad.load()
        for yy in range(mh):
            t = yy / max(1, mh - 1)
            c = tuple(int(fill_top[i] * (1 - t) + fill_bot[i] * t) for i in range(3))
            for xx in range(mw):
                gp[xx, yy] = c
        cover.paste(grad, (x, y), m)
        y += mh + gap
    if pic:
        pw, ph = pic.size
        py = y - gap + max(4, (area_bot - (y - gap) - pic_h) // 2) + 3
        px0 = (W - pw) // 2
        d.rectangle((px0 - 3 + 3, py - 3 + 3, px0 + pw + 2 + 3, py + ph + 2 + 3), fill=ink)  # shadow
        d.rectangle((px0 - 3, py - 3, px0 + pw + 2, py + ph + 2), fill=ink)
        d.rectangle((px0 - 2, py - 2, px0 + pw + 1, py + ph + 1), fill=(240, 236, 220))
        d.rectangle((px0 - 1, py - 1, px0 + pw, py + ph), fill=ink)
        cover.paste(pic, (px0, py))
    # the band: a RIGA-8 badge and MAKE RIGA
    badge, _ = text_mask("RĪGA-8", 1, 1)
    bw, bh = badge.size
    by = H - band_h + (band_h - bh) // 2 + 1
    d.rectangle((3, H - band_h + 3, 3 + bw + 5, H - 3), fill=(200, 24, 40))
    cover.paste(Image.new("RGB", badge.size, (255, 255, 255)), (6, by), badge)
    mr, _ = text_mask("MAKE RIGA", 1, 1)
    cover.paste(Image.new("RGB", mr.size, (200, 196, 210)), (W - mr.size[0] - 5, by), mr)
    return cover


def cover_for(gdir, name, shot):
    hand = os.path.join(gdir, "docs", "cover.png")
    if os.path.exists(hand):
        img = Image.open(hand).convert("RGB")
        w, h = img.size
        nh = round(h * COVER_W / w)
        img = img.reduce(w // COVER_W) if w % COVER_W == 0 and h % (w // COVER_W) == 0 else \
            img.resize((COVER_W, nh), Image.LANCZOS)
        if img.size[1] > COVER_MAX_H:
            y0 = (img.size[1] - COVER_MAX_H) // 2
            img = img.crop((0, y0, COVER_W, y0 + COVER_MAX_H))
        return img, "hand-drawn"
    return compose_cover(name, shot), "generated"


# ------------------------------------------------------------------ commands
def game_dirs(names):
    """games/NN-name, then the TV channels tv/NAME (a channel is a game folder that ships to /tv)."""
    all_dirs = sorted(d for d in glob.glob(os.path.join(ROOT, "games", "[0-9]*")) if os.path.isdir(d))
    all_dirs += sorted(d for d in glob.glob(os.path.join(ROOT, "tv", "*")) if os.path.isdir(d))
    if not names:
        return all_dirs
    by = {os.path.basename(d): d for d in all_dirs}
    missing = [n for n in names if n not in by]
    if missing:
        sys.exit("no such game: " + " ".join(missing))
    return [by[n] for n in names]


def find_rom(gdir):
    roms = glob.glob(os.path.join(gdir, "build", "*.nes"))
    return roms[0] if len(roms) == 1 else None, len(roms)


def descr_text(meta, desc):
    out = []
    for k in ("name", "tagline", "genre", "players"):
        if meta.get(k):
            out.append(f"<{k}>{xml(meta[k])}</{k}>")
    # RĪGA-8 extensions (the firmware ignores what it does not know; docs/CONSOLE.md)
    for k, tag in (("tagline-lv", "tagline_lv"), ("modes", "modes"), ("shelf", "shelf"), ("ticker", "ticker"),
                   ("ticker-lv", "ticker_lv"), ("programme", "programme"), ("programme-lv", "programme_lv")):
        if meta.get(k):
            out.append(f"<{tag}>{xml(meta[k])}</{tag}>")
    if meta.get("year"):
        out.append(f"<releasedate>{meta['year']}0101T000000</releasedate>")
    for k in ("developer", "publisher", "rating"):
        if meta.get(k):
            out.append(f"<{k}>{xml(meta[k])}</{k}>")
    out.append(f"<desc>{xml(desc)}</desc>")
    if meta.get("_desc_lv"):
        out.append(f"<desc_lv>{xml(meta['_desc_lv'])}</desc_lv>")
    return "\n".join(out) + "\n"


def hero_for(gdir, meta, shots, title, rom):
    """The home screen's hero picture, HERO_W x HERO_H: the 'hero-shot' hint (a picture as in
    cover-shot, then '@Y' for its top row), else the first gameplay slide, else the title."""
    spec = meta.get("hero-shot", "")
    img, top = None, None
    if spec:
        pic, _, y = spec.partition("@")
        try:
            img = pick(gdir, pic.strip(), rom)
            top = int(y) if y.strip() else None
        except Exception as e:  # noqa: BLE001
            print(f"  {os.path.basename(gdir)}: hero-shot {spec}: {e}")
    if img is None:
        s = slides(gdir, meta, shots, title)
        img = s[1] if len(s) > 1 else (s[0] if s else title)
    if img is None:
        return None
    img = img.convert("RGB")
    if img.size != (NES_W, NES_H):
        img = fit(img, NES_W, NES_H)
    if top is None:
        top = (NES_H - HERO_H) // 2
    top = max(8, min(top, 232 - HERO_H))  # rows 0-7 and 232-239 are often HUD or not drawn
    return img.crop((0, top, HERO_W, top + HERO_H))


def cmd_build(a):
    out_root = os.path.join(a.out, "metadata", "NES")
    total, done, failed = 0, 0, 0
    for gdir in game_dirs(a.games):
        slug = os.path.basename(gdir)
        rom, n = find_rom(gdir)
        if not rom:
            print(f"{slug}: skipped ({'no ROM in build/, run make' if n == 0 else f'{n} ROMs in build/'})")
            failed += bool(a.games)
            continue
        problems = check_game(gdir)
        if problems:
            print(f"{slug}: skipped, metadata.txt has problems (metadata.py check)")
            failed += 1
            continue
        meta, desc, _ = parse_meta(os.path.join(gdir, "metadata.txt"))
        crc = crc_of(rom)
        c = crc[0]
        paths = {k: os.path.join(out_root, sub, c, crc + ext) for k, sub, ext in
                 (("txt", "descr", ".txt"), ("555", "images/160", ".555"),
                  ("444", "images/160", ".444"), ("r8m", "video", ".r8m"),
                  ("hero", "images/hero", ".555"))}
        for p in paths.values():
            os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(paths["txt"], "w", encoding="utf-8", newline="\n") as f:
            f.write(descr_text(meta, desc))
        shots = game_shots(gdir)
        title = title_shot(gdir, meta, shots, rom)
        cover, how = cover_for(gdir, meta["name"], title)
        hero = hero_for(gdir, meta, shots, title, rom)
        if hero is not None:
            with open(paths["hero"], "wb") as f:
                f.write(pack16(hero, 5))
        for k in ("555", "444"):
            with open(paths[k], "wb") as f:
                f.write(pack16(cover, int(k[0])))
        clip, kind = [], "slideshow"
        if a.record:
            spec = meta.get("clip", "").split(None, 1)
            start = int(spec[0]) if spec else RECORD_START
            step = round(60 / RECORD_FPS)
            want = [start + i * step for i in range(RECORD_SECONDS * RECORD_FPS)]
            try:
                got = run_rom(rom, want, spec[1] if len(spec) > 1 else "")
                clip, kind = [got[f] for f in want], "clip"
                if moving(clip) < 0.02:
                    print(f"  {slug}: the recording hardly moves, slideshow instead (set 'clip:' in metadata.txt)")
                    clip, kind = [], "slideshow"
            except Exception as e:  # noqa: BLE001  (no cynes, a crash): fall back to the slideshow
                print(f"  {slug}: recording failed ({e}), slideshow instead")
        if clip:
            frames, ticks, xfade = clip, round(60 / RECORD_FPS), False
        else:
            frames, ticks, xfade = slides(gdir, meta, shots, named_title(shots) or title), round(SLIDE_HOLD * 60), True
        size = os.path.getsize(paths["txt"]) + 2 * os.path.getsize(paths["555"])
        thumb = named_title(shots) or title or (frames[0] if frames else cover)
        size += write_r8m(paths["r8m"], thumb, frames, ticks, xfade)
        total += size
        done += 1
        print(f"{slug}: {crc}  cover {how}, preview {kind} ({len(frames)} frames), {size // 1024} KB")
    print(f"{done} games, {total // 1024} KB in {out_root}")
    return 1 if failed or not done else 0


def cmd_check(a):
    bad = 0
    dirs = game_dirs(a.games)
    for gdir in dirs:
        for p in check_game(gdir):
            print(f"{os.path.basename(gdir)}/metadata.txt: {p}")
            bad += 1
    print(f"{len(dirs)} games checked, {bad} problem{'s' if bad != 1 else ''}")
    return 1 if bad else 0


def read_any(path):
    """.555 / .444 -> [image]; .r8m -> [thumbnail, frames...] and a header line."""
    raw = open(path, "rb").read()
    if raw[:4] == b"R8M1":
        _, pw, ph, nf, ticks, flags, _, tw, th, _ = struct.unpack("<4sHHHHBBHH14s", raw[:32])
        info = f"R8M1 preview {pw}x{ph} x{nf} @ {ticks}/60 s{' xfade' if flags & 1 else ''}, thumb {tw}x{th}"
        imgs, o = [unpack16(raw[32:], tw, th, 5)], 32 + tw * th * 2
        for _ in range(nf):
            imgs.append(unpack16(raw[o:], pw, ph, 5))
            o += pw * ph * 2
        if o != len(raw):
            info += f"  ({len(raw) - o} bytes left over!)"
        return imgs, info
    w, h = struct.unpack("<HH", raw[:4])
    bits = 4 if path.lower().endswith(".444") else 5
    info = f"{w}x{h} RGB{'444' if bits == 4 else '555'}"
    if len(raw) != 4 + w * h * 2:
        info += f"  (size {len(raw)}, expected {4 + w * h * 2}!)"
    return [unpack16(raw[4:], w, h, bits)], info


def cmd_show(a):
    imgs, info = read_any(a.file)
    print(info)
    png = a.png or a.file + ".png"
    if len(imgs) == 1:
        imgs[0].save(png)
    else:
        t, rest = imgs[0], imgs[1:]
        pw, ph = rest[0].size if rest else (0, 0)
        cols = min(len(rest), 8)
        sheet = Image.new("RGB", (t.size[0] + 4 + cols * (pw + 4), max(t.size[1], ((len(rest) + 7) // 8) * (ph + 4))), (20, 10, 40))
        sheet.paste(t, (0, 0))
        for i, im in enumerate(rest):
            sheet.paste(im, (t.size[0] + 4 + (i % 8) * (pw + 4), (i // 8) * (ph + 4)))
        sheet.save(png)
    print("->", png)
    return 0


def cmd_covers(a):
    """Contact sheet of every game's cover, full size and at 44x60 (what the strip shows)."""
    tiles = []
    for gdir in game_dirs(a.games):
        meta, _, _ = parse_meta(os.path.join(gdir, "metadata.txt"))
        rom = find_rom(gdir)[0] if a.rom_shots else None
        shot = title_shot(gdir, meta, game_shots(gdir), rom)
        tiles.append(cover_for(gdir, meta.get("name", os.path.basename(gdir)), shot)[0])
    cols = 7
    rows = (len(tiles) + cols - 1) // cols
    cw, ch = COVER_W + 8, COVER_MAX_H + 8 + 68
    sheet = Image.new("RGB", (cols * cw, rows * ch), (36, 36, 44))
    for i, t in enumerate(tiles):
        x, y = (i % cols) * cw + 4, (i // cols) * ch + 4
        sheet.paste(t, (x, y))
        sheet.paste(t.resize((44, 60), Image.LANCZOS), (x, y + COVER_MAX_H + 4))
        sheet.paste(t.resize((44, 60), Image.LANCZOS).resize((88, 120), Image.NEAREST).crop((0, 0, 88, 60)),
                    (x + 60, y + COVER_MAX_H + 4))
    sheet.save(a.png)
    print("->", a.png)
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="the SD card's metadata/ tree from the built ROMs")
    b.add_argument("out")
    b.add_argument("--games", nargs="*")
    b.add_argument("--record", action="store_true", help="record the preview from the attract mode (cynes)")
    c = sub.add_parser("check", help="validate every game's metadata.txt")
    c.add_argument("--games", nargs="*")
    s = sub.add_parser("show", help="decode a .555 / .444 / .r8m to PNG")
    s.add_argument("file")
    s.add_argument("png", nargs="?")
    v = sub.add_parser("covers", help="contact sheet of the covers")
    v.add_argument("png")
    v.add_argument("--games", nargs="*")
    v.add_argument("--rom-shots", action="store_true", help="capture missing title shots from the ROMs")
    a = ap.parse_args()
    return {"build": cmd_build, "check": cmd_check, "show": cmd_show, "covers": cmd_covers}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
