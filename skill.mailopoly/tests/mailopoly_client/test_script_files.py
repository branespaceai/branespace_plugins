"""File checks of the sign-in files, the marker, local.key and the state folder; check's report;
the notes of uncertain reads."""

from __future__ import annotations

import contextlib
import functools
import hashlib
import json
import os
import shutil
import stat
import sys
from unittest import mock

from mailopoly_harness import fakes_data as fake, fakes_net as net
from mailopoly_harness.support import DraftTestCase, ScriptTestCase, write_json

SCHEMA, STARTED, NOW = "branespace.skill.mailopoly.", fake.utc(fake.WALL - 60), "20260921T141320Z"
READ_ARGV = ["read", "--tool=search_emails", '--args={"query":"invoice"}']
REVIEW_ARGV = ["review", "--tool=save_draft", '--args={"body":"Hello"}']
DRAFT_ARGV = ["draft", "--tool=save_draft", "--expect=d-" + "0" * 32, "--confirm=ABCDEFGHJK"]
DRAFT_ARGV += ['--args={"body":"Hello"}']
KEY_LINE = "\\A[0-9a-f]{64}\\n\\Z"
REPORT = ["activated", "blocked", "ca_certificates", "credential", "dont_write_bytecode"]
REPORT += ["isolated", "local_key", "marker_reason", "no_site", "python", "registration"]
REPORT += ["scope_source", "scopes", "send_unticked", "ssl_library", "state_folder", "tls_minimum"]
REPORT += ["token_cached", "uncertain_reads", "unresolved_drafts", "utf8_mode"]


def sha(text):
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def marker(old=None, reason="refresh", **fields):
    value = {"schema": SCHEMA + "pending.v1", "started": STARTED, "reason": reason}
    return dict(value, old=old or sha(fake.FAKE_REFRESH), **fields)


def steps(*middle):
    """A fresh catalog session, the given replies, then the DELETE."""
    return net.session_steps() + list(middle) + [net.deleted()]


def patched_stat(path, change, first=0):
    """os.fstat as the scripts see it for the file at path, changed after `first` looks."""
    inode, real, looks = os.stat(str(path)).st_ino, os.fstat, []

    def fstat(descriptor):
        info = real(descriptor)
        looks.extend([True] if info.st_ino == inode else [])
        if info.st_ino != inode or len(looks) <= first:
            return info
        values = list(info[:10])
        values[change[0]] += change[1]
        return os.stat_result(values)

    return mock.patch.object(os, "fstat", fstat)


# Another owner (st_uid), and a size that grows between the look before and after the read.
other_owner = functools.partial(patched_stat, change=(4, 1))
growing = functools.partial(patched_stat, change=(6, 5), first=1)


def appended(path):
    """os.read hands out one byte more than the file held when it was opened."""
    inode, real = os.stat(str(path)).st_ino, os.read

    def read(descriptor, size):
        chunk = real(descriptor, size)
        return chunk + b" " if chunk and os.fstat(descriptor).st_ino == inode else chunk

    return mock.patch.object(os, "read", read)


class FileTestCase(ScriptTestCase):
    def refused(self, code, argv=("tools",), exit_code=3, **hooks):
        """The command stops with code before any request."""
        hooks.setdefault("allowed", self.allow("token"))
        result = self.run_read(list(argv), **hooks)
        self.assertError(result, code, exit_code)
        self.assertEqual(result[2].requests, [], "nothing is sent")
        return result

    def works(self, allowed=None):
        result = self.run_read(["tools"], *steps(), allowed=allowed or self.allow("token"))
        self.assertEqual(result[0], 0, result[3])

    def report(self, code=None, **expected):
        """check's data: every key, no request, nothing written; exit 3 with data when not ok."""
        result = self.run_read(["check"], allowed=())
        data, failure = result[1]["data"], result[1].get("error", {}).get("code")
        self.assertEqual((sorted(data), result[2].requests, failure), (REPORT, [], code))
        self.assertEqual((result[0], result[1]["untrusted"]), (3 if code else 0, False))
        self.assertEqual({key: data[key] for key in expected}, expected)
        return data


