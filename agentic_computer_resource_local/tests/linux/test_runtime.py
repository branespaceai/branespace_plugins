from __future__ import annotations

import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

from branespace_computer_local_linux import runtime


class Registration:
    def __init__(self):
        self.calls = []

    def provide_capability(self, **kwargs):
        self.calls.append(("provider", kwargs))

    def declare_computer_resource_resolver(self, **kwargs):
        self.calls.append(("resolver", kwargs))

    def declare_provider_contract(self, **kwargs):
        self.calls.append(("contract", kwargs))


class LinuxRuntimeTests(unittest.TestCase):
    def test_wrong_platform_and_interpreter_fail_before_contribution(self):
        registration = Registration()
        for target in ("darwin", "win32"):
            with (
                patch.object(runtime.sys, "platform", target),
                self.assertRaises(runtime.LocalLinuxProviderUnavailableError),
            ):
                runtime.register(registration)
        with (
            patch.object(runtime.sys, "platform", "linux"),
            patch.object(runtime, "_observe_interpreter_identity", return_value=()),
            self.assertRaises(runtime.LocalLinuxProviderUnavailableError),
        ):
            runtime.register(registration)
        self.assertEqual(registration.calls, [])

    def test_exact_linux_tuple_and_contract_with_no_authority(self):
        registration = Registration()
        with (
            patch.object(runtime, "_require_supported_host"),
            patch(
                "branespace_computer_local_linux.launch._qualified_popen_launch_implementation",
                return_value=True,
            ),
        ):
            runtime.register(registration)
        self.assertEqual(
            [name for name, _ in registration.calls], ["provider", "resolver", "contract"]
        )
        for _, kwargs in registration.calls:
            self.assertEqual(
                kwargs["provider_id"], "ai.branespace.provider.computer.local_linux.current_user"
            )
        self.assertEqual(
            registration.calls[-1][1]["contract_id"], "computer.execute.trusted_host.posix_argv.v1"
        )
        self.assertTrue(callable(registration.calls[0][1]["handler"]))

    @contextmanager
    def host(self, interpreter, kernel):
        with (
            patch.object(runtime.sys, "platform", "linux"),
            patch.object(runtime.os, "name", "posix"),
            patch.object(runtime, "_observe_interpreter_identity", return_value=interpreter),
            patch.object(
                runtime.os,
                "uname",
                return_value=SimpleNamespace(
                    sysname=kernel[0], release=kernel[1], version=kernel[2], machine=kernel[3]
                ),
            ),
            patch.object(runtime, "observe_principal") as principal,
        ):
            yield principal

    def test_legacy_3147_checkpoint_remains_usable_only_with_its_original_native_pair(self):
        interpreter = (
            "cpython",
            (3, 14, 7, "final", 0),
            ("main", "Sep 19 2026 01:05:36"),
            "cpython-314-aarch64-linux-gnu",
            0,
            0,
        )
        kernel = (
            "Linux",
            "7.0.12-linuxkit",
            "#1 SMP PREEMPT Thu Aug 27 14:02:21 UTC 2026",
            "aarch64",
        )
        with (
            patch.object(runtime, "packaged_interpreter_matches", return_value=False) as packaged,
            patch.object(runtime, "process_primitives_available", return_value=True) as primitives,
        ):
            with self.host(interpreter, kernel) as principal:
                runtime._require_supported_host()
                principal.assert_called_once_with()
            packaged.assert_not_called()
            primitives.assert_called_once_with()
            for changed_interpreter, changed_kernel in (
                (interpreter, (kernel[0], "other", *kernel[2:])),
                (interpreter, (*kernel[:2], "other", kernel[3])),
                ((*interpreter[:2], ("main", "other"), *interpreter[3:]), kernel),
            ):
                with (
                    self.subTest(python=changed_interpreter, kernel=changed_kernel),
                    self.host(changed_interpreter, changed_kernel) as principal,
                    self.assertRaises(runtime.LocalLinuxProviderUnavailableError),
                ):
                    runtime._require_supported_host()
                principal.assert_not_called()

    def test_incomplete_platform_interpreter_principal_primitives_or_launcher_contribute_nothing(
        self,
    ):
        interpreter = (
            "cpython",
            (3, 14, 8, "final", 0),
            ("main", "build"),
            "cpython-314-x86_64-linux-gnu",
            0,
            0,
        )
        kernel = ("Linux", "a release", "a build", "x86_64")
        for observed, reported, binary, primitives, principal_error, launcher in (
            (list(interpreter), kernel, True, True, None, True),
            ((*interpreter[:4], False, 0), kernel, True, True, None, True),
            (interpreter, ("Darwin", *kernel[1:]), True, True, None, True),
            (interpreter, kernel, False, True, None, True),
            (interpreter, kernel, True, False, None, True),
            (interpreter, kernel, True, True, ValueError("private diagnostic"), True),
            (interpreter, kernel, True, True, None, False),
        ):
            registration = Registration()
            with (
                self.subTest(
                    observed=observed,
                    reported=reported,
                    binary=binary,
                    primitives=primitives,
                    principal=principal_error,
                    launcher=launcher,
                ),
                self.host(observed, reported) as principal,
                patch.object(runtime, "packaged_interpreter_matches", return_value=binary),
                patch.object(runtime, "process_primitives_available", return_value=primitives),
                patch(
                    "branespace_computer_local_linux.launch._qualified_popen_launch_implementation",
                    return_value=launcher,
                ),
                self.assertRaises(runtime.LocalLinuxProviderUnavailableError) as raised,
            ):
                principal.side_effect = principal_error
                runtime.register(registration)
            self.assertEqual(str(raised.exception), "local Linux provider is unavailable")
            self.assertIsNone(raised.exception.__cause__)
            self.assertEqual(registration.calls, [])

    def test_packaged_interpreter_uses_native_primitives_independent_of_kernel_release_or_build(
        self,
    ):
        interpreter = (
            "cpython",
            (3, 14, 8, "final", 0),
            ("main", "build"),
            "cpython-314-x86_64-linux-gnu",
            0,
            0,
        )
        for release, build in (
            ("7.0.0-31-generic", "#31~24.04.1-Ubuntu"),
            ("6.12.0-264.14.1.el10_3.x86_64", "#1 SMP PREEMPT_DYNAMIC"),
            ("6.12.0-289.el10.x86_64", "another build"),
            ("another-kernel-release", "another kernel build"),
        ):
            with (
                self.subTest(release=release),
                self.host(interpreter, ("Linux", release, build, "x86_64")) as principal,
                patch.object(
                    runtime, "packaged_interpreter_matches", return_value=True
                ) as packaged,
                patch.object(
                    runtime, "process_primitives_available", return_value=True
                ) as primitives,
            ):
                runtime._require_supported_host()
                packaged.assert_called_once_with(interpreter, "x86_64")
                primitives.assert_called_once_with()
                principal.assert_called_once_with()
