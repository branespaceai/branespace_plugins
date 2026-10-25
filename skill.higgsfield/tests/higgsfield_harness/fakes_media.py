"""Minimal valid images and videos, decoys and size generators for the higgsfield skill tests.

Every file is built here from its format's header fields; none is a real output. Python 3.9 or
later, standard library only.
"""

import struct
import zlib


def png(width=64, height=48, extra=0):
    """A PNG signature, an IHDR chunk with the given size, an IDAT and an IEND."""
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    chunks = b""
    for kind, data in ((b"IHDR", header), (b"IDAT", zlib.compress(b"\0" * 16) + b"\0" * extra)):
        chunks += struct.pack(">I", len(data)) + kind + data
        chunks += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
    end = struct.pack(">I", 0) + b"IEND" + struct.pack(">I", zlib.crc32(b"IEND") & 0xFFFFFFFF)
    return b"\x89PNG\r\n\x1a\n" + chunks + end


def jpeg(width=64, height=48, marker=0xC0, padding=0, sof=True):
    """SOI, an APP0 segment, optional padding segments, an SOF of the given size, EOI."""
    app0 = b"\xff\xe0" + struct.pack(">H", 16) + b"JFIF\0\x01\x01\0\0\x01\0\x01\0\0"
    filler = b""
    while padding > 0:
        size = min(padding, 65533)
        filler += b"\xff\xfe" + struct.pack(">H", size + 2) + b"\0" * size
        padding -= size
    frame = b"\xff" + bytes([marker]) + struct.pack(">HBHHB", 11, 8, height, width, 1)
    frame += b"\x01\x11\x00"
    body = b"\xff\xd8" + app0 + filler + (frame if sof else b"") + b"\xff\xda\x00\x08" + b"\0" * 6
    return body + b"\xff\xd9"


def webp(width=64, height=48, kind="VP8 "):
    """A RIFF WEBP file with one VP8, VP8L or VP8X chunk carrying the size."""
    if kind == "VP8 ":
        payload = b"\x30\x01\x00\x9d\x01\x2a" + struct.pack("<HH", width, height) + b"\0" * 10
    elif kind == "VP8L":
        bits = (width - 1) | ((height - 1) << 14)
        payload = b"\x2f" + struct.pack("<I", bits) + b"\0" * 10
    else:
        payload = b"\x00\x00\x00\x00" + (width - 1).to_bytes(3, "little")
        payload += (height - 1).to_bytes(3, "little")
    chunk = kind.encode("ascii") + struct.pack("<I", len(payload)) + payload
    return b"RIFF" + struct.pack("<I", 4 + len(chunk)) + b"WEBP" + chunk


def mp4(brand=b"isom", size=64):
    box = struct.pack(">I", 24) + b"ftyp" + brand + b"\0\0\0\0" + brand + b"mp41"
    return box + struct.pack(">I", 8 + size) + b"mdat" + b"\0" * size


def mov(size=64):
    return mp4(b"qt  ", size)


DECOYS = {
    "html": b"<!doctype html><html><body>not an image</body></html>",
    "svg": b'<svg xmlns="http://www.w3.org/2000/svg" width="10" height="10"></svg>',
    "gif": b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff!\xf9\x04",
    "json": b'{"status": "completed"}',
    "empty": b"",
    "truncated_png": b"\x89PNG\r\n\x1a\n\x00\x00",
    "avif": b"\x00\x00\x00\x1cftypavif\x00\x00\x00\x00avifmif1miaf",
    "zip": b"PK\x03\x04" + b"\0" * 40,
}


def sized(data, total):
    """data padded with zero bytes to total bytes (after any real content)."""
    return data + b"\0" * max(0, total - len(data))
