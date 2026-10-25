"""The shared credential-store module os_vault.py, interface 1, through test doubles only:
the platform choice, the Linux libsecret backend and the Windows advapi32 backend, with
libsecret, GLib, GObject and GIO functions over a list of items and an advapi32 with a last
error; store()'s outcomes saved, unchanged and removed on both.

Byte-identical in every plugin that carries os_vault.py, with __init__.py and
test_script_os_vault.py, whose basics (the module under test, the invented item, lstat, the
blocking setUp) it uses; it imports nothing from its carrier. Python 3.9 or later, standard
library only.
"""

import ctypes
import os
import threading
import types
import unittest
from unittest import mock

from os_vault_shared.test_script_os_vault import (
    ACCENT,
    ACCOUNT,
    ATTRIBUTES,
    BUS,
    DIR,
    FOLDER,
    HOME,
    KEYCHAIN,
    LABEL,
    LNK,
    MESSAGE,
    NAMES,
    OTHER,
    QUERY,
    RAW,
    RAW_DAMAGED,
    RAW_OTHER,
    REG,
    SERVICE,
    SOCK,
    TARGET,
    UID,
    USER,
    VALUE,
    E,
    Lstat,
    P,
    Runner,
    V,
    VaultTestCase,
    item,
    mac_lstat,
    node,
    nothing,
)


class GError(ctypes.Structure):
    _fields_ = [("domain", ctypes.c_uint32), ("code", ctypes.c_int), ("message", ctypes.c_char_p)]


class World:
    """What the native doubles share: recorded calls, addresses, kept buffers, errors."""

    def __init__(self):
        self.calls, self.unconfigured, self.errors, self.kept = [], [], set(), []
        self.next, self.gerror_at = 4096, None

    def address(self):
        self.next += 16
        return self.next

    def keep(self, data):
        self.kept.append(ctypes.create_string_buffer(data))
        return ctypes.addressof(self.kept[-1])

    def gerror(self):
        self.kept.append(GError(1, 2, MESSAGE))
        self.gerror_at = ctypes.addressof(self.kept[-1])
        return self.gerror_at

    def made(self, found):
        found.append(self.address())
        return found[-1]

    def named(self, name):
        return [call[1:] for call in self.calls if call[0] == name]


class Function:
    """A native function double: settable argtypes and restype, an address for ctypes.cast,
    each call recorded; a call before configure() is recorded as unconfigured; an error
    injected for its name is set through the last (GError) argument."""

    def __init__(self, world, name):
        self.world, self.name, self.argtypes, self.restype = world, name, None, None
        self._as_parameter_ = world.address()

    def __call__(self, *arguments):
        world = self.world
        world.calls.append((self.name,) + arguments)
        if self.argtypes is None:
            world.unconfigured.append(self.name)
        if self.name in world.errors:
            arguments[-1]._obj.value = world.gerror()
            return 0
        return world.do[self.name](*arguments)


class Library:
    def __init__(self, world, names):
        for name in names:
            setattr(self, name, Function(world, name))


