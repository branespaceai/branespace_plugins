"""Strict bounded JSON-RPC framing; never retain raw diagnostics."""

from __future__ import annotations

import json
import math

MAX_FRAME_BYTES = 1_048_576


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate_key")
        result[key] = value
    return result


def _constant(_value):
    raise ValueError("non_finite_number")


def decode_frame(raw: bytes) -> dict:
    if not raw.endswith(b"\n") or len(raw) > MAX_FRAME_BYTES:
        raise ValueError("invalid_frame")
    try:
        packet = json.loads(
            raw.decode("utf-8"), object_pairs_hook=_object, parse_constant=_constant
        )
    except ValueError, UnicodeError, RecursionError:
        raise ValueError("invalid_frame") from None
    if type(packet) is not dict or packet.get("jsonrpc") != "2.0":
        raise ValueError("invalid_frame")
    # Validate all escaped strings, including those in ignored diagnostics.
    pending = [(packet, 0)]
    while pending:
        value, depth = pending.pop()
        if depth > 24:
            raise ValueError("invalid_frame")
        if type(value) is dict:
            for key, child in value.items():
                key.encode("utf-8")
                pending.append((child, depth + 1))
        elif type(value) is list:
            pending.extend((child, depth + 1) for child in value)
        elif type(value) is str:
            value.encode("utf-8")
        elif type(value) is float:
            # Even a finite JSON spelling may overflow the decoder's float.
            if not math.isfinite(value):
                raise ValueError("invalid_frame")
    return packet


def encode_request(request_id: int, method: str, params: dict) -> bytes:
    raw = (
        json.dumps(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params},
            allow_nan=False,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        + b"\n"
    )
    if len(raw) > MAX_FRAME_BYTES:
        raise ValueError("request_too_large")
    return raw
