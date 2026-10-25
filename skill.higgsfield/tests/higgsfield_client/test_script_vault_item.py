"""This plugin's side of the shared credential store (design 5.1 to 5.3): hf_model.VAULT_ITEM
exactly as 5.1 and accepted by os_vault.Item; the stored value (hf1. and URL-safe base64 without
padding, canonical only) and the key format (ID 8 to 256, secret 16 to 1,024 characters, ASCII
33 to 126 without ':', rules key_id and key_secret); the value pattern bounds and the longest
value of 1,713 bytes; hf_rest's mapping of the neutral codes, with the reason passed through
only for store_unavailable, store_locked and store_failed; and, with the real
os_vault.MacKeychain built on a fake runner and a fake lstat, the security -i line of the
longest value fitting with a 465-byte home and refused (unavailable, line_too_long, nothing
spawned) with a 466-byte home.
"""

import base64
import json
import os
import re
import stat
import string
import unittest

from higgsfield_harness import fakes_store as stores, support as S

SERVICE = "ai.branespace.skill.higgsfield"
ITEM = {"service": SERVICE, "account": "api-key", "label": "Branespace Higgsfield API key"}
ITEM["attributes"] = {"service": SERVICE, "account": "api-key", "xdg:schema": SERVICE + ".v1"}
ITEM.update(target=SERVICE + "/api-key", value_max=1713)
ITEM["value_pattern"] = r"hf1\.[A-Za-z0-9_-]{11,342}\.[A-Za-z0-9_-]{22,1366}"
CODES = {"missing": "key_missing", "locked": "store_locked", "ambiguous": "store_ambiguous"}
CODES.update(unreadable="store_unreadable", unavailable="store_unavailable", failed="store_failed")
ALPHABET = string.ascii_uppercase + string.ascii_lowercase + string.digits + "-_"
LONGEST = ("k" * 256, "s" * 1024)
CHILD_ENV = {"HOME": None, "USER": "tester", "LOGNAME": "tester"}
CHILD_ENV.update(PATH="/usr/bin:/bin:/usr/sbin:/sbin", LANG="C", LC_ALL="C", TMPDIR="/tmp")
PRINTABLE = "".join(chr(code) for code in range(33, 127) if chr(code) != ":")


def b64(text):
    return base64.urlsafe_b64encode(text.encode("ascii")).decode("ascii").rstrip("=")


def made(key_id, secret):
    """A stored value built here, bypassing the key format, as a foreign writer could."""
    return "hf1." + b64(key_id) + "." + b64(secret)


def home_of(length):
    """An absolute home path of exactly length bytes, of the characters a keychain path takes."""
    head = "/" + ("h" * 99 + "/") * 4
    return head + "e" * (length - len(head))


class ItemTests(unittest.TestCase):
    """5.1: the item this plugin asks the shared vault for, as plain data."""

    def setUp(self):
        self.model, self.vaults = S.load("rest").MODEL, S.load("rest").OS_VAULT

    def test_the_vault_item_is_exactly_the_design_item(self):
        self.assertEqual(self.model.VAULT_ITEM, ITEM)
        self.assertEqual(
            list(self.model.VAULT_ITEM["attributes"]), ["service", "account", "xdg:schema"]
        )

    def test_os_vault_accepts_the_item(self):
        item = self.vaults.Item(**self.model.VAULT_ITEM)
        found = (item.service, item.account, item.label, item.target, item.value_max)
        self.assertEqual(found, (SERVICE, "api-key", ITEM["label"], ITEM["target"], 1713))
        self.assertEqual(
            (item.attributes, item.pattern.pattern), (ITEM["attributes"], ITEM["value_pattern"])
        )

    def test_the_item_is_plain_data_that_names_no_value(self):
        self.assertEqual(json.loads(json.dumps(self.model.VAULT_ITEM)), ITEM)
        text = json.dumps(self.model.VAULT_ITEM)
        self.assertEqual(S.secret_fragments(text), [])
        self.assertTrue(
            all(isinstance(v, str) for v in self.model.VAULT_ITEM["attributes"].values())
        )

    def test_the_store_names_of_the_dialogs(self):
        names = {"keychain": "the login Keychain", "secret_service": "the Secret Service"}
        names["credential_manager"] = "Windows Credential Manager"
        self.assertEqual(self.model.STORE_NAMES, names)


