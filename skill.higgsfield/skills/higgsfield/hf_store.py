"""Every local file of the Branespace higgsfield skill: the state root, its lock, state.key, the
caps and reflected-key files, reviews, receipts, their guards and counts.

hf_rest.py loads this module by its explicit path after its self-check; the other entry scripts
reach it through hf_rest.py. Beside hf_results.py, which uses its primitives, it is the only code
of the skill that opens, writes, renames or deletes a file, and the only one that takes a lock.
On POSIX every file is checked on an open descriptor: the
user's own, not a link, no hard link, no group or other bits, read whole. On Windows a path must
show no reparse point; ownership and ACLs are not checked. A durable write goes to a temporary
name, is flushed (F_FULLFSYNC where it exists, else fsync), renamed into place, and the folder is
flushed. The Windows Known Folder lookup is the one native call outside os_vault.py. Standard
library only, Python 3.9 or later.
"""

import calendar
import contextlib
import ctypes
import json
import math
import os
import re
import stat
import sys
import time

try:
    import fcntl
except ImportError:  # Windows: msvcrt locks instead
    fcntl = None
try:
    import msvcrt
except ImportError:  # POSIX: fcntl locks instead
    msvcrt = None

VERSION, NT, MAX_FILE, REVIEWS_KEPT, READ_CHUNK = "0.1.0", os.name == "nt", 65536, 20, 65536
ROOTS = {"darwin": ("Library", "Application Support", "Branespace", "Higgsfield")}
OTHER_ROOT = (".local", "share", "branespace", "higgsfield")
WINDOWS_ROOT, SCHEMA = ("Branespace", "Higgsfield"), "branespace.skill.higgsfield."
DEFAULT_CAPS, CAP_BOUNDS = {"images": 10, "videos": 2}, {"images": 50, "videos": 10}
CAP_WINDOW = 86400  # the caps count the attempts of the last 24 hours (7.8)
REPARSE_POINT, LSTAT, BINARY = 0x400, os.lstat, getattr(os, "O_BINARY", 0)
STATUSES = ("queued", "in_progress", "completed", "failed", "nsfw", "canceled")
TERMINAL = ("completed", "failed", "nsfw", "canceled")
STATES = ("pricing", "dispatching", "submitted", "accepted_unverified", "outcome_unknown")
STATES += ("refused", "not_sent")
STAGES = ("price_check", "dispatch", "final", "settled", "replayed", "confirmed")
BLOCKING = ("dispatching", "outcome_unknown", "accepted_unverified")
COUNTED = ("dispatching", "submitted", "accepted_unverified", "outcome_unknown")
REPLAY_STATES = ("dispatching", "returned", "refused", "unknown", "not_sent")
REPLAY_COUNTED = ("dispatching", "returned", "unknown")
PRICING_REASONS = ("price_above_max", "estimate_refused", "price_check_failed", "stopped")
PRICING_REASONS += ("deadline",)
DISPATCH_REASONS = ("review_not_consumed", "stopped", "deadline", "connect_failed", "tls_failed")
CANCEL_STATES = ("none", "dispatching", "accepted", "too_late", "refused", "unknown", "not_sent")
CANCEL_MOVES = {"none": ("dispatching",), "not_sent": ("dispatching",)}
CANCEL_MOVES["dispatching"] = ("accepted", "too_late", "refused", "unknown", "not_sent")
VERDICTS, MAX_REPLAYS = ("replayed", "confirmed", "created", "not_created"), 3
RECEIPT_KEYS = ("schema", "receipt", "created", "updated", "kind", "profile", "route")
RECEIPT_KEYS += ("key_fp", "review", "review_turn", "generate_turn", "repeat_of", "body_sha")
RECEIPT_KEYS += ("fingerprint", "placeholder", "priced_sha", "estimate_usd", "max_usd")
RECEIPT_KEYS += ("fresh_usd", "fresh_credits", "idempotency_key", "pending_body", "state")
RECEIPT_KEYS += ("stage", "reason", "http_status", "correlation_id", "request_id")
RECEIPT_KEYS += ("provider_status", "provider_checked", "outputs", "cancellation", "results")
RECEIPT_KEYS += ("replays", "resolution")
FROZEN = ("schema", "receipt", "created", "kind", "profile", "route", "key_fp", "review")
FROZEN += ("review_turn", "generate_turn", "repeat_of", "body_sha", "fingerprint", "placeholder")
FROZEN += ("priced_sha", "estimate_usd", "max_usd", "idempotency_key")
REVIEW_KEYS = ("schema", "review", "created", "expires", "turn", "profile", "route", "kind")
REVIEW_KEYS += ("key_fp", "body_sha", "placeholder", "priced_sha", "estimate_usd")
REVIEW_KEYS += ("estimate_credits", "max_usd", "expect", "confirm_sha256", "repeat_of")
RESULT_KEYS = ("bytes", "file", "height", "sha256", "type", "width")
NO_CANCEL = {"state": "none", "at": None, "http_status": None}
# Which keys each move out of pricing or dispatching may change (6.8); updated always changes.
_OUTCOME = {"state", "stage", "http_status", "correlation_id"}
MOVES = {("pricing", "dispatching"): {"state", "stage", "pending_body", "fresh_usd"}}
MOVES[("pricing", "dispatching")].add("fresh_credits")
MOVES[("pricing", "not_sent")] = _OUTCOME | {"reason", "fresh_usd", "fresh_credits"}
MOVES[("dispatching", "submitted")] = _OUTCOME | {"pending_body", "request_id", "provider_status"}
MOVES[("dispatching", "submitted")].add("provider_checked")
MOVES[("dispatching", "refused")] = _OUTCOME | {"pending_body"}
MOVES[("dispatching", "not_sent")] = _OUTCOME | {"pending_body", "reason"}
MOVES[("dispatching", "outcome_unknown")] = set(_OUTCOME)
MOVES[("dispatching", "accepted_unverified")] = _OUTCOME | {"request_id"}
REPLAYED = {"replays", "state", "stage", "request_id", "provider_status", "pending_body"}
REPLAYED.add("resolution")
CONFIRMED = {"state", "stage", "provider_status", "provider_checked", "pending_body", "resolution"}
_HEX16, _HEX64 = re.compile("[0-9a-f]{16}"), re.compile("[0-9a-f]{64}")
_UTC = re.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_MONEY = re.compile("[0-9]{1,40}([.][0-9]{1,40})?")
_UUID = re.compile("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_UUID4 = re.compile("[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
_CORRELATION, _STAMP = re.compile("[A-Za-z0-9._:-]{1,128}"), re.compile("g-[0-9a-f]{32}")
_NAME, _TEMPORARY = re.compile("([0-9a-f]{16})[.]json"), re.compile("[.][0-9a-f]{16}[.]tmp")
_PART, _RESULT = (
    re.compile("[.]output-[1-4][.]part"),
    re.compile("(image-[1-4]|video)[.][a-z0-9]{3,4}"),
)
_ROUTE, _PROFILE = re.compile("[a-z0-9.-]+(/[a-z0-9.-]+){0,3}"), re.compile("[a-z]{1,16}")


class Refused(Exception):
    """A refusal with a fixed error code; it never carries a value from a file."""

    def __init__(self, code, **extra):
        super().__init__(code)
        self.code, self.extra = code, extra


class GUID(ctypes.Structure):
    _fields_ = [("Data1", ctypes.c_uint32), ("Data2", ctypes.c_uint16), ("Data3", ctypes.c_uint16)]
    _fields_ += [("Data4", ctypes.c_ubyte * 8)]


_LOCAL_APP_DATA = (0x9D, 0x55, 0x7B, 0x8E, 0x7F, 0x15, 0x70, 0x91)
FOLDERID_LocalAppData = GUID(0xF1B32785, 0x6FBA, 0x4FCF, (ctypes.c_ubyte * 8)(*_LOCAL_APP_DATA))


def known_folder(shell32=None, ole32=None):
    """Windows LocalAppData by SHGetKnownFolderPath; the buffer is freed whether the call
    succeeds or fails. Tests give the two doubles."""
    shell32 = shell32 if shell32 is not None else ctypes.WinDLL("shell32")
    ole32 = ole32 if ole32 is not None else ctypes.WinDLL("ole32")
    function, pointer = shell32.SHGetKnownFolderPath, ctypes.POINTER(ctypes.c_void_p)
    function.argtypes = [ctypes.POINTER(GUID), ctypes.c_uint32, ctypes.c_void_p, pointer]
    function.restype = ctypes.c_int32  # an HRESULT is signed
    ole32.CoTaskMemFree.argtypes, ole32.CoTaskMemFree.restype = [ctypes.c_void_p], None
    buffer = ctypes.c_void_p()
    try:
        result = function(ctypes.byref(FOLDERID_LocalAppData), 0, None, ctypes.byref(buffer))
        if result != 0 or not buffer.value:
            raise Refused("state_unsafe")
        return ctypes.wstring_at(buffer.value)
    finally:
        ole32.CoTaskMemFree(buffer)


def root(home, platform=None, local=None):
    """The state root by platform, from the account home or the Known Folder only, never from
    a process variable, so Core and the user's terminal agree."""
    platform = platform or sys.platform
    if platform == "win32":
        return os.path.join((local or known_folder)(), *WINDOWS_ROOT)
    if not isinstance(home, str) or not home.startswith("/"):
        raise Refused("state_unsafe")
    return os.path.join(home, *ROOTS.get(platform, OTHER_ROOT))


def shown(path, home):
    """A path as printed, with the account home replaced by ~."""
    base = home.rstrip("/") if isinstance(home, str) and home.startswith("/") else None
    return "~" + path[len(base) :] if base and path.startswith(base + "/") else path


def utc_text(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(int(epoch)))


def epoch(text):
    return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))


