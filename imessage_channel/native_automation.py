"""Fixed non-message Apple Events permission worker, run only on explicit setup."""

from __future__ import annotations

import ctypes
import json
import sys

MESSAGES_BUNDLE_ID = "com.apple.MobileSMS"


def automation_status(code: int) -> str:
    return {
        0: "authorized", -1743: "denied", -1744: "needs_consent",
        -600: "not_running", -1712: "timed_out", -128: "cancelled",
    }.get(code, "unknown")


def permission(ask: bool) -> dict:
    if sys.platform != "darwin":
        return {"status": "unsupported", "code": None}
    ctypes.CDLL("/System/Library/Frameworks/Foundation.framework/Foundation")
    objc = ctypes.CDLL("/usr/lib/libobjc.A.dylib")
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = ctypes.c_void_p
    call = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
        ("objc_msgSend", objc)
    )
    call_pointer = ctypes.CFUNCTYPE(
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p,
    )(("objc_msgSend", objc))
    call_string = ctypes.CFUNCTYPE(
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p,
    )(("objc_msgSend", objc))
    call_void = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)(
        ("objc_msgSend", objc)
    )
    selector = objc.sel_registerName
    pool = call(objc.objc_getClass(b"NSAutoreleasePool"), selector(b"new"))
    try:
        string_class = objc.objc_getClass(b"NSString")
        descriptor_class = objc.objc_getClass(b"NSAppleEventDescriptor")
        if not string_class or not descriptor_class:
            return {"status": "unavailable", "code": None}
        bundle = call_string(
            string_class, selector(b"stringWithUTF8String:"), MESSAGES_BUNDLE_ID.encode("ascii"),
        )
        descriptor = call_pointer(
            descriptor_class, selector(b"descriptorWithBundleIdentifier:"), bundle,
        )
        pointer = call(descriptor, selector(b"aeDesc"))
        if not pointer:
            return {"status": "unavailable", "code": None}
        determine = None
        for framework in (
            "/System/Library/Frameworks/CoreServices.framework/CoreServices",
            "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices",
        ):
            try:
                determine = ctypes.CDLL(framework).AEDeterminePermissionToAutomateTarget
                break
            except (OSError, AttributeError):
                continue
        if determine is None:
            return {"status": "unavailable", "code": None}
        determine.argtypes = [
            ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_ubyte,
        ]
        determine.restype = ctypes.c_int32
        wildcard = int.from_bytes(b"****", "big")
        code = int(determine(pointer, wildcard, wildcard, int(ask)))
        return {"status": automation_status(code), "code": code}
    finally:
        if pool:
            call_void(pool, selector(b"drain"))


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in {"status", "request"}:
        return 2
    try:
        result = permission(sys.argv[1] == "request")
    except Exception:
        result = {"status": "unavailable", "code": None}
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
