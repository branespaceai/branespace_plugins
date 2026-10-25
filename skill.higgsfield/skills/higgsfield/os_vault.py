"""Operating-system credential stores for Branespace skill scripts, interface 1.

A plugin-neutral shared module: every plugin that carries it keeps this file byte-identical,
and a change is made once and copied to every carrier in the same change. It holds no service
name, attribute, account, label, value format, limit, error code or text of any plugin: the
caller passes them as an Item. Three backends, chosen by the platform, never a file:

- macOS: the login Keychain through /usr/bin/security; the secret travels as hex on one stdin
  line of security -i, never in argv or the environment; stderr is never read.
- Linux: the Secret Service through libsecret, on the session bus at /run/user/<uid>/bus only,
  never auto-started, never unlocked, in the existing default collection.
- Windows: Credential Manager through advapi32, a generic credential with an ASCII blob.

Every store call is bounded by CALL_TIMEOUT. store() writes, reads back and compares; a read-back
that is neither the new value nor the previous one deletes the item once. Refused carries only a
neutral code and reason, never a value. The hooks of open_vault are for tests only. Standard
library only, Python 3.9 or later, no POSIX-only import.
"""

import ctypes
import hmac
import os
import re
import stat
import subprocess
import sys
import threading

OS_VAULT_INTERFACE = 1
CALL_TIMEOUT, STDOUT_MAX, SECURITY_LINE_MAX = 20, 8192, 4000
WINDOWS_BLOB_MAX, LINUX_SECRET_MAX = 2560, 4096
SECURITY, CHILD_PATH = "/usr/bin/security", "/usr/bin:/bin:/usr/sbin:/sbin"
KEYCHAIN = ("Library", "Keychains", "login.keychain-db")
CODES = ("missing", "locked", "ambiguous", "unreadable", "unavailable", "failed")
STATUSES = ("present", "missing", "locked", "ambiguous", "unreadable", "unavailable")
FOUND, MISSING, LOCKED = 0, 44, (36, 51)  # the low byte of the OSStatus as the exit status
_NAME, _TARGET = re.compile("[A-Za-z0-9._:-]{1,128}"), re.compile("[A-Za-z0-9._:/-]{1,256}")
_ATTRIBUTE, _VALUE = re.compile("[a-z][a-z0-9:._-]{0,63}"), re.compile("[A-Za-z0-9._:/-]{1,128}")
_LABEL, _PATH = re.compile("[ -~]{1,128}"), re.compile("/[A-Za-z0-9._/-]*")


class Refused(Exception):
    """A neutral code and an optional reason; never a value."""

    def __init__(self, code, reason=None):
        super().__init__(code)
        self.code, self.reason = code, reason


def _text(value, pattern):
    return isinstance(value, str) and pattern.fullmatch(value) is not None


class Item:
    """The item one plugin keeps: its names, attributes, Windows target and value rule."""

    def __init__(self, service, account, label, attributes, target, value_max, value_pattern):
        attributes = dict(attributes) if isinstance(attributes, dict) else None
        good = _text(service, _NAME) and _text(account, _NAME) and _text(target, _TARGET)
        good = good and _text(label, _LABEL) and attributes is not None
        good = good and 1 <= len(attributes or ()) <= 8
        good = good and all(
            _text(k, _ATTRIBUTE) and _text(v, _VALUE) for k, v in attributes.items()
        )
        good = good and type(value_max) is int and 1 <= value_max <= WINDOWS_BLOB_MAX
        if not good or not isinstance(value_pattern, str):
            raise ValueError("item")
        try:
            pattern = re.compile(value_pattern)
        except re.error:
            raise ValueError("item pattern") from None
        self.service, self.account, self.label, self.target = service, account, label, target
        self.attributes, self.value_max, self.pattern = attributes, value_max, pattern

    def accepts(self, value):
        """The whole value matches the caller's pattern, within value_max, ASCII 33 to 126."""
        good = isinstance(value, str) and 1 <= len(value) <= self.value_max
        good = good and all(33 <= ord(character) <= 126 for character in value)
        return good and self.pattern.fullmatch(value) is not None


def _same(left, right):
    return hmac.compare_digest(left.encode("ascii"), right.encode("ascii"))