def born(path):
    """A folder's birth time where the system keeps one, else its last status change."""
    try:
        info = os.stat(path, follow_symlinks=False)
    except (OSError, ValueError):
        return None
    return getattr(info, "st_birthtime", None) or info.st_ctime


def new_uuid():
    """A random lowercase UUID4 text: a receipt's Idempotency-Key, or signin's probe."""
    raw = bytearray(os.urandom(16))
    raw[6], raw[8] = raw[6] & 0x0F | 0x40, raw[8] & 0x3F | 0x80
    text = raw.hex()
    return "-".join((text[:8], text[8:12], text[12:16], text[16:20], text[20:]))


def flush(descriptor):
    """Push a file or folder to the drive: F_FULLFSYNC on macOS, where fsync may not."""
    if fcntl is not None and hasattr(fcntl, "F_FULLFSYNC"):
        fcntl.fcntl(descriptor, fcntl.F_FULLFSYNC)
    else:
        os.fsync(descriptor)


def flush_folder(folder):
    if not NT:
        flush(folder)


def _private(info, kind):
    """POSIX: the user's own folder with mode 0700, or file with only owner read and write
    bits and one link."""
    if not kind(info.st_mode) or info.st_uid != os.getuid():
        return False
    if kind is stat.S_ISDIR:
        return stat.S_IMODE(info.st_mode) == 0o700
    return not info.st_mode & 0o7177 and info.st_nlink == 1


