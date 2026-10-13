"""The credential and policy files: fixed paths, private folder and files, strict JSON, never printed;
the terminal-only setup listing without a policy."""

from __future__ import annotations

import json
import os
import shutil
import stat
import unittest
from unittest import mock

from tests.fakes import (
    FAKE_PAT,
    OAUTH_CREDENTIAL,
    OTHER_WORKSPACE,
    POLICY,
    PROJECT,
    WORKSPACE,
    ScriptTestCase,
    page,
    project_node,
    sent,
    single,
    token_info,
    user_node,
    workspace_node,
)

MARKER = "UniqueSecretMarker7"
CHECK_KEYS = ["ca_certificates", "credential", "credential_kind", "dont_write_bytecode"]
CHECK_KEYS += ["isolated", "no_site", "policy", "policy_counts", "project_scope", "python"]
CHECK_KEYS += ["ssl_library", "tls_minimum", "utf8_mode"]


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


class Files(ScriptTestCase):
    def folder(self, home=None):
        return (self.home if home is None else home) / ".config" / "branespace-asana"

    def whoami(self, home=None, *steps):
        steps = steps or (single(user_node()), token_info())
        return self.execute(["whoami"], *steps, home=home)

    def refused(self, home, code):
        result = self.whoami(home)
        self.assertError(result, code, 3)
        self.assertEqual(result[2].requests, [], "nothing is sent without usable files")
        self.assertNotIn(MARKER, result[3])
        return result