class KeyFormatTests(unittest.TestCase):
    """5.1: key ID 8 to 256 characters, secret 16 to 1,024, every one ASCII 33 to 126, no ':'."""

    def setUp(self):
        self.model = S.load("rest").MODEL

    def rule(self, key_id, secret):
        try:
            self.model.encode(key_id, secret)
        except self.model.Broken as broken:
            self.assertIsInstance(broken, ValueError)
            return broken.rule
        return None

    def test_the_key_id_is_8_to_256_characters(self):
        for size in (8, 9, 100, 255, 256):
            self.assertIsNone(self.rule("i" * size, S.FAKE_SECRET), size)
        for size in (0, 1, 7, 257, 1000):
            self.assertEqual(self.rule("i" * size, S.FAKE_SECRET), "key_id", size)
        self.assertEqual((self.model.KEY_ID_MIN, self.model.KEY_ID_MAX), (8, 256))

    def test_the_secret_is_16_to_1024_characters(self):
        for size in (16, 17, 512, 1023, 1024):
            self.assertIsNone(self.rule(S.FAKE_KEY_ID, "s" * size), size)
        for size in (0, 1, 8, 15, 1025, 4096):
            self.assertEqual(self.rule(S.FAKE_KEY_ID, "s" * size), "key_secret", size)
        self.assertEqual((self.model.SECRET_MIN, self.model.SECRET_MAX), (16, 1024))

    def test_a_colon_is_refused_in_the_key_id_and_the_secret(self):
        """The header joins them with ':', so neither may hold one."""
        for key_id in ("fake:key:id", ":" + S.FAKE_KEY_ID, S.FAKE_KEY_ID + ":", "12345678:"):
            self.assertEqual(self.rule(key_id, S.FAKE_SECRET), "key_id", key_id)
        for secret in (S.FAKE_SECRET + ":", ":" + S.FAKE_SECRET, "a" * 8 + ":" + "b" * 8):
            self.assertEqual(self.rule(S.FAKE_KEY_ID, secret), "key_secret", secret)

    def test_every_character_is_ascii_33_to_126(self):
        for bad in (" ", "\x7f", "\t", "\n", "\r", "\x00", chr(0xE9), chr(0x1F98A), chr(0xA0)):
            self.assertEqual(
                self.rule(S.FAKE_KEY_ID[:10] + bad, S.FAKE_SECRET), "key_id", ascii(bad)
            )
            self.assertEqual(
                self.rule(S.FAKE_KEY_ID, S.FAKE_SECRET + bad), "key_secret", ascii(bad)
            )
        self.assertIsNone(self.rule(PRINTABLE[:256], PRINTABLE))
        for good in ("!", "~", '"', "\\", "'", "`", "$", "%", "&", "<"):
            self.assertIsNone(self.rule(good * 8, good * 16), good)

    def test_the_key_id_is_checked_before_the_secret(self):
        self.assertEqual(self.rule("short", "also short"), "key_id")
        self.assertEqual(self.rule(None, None), "key_id")

    def test_values_that_are_not_text_are_refused(self):
        for value in (None, b"fake-key-id-bytes", 12345678, ["x"] * 8):
            self.assertEqual(self.rule(value, S.FAKE_SECRET), "key_id", repr(value))
            self.assertEqual(self.rule(S.FAKE_KEY_ID, value), "key_secret", repr(value))


