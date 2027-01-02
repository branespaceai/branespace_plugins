from __future__ import annotations

import os
import signal
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from scripts import verify


def _fixture_git(
    root: Path,
    *arguments: str,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        (
            verify.sources._trusted_git_executable(),
            "--literal-pathspecs",
            "-C",
            str(root),
            *arguments,
        ),
        check=True,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        env=verify.sources._trusted_git_environment(),
        timeout=verify.sources._GIT_TIMEOUT_SECONDS,
    )


def _create_committed_repository(root: Path) -> None:
    _fixture_git(root, "init", "-q", "-b", "main")
    gitignore = root / ".gitignore"
    gitignore.write_text(
        "__pycache__/\n.venv/\n.venv-sibling/\n",
        encoding="utf-8",
    )
    gitignore.chmod(0o644)
    tracked = root / "tracked.txt"
    tracked.write_text("tracked\n", encoding="utf-8")
    tracked.chmod(0o644)
    _fixture_git(root, "add", ".gitignore", "tracked.txt")
    _fixture_git(
        root,
        "-c",
        "user.name=Verifier Test",
        "-c",
        "user.email=verifier@example.invalid",
        "commit",
        "-q",
        "-m",
        "fixture",
    )


class VerifyInterpreterCustodyTests(unittest.TestCase):
    def test_selected_venv_symlink_and_sibling_tool_paths_are_not_resolved_away(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            prefix = Path(tmpdir) / "candidate-venv"
            bin_directory = prefix / "bin"
            bin_directory.mkdir(parents=True)
            interpreter = bin_directory / "python"
            interpreter.symlink_to(Path(sys.executable).resolve())
            ruff = bin_directory / "ruff"
            ruff.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            ruff.chmod(0o755)

            selected = verify._selected_interpreter_path(interpreter, prefix=prefix)
            selected_ruff = verify._tool_path(selected, "ruff")
            resolved_interpreter = interpreter.resolve()

        self.assertEqual(selected, interpreter.absolute())
        self.assertNotEqual(selected, resolved_interpreter)
        self.assertEqual(selected_ruff, ruff.absolute())
        self.assertTrue(os.path.isabs(selected))
        self.assertEqual(verify._EXPECTED_TEST_COUNT, 210)

        passing_result = unittest.TestResult()
        passing_result.testsRun = verify._EXPECTED_TEST_COUNT
        self.assertTrue(verify._unittest_result_passes(passing_result))
        for drifted_count in (verify._EXPECTED_TEST_COUNT - 1, verify._EXPECTED_TEST_COUNT + 1):
            with self.subTest(drifted_count=drifted_count):
                passing_result.testsRun = drifted_count
                self.assertFalse(verify._unittest_result_passes(passing_result))

        with tempfile.TemporaryDirectory(dir="/tmp") as raw_temp_directory:
            private_temp = Path(raw_temp_directory).resolve(strict=True)
            prefix = private_temp / ".venv"
            library = prefix / "site-packages"
            library.mkdir(parents=True)
            with (
                mock.patch.object(sys, "prefix", str(prefix)),
                mock.patch.object(verify.sysconfig, "get_path", return_value=str(library)),
            ):
                self.assertEqual(verify._source_dependencies(private_temp), str(library))
                with self.assertRaises(SystemExit):
                    verify._source_dependencies(private_temp / "other")
                library.rmdir()
                library.symlink_to(private_temp)
                with self.assertRaises(SystemExit):
                    verify._source_dependencies(private_temp)

            hostile_environment = {
                "ALL_PROXY": "http://private-proxy.invalid",
                "AWS_SECRET_ACCESS_KEY": "private-credential",
                "DYLD_INSERT_LIBRARIES": "/private/injection.dylib",
                "GIT_CONFIG_GLOBAL": "/private/config",
                "HTTPS_PROXY": "http://private-proxy.invalid",
                "LD_PRELOAD": "/private/injection.so",
                "OPENAI_API_KEY": "private-credential",
                "PYTHONPATH": "/private/python",
            }
            with mock.patch.dict(os.environ, hostile_environment, clear=False):
                child_environment = verify._clean_environment(private_temp)
            self.assertEqual(
                child_environment,
                {
                    "LANG": "C",
                    "LC_ALL": "C",
                    "PATH": "/usr/bin:/bin",
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONHASHSEED": "0",
                    "PYTHONNOUSERSITE": "1",
                    "TMPDIR": str(private_temp),
                },
            )
            self.assertTrue(hostile_environment.keys().isdisjoint(child_environment))

            timed_out = subprocess.TimeoutExpired(("private-command",), 1)
            process = mock.Mock(pid=48123)
            process.wait.side_effect = [timed_out, -signal.SIGKILL]

            def timeout_group_signal(process_group_id: int, signal_number: int) -> None:
                self.assertEqual(process_group_id, process.pid)
                if signal_number == 0:
                    raise ProcessLookupError

            with (
                mock.patch.object(verify.subprocess, "Popen", return_value=process) as popen,
                mock.patch.object(
                    verify.os,
                    "killpg",
                    side_effect=timeout_group_signal,
                ) as killpg,
                self.assertRaisesRegex(SystemExit, "provider test phase timed out") as caught,
            ):
                verify._run(
                    ["private-command", "private-argument"],
                    cwd=Path.cwd(),
                    environment=child_environment,
                    timeout=1,
                    label="provider test phase",
                )
            self.assertNotIn("private-argument", str(caught.exception))
            self.assertTrue(popen.call_args.kwargs["start_new_session"])
            self.assertEqual(popen.call_args.kwargs["stdin"], subprocess.DEVNULL)
            self.assertEqual(popen.call_args.kwargs["env"], child_environment)
            self.assertEqual(
                killpg.call_args_list,
                [
                    mock.call(process.pid, signal.SIGTERM),
                    mock.call(process.pid, signal.SIGKILL),
                    mock.call(process.pid, 0),
                ],
            )

            descendant = mock.Mock(pid=48124)
            descendant.wait.return_value = 0
            descendant_signals = iter((None, None, None, ProcessLookupError()))

            def descendant_group_signal(process_group_id: int, signal_number: int) -> None:
                self.assertEqual(process_group_id, descendant.pid)
                outcome = next(descendant_signals)
                if isinstance(outcome, BaseException):
                    raise outcome

            with (
                mock.patch.object(verify.subprocess, "Popen", return_value=descendant),
                mock.patch.object(
                    verify.os,
                    "killpg",
                    side_effect=descendant_group_signal,
                ) as killpg,
                self.assertRaisesRegex(SystemExit, "left a descendant process"),
            ):
                verify._run(
                    ["private-command"],
                    cwd=Path.cwd(),
                    environment=child_environment,
                    timeout=1,
                    label="provider test phase",
                )
            self.assertEqual(
                killpg.call_args_list,
                [
                    mock.call(descendant.pid, 0),
                    mock.call(descendant.pid, signal.SIGTERM),
                    mock.call(descendant.pid, signal.SIGKILL),
                    mock.call(descendant.pid, 0),
                ],
            )

            interrupted = mock.Mock(pid=48125)
            interruption = KeyboardInterrupt()
            interrupted.wait.side_effect = [interruption, -signal.SIGTERM]
            interruption_signals = iter((None, None, ProcessLookupError()))

            def interruption_group_signal(
                process_group_id: int,
                signal_number: int,
            ) -> None:
                self.assertEqual(process_group_id, interrupted.pid)
                outcome = next(interruption_signals)
                if isinstance(outcome, BaseException):
                    raise outcome

            with (
                mock.patch.object(verify.subprocess, "Popen", return_value=interrupted),
                mock.patch.object(
                    verify.os,
                    "killpg",
                    side_effect=interruption_group_signal,
                ) as killpg,
                self.assertRaises(KeyboardInterrupt),
            ):
                verify._run(
                    ["private-command"],
                    cwd=Path.cwd(),
                    environment=child_environment,
                    timeout=1,
                    label="provider test phase",
                )
            self.assertEqual(
                killpg.call_args_list,
                [
                    mock.call(interrupted.pid, signal.SIGTERM),
                    mock.call(interrupted.pid, signal.SIGKILL),
                    mock.call(interrupted.pid, 0),
                ],
            )

        with tempfile.TemporaryDirectory() as tmpdir:
            repository = Path(tmpdir).resolve() / "candidate"
            repository.mkdir()
            _create_committed_repository(repository)
            git_environment = verify.sources._trusted_git_environment()
            fake_bin = Path(tmpdir).resolve() / "fake-bin"
            fake_bin.mkdir()
            fake_git = fake_bin / "git"
            fake_git.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
            fake_git.chmod(0o755)
            ambient_git_environment = {
                "DYLD_INSERT_LIBRARIES": "/nonexistent/dyld-injection",
                "GIT_CONFIG_GLOBAL": str(repository / "ambient-gitconfig"),
                "GIT_DIR": str(repository / "wrong-git-directory"),
                "GIT_EXEC_PATH": str(fake_bin),
                "LD_PRELOAD": "/nonexistent/loader-injection",
                "PATH": str(fake_bin),
            }
            for forbidden in (
                "DYLD_INSERT_LIBRARIES",
                "GIT_DIR",
                "GIT_EXEC_PATH",
                "LD_PRELOAD",
            ):
                self.assertNotIn(forbidden, git_environment)
            self.assertEqual(git_environment["GIT_CONFIG_GLOBAL"], os.devnull)
            self.assertEqual(git_environment["PATH"], verify.sources._TRUSTED_SYSTEM_PATH)

            with mock.patch.dict(os.environ, ambient_git_environment, clear=False):
                verify.sources._require_clean_checkout(repository)
            source_venv_bin = repository / ".venv" / "bin"
            source_venv_bin.mkdir(parents=True)
            (source_venv_bin / "python").write_bytes(b"source toolchain")
            verify.sources._require_clean_checkout(repository, allow_source_venv=True)
            with self.assertRaisesRegex(SystemExit, "checkout contains ignored material"):
                verify.sources._require_clean_checkout(repository)

            lookalike = repository / ".venv-sibling"
            lookalike.mkdir()
            (lookalike / "python").write_bytes(b"lookalike toolchain")
            with self.assertRaisesRegex(SystemExit, "checkout contains ignored material"):
                verify.sources._require_clean_checkout(repository, allow_source_venv=True)
            (lookalike / "python").unlink()
            lookalike.rmdir()

            ignored_directory = repository / "__pycache__"
            ignored_directory.mkdir()
            (ignored_directory / "provider.pyc").write_bytes(b"ignored bytecode")

            with mock.patch.dict(os.environ, ambient_git_environment, clear=False):
                self.assertEqual(
                    verify.sources._git(
                        repository,
                        "status",
                        "--porcelain=v1",
                        "--untracked-files=all",
                    ),
                    "",
                )
                with self.assertRaisesRegex(
                    SystemExit,
                    "checkout contains ignored material",
                ):
                    verify.sources._require_clean_checkout(repository, allow_source_venv=True)

        for index_flag in ("--skip-worktree", "--assume-unchanged"):
            with self.subTest(index_flag=index_flag), tempfile.TemporaryDirectory() as tmpdir:
                repository = Path(tmpdir).resolve() / "candidate"
                repository.mkdir()
                _create_committed_repository(repository)
                _fixture_git(repository, "update-index", index_flag, "tracked.txt")
                (repository / "tracked.txt").write_text("hidden mutation\n", encoding="utf-8")
                self.assertEqual(
                    _fixture_git(
                        repository,
                        "status",
                        "--porcelain=v1",
                        "-z",
                        "--untracked-files=all",
                    ).stdout,
                    b"",
                )
                with self.assertRaisesRegex(SystemExit, "index flags"):
                    verify.sources._require_clean_checkout(repository)

        with tempfile.TemporaryDirectory() as tmpdir:
            repository = Path(tmpdir).resolve() / "candidate"
            repository.mkdir()
            _create_committed_repository(repository)
            (repository / "tracked.txt").write_text("staged mutation\n", encoding="utf-8")
            _fixture_git(repository, "add", "tracked.txt")
            with self.assertRaisesRegex(SystemExit, "index differs from HEAD"):
                verify.sources._require_clean_checkout(repository)

        with tempfile.TemporaryDirectory() as tmpdir:
            repository = Path(tmpdir).resolve() / "candidate"
            repository.mkdir()
            _create_committed_repository(repository)
            tracked = repository / "tracked.txt"
            original = tracked.read_bytes()
            outside = Path(tmpdir).resolve() / "outside.txt"
            outside.write_bytes(original)

            tracked.unlink()
            tracked.symlink_to(outside)
            with self.assertRaisesRegex(SystemExit, "tracked repository material"):
                verify.sources._require_clean_checkout(repository)
            tracked.unlink()
            tracked.write_bytes(original)
            tracked.chmod(0o644)

            hardlink = repository / ".git" / "tracked-hardlink"
            os.link(tracked, hardlink)
            with self.assertRaisesRegex(SystemExit, "unsafe identity"):
                verify.sources._require_clean_checkout(repository)
            hardlink.unlink()

            for mode in (0o600, 0o755):
                with self.subTest(mode=oct(mode)):
                    tracked.chmod(mode)
                    with self.assertRaisesRegex(SystemExit, "unsafe identity"):
                        verify.sources._require_clean_checkout(repository)
            tracked.chmod(0o644)
            verify.sources._require_clean_checkout(repository)

        with tempfile.TemporaryDirectory() as tmpdir:
            repository = Path(tmpdir).resolve() / "candidate"
            repository.mkdir()
            _create_committed_repository(repository)
            commit = (
                _fixture_git(
                    repository,
                    "rev-parse",
                    "--verify",
                    "HEAD^{commit}",
                )
                .stdout.decode("ascii")
                .strip()
            )
            git_directory = repository / ".git"
            for relative in (
                "commondir",
                "objects/info/alternates",
                "info/grafts",
                "refs/replace",
                "packed-refs",
            ):
                with self.subTest(persistent_authority=relative):
                    candidate = git_directory / relative
                    candidate.parent.mkdir(parents=True, exist_ok=True)
                    if relative == "refs/replace":
                        candidate.mkdir()
                    elif relative == "packed-refs":
                        candidate.write_text(
                            f"{commit} refs/replace/{commit}\n",
                            encoding="utf-8",
                        )
                    else:
                        candidate.write_text("private-redirection\n", encoding="utf-8")
                    with self.assertRaises(SystemExit):
                        verify.sources._require_clean_checkout(repository)
                    if candidate.is_dir():
                        candidate.rmdir()
                    else:
                        candidate.unlink()

            original_run = subprocess.run
            alternate_objects = Path(tmpdir).resolve() / "alternate-objects"
            alternate_objects.mkdir()
            for relative in (
                "commondir",
                "objects/info/alternates",
                "info/grafts",
                "refs/replace",
                "packed-refs",
            ):
                with self.subTest(transient_authority=relative):
                    candidate = git_directory / relative
                    returncodes: list[int] = []

                    def transient_authority(
                        *arguments,
                        _relative=relative,
                        _candidate=candidate,
                        _returncodes=returncodes,
                        **keywords,
                    ):
                        if _relative == "refs/replace":
                            _candidate.mkdir()
                        elif _relative == "packed-refs":
                            _candidate.write_text(
                                f"{commit} refs/tags/transient\n",
                                encoding="utf-8",
                            )
                        elif _relative == "commondir":
                            _candidate.write_text(".\n", encoding="utf-8")
                        elif _relative == "objects/info/alternates":
                            _candidate.write_text(
                                f"{alternate_objects}\n",
                                encoding="utf-8",
                            )
                        else:
                            _candidate.write_bytes(b"")
                        try:
                            completed = original_run(*arguments, **keywords)
                            _returncodes.append(completed.returncode)
                            return completed
                        finally:
                            if _candidate.is_dir():
                                _candidate.rmdir()
                            else:
                                _candidate.unlink()

                    with (
                        mock.patch.object(
                            verify.sources.subprocess,
                            "run",
                            side_effect=transient_authority,
                        ),
                        self.assertRaisesRegex(SystemExit, "trusted Git inspection failed"),
                    ):
                        verify.sources._require_clean_checkout(repository)
                    self.assertEqual(returncodes, [0])

            _fixture_git(
                repository,
                "-c",
                "user.name=Verifier Test",
                "-c",
                "user.email=verifier@example.invalid",
                "commit",
                "-q",
                "--allow-empty",
                "-m",
                "second fixture",
            )
            current_commit = (
                _fixture_git(
                    repository,
                    "rev-parse",
                    "--verify",
                    "HEAD^{commit}",
                )
                .stdout.decode("ascii")
                .strip()
            )
            in_place_mutations = (
                (
                    git_directory / "index",
                    lambda content: bytes([content[0] ^ 1]) + content[1:],
                ),
                (
                    git_directory / "HEAD",
                    lambda _content: f"{current_commit}\n".encode("ascii"),
                ),
                (
                    git_directory / "config",
                    lambda content: content + b"\n[verifier]\n\ttransient = true\n",
                ),
                (
                    git_directory / "refs" / "heads" / "main",
                    lambda _content: f"{commit}\n".encode("ascii"),
                ),
            )
            for candidate, mutate in in_place_mutations:
                with self.subTest(transient_in_place_authority=candidate.name):
                    original = candidate.read_bytes()
                    mutated = mutate(original)
                    self.assertNotEqual(mutated, original)
                    returncodes = []

                    def transient_in_place_authority(
                        *arguments,
                        _candidate=candidate,
                        _mutated=mutated,
                        _original=original,
                        _returncodes=returncodes,
                        **keywords,
                    ):
                        _candidate.write_bytes(_mutated)
                        try:
                            completed = original_run(*arguments, **keywords)
                            _returncodes.append(completed.returncode)
                            return completed
                        finally:
                            _candidate.write_bytes(_original)

                    with (
                        mock.patch.object(
                            verify.sources.subprocess,
                            "run",
                            side_effect=transient_in_place_authority,
                        ),
                        self.assertRaisesRegex(
                            SystemExit,
                            "trusted Git inspection failed",
                        ),
                    ):
                        verify.sources._git(repository, "rev-parse", "HEAD")
                    self.assertEqual(returncodes, [0])

            observed_timeout: list[int | None] = []

            def git_timeout(*arguments, **keywords):
                observed_timeout.append(keywords.get("timeout"))
                raise subprocess.TimeoutExpired(("private-command",), 99)

            with (
                mock.patch.object(verify.sources.subprocess, "run", side_effect=git_timeout),
                self.assertRaisesRegex(SystemExit, "trusted Git inspection failed") as caught,
            ):
                verify.sources._git(repository, "rev-parse", "HEAD")
            self.assertEqual(observed_timeout, [verify.sources._GIT_TIMEOUT_SECONDS])
            self.assertNotIn("private-command", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