class CredentialFileTests(Files):
    def test_a_pat_goes_only_into_the_bearer_header_and_the_token_check(self):
        code, envelope, opener, _ = self.whoami()
        self.assertEqual((code, sent(opener)), (0, ["GET /api/1.0/users/me", "POST /-/token_info"]))
        get, check = opener.requests
        self.assertEqual(get["headers"]["Authorization"], "Bearer " + FAKE_PAT)
        self.assertEqual(check["data"], ("token=" + FAKE_PAT).encode("ascii"))
        self.assertNotIn("Authorization", check["headers"])
        for request in opener.requests:
            self.assertNotIn(FAKE_PAT, request["url"])
        self.assertEqual(envelope["data"]["credential_kind"], "personal_access_token")

    def test_the_path_is_fixed(self):
        self.refused(self.temp / "nowhere", "credential_missing")
        self.refused("relative/home", "credential_missing")
        self.refused("", "credential_missing")
        self.refused(self.home_with("no-token", without=("token",)), "credential_missing")
        alternative = self.temp / "xdg"
        shutil.copytree(str(self.folder()), str(alternative / "branespace-asana"))
        shutil.rmtree(str(self.folder()))
        with mock.patch.dict(os.environ, {"XDG_CONFIG_HOME": str(alternative)}):
            self.refused(self.home, "credential_missing")

    def test_symlinked_file_or_folder_is_refused(self):
        home = self.home_with("link-file")
        os.replace(str(self.folder(home) / "token.json"), str(self.folder(home) / "real.json"))
        os.symlink("real.json", str(self.folder(home) / "token.json"))
        self.refused(home, "credential_unsafe")
        home = self.home_with("link-folder")
        moved = self.temp / "link-folder" / "elsewhere"
        os.replace(str(self.folder(home)), str(moved))
        os.symlink(str(moved), str(self.folder(home)))
        self.refused(home, "credential_unsafe")

    def test_group_or_world_bits_are_refused(self):
        for mode in (0o640, 0o604, 0o644, 0o660, 0o606, 0o610, 0o601):
            self.refused(self.home_with(f"file-{mode:o}", token_mode=mode), "credential_unsafe")
        for mode in (0o750, 0o705, 0o755, 0o770, 0o701, 0o710):
            self.refused(self.home_with(f"dir-{mode:o}", folder_mode=mode), "credential_unsafe")

    def test_read_only_owner_modes_are_accepted(self):
        home = self.home_with("read-only", token_mode=0o400, policy_mode=0o400, folder_mode=0o500)
        self.addCleanup(os.chmod, str(self.folder(home)), 0o700)
        self.assertEqual(self.whoami(home)[0], 0)

    def test_owners_are_checked_on_the_file_and_the_folder(self):
        with mock.patch.object(self.asana.os, "getuid", return_value=os.getuid() + 1):
            self.refused(self.home, "credential_unsafe")
        for kind in (stat.S_ISREG, stat.S_ISDIR):
            with mock.patch.object(self.asana.os, "fstat", foreign_owner(kind)):
                self.refused(self.home, "credential_unsafe")
        self.assertEqual(self.whoami()[0], 0)

    def test_non_regular_files_and_folders_are_refused(self):
        home = self.home_with("fifo")
        os.unlink(str(self.folder(home) / "token.json"))
        os.mkfifo(str(self.folder(home) / "token.json"), 0o600)
        self.refused(home, "credential_unsafe")
        home = self.home_with("dir")
        os.unlink(str(self.folder(home) / "token.json"))
        os.mkdir(str(self.folder(home) / "token.json"), 0o700)
        self.refused(home, "credential_unsafe")
        home = self.temp / "file-folder"
        (home / ".config").mkdir(parents=True)
        (home / ".config" / "branespace-asana").write_bytes(b"x")
        self.refused(home, "credential_unsafe")

    def test_size_limits_and_consistency(self):
        padded = json.dumps({"access_token": FAKE_PAT}).encode() + b" " * 32768
        self.refused(self.home_with("big", raw_token=padded), "credential_invalid")
        fits = json.dumps({"access_token": FAKE_PAT}).encode()
        fits += b" " * (32768 - len(fits))
        self.assertEqual(self.whoami(self.home_with("fits", raw_token=fits))[0], 0)
        real_read = os.read

        def short_read(descriptor, count):
            return real_read(descriptor, count)[:-1]

        with mock.patch.object(self.asana.os, "read", short_read):
            self.refused(self.home, "credential_invalid")

    def test_json_is_strict(self):
        for name, raw in (
            ("empty", b""),
            ("not-json", b"access_token=x\n"),
            ("array", b"[]"),
            ("string", b'"' + MARKER.encode() + b'"'),
            (
                "duplicate",
                b'{"access_' + b'token": "a' + MARKER.encode() + b'", "access_token": "b"}',
            ),
            ("nan", b'{"access_token": NaN}'),
            ("bom", b"\xef\xbb\xbf" + json.dumps({"access_token": MARKER}).encode()),
            ("latin1", ('{"access_' + 'token": "\xe9' + MARKER + '"}').encode("latin-1")),
        ):
            self.refused(self.home_with(name, raw_token=raw), "credential_invalid")

    def test_key_sets_are_exact(self):
        for name, credential in (
            ("extra", {"access_token": MARKER, "note": "x"}),
            ("both", dict(OAUTH_CREDENTIAL, access_token=MARKER)),
            ("no-refresh", {"client_id": MARKER, "client_secret": MARKER}),
            ("no-secret", {"client_id": MARKER, "refresh_token": MARKER}),
            ("token-key", {"token": MARKER}),
            ("environment-name", {"ASANA_ACCESS_TOKEN": MARKER}),
        ):
            self.refused(self.home_with(name, credential=credential), "credential_invalid")

    def test_token_values_follow_the_kick_start_rule(self):
        for name, value in (
            ("space", MARKER + " x"),
            ("tab", MARKER + "\tx"),
            ("newline", MARKER + "\n"),
            ("unicode", MARKER + "\u00e9"),
            ("empty", ""),
            ("number", 12345),
            ("null", None),
            ("long", "a" * 16385),
            ("replace", "REPLACE_WITH_" + MARKER),
            ("your", "YOUR_TOKEN_" + MARKER),
            ("bearer", "Bearer " + MARKER),
            ("bearer-glued", "Bearer" + MARKER),
            ("bearer-lower", "bearer:" + MARKER),
        ):
            home = self.home_with(name, credential={"access_token": value})
            self.refused(home, "credential_invalid")
        longest = self.home_with("longest", credential={"access_token": "a" * 16384})
        self.assertEqual(self.whoami(longest)[0], 0)
        for field, value in (
            ("client_id", "a" * 257),
            ("client_secret", "x y"),
            ("refresh_token", ""),
        ):
            home = self.home_with(
                "oauth-" + field, credential=dict(OAUTH_CREDENTIAL, **{field: value})
            )
            self.refused(home, "credential_invalid")


