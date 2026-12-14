"""Every local file of the Branespace mailopoly skill: the sign-in files, the rotation marker,
local.key, and the state folder with state.key, activations, reviews, receipts, notes and the
cooldown.

mailopoly_read.py loads this module by its explicit path after its self-check; the other entry
scripts reach it through mailopoly_read.py. It is the only code of the skill that opens, writes,
renames or deletes a file or takes a lock. Files are checked on open descriptors: the user's own,
not a link, no hard link, no group or other bits, at most 32 KiB, read whole, unchanged during the
read. A durable write goes to a new temporary name, is flushed (F_FULLFSYNC where it exists, else
fsync), renamed into place, and the folder is flushed. Standard library only, Python 3.9 or later,
POSIX only.
"""

import contextlib
import fcntl
import hashlib
import json
import math
import os
import re
import stat
import sys
import time

VERSION, CONFIG = "0.2.0", (".config", "branespace-mailopoly")
STATE_FOLDERS = {"darwin": ("Library", "Application Support", "Branespace", "Mailopoly")}
OTHER_STATE_FOLDER = (".local", "share", "branespace", "mailopoly")
MAX_FILE, MAX_REVIEWS, MAX_NOTES, MAX_ACTIVATIONS, MAX_KEYS, MAX_SECRET = (
    32768,
    20,
    100,
    64,
    64,
    16384,
)
SCHEMA = "branespace.skill.mailopoly."
CLIENT_KEYS = ("schema", "issuer", "client_id", "redirect_uri", "registered")
TOKEN_KEYS = ("schema", "client_id", "refresh_token", "access_token", "expires_at", "scopes")
TOKEN_KEYS += ("scope_source", "send_unticked", "generation", "signed_in")
PENDING_KEYS = ("schema", "started", "old", "reason")
ENTRY_KEYS = ("category", "hash", "keys", "read_only_basis", "activated")
REVIEW_KEYS = ("schema", "review", "created", "expires", "turn", "tool", "hash", "generation")
REVIEW_KEYS += ("key_id", "payload_sha256", "expect", "confirm_sha256", "arg_keys", "repeat_of")
RECEIPT_KEYS = ("schema", "receipt", "created", "updated", "tool", "hash", "generation", "key_id")
RECEIPT_KEYS += ("review", "review_turn", "draft_turn", "fingerprint", "payload_sha256", "arg_keys")
RECEIPT_KEYS += (
    "repeat_of",
    "state",
    "stage",
    "http_status",
    "rpc_code",
    "tool_error",
    "output_check",
)
RECEIPT_KEYS += ("list_changed", "resolution")
NOTE_KEYS = ("schema", "note", "created", "tool", "hash", "code", "http_status")
STATES = ("dispatching", "accepted", "accepted_unverified", "not_sent", "outcome_unknown")
BLOCKING = ("dispatching", "outcome_unknown", "accepted_unverified")
VERDICTS, CHECKS = ("saved", "not_saved"), ("valid", "invalid", "unsupported", "none", "missing")
# A receipt keeps everything else as written; these change only as check_transition allows.
_CHANGING = ("updated", "state", "stage", "http_status", "rpc_code", "tool_error", "output_check")
_FROZEN = tuple(
    key for key in RECEIPT_KEYS if key not in _CHANGING + ("list_changed", "resolution")
)
_HEX, _GENERATION = re.compile("[0-9a-f]{64}"), re.compile("[0-9a-f]{16}")
_UTC = re.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_TOOL, _CODE = re.compile("[A-Za-z0-9_.-]{1,128}"), re.compile("[a-z_]{1,32}")
_NAME, _TEMPORARY = re.compile("([0-9a-f]{16})[.]json"), re.compile("[.][0-9a-f]{16}[.]tmp")
_NOTE = re.compile("([0-9]{8}T[0-9]{6}Z)-([0-9a-f]{16})[.]json")


class Refused(Exception):
    """A refusal with a fixed error code; it never carries a value from a file."""

    def __init__(self, code, **extra):
        super().__init__(code)
        self.code, self.extra = code, extra


