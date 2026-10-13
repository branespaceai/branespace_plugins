"""The pure-Python QR encoder against ISO/IEC 18004 tables, CoreImage symbols and decoders."""

from __future__ import annotations

import ast
import base64
import json
import random
import re
import string
import struct
import subprocess
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest.mock import patch

from signal_channel import qr
from signal_channel.qr import QrUnavailable, png_data_url
from tests import qr_golden

_DATA_URL = re.compile(r"data:image/png;base64,[A-Za-z0-9+/]{64,65000}={0,2}")  # linking.py
_LINK_ALPHABET = string.ascii_letters + string.digits + "_%+/=-"
_DECODE = """ObjC.import('Foundation'); ObjC.import('CoreImage');
function run(argv) {
  var detector = $.CIDetector.detectorOfTypeContextOptions('CIDetectorTypeQRCode', $(),
    $({CIDetectorAccuracy: 'CIDetectorAccuracyHigh'}));
  var decoded = [];
  for (var n = 0; n < argv.length; n++) {
    var image = $.CIImage.imageWithData($.NSData.dataWithContentsOfFile(argv[n]));
    var features = detector.featuresInImage(image), found = [];
    for (var i = 0; i < features.count; i++) {
      found.push(ObjC.unwrap(features.objectAtIndex(i).messageString));
    }
    decoded.push(found);
  }
  return JSON.stringify(decoded);
}"""

# ISO/IEC 18004 Annex C, Table C.1: (level, mask) -> the 15 masked format bits.
_FORMAT = {
    ("L", 0): "111011111000100",
    ("L", 1): "111001011110011",
    ("L", 2): "111110110101010",
    ("L", 3): "111100010011101",
    ("L", 4): "110011000101111",
    ("L", 5): "110001100011000",
    ("L", 6): "110110001000001",
    ("L", 7): "110100101110110",
    ("M", 0): "101010000010010",
    ("M", 1): "101000100100101",
    ("M", 2): "101111001111100",
    ("M", 3): "101101101001011",
    ("M", 4): "100010111111001",
    ("M", 5): "100000011001110",
    ("M", 6): "100111110010111",
    ("M", 7): "100101010100000",
    ("Q", 0): "011010101011111",
    ("Q", 1): "011000001101000",
    ("Q", 2): "011111100110001",
    ("Q", 3): "011101000000110",
    ("Q", 4): "010010010110100",
    ("Q", 5): "010000110000011",
    ("Q", 6): "010111011011010",
    ("Q", 7): "010101111101101",
    ("H", 0): "001011010001001",
    ("H", 1): "001001110111110",
    ("H", 2): "001110011100111",
    ("H", 3): "001100111010000",
    ("H", 4): "000011101100010",
    ("H", 5): "000001001010101",
    ("H", 6): "000110100001100",
    ("H", 7): "000100000111011",
}
_LEVEL_BITS = {"L": 0b01, "M": 0b00, "Q": 0b11, "H": 0b10}

# ISO/IEC 18004 Annex D, Table D.1: the 18 version information bits, versions 7 to 40.
_VERSION = (
    "000111110010010100 001000010110111100 001001101010011001 001010010011010011 "
    "001011101111110110 001100011101100010 001101100001000111 001110011000001101 "
    "001111100100101000 010000101101111000 010001010001011101 010010101000010111 "
    "010011010100110010 010100100110100110 010101011010000011 010110100011001001 "
    "010111011111101100 011000111011000100 011001000111100001 011010111110101011 "
    "011011000010001110 011100110000011010 011101001100111111 011110110101110101 "
    "011111001001010000 100000100111010101 100001011011110000 100010100010111010 "
    "100011011110011111 100100101100001011 100101010000101110 100110101001100100 "
    "100111010101000001 101000110001101001"
).split()

