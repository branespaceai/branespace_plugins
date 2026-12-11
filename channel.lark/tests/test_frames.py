"""The protobuf frame codec against frames built by hand from the pbbp2 schema."""

from __future__ import annotations

import unittest

from lark_channel import frames
from lark_channel.frames import CONTROL, DATA, Frame, FrameInvalid

# A ping for service 42 laid out as the Go SDK's MarshalToSizedBuffer writes it:
# fields 1-4 as varints, one header (type=ping), then empty fields 6, 7 and 9.
PING_42 = bytes.fromhex(
    "0800"  # 1 SeqID = 0
    "1000"  # 2 LogID = 0
    "182a"  # 3 service = 42
    "2000"  # 4 method = 0 (control)
    "2a0c" "0a0474797065" "120470696e67"  # 5 headers: key "type", value "ping"
    "3200" "3a00" "4a00"  # 6 payload_encoding, 7 payload_type, 9 LogIDNew: empty
)  # fmt: skip
# 33554678 = 0x20000F6 as a varint: 0xF6, 0x81, 0x80, 0x10.
SERVICE = bytes.fromhex("f6818010")


def varint(value: int) -> bytes:
    out = bytearray()
    while value >= 0x80:
        out.append(value & 0x7F | 0x80)
        value >>= 7
    return bytes(out) + bytes((value,))


def field(number: int, value: bytes) -> bytes:
    """A length-delimited field."""
    return varint(number << 3 | 2) + varint(len(value)) + value


def header(key: bytes, value: bytes) -> bytes:
    return field(5, field(1, key) + field(2, value))


# A data frame as the Python SDK writes one: only the fields that are set.
EVENT = (
    b"\x08\x05\x10\x07\x18" + SERVICE + b"\x20\x01"
    + header(b"type", b"event")
    + header(b"message_id", b"m-1")
    + header(b"sum", b"1")
    + header(b"seq", b"0")
    + field(8, b'{"schema":"2.0"}')
)  # fmt: skip