class SignInFileTests(FileTestCase):
    """4.1 and 4.8: the folder and file checks, the key sets and the value rules."""

    def test_missing_files_and_a_folder_that_is_not_private_or_real(self):
        os.unlink(str(self.folder / "token.json"))
        self.refused("credential_missing")
        self.write_file("token.json", fake.token_record())
        os.unlink(str(self.folder / "client.json"))
        self.refused("registration_missing")
        for home in (str(self.temp / "nowhere"), "relative/home"):
            self.refused("credential_missing", home=home)
        self.write_file("client.json", fake.client_record())
        for mode in (0o750, 0o755, 0o701, 0o711, 0o500, 0o1700):
            os.chmod(str(self.folder), mode)
            self.refused("credential_unsafe")
        os.chmod(str(self.folder), 0o700)
        with mock.patch.object(os, "getuid", return_value=os.getuid() + 1):
            self.refused("credential_unsafe")
        moved = self.temp / "real-folder"
        os.rename(str(self.folder), str(moved))
        os.symlink(str(moved), str(self.folder))
        self.refused("credential_unsafe")
        os.unlink(str(self.folder))
        self.folder.write_bytes(b"not a folder")
        self.refused("credential_unsafe")

    def test_links_hard_links_owners_and_modes_are_unsafe(self):
        records = (("client.json", fake.client_record()), ("token.json", fake.token_record()))
        for name, record in records:
            path, second = self.folder / name, self.temp / "second-name.json"
            os.unlink(str(path))
            os.symlink(str(write_json(self.temp / "elsewhere.json", record)), str(path))
            self.refused("credential_unsafe")
            os.unlink(str(path))
            self.write_file(name, record)
            os.link(str(path), str(second))
            self.refused("credential_unsafe")
            os.unlink(str(second))
            for mode in (0o640, 0o604, 0o620, 0o602, 0o700, 0o610, 0o601, 0o4600):
                os.chmod(str(path), mode)
                self.refused("credential_unsafe")
            os.chmod(str(path), 0o400)
            self.works()
            os.chmod(str(path), 0o600)
            with other_owner(path):
                self.refused("credential_unsafe")
            os.unlink(str(path))
            os.mkdir(str(path), 0o700)
            self.refused("credential_unsafe")
            os.rmdir(str(path))
            self.write_file(name, record)
        self.works()

    def test_size_and_a_change_during_the_read(self):
        token = json.dumps(fake.token_record()).encode("ascii")
        client = json.dumps(fake.client_record()).encode("ascii")
        self.write_file("token.json", token.ljust(32768))
        self.write_file("client.json", client.ljust(32768))
        self.works()
        for name, raw in (("token.json", token), ("client.json", client)):
            self.write_file(name, raw.ljust(32769))
            self.refused("credential_invalid")
            self.write_file(name, raw)
            for change in (growing, appended):
                with change(self.folder / name):
                    self.refused("credential_invalid")

    def test_strict_json_with_exact_key_sets(self):
        records = (("client.json", fake.client_record(), "registered"),)
        for name, record, nan in records + (("token.json", fake.token_record(), "expires_at"),):
            good = json.dumps(record)
            raws = [good[:-1] + ', "schema": "' + record["schema"] + '"}', "[" + good + "]"]
            raws += [good.replace(json.dumps(record[nan]), "NaN", 1), good[:-1], ""]
            raws += [good[:-1] + ', "extra": ' + "1" * 41 + "}", chr(0xFEFF) + good]
            for raw in [raw.encode("utf-8") for raw in raws] + [bytes([0xFF]) + good.encode()]:
                self.write_file(name, raw)
                self.refused("credential_invalid")
            values = [dict(record, extra=1), dict(record, schema=SCHEMA + "other.v1"), {}]
            for value in values + [{k: v for k, v in record.items() if k != key} for key in record]:
                self.write_file(name, value)
                self.refused("credential_invalid")
            self.write_file(name, record)

    def test_value_rules(self):
        client, token = fake.client_record(), fake.token_record()
        bad = [dict(client, issuer="https://example.com"), dict(client, client_id="has space")]
        bad += [dict(client, redirect_uri="http://127.0.0.1:41736/callback")]
        bad += [dict(client, client_id="x" * 257), dict(client, registered="yesterday")]
        bad += [dict(token, refresh_token=""), dict(token, refresh_token="has space")]
        bad += [dict(token, refresh_token="x" * 16385), dict(token, access_token="a b")]
        bad += [dict(token, expires_at=value) for value in (-1, True, 1.5, "1790003600")]
        scopes = (["write", "read"], ["read", "read"], "read", ["send"], ["read", "send"], [1])
        for value in scopes + ([["read"]], ["read", 1], [None], [{"read": 1}]):
            bad.append(dict(token, scopes=value))
        bad += [dict(token, generation=value) for value in ("0123456789ABCDEF", "0" * 15)]
        bad += [dict(token, signed_in="yesterday"), dict(token, scope_source="both")]
        for value in bad:
            name, good = ("client.json", client) if "issuer" in value else ("token.json", token)
            self.write_file(name, value)
            self.refused("credential_invalid")
            self.write_file(name, good)

    def test_send_unticked_the_access_token_pair_and_the_client_id(self):
        bad = [fake.token_record(scope_source="requested")]
        bad += [fake.token_record(send_unticked=STARTED)]
        bad += [dict(fake.requested_record(), send_unticked="yesterday")]
        bad += [dict(fake.token_record(access=None), expires_at=fake.WALL + 3600)]
        for value in bad + [fake.token_record(expires_at=None)]:
            self.write_file("token.json", value)
            self.refused("credential_invalid")
            self.refused("credential_invalid", ["check"], allowed=())
        self.write_file("token.json", fake.requested_record())
        self.works()
        self.write_file("token.json", fake.token_record(access=None))
        self.report(credential="ok", token_cached=False)
        self.write_file("token.json", fake.token_record(client_id="fake-other-client-id"))
        self.refused("credential_invalid")
        self.report("credential_invalid", credential="invalid", registration="ok", scopes=None)


