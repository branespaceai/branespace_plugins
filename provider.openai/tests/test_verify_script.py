from __future__ import annotations

import ast
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import ModuleType
from unittest import mock

PROVIDER_ROOT = Path(__file__).resolve().parents[1]
VERIFY_PATH = PROVIDER_ROOT / "scripts" / "verify.py"


def _load_verify_module() -> ModuleType:
    module_name = "provider_openai_verify_test_target"
    spec = importlib.util.spec_from_file_location(module_name, VERIFY_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError("could not load provider verifier")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _fixture_git(
    verify: ModuleType,
    root: Path,
    *arguments: str,
    input_bytes: bytes | None = None,
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        (
            verify.sources.trusted_git_executable(),
            "--literal-pathspecs",
            "-C",
            str(root),
            *arguments,
        ),
        check=True,
        input=b"" if input_bytes is None else input_bytes,
        capture_output=True,
        env=verify.sources.trusted_git_environment(),
        timeout=verify.sources.GIT_TIMEOUT_SECONDS,
    )


def _create_committed_repository(verify: ModuleType, root: Path) -> None:
    _fixture_git(verify, root, "init", "-q", "-b", "main")
    (root / ".gitignore").write_text(".venv/\n__pycache__/\n", encoding="utf-8")
    (root / "tracked.txt").write_text("tracked\n", encoding="utf-8")
    for name in (".gitignore", "tracked.txt"):
        (root / name).chmod(0o644)
    _fixture_git(verify, root, "add", ".gitignore", "tracked.txt")
    _fixture_git(
        verify,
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


def _exact_repository_inputs(
    verify: ModuleType,
    root: Path,
) -> tuple[dict[bytes, object], bytes, bytes]:
    commit = verify.sources.git_text(root, "rev-parse", "--verify", "HEAD^{commit}")
    return (
        verify.sources._head_tree(root, commit),
        verify.sources.git_bytes(root, "ls-files", "--stage", "-z"),
        verify.sources.git_bytes(root, "ls-files", "-v", "-z"),
    )


class VerifyScriptTests(unittest.TestCase):
    def test_runtime_shadow_modules_are_rejected(self) -> None:
        verify = _load_verify_module()
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary_directory:
            temporary_root = Path(temporary_directory).resolve(strict=True)
            provider_root = temporary_root / "provider"
            provider_root.mkdir()
            expected_paths = {
                "openai_provider": provider_root / "openai_provider" / "__init__.py",
                "openai_responses_tools": provider_root / "openai_responses_tools.py",
                "openai_structured_outputs": provider_root / "openai_structured_outputs.py",
                "branespace_openai_http_transport": (
                    provider_root / "branespace_openai_http_transport.py"
                ),
            }
            for path in expected_paths.values():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("# candidate\n", encoding="utf-8")

            modules = {}
            for module_name, path in expected_paths.items():
                module = ModuleType(module_name)
                module.__file__ = str(path)
                modules[module_name] = module
            runner_imports = ast.Module(
                body=[
                    node
                    for node in ast.parse(verify.TEST_RUNNER).body
                    if isinstance(node, ast.Import)
                ],
                type_ignores=[],
            )
            namespace = {"provider_root": provider_root}
            with mock.patch.dict(sys.modules, {"branespace": ModuleType("branespace"), **modules}):
                exec(compile(runner_imports, "<verifier-imports>", "exec"), namespace)
            exec(verify.RUNTIME_MODULE_ORIGIN_FENCE, namespace)

            for module_name, label in (
                ("openai_responses_tools", "native tools"),
                ("openai_structured_outputs", "structured output"),
            ):
                with self.subTest(module_name=module_name):
                    shadow_path = temporary_root / "shadow" / f"{module_name}.py"
                    shadow_path.parent.mkdir(exist_ok=True)
                    shadow_path.write_text("# shadow\n", encoding="utf-8")
                    shadow_module = ModuleType(module_name)
                    shadow_module.__file__ = str(shadow_path)
                    with (
                        mock.patch.dict(namespace, {module_name: shadow_module}),
                        self.assertRaisesRegex(
                            AssertionError,
                            f"OpenAI {label} import origin drifted",
                        ),
                    ):
                        exec(verify.RUNTIME_MODULE_ORIGIN_FENCE, namespace)

    def test_verifier_custody_and_exact_owned_suite_fence(self) -> None:
        verify = _load_verify_module()
        original_executable = Path(sys.executable).resolve(strict=True)
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary_directory:
            prefix = Path(temporary_directory) / "candidate-venv"
            binaries = prefix / "bin"
            binaries.mkdir(parents=True)
            invoked_python = binaries / "python"
            invoked_python.symlink_to(original_executable)
            expected_ruff = binaries / "ruff"
            expected_ruff.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            expected_ruff.chmod(0o755)

            with (
                mock.patch.object(sys, "executable", str(invoked_python)),
                mock.patch.object(sys, "prefix", str(prefix)),
            ):
                selected = verify.ruff_executable()

        self.assertEqual(selected, expected_ruff.resolve(strict=False))
        self.assertTrue(os.path.isabs(selected))
        self.assertEqual(verify.EXPECTED_TEST_COUNT, 197)

        def execute_test_result_fence(tests_run: int, **outcomes: int) -> None:
            result = mock.Mock(testsRun=tests_run)
            result.wasSuccessful.return_value = True
            counts = {
                "core_modules": 1,
                "errors": 0,
                "expected_failures": 0,
                "failures": 0,
                "skipped": 0,
                "tests_run": tests_run,
                "unexpected_successes": 0,
                **outcomes,
            }
            exec(
                verify.TEST_RESULT_FENCE,
                {
                    "counts": counts,
                    "expected_test_count": verify.EXPECTED_TEST_COUNT,
                    "result": result,
                },
            )

        execute_test_result_fence(verify.EXPECTED_TEST_COUNT)
        for drifted_count in (verify.EXPECTED_TEST_COUNT - 1, verify.EXPECTED_TEST_COUNT + 1):
            with (
                self.subTest(drifted_count=drifted_count),
                self.assertRaises(SystemExit),
            ):
                execute_test_result_fence(drifted_count)
        for name in ("errors", "expected_failures", "failures", "skipped", "unexpected_successes"):
            with self.subTest(outcome=name), self.assertRaises(SystemExit):
                execute_test_result_fence(verify.EXPECTED_TEST_COUNT, **{name: 1})

        sensitive_environment = {
            "ALL_PROXY": "http://private-proxy.invalid",
            "AWS_SECRET_ACCESS_KEY": "private-aws-value",
            "DYLD_INSERT_LIBRARIES": "/nonexistent/dyld-injection",
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": "/private/objects",
            "GIT_CONFIG_GLOBAL": "/private/gitconfig",
            "GIT_DIR": "/private/git-directory",
            "GIT_EXEC_PATH": "/private/git-exec",
            "HTTPS_PROXY": "http://private-proxy.invalid",
            "LD_PRELOAD": "/nonexistent/loader-injection",
            "OPENAI_API_KEY": "private-openai-value",
            "PATH": "/private/bin",
            "PYTHONHOME": "/private/python-home",
            "PYTHONPATH": "/private/python-path",
        }
        with tempfile.TemporaryDirectory(dir="/tmp") as temporary_directory:
            temporary_root = Path(temporary_directory).resolve()
            private_temp = temporary_root / "private-temp"
            private_temp.mkdir(mode=0o700)
            repository = temporary_root / "candidate"
            repository.mkdir()
            prior_umask = os.umask(0o077)
            try:
                _create_committed_repository(verify, repository)
            finally:
                os.umask(prior_umask)
            fake_bin = temporary_root / "fake-bin"
            fake_bin.mkdir()
            fake_git = fake_bin / "git"
            fake_git.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
            fake_git.chmod(0o755)
            sensitive_environment["PATH"] = str(fake_bin)

            with mock.patch.dict(os.environ, sensitive_environment, clear=True):
                child_environment = verify.controlled_environment(private_temp)
                git_environment = verify.sources.trusted_git_environment()
                verify.sources.repository_state(repository)

            self.assertEqual(
                child_environment,
                {
                    "LANG": "C",
                    "LC_ALL": "C",
                    "PATH": verify.sources.TRUSTED_SYSTEM_PATH,
                    "PYTHONDONTWRITEBYTECODE": "1",
                    "PYTHONHASHSEED": "0",
                    "PYTHONNOUSERSITE": "1",
                    "TMPDIR": str(private_temp),
                },
            )
            self.assertEqual(git_environment["GIT_CONFIG_GLOBAL"], os.devnull)
            self.assertEqual(git_environment["PATH"], verify.sources.TRUSTED_SYSTEM_PATH)
            self.assertTrue((set(sensitive_environment) - {"PATH"}).isdisjoint(child_environment))
            self.assertNotIn(str(fake_bin), child_environment.values())
            self.assertTrue(
                {
                    "ALL_PROXY",
                    "AWS_SECRET_ACCESS_KEY",
                    "DYLD_INSERT_LIBRARIES",
                    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
                    "GIT_DIR",
                    "GIT_EXEC_PATH",
                    "HTTPS_PROXY",
                    "LD_PRELOAD",
                    "OPENAI_API_KEY",
                    "PYTHONHOME",
                    "PYTHONPATH",
                }.isdisjoint(git_environment)
            )
            _fixture_git(verify, repository, "pack-refs", "--all")
            verify.sources.repository_state(repository)
            core_venv = repository / ".venv"
            (core_venv / "bin").mkdir(parents=True)
            (core_venv / "bin" / "python").write_bytes(b"source interpreter")
            with self.assertRaisesRegex(
                verify.sources.VerificationError,
                "forbidden ignored material",
            ):
                verify.sources.repository_state(repository)
            verify.sources.repository_state(repository, allow_source_core_venv=True)
            ignored_directory = repository / "__pycache__"
            ignored_directory.mkdir()
            (ignored_directory / "provider.pyc").write_bytes(b"ignored bytecode")
            with self.assertRaisesRegex(
                verify.sources.VerificationError,
                "forbidden ignored material",
            ):
                verify.sources.repository_state(repository, allow_source_core_venv=True)

        self.assertEqual(
            (
                verify.sources.GIT_TIMEOUT_SECONDS,
                verify.TEST_TIMEOUT_SECONDS,
                verify.RUFF_TIMEOUT_SECONDS,
                verify.PROCESS_CLEANUP_TIMEOUT_SECONDS,
                verify.OUTER_GATE_TIMEOUT_SECONDS,
            ),
            (5, 900, 60, 5, 1800),
        )
        self.assertLess(
            verify.SOURCE_VERIFIER_TIMEOUT_BUDGET_SECONDS,
            verify.OUTER_GATE_TIMEOUT_SECONDS,
        )
        self.assertEqual(
            (
                verify.SOURCE_GIT_CALL_BUDGET,
                verify.SOURCE_VERIFIER_TIMEOUT_BUDGET_SECONDS,
            ),
            (46, 1265),
        )
        process = mock.Mock(pid=4242)
        process.wait.side_effect = (
            subprocess.TimeoutExpired(("private-command",), 1),
            -9,
        )
        with (
            mock.patch.object(verify.subprocess, "Popen", return_value=process) as popen,
            mock.patch.object(verify.os, "killpg") as killpg,
            mock.patch.object(verify, "_process_group_exists", return_value=False),
            self.assertRaisesRegex(
                verify.sources.VerificationError, "private phase timed out"
            ) as caught,
        ):
            verify.run_checked(
                ("private-command", "private-secret"),
                environment={"PATH": verify.sources.TRUSTED_SYSTEM_PATH},
                timeout=1,
                label="private phase",
            )
        self.assertNotIn("private-secret", str(caught.exception))
        self.assertTrue(popen.call_args.kwargs["start_new_session"])
        self.assertEqual(popen.call_args.kwargs["stdin"], subprocess.DEVNULL)
        killpg.assert_called_once_with(4242, verify.signal.SIGKILL)

        escaped_descendant = mock.Mock(pid=4343)
        escaped_descendant.wait.return_value = 0
        with (
            mock.patch.object(
                verify.subprocess,
                "Popen",
                return_value=escaped_descendant,
            ),
            mock.patch.object(verify.os, "killpg") as killpg,
            mock.patch.object(
                verify,
                "_process_group_exists",
                side_effect=(True, False),
            ),
            self.assertRaisesRegex(
                verify.sources.VerificationError,
                "left a descendant process",
            ),
        ):
            verify.run_checked(
                ("private-command",),
                environment={"PATH": verify.sources.TRUSTED_SYSTEM_PATH},
                timeout=1,
                label="private phase",
            )
        killpg.assert_called_once_with(4343, verify.signal.SIGKILL)

        for index_flag in ("--skip-worktree", "--assume-unchanged"):
            with self.subTest(index_flag=index_flag), tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir).resolve() / "candidate"
                root.mkdir()
                _create_committed_repository(verify, root)
                _fixture_git(verify, root, "update-index", index_flag, "tracked.txt")
                (root / "tracked.txt").write_text("hidden mutation\n", encoding="utf-8")
                status = _fixture_git(
                    verify,
                    root,
                    "status",
                    "--porcelain=v1",
                    "-z",
                )
                self.assertEqual(status.stdout, b"")
                with self.assertRaises(verify.sources.VerificationError):
                    verify.sources.repository_state(root)

        for staged_kind in ("object", "mode"):
            with self.subTest(staged_kind=staged_kind), tempfile.TemporaryDirectory() as tmpdir:
                root = Path(tmpdir).resolve() / "candidate"
                root.mkdir()
                _create_committed_repository(verify, root)
                if staged_kind == "object":
                    object_id = _fixture_git(
                        verify,
                        root,
                        "hash-object",
                        "-w",
                        "--stdin",
                        input_bytes=b"staged mutation\n",
                    ).stdout.strip()
                    _fixture_git(
                        verify,
                        root,
                        "update-index",
                        "--cacheinfo",
                        "100644",
                        object_id.decode("ascii"),
                        "tracked.txt",
                    )
                else:
                    _fixture_git(verify, root, "update-index", "--chmod=+x", "tracked.txt")
                head, index, flags = _exact_repository_inputs(verify, root)
                commit = verify.sources.git_text(root, "rev-parse", "HEAD")
                head = verify.sources._head_tree(root, commit)
                with self.assertRaisesRegex(
                    verify.sources.VerificationError,
                    "repository index differs from HEAD",
                ):
                    verify.sources._tracked_digest(root, head=head, index=index, flags=flags)

        for drift_kind in ("symlink", "hardlink", "mode"):
            with self.subTest(drift_kind=drift_kind), tempfile.TemporaryDirectory() as tmpdir:
                temporary_root = Path(tmpdir).resolve()
                root = temporary_root / "candidate"
                root.mkdir()
                _create_committed_repository(verify, root)
                head, index, flags = _exact_repository_inputs(verify, root)
                tracked = root / "tracked.txt"
                if drift_kind == "symlink":
                    tracked.unlink()
                    tracked.symlink_to(".gitignore")
                elif drift_kind == "hardlink":
                    source = temporary_root / "hardlink-source"
                    source.write_text("tracked\n", encoding="utf-8")
                    source.chmod(0o644)
                    tracked.unlink()
                    os.link(source, tracked)
                else:
                    tracked.chmod(0o755)
                with self.assertRaises(verify.sources.VerificationError):
                    verify.sources._tracked_digest(root, head=head, index=index, flags=flags)

        redirections = (
            ("commondir", b".\n", False),
            ("objects/info/alternates", b"", False),
            ("info/grafts", b"", False),
            ("refs/replace", b"", True),
            ("packed-refs", b"0" * 40 + b" refs/replace/private\n", False),
        )
        for relative, payload, is_directory in redirections:
            with self.subTest(persistent=relative), tempfile.TemporaryDirectory() as tmpdir:
                temporary_root = Path(tmpdir).resolve()
                root = temporary_root / "candidate"
                root.mkdir()
                _create_committed_repository(verify, root)
                candidate = root / ".git" / relative
                if relative == "objects/info/alternates":
                    alternate = temporary_root / "alternate-objects"
                    alternate.mkdir()
                    payload = f"{alternate}\n".encode()
                if is_directory:
                    candidate.mkdir()
                else:
                    candidate.write_bytes(payload)
                with self.assertRaises(verify.sources.VerificationError):
                    verify.sources.git_object_authority_snapshot(root)

        real_run = subprocess.run
        for relative, payload, is_directory in redirections:
            with self.subTest(transient=relative), tempfile.TemporaryDirectory() as tmpdir:
                temporary_root = Path(tmpdir).resolve()
                root = temporary_root / "candidate"
                root.mkdir()
                _create_committed_repository(verify, root)
                candidate = root / ".git" / relative
                if relative == "objects/info/alternates":
                    alternate = temporary_root / "alternate-objects"
                    alternate.mkdir()
                    payload = f"{alternate}\n".encode()
                returncodes: list[int] = []

                def raced_run(
                    *args: object,
                    _candidate: Path = candidate,
                    _is_directory: bool = is_directory,
                    _payload: bytes = payload,
                    _returncodes: list[int] = returncodes,
                    **kwargs: object,
                ) -> object:
                    if _is_directory:
                        _candidate.mkdir()
                    else:
                        _candidate.write_bytes(_payload)
                    try:
                        completed = real_run(*args, **kwargs)
                        _returncodes.append(completed.returncode)
                        return completed
                    finally:
                        if _is_directory:
                            _candidate.rmdir()
                        else:
                            _candidate.unlink()

                with (
                    mock.patch.object(verify.sources.subprocess, "run", side_effect=raced_run),
                    self.assertRaises(verify.sources.VerificationError),
                ):
                    verify.sources.git_text(root, "rev-parse", "HEAD")
                self.assertEqual(returncodes, [0])

        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir).resolve() / "candidate"
            root.mkdir()
            _create_committed_repository(verify, root)
            timeout = subprocess.TimeoutExpired(
                ("private-command", "private-secret"),
                verify.sources.GIT_TIMEOUT_SECONDS,
                output=b"private-output",
                stderr=b"private-error",
            )
            with (
                mock.patch.object(verify.sources.subprocess, "run", side_effect=timeout) as run,
                self.assertRaisesRegex(
                    verify.sources.VerificationError,
                    "trusted Git inspection could not run",
                ) as caught,
            ):
                verify.sources.git_text(root, "rev-parse", "HEAD")
            self.assertEqual(run.call_args.kwargs["timeout"], verify.sources.GIT_TIMEOUT_SECONDS)
            for sensitive in ("private-command", "private-secret", "private-output"):
                self.assertNotIn(sensitive, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