class PolicyFileTests(Files):
    def test_policy_files_get_the_same_descriptor_checks(self):
        self.refused(self.home_with("p-world", policy_mode=0o644), "policy_unsafe")
        self.refused(self.home_with("p-group", policy_mode=0o640), "policy_unsafe")
        home = self.home_with("p-link")
        os.replace(str(self.folder(home) / "policy.json"), str(self.folder(home) / "other.json"))
        os.symlink("other.json", str(self.folder(home) / "policy.json"))
        self.refused(home, "policy_unsafe")
        with mock.patch.object(self.asana.os, "fstat", foreign_owner(stat.S_ISREG)):
            result = self.execute(["check"])
        self.assertEqual(result[1]["error"]["code"], "credential_unsafe")
        self.assertEqual(result[1]["data"]["policy"], "unsafe")
        padded = json.dumps(POLICY).encode() + b" " * 8192
        self.refused(self.home_with("p-big", raw_policy=padded), "policy_invalid")

    def test_policy_values_are_strict(self):
        many = [str(1100000000000100 + number) for number in range(51)]
        for name, policy in (
            ("no-workspaces", {"workspace_ids": [], "project_ids": []}),
            ("missing-projects", {"workspace_ids": [WORKSPACE]}),
            ("missing-workspaces", {"project_ids": [PROJECT]}),
            ("too-many", {"workspace_ids": many, "project_ids": []}),
            ("too-many-projects", {"workspace_ids": [WORKSPACE], "project_ids": many}),
            ("duplicate", {"workspace_ids": [WORKSPACE, WORKSPACE], "project_ids": []}),
            ("number", {"workspace_ids": [1100000000000001], "project_ids": []}),
            ("slash", {"workspace_ids": ["1/2"], "project_ids": []}),
            ("string", {"workspace_ids": WORKSPACE, "project_ids": []}),
            ("page-size", dict(POLICY, page_size=100)),
            ("max-records", dict(POLICY, max_records=500)),
            ("token", dict(POLICY, access_token=MARKER)),
        ):
            self.refused(self.home_with(name, policy=policy), "policy_invalid")
        self.refused(
            self.home_with("p-dup", raw_policy=b'{"workspace_ids": [], "workspace_ids": []}'),
            "policy_invalid",
        )
        self.refused(self.home_with("p-missing", without=("policy",)), "policy_missing")
        fifty = {"workspace_ids": many[:50], "project_ids": many[:50]}
        self.assertEqual(self.whoami(self.home_with("fifty", policy=fifty))[0], 0)

    def test_project_scope_is_all_only_for_an_empty_project_list(self):
        envelope = self.execute(["check"])[1]
        self.assertEqual(envelope["data"]["project_scope"], "listed")
        self.assertEqual(envelope["data"]["policy_counts"], {"workspaces": 1, "projects": 1})
        everything = self.home_with("all", policy={"workspace_ids": [WORKSPACE], "project_ids": []})
        envelope = self.execute(["check"], home=everything)[1]
        self.assertEqual(envelope["data"]["project_scope"], "all")


