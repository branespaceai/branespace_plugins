"""Content checks (design 8.5): MODEL.sniff, MODEL.media and MODEL.jpeg_size. PNG magic with a
first chunk of length 13 and type IHDR and sides of 1-16,384; JPEG magic and the first SOF marker
(C0-C3, C5-C7, C9-CB, CD-CF) within the first MiB; WebP VP8, VP8L and VP8X sizes; the eleven
MP4 brands and the MOV brand; decoys refused; the type must fit the profile's kind; a declared
type other than the two octet-stream types must equal the sniffed one; text/html is refused
before any byte is looked at.
"""

import struct
from unittest import mock

from higgsfield_harness import fakes_media as media, support as S

SOF = (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF)
NOT_SOF = (0xC4, 0xC8, 0xCC)
BRANDS = (b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ")
BRANDS += (b"dash", b"msnv")
NEUTRAL = ("application/octet-stream", "binary/octet-stream")
MIB = 1024 * 1024


def segment(marker, payload=b""):
    """One JPEG marker segment: FF, the marker, a big-endian length that counts itself."""
    return b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload


def frame(width, height, marker=0xC0):
    return segment(marker, struct.pack(">BHHB", 8, height, width, 1) + b"\x01\x11\x00")


def jpeg_of(*parts):
    """SOI, the given bytes, a start of scan and EOI."""
    return b"\xff\xd8" + b"".join(parts) + b"\xff\xda\x00\x08" + b"\0" * 6 + b"\xff\xd9"


def filler(total):
    """Comment segments of exactly total bytes (0 or at least 4)."""
    count, rest = divmod(total, 60004)
    if 0 < rest < 4:
        count, rest = count - 1, rest + 60004
    parts = [segment(0xFE, b"\0" * 60000)] * count
    return b"".join(parts) + (segment(0xFE, b"\0" * (rest - 4)) if rest else b"")


class MediaCase(S.ScriptTestCase):
    def refused(self, head, declared=None, kind="image"):
        with self.assertRaises(ValueError):
            self.model.media(head, declared, kind)

    def unsniffable(self, head):
        with self.assertRaises(ValueError):
            self.model.sniff(head)


class PngTests(MediaCase):
    def test_magic_and_ihdr_give_the_size(self):
        for width, height in ((64, 48), (1, 1), (16384, 16384), (1, 16384), (8001, 10)):
            self.assertEqual(
                self.model.sniff(media.png(width, height)), ("image/png", width, height)
            )
        self.assertEqual(self.model.sniff(media.png(640, 480)[:32]), ("image/png", 640, 480))

    def test_each_side_is_1_to_16384(self):
        for width, height in ((0, 5), (5, 0), (16385, 5), (5, 16385), (2**31, 1), (2**32 - 1, 7)):
            with self.subTest(size=(width, height)):
                self.unsniffable(media.png(width, height))
                self.refused(media.png(width, height), "image/png")

    def test_the_first_chunk_must_be_ihdr_of_length_13(self):
        good = media.png(64, 48)
        for start, replacement in ((8, b"\x00\x00\x00\x0e"), (8, b"\x00\x00\x00\x0c"), (12, b"IDAT"),
                                   (12, b"ihdr"), (12, b"IHDX"), (8, b"\x00\x00\x01\x0d")):  # fmt: skip
            bad = good[:start] + replacement + good[start + 4 :]
            with self.subTest(bytes=bad[8:16]):
                self.unsniffable(bad)
                self.refused(bad, "image/png")
                self.refused(bad, None)

    def test_a_truncated_png_is_refused(self):
        for head in (media.DECOYS["truncated_png"], media.png()[:23], media.png()[:16], b"\x89PNG"):
            with self.subTest(size=len(head)):
                self.unsniffable(head)


class JpegTests(MediaCase):
    def test_the_magic_gives_a_jpeg_of_unknown_size(self):
        self.assertEqual(self.model.sniff(media.jpeg(640, 480)), ("image/jpeg", None, None))
        self.assertEqual(self.model.sniff(b"\xff\xd8\xff" + b"\0" * 29), ("image/jpeg", None, None))
        self.assertEqual(
            self.model.media(media.jpeg(), None, "image"), ("image/jpeg", "jpg", None, None)
        )

    def test_every_sof_marker_gives_the_size(self):
        for marker in SOF:
            with self.subTest(marker=hex(marker)):
                self.assertEqual(self.model.jpeg_size(media.jpeg(321, 123, marker)), (321, 123))

    def test_c4_c8_and_cc_are_not_frames(self):
        for marker in NOT_SOF:
            with self.subTest(marker=hex(marker)):
                self.assertEqual(self.model.jpeg_size(media.jpeg(321, 123, marker)), (None, None))
                tables = segment(marker, b"\x00" * 20)
                self.assertEqual(self.model.jpeg_size(jpeg_of(tables, frame(77, 55))), (77, 55))

    def test_the_first_frame_wins(self):
        data = jpeg_of(
            segment(0xE1, b"Exif\0\0" + b"\0" * 40), frame(1200, 800, 0xC2), frame(64, 48)
        )
        self.assertEqual(self.model.jpeg_size(data), (1200, 800))

    def test_fill_bytes_and_standalone_markers_are_skipped(self):
        standalone = b"\xff\x01" + b"\xff\xd0" + b"\xff\xd7"
        data = jpeg_of(b"\xff\xff\xff", standalone, segment(0xDB, b"\0" * 65), frame(33, 44))
        self.assertEqual(self.model.jpeg_size(data), (33, 44))

    def test_no_frame_before_the_scan_means_unknown(self):
        cases = [media.jpeg(sof=False), jpeg_of(), b"\xff\xd8\xff\xd9" + frame(9, 9)]
        cases += [b"\xff\xd8" + b"\xff\xda\x00\x08" + frame(9, 9), b"\xff\xd8\x00" + frame(9, 9)]
        cases += [b"\xff\xd8\xff\xe0\x00\x01" + frame(9, 9), b"\xff\xd8\xff\xc0\x00\x0b\x08"]
        cases += [b"\xff\xd8", b""]
        for data in cases:
            with self.subTest(data=data[:12]):
                self.assertEqual(self.model.jpeg_size(data), (None, None))

    def test_only_the_first_mib_is_scanned(self):
        self.assertEqual(self.model.JPEG_SCAN, MIB)
        last = MIB - 9
        inside = b"\xff\xd8" + filler(last - 2) + frame(1024, 768)
        self.assertEqual(len(inside) - len(frame(1024, 768)), last)
        self.assertEqual(self.model.jpeg_size(inside), (1024, 768))
        outside = b"\xff\xd8" + filler(last - 1) + frame(1024, 768)
        self.assertEqual(self.model.jpeg_size(outside), (None, None))
        far = media.jpeg(1024, 768, padding=MIB + 4096)
        self.assertEqual(self.model.jpeg_size(far), (None, None))
        self.assertEqual(self.model.jpeg_size(media.jpeg(1024, 768, padding=200000)), (1024, 768))


class WebpTests(MediaCase):
    def test_vp8_sizes_are_14_bits(self):
        self.assertEqual(self.model.sniff(media.webp(300, 200, "VP8 ")), ("image/webp", 300, 200))
        scaled = bytearray(media.webp(300, 200, "VP8 "))
        scaled[27] |= 0xC0
        scaled[29] |= 0x40
        self.assertEqual(self.model.sniff(bytes(scaled)), ("image/webp", 300, 200))
        self.assertEqual(self.model.sniff(media.webp(16383, 1, "VP8 ")), ("image/webp", 16383, 1))

    def test_vp8l_sizes_are_14_bits_plus_one(self):
        for width, height in ((300, 200), (1, 1), (16384, 16384)):
            found = self.model.sniff(media.webp(width, height, "VP8L"))
            self.assertEqual(found, ("image/webp", width, height))

    def test_vp8x_sizes_are_24_bits_plus_one(self):
        for width, height in ((5000, 3000), (1, 1), (16777216, 2)):
            found = self.model.sniff(media.webp(width, height, "VP8X"))
            self.assertEqual(found, ("image/webp", width, height))

    def test_other_riff_files_and_chunks_are_refused(self):
        good = media.webp(300, 200, "VP8 ")
        for bad in (good[:12] + b"ALPH" + good[16:], good[:12] + b"VP8Y" + good[16:],
                    good[:8] + b"WAVE" + good[12:], good[:27], b"RIFF\0\0\0\0WEBP"):  # fmt: skip
            with self.subTest(bad=bad[8:16]):
                self.unsniffable(bad)


class VideoTests(MediaCase):
    def test_the_eleven_mp4_brands(self):
        self.assertEqual(self.model.MP4_BRANDS, BRANDS)
        for brand in BRANDS:
            with self.subTest(brand=brand):
                self.assertEqual(self.model.sniff(media.mp4(brand)), ("video/mp4", None, None))
                self.assertEqual(self.model.media(media.mp4(brand), "video/mp4", "video"),
                                 ("video/mp4", "mp4", None, None))  # fmt: skip

    def test_the_mov_brand(self):
        self.assertEqual(self.model.sniff(media.mov()), ("video/quicktime", None, None))
        found = self.model.media(media.mov(), "video/quicktime", "video")
        self.assertEqual(found, ("video/quicktime", "mov", None, None))

    def test_other_brands_are_refused(self):
        for brand in (
            b"avif",
            b"heic",
            b"mif1",
            b"3gp4",
            b"M4A ",
            b"qt\0\0",
            b"QT  ",
            b"crx ",
            b"MP41",
        ):
            with self.subTest(brand=brand):
                self.unsniffable(media.mp4(brand))
                self.refused(media.mp4(brand), None, "video")
                self.refused(media.mp4(brand), "application/octet-stream", "video")

    def test_ftyp_must_be_at_offset_4(self):
        for bad in (b"\0\0\0\0\0ftypisom" + b"\0" * 20, b"ftypisom" + b"\0" * 24, b"\0" * 32):
            self.unsniffable(bad)


class DecoyAndAgreementTests(MediaCase):
    """Decoys, the kind, the declared type, and the text/html refusal."""

    def test_decoys_are_refused_for_both_kinds(self):
        self.assertEqual(sorted(media.DECOYS), ["avif", "empty", "gif", "html", "json", "svg",
                                                "truncated_png", "zip"])  # fmt: skip
        for name, data in media.DECOYS.items():
            with self.subTest(decoy=name):
                self.unsniffable(data)
                for kind in ("image", "video"):
                    for declared in (None,) + NEUTRAL:
                        self.refused(data, declared, kind)

    def test_the_type_must_fit_the_kind(self):
        images = (
            media.png(),
            media.jpeg(),
            media.webp(),
            media.webp(kind="VP8L"),
            media.webp(kind="VP8X"),
        )
        for data in images:
            self.refused(data, None, "video")
            self.assertEqual(self.model.media(data, None, "image")[0][:6], "image/")
        for data in (media.mp4(), media.mp4(b"dash"), media.mov()):
            self.refused(data, None, "image")
            self.assertEqual(self.model.media(data, None, "video")[0][:6], "video/")

    def test_each_type_gives_its_extension(self):
        cases = [(media.png(64, 48), ("image/png", "png", 64, 48))]
        cases += [(media.jpeg(64, 48), ("image/jpeg", "jpg", None, None))]
        cases += [(media.webp(64, 48), ("image/webp", "webp", 64, 48))]
        self.assertEqual(self.model.IMAGE_TYPES, {"image/jpeg": "jpg", "image/png": "png",
                                                  "image/webp": "webp"})  # fmt: skip
        self.assertEqual(self.model.VIDEO_TYPES, {"video/mp4": "mp4", "video/quicktime": "mov"})
        for data, expected in cases:
            self.assertEqual(self.model.media(data, None, "image"), expected)

    def test_a_declared_type_must_equal_the_sniffed_one(self):
        cases = [
            (media.png(), "image/png"),
            (media.jpeg(), "image/jpeg"),
            (media.webp(), "image/webp"),
        ]
        others = ("image/png", "image/jpeg", "image/webp", "image/gif", "video/mp4", "text/plain")
        for data, own in cases:
            for declared in others + ("application/json", "image/*", "multiple"):
                with self.subTest(own=own, declared=declared):
                    if declared == own:
                        self.assertEqual(self.model.media(data, declared, "image")[0], own)
                    else:
                        self.refused(data, declared, "image")
        self.refused(media.mp4(), "video/quicktime", "video")
        self.refused(media.mov(), "video/mp4", "video")
        self.refused(media.mp4(), "image/png", "video")

    def test_the_comparison_is_exact(self):
        for declared in ("image/png; charset=binary", "IMAGE/PNG", " image/png", "image/png "):
            self.refused(media.png(), declared, "image")

    def test_the_two_octet_stream_types_and_no_type_pass(self):
        for declared in (None,) + NEUTRAL:
            with self.subTest(declared=declared):
                self.assertEqual(self.model.media(media.png(), declared, "image")[0], "image/png")
                self.assertEqual(
                    self.model.media(media.mov(), declared, "video")[0], "video/quicktime"
                )
        self.assertEqual(self.model.NEUTRAL_TYPES, NEUTRAL)

    def test_text_html_is_refused_before_the_bytes_are_sniffed(self):
        looked = mock.Mock(side_effect=AssertionError("the bytes were sniffed"))
        with mock.patch.object(self.model, "sniff", looked):
            for data, kind in (
                (media.png(), "image"),
                (media.mp4(), "video"),
                (media.DECOYS["html"], "image"),
            ):
                with self.subTest(kind=kind):
                    self.refused(data, "text/html", kind)
        self.assertEqual(looked.call_count, 0)
        self.refused(media.png(), "text/html")

    def test_the_first_32_bytes_decide_the_type_and_the_size(self):
        for data in (media.png(640, 480), media.webp(640, 480, "VP8 "), media.webp(640, 480, "VP8L"),
                     media.webp(640, 480, "VP8X"), media.jpeg(640, 480), media.mp4(), media.mov()):  # fmt: skip
            with self.subTest(head=data[:16]):
                self.assertEqual(self.model.sniff(data[:32]), self.model.sniff(data))

    def test_a_jpeg_size_never_comes_from_the_sniff(self):
        small = jpeg_of(frame(12, 34))
        self.assertLessEqual(small.index(b"\xff\xc0") + 9, 32)
        self.assertEqual(self.model.sniff(small[:32]), ("image/jpeg", None, None))
        self.assertEqual(self.model.jpeg_size(small), (12, 34))

    def test_a_neutral_type_never_lets_the_wrong_kind_through(self):
        for declared in NEUTRAL:
            self.refused(media.png(), declared, "video")
            self.refused(media.webp(), declared, "video")
            self.refused(media.mp4(), declared, "image")
            self.refused(media.mov(), declared, "image")

    def test_the_sniffed_type_must_be_one_of_the_five(self):
        for data in (
            media.DECOYS["gif"],
            media.DECOYS["svg"],
            media.DECOYS["zip"],
            b"BM" + b"\0" * 30,
        ):
            for kind in ("image", "video"):
                self.refused(data, None, kind)
        self.assertEqual(len(self.model.IMAGE_TYPES) + len(self.model.VIDEO_TYPES), 5)
