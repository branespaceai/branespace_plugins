"""Every local file of the Branespace zoom skill: credentials, rotation, local.key and state.

zoom_rest.py loads this module by its explicit path after its self-check; zoom_review.py and
zoom_write.py reach it through zoom_rest.py. It is the only code of the skill that opens, writes,
renames or deletes a file or takes a lock. Files are checked on open descriptors: the user's
own, not a link, no hard link, no group or other bits, read whole. A durable write goes to a new
temporary name, is flushed (F_FULLFSYNC where it exists, else fsync), renamed into place, and
the folder is flushed. Standard library only, Python 3.9 or later, POSIX only.
"""

import calendar
import collections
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

VERSION, CONFIG = "0.2.0", (".config", "branespace-zoom")
STATE_FOLDERS = {"darwin": ("Library", "Application Support", "Branespace", "Zoom")}
OTHER_STATE_FOLDER = (".local", "share", "branespace", "zoom")
MAX_FILE, KEY_FILE, STATE_KEY, MAX_REVIEWS = 32768, "local.key", "state.key", 20
ROUTE_KEYS = {"user": ("account_id", "client_id", "refresh_token", "user_id")}
ROUTE_KEYS["server_to_server"] = ("account_id", "client_id", "client_secret", "host_user")
LIMITS = {"client_id": 256, "client_secret": 4096, "refresh_token": 16384}
PLACEHOLDERS = ("REPLACE_", "YOUR_", "Bearer")
PENDING_SCHEMA = "branespace.skill.zoom.pending.v1"
RECEIPT_SCHEMA, REVIEW_SCHEMA = (
    "branespace.skill.zoom.receipt.v1",
    "branespace.skill.zoom.review.v1",
)
RECEIPT_KEYS = ("schema", "receipt", "created", "updated", "kind", "route", "account", "host")
RECEIPT_KEYS += ("key_id", "meeting_id", "fingerprint", "payload_sha256", "fields", "before")
RECEIPT_KEYS += ("after", "match", "review", "review_turn", "write_turn", "repeat_of", "state")
RECEIPT_KEYS += ("stage", "http_status", "zoom_code", "settings_differ", "resolution")
REVIEW_KEYS = ("schema", "review", "created", "expires", "turn", "kind", "route", "account")
REVIEW_KEYS += ("host", "key_id", "target", "fields", "payload_sha256", "expect", "confirm_sha256")
STATES = ("dispatching", "accepted", "accepted_unverified", "not_sent", "outcome_unknown")
BLOCKING = ("dispatching", "outcome_unknown", "accepted_unverified")
# A receipt keeps everything else as written; these change only as check_transition allows.
_CHANGING = ("updated", "state", "stage", "http_status", "zoom_code", "settings_differ")
_FROZEN = tuple(key for key in RECEIPT_KEYS if key not in _CHANGING + ("meeting_id", "resolution"))
_ID, _HEX = re.compile("[A-Za-z0-9_-]{1,64}"), re.compile("[0-9a-f]{64}")
_EMAIL = re.compile("[A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9-]{1,63}(?:[.][A-Za-z0-9-]{1,63}){1,9}")
_UTC = re.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")
_NAME, _TEMPORARY = re.compile("([0-9a-f]{16})[.]json"), re.compile("[.][0-9a-f]{16}[.]tmp")
Credential = collections.namedtuple(
    "Credential", "app route account_id client_id secret user_id host_user"
)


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
    """The user's own object of this kind: a folder 0700; a file with only owner read and
    write bits and no hard link."""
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
    except OSError:
        raise Refused(unsafe) from None
    finally:
        os.close(descriptor)
    data = b"".join(chunks)
    if info.st_size > MAX_FILE or len(data) != info.st_size:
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
    return (json.dumps(value, ensure_ascii=True, sort_keys=True, indent=indent) + "\n").encode(
        "ascii"
    )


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


# Credentials: ~/.config/branespace-zoom/read.json and write.json; the key set decides the route.
def config_folder(home):
    if not isinstance(home, str) or not home.startswith("/"):
        raise Refused("credential_missing")
    return _directory(os.path.join(home, *CONFIG), "credential_missing", "credential_unsafe")