class Secrets(World):
    """libsecret, GLib, GObject and GIO (library indices 0 to 3 of SIGNATURES) over a list of
    items in one default collection; each flag turns one native answer off."""

    def __init__(self, *items):
        super().__init__()
        self.items, self.tables, self.secrets, self.timers, self.loads = [], {}, {}, [], []
        self.cancellables, self.services, self.collections, self.lists, self.types = (
            [] for _ in range(5)
        )
        for attributes, value in items:
            self.add(attributes, value)
        self.proxy = self.owner = self.service = self.attributes = self.loaded = True
        self.secret = self.data = self.collection = True
        self.locked_collection = self.ignore = self.damage = False
        self.search = None
        self.do = dict.fromkeys(("g_cancellable_cancel", "g_error_free", "g_free"), nothing)
        self.do.update(dict.fromkeys(("g_list_free_full", "g_hash_table_unref"), nothing))
        self.do.update(dict.fromkeys(("g_object_unref", "secret_value_unref"), nothing))
        self.do.update(
            g_cancellable_new=lambda: self.made(self.cancellables),
            g_dbus_proxy_new_for_bus_sync=lambda *a: self.address() if self.proxy else None,
            g_dbus_proxy_get_name_owner=lambda p: self.keep(b":1.42") if self.owner else None,
            g_hash_table_new=lambda *a: self.table({}),
            g_hash_table_insert=lambda t, k, v: self.tables[t].update({k.value: v.value}),
            g_hash_table_lookup=lambda t, k: (
                self.keep(self.tables[t][k]) if k in self.tables[t] else None
            ),
            secret_service_get_type=lambda: 153,
            secret_service_open_sync=lambda *a: self.made(self.services) if self.service else None,
            secret_service_search_sync=self.search_sync,
            secret_item_get_attributes=self.attributes_of,
            secret_item_get_locked=lambda h: int(self.entry(h)["locked"]),
            secret_item_load_secret_sync=lambda *a: int(self.loaded),
            secret_item_get_secret=lambda h: (
                self.value(self.entry(h)["value"]) if self.secret else None
            ),
            secret_value_get=self.value_get,
            secret_value_new=self.value_new,
            secret_item_set_secret_sync=lambda h, v, *a: self.write(self.entry(h), self.secrets[v]),
            secret_collection_for_alias_sync=lambda *a: (
                self.made(self.collections) if self.collection else None
            ),
            secret_collection_get_locked=lambda c: int(self.locked_collection),
            secret_item_create_sync=self.create,
            secret_item_delete_sync=lambda h, *a: self.items.remove(self.entry(h)) or 1,
        )
        groups = [[], [], [], []]
        for index, name, _, _ in V.SIGNATURES:
            groups[index].append(name)
        self.libraries = tuple(Library(self, group) for group in groups)
        self.libraries[1].g_str_hash = Function(self, "g_str_hash")
        self.libraries[1].g_str_equal = Function(self, "g_str_equal")

    def loader(self):
        self.loads.append(os.environ.get("DBUS_SESSION_BUS_ADDRESS"))
        return self.libraries

    def timer(self, interval, function, args=None):
        made = types.SimpleNamespace(interval=interval, function=function, daemon=False, events=[])
        made.args = tuple(args or ())
        made.start = lambda: made.events.append(("start", len(self.calls)))
        made.cancel, made.join = (
            (lambda: made.events.append("cancel")),
            (lambda: made.events.append("join")),
        )
        self.timers.append(made)
        return made

    def add(self, attributes, value, locked=False):
        pairs = {k.encode("ascii"): v.encode("ascii") for k, v in attributes.items()}
        entry = {"attributes": pairs, "value": value, "locked": locked, "handle": self.address()}
        self.items.append(entry)
        return entry

    def entry(self, handle):
        return [entry for entry in self.items if entry["handle"] == handle][0]

    def table(self, pairs):
        self.tables[self.address()] = pairs
        return self.next

    def value(self, data):
        self.secrets[self.address()] = data
        return self.next

    def write(self, entry, data):
        if not self.ignore:
            entry["value"] = RAW_DAMAGED if self.damage else data
        return 1

    def attributes_of(self, handle):
        return self.table(dict(self.entry(handle)["attributes"])) if self.attributes else None

    def search_sync(self, service, schema, table, flags, cancellable, error):
        wanted, found = self.tables[table], self.search
        if found is None:
            found = [
                e for e in self.items if all(e["attributes"].get(k) == v for k, v in wanted.items())
            ]
        nodes = [V._GList(data=entry["handle"]) for entry in found]
        for here, there in zip(nodes, nodes[1:]):
            here.next = ctypes.addressof(there)
        self.kept.extend(nodes)
        self.lists.append(ctypes.addressof(nodes[0]) if nodes else None)
        return self.lists[-1]

    def value_get(self, value, length):
        length._obj.value = len(self.secrets[value])
        return self.keep(self.secrets[value]) if self.data else None

    def value_new(self, buffer, length, kind):
        self.types.append(kind)
        return self.value(buffer.raw[:length])

    def create(self, collection, schema, table, label, value, *rest):
        pairs = {k.decode("ascii"): v.decode("ascii") for k, v in self.tables[table].items()}
        entry = self.add(pairs, b"")
        self.write(entry, self.secrets[value])
        return entry["handle"]


def bus_lstat(**entries):
    table = {FOLDER: node(DIR, 0o700), BUS: node(SOCK, 0o777)}
    table.update({FOLDER if key == "folder" else BUS: value for key, value in entries.items()})
    return Lstat(table)


