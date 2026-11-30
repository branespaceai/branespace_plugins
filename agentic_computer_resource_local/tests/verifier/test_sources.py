from __future__ import annotations

import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from support import system_compiler

from verifier.support import load_verify_module


class VerifySourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.verify = load_verify_module()

    def test_git_verification_ignores_ambient_repository_and_executable_overrides(
        self,
    ) -> None:
        with (
            self.verify.sources._private_verifier_temp_root() as verifier_temp,
            tempfile.TemporaryDirectory() as directory,
        ):
            temporary_root = Path(directory).resolve()
            # macOS children inherit their parent directory's group, including Git metadata.
            os.chown(temporary_root, -1, os.getgid())
            fake_bin = temporary_root / "bin"
            fake_bin.mkdir()
            marker = temporary_root / "fake-git-ran"
            fake_git = fake_bin / "git"
            fake_git.write_text(
                f"#!/bin/sh\nprintf fake > {marker}\n",
                encoding="utf-8",
            )
            fake_git.chmod(0o755)
            fake_git_directory = temporary_root / "hostile-git-dir"
            fake_git_directory.mkdir()
            hostile_environment = {
                "DYLD_INSERT_LIBRARIES": os.fspath(temporary_root / "hostile.dylib"),
                "GIT_ALTERNATE_OBJECT_DIRECTORIES": os.fspath(temporary_root / "objects"),
                "GIT_CONFIG_COUNT": "1",
                "GIT_CONFIG_KEY_0": "alias.rev-parse",
                "GIT_CONFIG_VALUE_0": "!false",
                "GIT_DIR": os.fspath(fake_git_directory),
                "GIT_EXEC_PATH": os.fspath(fake_bin),
                "GIT_INDEX_FILE": os.fspath(temporary_root / "index"),
                "GIT_OBJECT_DIRECTORY": os.fspath(temporary_root / "objects"),
                "GIT_WORK_TREE": os.fspath(temporary_root),
                "LD_PRELOAD": os.fspath(temporary_root / "hostile.so"),
                "PATH": os.fspath(fake_bin),
            }
            real_run = self.verify.subprocess.run

            def initialize_repository(root: Path) -> None:
                completed = real_run(
                    ("/usr/bin/git", "init", "--quiet", os.fspath(root)),
                    check=False,
                    capture_output=True,
                    env=self.verify.sources._closed_git_environment(verifier_temp),
                    stdin=subprocess.DEVNULL,
                    timeout=self.verify.sources.GIT_INVOCATION_TIMEOUT_SECONDS,
                )
                self.assertEqual(0, completed.returncode, completed.stderr)

            repository_root = temporary_root / "source"
            initialize_repository(repository_root)
            with (
                patch.dict(self.verify.os.environ, hostile_environment, clear=False),
                patch.object(self.verify.subprocess, "run", wraps=real_run) as run,
            ):
                output = self.verify.sources._run_git(
                    repository_root,
                    "rev-parse",
                    "--is-inside-work-tree",
                    temporary_root=verifier_temp,
                )
            self.assertEqual(b"true\n", output)
            self.assertFalse(marker.exists())
            command = run.call_args.args[0]
            self.assertEqual("/usr/bin/git", command[0])
            self.assertEqual(
                self.verify.sources.SYSTEM_GIT_ARGUMENTS,
                command[1 : 1 + len(self.verify.sources.SYSTEM_GIT_ARGUMENTS)],
            )
            self.assertEqual(
                self.verify.sources._closed_git_environment(verifier_temp),
                run.call_args.kwargs["env"],
            )
            self.assertEqual(
                self.verify.sources.GIT_INVOCATION_TIMEOUT_SECONDS,
                run.call_args.kwargs["timeout"],
            )
            for name, value in hostile_environment.items():
                self.assertNotEqual(value, run.call_args.kwargs["env"].get(name))

            hostile_compile_environment = {
                **hostile_environment,
                "CC": os.fspath(fake_git),
                "CFLAGS": "-include /private/hostile.h",
                "CPATH": os.fspath(temporary_root),
                "DEVELOPER_DIR": os.fspath(temporary_root),
                "SDKROOT": os.fspath(temporary_root),
                "TOOLCHAINS": "hostile",
                self.verify.VERIFIER_TEMP_ROOT_ENV: os.fspath(verifier_temp.path),
            }
            with (
                patch.dict(os.environ, hostile_compile_environment, clear=False),
                patch.object(
                    system_compiler.subprocess,
                    "run",
                    return_value=SimpleNamespace(returncode=0, stdout="", stderr=""),
                ) as compile_run,
            ):
                system_compiler.run_system_compiler(("--version",))
                expected_compile_environment = system_compiler.closed_compile_environment()
                verifier_compile_environment = self.verify.sources._closed_compile_environment(
                    verifier_temp
                )
            compile_command = compile_run.call_args.args[0]
            self.assertEqual("/usr/bin/cc", compile_command[0])
            self.assertEqual(
                expected_compile_environment,
                compile_run.call_args.kwargs["env"],
            )
            self.assertEqual("/", compile_run.call_args.kwargs["cwd"])
            self.assertEqual(120, compile_run.call_args.kwargs["timeout"])
            self.assertEqual(
                expected_compile_environment,
                verifier_compile_environment,
            )
            for name, value in hostile_compile_environment.items():
                self.assertNotEqual(value, compile_run.call_args.kwargs["env"].get(name))

            valid_root = temporary_root / "valid"
            initialize_repository(valid_root)
            boundary = self.verify.sources._git_repository_boundary_snapshot(valid_root)
            self.assertIsNone(boundary.packed_refs)
            self.assertEqual(
                (
                    ".",
                    ".git",
                    ".git/objects",
                    ".git/objects/info",
                    ".git/info",
                    ".git/refs",
                ),
                tuple(relative for relative, _identity in boundary.directories),
            )

            gitfile_root = temporary_root / "gitfile"
            gitfile_root.mkdir()
            (gitfile_root / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
            symlink_root = temporary_root / "symlink"
            symlink_root.mkdir()
            symlink_target = temporary_root / "symlink-target"
            symlink_target.mkdir()
            (symlink_root / ".git").symlink_to(symlink_target, target_is_directory=True)
            redirect_cases = {
                "alternates": Path("objects/info/alternates"),
                "commondir": Path("commondir"),
                "grafts": Path("info/grafts"),
                "gitdir": Path("gitdir"),
                "replace": Path("refs/replace"),
            }
            invalid_roots = [gitfile_root, symlink_root]
            for name, relative in redirect_cases.items():
                root = temporary_root / name
                initialize_repository(root)
                redirect = root / ".git" / relative
                redirect.parent.mkdir(parents=True, exist_ok=True)
                redirect.write_bytes(b"redirect")
                invalid_roots.append(root)
            packed_root = temporary_root / "packed"
            initialize_repository(packed_root)
            packed_git = packed_root / ".git"
            (packed_git / "packed-refs").write_bytes(
                b"0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f0f refs/replace/"
                b"1111111111111111111111111111111111111111\n"
            )
            invalid_roots.append(packed_root)
            for root in invalid_roots:
                with (
                    self.subTest(root=root.name),
                    self.assertRaises(self.verify.sources.VerificationError),
                ):
                    self.verify.sources._git_repository_boundary_snapshot(root)

            transient_redirects = (
                (Path("objects/info/alternates"), "file"),
                (Path("commondir"), "file"),
                (Path("info/grafts"), "file"),
                (Path("gitdir"), "file"),
                (Path("refs/replace"), "directory"),
                (Path("packed-refs"), "file"),
            )
            for index, (relative, kind) in enumerate(transient_redirects):
                with self.subTest(transient=relative.as_posix()):
                    root = temporary_root / f"transient-{index}"
                    initialize_repository(root)
                    redirect = root / ".git" / relative

                    def run_then_create_and_delete_redirect(
                        *args,
                        target: Path = redirect,
                        target_kind: str = kind,
                        **kwargs,
                    ):
                        completed = real_run(*args, **kwargs)
                        if target_kind == "directory":
                            target.mkdir()
                            target.rmdir()
                        else:
                            target.write_bytes(b"transient redirect\n")
                            target.unlink()
                        return completed

                    with (
                        patch.object(
                            self.verify.subprocess,
                            "run",
                            side_effect=run_then_create_and_delete_redirect,
                        ),
                        self.assertRaisesRegex(
                            self.verify.sources.VerificationError,
                            "Git verification failed",
                        ),
                    ):
                        self.verify.sources._run_git(
                            root,
                            "rev-parse",
                            "--is-inside-work-tree",
                            temporary_root=verifier_temp,
                        )