def flush(descriptor):
    """Push a file or folder to the drive: F_FULLFSYNC on macOS, where fsync may not."""
    if hasattr(fcntl, "F_FULLFSYNC"):
        fcntl.fcntl(descriptor, fcntl.F_FULLFSYNC)
    else:
        os.fsync(descriptor)


def _private(info, kind):
    """The user's own object of this kind: a folder 0700; a file with only owner read and write
    bits and no hard link."""
    if not kind(info.st_mode) or info.st_uid != os.getuid():
        return False
    if kind is stat.S_ISDIR:
        return stat.S_IMODE(info.st_mode) == 0o700
    return not info.st_mode & 0o7177 and info.st_nlink == 1


def _directory(path, missing, unsafe, folder=None):
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=folder)
    except FileNotFoundError:
        raise Refused(missing) from None
    except OSError:
        raise Refused(unsafe) from None
    if not _private(os.fstat(descriptor), stat.S_ISDIR):
        os.close(descriptor)
        raise Refused(unsafe)
    return descriptor


def _read(folder, name, missing, unsafe, invalid):
    """The whole of one private file; one that changed while it was read holds nothing."""
    try:
        descriptor = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    except FileNotFoundError:
        raise Refused(missing) from None
    except OSError:
        raise Refused(unsafe) from None
    chunks = []
    try:
        info = os.fstat(descriptor)
        if not _private(info, stat.S_ISREG):
            raise Refused(unsafe)
        while sum(map(len, chunks)) <= MAX_FILE:
            chunk = os.read(descriptor, MAX_FILE + 1 - sum(map(len, chunks)))
            if not chunk:
                break
            chunks.append(chunk)
        after = os.fstat(descriptor)
    except OSError:
        raise Refused(unsafe) from None
    finally:
        os.close(descriptor)
    data = b"".join(chunks)
    if info.st_size > MAX_FILE or len(data) != info.st_size or after.st_size != info.st_size:
        raise Refused(invalid)
    return data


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


def _create(folder, name, data):
    """Create one new file, mode 0600, write it whole and flush it; never replace or follow."""
    descriptor = os.open(
        name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=folder
    )
    complete = False
    try:
        view = memoryview(data)
        while view:
            view = view[os.write(descriptor, view) :]
        flush(descriptor)
        complete = True
    finally:
        os.close(descriptor)
        if not complete:
            _quiet_unlink(folder, name)


def _quiet_unlink(folder, name):
    with contextlib.suppress(OSError):
        os.unlink(name, dir_fd=folder)


def _replace(folder, data, temporary, name):
    """Write a temporary file, rename it into place and flush the folder."""
    _create(folder, temporary, data)
    os.replace(temporary, name, src_dir_fd=folder, dst_dir_fd=folder)
    flush(folder)


def _remove(folder, name):
    try:
        os.unlink(name, dir_fd=folder)
    except FileNotFoundError:
        return
    flush(folder)


def close(*descriptors):
    for descriptor in descriptors:
        if descriptor is not None:
            with contextlib.suppress(OSError):
                os.close(descriptor)


def lock(folder, name, unsafe):
    """Create or open a lock file, mode 0600, and hold an exclusive lock until it is closed."""
    try:
        descriptor = os.open(name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600, dir_fd=folder)
    except OSError:
        raise Refused(unsafe) from None
    if not _private(os.fstat(descriptor), stat.S_ISREG):
        os.close(descriptor)
        raise Refused(unsafe)
    try:
        fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(descriptor)
        raise Refused("busy") from None
    except OSError:
        os.close(descriptor)
        raise Refused(unsafe) from None
    return descriptor


def _utc(value):
    return isinstance(value, str) and _UTC.fullmatch(value) is not None


def _printable(value, maximum):
    good = isinstance(value, str) and 1 <= len(value) <= maximum
    return good and all(33 <= ord(character) <= 126 for character in value)


def digest(secret):
    return hashlib.sha256(secret.encode("ascii")).hexdigest()


