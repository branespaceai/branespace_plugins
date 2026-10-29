#!/usr/bin/env python3
"""Generate the Text shape's glyph outlines from DejaVu Sans, standard library only.

Reads the TrueType file given on the command line (DejaVu Sans 2.37, checked by its digest),
keeps the outlines, advances and kerning pairs of the characters in CHARACTERS, resolves
composite glyphs into plain contours, and writes ui/src/geometry/shapes/fontData.ts. The
outlines are a modified subset of the font, so they go by another name (Shumbark Sans), as
the Bitstream Vera and Arev licences ask; their full text is in LICENSES/DejaVu-Fonts.txt.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "ui" / "src" / "geometry" / "shapes" / "fontData.ts"
SOURCE_SHA256 = "7da195a74c55bef988d0d48f9508bd5d849425c1770dba5d7bfc6ce9ed848954"
SOURCE_NAME = "DejaVu Sans 2.37"
FONT_NAME = "Shumbark Sans"
# Basic Latin, Latin-1 Supplement and Latin Extended-A, with the usual punctuation and signs.
CHARACTERS: tuple[int, ...] = (
    *range(0x20, 0x7F),
    *range(0xA0, 0x100),
    *range(0x100, 0x180),
    *(0x2013, 0x2014, 0x2018, 0x2019, 0x201A, 0x201C, 0x201D, 0x201E, 0x2022, 0x2026, 0x20AC),
    0x2122,
)
CHUNK = 160

Contour = list[tuple[int, int, bool]]


class Font:
    def __init__(self, data: bytes) -> None:
        self.data = data
        count = self.u16(4)
        self.tables: dict[str, tuple[int, int]] = {}
        for index in range(count):
            tag, _, offset, length = struct.unpack(
                ">4sIII", data[12 + 16 * index : 28 + 16 * index]
            )
            self.tables[tag.decode("latin-1")] = (offset, length)
        head = self.tables["head"][0]
        self.units = self.u16(head + 18)
        self.long_loca = self.i16(head + 50) == 1
        self.glyphs = self.u16(self.tables["maxp"][0] + 4)
        hhea = self.tables["hhea"][0]
        self.ascent, self.descent = self.i16(hhea + 4), self.i16(hhea + 6)
        self.metrics = self.u16(hhea + 34)

    def u16(self, at: int) -> int:
        return struct.unpack(">H", self.data[at : at + 2])[0]

    def i16(self, at: int) -> int:
        return struct.unpack(">h", self.data[at : at + 2])[0]

    def u32(self, at: int) -> int:
        return struct.unpack(">I", self.data[at : at + 4])[0]

    def cmap(self) -> dict[int, int]:
        """The Unicode (platform 3, encoding 1) format 4 map from characters to glyphs."""
        base = self.tables["cmap"][0]
        for index in range(self.u16(base + 2)):
            platform, encoding, offset = struct.unpack(
                ">HHI", self.data[base + 4 + 8 * index : base + 12 + 8 * index]
            )
            table = base + offset
            if platform == 3 and encoding == 1 and self.u16(table) == 4:
                break
        else:
            raise SystemExit("The font has no Unicode format 4 character map.")
        segments = self.u16(table + 6) // 2
        ends, starts = table + 14, table + 16 + 2 * segments
        deltas, ranges = starts + 2 * segments, starts + 4 * segments
        found: dict[int, int] = {}
        for segment in range(segments):
            end, start = self.u16(ends + 2 * segment), self.u16(starts + 2 * segment)
            delta, rest = self.i16(deltas + 2 * segment), self.u16(ranges + 2 * segment)
            for code in range(start, end + 1):
                if code == 0xFFFF:
                    continue
                if rest == 0:
                    glyph = (code + delta) & 0xFFFF
                else:
                    at = ranges + 2 * segment + rest + 2 * (code - start)
                    glyph = self.u16(at)
                    glyph = (glyph + delta) & 0xFFFF if glyph else 0
                if glyph:
                    found[code] = glyph
        return found

    def advance(self, glyph: int) -> int:
        hmtx = self.tables["hmtx"][0]
        return self.u16(hmtx + 4 * min(glyph, self.metrics - 1))

    def location(self, glyph: int) -> tuple[int, int]:
        loca = self.tables["loca"][0]
        if self.long_loca:
            return self.u32(loca + 4 * glyph), self.u32(loca + 4 * glyph + 4)
        return 2 * self.u16(loca + 2 * glyph), 2 * self.u16(loca + 2 * glyph + 2)

    def outline(self, glyph: int, depth: int = 0) -> list[Contour]:
        """A glyph's contours of (x, y, on curve) points, composites resolved."""
        start, end = self.location(glyph)
        if start == end:
            return []
        at = self.tables["glyf"][0] + start
        contours = self.i16(at)
        return self.simple(at, contours) if contours >= 0 else self.composite(at, depth)

    def simple(self, at: int, contours: int) -> list[Contour]:
        ends = [self.u16(at + 10 + 2 * index) for index in range(contours)]
        points = ends[-1] + 1 if ends else 0
        cursor = at + 10 + 2 * contours
        cursor += 2 + self.u16(cursor)
        flags: list[int] = []
        while len(flags) < points:
            flag = self.data[cursor]
            cursor += 1
            flags.append(flag)
            if flag & 8:
                flags.extend([flag] * self.data[cursor])
                cursor += 1

        def coordinates(short: int, same: int) -> list[int]:
            nonlocal cursor
            values, value = [], 0
            for flag in flags[:points]:
                if flag & short:
                    step = self.data[cursor]
                    cursor += 1
                    value += step if flag & same else -step
                elif not flag & same:
                    value += self.i16(cursor)
                    cursor += 2
                values.append(value)
            return values

        xs, ys = coordinates(2, 16), coordinates(4, 32)
        out: list[Contour] = []
        first = 0
        for end in ends:
            out.append([(xs[i], ys[i], bool(flags[i] & 1)) for i in range(first, end + 1)])
            first = end + 1
        return out

    def composite(self, at: int, depth: int) -> list[Contour]:
        if depth > 8:
            raise SystemExit("A composite glyph nests too deeply.")
        cursor, out = at + 10, []
        while True:
            flags, part = self.u16(cursor), self.u16(cursor + 2)
            cursor += 4
            if flags & 1:
                dx, dy = self.i16(cursor), self.i16(cursor + 2)
                cursor += 4
            else:
                dx, dy = struct.unpack(">bb", self.data[cursor : cursor + 2])
                cursor += 2
            a, b, c, d = 1.0, 0.0, 0.0, 1.0
            if flags & 8:
                a = d = self.i16(cursor) / 16384
                cursor += 2
            elif flags & 0x40:
                a, d = self.i16(cursor) / 16384, self.i16(cursor + 2) / 16384
                cursor += 4
            elif flags & 0x80:
                a, b, c, d = (self.i16(cursor + 2 * k) / 16384 for k in range(4))
                cursor += 8
            # Without ARGS_ARE_XY_VALUES the arguments name points to match, which this font does not use.
            if not flags & 2:
                dx = dy = 0
            for contour in self.outline(part, depth + 1):
                out.append(
                    [
                        (round(a * x + c * y + dx), round(b * x + d * y + dy), on)
                        for x, y, on in contour
                    ]
                )
            if not flags & 0x20:
                return out

    def kerning(self, glyphs: dict[int, int]) -> list[tuple[int, int, int]]:
        """Format 0 pairs of the kern table between kept characters, as (left, right, value)."""
        if "kern" not in self.tables:
            return []
        by_glyph: dict[int, list[int]] = {}
        for code, glyph in glyphs.items():
            by_glyph.setdefault(glyph, []).append(code)
        base = self.tables["kern"][0]
        cursor, pairs = base + 4, []
        for _ in range(self.u16(base + 2)):
            length, coverage = self.u16(cursor + 2), self.u16(cursor + 4)
            if coverage >> 8 == 0 and coverage & 1:
                for index in range(self.u16(cursor + 6)):
                    record = cursor + 14 + 6 * index
                    left, right, value = (
                        self.u16(record),
                        self.u16(record + 2),
                        self.i16(record + 4),
                    )
                    for first in by_glyph.get(left, []):
                        pairs.extend((first, second, value) for second in by_glyph.get(right, []))
            cursor += length
        return sorted(pairs)