class DecodeTests(unittest.TestCase):
    def test_a_go_ping_decodes_to_its_fields(self):
        self.assertEqual(
            frames.decode(PING_42),
            Frame(0, 0, 42, CONTROL, (("type", "ping"),), "", "", None, ""),
        )

    def test_a_python_data_frame_decodes_with_defaults_for_unset_fields(self):
        frame = frames.decode(EVENT)
        self.assertEqual(
            (frame.seq_id, frame.log_id, frame.service, frame.method), (5, 7, 33554678, DATA)
        )
        self.assertEqual(frame.header("type"), "event")
        self.assertEqual(frame.header("message_id"), "m-1")
        self.assertIsNone(frame.header("trace_id"))
        self.assertEqual(frame.payload, b'{"schema":"2.0"}')
        self.assertEqual(
            (frame.payload_encoding, frame.payload_type, frame.log_id_new), ("", "", "")
        )

    def test_a_negative_int32_arrives_as_ten_bytes(self):
        data = b"\x08\x00\x10\x00\x18" + b"\xff" * 9 + b"\x01" + b"\x20\x00"
        self.assertEqual(frames.decode(data).service, -1)

    def test_unknown_fields_of_every_wire_type_are_skipped(self):
        unknown = (
            b"\x78\x01"  # 15, varint
            + b"\x81\x01" + b"\x00" * 8  # 16, fixed64
            + b"\x8d\x01" + b"\x00" * 4  # 17, fixed32
            + b"\x92\x01\x02ab"  # 18, length-delimited
        )  # fmt: skip
        self.assertEqual(frames.decode(PING_42 + unknown), frames.decode(PING_42))
        inner = field(1, b"type") + b"\x18\x07" + field(2, b"ping")  # 3 is unknown in Header
        self.assertEqual(
            frames.decode(b"\x08\x00\x10\x00\x18\x2a\x20\x00" + field(5, inner)).headers,
            (("type", "ping"),),
        )

    def test_malformed_frames_are_refused(self):
        base = b"\x08\x00\x10\x00\x18\x2a\x20\x00"
        cases = {
            "truncated varint": b"\x08\x80",
            "eleven-byte varint": b"\x08" + b"\x80" * 10 + b"\x00" + base[2:],
            "varint past 2**64": b"\x08" + b"\xff" * 9 + b"\x02" + base[2:],
            "length past the end": base + b"\x42\x05ab",
            "fixed64 past the end": base + b"\x81\x01\x00",
            "field number zero": b"\x00\x00" + base,
            "group wire type": base + b"\x7b",
            "reserved wire type": base + b"\x7e",
            "known field, wrong wire type": b"\x0a\x00" + base[2:],
            "header as a varint": base + b"\x28\x01",
            "payload as a varint": base + b"\x40\x01",
            "singular field twice": base + b"\x18\x2b",
            "missing method": base[:6],
            "missing seq id": base[2:],
            "int32 out of range": b"\x08\x00\x10\x00\x18\x80\x80\x80\x80\x08\x20\x00",
            "header without value": base + field(5, field(1, b"type")),
            "header key twice": base + field(5, field(1, b"a") + field(1, b"b") + field(2, b"c")),
            "header value as varint": base + field(5, field(1, b"a") + b"\x10\x01"),
            "invalid UTF-8 header": base + header(b"type", b"\xff"),
            "invalid UTF-8 field": base + field(6, b"\xc3"),
        }
        for name, data in cases.items():
            with self.subTest(case=name), self.assertRaises(FrameInvalid):
                frames.decode(data)

    def test_a_repeated_header_name_is_kept_and_read_by_its_first_value(self):
        # As both SDKs read headers: Headers.GetString in ws/model.go and _get_by_key in
        # lark_oapi/ws/client.py return the first one with the key.
        base = b"\x08\x00\x10\x00\x18\x2a\x20\x00"
        data = base + header(b"type", b"event") + header(b"sum", b"1") + header(b"type", b"card")
        frame = frames.decode(data)
        self.assertEqual(frame.headers, (("type", "event"), ("sum", "1"), ("type", "card")))
        self.assertEqual(frame.header("type"), "event")
        self.assertEqual(frames.decode(frames.encode(frame)).headers, frame.headers)

    def test_size_and_header_count_are_bounded(self):
        base = b"\x08\x00\x10\x00\x18\x2a\x20\x00"
        largest = field(1, b"k") + field(2, b"v" * 1018)
        self.assertEqual(len(largest), frames.MAX_HEADER_BYTES)
        self.assertEqual(frames.decode(base + field(5, largest)).header("k"), "v" * 1018)
        with self.assertRaises(FrameInvalid):
            frames.decode(base + field(5, largest + b"\x18\x01"))  # One byte more.
        many = b"".join(header(b"h%d" % i, b"v") for i in range(frames.MAX_HEADERS))
        self.assertEqual(len(frames.decode(base + many).headers), frames.MAX_HEADERS)
        with self.assertRaises(FrameInvalid):
            frames.decode(base + many + header(b"one-more", b"v"))
        with self.assertRaises(FrameInvalid):
            frames.decode(b"\x00" * (frames.MAX_FRAME_BYTES + 1))
        for value in (None, "text", bytearray(PING_42)):
            with self.subTest(value=value), self.assertRaises(FrameInvalid):
                frames.decode(value)


class EncodeTests(unittest.TestCase):
    def test_a_ping_is_byte_for_byte_the_go_layout(self):
        self.assertEqual(frames.encode(frames.ping(42)), PING_42)

    def test_a_payload_is_written_only_when_present_and_round_trips(self):
        frame = Frame(5, 7, 33554678, DATA, (("type", "event"), ("biz_rt", "3")), payload=b"{}")
        data = frames.encode(frame)
        self.assertIn(b"\x18" + SERVICE + b"\x20\x01", data)
        self.assertIn(field(8, b"{}"), data)
        self.assertEqual(frames.decode(data), frame)
        self.assertNotIn(b"\x42", frames.encode(frames.ping(1)))

    def test_negative_int32_is_sign_extended_like_go(self):
        data = frames.encode(Frame(0, 0, -1, CONTROL))
        self.assertTrue(data.startswith(b"\x08\x00\x10\x00\x18" + b"\xff" * 9 + b"\x01"))
        self.assertEqual(frames.decode(data).service, -1)

    def test_values_the_schema_cannot_hold_are_refused(self):
        for frame in (
            Frame(-1, 0, 0, 0),
            Frame(2**64, 0, 0, 0),
            Frame(0, 0, 2**31, 0),
            Frame(0, 0, 0, -(2**31) - 1),
            Frame(0, 0, 0, 0, payload="text"),
            Frame(0, 0, 0, 0, headers=(("type", 1),)),
            Frame(True, 0, 0, 0),
            Frame(0, 0, 0, 0, payload=b"x" * frames.MAX_FRAME_BYTES),
            "frame",
        ):
            with self.subTest(frame=repr(frame)[:60]), self.assertRaises(FrameInvalid):
                frames.encode(frame)


if __name__ == "__main__":
    unittest.main()
