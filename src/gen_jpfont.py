#!/usr/bin/env python3
"""Generate jpfont.h from Misaki Gothic BDF (2021-05-05).

Misaki font: Copyright (C) 2002-2021 Num Kadoma.
Free software; unlimited permission to use, copy and
distribute, with or without modification, commercially
and noncommercially, provided "AS IS" without warranty.
Official page: https://littlelimit.net/misaki.htm
Archive used: misaki_bdf_2021-05-05.zip (318,046 bytes),
file misaki_gothic.bdf inside it.

Output layout (8 bytes per glyph, MSB = leftmost pixel,
row 0 = top of the 8x8 cell):
  jp_font[((ku-1)*94 + (ten-1)) * 8 .. +8]   ku 1..84, ten 1..94
  jp_font_half[(byte-0xA1) * 8 .. +8]        JIS X 0201 kana A1..DF

Glyph lookup goes through cp932: every valid Shift_JIS
pair is decoded to Unicode and the BDF glyph for that
code point is stored at its JIS ku/ten slot, so NEC
special characters in ku 13 are included when Misaki
has the glyph.  Undefined slots are all zero; the ROM
shows '?' for those (except fullwidth space).
"""
import sys

ASCENT = 6  # FONT_ASCENT in misaki_gothic.bdf; descent 2

# cp932 decodes some pairs to a code point whose glyph
# Misaki stores under the fullwidth twin (and vice versa).
ALT = {
    0x301C: 0xFF5E, 0xFF5E: 0x301C,   # wave dash
    0x2015: 0x2014, 0x2014: 0x2015,   # horizontal bar / em dash
    0x2225: 0x2016, 0x2016: 0x2225,   # parallel / double vertical
    0x2212: 0xFF0D, 0xFF0D: 0x2212,   # minus
    0x00A2: 0xFFE0, 0xFFE0: 0x00A2,   # cent
    0x00A3: 0xFFE1, 0xFFE1: 0x00A3,   # pound
    0x00AC: 0xFFE2, 0xFFE2: 0x00AC,   # not
}


def parse_bdf(path):
    glyphs = {}
    enc = None
    bbx = None
    rows = None
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if line.startswith("STARTCHAR"):
                enc, bbx, rows = None, None, None
            elif line.startswith("ENCODING "):
                enc = int(line.split()[1])
            elif line.startswith("BBX "):
                bbx = tuple(int(v) for v in line.split()[1:5])
            elif line == "BITMAP":
                rows = []
            elif line == "ENDCHAR":
                if enc is not None and enc >= 0 and bbx is not None:
                    glyphs[enc] = (bbx, rows or [])
                enc, bbx, rows = None, None, None
            elif rows is not None and line:
                rows.append(int(line, 16))
    return glyphs


def render(glyphs, codepoint, x_shift=0):
    """Return 8 row bytes for codepoint, or None."""
    g = glyphs.get(codepoint)
    if g is None and codepoint in ALT:
        g = glyphs.get(ALT[codepoint])
    if g is None:
        return None
    (w, h, xoff, yoff), rows = g
    cell = [0] * 8
    top = ASCENT - (yoff + h)
    for i, bits in enumerate(rows[:h]):
        y = top + i
        if not (0 <= y < 8):
            continue
        # BDF row: w pixels, MSB first, padded to bytes.
        nbytes = (w + 7) // 8
        for x in range(w):
            if bits & (1 << (nbytes * 8 - 1 - x)):
                cx = xoff + x + x_shift
                if 0 <= cx < 8:
                    cell[y] |= 0x80 >> cx
    return bytes(cell)


def sjis_to_ku_ten(s1, s2):
    # Verified against euc_jp ku/ten for all 6,883 cp932
    # pairs that have a JIS X 0208 code (the 10 exceptions
    # are NEC special characters, stored at ku 13 here).
    ku = (s1 - 0x81) * 2 + 1 if s1 <= 0x9F else (s1 - 0xE0) * 2 + 63
    if s2 >= 0x9F:
        ku += 1
        ten = s2 - 0x9E
    elif s2 <= 0x7E:
        ten = s2 - 0x3F
    else:
        ten = s2 - 0x40
    return ku, ten