# The sign-in files: ~/.config/branespace-mailopoly, read only after their checks.
def config_folder(home):
    if not isinstance(home, str) or not home.startswith("/"):
        raise Refused("credential_missing")
    return _directory(os.path.join(home, *CONFIG), "credential_missing", "credential_unsafe")


def _object(folder, name, missing, invalid):
    try:
        return decode(_read(folder, name, missing, "credential_unsafe", invalid))
    except ValueError:
        raise Refused(invalid) from None


def load_client(folder, issuer, redirect):
    """The registration record; registration_missing, credential_unsafe or credential_invalid."""
    value = _object(folder, "client.json", "registration_missing", "credential_invalid")
    good = sorted(value) == sorted(CLIENT_KEYS) and value["schema"] == SCHEMA + "client.v1"
    good = good and value["issuer"] == issuer and value["redirect_uri"] == redirect
    good = good and _printable(value["client_id"], 256) and _utc(value["registered"])
    if not good:
        raise Refused("credential_invalid")
    return value


def token_ok(value, client_id):
    """The closed token record: values never printed, expires_at null with the access token."""
    if sorted(value) != sorted(TOKEN_KEYS):
        return False
    good = value["schema"] == SCHEMA + "token.v1"
    good = good and (client_id is None or value["client_id"] == client_id)
    good = (
        good
        and _printable(value["client_id"], 256)
        and _printable(value["refresh_token"], MAX_SECRET)
    )
    access, expires = value["access_token"], value["expires_at"]
    cached = _printable(access, MAX_SECRET) and type(expires) is int and expires >= 0
    good = good and (cached or (access is None and expires is None))
    scopes = value["scopes"]
    good = (
        good
        and isinstance(scopes, list)
        and all(isinstance(scope, str) for scope in scopes)
        and scopes == sorted(set(scopes))
        and set(scopes) <= {"read", "write"}
    )
    source, statement = value["scope_source"], value["send_unticked"]
    good = good and (
        statement is None if source == "granted" else source == "requested" and _utc(statement)
    )
    good = (
        good
        and isinstance(value["generation"], str)
        and _GENERATION.fullmatch(value["generation"]) is not None
    )
    return good and _utc(value["signed_in"])


def load_token(folder, client_id):
    value = _object(folder, "token.json", "credential_missing", "credential_invalid")
    if not token_ok(value, client_id):
        raise Refused("credential_invalid")
    return value


def pending(folder):
    """None without a marker; else (old, reason), with old "" when it cannot be read as one,
    which then needs a sign-in."""
    try:
        value = decode(_read(folder, "token.pending", "absent", "credential_unsafe", "unreadable"))
    except Refused as refused:
        if refused.code not in ("absent", "unreadable"):
            raise
        return None if refused.code == "absent" else ("", None)
    except ValueError:
        return "", None
    good = sorted(value) == sorted(PENDING_KEYS) and value["schema"] == SCHEMA + "pending.v1"
    good = good and value["reason"] in ("refresh", "reflected") and _utc(value["started"])
    good = good and isinstance(value["old"], str) and _HEX.fullmatch(value["old"]) is not None
    return (value["old"], value["reason"]) if good else ("", None)


def _marker(old, started, reason):
    return _encode(
        {"schema": SCHEMA + "pending.v1", "started": started, "old": old, "reason": reason}
    )


def mark_pending(folder, old, started):
    """The refresh marker, durable before the refresh request leaves (4.9 step 5)."""
    try:
        _create(folder, "token.pending", _marker(old, started, "refresh"))
        flush(folder)
    except OSError:
        raise Refused("credential_unsafe") from None


def mark_reflected(folder, started):
    """After a reflected credential: a marker naming the refresh token now on disk, replacing any
    other, so that the next command needs a sign-in (7.12)."""
    value = load_token(folder, None)
    _quiet_unlink(folder, ".token.pending.tmp")
    _replace(
        folder,
        _marker(digest(value["refresh_token"]), started, "reflected"),
        ".token.pending.tmp",
        "token.pending",
    )


