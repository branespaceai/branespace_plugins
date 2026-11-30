"""Bounded registration and provider-owned declaration checks."""

import sys
import unittest
from unittest.mock import Mock, patch

from branespace_computer_local_windows import resources, runtime


class WindowsRuntimeTests(unittest.TestCase):
    def test_selected_windows_builds_use_the_same_x64_interpreter(self):
        for host in (
            ("10.0.26100", "nt.26100.product.3", "x86_64"),
            ("10.0.26300", "nt.26300.product.1", "x86_64"),
            ("10.0.26300", "nt.26300.product.1", "arm64"),
        ):
            with (
                self.subTest(host=host),
                patch.object(runtime.sys, "platform", "win32"),
                patch.object(runtime.os, "name", "nt"),
                patch.object(
                    runtime,
                    "_observe_interpreter_identity",
                    return_value=runtime._SUPPORTED_INTERPRETER,
                ),
                patch.object(runtime, "observe_native_host", return_value=(*host, "revision")),
            ):
                context = Mock()
                runtime.register(context)
                context.provide_capability.assert_called_once()
                context.declare_computer_resource_resolver.assert_called_once()
                context.declare_provider_contract.assert_called_once()

    def test_unexercised_host_or_interpreter_registers_nothing(self):
        x64 = runtime._SUPPORTED_INTERPRETER
        server = ("10.0.26100", "nt.26100.product.3", "x86_64")
        client_arm = ("10.0.26300", "nt.26300.product.1", "arm64")
        for platform, operating_system, interpreter, native_host in (
            ("darwin", "posix", x64, server),
            ("win32", "nt", ("cpython", (3, 14, 7)), server),
            ("win32", "nt", x64, ("10.0.26100", "nt.26100.product.1", "x86_64")),
            ("win32", "nt", x64, ("10.0.26100", "nt.26100.product.3", "arm64")),
            ("win32", "nt", x64, ("10.0.26300", "nt.26300.product.3", "x86_64")),
            ("win32", "nt", x64, ("10.0.26301", "nt.26301.product.1", "x86_64")),
            ("win32", "nt", (*x64[:3], "cp314-win_arm64", *x64[4:]), client_arm),
        ):
            context = Mock()
            with (
                self.subTest(platform=platform, host=native_host),
                patch.object(runtime.sys, "platform", platform),
                patch.object(runtime.os, "name", operating_system),
                patch.object(runtime, "_observe_interpreter_identity", return_value=interpreter),
                patch.object(
                    runtime, "observe_native_host", return_value=(*native_host, "revision")
                ),
                self.assertRaises(runtime.LocalWindowsProviderUnavailableError) as caught,
            ):
                runtime.register(context)
            self.assertEqual(context.mock_calls, [])
            self.assertIsNone(caught.exception.__context__)

    def test_native_probe_failure_has_no_raw_exception_context_or_registration(self):
        context = Mock()
        with (
            patch.object(runtime.sys, "platform", "win32"),
            patch.object(runtime.os, "name", "nt"),
            patch.object(
                runtime,
                "_observe_interpreter_identity",
                return_value=runtime._SUPPORTED_INTERPRETER,
            ),
            patch.object(
                runtime, "observe_native_host", side_effect=OSError("private SID and path")
            ),
            self.assertRaises(runtime.LocalWindowsProviderUnavailableError) as caught,
        ):
            runtime.register(context)
        self.assertEqual(context.mock_calls, [])
        self.assertIsNone(caught.exception.__context__)
        self.assertNotIn("private", str(caught.exception))

    @unittest.skipUnless(sys.platform == "win32", "native Windows declaration required")
    def test_native_declaration_matches_independent_core_host_facts(self):
        from branespace.app.runtime.computer.host import resolve_local_computer_host_facts

        runtime._require_supported_host()
        facts = resolve_local_computer_host_facts()
        declaration = resources.resolve_local_windows_current_user_resource()
        self.assertEqual(
            (declaration.platform_release, declaration.platform_build, declaration.architecture),
            (facts.platform_release, facts.platform_build, facts.architecture),
        )
        self.assertEqual(declaration.principal_class, "current_user")
        self.assertEqual(declaration.containment, "none")
        self.assertNotEqual(declaration.provider_principal_revision, facts.host_principal_revision)
        self.assertEqual(declaration, resources.resolve_local_windows_current_user_resource())