class MarkerTests(FileTestCase):
    """4.8 and 4.9 step 2: the marker's reason, its checks and an unreadable one."""

    def test_the_marker_reason_an_unreadable_marker_and_a_completed_save(self):
        for reason in ("refresh", "reflected"):
            self.write_file("token.pending", marker(reason=reason))
            self.refused("signin_required")
            self.report("signin_required", credential="signin_required", marker_reason=reason)
            self.assertTrue((self.folder / "token.pending").exists())
        other = sha("an-older-token")
        values = [marker(reason="other"), marker(reason=None), marker(other, "other")]
        values += [{k: v for k, v in marker().items() if k != "reason"}, marker(old="ABC")]
        values += [marker(started="yesterday"), dict(marker(), schema="other"), dict(marker(), x=1)]
        values += [b"not json", b'{"old": NaN}', json.dumps(marker(other)).encode().ljust(32769)]
        values += [json.dumps(marker(other))[:-1].encode() + b', "reason": "refresh"}']
        for value in values:
            self.write_file("token.pending", value)
            self.refused("signin_required")
            self.report("signin_required", credential="signin_required", marker_reason=None)
        for reason in ("refresh", "reflected"):
            self.write_file("token.pending", marker(sha("an-older-token"), reason))
            self.report(credential="ok", marker_reason=None)
            self.works(self.allow("token", "marker"))
            self.assertFalse((self.folder / "token.pending").exists())
        path = self.write_file("token.pending", marker(sha("an-older-token")))
        os.chmod(str(path), 0o644)
        self.refused("credential_unsafe")
        os.chmod(str(path), 0o600)
        with other_owner(path):
            self.refused("credential_unsafe")
        os.link(str(path), str(self.temp / "second-name"))
        self.refused("credential_unsafe")
        os.unlink(str(path))
        os.symlink(str(self.temp / "second-name"), str(path))
        self.refused("credential_unsafe")