class StoredValueTests(unittest.TestCase):
    """5.1: VALUE = "hf1." + b64url(key ID) + "." + b64url(secret), parsed back canonically."""

    def setUp(self):
        self.model, self.vaults = S.load("rest").MODEL, S.load("rest").OS_VAULT
        self.item = self.vaults.Item(**self.model.VAULT_ITEM)

    def refused(self, value):
        with self.assertRaises(ValueError, msg=repr(value)[:80]):
            self.model.decode(value)

    def test_encode_is_hf1_and_url_safe_base64_without_padding(self):
        value = self.model.encode(S.FAKE_KEY_ID, S.FAKE_SECRET)
        self.assertEqual(value, made(S.FAKE_KEY_ID, S.FAKE_SECRET))
        self.assertNotIn("=", value)
        self.assertTrue(set(value) <= set(ALPHABET + "."), "no space, quote or backslash")
        self.assertEqual(value.count("."), 2)

    def test_encode_and_decode_round_trip(self):
        pairs = [(S.FAKE_KEY_ID, S.FAKE_SECRET), (S.OTHER_KEY_ID, S.OTHER_SECRET), LONGEST]
        pairs += [(PRINTABLE[:256], PRINTABLE), ("i" * 8, "s" * 16), ('"\\"\\"\\"\\', "\\" * 16)]
        pairs += [(PRINTABLE[i : i + 9], PRINTABLE[i : i + 17]) for i in range(0, 70, 7)]
        for key_id, secret in pairs:
            value = self.model.encode(key_id, secret)
            self.assertEqual(self.model.decode(value), (key_id, secret))
            self.assertTrue(self.item.accepts(value), "the shared vault takes every value made")

    def test_the_value_pattern_bounds(self):
        pattern = re.compile(self.model.VAULT_ITEM["value_pattern"])
        for first, second in ((11, 22), (342, 22), (11, 1366), (342, 1366), (100, 100)):
            value = "hf1." + "A" * first + "." + "B" * second
            self.assertTrue(pattern.fullmatch(value), (first, second))
            self.assertEqual(self.item.accepts(value), len(value) <= 1713, (first, second))
        for first, second in ((10, 22), (343, 22), (11, 21), (11, 1367), (0, 0)):
            value = "hf1." + "A" * first + "." + "B" * second
            self.assertIsNone(pattern.fullmatch(value), (first, second))
            self.assertFalse(self.item.accepts(value), (first, second))

    def test_the_longest_value_is_1713_bytes(self):
        value = self.model.encode(*LONGEST)
        self.assertEqual(len(value.encode("ascii")), 1713)
        self.assertEqual((self.model.VALUE_MAX, self.model.VAULT_ITEM["value_max"]), (1713, 1713))
        self.assertEqual([len(part) for part in value.split(".")], [3, 342, 1366])
        self.assertEqual(self.model.decode(value), LONGEST)
        self.assertTrue(self.item.accepts(value))
        self.assertFalse(self.item.accepts(value + "A"), "one byte more is refused")

    def test_the_shortest_value(self):
        value = self.model.encode("i" * 8, "s" * 16)
        self.assertEqual([len(part) for part in value.split(".")], [3, 11, 22])
        self.assertEqual(self.model.decode(value), ("i" * 8, "s" * 16))

    def test_decode_refuses_non_canonical_base64(self):
        key_id = b64(S.FAKE_KEY_ID)
        self.assertNotEqual(len(key_id) % 4, 0, "the last character carries unused bits")
        last = ALPHABET.index(key_id[-1])
        changed = key_id[:-1] + ALPHABET[last ^ 1]
        decoded = base64.urlsafe_b64decode(changed + "=" * (-len(changed) % 4)).decode("ascii")
        self.assertEqual(decoded, S.FAKE_KEY_ID, "the same bytes, another spelling")
        self.refused("hf1." + changed + "." + b64(S.FAKE_SECRET))
        secret = b64(S.FAKE_SECRET)
        last = ALPHABET.index(secret[-1])
        self.refused("hf1." + key_id + "." + secret[:-1] + ALPHABET[last ^ 1])

    def test_decode_refuses_padding_other_alphabets_and_spaces(self):
        good = made(S.FAKE_KEY_ID, S.FAKE_SECRET)
        padded = (
            "hf1."
            + base64.urlsafe_b64encode(S.FAKE_KEY_ID.encode()).decode()
            + "."
            + b64(S.FAKE_SECRET)
        )
        self.assertIn("=", padded)
        self.refused(padded)
        self.refused(good + "==")
        standard = "hf1." + base64.b64encode(b"\xfb\xff" * 12).decode() + "." + b64(S.FAKE_SECRET)
        self.refused(standard)
        for value in (
            good + "\n",
            " " + good,
            good + " ",
            good.replace(".", ". ", 1),
            good + "\x00",
        ):
            self.refused(value)

    def test_decode_refuses_other_prefixes_and_shapes(self):
        key_id, secret = b64(S.FAKE_KEY_ID), b64(S.FAKE_SECRET)
        values = ("hf2." + key_id + "." + secret, "HF1." + key_id + "." + secret)
        values += ("hf1" + key_id + "." + secret, "hf1.." + key_id + "." + secret)
        values += (".hf1." + key_id + "." + secret, "xhf1." + key_id + "." + secret)
        values += ("hf1." + key_id, "hf1." + key_id + "." + secret + "." + secret, "", "hf1.")
        values += ("hf1." + secret + "." + key_id[:10],)
        for value in values:
            self.refused(value)

    def test_decode_applies_the_key_format(self):
        """A value of the right shape whose key breaks the format rule is not one this skill
        wrote: a ':' or a space in the ID or secret, a control or a non-ASCII byte."""
        cases = [("fake:key:id-12345", S.FAKE_SECRET), ("fake key id 12345", S.FAKE_SECRET)]
        cases += [
            (S.FAKE_KEY_ID, "fake:secret:0123456789"),
            (S.FAKE_KEY_ID, "fake secret 0123456789"),
        ]
        cases += [("fake\x7fkey-id", S.FAKE_SECRET), (S.FAKE_KEY_ID, "\t" + S.FAKE_SECRET)]
        for key_id, secret in cases:
            value = made(key_id, secret)
            self.assertTrue(re.fullmatch(ITEM["value_pattern"], value), "the shape alone passes")
            self.refused(value)
        foreign = (
            "hf1."
            + base64.urlsafe_b64encode(b"\xe9" * 9).decode().rstrip("=")
            + "."
            + b64(S.FAKE_SECRET)
        )
        self.refused(foreign)

    def test_decode_refuses_values_that_are_not_text(self):
        for value in (None, made(S.FAKE_KEY_ID, S.FAKE_SECRET).encode("ascii"), 1713, ["hf1."]):
            self.refused(value)


