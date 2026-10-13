from __future__ import annotations

import unittest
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