class LocalKeyTests(DraftTestCase):
    """4.10: local.key is made only by review, after the sign-in files pass, and checked."""

    def setUp(self):
        super().setUp()
        self.key = self.folder / "local.key"

    def report_key(self, status):
        result = self.run_read(["check"], allowed=())
        self.assertEqual((result[0], result[1]["data"]["local_key"]), (0, status))

    def refused_key(self, check=True):
        for result in (self.run_review(REVIEW_ARGV), self.run_draft(DRAFT_ARGV, allowed=())):
            self.assertError(result, "key_unsafe", 3)
            self.assertEqual(result[2].requests, [])
        if check:
            self.report_key("unsafe")

    def test_only_review_makes_it_and_only_once(self):
        os.unlink(str(self.key))
        self.report_key("missing")
        self.activate("search_emails")
        call = net.call_reply(net.tool_result(text="ok"), 3)
        self.assertEqual(self.run_read(READ_ARGV, *steps(call))[0], 0)
        self.assertEqual(self.run_read(["tools"], *steps())[0], 0)
        self.assertEqual(self.run_script("review", ["receipts"], allowed=())[0], 0)
        self.assertError(self.run_draft(DRAFT_ARGV, allowed=()), "key_missing", 3)
        self.assertFalse(self.key.exists())
        result = self.run_review(REVIEW_ARGV, *steps())
        self.assertEqual(result[0], 0, result[3])
        raw, info = self.key.read_bytes(), os.lstat(str(self.key))
        self.assertRegex(raw.decode("ascii"), KEY_LINE)
        self.assertEqual((stat.S_ISREG(info.st_mode), stat.S_IMODE(info.st_mode)), (True, 0o600))
        self.assertNotIn(raw[:64].decode("ascii"), result[3])
        again = self.run_review(REVIEW_ARGV, *steps())
        self.assertEqual((again[0], self.key.read_bytes()), (0, raw))
        self.assertEqual(again[1]["data"]["expect"], result[1]["data"]["expect"])

    def test_it_is_never_made_before_the_sign_in_files_pass(self):
        os.unlink(str(self.key))
        cases = [("token.json", dict(fake.token_record(), extra=1), "credential_invalid")]
        cases += [("token.json", fake.token_record(scopes=("read",)), "scope_missing")]
        cases += [("client.json", None, "registration_missing"), ("token.json", None, None)]
        for name, value, code in cases:
            os.unlink(str(self.folder / name)) if value is None else self.write_file(name, value)
            result = self.run_review(REVIEW_ARGV)
            self.assertError(result, code or "credential_missing")
            self.assertEqual((result[2].requests, self.key.exists()), ([], False), code)
            self.write_file("client.json", fake.client_record())
            self.write_file("token.json", fake.token_record())

    def test_a_bad_key_is_unsafe(self):
        line = (fake.FAKE_KEY + "\n").encode("ascii")
        cases = [(fake.FAKE_KEY.encode("ascii"), 0o600), (line.upper(), 0o600), (line[1:], 0o600)]
        cases += [(line + b"\n", 0o600), (line[:-2] + b"g\n", 0o600), (line, 0o640), (line, 0o604)]
        cases += [(line[:-1] + b"\r\n", 0o600), (line.ljust(32769), 0o600)]
        for raw, mode in cases:
            self.write_file("local.key", raw, mode)
            self.refused_key()
        self.write_file("local.key", line)
        for change in (other_owner, growing):
            with change(self.key):
                self.refused_key(check=False)
        os.link(str(self.key), str(self.temp / "second-name"))
        self.refused_key()
        os.unlink(str(self.temp / "second-name"))
        os.unlink(str(self.key))
        os.symlink(str(write_json(self.temp / "key-elsewhere", line)), str(self.key))
        self.refused_key()


class StateKeyTests(DraftTestCase):
    """4.10: state.key is made under state.lock before the first record, never again while
    records exist."""

    def test_it_is_made_under_the_lock_before_the_first_record_and_never_again(self):
        store, seen = self.review.STORE, []
        real = store._create

        def create(folder, name, data):
            if name == "state.key":
                try:
                    held = store.close(store.lock(folder, "state.lock", "state_unsafe"))
                except store.Refused as refused:
                    held = refused.code == "busy"
                records = os.listdir(str(self.state / "reviews"))
                seen.append((held, records + os.listdir(str(self.state / "receipts"))))
            return real(folder, name, data)

        with mock.patch.object(store, "_create", create):
            result = self.run_review(REVIEW_ARGV, *steps())
        self.assertEqual((result[0], seen), (0, [(True, [])]), "made under the held lock")
        info = os.lstat(str(self.state / "state.key"))
        self.assertRegex((self.state / "state.key").read_text(encoding="ascii"), KEY_LINE)
        self.assertEqual((stat.S_IMODE(info.st_mode), len(self.records("reviews"))), (0o600, 1))
        key = self.state / "state.key"
        os.unlink(str(key))
        self.assertError(self.run_review(REVIEW_ARGV, *steps()), "state_unsafe", 3)
        self.assertError(self.run_draft(DRAFT_ARGV), "state_unsafe", 3)
        self.assertFalse(key.exists())
        for raw in (b"0" * 63 + b"\n", b"0" * 64):
            write_json(key, raw)
            self.assertError(self.run_draft(DRAFT_ARGV), "state_unsafe", 3)
        os.unlink(str(key))
        os.symlink(str(write_json(self.temp / "key", b"0" * 64 + b"\n")), str(key))
        self.assertError(self.run_draft(DRAFT_ARGV), "state_unsafe", 3)