def encode(font: Font) -> tuple[bytes, int]:
    """Glyphs (code, advance, contours of points) then kerning pairs, little-endian."""
    mapped = font.cmap()
    kept = {code: mapped[code] for code in CHARACTERS if code in mapped}
    out = bytearray(struct.pack("<H", len(kept)))
    for code, glyph in kept.items():
        contours = font.outline(glyph)
        out += struct.pack("<IHH", code, font.advance(glyph), len(contours))
        for contour in contours:
            out += struct.pack("<H", len(contour))
            for x, y, on in contour:
                out += struct.pack("<hhB", x, y, 1 if on else 0)
    pairs = font.kerning(kept)
    out += struct.pack("<I", len(pairs))
    for left, right, value in pairs:
        out += struct.pack("<IIh", left, right, value)
    return bytes(out), len(kept)


def module(font: Font, data: bytes, count: int) -> str:
    encoded = base64.b64encode(data).decode("ascii")
    lines = [encoded[at : at + CHUNK] for at in range(0, len(encoded), CHUNK)]
    body = ",\n".join(f'  "{line}"' for line in lines)
    return f"""/**
 * Generated by scripts/build_font.py; do not edit. {FONT_NAME}: the outlines of {count} characters of
 * {SOURCE_NAME} (sha256 {SOURCE_SHA256[:16]}...), composites resolved, renamed as its licence asks for
 * modified fonts. Copyright (c) 2003 by Bitstream, Inc. and (c) 2006 by Tavmjong Bah, DejaVu changes in
 * the public domain; Bitstream Vera and Arev licences, in full in LICENSES/DejaVu-Fonts.txt.
 */
export const FONT_NAME = "{FONT_NAME}";
export const UNITS_PER_EM = {font.units};
export const ASCENT = {font.ascent};
export const DESCENT = {font.descent};
/** Base64 of: u16 glyphs; per glyph u32 code, u16 advance, u16 contours, per contour u16 points of i16 x, i16 y,
 * u8 on curve; then u32 pairs of u32 left, u32 right, i16 kerning. Little-endian. */
export const GLYPH_DATA = [
{body},
].join("");
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path, help="DejaVuSans.ttf, version 2.37")
    parser.add_argument(
        "--check", action="store_true", help="fail if the generated module is stale"
    )
    args = parser.parse_args()
    data = args.font.read_bytes()
    if hashlib.sha256(data).hexdigest() != SOURCE_SHA256:
        print(f"{args.font} is not {SOURCE_NAME} (its digest differs).", file=sys.stderr)
        return 1
    font = Font(data)
    text = module(font, *encode(font))
    if args.check:
        return 0 if OUTPUT.read_text(encoding="utf-8") == text else 1
    OUTPUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({len(text)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