class Advapi(World):
    """advapi32 over one generic credential, with get_last_error: fail names a function whose
    call fails with that last error; a missing credential is 1168."""

    def __init__(self, blob=None):
        super().__init__()
        self.blob, self.size, self.last, self.fail = blob, None, 0, {}
        self.ignore = self.damage = False
        self.given, self.freed, self.written = [], [], []
        self.do = {"CredReadW": self.read, "CredWriteW": self.write, "CredDeleteW": self.delete}
        self.do["CredFree"] = lambda p: self.freed.append(
            ctypes.addressof(p.contents) if p else None
        )
        for name in self.do:
            setattr(self, name, Function(self, name))

    def get_last_error(self):
        return self.last

    def failed(self, name):
        self.last = self.fail.get(name, 1168 if self.blob is None and name != "CredWriteW" else 0)
        return bool(self.last)

    def read(self, target, kind, flags, pointer):
        if self.failed("CredReadW"):
            return 0
        size = len(self.blob) if self.size is None else self.size
        data = self.blob.ljust(max(size, len(self.blob), 1), b"\0")
        buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
        credential = V.CREDENTIALW(Flags=0, Type=1, TargetName=target, CredentialBlobSize=size)
        credential.CredentialBlob = ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte))
        self.kept += [buffer, credential]
        pointer._obj.contents = credential
        self.given.append(ctypes.addressof(credential))
        return 1

    def write(self, reference, flags):
        credential, skip = reference._obj, ("LastWritten", "CredentialBlob")
        fields = {n: getattr(credential, n) for n, _ in V.CREDENTIALW._fields_ if n not in skip}
        blob = ctypes.string_at(credential.CredentialBlob, credential.CredentialBlobSize)
        self.written.append(dict(fields, blob=blob, flags=flags))
        if self.failed("CredWriteW"):
            return 0
        self.blob = self.blob if self.ignore else RAW_DAMAGED if self.damage else blob
        return 1

    def delete(self, target, kind, flags):
        if self.failed("CredDeleteW"):
            return 0
        self.blob = None
        return 1


def windows(advapi=None, subject=None):
    advapi = Advapi() if advapi is None else advapi
    hooks = {"platform": ("win32", "nt"), "advapi32": advapi}
    return V.open_vault(subject or item(), None, USER, None, hooks), advapi


class PlatformTests(VaultTestCase):
    def test_darwin_gives_the_keychain_with_its_hooks(self):
        runner, lstat = Runner(), mac_lstat()
        hooks = {"platform": ("darwin", "posix"), "runner": runner, "lstat": lstat}
        vault = V.open_vault(item(), HOME, USER, UID, hooks)
        self.assertIsInstance(vault, V.MacKeychain)
        found = (vault.kind, vault.run, vault.lstat, vault.keychain, vault.uid)
        self.assertEqual(found, ("keychain", runner, lstat, KEYCHAIN, UID))

    def test_linux_gives_the_secret_service_with_its_hooks(self):
        for platform in ("linux", "linux2"):
            world, lstat = Secrets(), bus_lstat()
            hooks = {"platform": (platform, "posix"), "libraries": world.loader, "lstat": lstat}
            vault = V.open_vault(item(), HOME, USER, UID, hooks)
            self.assertIsInstance(vault, V.SecretService)
            found = (vault.kind, vault.loader, vault.lstat, vault.uid)
            self.assertEqual(found, ("secret_service", world.loader, lstat, UID))

    def test_windows_gives_credential_manager_with_its_hook(self):
        vault, advapi = windows()
        self.assertIsInstance(vault, V.CredentialManager)
        self.assertEqual((vault.kind, vault.loader()), ("credential_manager", advapi))

    def test_any_other_platform_is_unavailable(self):
        for pair in (("freebsd14", "posix"), ("cygwin", "posix"), ("aix", "posix"), ("os2", "os2")):
            with self.refused("unavailable", "platform"):
                V.open_vault(item(), HOME, USER, UID, {"platform": pair})

    def test_without_hooks_the_host_platform_chooses_and_nothing_runs(self):
        vault = V.open_vault(item(), HOME, USER, UID)
        if V.sys.platform == "darwin":
            self.assertEqual(
                (type(vault), vault.run, vault.lstat), (V.MacKeychain, V._spawn, os.lstat)
            )
        elif V.sys.platform.startswith("linux"):
            self.assertEqual((type(vault), vault.loader), (V.SecretService, V._libraries))
        elif os.name == "nt":
            self.assertIsInstance(vault, V.CredentialManager)


class LinuxTestCase(VaultTestCase):
    def setUp(self):
        super().setUp()
        self.fresh()

    def fresh(self, *items):
        """A new Secret Service with one item by default, and its timer double."""
        self.world = Secrets(*(items or ((ATTRIBUTES, RAW),)))
        self.start(mock.patch.object(V, "threading", types.SimpleNamespace(Timer=self.world.timer)))
        return self.world

    def vault(self, lstat=None, uid=UID, subject=None):
        self.lstat = bus_lstat() if lstat is None else lstat
        hooks = {
            "platform": ("linux", "posix"),
            "libraries": self.world.loader,
            "lstat": self.lstat,
        }
        return V.open_vault(subject or item(), HOME, USER, uid, hooks)

    def assertClosed(self, sessions=1):
        """Each session started its timer right after its cancellable, then cancelled and
        joined it, and released the cancellable, the service and the lists; every function was
        configured before its call."""
        world = self.world
        self.assertEqual((len(world.timers), len(world.cancellables)), (sessions, sessions))
        for timer in world.timers:
            self.assertEqual((timer.interval, timer.daemon), (20, True))
            events = [event if isinstance(event, str) else event[0] for event in timer.events]
            self.assertEqual(events, ["start", "cancel", "join"])
            self.assertEqual(world.calls[timer.events[0][1] - 1][0], "g_cancellable_new")
        for handle in world.cancellables + world.services:
            self.assertIn((handle,), world.named("g_object_unref"))
        freed = [call[0] for call in world.named("g_list_free_full")]
        self.assertEqual((freed, world.unconfigured), ([x for x in world.lists if x], []))