class StateFileTests(FileTestCase):
    """4.1: the state folder and its files pass the same checks."""

    def setUp(self):
        super().setUp()
        self.activate("search_emails")
        self.path = self.state / "activations.json"

    def test_state_files_and_folders_are_checked_like_the_sign_in_files(self):
        record, raw = json.loads(self.path.read_text()), self.path.read_bytes()
        entry = record["tools"]["search_emails"]
        values = [dict(record, extra=1), {"schema": record["schema"]}, raw.ljust(32769)]
        values += [raw.replace(b'"tools"', b'"schema": "x", "tools"', 1), b"[]", b'{"a": NaN}']
        for item in (dict(entry, extra=1), dict(entry, keys=[1, "query"]), "x", 1, sorted(entry)):
            values.append(dict(record, tools={"search_emails": item}))
        for value in values:
            write_json(self.path, value)
            self.refused("state_unsafe", READ_ARGV)
        write_json(self.path, raw)
        for change in (other_owner, growing, appended):
            with change(self.path):
                self.refused("state_unsafe", READ_ARGV)
        for mode in (0o644, 0o604):
            os.chmod(str(self.path), mode)
            self.refused("state_unsafe", READ_ARGV)
        os.chmod(str(self.path), 0o600)
        os.link(str(self.path), str(self.temp / "second-name"))
        self.refused("state_unsafe", READ_ARGV)
        os.unlink(str(self.path))
        os.symlink(str(self.temp / "second-name"), str(self.path))
        self.refused("state_unsafe", READ_ARGV)
        os.unlink(str(self.path))
        write_json(self.path, raw)
        for folder in (self.state, self.state / "receipts", self.state / "reviews"):
            for mode in (0o750, 0o755, 0o701):
                os.chmod(str(folder), mode)
                self.refused("state_unsafe", READ_ARGV)
            os.chmod(str(folder), 0o700)
        moved = self.temp / "state-elsewhere"
        os.rename(str(self.state), str(moved))
        os.symlink(str(moved), str(self.state))
        self.refused("state_unsafe", READ_ARGV)


def receipt(store, ident, state="outcome_unknown", resolution=None):
    value = dict.fromkeys(store.RECEIPT_KEYS)
    value.update(schema=SCHEMA + "receipt.v1", receipt=ident, created=STARTED, updated=STARTED)
    return dict(value, state=state, stage="final", resolution=resolution)


def premade(folder, count):
    """count valid notes, older than any a test writes, in a new notes folder; their names."""
    folder.mkdir(mode=0o700)
    names = []
    for index in range(count):
        value = {"schema": SCHEMA + "note.v1", "note": f"{index:016x}", "created": STARTED}
        value.update(tool="search_emails", hash="0" * 64, code="reply_lost", http_status=None)
        names.append(f"20260920T{index:06d}Z-{index:016x}.json")
        write_json(folder / names[-1], value)
    return names


