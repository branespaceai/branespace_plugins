"""Lark's long-connection frame: the protobuf (proto2) message pbbp2.Frame, coded by hand.

The schema, as both official SDKs generate it (read as documentation, never vendored
or run): ws/pbbp2.pb.go in larksuite/oapi-sdk-go at commit
096eb92a220ce1a42a4c558887f2024a4889abf0, and lark_oapi/ws/pb/pbbp2_pb2.py in
larksuite/oapi-sdk-python at commit 2bff3fbf434a9b6514fc882f7e4bc36ade355bcf:

    message Header { required string key = 1; required string value = 2; }
    message Frame {
      required uint64 SeqID = 1;   required uint64 LogID = 2;
      required int32 service = 3;  required int32 method = 4;
      repeated Header headers = 5;
      optional string payload_encoding = 6;  optional string payload_type = 7;
      optional bytes payload = 8;            optional string LogIDNew = 9;
    }

Encoding writes the fields in that order and always writes 6, 7 and 9, as the Go
SDK's MarshalToSizedBuffer does; payload only when there is one. Decoding refuses
anything malformed: a wrong wire type for a known field, a singular field twice,
a missing required field, invalid UTF-8 or a size bound exceeded. Unknown fields
are skipped, as protobuf requires. A header name may repeat, and Frame.header reads
its first value, as both SDKs do: Headers.GetString in ws/model.go and _get_by_key
in lark_oapi/ws/client.py return the first header with that key.
"""

from __future__ import annotations

from dataclasses import dataclass

CONTROL, DATA = 0, 1  # Frame.method: FrameTypeControl and FrameTypeData in ws/const.go.
MAX_FRAME_BYTES = 1_048_576
MAX_HEADERS = 32
MAX_HEADER_BYTES = 1_024
_UINT64 = 1 << 64
_INT32 = 1 << 31
_WIRE = {1: 0, 2: 0, 3: 0, 4: 0, 5: 2, 6: 2, 7: 2, 8: 2, 9: 2}  # Field number: wire type.


class FrameInvalid(ValueError):
    """Content-free: the bytes are not one well-formed frame."""


@dataclass(frozen=True)
class Frame:
    seq_id: int
    log_id: int
    service: int
    method: int
    headers: tuple[tuple[str, str], ...] = ()
    payload_encoding: str = ""
    payload_type: str = ""
    payload: bytes | None = None
    log_id_new: str = ""

    def header(self, key: str) -> str | None:
        """The first value of the header named `key`, None when there is none."""
        for name, value in self.headers:
            if name == key:
                return value
        return None


def ping(service: int) -> Frame:
    """A control frame of type ping, as NewPingFrame in ws/model.go builds it."""
    return Frame(0, 0, service, CONTROL, (("type", "ping"),))


def _invalid() -> FrameInvalid:
    return FrameInvalid("frame_invalid")


def _read_varint(data: bytes, position: int) -> tuple[int, int]:
    value = shift = 0
    for index in range(position, min(position + 10, len(data))):
        byte = data[index]
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            if value >= _UINT64:
                raise _invalid()
            return value, index + 1
        shift += 7
    raise _invalid()  # Truncated, or longer than ten bytes.


def _fields(data: bytes):
    """(number, wire type, value) of each field in order."""
    position = 0
    while position < len(data):
        key, position = _read_varint(data, position)
        number, wire = key >> 3, key & 7
        if number == 0:
            raise _invalid()
        if wire == 0:
            value, position = _read_varint(data, position)
        elif wire == 2:
            length, position = _read_varint(data, position)
            if length > len(data) - position:
                raise _invalid()
            value, position = data[position : position + length], position + length
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
            if size > len(data) - position:
                raise _invalid()
            value, position = None, position + size
        else:
            raise _invalid()  # Groups (3 and 4) and the unused wire types 6 and 7.
        yield number, wire, value


def _text(value: bytes) -> str:
    try:
        return value.decode("utf-8")
    except UnicodeError:
        raise _invalid() from None


def _int32(value: int) -> int:
    """An int32 field: a negative one arrives sign-extended to ten bytes."""
    if value < _INT32:
        return value
    if value >= _UINT64 - _INT32:
        return value - _UINT64
    raise _invalid()


def _header(data: bytes) -> tuple[str, str]:
    if len(data) > MAX_HEADER_BYTES:
        raise _invalid()
    values = {}
    for number, wire, value in _fields(data):
        if number not in (1, 2):
            continue
        if wire != 2 or number in values:
            raise _invalid()
        values[number] = _text(value)
    if set(values) != {1, 2}:
        raise _invalid()
    return values[1], values[2]


def decode(data: object) -> Frame:
    """One frame from one binary WebSocket message."""
    if type(data) is not bytes or len(data) > MAX_FRAME_BYTES:
        raise _invalid()
    values, headers = {}, []
    for number, wire, value in _fields(data):
        expected = _WIRE.get(number)
        if expected is None:
            continue  # A field this schema does not name.
        if wire != expected:
            raise _invalid()
        if number == 5:
            headers.append(_header(value))
            if len(headers) > MAX_HEADERS:
                raise _invalid()
        elif number in values:
            raise _invalid()
        else:
            values[number] = value
    if not {1, 2, 3, 4} <= set(values):
        raise _invalid()
    return Frame(
        values[1],
        values[2],
        _int32(values[3]),
        _int32(values[4]),
        tuple(headers),
        _text(values.get(6, b"")),
        _text(values.get(7, b"")),
        values.get(8),
        _text(values.get(9, b"")),
    )


def _varint(value: int) -> bytes:
    out = bytearray()
    while value >= 0x80:
        out.append(value & 0x7F | 0x80)
        value >>= 7
    out.append(value)
    return bytes(out)


def _bytes_field(number: int, value: bytes) -> bytes:
    return _varint(number << 3 | 2) + _varint(len(value)) + value


def encode(frame: Frame) -> bytes:
    """The frame's wire form; ValueError for a value its schema cannot hold."""
    if (
        type(frame) is not Frame
        or not all(type(v) is int and 0 <= v < _UINT64 for v in (frame.seq_id, frame.log_id))
        or not all(type(v) is int and -_INT32 <= v < _INT32 for v in (frame.service, frame.method))
        or (frame.payload is not None and type(frame.payload) is not bytes)
        or not all(type(n) is str and type(v) is str for n, v in frame.headers)
    ):
        raise _invalid()
    out = bytearray()
    for number, value in enumerate((frame.seq_id, frame.log_id, frame.service, frame.method), 1):
        out += _varint(number << 3) + _varint(value % _UINT64)
    for name, value in frame.headers:
        out += _bytes_field(5, _bytes_field(1, name.encode()) + _bytes_field(2, value.encode()))
    out += _bytes_field(6, frame.payload_encoding.encode())
    out += _bytes_field(7, frame.payload_type.encode())
    if frame.payload is not None:
        out += _bytes_field(8, frame.payload)
    out += _bytes_field(9, frame.log_id_new.encode())
    if len(out) > MAX_FRAME_BYTES:
        raise _invalid()
    return bytes(out)