class LinuxBusTests(LinuxTestCase):
    def test_the_bus_paths_and_the_in_process_address(self):
        os.environ.update(DBUS_SESSION_BUS_ADDRESS="unix:path=/tmp/inherited", XDG_RUNTIME_DIR="/x")
        self.assertEqual(self.vault().probe(), ("present", None))
        self.assertEqual(
            (self.lstat.calls, self.world.loads), ([FOLDER, BUS], ["unix:path=" + BUS])
        )
        self.assertEqual(os.environ["DBUS_SESSION_BUS_ADDRESS"], "unix:path=" + BUS)

    def test_bus_refusals_load_nothing_and_keep_the_environment(self):
        unsafe = [{"folder": PermissionError(13, "x")}, {"bus": PermissionError(13, "x")}]
        unsafe += [{"folder": node(DIR, 0o755)}, {"folder": node(DIR, 0o750)}]
        unsafe += [{"folder": node(DIR, 0o700, 0)}, {"folder": node(LNK, 0o700)}]
        unsafe += [
            {"bus": node(REG, 0o600)},
            {"bus": node(SOCK, 0o777, 1001)},
            {"bus": node(LNK, 0o777)},
        ]
        cases = [({"folder": None}, "no_session_bus"), ({"bus": None}, "no_session_bus")]
        for entries, reason in cases + [(entries, "bus_unsafe") for entries in unsafe]:
            os.environ["DBUS_SESSION_BUS_ADDRESS"] = "unix:path=/tmp/inherited"
            vault = self.vault(bus_lstat(**entries))
            self.assertEqual(vault.probe(), ("unavailable", reason), entries)
            with self.refused("unavailable", reason):
                vault.read()
            self.assertEqual((self.world.loads, self.world.calls), ([], []), entries)
            self.assertEqual(os.environ["DBUS_SESSION_BUS_ADDRESS"], "unix:path=/tmp/inherited")

    def test_a_uid_that_is_not_an_int_is_unavailable(self):
        for uid in (None, "1000", True, 1000.0):
            self.assertEqual(self.vault(uid=uid).probe(), ("unavailable", "platform"), uid)
        self.assertEqual(self.world.loads, [])

    def test_missing_libraries_or_symbols(self):
        def failing():
            raise OSError("libsecret-1.so.0: cannot open shared object file")

        hooks = {"platform": ("linux", "posix"), "libraries": failing, "lstat": bus_lstat()}
        expected = ("unavailable", "library_missing")
        self.assertEqual(V.open_vault(item(), HOME, USER, UID, hooks).probe(), expected)
        del self.world.libraries[0].secret_item_set_secret_sync
        self.assertEqual(self.vault().probe(), expected)
        self.assertEqual((self.world.calls, self.world.timers), ([], []))

    def test_the_signature_table(self):
        names = [name for _, name, _, _ in V.SIGNATURES]
        table = {
            name: (index, arguments, result) for index, name, arguments, result in V.SIGNATURES
        }
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(table["secret_item_set_secret_sync"], (0, [P, P, P, E], ctypes.c_int))
        creating = [P, P, P, ctypes.c_char_p, P, ctypes.c_int, P, E]
        self.assertEqual(table["secret_item_create_sync"], (0, creating, P))
        self.assertEqual(table["g_dbus_proxy_get_name_owner"], (3, [P], P))
        libraries = (
            "libsecret-1.so.0",
            "libglib-2.0.so.0",
            "libgobject-2.0.so.0",
            "libgio-2.0.so.0",
        )
        self.assertEqual(V.LIBRARIES, libraries)
        V.configure(self.world.libraries)
        for index, name, arguments, result in V.SIGNATURES:
            function = getattr(self.world.libraries[index], name)
            self.assertEqual((function.argtypes, function.restype), (arguments, result), name)

    def test_every_call_is_configured_first(self):
        vault = self.vault()
        self.assertEqual(
            (vault.probe(), vault.store(OTHER), vault.delete()), (("present", None), "saved", True)
        )
        self.world.add(ATTRIBUTES, RAW)
        self.assertEqual((vault.read(), self.world.unconfigured), (VALUE, []))
        called = {call[0] for call in self.world.calls}
        self.assertLessEqual(called, {name for _, name, _, _ in V.SIGNATURES})