def _value_ok(key, value):
    if not isinstance(value, str) or value.startswith(PLACEHOLDERS):
        return False
    if key in LIMITS:
        printable = all(33 <= ord(character) <= 126 for character in value)
        return (
            printable
            and 1 <= len(value) <= LIMITS[key]
            and (key != "client_id" or ":" not in value)
        )
    if key == "host_user":
        email = len(value) <= 254 and _EMAIL.fullmatch(value) is not None
        return value.lower() != "me" and (_ID.fullmatch(value) is not None or email)
    return _ID.fullmatch(value) is not None


def load_credential(folder, app):
    """One app's credential, its values checked; never printed, never in an error."""
    raw = _read(
        folder, app + ".json", "credential_missing", "credential_unsafe", "credential_invalid"
    )
    try:
        value = decode(raw)
    except ValueError:
        raise Refused("credential_invalid") from None
    routes = [route for route, keys in ROUTE_KEYS.items() if sorted(value) == sorted(keys)]
    if not routes or not all(_value_ok(key, item) for key, item in value.items()):
        raise Refused("credential_invalid")
    if app == "write" and routes[0] != "user":
        raise Refused("credential_route")
    secret = value.get("refresh_token") or value["client_secret"]
    parts = (
        value["account_id"],
        value["client_id"],
        secret,
        value.get("user_id"),
        value.get("host_user"),
    )
    return Credential(app, routes[0], *parts)


def read_status(home):
    """check's view of read.json, never sent anywhere: (ok, missing, unsafe, invalid or
    signin_required, and the route or None)."""
    try:
        folder = config_folder(home)
    except Refused as refused:
        return refused.code.replace("credential_", ""), None
    try:
        credential = load_credential(folder, "read")
        old = hashlib.sha256(credential.secret.encode("ascii")).hexdigest()
        marker = pending(folder, "read") if credential.route == "user" else None
        return ("signin_required" if marker in ("", old) else "ok"), credential.route
    except Refused as refused:
        return refused.code.replace("credential_", ""), None
    finally:
        close(folder)


def statuses(home):
    """check's six file states: the read credential and its route, the write file by lstat,
    local.key, the state folder and the unresolved writes. Nothing is created or sent."""
    read, route = read_status(home)
    state, unresolved = state_status(home)
    found = {
        "read_credential": read,
        "read_route": route,
        "write_credential": presence(home, "write"),
    }
    return dict(found, local_key=key_status(home), state_folder=state, unresolved_writes=unresolved)


def optional_credential(folder, app):
    """The credential, or None when its file does not exist."""
    try:
        return load_credential(folder, app)
    except Refused as refused:
        if refused.code != "credential_missing":
            raise
        return None


def presence(home, app):
    """present, missing or unsafe, by lstat alone: the file is never opened."""
    if not isinstance(home, str) or not home.startswith("/"):
        return "missing"
    try:
        info = os.lstat(os.path.join(home, *CONFIG, app + ".json"))
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "unsafe"
    return "present" if _private(info, stat.S_ISREG) else "unsafe"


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


# Rotation: the pending marker is durable before the refresh request (zoom_rest.refresh).
def pending(folder, app):
    """None without a marker, else the SHA-256 of the token it replaces, or "" when it cannot
    be read as one, which then needs a sign-in."""
    try:
        raw = _read(folder, app + ".pending", "absent", "credential_unsafe", "unreadable")
        value = decode(raw)
    except Refused as refused:
        if refused.code not in ("absent", "unreadable"):
            raise
        return None if refused.code == "absent" else ""
    except ValueError:
        return ""
    good = (
        sorted(value) == ["app", "old", "schema", "started"] and value["schema"] == PENDING_SCHEMA
    )
    good = good and value["app"] == app and isinstance(value["started"], str)
    good = good and isinstance(value["old"], str) and _HEX.fullmatch(value["old"]) is not None
    return value["old"] if good and _UTC.fullmatch(value["started"]) else ""


def mark_pending(folder, app, old, started):
    value = {"schema": PENDING_SCHEMA, "app": app, "started": started, "old": old}
    try:
        _create(folder, app + ".pending", _encode(value))
        flush(folder)
    except OSError:
        raise Refused("credential_unsafe") from None


def clear_pending(folder, app):
    try:
        _remove(folder, app + ".pending")
    except OSError:
        raise Refused("credential_not_saved") from None