# ISO/IEC 18004 Annex E, Table E.1: alignment pattern centres, versions 1 to 40.
_ALIGNMENT = (
    (),
    (6, 18),
    (6, 22),
    (6, 26),
    (6, 30),
    (6, 34),
    (6, 22, 38),
    (6, 24, 42),
    (6, 26, 46),
    (6, 28, 50),
    (6, 30, 54),
    (6, 32, 58),
    (6, 34, 62),
    (6, 26, 46, 66),
    (6, 26, 48, 70),
    (6, 26, 50, 74),
    (6, 30, 54, 78),
    (6, 30, 56, 82),
    (6, 30, 58, 86),
    (6, 34, 62, 90),
    (6, 28, 50, 72, 94),
    (6, 26, 50, 74, 98),
    (6, 30, 54, 78, 102),
    (6, 28, 54, 80, 106),
    (6, 32, 58, 84, 110),
    (6, 30, 58, 86, 114),
    (6, 34, 62, 90, 118),
    (6, 26, 50, 74, 98, 122),
    (6, 30, 54, 78, 102, 126),
    (6, 26, 52, 78, 104, 130),
    (6, 30, 56, 82, 108, 134),
    (6, 34, 60, 86, 112, 138),
    (6, 30, 58, 86, 114, 142),
    (6, 34, 62, 90, 118, 146),
    (6, 30, 54, 78, 102, 126, 150),
    (6, 24, 50, 76, 102, 128, 154),
    (6, 28, 54, 80, 106, 132, 158),
    (6, 32, 58, 84, 110, 136, 162),
    (6, 26, 54, 82, 110, 138, 166),
    (6, 30, 58, 86, 114, 142, 170),
)

# ISO/IEC 18004 Table 1 (total codewords, remainder bits) and Table 7 (level M
# byte-mode capacity), versions 1 to 26.
_TOTAL = (26, 44, 70, 100, 134, 172, 196, 242, 292, 346, 404, 466, 532)
_TOTAL += (581, 655, 733, 815, 901, 991, 1085, 1156, 1258, 1364, 1474, 1588, 1706)
_REMAINDER = (0,) + (7,) * 5 + (0,) * 7 + (3,) * 7 + (4,) * 6
_BYTES = (14, 26, 42, 62, 84, 106, 122, 152, 180, 213, 251, 287, 331)
_BYTES += (362, 412, 450, 504, 560, 624, 666, 711, 779, 857, 911, 997, 1059)


def _longest_link_uri(rng: random.Random) -> str:
    # The longest URI that linking.py's _URI admits: 200 + 300 value characters.
    uuid = "".join(rng.choice(_LINK_ALPHABET) for _ in range(200))
    key = "".join(rng.choice(_LINK_ALPHABET) for _ in range(300))
    return f"sgnl://linkdevice?uuid={uuid}&pub_key={key}"


def _golden(rows: tuple[str, ...]) -> list[list[bool]]:
    return [[bit == "1" for bit in format(int(row, 16), f"0{len(rows)}b")] for row in rows]


def _png_modules(png: bytes) -> tuple[int, list[list[bool]]]:
    """Read our 1-bit PNG strictly and return (module count, modules with quiet zone)."""
    if png[:8] != b"\x89PNG\r\n\x1a\n":
        raise AssertionError("signature")
    chunks, offset = [], 8
    while offset < len(png):
        (length,) = struct.unpack(">I", png[offset : offset + 4])
        kind, data = png[offset + 4 : offset + 8], png[offset + 8 : offset + 8 + length]
        (crc,) = struct.unpack(">I", png[offset + 8 + length : offset + 12 + length])
        if crc != zlib.crc32(kind + data):
            raise AssertionError("crc")
        chunks.append((kind, data))
        offset += 12 + length
    if [kind for kind, _ in chunks] != [b"IHDR", b"IDAT", b"IEND"]:
        raise AssertionError("chunks")
    width, height, depth, colour, compression, filtering, interlace = struct.unpack(
        ">IIBBBBB", chunks[0][1]
    )
    if (width, depth, colour, compression, filtering, interlace) != (height, 1, 0, 0, 0, 0):
        raise AssertionError("header")
    stride = 1 + (width + 7) // 8
    raw = zlib.decompress(chunks[1][1])
    if len(raw) != stride * height or any(raw[row * stride] for row in range(height)):
        raise AssertionError("scanlines")
    pixels = [
        format(int.from_bytes(raw[row * stride + 1 : (row + 1) * stride], "big"), "b").zfill(
            (stride - 1) * 8
        )[:width]
        for row in range(height)
    ]
    scale, modules = 8, width // 8
    grid = []
    for row in range(modules):
        line = []
        for col in range(modules):
            block = {pixels[row * scale + y][col * scale + x] for y in range(8) for x in range(8)}
            if len(block) != 1:
                raise AssertionError("module is not a solid 8x8 block")
            line.append(block == {"0"})
        grid.append(line)
    return modules, grid


