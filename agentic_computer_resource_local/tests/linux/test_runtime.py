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

    def test_each_native_envelope_retains_independent_principal_check(self):
        # Independent observations preserve the legacy pair even if the source
        # admission list changes; reading that list here would miss its removal.
        for version, build, release, kernel_build in (
            (
                (3, 14, 7, "final", 0),
                ("main", "Sep 19 2026 01:05:36"),
                "7.0.12-linuxkit",
                "#1 SMP PREEMPT Thu Aug 27 14:02:21 UTC 2026",
            ),
            (
                (3, 14, 8, "final", 0),
                ("main", "Oct 14 2026 01:05:37"),
                "7.0.14-linuxkit",
                "#1 SMP PREEMPT Sun Sep 20 16:14:09 UTC 2026",
            ),
        ):
            interpreter = ("cpython", version, build, "cpython-314-aarch64-linux-gnu", 0, 0)
            kernel = ("Linux", release, kernel_build, "aarch64")
            with self.subTest(interpreter=interpreter), self.host(interpreter, kernel) as principal:
                runtime._require_supported_host()
                principal.assert_called_once_with()

    def test_native_envelopes_do_not_admit_untested_cross_combinations(self):
        first, second = runtime._NATIVE_ENVELOPES
        for interpreter, kernel in ((first[0], second[1]), (second[0], first[1])):
            with self.subTest(interpreter=interpreter), self.host(interpreter, kernel) as principal:
                with self.assertRaises(runtime.LocalLinuxProviderUnavailableError):
                    runtime._require_supported_host()
                principal.assert_not_called()

    def test_changed_runtime_or_kernel_fails_before_contribution(self):
        interpreter, kernel = runtime._NATIVE_ENVELOPES[-1]
        changed_interpreters = (
            ("pypy", *interpreter[1:]),
            (interpreter[0], (3, 14, 9, "final", 0), *interpreter[2:]),
            (*interpreter[:2], ("main", "another build"), *interpreter[3:]),
            (*interpreter[:3], "cpython-314-x86_64-linux-gnu", *interpreter[4:]),
            (*interpreter[:4], 1, interpreter[5]),
            (*interpreter[:5], 1),
            (*interpreter[:4], False, interpreter[5]),
            list(interpreter),
        )
        changed_kernels = (
            ("Darwin", *kernel[1:]),
            (kernel[0], "7.0.15-linuxkit", *kernel[2:]),
            (*kernel[:2], "different kernel build", kernel[3]),
            (*kernel[:3], "x86_64"),
        )
        observations = [(changed, kernel) for changed in changed_interpreters]
        observations.extend((interpreter, changed) for changed in changed_kernels)
        for observed_interpreter, observed_kernel in observations:
            with (
                self.subTest(interpreter=observed_interpreter, kernel=observed_kernel),
                self.host(observed_interpreter, observed_kernel) as principal,
            ):
                registration = Registration()
                with self.assertRaises(runtime.LocalLinuxProviderUnavailableError):
                    runtime.register(registration)
                self.assertEqual(registration.calls, [])
                principal.assert_not_called()

    def test_principal_rejection_still_prevents_contribution(self):
        interpreter, kernel = runtime._NATIVE_ENVELOPES[-1]
        with self.host(interpreter, kernel) as principal:
            principal.side_effect = RuntimeError("private host diagnostic")
            registration = Registration()
            with self.assertRaises(runtime.LocalLinuxProviderUnavailableError) as raised:
                runtime.register(registration)
            self.assertEqual(str(raised.exception), "local Linux provider is unavailable")
            self.assertIsNone(raised.exception.__cause__)
            self.assertTrue(raised.exception.__suppress_context__)
            self.assertEqual(registration.calls, [])

    def test_launcher_drift_still_prevents_contribution(self):
        interpreter, kernel = runtime._NATIVE_ENVELOPES[-1]
        with (
            self.host(interpreter, kernel),
            patch(
                "branespace_computer_local_linux.launch._qualified_popen_launch_implementation",
                return_value=False,
            ),
        ):
            registration = Registration()
            with self.assertRaises(runtime.LocalLinuxProviderUnavailableError):
                runtime.register(registration)
            self.assertEqual(registration.calls, [])