class LinuxSessionTests(LinuxTestCase):
    def test_the_session_flags_owner_and_search(self):
        self.assertEqual(self.vault().probe(), ("present", None))
        world = self.world
        (proxy,) = world.named("g_dbus_proxy_new_for_bus_sync")
        (opening,) = world.named("secret_service_open_sync")
        (search,) = world.named("secret_service_search_sync")
        self.assertEqual(proxy[:6], (2, 7, None) + NAMES)
        self.assertEqual((opening[0], opening[1].value, opening[2]), (153, b":1.42", 2))
        self.assertEqual(
            (search[0], search[1], world.tables[search[2]], search[3]),
            (world.services[0], None, QUERY, 2),
        )
        self.assertEqual(len(world.named("g_free")), 1)
        self.assertEqual(world.named("secret_item_load_secret_sync"), [], "probe never loads")
        self.assertClosed()

    def test_the_cancellable_timer(self):
        self.vault().probe()
        world = self.world
        (timer,), (handle,) = world.timers, world.cancellables
        self.assertEqual((timer.interval, timer.args), (20, (handle,)))
        self.assertIs(timer.function, world.libraries[3].g_cancellable_cancel)
        for call in world.calls:
            if type(call[-1]).__name__ == "CArgObject":
                self.assertEqual(call[-2], handle, call[0])
        timer.function(*timer.args)
        self.assertEqual(world.named("g_cancellable_cancel"), [(handle,)])
        self.assertClosed()

    def test_a_real_timer_is_cancelled_and_joined(self):
        made = []

        class Recording(threading.Timer):
            def __init__(self, *arguments):
                super().__init__(*arguments)
                made.append(self)

        with mock.patch.object(V, "threading", types.SimpleNamespace(Timer=Recording)):
            self.assertEqual(self.vault().probe(), ("present", None))
        (timer,) = made
        found = (timer.interval, timer.is_alive(), timer.daemon, timer.finished.is_set())
        self.assertEqual(found, (20, False, True, True))

    def test_no_proxy_no_owner_no_service(self):
        for flag, frees in (("proxy", 0), ("owner", 0), ("service", 1)):
            setattr(self.fresh(), flag, False)
            self.assertEqual(self.vault().probe(), ("unavailable", "no_secret_service"), flag)
            self.assertEqual(len(self.world.named("g_free")), frees, flag)
            self.assertClosed()
            released = len(self.world.named("g_object_unref"))
            self.assertEqual(released, 1 if flag == "proxy" else 2, "the proxy and the cancellable")

    def test_a_gerror_is_freed_and_never_decoded(self):
        cases = (
            ("g_dbus_proxy_new_for_bus_sync", "probe", ("unavailable", "failed"), 0),
            ("secret_service_open_sync", "read", ("unavailable", "failed"), 1),
            ("secret_service_search_sync", "read", ("unavailable", "failed"), 1),
            ("secret_item_load_secret_sync", "read", ("unavailable", "failed"), 1),
            ("secret_item_delete_sync", "delete", ("failed", "failed"), 1),
        )
        for name, operation, refusal, frees in cases:
            self.fresh().errors.add(name)
            vault = self.vault()
            if operation == "probe":
                self.assertEqual(vault.probe(), refusal)
            else:
                with self.refused(*refusal, value=MESSAGE.decode("ascii")):
                    getattr(vault, operation)()
            freed = [error[0].value for error in self.world.named("g_error_free")]
            self.assertEqual(
                (freed, len(self.world.named("g_free"))), ([self.world.gerror_at], frees)
            )
            self.assertClosed()

    def test_open_failures_close_the_session(self):
        self.world.errors.add("secret_service_open_sync")
        self.vault().probe()
        world = self.world
        self.assertEqual(len(world.named("g_free")), 1, "the owner is freed when the open fails")
        self.assertEqual(
            (world.named("g_list_free_full"), world.named("g_hash_table_unref")), ([], [])
        )
        self.assertClosed()


