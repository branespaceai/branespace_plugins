"""The device-linking QR code, drawn in pure Python on every operating system.

The link URI is a credential. It never leaves this process: nothing here starts a
process, writes a file, logs or contacts a network, and the only result is a PNG
image as a data URL. The symbol follows ISO/IEC 18004: byte mode, error
correction level M, the smallest version from 1 to 26 that fits, and the mask
with the lowest standard penalty.
"""

from __future__ import annotations

import base64
import re
import struct
import zlib

MAX_BYTES = 1024  # ASCII input limit; version 26-M holds up to 1059 bytes
_QUIET = 4  # light modules around the symbol, as the standard requires
_SCALE = 8  # pixels per module
_MAX_BASE64 = 65_000  # the most linking.py accepts in a data URL
_LEVEL_M = 0b00  # error-correction level indicator in the format information

# Level M blocks (ISO/IEC 18004 Table 9): error-correction codewords per block,
# then (block count, data codewords per block) for each group.
_BLOCKS = {
    1: (10, ((1, 16),)),
    2: (16, ((1, 28),)),
    3: (26, ((1, 44),)),
    4: (18, ((2, 32),)),
    5: (24, ((2, 43),)),
    6: (16, ((4, 27),)),
    7: (18, ((4, 31),)),
    8: (22, ((2, 38), (2, 39))),
    9: (22, ((3, 36), (2, 37))),
    10: (26, ((4, 43), (1, 44))),
    11: (30, ((1, 50), (4, 51))),
    12: (22, ((6, 36), (2, 37))),
    13: (22, ((8, 37), (1, 38))),
    14: (24, ((4, 40), (5, 41))),
    15: (24, ((5, 41), (5, 42))),
    16: (28, ((7, 45), (3, 46))),
    17: (28, ((10, 46), (1, 47))),
    18: (26, ((9, 43), (4, 44))),
    19: (26, ((3, 44), (11, 45))),
    20: (26, ((3, 41), (13, 42))),
    21: (26, ((17, 42),)),
    22: (28, ((17, 46),)),
    23: (28, ((4, 47), (14, 48))),
    24: (28, ((6, 45), (14, 46))),
    25: (28, ((8, 47), (13, 48))),
    26: (28, ((19, 46), (4, 47))),
}