def _plain(info, kind):
    """Windows: the right kind of object and no reparse point."""
    return kind(info.st_mode) and not getattr(info, "st_file_attributes", 0) & REPARSE_POINT


def _join(folder, name):
    return name if folder is None else os.path.join(folder, name)


def directory(path, missing, unsafe, folder=None):
    """An open, private folder: a descriptor on POSIX, a checked path on Windows."""
    try:
        if NT:
            if not _plain(LSTAT(_join(folder, path)), stat.S_ISDIR):
                raise Refused(unsafe)
            return _join(folder, path)
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=folder)
    except FileNotFoundError:
        raise Refused(missing) from None
    except OSError:
        raise Refused(unsafe) from None
    if not _private(os.fstat(descriptor), stat.S_ISDIR):
        os.close(descriptor)
        raise Refused(unsafe)
    return descriptor


def _open_file(folder, name, flags, mode=0o600):
    """POSIX: relative to the folder's descriptor, never following a link. Windows: by path,
    binary, refusing an existing object that is not a plain file."""
    if not NT:
        return os.open(name, flags | os.O_NOFOLLOW, mode, dir_fd=folder)
    try:
        info = LSTAT(_join(folder, name))
    except FileNotFoundError:
        info = None
    if info is not None and not _plain(info, stat.S_ISREG):
        raise PermissionError("not a plain file")
    return os.open(_join(folder, name), flags | BINARY, mode)


def _mkdir(folder, name):
    if NT:
        os.mkdir(_join(folder, name), 0o700)
    else:
        os.mkdir(name, 0o700, dir_fd=folder)
    flush_folder(folder)


def _read(folder, name, missing, unsafe, invalid):
    """The whole of one private file; one that changed while it was read holds nothing."""
    try:
        descriptor = _open_file(folder, name, os.O_RDONLY | (0 if NT else os.O_NONBLOCK))
    except FileNotFoundError:
        raise Refused(missing) from None
    except OSError:
        raise Refused(unsafe) from None
    chunks = []
    try:
        info = os.fstat(descriptor)
        if not NT and not _private(info, stat.S_ISREG):
            raise Refused(unsafe)
        while sum(map(len, chunks)) <= MAX_FILE:
            chunk = os.read(descriptor, MAX_FILE + 1 - sum(map(len, chunks)))
            if not chunk:
                break
            chunks.append(chunk)
    except OSError:
        raise Refused(unsafe) from None
    finally:
        os.close(descriptor)
    data = b"".join(chunks)
    if info.st_size > MAX_FILE or len(data) != info.st_size:
        raise Refused(invalid)
    return data


def _write_all(descriptor, data):
    view = memoryview(data)
    while view:
        view = view[os.write(descriptor, view) :]


def _create(folder, name, data):
    """Create one new file, mode 0600, write it whole and flush it; never replace or follow."""
    descriptor = _open_file(folder, name, os.O_WRONLY | os.O_CREAT | os.O_EXCL)
    complete = False
    try:
        _write_all(descriptor, data)
        flush(descriptor)
        complete = True
    finally:
        os.close(descriptor)
        if not complete:
            _quiet_unlink(folder, name)


def _unlink(folder, name):
    if NT:
        os.unlink(_join(folder, name))
    else:
        os.unlink(name, dir_fd=folder)


def _quiet_unlink(folder, name):
    with contextlib.suppress(OSError):
        _unlink(folder, name)


def _replace(folder, data, temporary, name):
    """Write a temporary file, rename it into place and flush the folder."""
    _create(folder, temporary, data)
    if NT:
        os.replace(_join(folder, temporary), _join(folder, name))
    else:
        os.replace(temporary, name, src_dir_fd=folder, dst_dir_fd=folder)
    flush_folder(folder)