class LinuxItemTests(LinuxTestCase):
    def test_zero_one_and_two_items(self):
        self.world.items = []
        vault = self.vault()
        self.assertEqual(vault.probe(), ("missing", None))
        with self.refused("missing"):
            vault.read()
        self.world.add(ATTRIBUTES, RAW)
        self.assertEqual(vault.probe(), ("present", None))
        self.world.add(ATTRIBUTES, RAW_OTHER)
        self.assertEqual(vault.probe(), ("ambiguous", None))
        for operation, arguments in (("read", ()), ("delete", ()), ("store", (VALUE,))):
            with self.refused("ambiguous"):
                getattr(vault, operation)(*arguments)
        self.assertEqual(len(self.world.items), 2)

    def test_extra_attributes_are_ignored(self):
        self.world.items = []
        self.world.add(dict(ATTRIBUTES, Title="A title", Uuid="0b6a5f0e", Path="/Root/Entry"), RAW)
        self.assertEqual(self.vault().read(), VALUE)

    def test_the_callers_attributes_are_checked_by_value(self):
        for attributes in (
            {"service": SERVICE, "account": ACCOUNT},
            dict(ATTRIBUTES, account="someone-else"),
            dict(ATTRIBUTES, schema="example.invalid.v2"),
        ):
            world = self.fresh()
            world.search = [world.add(attributes, RAW)]
            vault = self.vault()
            self.assertEqual(vault.probe(), ("unreadable", None), attributes)
            with self.refused("unreadable"):
                vault.read()
            self.assertEqual(
                len(world.named("g_hash_table_unref")), 4, "two item tables, two queries"
            )

    def test_an_item_without_an_attribute_table_is_unreadable(self):
        self.world.attributes = False
        with self.refused("unreadable"):
            self.vault().read()

    def test_a_locked_item(self):
        self.world.items[0]["locked"] = True
        vault = self.vault()
        self.assertEqual(vault.probe(), ("locked", "item"))
        for operation, arguments in (("read", ()), ("delete", ()), ("store", (OTHER,))):
            with self.refused("locked", "item"):
                getattr(vault, operation)(*arguments)
        loads = self.world.named("secret_item_load_secret_sync")
        self.assertEqual((loads, self.world.named("secret_item_set_secret_sync")), ([], []))

    def test_read_rules(self):
        self.assertEqual(self.vault().read(), VALUE)
        self.assertEqual(len(self.world.named("secret_value_unref")), 1)
        for flag, refusal, unrefs in (
            ("loaded", ("unavailable", "failed"), 0),
            ("secret", ("unreadable",), 0),
            ("data", ("unreadable",), 1),
        ):
            setattr(self.fresh(), flag, False)
            with self.refused(*refusal):
                self.vault().read()
            self.assertEqual(len(self.world.named("secret_value_unref")), unrefs, flag)
        for data in (
            ("t1." + ACCENT + "abcd").encode("utf-8"),
            b"t1.SHORT",
            b"t1." + b"a" * 65,
            b"",
            b"t1.abcdefgh\n",
        ):
            self.fresh((ATTRIBUTES, data))
            with self.refused("unreadable"):
                self.vault().read()
            self.assertEqual(len(self.world.named("secret_value_unref")), 1, data)

    def test_the_linux_size_limit_holds_beyond_value_max(self):
        self.world.items[0]["value"] = b"t1." + b"a" * 4094
        vault = self.vault(subject=item(value_pattern="t1[.][a-z]+"))
        vault.item.value_max = 5000
        with self.refused("unreadable"):
            vault.read()
        self.world.items[0]["value"] = b"t1." + b"a" * 4093
        self.assertEqual(len(vault.read()), 4096)