def reflected_marker(home, started):
    """Write the reflected-credential marker under token.lock; False when the lock is busy or
    nothing could be written."""
    try:
        folder = config_folder(home)
    except Refused:
        return False
    try:
        held = lock(folder, "token.lock", "credential_unsafe")
    except Refused:
        close(folder)
        return False
    try:
        mark_reflected(folder, started)
        return True
    except (Refused, OSError, ValueError):
        return False
    finally:
        close(held, folder)


def clear_pending(folder):
    try:
        _remove(folder, "token.pending")
    except OSError:
        raise Refused("credential_not_saved") from None


def save_token(folder, values, signin=False):
    """Save a token record atomically, then remove the marker. A stale temporary file from a
    crash is never promoted: a refresh then fails, and only a sign-in removes it."""
    try:
        if signin:
            _remove(folder, "token.json.tmp")
        _replace(folder, _encode(values), "token.json.tmp", "token.json")
        _remove(folder, "token.pending")
    except OSError:
        raise Refused("credential_not_saved") from None


def clear_cache(folder, client_id, rejected):
    """After a 401 to a cached token, under the lock: write the record just read back without its
    access token, only when no marker stands and its access token is the rejected one."""
    if pending(folder) is not None:
        return False
    value = load_token(folder, client_id)
    if value["access_token"] is None or digest(value["access_token"]) != rejected:
        return False
    try:
        _replace(
            folder,
            _encode(dict(value, access_token=None, expires_at=None)),
            "token.json.tmp",
            "token.json",
        )
    except OSError:
        return False
    return True


def save_client(folder, record):
    try:
        _quiet_unlink(folder, ".client.json.tmp")
        _replace(folder, _encode(record), ".client.json.tmp", "client.json")
    except OSError:
        raise Refused("credential_not_saved") from None


def local_key(home, create):
    """The 32 bytes of local.key, created on first need by a review, after the caller has loaded
    the sign-in; key_missing or key_unsafe otherwise."""
    folder = config_folder(home)
    try:
        try:
            raw = _read(folder, "local.key", "key_missing", "key_unsafe", "key_unsafe")
        except Refused as refused:
            if refused.code != "key_missing" or not create:
                raise
            try:
                _create(folder, "local.key", (os.urandom(32).hex() + "\n").encode("ascii"))
                flush(folder)
            except FileExistsError:
                pass
            except OSError:
                raise Refused("key_unsafe") from None
            raw = _read(folder, "local.key", "key_missing", "key_unsafe", "key_unsafe")
    finally:
        os.close(folder)
    return _key_bytes(raw, "key_unsafe")


def _key_bytes(raw, unsafe):
    """The 32 bytes of a key file: exactly 64 lowercase hex digits and LF."""
    if len(raw) != 65 or re.fullmatch(b"[0-9a-f]{64}\n", raw) is None:
        raise Refused(unsafe)
    return bytes.fromhex(raw[:64].decode("ascii"))


def key_status(home):
    try:
        local_key(home, False)
    except Refused as refused:
        return "missing" if refused.code in ("key_missing", "credential_missing") else "unsafe"
    return "ok"


# The state folder: state.lock, state.key, activations, cooldown, reviews, receipts and notes.
class State:
    def __init__(self, folder, receipts, reviews, notes):
        self.folder, self.receipts, self.reviews, self.notes = folder, receipts, reviews, notes
        self.lock = None

    def close(self):
        close(self.lock, self.receipts, self.reviews, self.notes, self.folder)
        self.lock = self.receipts = self.reviews = self.notes = self.folder = None


def state_path(home):
    return os.path.join(home, *STATE_FOLDERS.get(sys.platform, OTHER_STATE_FOLDER))