class ReedSolomonTests(unittest.TestCase):
    def test_generator_polynomials_match_annex_a(self):
        exponents = {
            7: [0, 87, 229, 146, 149, 238, 102, 21],
            10: [0, 251, 67, 46, 61, 118, 70, 64, 94, 32, 45],
        }
        for degree, expected in exponents.items():
            with self.subTest(degree=degree):
                self.assertEqual([qr._LOG[term] for term in qr._generator(degree)], expected)

    def test_error_correction_matches_published_examples(self):
        vectors = (
            # ISO/IEC 18004 Annex I: "01234567" as version 1-M.
            (
                "10 20 0C 56 61 80 EC 11 EC 11 EC 11 EC 11 EC 11",
                "A5 24 D4 C1 ED 36 C7 87 2C 55",
            ),
            # The widely reproduced "HELLO WORLD" 1-M and 5-Q block 1 worked examples.
            (
                "20 5B 0B 78 D1 72 DC 4D 43 40 EC 11 EC 11 EC 11",
                "C4 23 27 77 EB D7 E7 E2 5D 17",
            ),
            (
                "43 55 46 86 57 26 55 C2 77 32 06 12 06 67 26",
                "D5 C7 0B 2D 73 F7 F1 DF E5 F8 9A 75 9A 6F 56 A1 6F 27",
            ),
        )
        for data, expected in vectors:
            block, check = bytes.fromhex(data), bytes.fromhex(expected)
            with self.subTest(data=data):
                self.assertEqual(bytes(qr._error_correction(list(block), len(check))), check)