def _settle(vault, value, previous):
    """The read-back after a write: saved, unchanged (the store kept the previous value), or a
    damaged or foreign value that is deleted once, so that it never stays in use."""
    try:
        back = vault.read()
    except Refused:
        back = None
    if back is not None and _same(back, value):
        return "saved"
    if back is not None and previous is not None and _same(back, previous):
        raise Refused("failed", "unchanged")
    try:
        vault.delete()
    except Refused:
        raise Refused("failed", "failed") from None
    raise Refused("failed", "removed")


def _status(refused):
    """probe's (status, reason) of a refusal."""
    if refused.code in ("missing", "ambiguous", "unreadable"):
        return refused.code, None
    if refused.code == "locked":
        return "locked", refused.reason
    return "unavailable", refused.reason if refused.code == "unavailable" else "failed"


def _spawn(argv, data, env, timeout):
    """One child: no shell, stdin a pipe only when it carries data, stderr discarded, cwd /."""
    try:
        child = subprocess.Popen(
            argv,
            stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd="/",
            close_fds=True,
            env=env,
        )
    except OSError:
        raise Refused("unavailable", "failed") from None
    try:
        out, _ = child.communicate(data, timeout=timeout)
    except subprocess.TimeoutExpired:
        child.kill()
        child.communicate()
        raise Refused("unavailable", "timeout") from None
    return child.returncode, out or b""


