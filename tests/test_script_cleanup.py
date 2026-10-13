"""cleanup: only recorded assets, a checked count, per-asset states, no repeat of the unknown."""

from __future__ import annotations

import os
import shutil
import socket
import stat
import sys
import unittest
from unittest import mock
from urllib.error import URLError
from urllib.parse import quote

from tests.script_support import (
    ASSET_IN,
    ASSET_OUT,
    ASSET_ZIP,
    US_API,
    FakeOpener,
    ScriptTestCase,
    fail,
    reply,
    token_step,
)

JOB = "0123456789abcdef"
# The state folders commands.md documents, written out literally.
MAC_STATE = "~/Library/Application Support/Branespace/AdobePDF/"
LINUX_STATE = "~/.local/share/branespace/adobepdf/"
OUTPUTS = [
    {"role": "content", "asset": ASSET_OUT, "type": "application/json", "size": 10},
    {"role": "resource", "asset": ASSET_ZIP, "type": "application/zip", "size": 10},
]


def delete(asset, action):
    return ("DELETE", US_API, "/assets/" + quote(asset, safe=""), action)


class CleanupTests(ScriptTestCase):
    def cleanup(self, count, *steps, **receipt):
        if receipt:
            fields = {"state": "succeeded", "stage": "observed_done", "operation": "extractpdf"}
            fields.update(output_assets=OUTPUTS, options={"elementsToExtract": ["text"]})
            fields.update(receipt)
            self.write_receipt(**fields)
        self.opener = FakeOpener(*steps)
        argv = [
            "cleanup",
            "--credentials=" + self.make_credential(),
            "--job=" + JOB,
            "--assets=" + str(count),
        ]
        return self.run_script(argv, self.opener)

    def test_only_recorded_assets_are_deleted_input_first(self):
        steps = [token_step()] + [
            delete(a, reply(204, b"")) for a in (ASSET_IN, ASSET_OUT, ASSET_ZIP)
        ]
        code, lines = self.cleanup(3, *steps, cleanup={})
        self.assertEqual(code, 0)
        self.opener.assert_done(self)
        result = lines[-1]
        self.assertEqual(result["done"], "3 of 3")
        self.assertEqual([a["asset"] for a in result["assets"]], [ASSET_IN, ASSET_OUT, ASSET_ZIP])
        self.assertIn("not erasure", result["note"])
        self.assertEqual(result["cleanup_targets"], 0)
        receipt = self.receipt(JOB)
        self.assertEqual(set(receipt["cleanup"].values()), {"deleted"})
        self.assertEqual(receipt["state"], "succeeded")
        code, lines = self.cleanup(1)
        self.assertEqual(
            (code, lines[-1]["error"], lines[-1]["targets"]), (3, "targets_changed", 0)
        )

    def test_the_asset_count_must_match(self):
        for count in (1, 2):
            code, lines = self.cleanup(count, cleanup={})
            self.assertEqual(
                (code, lines[-1]["error"], lines[-1]["targets"]), (3, "targets_changed", 3)
            )
            self.assertEqual(self.opener.requests, [])

    def test_each_reply_gives_its_own_state(self):
        for action, state, code, error in (
            (reply(200, b"{}"), "deleted", 0, None),
            (reply(404, {"error": {"code": "NOT_FOUND"}}), "absent", 0, None),
            (reply(400, {"error": {"code": "BAD_REQUEST"}}), "refused", 4, "bad_request"),
            (reply(429, {"error_code": "429050"}), "refused", 4, "rate_limited"),
            (reply(500, b""), "outcome_unknown", 5, "outcome_unknown"),
            (fail(socket.timeout("timed out")), "outcome_unknown", 5, "outcome_unknown"),
            (fail(URLError(socket.gaierror(8, "nodename"))), "not_attempted", 6, "not_sent"),
        ):
            outputs = [] if state in ("deleted", "absent") else OUTPUTS
            result = self.cleanup(
                1 if not outputs else 3,
                token_step(),
                delete(ASSET_IN, action),
                output_assets=outputs,
            )
            self.assertEqual((result[0], result[1][-1].get("error")), (code, error), state)
            receipt = self.receipt(JOB)
            self.assertEqual(receipt["cleanup"].get(ASSET_IN, "not_attempted"), state)
            if code:
                self.opener.assert_done(self)
                self.assertEqual(result[1][-1]["done"], "0 of 3")
                self.assertNotIn(
                    ASSET_OUT, receipt["cleanup"], "the loop stops at the first failure"
                )

    def test_terminal_entries_are_never_targeted_again_refused_ones_are(self):
        cleanup = {ASSET_IN: "absent", ASSET_OUT: "outcome_unknown", ASSET_ZIP: "refused"}
        code, lines = self.cleanup(
            1, token_step(), delete(ASSET_ZIP, reply(204, b"")), cleanup=cleanup
        )
        self.assertEqual(code, 0)
        self.opener.assert_done(self)
        self.assertEqual(self.receipt(JOB)["cleanup"], dict(cleanup, **{ASSET_ZIP: "deleted"}))
        code, lines = self.cleanup(1)
        self.assertEqual((code, lines[-1]["error"]), (3, "targets_changed"))

    def test_an_unknown_deletion_is_never_attempted_again(self):
        code, _ = self.cleanup(3, token_step(), delete(ASSET_IN, reply(502, b"")), cleanup={})
        self.assertEqual(code, 5)
        steps = [token_step()] + [delete(a, reply(204, b"")) for a in (ASSET_OUT, ASSET_ZIP)]
        code, lines = self.cleanup(2, *steps)
        self.assertEqual(code, 0)
        self.opener.assert_done(self)
        self.assertEqual(self.receipt(JOB)["cleanup"][ASSET_IN], "outcome_unknown")

    def test_jobs_that_may_still_run_are_refused(self):
        for state in ("outcome_unknown", "submitted", "running", "dispatching"):
            code, lines = self.cleanup(3, state=state, stage="submit")
            self.assertEqual((code, lines[-1]["error"]), (3, "wrong_state"), state)
            self.assertEqual(self.opener.requests, [])

    def test_not_submitted_and_failed_jobs_can_be_cleaned(self):
        for state in ("not_submitted", "failed"):
            code, _ = self.cleanup(
                1, token_step(), delete(ASSET_IN, reply(204, b"")), state=state, output_assets=[]
            )
            self.assertEqual(code, 0, state)

    def test_the_budget_stop_reports_n_of_m(self):
        def spend(request):
            self.clock.advance(75)

        steps = [token_step(), delete(ASSET_IN, reply(204, b"")) + (spend,)]
        code, lines = self.cleanup(3, *steps, cleanup={})
        self.assertEqual(
            (code, lines[-1]["error"], lines[-1]["done"]), (6, "time_budget", "1 of 3")
        )
        receipt = self.receipt(JOB)
        self.assertEqual(receipt["cleanup"], {ASSET_IN: "deleted"})

    def test_a_stop_between_deletions_leaves_the_rest_untouched(self):
        def flag(request):
            self.mod._FLAGS["stop"] = True

        steps = [token_step(), delete(ASSET_IN, reply(204, b"")) + (flag,)]
        code, lines = self.cleanup(3, *steps, cleanup={})
        self.assertEqual((code, lines[-1]["error"], lines[-1]["done"]), (6, "stopped", "1 of 3"))

    def test_a_stop_in_flight_makes_that_deletion_unknown(self):
        def signal(request):
            self.mod._on_signal(15, None)

        steps = [token_step(), delete(ASSET_IN, reply(204, b"")) + (signal,)]
        code, lines = self.cleanup(3, *steps, cleanup={})
        self.assertEqual((code, lines[-1]["error"]), (5, "outcome_unknown"))
        self.assertEqual(self.receipt(JOB)["cleanup"], {ASSET_IN: "outcome_unknown"})

    def test_another_credential_is_refused(self):
        code, lines = self.cleanup(3, credential_key="9" * 64)
        self.assertEqual((code, lines[-1]["error"]), (3, "wrong_credential"))