def main():
    bdf_path = sys.argv[1] if len(sys.argv) > 1 else "misaki_gothic.bdf"
    out_path = sys.argv[2] if len(sys.argv) > 2 else "jpfont.h"
    glyphs = parse_bdf(bdf_path)
    print("BDF glyphs:", len(glyphs))

    table = bytearray(84 * 94 * 8)
    defined = filled = missing = 0
    missing_chars = []
    for s1 in list(range(0x81, 0xA0)) + list(range(0xE0, 0xFD)):
        for s2 in list(range(0x40, 0x7F)) + list(range(0x80, 0xFD)):
            ku, ten = sjis_to_ku_ten(s1, s2)
            if not (1 <= ku <= 84 and 1 <= ten <= 94):
                continue
            try:
                ch = bytes((s1, s2)).decode("cp932")
            except UnicodeDecodeError:
                continue
            if len(ch) != 1 or 0xE000 <= ord(ch) <= 0xF8FF:
                continue
            defined += 1
            cell = render(glyphs, ord(ch))
            if cell is None:
                missing += 1
                missing_chars.append(ch)
                continue
            off = ((ku - 1) * 94 + (ten - 1)) * 8
            table[off:off + 8] = cell
            filled += 1

    half = bytearray(63 * 8)
    half_filled = 0
    for b in range(0xA1, 0xE0):
        ch = bytes((b,)).decode("cp932")
        # Halfwidth kana glyphs are 3-4 px wide; centre
        # them in the 8 px cell.
        cell = render(glyphs, ord(ch), x_shift=2)
        if cell is not None:
            off = (b - 0xA1) * 8
            half[off:off + 8] = cell
            half_filled += 1

    print("JIS slots defined=%d filled=%d missing=%d"
          % (defined, filled, missing))
    if missing_chars:
        print("missing glyphs:", "".join(missing_chars))
    print("halfwidth kana filled=%d/63" % half_filled)

    # Sanity: sample characters must have ink, space blank.
    for ch in "あア漢字浜松駅、。ー日本語表示":
        sj = ch.encode("cp932")
        ku, ten = sjis_to_ku_ten(sj[0], sj[1])
        off = ((ku - 1) * 94 + (ten - 1)) * 8
        assert any(table[off:off + 8]), ch
    assert not any(table[0:8])  # ku1 ten1 fullwidth space

    with open(out_path, "w") as f:
        f.write("/* Japanese 8x8 font: Misaki Gothic "
                "2021-05-05 (JIS X 0208 ku 1-84 +\n"
                " * JIS X 0201 halfwidth kana), generated by "
                "gen_jpfont.py from\n"
                " * misaki_gothic.bdf.  Copyright (C) "
                "2002-2021 Num Kadoma; free\n"
                " * software, unlimited use/copy/distribution "
                "with or without\n"
                " * modification, no warranty.  "
                "https://littlelimit.net/misaki.htm */\n")
        f.write("#define JP_FONT_KU_MAX 84\n")
        f.write("static const uint8_t jp_font[%d] = {\n" % len(table))
        for i in range(0, len(table), 16):
            f.write("\t" + ",".join("0x%02X" % b
                                     for b in table[i:i + 16]) + ",\n")
        f.write("};\n")
        f.write("static const uint8_t jp_font_half[%d] = {\n"
                % len(half))
        for i in range(0, len(half), 16):
            f.write("\t" + ",".join("0x%02X" % b
                                     for b in half[i:i + 16]) + ",\n")
        f.write("};\n")
    print("wrote", out_path, len(table) + len(half), "glyph bytes")


if __name__ == "__main__":
    main()