class MacKeychain:
    """The login Keychain through /usr/bin/security, a sealed system tool."""

    kind = "keychain"

    def __init__(self, item, home, user, uid, runner=None, lstat=None):
        self.item, self.uid, self.run, self.lstat = item, uid, runner or _spawn, lstat or os.lstat
        self.keychain = os.path.join(home, *KEYCHAIN) if isinstance(home, str) else None
        self.env = {"HOME": home, "USER": user, "LOGNAME": user, "PATH": CHILD_PATH}
        self.env.update(LANG="C", LC_ALL="C", TMPDIR="/tmp")

    def _ready(self):
        """The tool and the keychain file, checked before anything is spawned."""
        try:
            info = self.lstat(SECURITY)
        except OSError:
            raise Refused("unavailable", "tool_missing") from None
        if not stat.S_ISREG(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
            raise Refused("unavailable", "tool_unsafe")
        good = _text(self.keychain, _PATH) and all(isinstance(v, str) for v in self.env.values())
        try:
            info = self.lstat(self.keychain) if good else None
        except OSError:
            info = None
        if info is None or not stat.S_ISREG(info.st_mode) or info.st_uid != self.uid:
            raise Refused("unavailable", "no_login_keychain")

    def _call(self, argv, data=None):
        code, out = self.run(argv, data, dict(self.env), CALL_TIMEOUT)
        if len(out) > STDOUT_MAX:
            raise Refused("unreadable")
        return code, out

    def _argv(self, verb, *extra):
        names = ["-a", self.item.account, "-s", self.item.service]
        return [SECURITY, verb] + names + list(extra) + [self.keychain]

    def probe(self):
        try:
            self._ready()
            code, _ = self._call(self._argv("find-generic-password"))
        except Refused as refused:
            return _status(refused)
        if code == FOUND:
            return "present", None
        if code == MISSING:
            return "missing", None
        return ("locked", "keychain") if code in LOCKED else ("unavailable", "failed")

    def read(self):
        self._ready()
        code, out = self._call(self._argv("find-generic-password", "-w"))
        if code == MISSING:
            raise Refused("missing")
        if code in LOCKED:
            raise Refused("locked", "keychain")
        if code != FOUND:
            raise Refused("unavailable", "failed")
        if not out.endswith(b"\n") or out.count(b"\n") != 1:
            raise Refused("unreadable")
        try:
            value = out[:-1].decode("ascii")
        except UnicodeError:
            raise Refused("unreadable") from None
        if not self.item.accepts(value):
            raise Refused("unreadable")
        return value

    def line(self, value):
        """The one stdin line of security -i: built whole, at most SECURITY_LINE_MAX bytes before
        its single LF, the secret only as hex."""
        text = "add-generic-password -U -a " + self.item.account + " -s " + self.item.service
        text += " -X " + value.encode("ascii").hex() + " " + self.keychain + "\n"
        data = text.encode("ascii")
        if len(data) - 1 > SECURITY_LINE_MAX:
            raise Refused("unavailable", "line_too_long")
        if data.count(b"\n") != 1 or b"\r" in data or b"\0" in data:
            raise Refused("unavailable", "failed")
        return data

    def store(self, value):
        if not self.item.accepts(value):
            raise Refused("unreadable")
        self._ready()
        data = self.line(value)
        previous = _previous(self)
        try:
            code, _ = self._call([SECURITY, "-i"], data)
        except Refused:
            raise Refused("failed", "failed") from None
        if code != 0:
            raise Refused("failed", "failed")
        return _settle(self, value, previous)

    def delete(self):
        self._ready()
        try:
            code, _ = self._call(self._argv("delete-generic-password"))
        except Refused:
            raise Refused("failed", "failed") from None
        if code == FOUND:
            return True
        if code == MISSING:
            return False
        if code in LOCKED:
            raise Refused("locked", "keychain")
        raise Refused("failed", "failed")


def _previous(vault):
    """The value saved now, kept only in memory, or None when there is none or it is not one."""
    try:
        return vault.read()
    except Refused as refused:
        if refused.code in ("missing", "unreadable"):
            return None
        raise


# Linux: libsecret through ctypes, with the full signature table.
class _GList(ctypes.Structure):
    _fields_ = [("data", ctypes.c_void_p), ("next", ctypes.c_void_p), ("prev", ctypes.c_void_p)]


LIBRARIES = ("libsecret-1.so.0", "libglib-2.0.so.0", "libgobject-2.0.so.0", "libgio-2.0.so.0")
_P, _S, _I, _Z = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_size_t
_E = ctypes.POINTER(ctypes.c_void_p)
SIGNATURES = (
    (0, "secret_service_get_type", [], _Z),
    (0, "secret_service_open_sync", [_Z, _S, _I, _P, _E], _P),
    (0, "secret_service_search_sync", [_P, _P, _P, _I, _P, _E], _P),
    (0, "secret_item_create_sync", [_P, _P, _P, _S, _P, _I, _P, _E], _P),
    (0, "secret_item_set_secret_sync", [_P, _P, _P, _E], _I),
    (0, "secret_item_get_attributes", [_P], _P),
    (0, "secret_item_get_locked", [_P], _I),
    (0, "secret_item_load_secret_sync", [_P, _P, _E], _I),
    (0, "secret_item_get_secret", [_P], _P),
    (0, "secret_item_delete_sync", [_P, _P, _E], _I),
    (0, "secret_value_new", [_P, ctypes.c_ssize_t, _S], _P),
    (0, "secret_value_get", [_P, ctypes.POINTER(_Z)], _P),
    (0, "secret_value_unref", [_P], None),
    (0, "secret_collection_for_alias_sync", [_P, _S, _I, _P, _E], _P),
    (0, "secret_collection_get_locked", [_P], _I),
    (3, "g_cancellable_new", [], _P),
    (3, "g_cancellable_cancel", [_P], None),
    (3, "g_dbus_proxy_new_for_bus_sync", [_I, _I, _P, _S, _S, _S, _P, _E], _P),
    (3, "g_dbus_proxy_get_name_owner", [_P], _P),
    (1, "g_error_free", [_P], None),
    (1, "g_free", [_P], None),
    (1, "g_hash_table_new", [_P, _P], _P),
    (1, "g_hash_table_insert", [_P, _P, _P], _I),
    (1, "g_hash_table_lookup", [_P, _S], _P),
    (1, "g_hash_table_unref", [_P], None),
    (1, "g_list_free_full", [_P, _P], None),
    (2, "g_object_unref", [_P], None),
)
BUS_SESSION, PROXY_FLAGS, OPEN_SESSION, SEARCH_ALL, CREATE_REPLACE = 2, 7, 2, 2, 2
SERVICE_BUS = (b"org.freedesktop.secrets", b"/org/freedesktop/secrets")
SERVICE_BUS += (b"org.freedesktop.Secret.Service",)


def _libraries():
    return tuple(ctypes.CDLL(name) for name in LIBRARIES)


def configure(libraries):
    """Set every argtypes and restype of the signature table on the four libraries."""
    for index, name, arguments, result in SIGNATURES:
        function = getattr(libraries[index], name)
        function.argtypes, function.restype = arguments, result
    return libraries


class SecretService:
    """The Secret Service's default collection through libsecret, on /run/user/<uid>/bus."""

    kind = "secret_service"

    def __init__(self, item, uid, libraries=None, lstat=None):
        self.item, self.uid = item, uid
        self.loader, self.lstat = libraries or _libraries, lstat or os.lstat

    def _bus(self):
        """Bus discovery, the same in Core and in a terminal: the address is replaced in this
        process only, before GLib loads; no XDG variable is read and nothing is autolaunched."""
        if type(self.uid) is not int:
            raise Refused("unavailable", "platform")
        folder = "/run/user/" + str(self.uid)
        checks = ((folder, stat.S_ISDIR, 0o700), (folder + "/bus", stat.S_ISSOCK, None))
        for path, kind, mode in checks:
            try:
                info = self.lstat(path)
            except FileNotFoundError:
                raise Refused("unavailable", "no_session_bus") from None
            except OSError:
                raise Refused("unavailable", "bus_unsafe") from None
            if not kind(info.st_mode) or info.st_uid != self.uid:
                raise Refused("unavailable", "bus_unsafe")
            if mode is not None and stat.S_IMODE(info.st_mode) != mode:
                raise Refused("unavailable", "bus_unsafe")
        os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=" + folder + "/bus"

    def _open(self):
        """The bus, the libraries, a cancellable with its timer, and the Secret Service."""
        self._bus()
        try:
            self.secret, self.glib, self.gobject, self.gio = configure(self.loader())
        except (OSError, AttributeError, TypeError):
            raise Refused("unavailable", "library_missing") from None
        self.cancellable = self.gio.g_cancellable_new()
        cancel = self.gio.g_cancellable_cancel
        self.timer = threading.Timer(CALL_TIMEOUT, cancel, (self.cancellable,))
        self.timer.daemon = True
        self.timer.start()
        self.service, self.table, self.kept, self.lists = None, None, [], []
        try:
            flags = (BUS_SESSION, PROXY_FLAGS, None) + SERVICE_BUS
            proxy = self._call(False, self.gio.g_dbus_proxy_new_for_bus_sync, *flags)
            if not proxy:
                raise Refused("unavailable", "no_secret_service")
            owner = self.gio.g_dbus_proxy_get_name_owner(proxy)
            self.gobject.g_object_unref(proxy)
            if not owner:
                raise Refused("unavailable", "no_secret_service")
            try:
                kind, name = self.secret.secret_service_get_type(), ctypes.c_char_p(owner)
                opening = self.secret.secret_service_open_sync
                self.service = self._call(False, opening, kind, name, OPEN_SESSION)
            finally:
                self.glib.g_free(owner)
            if not self.service:
                raise Refused("unavailable", "no_secret_service")
            self.table = self._attributes()
        except BaseException:
            self._close()
            raise

    def _close(self):
        unref = ctypes.cast(self.gobject.g_object_unref, ctypes.c_void_p)
        for found in self.lists:
            self.glib.g_list_free_full(found, unref)
        if self.table:
            self.glib.g_hash_table_unref(self.table)
        if self.service:
            self.gobject.g_object_unref(self.service)
        self.timer.cancel()
        self.timer.join()
        self.gobject.g_object_unref(self.cancellable)

    def _call(self, change, function, *arguments):
        """One libsecret call with the cancellable; a GError is freed, never decoded."""
        error = ctypes.c_void_p()
        result = function(*(arguments + (self.cancellable, ctypes.byref(error))))
        if error.value:
            self.glib.g_error_free(error)
            raise Refused("failed", "failed") if change else Refused("unavailable", "failed")
        return result

    def _attributes(self):
        glib = self.glib
        hashing = ctypes.cast(glib.g_str_hash, ctypes.c_void_p)
        table = glib.g_hash_table_new(hashing, ctypes.cast(glib.g_str_equal, ctypes.c_void_p))
        for name, value in self.item.attributes.items():
            pair = tuple(
                ctypes.create_string_buffer(text.encode("ascii")) for text in (name, value)
            )
            self.kept.append(pair)
            glib.g_hash_table_insert(table, *pair)
        return table

    def _find(self, need_one=True):
        """The one item that carries the caller's attributes, each with exactly its value; other
        attributes a store adds are ignored. None when there is none and need_one is False. The
        list stays alive, and with it the item, until the session closes."""
        searching = self.secret.secret_service_search_sync
        found = self._call(False, searching, self.service, None, self.table, SEARCH_ALL)
        if found:
            self.lists.append(found)
        items, node = [], found
        while node:
            entry = ctypes.cast(node, ctypes.POINTER(_GList)).contents
            items.append(entry.data)
            node = entry.next
        if not items:
            if need_one:
                raise Refused("missing")
            return None
        if len(items) > 1:
            raise Refused("ambiguous")
        self._check(items[0])
        if self.secret.secret_item_get_locked(items[0]):
            raise Refused("locked", "item")
        return items[0]

    def _check(self, item):
        table = self.secret.secret_item_get_attributes(item)
        if not table:
            raise Refused("unreadable")
        try:
            for name, value in self.item.attributes.items():
                found = self.glib.g_hash_table_lookup(table, name.encode("ascii"))
                if not found or ctypes.string_at(found) != value.encode("ascii"):
                    raise Refused("unreadable")
        finally:
            self.glib.g_hash_table_unref(table)

    def _session(self, work):
        self._open()
        try:
            return work()
        finally:
            self._close()

    def probe(self):
        try:
            self._session(self._find)
        except Refused as refused:
            return _status(refused)
        return "present", None

    def read(self):
        return self._session(lambda: self._load(self._find()))

    def _load(self, item):
        if not self._call(False, self.secret.secret_item_load_secret_sync, item):
            raise Refused("unavailable", "failed")
        loaded = self.secret.secret_item_get_secret(item)
        if not loaded:
            raise Refused("unreadable")
        try:
            length = ctypes.c_size_t()
            data = self.secret.secret_value_get(loaded, ctypes.byref(length))
            size = length.value
            if not data or size > LINUX_SECRET_MAX or size > self.item.value_max:
                raise Refused("unreadable")
            raw = ctypes.string_at(data, size)
        finally:
            self.secret.secret_value_unref(loaded)
        try:
            value = raw.decode("ascii")
        except UnicodeError:
            raise Refused("unreadable") from None
        if not self.item.accepts(value):
            raise Refused("unreadable")
        return value

    def store(self, value):
        if not self.item.accepts(value):
            raise Refused("unreadable")
        previous = _previous(self)
        self._session(lambda: self._write(value))
        return _settle(self, value, previous)

    def _write(self, value):
        item = self._find(need_one=False)
        collection = None
        if item is None:
            alias = self.secret.secret_collection_for_alias_sync
            collection = self._call(False, alias, self.service, b"default", 0)
            if not collection:
                raise Refused("unavailable", "no_default_collection")
        buffer = ctypes.create_string_buffer(value.encode("ascii"))
        secret = self.secret.secret_value_new(buffer, len(value), b"text/plain")
        try:
            if item is not None:
                self._call(True, self.secret.secret_item_set_secret_sync, item, secret)
                return
            if self.secret.secret_collection_get_locked(collection):
                raise Refused("locked", "collection")
            label = self.item.label.encode("ascii")
            arguments = (collection, None, self.table, label, secret, CREATE_REPLACE)
            created = self._call(True, self.secret.secret_item_create_sync, *arguments)
            if created:
                self.gobject.g_object_unref(created)
        finally:
            self.secret.secret_value_unref(secret)
            if collection:
                self.gobject.g_object_unref(collection)

    def delete(self):
        def work():
            item = self._find(need_one=False)
            if item is None:
                return False
            self._call(True, self.secret.secret_item_delete_sync, item)
            return True

        return self._session(work)


# Windows: Credential Manager through advapi32; DWORD is explicit, wintypes.DWORD is 8 bytes on
# the LP64 systems the tests run on.
DWORD = ctypes.c_uint32


class FILETIME(ctypes.Structure):
    _fields_ = [("dwLowDateTime", DWORD), ("dwHighDateTime", DWORD)]


class CREDENTIALW(ctypes.Structure):
    _fields_ = [
        ("Flags", DWORD),
        ("Type", DWORD),
        ("TargetName", ctypes.c_wchar_p),
        ("Comment", ctypes.c_wchar_p),
        ("LastWritten", FILETIME),
        ("CredentialBlobSize", DWORD),
        ("CredentialBlob", ctypes.POINTER(ctypes.c_ubyte)),
        ("Persist", DWORD),
        ("AttributeCount", DWORD),
        ("Attributes", ctypes.c_void_p),
        ("TargetAlias", ctypes.c_wchar_p),
        ("UserName", ctypes.c_wchar_p),
    ]


CRED_TYPE_GENERIC, CRED_PERSIST_LOCAL_MACHINE = 1, 2
ERROR_NOT_FOUND, ERROR_NO_SUCH_LOGON_SESSION = 1168, 1312
_CREDENTIAL = ctypes.POINTER(CREDENTIALW)


def _advapi32():
    api = ctypes.WinDLL("advapi32", use_last_error=True)
    api.get_last_error = ctypes.get_last_error
    return api


def configure_advapi32(api):
    api.CredWriteW.argtypes, api.CredWriteW.restype = [_CREDENTIAL, DWORD], ctypes.c_int
    api.CredReadW.argtypes = [ctypes.c_wchar_p, DWORD, DWORD, ctypes.POINTER(_CREDENTIAL)]
    api.CredReadW.restype = ctypes.c_int
    api.CredDeleteW.argtypes = [ctypes.c_wchar_p, DWORD, DWORD]
    api.CredDeleteW.restype = ctypes.c_int
    api.CredFree.argtypes, api.CredFree.restype = [ctypes.c_void_p], None
    return api


class CredentialManager:
    """A generic credential, local to this computer, holding the value as an ASCII blob."""

    kind = "credential_manager"

    def __init__(self, item, advapi32=None):
        self.item, self.loader = item, (lambda: advapi32) if advapi32 is not None else _advapi32

    def _api(self):
        try:
            return configure_advapi32(self.loader())
        except (OSError, AttributeError):
            raise Refused("unavailable", "library_missing") from None

    def _error(self, api, change):
        code = api.get_last_error()
        if code == ERROR_NOT_FOUND:
            return Refused("missing")
        if code == ERROR_NO_SUCH_LOGON_SESSION:
            return Refused("unavailable", "no_logon_session")
        return Refused("failed", "failed") if change else Refused("unavailable", "failed")

    def _read(self, load):
        api, pointer = self._api(), _CREDENTIAL()
        if not api.CredReadW(self.item.target, CRED_TYPE_GENERIC, 0, ctypes.byref(pointer)):
            raise self._error(api, False)
        try:
            if not load:
                return None
            size = pointer.contents.CredentialBlobSize
            if not 1 <= size <= self.item.value_max:
                raise Refused("unreadable")
            raw = ctypes.string_at(pointer.contents.CredentialBlob, size)
        finally:
            api.CredFree(pointer)
        try:
            value = raw.decode("ascii")
        except UnicodeError:
            raise Refused("unreadable") from None
        if not self.item.accepts(value):
            raise Refused("unreadable")
        return value

    def probe(self):
        try:
            self._read(False)
        except Refused as refused:
            return _status(refused)
        return "present", None

    def read(self):
        return self._read(True)

    def store(self, value):
        if not self.item.accepts(value):
            raise Refused("unreadable")
        api, previous = self._api(), _previous(self)
        blob = value.encode("ascii")
        buffer = (ctypes.c_ubyte * len(blob)).from_buffer_copy(blob)
        credential = CREDENTIALW(Flags=0, Type=CRED_TYPE_GENERIC, TargetName=self.item.target)
        credential.Comment, credential.CredentialBlobSize = self.item.label, len(blob)
        credential.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))
        credential.Persist, credential.AttributeCount = CRED_PERSIST_LOCAL_MACHINE, 0
        credential.Attributes, credential.TargetAlias = None, None
        credential.UserName = self.item.account
        if not api.CredWriteW(ctypes.byref(credential), 0):
            refused = self._error(api, True)
            raise refused if refused.reason == "no_logon_session" else Refused("failed", "failed")
        return _settle(self, value, previous)

    def delete(self):
        api = self._api()
        if api.CredDeleteW(self.item.target, CRED_TYPE_GENERIC, 0):
            return True
        refused = self._error(api, True)
        if refused.code == "missing":
            return False
        raise refused


def open_vault(item, home, user, uid, hooks=None):
    """The store of this platform for one item. Tests only may give hooks: platform, a
    (sys.platform, os.name) pair; runner, libraries and advapi32 doubles; and lstat."""
    hooks = hooks or {}
    platform, name = hooks.get("platform") or (sys.platform, os.name)
    if platform == "darwin":
        return MacKeychain(item, home, user, uid, hooks.get("runner"), hooks.get("lstat"))
    if platform.startswith("linux"):
        return SecretService(item, uid, hooks.get("libraries"), hooks.get("lstat"))
    if name == "nt":
        return CredentialManager(item, hooks.get("advapi32"))
    raise Refused("unavailable", "platform")


if __name__ == "__main__":
    raise SystemExit(2)
