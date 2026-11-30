from __future__ import annotations

import signal
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import call, patch

from tests import memory_aware_production_harness as harness
from tests.memory_aware_private_content import assert_content_confined


class MemoryAwareContentCustodyTests(unittest.TestCase):
    def test_only_exact_owner_scope_and_private_proposition_can_contain_recalled_text(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            db = Path(directory) / "fixture.sqlite3"
            expected = {
                "seeds": (("first-provider", "seeded-text"),),
                "transient": ("model-output",),
                "memory_scope_id": "private-scope",
            }
            with closing(sqlite3.connect(db)) as fixture:
                fixture.executescript(
                    "CREATE TABLE memory_corpus_scopes(scope_key, plugin_id, memory_scope_id);"
                    "CREATE TABLE memory_corpus_revisions(scope_key, proposition_text);"
                    "CREATE TABLE execution_facts(payload);"
                    "INSERT INTO memory_corpus_scopes VALUES ('p', 'first-provider', 'private-scope');"
                    "INSERT INTO memory_corpus_revisions VALUES ('p', 'seeded-text');"
                )
                assert_content_confined(db, **expected)
                for mutation in (
                    "INSERT INTO execution_facts VALUES (CAST('received seeded-text' AS BLOB))",
                    "INSERT INTO memory_corpus_revisions VALUES ('p', 'seeded-text')",
                    "UPDATE memory_corpus_scopes SET plugin_id = 'other-provider'",
                    "UPDATE memory_corpus_scopes SET memory_scope_id = 'other-scope'",
                    "DELETE FROM memory_corpus_revisions",
                ):
                    with self.subTest(mutation=mutation):
                        fixture.execute(mutation)
                        fixture.commit()
                        with self.assertRaises(AssertionError):
                            assert_content_confined(db, **expected)
                        # Restore only the qualification fixture's synthetic rows.
                        fixture.executescript(
                            "DELETE FROM execution_facts;"
                            "DELETE FROM memory_corpus_revisions;"
                            "INSERT INTO memory_corpus_revisions VALUES ('p', 'seeded-text');"
                            "UPDATE memory_corpus_scopes SET plugin_id = 'first-provider', "
                            "memory_scope_id = 'private-scope';"
                        )
                fixture.execute("INSERT INTO execution_facts VALUES ('model-output')")
                fixture.commit()
                with self.assertRaisesRegex(AssertionError, "transient"):
                    assert_content_confined(db, **expected)


class MemoryAwareProductionTimeoutTests(unittest.TestCase):
    def test_timeout_multiplier_is_absent_or_exactly_one_or_five(self) -> None:
        default = harness.load_memory_aware_production_timeouts({})
        one = harness.load_memory_aware_production_timeouts({harness.TIMEOUT_MULTIPLIER_ENV: "1"})
        five = harness.load_memory_aware_production_timeouts({harness.TIMEOUT_MULTIPLIER_ENV: "5"})

        self.assertEqual(default, one)
        self.assertEqual(
            (
                five.multiplier,
                five.probe_seconds,
                five.worker_batch_seconds,
                five.restart_seconds,
            ),
            (5, 1500, 1425, 300),
        )
        for invalid in ("", "0", "01", "2", "5.0", " 5", "5 "):
            with (
                self.subTest(invalid=invalid),
                self.assertRaisesRegex(
                    harness.MemoryAwareProductionHarnessError,
                    harness.TIMEOUT_MULTIPLIER_ENV,
                ),
            ):
                harness.load_memory_aware_production_timeouts(
                    {harness.TIMEOUT_MULTIPLIER_ENV: invalid}
                )


class MemoryAwareWorkerBatchTests(unittest.TestCase):
    def test_launches_every_case_then_uses_one_shared_deadline(self) -> None:
        case_names = tuple(f"case-{index}" for index in range(6))
        created: list[_FakeProcess] = []
        launch_arguments: list[dict[str, object]] = []

        def process_factory(command, **kwargs):
            case_name = kwargs["env"]["CASE_ENV"]
            process = _FakeProcess(
                command,
                stdout=f'{{"case": "{case_name}"}}',
                on_communicate=lambda: self.assertEqual(len(created), len(case_names)),
            )
            created.append(process)
            launch_arguments.append(kwargs)
            return process

        clock = iter((100.0, 101.0, 103.0, 106.0, 110.0, 115.0, 121.0))
        results = harness.run_memory_aware_worker_batch(
            case_names=case_names,
            command=("python", "probe.py"),
            cwd=Path("/core"),
            environ={"BASE": "retained"},
            case_environment_name="CASE_ENV",
            timeout_seconds=285,
            _process_factory=process_factory,
            _monotonic=lambda: next(clock),
        )

        self.assertEqual(tuple(results), case_names)
        self.assertEqual(
            [process.communicate_timeouts[0] for process in created],
            [284.0, 282.0, 279.0, 275.0, 270.0, 264.0],
        )
        self.assertTrue(
            all(arguments["env"]["BASE"] == "retained" for arguments in launch_arguments)
        )
        self.assertEqual(
            [arguments["env"]["CASE_ENV"] for arguments in launch_arguments],
            list(case_names),
        )
        self.assertTrue(all(not process.terminated for process in created))
        self.assertTrue(all(not process.killed for process in created))

    def test_timeout_names_case_and_cleans_it_and_uncollected_workers(self) -> None:
        created = {
            "complete": _FakeProcess(("probe",), stdout='{"ok": true}'),
            "slow": _FakeProcess(("probe",), timeout_until_terminated=True),
            "later": _FakeProcess(("probe",)),
        }

        with self.assertRaisesRegex(
            harness.MemoryAwareProductionHarnessError,
            "slow worker exceeded the shared 285-second batch timeout",
        ) as raised:
            harness.run_memory_aware_worker_batch(
                case_names=tuple(created),
                command=("python", "probe.py"),
                cwd=Path("/core"),
                environ={},
                case_environment_name="CASE_ENV",
                timeout_seconds=285,
                _process_factory=lambda command, **kwargs: created[kwargs["env"]["CASE_ENV"]],
                _monotonic=iter((0.0, 1.0, 2.0)).__next__,
            )

        self.assertIsInstance(raised.exception.__cause__, subprocess.TimeoutExpired)
        self.assertFalse(created["complete"].terminated)
        self.assertTrue(created["slow"].terminated)
        self.assertTrue(created["later"].terminated)

    def test_nonzero_and_invalid_json_clean_later_workers(self) -> None:
        for label, failing in (
            ("nonzero", _FakeProcess(("probe",), returncode=7, stderr="failed")),
            ("invalid-json", _FakeProcess(("probe",), stdout="not-json")),
        ):
            with self.subTest(label=label):
                later = _FakeProcess(("probe",))
                processes = {"failing": failing, "later": later}
                with self.assertRaises(harness.MemoryAwareProductionHarnessError):
                    harness.run_memory_aware_worker_batch(
                        case_names=tuple(processes),
                        command=("python", "probe.py"),
                        cwd=Path("/core"),
                        environ={},
                        case_environment_name="CASE_ENV",
                        timeout_seconds=285,
                        _process_factory=lambda command, processes=processes, **kwargs: processes[
                            kwargs["env"]["CASE_ENV"]
                        ],
                        _monotonic=iter((0.0, 1.0)).__next__,
                    )
                self.assertTrue(later.terminated)

    def test_partial_launch_is_cleaned_and_stubborn_worker_is_killed(self) -> None:
        launched = _FakeProcess(("probe",))
        attempts = 0

        def partial_factory(command, **kwargs):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                return launched
            raise OSError("launch failed")

        with self.assertRaisesRegex(OSError, "launch failed"):
            harness.run_memory_aware_worker_batch(
                case_names=("first", "second"),
                command=("python", "probe.py"),
                cwd=Path("/core"),
                environ={},
                case_environment_name="CASE_ENV",
                timeout_seconds=285,
                _process_factory=partial_factory,
            )
        self.assertTrue(launched.terminated)

        stubborn = _FakeProcess(
            ("probe",),
            timeout_until_terminated=True,
            ignore_terminate=True,
        )
        with self.assertRaises(harness.MemoryAwareProductionHarnessError):
            harness.run_memory_aware_worker_batch(
                case_names=("stubborn",),
                command=("python", "probe.py"),
                cwd=Path("/core"),
                environ={},
                case_environment_name="CASE_ENV",
                timeout_seconds=285,
                _process_factory=lambda command, **kwargs: stubborn,
                _monotonic=iter((0.0, 1.0)).__next__,
            )
        self.assertTrue(stubborn.terminated)
        self.assertTrue(stubborn.killed)


class MemoryAwareOuterProcessGroupTests(unittest.TestCase):
    def test_outer_timeout_terminates_group_and_kills_residual_descendants(
        self,
    ) -> None:
        process = _FakeProcess(
            ("python", "probe.py"),
            timeout_until_terminated=True,
            pid=4321,
        )
        launches: list[dict[str, object]] = []

        def process_factory(command, **kwargs):
            launches.append(kwargs)
            return process

        with patch.object(harness.os, "killpg") as killpg:
            killpg.side_effect = lambda pid, signal_number: (
                process.terminate() if signal_number == signal.SIGTERM else process.kill()
            )
            with self.assertRaises(subprocess.TimeoutExpired):
                harness.run_isolated_process_group(
                    ("python", "probe.py"),
                    cwd=Path("/core"),
                    environ={"SAFE": "1"},
                    timeout_seconds=300,
                    _process_factory=process_factory,
                )

        self.assertTrue(launches[0]["start_new_session"])
        self.assertEqual(launches[0]["env"], {"SAFE": "1"})
        self.assertEqual(
            killpg.call_args_list,
            [call(4321, signal.SIGTERM), call(4321, signal.SIGKILL)],
        )

    def test_nonzero_probe_kills_any_residual_group_members(self) -> None:
        process = _FakeProcess(("python", "probe.py"), returncode=2, pid=9876)
        with patch.object(harness.os, "killpg") as killpg:
            completed = harness.run_isolated_process_group(
                ("python", "probe.py"),
                cwd=Path("/core"),
                environ={},
                timeout_seconds=300,
                _process_factory=lambda command, **kwargs: process,
            )

        self.assertEqual(completed.returncode, 2)
        killpg.assert_called_once_with(9876, signal.SIGKILL)


class _FakeProcess:
    _next_pid = 1000

    def __init__(
        self,
        args,
        *,
        stdout: str = "{}",
        stderr: str = "",
        returncode: int = 0,
        timeout_until_terminated: bool = False,
        ignore_terminate: bool = False,
        on_communicate=None,
        pid: int | None = None,
    ) -> None:
        self.args = list(args)
        self.stdout = stdout
        self.stderr = stderr
        self.final_returncode = returncode
        self.returncode: int | None = None
        self.timeout_until_terminated = timeout_until_terminated
        self.ignore_terminate = ignore_terminate
        self.on_communicate = on_communicate
        self.terminated = False
        self.killed = False
        self.communicate_timeouts: list[float] = []
        self.pid = self._next_pid if pid is None else pid
        type(self)._next_pid += 1

    def communicate(self, *, timeout: float):
        self.communicate_timeouts.append(timeout)
        if self.on_communicate is not None:
            self.on_communicate()
        if self.returncode is not None:
            return self.stdout, self.stderr
        if self.timeout_until_terminated and not self.terminated and not self.killed:
            raise subprocess.TimeoutExpired(self.args, timeout)
        if self.terminated and self.ignore_terminate and not self.killed:
            raise subprocess.TimeoutExpired(self.args, timeout)
        self.returncode = -9 if self.killed else self.final_returncode
        return self.stdout, self.stderr

    def poll(self):
        return self.returncode

    def terminate(self) -> None:
        self.terminated = True

    def kill(self) -> None:
        self.killed = True


if __name__ == "__main__":
    unittest.main()