class SetupListingTests(Files):
    """Without a policy, workspaces and projects list everything only in the user's terminal."""

    def setUp(self):
        super().setUp()
        self.bare = self.home_with("bare", without=("policy",))

    def test_without_a_terminal_the_listing_refuses_before_any_request(self):
        for argv in (["workspaces"], ["projects", "--workspace=" + WORKSPACE]):
            result = self.execute(argv, home=self.bare)
            self.assertError(result, "policy_missing", 3)
            self.assertEqual(result[2].requests, [])
        for answer in ((True, False), (False, True)):
            terminal = lambda answer=answer: answer[0] and answer[1]  # noqa: E731
            result = self.execute(["workspaces"], home=self.bare, terminal=terminal)
            self.assertError(result, "policy_missing", 3)

    def test_in_a_terminal_everything_is_listed_and_marked_not_allowed(self):
        rows = [workspace_node(), workspace_node(OTHER_WORKSPACE)]
        code, envelope, _, _ = self.execute(
            ["workspaces"], page(rows), home=self.bare, terminal=lambda: True
        )
        self.assertEqual(code, 0)
        self.assertEqual([row["allowed"] for row in envelope["data"]["rows"]], [False, False])
        self.assertEqual(envelope["data"]["withheld"], 0)
        projects = [project_node(), project_node("1200000000000077")]
        code, envelope, _, _ = self.execute(
            ["projects", "--workspace=" + OTHER_WORKSPACE],
            page([dict(row, workspace={"gid": OTHER_WORKSPACE}) for row in projects]),
            home=self.bare,
            terminal=lambda: True,
        )
        self.assertEqual((code, len(envelope["data"]["rows"])), (0, 2))
        self.assertEqual({row["allowed"] for row in envelope["data"]["rows"]}, {False})

    def test_every_other_command_refuses_without_a_policy_even_in_a_terminal(self):
        for argv in (["whoami"], ["project", "--project=" + PROJECT], ["task", "--task=1"]):
            result = self.execute(argv, home=self.bare, terminal=lambda: True)
            self.assertError(result, "policy_missing", 3)
            self.assertEqual(result[2].requests, [])

    def test_a_present_but_invalid_policy_blocks_even_the_setup_listing(self):
        broken = self.home_with("broken", raw_policy=b"{")
        result = self.execute(["workspaces"], home=broken, terminal=lambda: True)
        self.assertError(result, "policy_invalid", 3)


class CheckTests(Files):
    def test_check_reports_both_files_without_any_value(self):
        code, envelope, opener, _ = self.execute(["check"])
        self.assertEqual((code, opener.requests), (0, []))
        self.assertEqual(sorted(envelope["data"]), CHECK_KEYS)
        self.assertEqual((envelope["data"]["credential"], envelope["data"]["policy"]), ("ok", "ok"))
        self.assertFalse(envelope["untrusted"])
        oauth = self.home_with("check-oauth", credential=OAUTH_CREDENTIAL)
        self.assertEqual(self.execute(["check"], home=oauth)[1]["data"]["credential_kind"], "oauth")
        for name, home, credential, policy, code_name in (
            (
                "bad",
                self.home_with("c-bad", raw_token=b"{" + MARKER.encode()),
                "invalid",
                "ok",
                "credential_invalid",
            ),
            (
                "shared",
                self.home_with("c-shared", token_mode=0o644),
                "unsafe",
                "ok",
                "credential_unsafe",
            ),
            ("none", self.temp / "c-none", "missing", "missing", "credential_missing"),
            (
                "policy",
                self.home_with("c-policy", without=("policy",)),
                "ok",
                "missing",
                "policy_missing",
            ),
            (
                "both",
                self.home_with("c-both", token_mode=0o644, raw_policy=b"[]"),
                "unsafe",
                "invalid",
                "credential_unsafe",
            ),
        ):
            code, envelope, _, text = self.execute(["check"], home=home)
            self.assertEqual(code, 3, name)
            self.assertEqual(
                (envelope["data"]["credential"], envelope["data"]["policy"]), (credential, policy)
            )
            self.assertEqual(envelope["error"]["code"], code_name)
            self.assertEqual(sorted(envelope["data"]), CHECK_KEYS)
            self.assertNotIn(MARKER, text)
            self.assertNotIn(WORKSPACE, text, "check never prints a policy GID")


if __name__ == "__main__":
    unittest.main()
