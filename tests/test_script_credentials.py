"""The credential file: fixed per-shop path, private folder and file, strict JSON, never printed."""

from __future__ import annotations

import json
import os
import shutil
import stat
import unittest
from unittest import mock
from urllib.parse import parse_qs

from tests.fakes import (
    CLIENT_CREDENTIAL,
    FAKE_CLIENT_ID,
    FAKE_SAVED_TOKEN,
    FAKE_SECRET,
    FAKE_TOKEN,
    OTHER_SHOP,
    SHOP,
    TOKEN_CREDENTIAL,
    ScriptTestCase,
    identity,
    make_home,
    sent,
    token_reply,
)

MARKER = "UniqueSecretMarker7"
CHECK_KEYS = [
    "ca_certificates",
    "credential",
    "credential_kind",
    "dont_write_bytecode",
    "isolated",
    "no_site",
    "python",
    "ssl_library",
    "tls_minimum",
    "utf8_mode",
]


def foreign_owner(kind):
    """An os.fstat that reports another owner for descriptors of one kind only."""
    real = os.fstat

    def fake(descriptor):
        info = real(descriptor)
        if not kind(info.st_mode):
            return info
        values = list(info[:10])
        values[stat.ST_UID] = os.getuid() + 1
        return os.stat_result(values)

    return fake