# Data masks (ISO/IEC 18004 Table 10) by row and column.
_MASKS = (
    lambda row, col: (row + col) % 2 == 0,
    lambda row, col: row % 2 == 0,
    lambda row, col: col % 3 == 0,
    lambda row, col: (row + col) % 3 == 0,
    lambda row, col: (row // 2 + col // 3) % 2 == 0,
    lambda row, col: row * col % 2 + row * col % 3 == 0,
    lambda row, col: (row * col % 2 + row * col % 3) % 2 == 0,
    lambda row, col: ((row + col) % 2 + row * col % 3) % 2 == 0,
)
_RUN = re.compile(r"0{5,}|1{5,}")


class QrUnavailable(RuntimeError):
    """Content-free: the code could not be drawn."""


def png_data_url(text: str) -> str:
    # Checked before any work, so no exception ever carries or chains the text.
    if type(text) is not str or not text.isascii() or not 0 < len(text) <= MAX_BYTES:
        raise QrUnavailable("qr_unavailable")
    encoded = base64.b64encode(_png(_symbol(text.encode("ascii")))).decode("ascii")
    if len(encoded) > _MAX_BASE64:
        raise QrUnavailable("qr_unavailable")
    return "data:image/png;base64," + encoded


def _symbol(data: bytes) -> list[list[bool]]:
    """The finished module matrix, dark as True, with the lowest-penalty mask."""
    version = _version_for(len(data))
    dark, reserved = _function_patterns(version)
    _place(dark, reserved, _codewords(data, version))
    return min((_masked(dark, reserved, mask) for mask in range(8)), key=_penalty)


# Error correction: Reed-Solomon over GF(256) with the polynomial 0x11D.


def _galois_tables() -> tuple[tuple[int, ...], tuple[int, ...]]:
    exp, log = [0] * 510, [0] * 256
    value = 1
    for power in range(255):
        exp[power] = exp[power + 255] = value
        log[value] = power
        value <<= 1
        if value & 0x100:
            value ^= 0x11D
    return tuple(exp), tuple(log)


_EXP, _LOG = _galois_tables()


def _multiply(a: int, b: int) -> int:
    return 0 if a == 0 or b == 0 else _EXP[_LOG[a] + _LOG[b]]


def _generator(degree: int) -> list[int]:
    """The product of (x - a^i) for i below degree, highest power first."""
    polynomial = [1]
    for power in range(degree):
        shifted = [_multiply(term, _EXP[power]) for term in polynomial]
        polynomial = [a ^ b for a, b in zip(polynomial + [0], [0] + shifted)]
    return polynomial


def _error_correction(block: list[int], degree: int) -> list[int]:
    generator = _generator(degree)
    remainder = [0] * degree
    for codeword in block:
        factor = codeword ^ remainder.pop(0)
        remainder.append(0)
        for index in range(degree):
            remainder[index] ^= _multiply(generator[index + 1], factor)
    return remainder


# Data: byte mode, then the terminator, bit padding and the 0xEC/0x11 pad codewords.


def _data_codewords(version: int) -> int:
    return sum(count * length for count, length in _BLOCKS[version][1])


def _count_bits(version: int) -> int:
    return 8 if version < 10 else 16


def _capacity(version: int) -> int:
    return (_data_codewords(version) * 8 - 4 - _count_bits(version)) // 8


def _version_for(length: int) -> int:
    for version in _BLOCKS:
        if length <= _capacity(version):
            return version
    raise ValueError("too long")


def _codewords(data: bytes, version: int) -> list[int]:
    """Data and error-correction codewords, interleaved block by block."""
    count_bits, capacity = _count_bits(version), _data_codewords(version)
    value = (0b0100 << count_bits | len(data)) << 8 * len(data) | int.from_bytes(data, "big")
    bits = 4 + count_bits + 8 * len(data)
    padding = min(4, capacity * 8 - bits)  # the terminator
    padding += -(bits + padding) % 8  # then up to a codeword boundary
    stream = list((value << padding).to_bytes((bits + padding) // 8, "big"))
    pads = capacity - len(stream)
    stream += ([0xEC, 0x11] * pads)[:pads]
    degree, groups = _BLOCKS[version]
    blocks, offset = [], 0
    for count, length in groups:
        for _ in range(count):
            blocks.append(stream[offset : offset + length])
            offset += length
    corrections = [_error_correction(block, degree) for block in blocks]
    result = []
    for index in range(max(len(block) for block in blocks)):
        result.extend(block[index] for block in blocks if index < len(block))
    for index in range(degree):
        result.extend(correction[index] for correction in corrections)
    return result


# Layout: function patterns, format and version information, data placement.


def _alignment_positions(version: int) -> list[int]:
    """Alignment pattern centres for rows and columns alike (ISO/IEC 18004 Annex E)."""
    if version == 1:
        return []
    count = version // 7 + 2
    step = (version * 8 + count * 3 + 5) // (count * 4 - 4) * 2
    last = 4 * version + 10
    return [6] + [last - step * index for index in reversed(range(count - 1))]


def _bch(value: int, generator: int) -> int:
    """value followed by its remainder modulo the BCH generator polynomial."""
    degree = generator.bit_length() - 1
    remainder = value << degree
    for shift in reversed(range(degree, remainder.bit_length())):
        if remainder >> shift & 1:
            remainder ^= generator << (shift - degree)
    return value << degree | remainder


def _format_bits(level_and_mask: int) -> int:
    return _bch(level_and_mask, 0x537) ^ 0x5412


def _version_bits(version: int) -> int:
    return _bch(version, 0x1F25)


def _format_cells(size: int) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """The two (row, col) copies of format bits 0 to 14 (ISO/IEC 18004 Figure 25)."""
    first = [(row, 8) for row in range(6)] + [(7, 8), (8, 8), (8, 7)]
    first += [(8, col) for col in reversed(range(6))]
    second = [(8, size - 1 - index) for index in range(8)]
    second += [(size - 7 + index, 8) for index in range(7)]
    return first, second


def _function_patterns(version: int) -> tuple[list[list[bool]], list[list[bool]]]:
    size = 4 * version + 17
    dark = [[False] * size for _ in range(size)]
    reserved = [[False] * size for _ in range(size)]

    def put(row: int, col: int, value: bool) -> None:
        dark[row][col], reserved[row][col] = value, True

    for index in range(size):
        put(6, index, index % 2 == 0)
        put(index, 6, index % 2 == 0)
    for center_row, center_col in ((3, 3), (3, size - 4), (size - 4, 3)):
        for row in range(max(0, center_row - 4), min(size, center_row + 5)):
            for col in range(max(0, center_col - 4), min(size, center_col + 5)):
                ring = max(abs(row - center_row), abs(col - center_col))
                put(row, col, ring not in (2, 4))
    positions = _alignment_positions(version)
    corners = {(6, 6), (6, size - 7), (size - 7, 6)}
    for center_row in positions:
        for center_col in positions:
            if (center_row, center_col) in corners:
                continue
            for row in range(center_row - 2, center_row + 3):
                for col in range(center_col - 2, center_col + 3):
                    put(row, col, max(abs(row - center_row), abs(col - center_col)) != 1)
    first, second = _format_cells(size)
    for row, col in first + second:
        put(row, col, False)
    put(size - 8, 8, True)
    if version >= 7:
        bits = _version_bits(version)
        for index in range(18):
            value = bits >> index & 1 == 1
            put(index // 3, size - 11 + index % 3, value)
            put(size - 11 + index % 3, index // 3, value)
    return dark, reserved


def _place(dark: list[list[bool]], reserved: list[list[bool]], codewords: list[int]) -> None:
    """Fill the non-function modules in the two-column zigzag; remainder bits stay light."""
    size = len(dark)
    bits = [codeword >> (7 - offset) & 1 == 1 for codeword in codewords for offset in range(8)]
    index = 0
    for right in range(size - 1, 0, -2):
        if right <= 6:
            right -= 1
        upward = (right + 1) & 2 == 0
        for step in range(size):
            row = size - 1 - step if upward else step
            for col in (right, right - 1):
                if not reserved[row][col]:
                    dark[row][col] = index < len(bits) and bits[index]
                    index += 1


def _masked(dark: list[list[bool]], reserved: list[list[bool]], mask: int) -> list[list[bool]]:
    rule = _MASKS[mask]
    symbol = [
        [value ^ (not reserved[row][col] and rule(row, col)) for col, value in enumerate(line)]
        for row, line in enumerate(dark)
    ]
    bits = _format_bits(_LEVEL_M << 3 | mask)
    for cells in _format_cells(len(symbol)):
        for index, (row, col) in enumerate(cells):
            symbol[row][col] = bits >> index & 1 == 1
    return symbol


# Mask selection: the penalty rules of ISO/IEC 18004 section 7.8.3.


def _line_penalty(line: str) -> int:
    """Rules 1 and 3 for one row or column of the symbol, dark as "1".

    Rule 1 scores 3 + (n - 5) for each run of n >= 5 same-colour modules. Rule 3 scores
    40 for each dark:light:dark:light:dark 1:1:3:1:1 pattern with 4 light modules
    inside the symbol before or after it, counted once.
    """
    score = sum(len(run) - 2 for run in _RUN.findall(line))
    start = line.find("1011101")
    while start >= 0:
        if line[max(0, start - 4) : start] == "0000" or line[start + 7 : start + 11] == "0000":
            score += 40
        start = line.find("1011101", start + 1)
    return score


def _penalty(symbol: list[list[bool]]) -> int:
    rows = ["".join("1" if value else "0" for value in line) for line in symbol]
    columns = ["".join(column) for column in zip(*rows)]
    score = sum(_line_penalty(line) for line in rows + columns)
    for upper, lower in zip(rows, rows[1:]):
        for col in range(len(upper) - 1):
            if upper[col] == upper[col + 1] == lower[col] == lower[col + 1]:
                score += 3
    total = len(rows) ** 2
    dark = sum(line.count("1") for line in rows)
    return score + 10 * (abs(2 * dark - total) * 10 // total)


# Image: a 1-bit grayscale PNG, light as 1, with the quiet zone.


def _png(symbol: list[list[bool]]) -> bytes:
    size = len(symbol) + 2 * _QUIET
    light, margin = [False] * size, [False] * _QUIET
    rows = [light] * _QUIET + [margin + line + margin for line in symbol] + [light] * _QUIET
    lines = []
    for modules in rows:
        pixels = "".join(("0" if value else "1") * _SCALE for value in modules)
        pixels += "1" * (-len(pixels) % 8)
        lines.append(b"\x00" + int(pixels, 2).to_bytes(len(pixels) // 8, "big"))
    raw = b"".join(line for line in lines for _ in range(_SCALE))
    header = struct.pack(">IIBBBBB", size * _SCALE, size * _SCALE, 1, 0, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(raw, 9))
        + _chunk(b"IEND", b"")
    )


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