def _remove(folder, name):
    try:
        _unlink(folder, name)
    except FileNotFoundError:
        return
    flush_folder(folder)


def _listdir(folder):
    return [] if folder is None else os.listdir(folder)


def _exists(folder, name):
    try:
        if NT:
            LSTAT(_join(folder, name))
        else:
            os.stat(name, dir_fd=folder, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def close(*handles):
    for handle in handles:
        if type(handle) is int:
            with contextlib.suppress(OSError):
                os.close(handle)


def lock(folder, name, unsafe):
    """Create or open a lock file, mode 0600, and hold an exclusive lock until unlock()."""
    try:
        descriptor = _open_file(folder, name, os.O_RDWR | os.O_CREAT)
    except OSError:
        raise Refused(unsafe) from None
    try:
        if NT:
            os.lseek(descriptor, 0, 0)
            msvcrt.locking(descriptor, msvcrt.LK_NBLCK, 1)
        else:
            if not _private(os.fstat(descriptor), stat.S_ISREG):
                raise Refused(unsafe)
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except Refused:
        os.close(descriptor)
        raise
    except OSError as error:
        os.close(descriptor)
        raise Refused("busy" if NT or isinstance(error, BlockingIOError) else unsafe) from None
    return descriptor


def unlock(descriptor):
    if descriptor is not None and NT:
        with contextlib.suppress(OSError):
            os.lseek(descriptor, 0, 0)
            msvcrt.locking(descriptor, msvcrt.LK_UNLCK, 1)
    close(descriptor)


def _refuse(value):
    raise ValueError("refused JSON value")


def _unique(pairs):
    keys = [key for key, _ in pairs]
    return dict(pairs) if len(keys) == len(set(keys)) else _refuse(pairs)


def _finite(digits):
    value = float(digits)
    return value if math.isfinite(value) else _refuse(digits)


def decode(raw):
    """A strict JSON object: UTF-8, no duplicate key, NaN, Infinity or 41-digit integer."""
    hooks = {"object_pairs_hook": _unique, "parse_constant": _refuse, "parse_float": _finite}
    hooks["parse_int"] = lambda digits: int(digits) if len(digits) <= 40 else _refuse(digits)
    try:
        value = json.loads(raw.decode("utf-8"), **hooks)
    except (ValueError, RecursionError):
        raise ValueError("not strict JSON") from None
    if not isinstance(value, dict):
        raise ValueError("not an object")
    return value


def _encode(value, indent=None):
    text = json.dumps(value, ensure_ascii=True, sort_keys=True, indent=indent, allow_nan=False)
    return (text + "\n").encode("ascii")


# The state root: state.lock, state.key, caps.json, reflected.json, reviews/, receipts/, results/.
class State:
    def __init__(self, path, folder, reviews, receipts):
        self.path, self.folder, self.reviews, self.receipts = path, folder, reviews, receipts
        self.lock = None

    def close(self):
        unlock(self.lock)
        close(self.reviews, self.receipts, self.folder)
        self.lock = self.reviews = self.receipts = self.folder = None


def open_state(path, create):
    """The state root and its two record folders; state_missing when absent and not created."""
    if create:
        try:
            os.makedirs(os.path.dirname(path), 0o700, exist_ok=True)
            if not os.path.lexists(path):
                os.mkdir(path, 0o700)
        except OSError:
            raise Refused("state_unsafe") from None
    folder, parts = directory(path, "state_missing", "state_unsafe"), []
    try:
        for name in ("reviews", "receipts"):
            if create and not _exists(folder, name):
                _mkdir(folder, name)
            try:
                parts.append(directory(name, "state_missing", "state_unsafe", folder))
            except Refused as refused:
                if create or refused.code != "state_missing":
                    raise
                parts.append(None)
    except (Refused, OSError) as error:
        close(*parts, folder)
        raise error if isinstance(error, Refused) else Refused("state_unsafe") from None
    return State(path, folder, *parts)


def lock_state(state, now_text):
    """Take state.lock, remove only the temporary names and parts this skill writes, then
    settle the records of dead processes."""
    state.lock = lock(state.folder, "state.lock", "state_unsafe")
    try:
        for folder in (state.reviews, state.receipts):
            for name in _listdir(folder):
                if _TEMPORARY.fullmatch(name):
                    _unlink(folder, name)
            if folder is not None:
                flush_folder(folder)
        for name in (".caps.json.tmp", ".reflected.json.tmp"):
            _remove(state.folder, name)
        if not NT and _exists(state.folder, "results"):
            results = directory("results", "results_unsafe", "results_unsafe", state.folder)
            try:
                for name in filter(_HEX16.fullmatch, os.listdir(results)):
                    folder = directory(name, "results_unsafe", "results_unsafe", results)
                    for part in filter(_PART.fullmatch, os.listdir(folder)):
                        _remove(folder, part)
                    close(folder)
            finally:
                close(results)
    except OSError:
        raise Refused("state_unsafe") from None
    settle(state, now_text)


def records_exist(state):
    folders = (state.reviews, state.receipts)
    return any(_NAME.fullmatch(name) for folder in folders for name in _listdir(folder))


def state_key(state, create=True):
    """The 32 bytes of state.key, which keys every digest; None when it is missing and not
    made. Made under the lock before the first record; missing while records exist is
    state_unsafe, so that a lost key never lifts a guard."""
    try:
        raw = _read(state.folder, "state.key", "absent", "state_unsafe", "state_unsafe")
    except Refused as refused:
        if refused.code != "absent" or records_exist(state):
            raise Refused("state_unsafe") from None
        if not create:
            return None
        try:
            _create(state.folder, "state.key", (os.urandom(32).hex() + "\n").encode("ascii"))
            flush_folder(state.folder)
        except OSError:
            raise Refused("state_unsafe") from None
        raw = _read(state.folder, "state.key", "state_unsafe", "state_unsafe", "state_unsafe")
    if len(raw) != 65 or re.fullmatch(b"[0-9a-f]{64}\n", raw) is None:
        raise Refused("state_unsafe")
    return bytes.fromhex(raw[:64].decode("ascii"))


def _object(state, name):
    try:
        return decode(_read(state.folder, name, "absent", "state_unsafe", "state_unsafe"))
    except Refused as refused:
        if refused.code != "absent":
            raise
        return None
    except ValueError:
        raise Refused("state_unsafe") from None


def _text(value, pattern, nullable=False):
    if value is None:
        return nullable
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _count(value, high):
    return type(value) is int and 0 <= value <= high


# caps.json and reflected.json (6.6).
def caps(state):
    """The caps of the 24-hour window: the defaults when caps.json is missing; anything else is
    state_unsafe."""
    value = _object(state, "caps.json") if state is not None else None
    if value is None:
        return dict(DEFAULT_CAPS)
    good = sorted(value) == ["images", "schema", "updated", "videos"]
    good = good and value["schema"] == SCHEMA + "caps.v1" and _text(value["updated"], _UTC)
    if not good or not all(_count(value[kind], CAP_BOUNDS[kind]) for kind in CAP_BOUNDS):
        raise Refused("state_unsafe")
    return {"images": value["images"], "videos": value["videos"]}


def save_caps(state, images, videos, now_text):
    if not (_count(images, CAP_BOUNDS["images"]) and _count(videos, CAP_BOUNDS["videos"])):
        raise Refused("input_invalid")
    value = {"schema": SCHEMA + "caps.v1", "images": images, "videos": videos, "updated": now_text}
    try:
        _replace(state.folder, _encode(value), ".caps.json.tmp", "caps.json")
    except OSError:
        raise Refused("state_unsafe") from None


def marker(state):
    """The reflected-key marker, or None; anything malformed is state_unsafe."""
    value = _object(state, "reflected.json")
    if value is None:
        return None
    good = sorted(value) == ["at", "credential", "key_fp", "schema"]
    good = good and value["schema"] == SCHEMA + "reflected.v1" and _text(value["at"], _UTC)
    good = good and value["credential"] in ("key_id", "key_secret", "pair")
    if not good or not _text(value["key_fp"], _HEX16):
        raise Refused("state_unsafe")
    return value


def write_marker(state, at, credential, key_fp):
    value = {
        "schema": SCHEMA + "reflected.v1",
        "at": at,
        "credential": credential,
        "key_fp": key_fp,
    }
    _replace(state.folder, _encode(value), ".reflected.json.tmp", "reflected.json")


def remove_marker(state):
    try:
        _remove(state.folder, "reflected.json")
    except OSError:
        raise Refused("state_unsafe") from None


# Records: reviews and receipts, one strict JSON file each, named by their 16-hex ID.
def new_id(folder):
    """A new record ID; an ID whose name exists already is refused, never overwritten."""
    value = os.urandom(8).hex()
    if _exists(folder, value + ".json") or _exists(folder, "." + value + ".tmp"):
        raise Refused("receipt_not_writable")
    return value


def _records(folder, keys, schema, field, check):
    rows = []
    for name in sorted(_listdir(folder)):
        match = _NAME.fullmatch(name)
        if match is None:
            continue
        raw = _read(folder, name, "receipt_unreadable", "receipt_unreadable", "receipt_unreadable")
        try:
            value = decode(raw)
        except ValueError:
            raise Refused("receipt_unreadable") from None
        good = sorted(value) == sorted(keys) and value["schema"] == schema
        if not good or value[field] != match.group(1) or not check(value):
            raise Refused("receipt_unreadable")
        rows.append(value)
    return sorted(rows, key=lambda row: (row["created"], row[field]))


def _write(folder, record, field):
    name = record[field]
    _replace(folder, _encode(record, 1), "." + name + ".tmp", name + ".json")


def _fields(row, table):
    return all(_text(row[key], pattern, nullable) for key, (pattern, nullable) in table.items())


_COMMON = {"created": (_UTC, False), "route": (_ROUTE, False), "profile": (_PROFILE, False)}
_COMMON.update(key_fp=(_HEX16, False), body_sha=(_HEX64, False), priced_sha=(_HEX64, False))
_COMMON.update(estimate_usd=(_MONEY, False), max_usd=(_MONEY, False), repeat_of=(_HEX16, True))
_REVIEW = dict(_COMMON, review=(_HEX16, False), expires=(_UTC, False), turn=(_UUID, False))
_REVIEW.update(estimate_credits=(_MONEY, False), expect=(_STAMP, False))
_REVIEW["confirm_sha256"] = (_HEX64, False)
_RECEIPT = dict(_COMMON, receipt=(_HEX16, False), updated=(_UTC, False))
_RECEIPT.update(review=(_HEX16, False), review_turn=(_UUID, False), generate_turn=(_UUID, False))
_RECEIPT.update(fingerprint=(_HEX64, False), fresh_usd=(_MONEY, True), fresh_credits=(_MONEY, True))
_RECEIPT.update(idempotency_key=(_UUID4, False), correlation_id=(_CORRELATION, True))
_RECEIPT.update(request_id=(_UUID, True), provider_checked=(_UTC, True))


def _review_ok(row):
    good = _fields(row, _REVIEW) and isinstance(row["placeholder"], str)
    return good and row["kind"] in ("image", "video")


def reviews(state):
    return _records(state.reviews, REVIEW_KEYS, SCHEMA + "review.v1", "review", _review_ok)


def open_reviews(state, now, profile, body_sha):
    """The unexpired reviews that a new one would keep beside it."""
    found = [row for row in reviews(state) if epoch(row["expires"]) > now]
    return [row for row in found if (row["profile"], row["body_sha"]) != (profile, body_sha)]


def put_review(state, record, now):
    """Write one review: expired ones and one with the same profile and body go first; with
    REVIEWS_KEPT open reviews left, the new one is refused rather than evicting one."""
    for row in reviews(state):
        same = (row["profile"], row["body_sha"]) == (record["profile"], record["body_sha"])
        if epoch(row["expires"]) <= now or same:
            take_review(state, row["review"])
    if len(reviews(state)) >= REVIEWS_KEPT:
        raise Refused("reviews_full")
    if _exists(state.reviews, record["review"] + ".json"):
        raise Refused("receipt_not_writable")
    _write(state.reviews, record, "review")


def take_review(state, review):
    _remove(state.reviews, review + ".json")


# Receipts (6.8): one per generate that passed its local checks, never pruned, each change
# checked by check_transition.
def _entry_ok(entry):
    good = isinstance(entry, dict) and sorted(entry) == list(RESULT_KEYS)
    good = good and _text(entry["file"], _RESULT) and _count(entry["bytes"], 2**53)
    good = good and _text(entry["sha256"], _HEX64) and isinstance(entry["type"], str)
    return good and all(entry[k] is None or _count(entry[k], 2**31) for k in ("width", "height"))


def _replay_ok(entry):
    good = isinstance(entry, dict) and sorted(entry) == ["at", "fresh_usd", "state"]
    good = good and _text(entry["at"], _UTC)
    return good and _text(entry["fresh_usd"], _MONEY) and entry["state"] in REPLAY_STATES


def _cancel_ok(value):
    good = isinstance(value, dict) and sorted(value) == ["at", "http_status", "state"]
    good = good and value["state"] in CANCEL_STATES and _text(value["at"], _UTC, True)
    return good and (value["http_status"] is None or _count(value["http_status"], 599))


def receipt_ok(row):
    """Every value of a receipt within its type (6.8)."""
    good = _fields(row, _RECEIPT) and isinstance(row["placeholder"], str)
    body, resolution = row["pending_body"], row["resolution"]
    good = good and row["kind"] in ("image", "video")
    good = good and (body is None or (isinstance(body, str) and 0 < len(body) <= 32768))
    good = good and row["state"] in STATES and row["stage"] in STAGES
    good = good and row["reason"] in (None,) + PRICING_REASONS + DISPATCH_REASONS
    good = good and (row["http_status"] is None or _count(row["http_status"], 599))
    good = good and row["provider_status"] in (None,) + STATUSES
    good = good and (row["outputs"] is None or _count(row["outputs"], 4))
    good = good and _cancel_ok(row["cancellation"]) and isinstance(row["results"], list)
    good = good and all(_entry_ok(entry) for entry in row["results"])
    good = good and isinstance(row["replays"], list) and len(row["replays"]) <= MAX_REPLAYS
    good = good and all(_replay_ok(entry) for entry in row["replays"])
    if resolution is not None:
        good = good and isinstance(resolution, dict) and sorted(resolution) == ["at", "verdict"]
        good = good and resolution.get("verdict") in VERDICTS and _text(resolution.get("at"), _UTC)
    return good


def receipts(state):
    return _records(state.receipts, RECEIPT_KEYS, SCHEMA + "receipt.v1", "receipt", receipt_ok)


def blocking(row):
    """An uncertain generation without a verdict, or a replay still in flight."""
    if row["replays"] and row["replays"][-1]["state"] == "dispatching":
        return True
    return row["state"] in BLOCKING and row["resolution"] is None


def attempts(rows, now, kind):
    """The times, oldest first, of the attempts of one kind in the last CAP_WINDOW seconds:
    every receipt that may have been charged, by its creation, and every replay that may have
    started a generation, by its start; never pricing, refused or not_sent. A time ahead of the
    clock counts."""
    found = [row for row in rows if row["kind"] == kind]
    times = [epoch(row["created"]) for row in found if row["state"] in COUNTED]
    entries = [entry for row in found for entry in row["replays"]]
    times += [epoch(entry["at"]) for entry in entries if entry["state"] in REPLAY_COUNTED]
    return sorted(t for t in times if now - t < CAP_WINDOW)


def counted(rows, now, kind):
    return len(attempts(rows, now, kind))


def duplicate_guard(rows, fingerprint, repeat, now, window):
    """An identical generation of the last window seconds needs repeat naming the newest one;
    any other repeat is refused."""
    same = [row for row in rows if row["fingerprint"] == fingerprint and row["state"] in COUNTED]
    copies = [row["receipt"] for row in same if now - epoch(row["created"]) <= window]
    if copies and repeat is None:
        raise Refused("duplicate", receipts=copies[-10:])
    if repeat is not None and (not copies or copies[-1] != repeat):
        raise Refused("repeat_mismatch")


def provider_forward(old, new):
    """Whether a provider status may follow the recorded one (8.1): never backwards, and a
    terminal status only to itself."""
    if new not in STATUSES:
        return False
    if old is None or old == new or old == "queued":
        return True
    return old == "in_progress" and new in ("completed", "failed", "nsfw")


def _stems(results):
    return [entry["file"].split(".", 1)[0] for entry in results]


def _submitted(old, new, changed):
    """6.8 rule 6: the provider status, the cancellation and the results move forward only."""
    good = changed <= {"provider_status", "provider_checked", "outputs", "cancellation", "results"}
    good = good and provider_forward(old["provider_status"], new["provider_status"])
    good = good and (old["outputs"] == new["outputs"] or new["provider_status"] == "completed")
    before, after = old["cancellation"]["state"], new["cancellation"]["state"]
    good = good and (before == after or after in CANCEL_MOVES.get(before, ()))
    stems = _stems(new["results"])
    return good and len(set(stems)) == len(stems) and set(_stems(old["results"])) <= set(stems)


def _finished(before, after, states):
    """The last replay moved once from dispatching to one of states; nothing else of it."""
    same = after[:-1] == before[:-1] and after[-1]["state"] in states
    keys = ("at", "fresh_usd")
    return (
        same
        and before[-1]["state"] == "dispatching"
        and all(before[-1][k] == after[-1][k] for k in keys)
    )


def _uncertain(old, new, changed):
    """6.8 rule 5: a replay appended or finished, the replayed or confirmed move to submitted,
    or a verdict; nothing once resolved."""
    before, after, verdict = (
        old["replays"],
        new["replays"],
        (new["resolution"] or {}).get("verdict"),
    )
    flying = bool(before) and before[-1]["state"] == "dispatching"
    if old["resolution"] is not None or not changed:
        return False
    if changed == {"replays"}:
        if len(after) == len(before) + 1:
            return not flying and after[:-1] == before and after[-1]["state"] == "dispatching"
        return len(after) == len(before) and flying and _finished(before, after, REPLAY_STATES[1:])
    if verdict in ("created", "not_created"):
        return changed <= {"pending_body", "resolution"} and new["pending_body"] is None
    good = new["state"] == "submitted" and new["pending_body"] is None
    if verdict == "replayed":
        good = good and changed <= REPLAYED and len(after) == len(before) and flying
        good = good and _finished(before, after, ("returned",)) and new["request_id"] is not None
        return good and new["stage"] == "replayed" and new["provider_status"] is None
    good = good and verdict == "confirmed" and old["state"] == "accepted_unverified"
    good = good and old["request_id"] is not None and changed <= CONFIRMED and not flying
    return good and new["stage"] == "confirmed" and new["provider_status"] in STATUSES


def _outcome(old, new):
    """6.8 rules 3 and 4: the one move out of pricing or dispatching."""
    state, body = new["state"], new["pending_body"]
    if old["state"] == "pricing" and state == "dispatching":
        good = isinstance(body, str) and new["stage"] == "dispatch" and new["reason"] is None
        return good and new["fresh_usd"] is not None and new["fresh_credits"] is not None
    good = new["stage"] in ("final", "settled")
    if old["state"] == "pricing":
        good = good and new["reason"] in PRICING_REASONS and body is None
        return good and (new["reason"] != "price_above_max" or new["fresh_usd"] is not None)
    if state in ("outcome_unknown", "accepted_unverified"):
        return good and body == old["pending_body"]
    good = good and body is None
    if state == "submitted":
        return good and new["request_id"] is not None and new["provider_status"] in STATUSES
    good = good and new["request_id"] is None
    return good and (state != "not_sent" or new["reason"] in DISPATCH_REASONS)


def check_transition(old, new):
    """6.8: a new receipt is pricing; frozen keys never change; pricing moves to dispatching or
    not_sent, dispatching to an outcome, an uncertain outcome only by a replay, a confirmation
    or a verdict; submitted moves forward; refused and not_sent never change."""
    good = sorted(new) == sorted(RECEIPT_KEYS) and new["schema"] == SCHEMA + "receipt.v1"
    good = good and receipt_ok(new)
    if good and old is None:
        empty = ("pending_body", "fresh_usd", "fresh_credits", "reason", "request_id")
        empty += ("provider_status", "provider_checked", "outputs", "http_status")
        empty += ("correlation_id", "resolution")
        good = (new["state"], new["stage"]) == ("pricing", "price_check")
        good = good and all(new[key] is None for key in empty) and new["cancellation"] == NO_CANCEL
        good = good and new["results"] == new["replays"] == []
    elif good:
        changed = {key for key in RECEIPT_KEYS if old[key] != new[key]} - {"updated"}
        good = all(old[key] == new[key] for key in FROZEN)
        good = good and old["state"] not in ("refused", "not_sent")
        once = ("fresh_usd", "fresh_credits", "reason", "request_id")
        good = good and all(old[key] in (None, new[key]) for key in once)
        move = (old["state"], new["state"])
        if old["state"] in ("pricing", "dispatching"):
            good = good and move in MOVES and changed <= MOVES[move] and _outcome(old, new)
        elif old["state"] in BLOCKING:
            good = good and _uncertain(old, new, changed)
        else:
            good = good and _submitted(old, new, changed)
    if not good:
        raise ValueError("illegal receipt transition")


def save_receipt(state, receipt, old=None):
    check_transition(old, receipt)
    if old is None and _exists(state.receipts, receipt["receipt"] + ".json"):
        raise Refused("receipt_not_writable")
    _write(state.receipts, receipt, "receipt")


def settle(state, now_text):
    """Once the lock is held, every record in flight belongs to a dead process: pricing becomes
    not_sent (stopped), dispatching outcome_unknown, a dispatching replay or cancel unknown."""
    for old in receipts(state):
        new = dict(old)
        if old["state"] == "pricing":
            new.update(state="not_sent", stage="settled", reason="stopped")
        elif old["state"] == "dispatching":
            new.update(state="outcome_unknown", stage="settled")
        elif old["replays"] and old["replays"][-1]["state"] == "dispatching":
            new["replays"] = old["replays"][:-1] + [dict(old["replays"][-1], state="unknown")]
        elif old["cancellation"]["state"] == "dispatching":
            new["cancellation"] = dict(old["cancellation"], state="unknown", http_status=None)
        if new != old:
            save_receipt(state, dict(new, updated=now_text), old)


# Guards (7.3 step 6, 7.8): an unresolved generation blocks every generation; the caps count
# the last 24 hours, never a calendar day.
def window(state, rows, now, kind=None):
    """The start of the 24-hour window, and the used count and cap of one kind or of both."""
    limits, kinds = caps(state), (kind,) if kind else ("image", "video")
    block = {k + "s": {"used": counted(rows, now, k), "cap": limits[k + "s"]} for k in kinds}
    return dict(block, since=utc_text(now - CAP_WINDOW))


def blocked_guard(rows):
    blocked = [row["receipt"] for row in rows if blocking(row)]
    if blocked:
        raise Refused("generation_blocked", receipts=blocked[-10:])


def cap_guard(state, rows, kind, now):
    """daily_cap_reached when the kind's attempts of the last 24 hours are at or over its cap,
    with frees_at, when the count falls below the cap again (None for a cap of 0)."""
    times, cap = attempts(rows, now, kind), caps(state)[kind + "s"]
    used = len(times)
    if used >= cap:
        frees = utc_text(times[used - cap] + CAP_WINDOW) if cap else None
        raise Refused("daily_cap_reached", kind=kind, used=used, cap=cap, frees_at=frees)
    return {"used": used, "cap": cap}


def record_result(state, receipt, entry, folder, now_text):
    """Record one saved output in its receipt: a new entry, or one whose file is missing; any
    other entry is never changed."""
    results, stem = list(receipt["results"]), entry["file"].split(".", 1)[0]
    found = [index for index, item in enumerate(results) if _stems([item])[0] == stem]
    if found:
        if _exists(folder, results[found[0]]["file"]):
            raise Refused("results_unsafe")
        results[found[0]] = entry
    else:
        results.append(entry)
    new = dict(receipt, results=results, updated=now_text)
    try:
        save_receipt(state, new, receipt)
    except (ValueError, OSError):
        raise Refused("receipt_unreadable") from None
    return new


# The primitives hf_results.py uses, under their public names.
private, open_file, mkdir, exists, remove = _private, _open_file, _mkdir, _exists, _remove
quiet_unlink, create, write_all = _quiet_unlink, _create, _write_all


if __name__ == "__main__":
    raise SystemExit(2)