class CredentialFileTests(ScriptTestCase):
    def folder(self, home=None):
        return (self.home if home is None else home) / ".config" / "branespace-shopify"

    def whoami(self, home=None, *steps):
        steps = steps or (token_reply(), identity())
        return self.execute(["whoami", "--shop=" + SHOP], *steps, home=home)

    def refused(self, home, code):
        result = self.whoami(home)
        self.assertError(result, code, 3)
        self.assertEqual(result[2].requests, [], "nothing is sent without a usable credential")
        self.assertNotIn(MARKER, result[3])
        return result

    def home_with(self, name, credential=None, raw=None, **modes):
        return make_home(self.temp / name, credential=credential, raw=raw, **modes)

    def test_client_credentials_go_only_into_the_token_form(self):
        code, envelope, opener, _ = self.whoami()
        self.assertEqual((code, sent(opener)), (0, ["token", "Identity"]))
        token, graphql = opener.requests
        self.assertEqual(
            parse_qs(token["data"].decode("ascii"), strict_parsing=True),
            {
                "grant_type": ["client_credentials"],
                "client_id": [FAKE_CLIENT_ID],
                "client_secret": [FAKE_SECRET],
            },
        )
        self.assertNotIn("X-shopify-access-token", token["headers"])
        self.assertEqual(graphql["headers"]["X-shopify-access-token"], FAKE_TOKEN)
        for request in opener.requests:
            for secret in (FAKE_SECRET, FAKE_TOKEN):
                self.assertNotIn(secret, request["url"])
        self.assertNotIn(FAKE_SECRET, json.dumps(graphql["headers"]) + graphql["data"].decode())
        self.assertEqual(envelope["data"]["credential_kind"], "client_credentials")
        self.assertEqual(envelope["data"]["token_lifetime_seconds"], 86399)

    def test_a_saved_access_token_needs_no_token_request(self):
        home = self.home_with("token", credential=TOKEN_CREDENTIAL)
        code, envelope, opener, _ = self.whoami(home, identity())
        self.assertEqual((code, sent(opener)), (0, ["Identity"]))
        self.assertEqual(opener.requests[0]["headers"]["X-shopify-access-token"], FAKE_SAVED_TOKEN)
        self.assertEqual(envelope["data"]["credential_kind"], "access_token")
        self.assertIsNone(envelope["data"]["token_lifetime_seconds"])

    def test_the_path_is_fixed_per_shop(self):
        self.refused(self.temp / "nowhere", "credential_missing")
        self.refused("relative/home", "credential_missing")
        self.refused("", "credential_missing")
        other = self.home_with("other", shop=OTHER_SHOP)
        self.refused(other, "credential_missing")
        alternative = self.temp / "xdg"
        shutil.copytree(str(self.folder()), str(alternative / "branespace-shopify"))
        shutil.rmtree(str(self.folder()))
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(alternative)}):
            self.refused(self.home, "credential_missing")

    def test_a_file_naming_another_shop_sends_nothing(self):
        credential = dict(CLIENT_CREDENTIAL, shop=OTHER_SHOP)
        self.refused(self.home_with("mismatch", credential=credential), "credential_shop_mismatch")
        credential = dict(TOKEN_CREDENTIAL, shop="Acme-Store.myshopify.com")
        self.refused(self.home_with("case", credential=credential), "credential_shop_mismatch")

    def test_symlinked_file_or_folder_is_refused(self):
        home = self.home_with("link-file")
        name = SHOP + ".json"
        os.replace(str(self.folder(home) / name), str(self.folder(home) / "real.json"))
        os.symlink("real.json", str(self.folder(home) / name))
        self.refused(home, "credential_unsafe")
        home = self.home_with("link-folder")
        moved = self.temp / "link-folder" / "elsewhere"
        os.replace(str(self.folder(home)), str(moved))
        os.symlink(str(moved), str(self.folder(home)))
        self.refused(home, "credential_unsafe")

    def test_group_or_world_bits_are_refused(self):
        for mode in (0o640, 0o604, 0o644, 0o660, 0o606, 0o610, 0o601):
            self.refused(self.home_with(f"file-{mode:o}", file_mode=mode), "credential_unsafe")
        for mode in (0o750, 0o705, 0o755, 0o770, 0o701, 0o710):
            self.refused(self.home_with(f"dir-{mode:o}", folder_mode=mode), "credential_unsafe")

    def test_read_only_owner_modes_are_accepted(self):
        home = self.home_with("read-only", file_mode=0o400, folder_mode=0o500)
        self.addCleanup(os.chmod, str(self.folder(home)), 0o700)
        self.assertEqual(self.whoami(home)[0], 0)

    def test_owners_are_checked_on_the_file_and_the_folder(self):
        with mock.patch.object(self.shopify.os, "getuid", return_value=os.getuid() + 1):
            self.refused(self.home, "credential_unsafe")
        for kind in (stat.S_ISREG, stat.S_ISDIR):
            with mock.patch.object(self.shopify.os, "fstat", foreign_owner(kind)):
                self.refused(self.home, "credential_unsafe")
        self.assertEqual(self.whoami()[0], 0)

    def test_non_regular_files_and_folders_are_refused(self):
        home = self.home_with("fifo")
        os.unlink(str(self.folder(home) / (SHOP + ".json")))
        os.mkfifo(str(self.folder(home) / (SHOP + ".json")), 0o600)
        self.refused(home, "credential_unsafe")
        home = self.home_with("dir")
        os.unlink(str(self.folder(home) / (SHOP + ".json")))
        os.mkdir(str(self.folder(home) / (SHOP + ".json")), 0o700)
        self.refused(home, "credential_unsafe")
        home = self.temp / "file-folder"
        (home / ".config").mkdir(parents=True)
        (home / ".config" / "branespace-shopify").write_bytes(b"x")
        self.refused(home, "credential_unsafe")

    def test_size_limits_and_consistency(self):
        padded = json.dumps(CLIENT_CREDENTIAL).encode() + b" " * 16384
        self.refused(self.home_with("big", raw=padded), "credential_invalid")
        fits = json.dumps(CLIENT_CREDENTIAL).encode()
        fits += b" " * (16384 - len(fits))
        self.assertEqual(self.whoami(self.home_with("fits", raw=fits))[0], 0)
        real_read = os.read

        def short_read(descriptor, count):
            return real_read(descriptor, count)[:-1]

        with mock.patch.object(self.shopify.os, "read", short_read):
            self.refused(self.home, "credential_invalid")

    def test_json_is_strict(self):
        shop = f'"shop": "{SHOP}"'
        for name, raw in (
            ("empty", b""),
            ("not-json", b"client_id=x\n"),
            ("array", b"[]"),
            ("duplicate", ("{" + shop + ', "access_token": "a", "access_token": "b"}').encode()),
            ("nan", ("{" + shop + ', "client_id": "a", "client_secret": NaN}').encode()),
            ("bom", b"\xef\xbb\xbf" + json.dumps(TOKEN_CREDENTIAL).encode()),
            ("latin1", ("{" + shop + ', "access_token": "\xe9"}').encode("latin-1")),
        ):
            self.refused(self.home_with(name, raw=raw), "credential_invalid")

    def test_key_sets_are_exact(self):
        for name, credential in (
            ("extra", dict(CLIENT_CREDENTIAL, note=MARKER)),
            ("both", dict(CLIENT_CREDENTIAL, access_token=MARKER)),
            ("no-secret", {"shop": SHOP, "client_id": MARKER}),
            ("no-shop", {"access_token": MARKER}),
            ("token-key", {"shop": SHOP, "token": MARKER}),
        ):
            self.refused(self.home_with(name, credential=credential), "credential_invalid")

    def test_values_are_printable_ascii_without_spaces(self):
        for name, field, value in (
            ("space", "client_secret", MARKER + " x"),
            ("tab", "client_secret", MARKER + "\tx"),
            ("newline", "client_id", MARKER + "\n"),
            ("unicode", "client_secret", MARKER + "\u00e9"),
            ("empty", "client_id", ""),
            ("number", "client_secret", 12345),
            ("null", "client_secret", None),
            ("long-id", "client_id", "a" * 257),
            ("long-secret", "client_secret", "a" * 4097),
            ("shop-number", "shop", 1),
        ):
            credential = dict(CLIENT_CREDENTIAL, **{field: value})
            self.refused(self.home_with(name, credential=credential), "credential_invalid")
        longest = dict(CLIENT_CREDENTIAL, client_id="a" * 256, client_secret="b" * 4096)
        self.assertEqual(self.whoami(self.home_with("longest", credential=longest))[0], 0)
        token = dict(TOKEN_CREDENTIAL, access_token=MARKER + " x")
        self.refused(self.home_with("token-space", credential=token), "credential_invalid")

    def test_check_reports_the_state_without_any_value(self):
        code, envelope, opener, _ = self.execute(["check", "--shop=" + SHOP])
        self.assertEqual((code, opener.requests), (0, []))
        self.assertEqual(sorted(envelope["data"]), CHECK_KEYS)
        self.assertEqual(envelope["data"]["credential"], "ok")
        self.assertFalse(envelope["untrusted"])
        for name, home, state in (
            ("bad", self.home_with("check-bad", raw=b"{" + MARKER.encode()), "invalid"),
            ("shared", self.home_with("check-shared", file_mode=0o644), "unsafe"),
            ("none", self.temp / "check-none", "missing"),
            (
                "mismatch",
                self.home_with("check-other", credential=dict(TOKEN_CREDENTIAL, shop=OTHER_SHOP)),
                "shop_mismatch",
            ),
        ):
            code, envelope, _, text = self.execute(["check", "--shop=" + SHOP], home=home)
            self.assertEqual((code, envelope["data"]["credential"]), (3, state), name)
            self.assertEqual(envelope["error"]["code"], "credential_" + state)
            self.assertEqual(sorted(envelope["data"]), CHECK_KEYS)
            self.assertIsNone(envelope["data"]["credential_kind"])
            self.assertNotIn(MARKER, text)


if __name__ == "__main__":
    unittest.main()