class MappingTests(unittest.TestCase):
    """5.2: hf_rest.VAULT_CODES; the reason passes through only where 4.6 lists one."""

    def setUp(self):
        self.rest = S.load("rest")

    def test_each_neutral_code_has_its_error_code(self):
        self.assertEqual(self.rest.VAULT_CODES, CODES)
        self.assertEqual(set(self.rest.VAULT_CODES), set(self.rest.OS_VAULT.CODES))
        for code in CODES.values():
            self.assertEqual(self.rest.ERRORS[code][0], 3, code)

    def test_the_reason_passes_through_only_for_three_codes(self):
        refused = self.rest.OS_VAULT.Refused
        reasons = {"unavailable": "timeout", "locked": "item", "failed": "removed"}
        for neutral, code in CODES.items():
            for reason in (None, reasons.get(neutral, "failed")):
                failure = self.rest.vault_failure(refused(neutral, reason))
                keep = neutral in reasons and reason is not None
                self.assertEqual(
                    (failure.code, failure.extra), (code, {"reason": reason} if keep else {})
                )

    def test_every_documented_reason_passes_through(self):
        refused, reasons = self.rest.OS_VAULT.Refused, {}
        reasons["unavailable"] = ("platform", "no_login_keychain", "tool_missing", "tool_unsafe")
        reasons["unavailable"] += ("timeout", "failed", "line_too_long", "no_session_bus")
        reasons["unavailable"] += ("bus_unsafe", "library_missing", "no_secret_service")
        reasons["unavailable"] += ("no_default_collection", "no_logon_session")
        reasons.update(
            locked=("keychain", "collection", "item"), failed=("failed", "unchanged", "removed")
        )
        for neutral, found in reasons.items():
            for reason in found:
                failure = self.rest.vault_failure(refused(neutral, reason))
                self.assertEqual(
                    (failure.code, failure.extra), (CODES[neutral], {"reason": reason})
                )


class ReadKeyTests(S.ScriptTestCase):
    """Every network command reads the item once; its refusals map as 5.2 says."""

    def status(self, vault):
        return self.run_script(
            "rest", ["status", "--receipt=0123456789abcdef"], vault=vault, allowed=[]
        )

    def test_a_store_refusal_on_read_maps_to_its_code(self):
        refused = self.vaults.Refused
        cases = [
            (refused("missing"), "key_missing", None),
            (refused("locked", "keychain"), "store_locked", "keychain"),
        ]
        cases += [
            (refused("ambiguous"), "store_ambiguous", None),
            (refused("unreadable"), "store_unreadable", None),
        ]
        cases += [(refused("unavailable", "timeout"), "store_unavailable", "timeout")]
        for error, code, reason in cases:
            result = self.status(stores.FakeVault(refused, self.value, read=error))
            self.assertError(result, code, 3)
            self.assertEqual(result[1]["error"].get("reason"), reason, code)
            self.assertEqual(result[2].requests, [], "nothing sent without a key")

    def test_a_value_this_skill_did_not_write_is_store_unreadable(self):
        values = ["hf1.not-a-value", made("fake:key:id-12345", S.FAKE_SECRET), self.value + "\n"]
        values.append(made(S.FAKE_KEY_ID, "short-secret"))
        for value in values:
            result = self.status(stores.FakeVault(self.vaults.Refused, self.value, read=value))
            self.assertError(result, "store_unreadable", 3)
            self.assertEqual(result[2].requests, [], value[:20])