class CheckReportTests(FileTestCase):
    """6.3: check reads and reports, creates nothing and sends nothing."""

    def test_a_clean_home_scopes_the_statement_and_the_use_rule(self):
        data = self.report(credential="ok", marker_reason=None, registration="ok", local_key="ok")
        expected = {"scopes": ["read", "write"], "scope_source": "granted", "send_unticked": False}
        expected.update(token_cached=True, state_folder="missing", activated=None, blocked=None)
        expected.update(unresolved_drafts=None, uncertain_reads=None, tls_minimum="TLSv1_2")
        expected.update(dont_write_bytecode=sys.dont_write_bytecode)
        expected["python"] = ".".join(map(str, sys.version_info[:3]))
        self.assertEqual({key: data[key] for key in expected}, expected)
        self.assertEqual({type(data[key]) for key in ("isolated", "no_site", "utf8_mode")}, {bool})
        self.assertEqual((type(data["ca_certificates"]), type(data["ssl_library"])), (int, str))
        self.write_file("token.json", fake.requested_record(expires_at=fake.WALL + 150))
        self.report(scope_source="requested", send_unticked=True, token_cached=True)
        record = fake.token_record(expires_at=fake.WALL + 149, scopes=("read",))
        self.write_file("token.json", record)
        found = {"scope_source": "granted", "send_unticked": False, "token_cached": False}
        self.report(scopes=["read"], **found)
        self.write_file("token.json", fake.token_record(access=None))
        self.report(credential="ok", token_cached=False)

    def test_credential_and_registration_states(self):
        empty = {"scopes": None, "scope_source": None, "send_unticked": None, "token_cached": False}
        os.unlink(str(self.folder / "token.json"))
        self.report("credential_missing", credential="missing", registration="ok", **empty)
        self.write_file("token.json", fake.token_record(), 0o644)
        self.report("credential_unsafe", credential="unsafe", registration="ok", **empty)
        self.write_file("token.json", dict(fake.token_record(), extra=1))
        self.report("credential_invalid", credential="invalid", **empty)
        self.write_file("token.json", fake.token_record())
        self.write_file("token.pending", marker(reason="reflected"))
        self.report("signin_required", credential="signin_required", scopes=["read", "write"])
        os.unlink(str(self.folder / "token.pending"))
        os.unlink(str(self.folder / "client.json"))
        self.report("registration_missing", credential="ok", registration="missing")
        self.write_file("client.json", fake.client_record(), 0o644)
        self.report("credential_unsafe", credential="ok", registration="unsafe")
        self.write_file("client.json", fake.client_record(issuer="https://example.com"))
        self.report("credential_invalid", credential="ok", registration="invalid")
        self.write_file("client.json", fake.client_record())
        os.chmod(str(self.folder), 0o750)
        found = {"credential": "unsafe", "registration": "unsafe", "local_key": "unsafe"}
        self.report("credential_unsafe", **dict(found, **empty))
        os.chmod(str(self.folder), 0o700)
        shutil.rmtree(str(self.folder))
        found = {"credential": "missing", "registration": "missing", "local_key": "missing"}
        self.report("credential_missing", state_folder="missing", **dict(found, **empty))

    def test_the_key_and_the_state_folder(self):
        self.write_file("local.key", (fake.FAKE_KEY + "\n").encode("ascii"), 0o644)
        self.report(local_key="unsafe")
        os.unlink(str(self.folder / "local.key"))
        self.report(local_key="missing")
        store = self.read.STORE
        for name, category in (("search_emails", "read"), ("get_email", "read")):
            self.activate(name, category)
        self.activate("save_draft", "draft", ("body",))
        found = {"state_folder": "ok", "activated": {"read": 2, "draft": 1}}
        self.report(unresolved_drafts=0, blocked=False, uncertain_reads=0, **found)
        rows = [receipt(store, "0" * 16), receipt(store, "1" * 16, "accepted")]
        rows += [receipt(store, "2" * 16, "not_sent")]
        rows += [receipt(store, "3" * 16, resolution={"verdict": "saved", "at": STARTED})]
        for row in rows:
            write_json(self.state / "receipts" / (row["receipt"] + ".json"), row)
        notes, names = self.state / "notes", premade(self.state / "notes", 3)
        self.report(unresolved_drafts=1, blocked=True, uncertain_reads=3, **found)
        value = json.loads((notes / names[0]).read_text())
        write_json(notes / names[0], {k: v for k, v in value.items() if k != "http_status"})
        write_json(notes / "other-name.json", {})
        self.report(uncertain_reads=3, **found)
        receipts = self.run_script("review", ["receipts"], allowed=())
        self.assertError(receipts, "receipt_unreadable", 3)
        os.chmod(str(self.state), 0o750)
        found = {"state_folder": "unsafe", "activated": None, "unresolved_drafts": None}
        self.report(blocked=None, uncertain_reads=None, **found)
        os.chmod(str(self.state), 0o700)
        late = dict(receipt(store, "4" * 16), created="yesterday")
        write_json(self.state / "receipts" / ("4" * 16 + ".json"), late)
        self.report(state_folder="unsafe", unresolved_drafts=None, blocked=None)
        os.unlink(str(self.state / "receipts" / ("4" * 16 + ".json")))
        write_json(self.state / "activations.json", b"[]")
        self.report(state_folder="unsafe")