class JobsTests(ScriptTestCase):
    def test_jobs_lists_the_newest_twenty_without_names(self):
        for index in range(22):
            created = f"2026-10-01T00:00:{index:02d}+00:00"
            self.write_receipt(
                job=f"{index:016x}",
                created=created,
                results=[{"file": "compressed.pdf", "bytes": 1, "sha256": "0" * 64}],
            )
        code, lines = self.run_script(["jobs"])
        self.assertEqual(code, 0)
        listed = lines[-1]["jobs"]
        self.assertEqual((len(listed), lines[-1]["total"]), (20, 22))
        self.assertEqual(listed[0]["job"], f"{21:016x}")
        self.assertEqual(listed[0]["fetched"], ["compressed.pdf"])
        self.assertEqual(listed[0]["input"], "a" * 12)
        self.assertNotIn("input_sha256", listed[0])

    def test_recovery_removes_only_the_scripts_own_temporary_files(self):
        self.write_receipt()
        jobs = os.path.join(self.state_root(), "jobs")
        results = os.path.join(self.state_root(), "results")
        folder = os.path.join(results, JOB)
        os.makedirs(folder, mode=0o700)
        os.makedirs(os.path.join(results, "notajob"), mode=0o700)
        own = [
            os.path.join(jobs, ".aaaaaaaaaaaaaaaa.tmp"),
            os.path.join(folder, "compressed.pdf.part"),
        ]
        foreign = [
            os.path.join(jobs, "user-notes.tmp"),
            os.path.join(jobs, "backup-2026.tmp"),
            os.path.join(folder, "my-download.pdf.part"),
            os.path.join(results, "notajob", "compressed.pdf.part"),
        ]
        for path in own + foreign:
            with open(path, "w") as stream:
                stream.write("x")
        folders = [os.path.join(jobs, name) for name in ("folder.tmp", ".bbbbbbbbbbbbbbbb.tmp")]
        folders.append(os.path.join(folder, "extracted.json.part"))
        for path in folders:
            os.mkdir(path, 0o700)
        for command in (["jobs"], ["show", "--job=" + JOB, "--from=0"], ["jobs"]):
            code, lines = self.run_script(command)
            self.assertNotEqual(code, 1, (command, lines[-1]))
        self.assertEqual([p for p in own if os.path.lexists(p)], [])
        self.assertEqual([p for p in foreign + folders if not os.path.lexists(p)], [])

    def test_an_unreadable_receipt_is_reported(self):
        self.write_receipt()
        path = self.state_root() + "/jobs/" + JOB + ".json"
        with open(path, "w") as stream:
            stream.write('{"schema": 1}')
        code, lines = self.run_script(["jobs"])
        self.assertEqual(
            (code, lines[-1]["error"], lines[-1]["job"]), (3, "receipt_unreadable", JOB)
        )

    def test_inspect_lists_earlier_jobs_for_the_same_bytes(self):
        argv = self.submit_argv()
        digest = argv[4].split("=", 1)[1]
        self.write_receipt(input_sha256=digest, state="succeeded", stage="observed_done")
        code, lines = self.run_script(["inspect", argv[3]])
        self.assertEqual(code, 0)
        result = lines[-1]
        self.assertEqual(
            (result["sha256"], result["bytes"], result["pdf_header"]), (digest, 2048, "1.7")
        )
        self.assertEqual([j["job"] for j in result["previous_jobs"]], [JOB])
        self.assertEqual(result["limits"]["max_input_bytes"], 5 * 1024 * 1024)