def save_credential(folder, app, values, signin=False):
    """Save a rotated or new credential atomically, then remove the marker. A stale temporary
    file from a crash is never promoted: a refresh then fails, and only a sign-in removes it."""
    temporary = app + ".json.tmp"
    try:
        if signin:
            _remove(folder, temporary)
        _replace(folder, _encode(values), temporary, app + ".json")
        _remove(folder, app + ".pending")
    except OSError:
        raise Refused("credential_not_saved") from None


def local_key(home, create, credential=None):
    """The 32 bytes of local.key, created on first need, and only after the named credential has
    passed its checks; key_missing or key_unsafe otherwise."""
    folder = config_folder(home)
    try:
        if credential is not None:
            load_credential(folder, credential)
        try:
            raw = _read(folder, KEY_FILE, "key_missing", "key_unsafe", "key_unsafe")
        except Refused as refused:
            if refused.code != "key_missing" or not create:
                raise
            try:
                _create(folder, KEY_FILE, (os.urandom(32).hex() + "\n").encode("ascii"))
                flush(folder)
            except FileExistsError:
                pass
            except OSError:
                raise Refused("key_unsafe") from None
            raw = _read(folder, KEY_FILE, "key_missing", "key_unsafe", "key_unsafe")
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


# The state folder: state.lock, cooldown.json, reviews/ and receipts/, outside every home.
class State:
    def __init__(self, folder, receipts, reviews):
        self.folder, self.receipts, self.reviews, self.lock = folder, receipts, reviews, None

    def close(self):
        close(self.lock, self.receipts, self.reviews, self.folder)
        self.lock = self.receipts = self.reviews = self.folder = None


def state_path(home):
    return os.path.join(home, *STATE_FOLDERS.get(sys.platform, OTHER_STATE_FOLDER))


def _exists(folder, name):
    try:
        os.stat(name, dir_fd=folder, follow_symlinks=False)
    except FileNotFoundError:
        return False
    return True


def open_state(home, create):
    """The state folder and its two subfolders; state_missing when absent and not created."""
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
        for name in ("receipts", "reviews"):
            if create and not _exists(folder, name):
                os.mkdir(name, 0o700, dir_fd=folder)
                flush(folder)
            try:
                parts.append(_directory(name, "state_missing", "state_unsafe", folder))
            except Refused as refused:
                if create or refused.code != "state_missing":
                    raise
                parts.append(None)
    except (Refused, OSError) as error:
        close(*parts, folder)
        raise error if isinstance(error, Refused) else Refused("state_unsafe") from None
    return State(folder, *parts)


def lock_state(state):
    """Take state.lock and remove only the temporary names this script itself writes."""
    state.lock = lock(state.folder, "state.lock", "state_unsafe")
    try:
        for folder in (state.receipts, state.reviews):
            if folder is None:  # not created yet: opened by resolve, which creates nothing
                continue
            for name in os.listdir(folder):
                if _TEMPORARY.fullmatch(name):
                    os.unlink(name, dir_fd=folder)
            flush(folder)
        _remove(state.folder, ".cooldown.json.tmp")
    except OSError:
        raise Refused("state_unsafe") from None


def state_key(state):
    """The 32 bytes of state.key, which keys the payload digests and fingerprints of reviews and
    receipts, apart from local.key. Made under the state lock before the first record; missing
    while records exist is state_unsafe, so that a lost key never lifts the duplicate guard."""
    try:
        raw = _read(state.folder, STATE_KEY, "absent", "state_unsafe", "state_unsafe")
    except Refused as refused:
        folders = [folder for folder in (state.receipts, state.reviews) if folder is not None]
        if refused.code != "absent" or any(
            _NAME.fullmatch(n) for f in folders for n in os.listdir(f)
        ):
            raise Refused("state_unsafe") from None
        try:
            _create(state.folder, STATE_KEY, (os.urandom(32).hex() + "\n").encode("ascii"))
            flush(state.folder)
        except OSError:
            raise Refused("state_unsafe") from None
        raw = _read(state.folder, STATE_KEY, "state_unsafe", "state_unsafe", "state_unsafe")
    return _key_bytes(raw, "state_unsafe")


def born(path):
    """When a folder was made: its birth time where the system keeps one, else its last status
    change; None when it cannot be read. A write compares its turn folder with its review."""
    try:
        info = os.stat(path, follow_symlinks=False)
    except (OSError, ValueError):
        return None
    return getattr(info, "st_birthtime", None) or info.st_ctime