class LayoutTests(unittest.TestCase):
    def test_format_information_matches_annex_c(self):
        for (level, mask), expected in _FORMAT.items():
            with self.subTest(level=level, mask=mask):
                bits = qr._format_bits(_LEVEL_BITS[level] << 3 | mask)
                self.assertEqual(format(bits, "015b"), expected)

    def test_version_information_matches_annex_d(self):
        for version, expected in enumerate(_VERSION, start=7):
            with self.subTest(version=version):
                self.assertEqual(format(qr._version_bits(version), "018b"), expected)

    def test_alignment_positions_match_annex_e(self):
        for version, expected in enumerate(_ALIGNMENT, start=1):
            with self.subTest(version=version):
                self.assertEqual(tuple(qr._alignment_positions(version)), expected)

    def test_block_table_fills_every_data_module(self):
        self.assertEqual(list(qr._BLOCKS), list(range(1, 27)))
        for version in qr._BLOCKS:
            with self.subTest(version=version):
                size, centres = 4 * version + 17, len(_ALIGNMENT[version - 1])
                alignments = centres * centres - 3 if centres else 0
                on_timing = 2 * 5 * (centres - 2) if centres > 2 else 0
                modules = size * size - 3 * 64 - 2 * (size - 16) - 25 * alignments + on_timing
                modules -= 31 + (36 if version >= 7 else 0)  # format bits, dark module, version
                _, reserved = qr._function_patterns(version)
                free = sum(not cell for row in reserved for cell in row)
                degree, groups = qr._BLOCKS[version]
                total = sum(count * (length + degree) for count, length in groups)
                self.assertEqual(free, modules)
                self.assertEqual(total, _TOTAL[version - 1])
                self.assertEqual(modules - 8 * total, _REMAINDER[version - 1])
                self.assertEqual(len(qr._codewords(b"x", version)), total)

    def test_version_is_the_smallest_that_holds_the_bytes(self):
        self.assertEqual([qr._capacity(version) for version in qr._BLOCKS], list(_BYTES))
        for version, capacity in enumerate(_BYTES, start=1):
            with self.subTest(version=version):
                self.assertEqual(qr._version_for(capacity), version)
                if version < 26:
                    self.assertEqual(qr._version_for(capacity + 1), version + 1)
        self.assertEqual(qr._version_for(len(_longest_link_uri(random.Random(0)))), 18)
        with self.assertRaises(ValueError):
            qr._version_for(_BYTES[-1] + 1)

    def test_data_stream_has_mode_count_terminator_and_pad_codewords(self):
        # Mode 0100, count 2, "ab", the 0000 terminator, then pad codewords and 10 EC.
        codewords = qr._codewords(b"ab", 1)
        self.assertEqual(bytes(codewords[:4]), bytes.fromhex("40261620"))
        self.assertEqual(codewords[4:16], [0xEC, 0x11] * 6)
        self.assertEqual(codewords[16:], qr._error_correction(codewords[:16], 10))
        # Version 10 counts in 16 bits and interleaves 4 blocks of 43 and one of 44.
        codewords = qr._codewords(b"a" * 200, 10)
        self.assertEqual(bytes(codewords[0:15:5]), bytes.fromhex("400c86"))
        self.assertEqual(codewords[215], 0xEC)  # the long block's last pad codeword
        self.assertEqual(len(codewords), 216 + 5 * 26)

    def test_symbols_match_coreimage_module_for_module(self):
        # Apple's encoder chose single byte segments and the same masks for these inputs.
        for text, rows in (
            (qr_golden.URI, qr_golden.URI_SYMBOL),
            (qr_golden.LONGEST, qr_golden.LONGEST_SYMBOL),
            (qr_golden.LARGEST, qr_golden.LARGEST_SYMBOL),
        ):
            with self.subTest(size=len(text)):
                self.assertEqual(qr._symbol(text.encode("ascii")), _golden(rows))

    def test_every_mask_matches_coreimage(self):
        self.assertEqual(sorted(qr_golden.MASK_SYMBOLS), list(range(8)))
        for mask, (text, rows) in qr_golden.MASK_SYMBOLS.items():
            with self.subTest(mask=mask):
                data = text.encode("ascii")
                version = qr._version_for(len(data))
                dark, reserved = qr._function_patterns(version)
                qr._place(dark, reserved, qr._codewords(data, version))
                self.assertEqual(qr._masked(dark, reserved, mask), _golden(rows))
                self.assertEqual(qr._symbol(data), _golden(rows))


class MaskPenaltyTests(unittest.TestCase):
    def test_runs_and_finder_like_patterns(self):
        for line, expected in (
            ("0101", 0),
            ("00000", 3),
            ("1111111", 5),
            ("00001011101", 40),
            ("10111010000", 40),
            ("000010111010000", 40),  # both sides light: still one pattern
            ("1011101", 0),  # the quiet zone outside the symbol does not count
            ("0001011101000", 0),
            ("0000010111010", 3 + 40),
        ):
            with self.subTest(line=line):
                self.assertEqual(qr._line_penalty(line), expected)

    def test_blocks_and_balance(self):
        light = [[False] * 5 for _ in range(5)]
        dark = [[True] * 5 for _ in range(5)]
        checkers = [[(row + col) % 2 == 0 for col in range(6)] for row in range(6)]
        # 10 runs of 5 (30), 16 blocks of 2x2 (48) and 50 % away from balance (100).
        self.assertEqual(qr._penalty(light), 178)
        self.assertEqual(qr._penalty(dark), 178)
        self.assertEqual(qr._penalty(checkers), 0)

    def test_the_lowest_penalty_mask_wins(self):
        data = qr_golden.URI.encode("ascii")
        dark, reserved = qr._function_patterns(6)
        qr._place(dark, reserved, qr._codewords(data, 6))
        scores = [qr._penalty(qr._masked(dark, reserved, mask)) for mask in range(8)]
        self.assertEqual(qr._symbol(data), qr._masked(dark, reserved, scores.index(min(scores))))