class LinuxWriteTests(LinuxTestCase):
    def test_an_existing_item_gets_set_secret(self):
        self.assertEqual(self.vault().store(OTHER), "saved")
        world = self.world
        (setting,), (new,) = (
            world.named("secret_item_set_secret_sync"),
            world.named("secret_value_new"),
        )
        self.assertEqual(
            (setting[0], world.secrets[setting[1]]), (world.items[0]["handle"], RAW_OTHER)
        )
        self.assertEqual(
            (new[0].raw[: new[1]], new[1], new[2]), (RAW_OTHER, len(OTHER), b"text/plain")
        )
        created = world.named("secret_item_create_sync")
        self.assertEqual((created, world.named("secret_collection_for_alias_sync")), ([], []))
        self.assertEqual(world.items[0]["value"], RAW_OTHER)
        self.assertClosed(3)

    def test_a_new_item_is_created_in_the_default_collection(self):
        self.world.items = []
        self.assertEqual(self.vault().store(VALUE), "saved")
        world = self.world
        (alias,), (created,) = (
            world.named("secret_collection_for_alias_sync"),
            world.named("secret_item_create_sync"),
        )
        self.assertEqual((alias[0], alias[1], alias[2]), (world.services[1], b"default", 0))
        found = (
            created[0],
            created[1],
            world.tables[created[2]],
            created[3],
            world.secrets[created[4]],
            created[5],
        )
        self.assertEqual(found, (world.collections[0], None, QUERY, LABEL.encode("ascii"), RAW, 2))
        released = [call[0] for call in world.named("g_object_unref")]
        self.assertIn(world.items[0]["handle"], released, "the created item is released")
        self.assertIn(world.collections[0], released, "the collection is released")
        self.assertEqual(len(world.items), 1)
        self.assertClosed(3)

    def test_no_default_collection_and_a_locked_one(self):
        self.world.items, self.world.collection = [], False
        with self.refused("unavailable", "no_default_collection"):
            self.vault().store(VALUE)
        world = self.fresh()
        world.items, world.locked_collection = [], True
        with self.refused("locked", "collection"):
            self.vault().store(VALUE)
        self.assertEqual((world.named("secret_item_create_sync"), world.items), ([], []))
        self.assertEqual(len(world.named("secret_value_unref")), 1)
        self.assertIn((world.collections[0],), world.named("g_object_unref"))

    def test_write_gerrors(self):
        for name, existing, refusal in (
            ("secret_item_set_secret_sync", True, ("failed", "failed")),
            ("secret_item_create_sync", False, ("failed", "failed")),
            ("secret_collection_for_alias_sync", False, ("unavailable", "failed")),
        ):
            world = self.fresh()
            world.items = world.items if existing else []
            world.errors.add(name)
            with self.refused(*refusal, value=MESSAGE.decode("ascii")):
                self.vault().store(VALUE)
            self.assertEqual(
                [e[0].value for e in world.named("g_error_free")], [world.gerror_at], name
            )

    def test_store_outcomes_unchanged_and_removed(self):
        self.world.ignore = True
        with self.refused("failed", "unchanged"):
            self.vault().store(OTHER)
        self.assertEqual(
            (self.world.items[0]["value"], self.world.named("secret_item_delete_sync")), (RAW, [])
        )
        self.fresh().damage = True
        with self.refused("failed", "removed"):
            self.vault().store(OTHER)
        self.assertEqual(
            (len(self.world.named("secret_item_delete_sync")), self.world.items), (1, [])
        )

    def test_delete(self):
        vault, handle = self.vault(), self.world.items[0]["handle"]
        self.assertEqual((vault.delete(), vault.delete()), (True, False))
        (deleting,) = self.world.named("secret_item_delete_sync")
        self.assertEqual(deleting[0], handle)
        self.assertClosed(2)

    def test_lists_tables_and_the_service_are_freed(self):
        self.world.add(ATTRIBUTES, RAW_OTHER)
        self.assertEqual(self.vault().probe(), ("ambiguous", None))
        world = self.world
        unref = world.libraries[2].g_object_unref._as_parameter_
        found = [(call[0], call[1].value) for call in world.named("g_list_free_full")]
        self.assertEqual(found, [(world.lists[0], unref)])
        (search,) = world.named("secret_service_search_sync")
        self.assertIn((search[2],), world.named("g_hash_table_unref"))
        self.assertClosed()