class SecurityLineTests(unittest.TestCase):
    """5.3 with the real MacKeychain: the one stdin line of security -i is built whole, at most
    4,000 bytes before its single LF, the secret only as hex; nothing else is spawned."""

    def setUp(self):
        self.model, self.vaults = S.load("rest").MODEL, S.load("rest").OS_VAULT
        self.item = self.vaults.Item(**self.model.VAULT_ITEM)
        self.value = self.model.encode(*LONGEST)
        self.uid = os.getuid() if hasattr(os, "getuid") else 501

    def keychain(self, home):
        """The MacKeychain of home, with a recording runner and an lstat that never asks the disk."""
        calls, stored = [], []

        def runner(argv, data, env, timeout):
            calls.append((list(argv), data, dict(env), timeout))
            if argv[1:] == ["-i"]:
                stored.append(data)
                return 0, b""
            if "-w" in argv and stored:
                return 0, (self.value + "\n").encode("ascii")
            return 44, b""

        def no_disk(path):
            raise AssertionError("the real file system was asked about " + str(path))

        table = {"/usr/bin/security": stores.FakeStat(stat.S_IFREG | 0o755, uid=0)}
        table[home + "/Library/Keychains/login.keychain-db"] = stores.FakeStat(
            stat.S_IFREG | 0o600, uid=self.uid
        )
        lstat = stores.fake_lstat(table, real=no_disk)
        return self.vaults.MacKeychain(self.item, home, "tester", self.uid, runner, lstat), calls

    def expected_line(self, home):
        text = "add-generic-password -U -a api-key -s " + SERVICE + " -X "
        text += (
            self.value.encode("ascii").hex() + " " + home + "/Library/Keychains/login.keychain-db\n"
        )
        return text.encode("ascii")

    def test_the_longest_value_fits_with_a_465_byte_home(self):
        home = home_of(465)
        self.assertEqual(len(home), 465)
        vault, calls = self.keychain(home)
        self.assertEqual(vault.store(self.value), "saved")
        writes = [call for call in calls if call[0][1:] == ["-i"]]
        self.assertEqual(len(writes), 1)
        line = writes[0][1]
        self.assertEqual(line, self.expected_line(home))
        self.assertEqual((len(line) - 1, line.count(b"\n"), line[-1:]), (4000, 1, b"\n"))
        self.assertNotIn(b"\r", line)
        self.assertNotIn(b"\x00", line)

    def test_a_466_byte_home_is_line_too_long_and_nothing_is_spawned(self):
        home = home_of(466)
        vault, calls = self.keychain(home)
        with self.assertRaises(self.vaults.Refused) as caught:
            vault.store(self.value)
        self.assertEqual(
            (caught.exception.code, caught.exception.reason), ("unavailable", "line_too_long")
        )
        self.assertEqual(calls, [], "nothing spawned, not even the read of the previous value")
        self.assertEqual(len(self.expected_line(home)) - 1, 4001)

    def test_the_line_bound_is_4000_bytes_before_the_lf(self):
        self.assertEqual(self.vaults.SECURITY_LINE_MAX, 4000)
        for length, fits in ((2, True), (400, True), (465, True), (466, False), (600, False)):
            home = home_of(length) if length > 401 else "/" + "e" * (length - 1)
            vault, _ = self.keychain(home)
            if fits:
                self.assertEqual(vault.line(self.value), self.expected_line(home), length)
            else:
                with self.assertRaises(self.vaults.Refused):
                    vault.line(self.value)

    def test_the_secret_travels_only_in_the_stdin_line(self):
        home = home_of(465)
        vault, calls = self.keychain(home)
        vault.store(self.value)
        hexed = self.value.encode("ascii").hex()
        for argv, data, env, timeout in calls:
            self.assertNotIn(hexed, " ".join(argv))
            self.assertFalse(any(self.value in part or hexed in part for part in argv))
            self.assertFalse(any(self.value in v or hexed in v for v in env.values()))
            self.assertEqual((env, timeout), (dict(CHILD_ENV, HOME=home), 20))
            wanted = self.expected_line(home) if argv[1:] == ["-i"] else None
            self.assertEqual(data, wanted, "stdin carries only the write line")
        verbs = [call[0][1] for call in calls]
        self.assertEqual(verbs, ["find-generic-password", "-i", "find-generic-password"])
        self.assertTrue(
            all(
                argv[-1] == home + "/Library/Keychains/login.keychain-db"
                for argv, *_ in calls
                if argv[1] != "-i"
            )
        )


if __name__ == "__main__":
    unittest.main()