class StateFolderTests(ScriptTestCase):
    """The state folder is the documented one, and each of its folders must be private."""

    def prepare(self, name="", mode=0o700):
        """Make the state folder and its two subfolders 0700, then set one folder's mode."""
        root = self.state_root()
        folders = [root, os.path.join(root, "jobs"), os.path.join(root, "results")]
        for path in folders:
            os.makedirs(path, mode=0o700, exist_ok=True)
            os.chmod(path, 0o700)
        target = os.path.join(root, name) if name else root
        os.chmod(target, mode)
        return root, target

    def refused(self, argv):
        opener = FakeOpener()
        code, lines = self.run_script(argv, opener)
        self.assertEqual((code, lines[-1]["error"]), (3, "state_folder"), argv[0])
        self.assertEqual(opener.requests, [])
        self.assertFalse(os.path.lexists(os.path.join(self.state_root(), "state.lock")))
        self.assertEqual(self.receipt_files(), [])

    def test_state_lives_in_the_documented_folder(self):
        code, _ = self.run_script(["jobs"])
        self.assertEqual(code, 0)
        literal = MAC_STATE if sys.platform == "darwin" else LINUX_STATE
        root = os.path.join(self.home, *literal[2:-1].split("/"))
        self.assertEqual(sorted(os.listdir(root)), ["jobs", "results", "state.lock"])
        for path in (root, os.path.join(root, "jobs"), os.path.join(root, "results")):
            self.assertEqual(stat.S_IMODE(os.lstat(path).st_mode), 0o700, path)

    def test_a_folder_open_to_group_or_others_is_refused_and_left_alone(self):
        for name in ("", "jobs", "results"):
            for mode in (0o770, 0o750, 0o720, 0o705, 0o701):
                _, target = self.prepare(name, mode)
                self.refused(["jobs"])
                self.assertEqual(stat.S_IMODE(os.stat(target).st_mode), mode, (name, mode))
        self.prepare("", 0o750)
        self.refused(self.submit_argv())

    def test_a_folder_owned_by_another_account_is_refused(self):
        real_lstat = os.lstat
        for name in ("", "jobs", "results"):
            _, target = self.prepare(name)

            def foreign(path, *args, _target=target, **kwargs):
                info = real_lstat(path, *args, **kwargs)
                if os.fspath(path) != _target:
                    return info
                values = list(info)
                values[4] = info.st_uid + 1  # st_uid: chown needs root, so the stat says it
                return os.stat_result(values)

            with mock.patch.object(self.mod.os, "lstat", foreign):
                self.refused(["jobs"])
                if not name:
                    self.refused(self.submit_argv())
        self.prepare()
        self.assertEqual(self.run_script(["jobs"])[0], 0, "the same folders pass unpatched")

    def test_a_linked_folder_is_refused_and_its_target_untouched(self):
        for index, name in enumerate(("", "jobs", "results")):
            _, target = self.prepare(name)
            real = self.folder(f"real-{index}")
            if not name:
                for sub in ("jobs", "results"):
                    os.mkdir(os.path.join(real, sub), 0o700)
            shutil.rmtree(target)
            os.symlink(real, target)
            before = sorted(os.listdir(real))
            self.refused(["jobs"])
            self.assertTrue(os.path.islink(target))
            self.assertEqual(sorted(os.listdir(real)), before, name)
            os.unlink(target)

    def test_a_linked_lock_file_is_never_followed(self):
        root, _ = self.prepare()
        lock = os.path.join(root, "state.lock")
        decoy = os.path.join(self.base, "decoy.lock")
        with open(decoy, "w") as stream:
            stream.write("keep")
        missing = os.path.join(self.base, "missing.lock")
        for target in (decoy, missing):
            for argv in (["jobs"], self.submit_argv()):
                os.symlink(target, lock)
                opener = FakeOpener()
                code, lines = self.run_script(argv, opener)
                self.assertEqual((code, lines[-1]["error"]), (1, "internal_error"), target)
                self.assertEqual(opener.requests, [])
                self.assertEqual(self.receipt_files(), [])
                os.unlink(lock)
        with open(decoy) as stream:
            self.assertEqual(stream.read(), "keep")
        self.assertFalse(os.path.lexists(missing))


if __name__ == "__main__":
    unittest.main()