class DataUrlTests(unittest.TestCase):
    def test_invalid_input_is_refused_without_content(self):
        for text in (None, b"sgnl://", 7, "", "é" * 3, "sgnl://\u2028", "x" * 1025):
            with self.subTest(text=repr(text)[:20]), self.assertRaises(QrUnavailable) as caught:
                png_data_url(text)
            self.assertEqual(caught.exception.args, ("qr_unavailable",))
            self.assertIsNone(caught.exception.__context__)
            self.assertIsNone(caught.exception.__cause__)

    def test_the_png_is_the_symbol_with_a_four_module_quiet_zone(self):
        for text in ("x", qr_golden.URI, _longest_link_uri(random.Random(1)), "y" * 1024):
            with self.subTest(size=len(text)):
                url = png_data_url(text)
                self.assertIsNotNone(_DATA_URL.fullmatch(url))
                modules, grid = _png_modules(base64.b64decode(url.split(",", 1)[1], validate=True))
                symbol = qr._symbol(text.encode("ascii"))
                self.assertEqual(modules, len(symbol) + 8)
                self.assertEqual([row[4:-4] for row in grid[4:-4]], symbol)
                edge = modules - 1
                self.assertFalse(
                    any(
                        grid[row][col]
                        for row in range(modules)
                        for col in range(modules)
                        if min(row, col, edge - row, edge - col) < 4
                    )
                )
                self.assertEqual(png_data_url(text), url)

    def test_nothing_but_the_standard_library_encoder_runs(self):
        tree = ast.parse(Path(qr.__file__).read_text(encoding="utf-8"))
        imported = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, ast.Import)
            for alias in node.names
        }
        imported |= {node.module for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)}
        self.assertEqual(imported, {"__future__", "base64", "re", "struct", "zlib"})
        with (
            patch.object(subprocess, "Popen", side_effect=AssertionError("process")),
            patch("os.system", side_effect=AssertionError("process")),
            patch("socket.socket", side_effect=AssertionError("network")),
            patch("builtins.open", side_effect=AssertionError("file")),
        ):
            self.assertTrue(
                png_data_url(qr_golden.URI).startswith("data:image/png;base64,iVBORw0KGgo")
            )

    def test_an_oversized_image_is_refused(self):
        with patch.object(qr, "_MAX_BASE64", 100), self.assertRaises(QrUnavailable):
            png_data_url(qr_golden.URI)


@unittest.skipUnless(sys.platform == "darwin", "Core Image is macOS-only")
class CoreImageDecodeTests(unittest.TestCase):
    def test_core_image_reads_back_every_version(self):
        rng = random.Random(18004)
        printable = string.ascii_letters + string.digits + string.punctuation + " "
        texts = [qr_golden.URI, _longest_link_uri(rng)]
        for capacity in _BYTES:  # the largest input of every version
            size = min(capacity, qr.MAX_BYTES)
            texts.append("a" + "".join(rng.choice(printable) for _ in range(size - 1)))
        with tempfile.TemporaryDirectory() as folder:
            paths = []
            for index, text in enumerate(texts):
                path = Path(folder) / f"{index}.png"
                path.write_bytes(base64.b64decode(png_data_url(text).split(",", 1)[1]))
                paths.append(str(path))
            decoded = subprocess.run(
                ["/usr/bin/osascript", "-l", "JavaScript", "-e", _DECODE, *paths],
                capture_output=True,
                timeout=120,
                check=True,
            ).stdout
        self.assertEqual(json.loads(decoded), [[text] for text in texts])


if __name__ == "__main__":
    unittest.main()