class NoteTests(FileTestCase):
    """10.5: the body-free note of an uncertain read."""

    def setUp(self):
        super().setUp()
        self.entry = self.activate("search_emails")
        self.notes = self.state / "notes"

    def uncertain(self, network=None):
        middle = net.Phase("read", OSError("reset"))
        network = network or net.FakeNetwork(*steps(middle), clock=self.clock)
        result = self.run_read(READ_ARGV, network=network, allowed=self.allow("token", "state"))
        self.assertError(result, "reply_lost", 8)
        return result[1]["error"]["note"]

    def test_an_uncertain_read_writes_one_private_note_durably(self):
        store, events = self.read.STORE, []

        def spy(owner, name):
            real = getattr(owner, name)

            def call(*arguments, **keywords):
                mode = os.fstat(arguments[0]).st_mode if name == "flush" else None
                events.append((name, stat.S_ISDIR(mode) if mode else arguments, sorted(keywords)))
                return real(*arguments, **keywords)

            return mock.patch.object(owner, name, call)

        with contextlib.ExitStack() as stack:
            for owner, name in ((os, "open"), (os, "replace"), (store, "flush")):
                stack.enter_context(spy(owner, name))
            ident = self.uncertain()
        name = NOW + "-" + ident + ".json"
        self.assertEqual([p.name for p in self.notes.iterdir()], [name])
        expected = {"schema": SCHEMA + "note.v1", "note": ident, "created": "2026-09-21T14:13:20Z"}
        expected.update(tool="search_emails", hash=self.entry["hash"], code="reply_lost")
        found = json.loads((self.notes / name).read_text())
        self.assertEqual(found, dict(expected, http_status=None))
        info, folder = os.lstat(str(self.notes / name)), os.lstat(str(self.notes))
        self.assertEqual((stat.S_IMODE(info.st_mode), info.st_nlink), (0o600, 1))
        self.assertEqual(stat.S_IMODE(folder.st_mode), 0o700)
        temporary = "." + name + ".tmp"
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
        start = events.index(("open", (temporary, flags, 0o600), ["dir_fd"]))
        tail = events[start + 1 :]
        moved = ("replace", (temporary, name), ["dst_dir_fd", "src_dir_fd"])
        flushes = [("flush", False, []), moved, ("flush", True, [])]
        self.assertEqual(tail[: tail.index(moved) + 2], flushes, "file, rename, folder")

    def test_the_newest_100_are_kept(self):
        names = premade(self.notes, 101)
        ident = self.uncertain()
        kept = sorted(p.name for p in self.notes.iterdir())
        self.assertEqual(len(kept), 100)
        self.assertEqual(kept[:-1], names[2:], "the two oldest are pruned")
        self.assertEqual(kept[-1], NOW + "-" + ident + ".json")
        result = self.run_read(["check"], allowed=())
        self.assertEqual(result[1]["data"]["uncertain_reads"], 100)

    def test_a_name_already_gone_while_pruning_is_skipped(self):
        names, real = premade(self.notes, 101), os.unlink

        def unlink(path, *arguments, **keywords):
            if path == names[0]:
                real(path, *arguments, **keywords)
                raise FileNotFoundError(path)
            return real(path, *arguments, **keywords)

        with mock.patch.object(os, "unlink", unlink):
            ident = self.uncertain()
        self.assertRegex(ident, "\\A[0-9a-f]{16}\\Z")
        kept = sorted(p.name for p in self.notes.iterdir())
        self.assertEqual((len(kept), kept[0]), (100, names[2]))

    def test_a_missing_state_folder_leaves_the_code_and_a_null_note(self):
        fields = {"tool": "search_emails", "hash": "0" * 64, "code": "reply_lost"}
        nowhere = str(self.temp / "nowhere")
        written = self.read.STORE.write_note(nowhere, dict(fields, http_status=None), STARTED, NOW)
        self.assertEqual((written, os.path.exists(nowhere)), (None, False))
        state = self.state

        def gone(entry):
            if b"tools/call" in (entry.get("body") or b""):
                shutil.rmtree(str(state))

        middle = net.Phase("read", OSError("reset"))
        network = net.FakeNetwork(*steps(middle), hooks={"request": gone}, clock=self.clock)
        self.assertIsNone(self.uncertain(network))
        self.assertFalse(state.exists(), "a note never makes the state folder")