def _exists(folder, name):
    try:
        os.stat(name, dir_fd=folder, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def open_state(home, create):
    """The state folder and its subfolders; state_missing when absent and not created. notes/
    is made only by the first uncertain read."""
    if not isinstance(home, str) or not home.startswith("/"):
        raise Refused("state_missing")
    path = state_path(home)
    if create:
        try:
            os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
            if not os.path.lexists(path):
                os.mkdir(path, 0o700)
        except OSError:
            raise Refused("state_unsafe") from None
    folder, parts = _directory(path, "state_missing", "state_unsafe"), []
    try:
        for name in ("receipts", "reviews", "notes"):
            if create and name != "notes" and not _exists(folder, name):
                os.mkdir(name, 0o700, dir_fd=folder)
                flush(folder)
            try:
                parts.append(_directory(name, "state_missing", "state_unsafe", folder))
            except Refused as refused:
                if (create and name != "notes") or refused.code != "state_missing":
                    raise
                parts.append(None)
    except (Refused, OSError) as error:
        close(*parts, folder)
        raise error if isinstance(error, Refused) else Refused("state_unsafe") from None
    return State(folder, *parts)


def lock_state(state):
    """Take state.lock and remove only the temporary names this skill writes under it."""
    state.lock = lock(state.folder, "state.lock", "state_unsafe")
    try:
        for folder in (state.receipts, state.reviews):
            if folder is None:
                continue
            for name in os.listdir(folder):
                if _TEMPORARY.fullmatch(name):
                    os.unlink(name, dir_fd=folder)
            flush(folder)
        for name in (".cooldown.json.tmp", ".activations.json.tmp"):
            _remove(state.folder, name)
    except OSError:
        raise Refused("state_unsafe") from None


def _records_exist(state):
    folders = [folder for folder in (state.receipts, state.reviews) if folder is not None]
    return any(_NAME.fullmatch(name) for folder in folders for name in os.listdir(folder))


def state_key(state):
    """The 32 bytes of state.key, which keys payload digests and fingerprints. Made under the
    state lock before the first record; missing while records exist is state_unsafe, so that a
    lost key never lifts the duplicate guard."""
    try:
        raw = _read(state.folder, "state.key", "absent", "state_unsafe", "state_unsafe")
    except Refused as refused:
        if refused.code != "absent" or _records_exist(state):
            raise Refused("state_unsafe") from None
        try:
            _create(state.folder, "state.key", (os.urandom(32).hex() + "\n").encode("ascii"))
            flush(state.folder)
        except OSError:
            raise Refused("state_unsafe") from None
        raw = _read(state.folder, "state.key", "state_unsafe", "state_unsafe", "state_unsafe")
    return _key_bytes(raw, "state_unsafe")


def born(path):
    """When a folder was made: its birth time where the system keeps one, else its last status
    change; None when it cannot be read."""
    try:
        info = os.stat(path, follow_symlinks=False)
    except (OSError, ValueError):
        return None
    return getattr(info, "st_birthtime", None) or info.st_ctime


def new_id(folder):
    names = set(os.listdir(folder))
    while True:
        value = os.urandom(8).hex()
        if value + ".json" not in names:
            return value


def _state_object(state, name):
    try:
        return decode(_read(state.folder, name, "absent", "state_unsafe", "state_unsafe"))
    except Refused as refused:
        if refused.code != "absent":
            raise
        return None
    except ValueError:
        raise Refused("state_unsafe") from None


# Activations (8.5): written only by activate and deactivate, under the lock, atomically.
def _entry_ok(name, entry):
    good = isinstance(name, str) and _TOOL.fullmatch(name) is not None and isinstance(entry, dict)
    if not good or sorted(entry) != sorted(ENTRY_KEYS):
        return False
    good = entry["category"] in ("read", "draft")
    good = good and isinstance(entry["hash"], str) and _HEX.fullmatch(entry["hash"]) is not None
    keys = entry["keys"]
    good = good and isinstance(keys, list) and len(keys) <= MAX_KEYS
    good = good and all(
        isinstance(k, str) and 1 <= len(k) <= 256 and k.isprintable() and " " not in k for k in keys
    )
    good = good and keys == sorted(set(keys))
    basis = entry["read_only_basis"]
    good = good and (basis in ("hint", "typed") if entry["category"] == "read" else basis is None)
    return good and _utc(entry["activated"])


def activations(state):
    """The activated tools by name; {} when nothing is activated."""
    value = _state_object(state, "activations.json")
    if value is None:
        return {}
    tools = value.get("tools")
    good = sorted(value) == ["schema", "tools"] and value["schema"] == SCHEMA + "activations.v1"
    good = good and isinstance(tools, dict) and len(tools) <= MAX_ACTIVATIONS
    if not good or not all(_entry_ok(name, entry) for name, entry in tools.items()):
        raise Refused("state_unsafe")
    return tools


def put_activations(state, tools):
    if len(tools) > MAX_ACTIVATIONS:
        raise Refused("input_invalid")
    value = {"schema": SCHEMA + "activations.v1", "tools": tools}
    try:
        _replace(state.folder, _encode(value, 1), ".activations.json.tmp", "activations.json")
    except OSError:
        raise Refused("state_unsafe") from None


def _records(folder, keys, schema, field):
    rows = []
    for name in sorted(os.listdir(folder)) if folder is not None else ():
        match = _NAME.fullmatch(name)
        if match is None:
            continue
        raw = _read(folder, name, "receipt_unreadable", "receipt_unreadable", "receipt_unreadable")
        try:
            value = decode(raw)
        except ValueError:
            raise Refused("receipt_unreadable") from None
        if (
            sorted(value) != sorted(keys)
            or value["schema"] != schema
            or value[field] != match.group(1)
            or not _utc(value["created"])
        ):
            raise Refused("receipt_unreadable")
        rows.append(value)
    return sorted(rows, key=lambda row: (row["created"], row[field]))


# Receipts (11.7): one per draft attempt, never pruned, each change checked.
def receipts(state):
    return _records(state.receipts, RECEIPT_KEYS, SCHEMA + "receipt.v1", "receipt")


def blocking(receipt):
    return receipt["state"] in BLOCKING and receipt["resolution"] is None


def blocked(home):
    """The unresolved drafts, read without the lock; a missing state folder blocks nothing."""
    try:
        state = open_state(home, False)
    except Refused as refused:
        if refused.code == "state_missing":
            return []
        raise
    try:
        return [row["receipt"] for row in receipts(state) if blocking(row)]
    finally:
        state.close()


def _resolution_ok(value):
    good = isinstance(value, dict) and sorted(value) == ["at", "verdict"]
    return good and value["verdict"] in VERDICTS and _utc(value["at"])


def check_transition(old, new):
    """(new) to dispatching; dispatching to a final state; afterwards only updated, and the
    resolution once for an uncertain outcome. An uncertain state is never converted."""
    good = sorted(new) == sorted(RECEIPT_KEYS) and new["schema"] == SCHEMA + "receipt.v1"
    good = good and new["state"] in STATES and new["output_check"] in CHECKS + (None,)
    if old is None:
        good = good and (new["state"], new["stage"], new["resolution"]) == (
            "dispatching",
            "dispatch",
            None,
        )
    else:
        changed = {key for key in RECEIPT_KEYS if old[key] != new[key]} - {"updated"}
        good = good and all(old[key] == new[key] for key in _FROZEN)
        if old["state"] == "dispatching":
            good = good and new["state"] != "dispatching" and new["resolution"] is None
        elif changed:
            good = good and changed == {"resolution"} and old["resolution"] is None
            good = good and old["state"] in ("outcome_unknown", "accepted_unverified")
            good = good and _resolution_ok(new["resolution"])
    if not good:
        raise ValueError("illegal receipt transition")


def save_receipt(state, receipt, old=None):
    check_transition(old, receipt)
    name = receipt["receipt"]
    _replace(state.receipts, _encode(receipt, 1), "." + name + ".tmp", name + ".json")


def settle(state, now_text):
    """Once the lock is held, every dispatching receipt belongs to a dead process: it becomes
    outcome_unknown, durably."""
    for receipt in receipts(state):
        if receipt["state"] == "dispatching":
            final = dict(receipt, state="outcome_unknown", stage="final", updated=now_text)
            save_receipt(state, final, receipt)


def guard(state, now, cap):
    """The draft guards, in order: an unresolved draft blocks every call, then the cooldown, then
    the daily cap counts every receipt of the UTC day but not_sent. Returns (rows, today)."""
    rows = receipts(state)
    unresolved = [row["receipt"] for row in rows if blocking(row)]
    if unresolved:
        raise Refused("calls_blocked", receipts=unresolved[-10:])
    until = cooldown(state)
    if until > now:
        raise Refused("cooldown_active", retry_after_seconds=int(until - now))
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    today = sum(1 for row in rows if row["created"][:10] == day and row["state"] != "not_sent")
    if today >= cap:
        raise Refused("daily_cap_reached", drafts_today=today, daily_cap=cap)
    return rows, today


def repeat_guard(rows, fingerprint, repeat):
    """The duplicate guard, at review and at draft (11.8, S6): an earlier attempt at the same
    draft, not_sent aside, needs repeat naming the newest one; any other repeat is refused."""
    copies = [
        r["receipt"] for r in rows if r["fingerprint"] == fingerprint and r["state"] != "not_sent"
    ]
    if copies and repeat is None:
        raise Refused("duplicate", receipts=copies[-10:])
    if repeat is not None and (not copies or copies[-1] != repeat):
        raise Refused("repeat_mismatch")


# Reviews (11.3): written by review, consumed by the one draft that uses them.
def reviews(state):
    return _records(state.reviews, REVIEW_KEYS, SCHEMA + "review.v1", "review")


def put_review(state, record, now, epoch):
    """Write one review record, replacing an open one with the same tool and payload digest,
    dropping expired ones and keeping at most 20."""
    kept, same = [], (record["tool"], record["payload_sha256"])
    for row in reviews(state):
        if epoch(row["expires"]) <= now or (row["tool"], row["payload_sha256"]) == same:
            take_review(state, row["review"])
        else:
            kept.append(row)
    for row in kept[: max(0, len(kept) - (MAX_REVIEWS - 1))]:
        take_review(state, row["review"])
    name = record["review"]
    _replace(state.reviews, _encode(record, 1), "." + name + ".tmp", name + ".json")


def take_review(state, review):
    _remove(state.reviews, review + ".json")


def drop_reviews(state, tool):
    """End the outstanding reviews of one tool (deactivate)."""
    for row in reviews(state):
        if row["tool"] == tool:
            take_review(state, row["review"])


# Cooldown: {"until": epoch seconds}, set after a 429 that a draft received.
def cooldown(state):
    value = _state_object(state, "cooldown.json")
    if value is None:
        return 0
    if sorted(value) != ["until"] or type(value["until"]) is not int or value["until"] < 0:
        raise Refused("state_unsafe")
    return value["until"]


def set_cooldown(state, until, now):
    until = max(int(until), cooldown(state) if cooldown(state) > now else 0)
    try:
        _replace(state.folder, _encode({"until": until}), ".cooldown.json.tmp", "cooldown.json")
    except OSError:
        raise Refused("state_unsafe") from None


# Notes of uncertain reads (10.5): body-free, written without the lock, the newest 100 kept.
def _note_ok(value, match):
    if sorted(value) != sorted(NOTE_KEYS):
        return False
    good = value["schema"] == SCHEMA + "note.v1"
    good = good and value["note"] == match.group(2) and _utc(value["created"])
    good = good and isinstance(value["tool"], str) and _TOOL.fullmatch(value["tool"]) is not None
    good = good and isinstance(value["hash"], str) and _HEX.fullmatch(value["hash"]) is not None
    good = good and isinstance(value["code"], str) and _CODE.fullmatch(value["code"]) is not None
    status = value["http_status"]
    return good and (status is None or (type(status) is int and 100 <= status <= 599))


def note_names(state):
    return (
        sorted(n for n in os.listdir(state.notes) if _NOTE.fullmatch(n))
        if state.notes is not None
        else []
    )


def notes(state, newest):
    """The newest notes, newest first, each checked; receipt_unreadable for a bad one."""
    rows = []
    for name in reversed(note_names(state)[-newest:] if newest else []):
        raw = _read(
            state.notes, name, "receipt_unreadable", "receipt_unreadable", "receipt_unreadable"
        )
        try:
            value = decode(raw)
        except ValueError:
            raise Refused("receipt_unreadable") from None
        if not _note_ok(value, _NOTE.fullmatch(name)):
            raise Refused("receipt_unreadable")
        rows.append(value)
    return rows


def write_note(home, fields, created, stamp):
    """Write one note durably under its own name, then prune the oldest beyond the newest 100.
    Returns its ID, or None when it cannot be written; the read's exit code never changes."""
    try:
        state = open_state(home, False)
    except Refused:
        return None
    try:
        record = dict(fields, schema=SCHEMA + "note.v1", note=os.urandom(8).hex(), created=created)
        if state.notes is None:
            os.mkdir("notes", 0o700, dir_fd=state.folder)
            flush(state.folder)
            state.notes = _directory("notes", "state_unsafe", "state_unsafe", state.folder)
        name = stamp + "-" + record["note"] + ".json"
        _replace(state.notes, _encode(record, 1), "." + name + ".tmp", name)
        for old in note_names(state)[:-MAX_NOTES]:
            with contextlib.suppress(FileNotFoundError):
                os.unlink(old, dir_fd=state.notes)
        return record["note"]
    except (OSError, Refused):
        return None
    finally:
        state.close()


# check's report: nothing is created, sent or printed from a file.
def statuses(home, deadline, issuer, redirect):
    """The sign-in, key and state report of check (6.3)."""
    found = {"credential": "missing", "marker_reason": None, "registration": "missing"}
    found.update(scopes=None, scope_source=None, send_unticked=None, token_cached=False)
    try:
        folder = config_folder(home)
    except Refused as refused:
        status = "unsafe" if refused.code == "credential_unsafe" else "missing"
        found.update(credential=status, registration=status)
        return _state_report(home, dict(found, local_key=status))
    try:
        client_id = None
        try:
            client_id = load_client(folder, issuer, redirect)["client_id"]
            found["registration"] = "ok"
        except Refused as refused:
            found["registration"] = {
                "registration_missing": "missing",
                "credential_unsafe": "unsafe",
            }.get(refused.code, "invalid")
        try:
            value = load_token(folder, client_id)
            marker = pending(folder)
            found["credential"] = "ok"
            if marker is not None and marker[0] in ("", digest(value["refresh_token"])):
                found.update(credential="signin_required", marker_reason=marker[1])
            found.update(scopes=value["scopes"], scope_source=value["scope_source"])
            found["send_unticked"] = value["send_unticked"] is not None
            expires = value["expires_at"]
            found["token_cached"] = expires is not None and expires >= deadline + 60
        except Refused as refused:
            found["credential"] = refused.code.replace("credential_", "")
    finally:
        close(folder)
    return _state_report(home, dict(found, local_key=key_status(home)))


def _state_report(home, found):
    found.update(state_folder="missing", activated=None, unresolved_drafts=None, blocked=None)
    found["uncertain_reads"] = None
    try:
        state = open_state(home, False)
    except Refused as refused:
        found["state_folder"] = "missing" if refused.code == "state_missing" else "unsafe"
        return found
    try:
        found["state_folder"] = "ok"
        tools = activations(state)
        found["activated"] = {
            kind: sum(1 for e in tools.values() if e["category"] == kind)
            for kind in ("read", "draft")
        }
        unresolved = sum(1 for row in receipts(state) if blocking(row))
        found.update(unresolved_drafts=unresolved, blocked=unresolved > 0)
        found["uncertain_reads"] = len(note_names(state))
    except (Refused, OSError):
        found["state_folder"] = "unsafe"
    finally:
        state.close()
    return found