class WindowsTests(VaultTestCase):
    def test_dword_and_the_structure_layout(self):
        self.assertEqual((ctypes.sizeof(V.DWORD), ctypes.sizeof(V.FILETIME)), (4, 8))
        offsets, size = (0, 4, 8, 16, 24, 32, 40, 48, 52, 56, 64, 72), 80
        if ctypes.sizeof(ctypes.c_void_p) == 4:
            offsets, size = (0, 4, 8, 12, 16, 24, 28, 32, 36, 40, 44, 48), 52
        found = [getattr(V.CREDENTIALW, name).offset for name, _ in V.CREDENTIALW._fields_]
        self.assertEqual((found, ctypes.sizeof(V.CREDENTIALW)), (list(offsets), size))
        self.assertEqual((V.CRED_TYPE_GENERIC, V.CRED_PERSIST_LOCAL_MACHINE), (1, 2))

    def test_configure_sets_every_type(self):
        api, credential = V.configure_advapi32(Advapi()), ctypes.POINTER(V.CREDENTIALW)
        self.assertEqual(
            (api.CredWriteW.argtypes, api.CredWriteW.restype), ([credential, V.DWORD], ctypes.c_int)
        )
        reading = [ctypes.c_wchar_p, V.DWORD, V.DWORD, ctypes.POINTER(credential)]
        self.assertEqual((api.CredReadW.argtypes, api.CredReadW.restype), (reading, ctypes.c_int))
        self.assertEqual(api.CredDeleteW.argtypes, [ctypes.c_wchar_p, V.DWORD, V.DWORD])
        self.assertEqual((api.CredFree.argtypes, api.CredFree.restype), ([ctypes.c_void_p], None))

    def test_store_writes_a_local_generic_credential_with_an_ascii_blob(self):
        vault, advapi = windows()
        self.assertEqual(vault.store(VALUE), "saved")
        expected = {"Flags": 0, "Type": 1, "TargetName": TARGET, "Comment": LABEL, "Persist": 2}
        expected.update(CredentialBlobSize=len(VALUE), AttributeCount=0, Attributes=None)
        expected.update(TargetAlias=None, UserName=ACCOUNT, blob=RAW, flags=0)
        self.assertEqual((advapi.written, advapi.unconfigured), ([expected], []))

    def test_read_frees_the_credential(self):
        vault, advapi = windows(Advapi(RAW))
        self.assertEqual(vault.read(), VALUE)
        (reading,) = advapi.named("CredReadW")
        self.assertEqual(
            (reading[:3], advapi.freed, len(advapi.given)), ((TARGET, 1, 0), advapi.given, 1)
        )

    def test_read_errors(self):
        cases = {1168: ("missing", None), 1312: ("unavailable", "no_logon_session")}
        cases.update({5: ("unavailable", "failed"), 1: ("unavailable", "failed")})
        for last, refusal in cases.items():
            advapi = Advapi(RAW)
            advapi.fail["CredReadW"] = last
            vault = windows(advapi)[0]
            with self.refused(*refusal):
                vault.read()
            self.assertEqual((vault.probe(), advapi.freed), (refusal, []), last)

    def test_a_bad_blob_is_unreadable_and_still_freed(self):
        cases = [
            (RAW, 0),
            (b"t1." + b"a" * 64, 68),
            (("t1." + ACCENT + "abcd").encode("utf-8"), None),
        ]
        for blob, size in cases + [(b"t1.SHORT", None), (b"t1.abcdefgh\x00", None)]:
            advapi = Advapi(blob)
            advapi.size = size
            with self.refused("unreadable"):
                windows(advapi)[0].read()
            self.assertEqual((advapi.freed, len(advapi.given)), (advapi.given, 1), blob)

    def test_probe_never_loads_the_blob(self):
        advapi = Advapi(("t1." + ACCENT).encode("utf-8"))
        advapi.size = 0
        self.assertEqual(windows(advapi)[0].probe(), ("present", None))
        self.assertEqual(advapi.freed, advapi.given)
        self.assertEqual(windows(Advapi())[0].probe(), ("missing", None))

    def test_write_errors(self):
        cases = {1312: ("unavailable", "no_logon_session"), 5: ("failed", "failed")}
        cases[1168] = ("failed", "failed")
        for last, refusal in cases.items():
            advapi = Advapi()
            advapi.fail["CredWriteW"] = last
            with self.refused(*refusal):
                windows(advapi)[0].store(VALUE)
            self.assertEqual(len(advapi.named("CredReadW")), 1, "no read-back after a failed write")

    def test_delete(self):
        vault, advapi = windows(Advapi(RAW))
        self.assertEqual((vault.delete(), vault.delete()), (True, False))
        self.assertEqual(advapi.named("CredDeleteW"), [(TARGET, 1, 0)] * 2)
        for last, refusal in (
            (1312, ("unavailable", "no_logon_session")),
            (5, ("failed", "failed")),
        ):
            advapi = Advapi(RAW)
            advapi.fail["CredDeleteW"] = last
            with self.refused(*refusal):
                windows(advapi)[0].delete()

    def test_store_outcomes_unchanged_and_removed(self):
        advapi = Advapi(RAW_OTHER)
        advapi.ignore = True
        with self.refused("failed", "unchanged"):
            windows(advapi)[0].store(VALUE)
        self.assertEqual((advapi.blob, advapi.named("CredDeleteW")), (RAW_OTHER, []))
        advapi = Advapi(RAW_OTHER)
        advapi.damage = True
        with self.refused("failed", "removed"):
            windows(advapi)[0].store(VALUE)
        self.assertEqual((advapi.blob, len(advapi.named("CredDeleteW"))), (None, 1))

    def test_a_missing_library_or_function(self):
        advapi = Advapi()
        del advapi.CredFree
        self.assertEqual(windows(advapi)[0].probe(), ("unavailable", "library_missing"))
        with mock.patch.object(V, "_advapi32", side_effect=OSError("advapi32")):
            vault = V.CredentialManager(item())
            self.assertEqual(vault.probe(), ("unavailable", "library_missing"))
            with self.refused("unavailable", "library_missing"):
                vault.store(VALUE)

    @unittest.skipIf(hasattr(ctypes, "WinDLL"), "the host has a real advapi32")
    def test_the_default_loader_refuses_without_windows(self):
        self.assertEqual(V.CredentialManager(item()).probe(), ("unavailable", "library_missing"))


if __name__ == "__main__":
    unittest.main()
