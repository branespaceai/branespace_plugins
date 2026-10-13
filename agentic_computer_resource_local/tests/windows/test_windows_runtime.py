"""Bounded registration and provider-owned declaration checks."""

import sys
import unittest
from unittest.mock import Mock, patch

from branespace_computer_local_windows import resources, runtime


class WindowsRuntimeTests(unittest.TestCase):
    def test_unexercised_host_or_interpreter_registers_nothing(self):
        for platform, operating_system, interpreter, native_host in (
            ("darwin", "posix", runtime._RND_INTERPRETER, runtime._RND_PLATFORM),
            ("win32", "nt", ("cpython", (3, 14, 7)), runtime._RND_PLATFORM),
            (
                "win32",
                "nt",
                runtime._RND_INTERPRETER,
                ("10.0.26100", "nt.26100.product.1", "x86_64"),
            ),
            (
                "win32",
                "nt",
                runtime._RND_INTERPRETER,
                ("10.0.26100", "nt.26100.product.3", "arm64"),
            ),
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
                runtime, "_observe_interpreter_identity", return_value=runtime._RND_INTERPRETER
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