def state_status(home):
    """ok, missing or unsafe, and the number of unresolved writes (None when unknown)."""
    try:
        state = open_state(home, False)
    except Refused as refused:
        return ("missing" if refused.code == "state_missing" else "unsafe"), None
    try:
        return "ok", sum(1 for receipt in receipts(state) if blocking(receipt))
    except Refused:
        return "ok", None
    finally:
        state.close()


def new_id(folder):
    names = set(os.listdir(folder))
    while True:
        value = os.urandom(8).hex()
        if value + ".json" not in names:
            return value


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
        ):
            raise Refused("receipt_unreadable")
        rows.append(value)
    return sorted(rows, key=lambda row: (row["created"], row[field]))


# Receipts: one per write attempt, never pruned, each change checked.
def receipts(state):
    return _records(state.receipts, RECEIPT_KEYS, RECEIPT_SCHEMA, "receipt")


def blocking(receipt):
    return receipt["state"] in BLOCKING and receipt["resolution"] is None


def guard(state, account, host, now, cap):
    """The write guards, matched on the IDs stored in clear whatever key wrote a receipt, so
    that a new local.key lifts none: an unresolved write blocks the host, then the cooldown,
    then the daily cap counts every receipt of today but not_sent. Returns (rows, today)."""
    rows = receipts(state)
    mine = [row for row in rows if (row["account"], row["host"]) == (account, host)]
    unresolved = [row["receipt"] for row in mine if blocking(row)]
    if unresolved:
        raise Refused("writes_blocked", receipts=unresolved[-10:])
    until = cooldown(state).get(account + "/" + host, 0)
    if until > now:
        raise Refused("cooldown_active", retry_after_seconds=int(until - now))
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    today = sum(1 for row in mine if row["created"][:10] == day and row["state"] != "not_sent")
    if today >= cap:
        raise Refused("daily_cap_reached", writes_today=today, daily_cap=cap)
    return rows, today


def _resolution_ok(value):
    good = isinstance(value, dict) and sorted(value) == ["at", "verdict"]
    return good and value["verdict"] in ("applied", "not_applied")


def check_transition(old, new):
    """(new) to dispatching; dispatching to a final state; afterwards only updated, and the
    resolution once for an uncertain outcome. An uncertain state is never converted."""
    good = sorted(new) == sorted(RECEIPT_KEYS) and new["schema"] == RECEIPT_SCHEMA
    good = good and new["state"] in STATES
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
            good = good and (old["meeting_id"] == new["meeting_id"] or old["kind"] == "create")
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


# Reviews: written by zoom_review.py, consumed by the one write that uses them.
def reviews(state):
    return _records(state.reviews, REVIEW_KEYS, REVIEW_SCHEMA, "review")


def epoch(text):
    return calendar.timegm(time.strptime(text, "%Y-%m-%dT%H:%M:%SZ"))


def review_key(record):
    return record["kind"], record["target"] if record["kind"] == "update" else record[
        "payload_sha256"
    ]


def put_review(state, record, now):
    """Write one review record, replacing an older one with the same key, dropping expired
    ones and keeping at most 20."""
    kept = []
    for row in reviews(state):
        if epoch(row["expires"]) <= now or review_key(row) == review_key(record):
            take_review(state, row["review"])
        else:
            kept.append(row)
    for row in kept[: max(0, len(kept) - (MAX_REVIEWS - 1))]:
        take_review(state, row["review"])
    name = record["review"]
    _replace(state.reviews, _encode(record, 1), "." + name + ".tmp", name + ".json")


def take_review(state, review):
    _remove(state.reviews, review + ".json")


# Cooldown: {"<account id>/<host id>": until epoch seconds}, set after a 429 to zoom_write.py.
def cooldown(state):
    try:
        value = decode(
            _read(state.folder, "cooldown.json", "absent", "state_unsafe", "state_unsafe")
        )
    except Refused as refused:
        if refused.code != "absent":
            raise
        return {}
    except ValueError:
        raise Refused("state_unsafe") from None
    if not all(isinstance(k, str) and type(v) is int and v >= 0 for k, v in value.items()):
        raise Refused("state_unsafe")
    return value


def set_cooldown(state, key, until, now):
    entries = {name: value for name, value in cooldown(state).items() if value > now}
    entries[key] = max(entries.get(key, 0), int(until))
    _replace(state.folder, _encode(entries), ".cooldown.json.tmp", "cooldown.json")
