"""The credential file checks: owner-only mode, regular file, private folder, strict shape."""

from __future__ import annotations

import os
import unittest
from unittest import mock
from urllib.parse import parse_qsl

from tests.script_support import (
    EU_API,
    FAKE_ID,
    FAKE_SECRET,
    ROOT,
    SECRET_KEY,
    TOKEN_KEY,
    FakeOpener,
    ScriptTestCase,
    token_step,
)


def shaped(**inner):
    data = {"client_id": FAKE_ID, SECRET_KEY: FAKE_SECRET}
    data.update(inner)
    return {"client_credentials": {k: v for k, v in data.items() if v is not None}}


class CredentialTests(ScriptTestCase):
    def check(self, path, opener=None):
        return self.run_script(["check", "--credentials=" + path, "--region=us"], opener)

    def refused(self, path, error):
        opener = FakeOpener()
        code, lines = self.check(path, opener)
        self.assertEqual((code, lines[-1]["error"]), (3, error), path)
        self.assertEqual(opener.requests, [])
        self.assertNotIn(path, self.stdout_text)
        self.assertNotIn(os.path.basename(path), self.stdout_text)
        return lines[-1]

    def test_owner_only_modes_are_accepted(self):
        for mode in (0o600, 0o400):
            opener = FakeOpener(token_step())
            code, lines = self.check(self.make_credential(mode), opener)
            self.assertEqual(code, 0, oct(mode))
            self.assertEqual(lines[-1]["token_type"], "bearer")
            self.assertEqual(len(lines[-1]["credential_key"]), 12)
            opener.assert_done(self)

    def test_setup_describes_the_real_success_line(self):
        code, _ = self.check(self.make_credential(), FakeOpener(token_step()))
        self.assertEqual(code, 0)
        last = self.stdout_text.splitlines()[-1]
        setup = " ".join((ROOT / "skills" / "adobe-pdf" / "setup.md").read_text().split())
        self.assertIn('The last line contains `"ok": true` and `"exit": 0`', setup)
        for fragment in ('"ok": true', '"exit": 0'):
            self.assertIn(fragment, last)

    def test_group_other_or_execute_bits_are_refused(self):
        for mode in (0o640, 0o644, 0o700, 0o604, 0o610, 0o601, 0o660, 0o4600):
            self.refused(self.make_credential(mode), "credential_file_mode")

    def test_symlink_is_refused(self):
        target = self.make_credential()
        link = os.path.join(self.base, "credentials", "link.json")
        os.symlink(target, link)
        self.refused(link, "credential_not_regular")

    def test_folder_writable_by_others_is_refused(self):
        path = self.make_credential()
        for mode in (0o770, 0o707, 0o777):
            os.chmod(os.path.dirname(path), mode)
            self.refused(path, "credential_folder")
        os.chmod(os.path.dirname(path), 0o700)

    def test_oversized_file_is_refused(self):
        data = shaped()
        data["padding"] = "x" * 70000
        self.refused(self.make_credential(data=data), "credential_size")

    def test_missing_file_is_refused(self):
        self.refused(os.path.join(self.base, "credentials-missing.json"), "credential_missing")

    def test_size_change_after_open_is_refused(self):
        path = self.make_credential()
        real_fstat = os.fstat
        state = {"grown": False}

        def growing_fstat(fd):
            if not state["grown"]:
                state["grown"] = True
                with open(path, "ab") as stream:
                    stream.write(b" " * 10)
            return real_fstat(fd)

        with mock.patch.object(self.mod.os, "fstat", growing_fstat):
            self.refused(path, "credential_changed")

    def test_inode_swap_between_lstat_and_open_is_refused(self):
        path = self.make_credential()
        other = self.make_credential(name="other.json")
        real_read = self.mod._read_file

        def swapping_read(name, limit):
            os.replace(other, name)
            return real_read(name, limit)

        with mock.patch.object(self.mod, "_read_file", swapping_read):
            self.refused(path, "credential_changed")

    def test_jwt_keys_are_refused_anywhere(self):
        for where in ("top", "inner"):
            for key in ("private_key", "private_key_file", "jwt_credentials"):
                data = shaped()
                (data if where == "top" else data["client_credentials"])[key] = "fake"
                self.refused(self.make_credential(data=data), "credential_jwt")

    def test_shape_is_strict(self):
        for data in (
            {"other": {}},
            {"client_credentials": "fake"},
            shaped(client_id="short"),
            shaped(client_id="has space-0001"),
            shaped(client_id=None),
            shaped(**{SECRET_KEY: "seven77"}),
            shaped(**{SECRET_KEY: "has space in it"}),
            shaped(**{SECRET_KEY: "x" * 4097}),
            shaped(**{SECRET_KEY: 12345678}),
            b"{not json",
            b'{"client_credentials": {}, "client_credentials": {}}',
            b'{"client_credentials": NaN}',
            b"[]",
        ):
            self.refused(self.make_credential(data=data), "credential_shape")

    def test_a_file_in_a_conversation_folder_is_refused(self):
        folder = os.path.join(self.base, "agent-session-workspaces", "turn-1", "inputs")
        os.makedirs(folder, mode=0o700)
        for part in ("agent-session-workspaces", "agent-session-workspaces/turn-1"):
            os.chmod(os.path.join(self.base, part), 0o700)
        path = os.path.join(folder, "01-pdfservices-api-credentials.json")
        os.link(self.make_credential(), path)
        result = self.refused(path, "credential_in_conversation")
        self.assertIn("rotate it in the Adobe Developer Console", result["message"])

    def test_the_credential_file_is_never_the_input(self):
        argv = self.submit_argv()
        credential = argv[1].split("=", 1)[1]
        alias = os.path.join(self.base, "documents", "alias.pdf")
        os.link(credential, alias)
        argv[3] = "--input=" + alias
        opener = FakeOpener()
        code, lines = self.run_script(argv, opener)
        self.assertEqual((code, lines[-1]["error"]), (3, "input_is_credential"))
        self.assertEqual(opener.requests, [])
        self.assertEqual(self.receipt_files(), [])

    def test_token_request_carries_only_the_client_id_and_secret(self):
        opener = FakeOpener(token_step(EU_API))
        code, lines = self.run_script(
            ["check", "--credentials=" + self.make_credential(), "--region=eu"], opener
        )
        self.assertEqual(code, 0)
        fields = parse_qsl(opener.requests[0]["body"].decode())
        self.assertEqual(fields, [("client_id", FAKE_ID), (SECRET_KEY, FAKE_SECRET)])
        self.assertNotIn("organization", opener.requests[0]["body"].decode())
        self.assertNotIn("grant_type", opener.requests[0]["body"].decode())
        self.assertNotIn(FAKE_ID, self.stdout_text)
        self.assertFalse(os.path.exists(self.state_root()), "check writes no state")

    def test_invalid_token_replies_are_refused(self):
        valid = {
            TOKEN_KEY: "fake-token-placeholder-0001",
            "token_type": "Bearer",
            "expires_in": 86399,
        }
        bad = (
            dict(valid, token_type="mac"),
            dict(valid, expires_in=0),
            dict(valid, expires_in="-5"),
            dict(valid, expires_in=True),
            dict(valid, expires_in="soon"),
            dict(valid, **{TOKEN_KEY: "has space"}),
            dict(valid, **{TOKEN_KEY: ""}),
            {"token_type": "bearer", "expires_in": 5},
        )
        for body in bad:
            opener = FakeOpener(token_step(body=body))
            code, lines = self.check(self.make_credential(), opener)
            self.assertEqual((code, lines[-1]["error"]), (6, "bad_response"), body)
        code, lines = self.check(self.make_credential(), FakeOpener(token_step(body=valid)))
        self.assertEqual((code, lines[-1]["expires_in_seconds"]), (0, 86399))

    def test_token_refusals_and_failures(self):
        for status, expected in (
            (401, (4, "unauthorized")),
            (400, (4, "bad_request")),
            (403, (4, "refused")),
            (500, (6, "server_error")),
        ):
            code, lines = self.check(
                self.make_credential(),
                FakeOpener(token_step(status=status, body={"error": "invalid_client"})),
            )
            self.assertEqual((code, lines[-1]["error"]), expected, status)


if __name__ == "__main__":
    unittest.main()
