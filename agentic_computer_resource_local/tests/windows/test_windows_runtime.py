"""Verify ordinary Windows registration and its process-free capability probe."""

import ctypes
import sys
import unittest
from unittest.mock import Mock, patch

from branespace_computer_local_windows import native, principal, resources, runtime

_X64_ABI = ("cpython", (3, 14), "final", "cp314-win_amd64", 0, 0)
_ARM_ABI = (*_X64_ABI[:3], "cp314-win_arm64", 0, 0)


class WindowsRuntimeTests(unittest.TestCase):
    def test_registration_checks_the_same_token_and_keeps_transient_ids_out_of_identity(self):
        account = {"user": "synthetic", "groups": (("S-1-5-4", 7),)}
        api = Mock()
        api.platform.return_value = ("10.0.26100", "nt.26100.product.1", "x86_64")
        api.principal.side_effect = [
            (token, account) for token in (b"A", b"A", b"B", b"B", b"B", b"C")
        ]
        with (
            patch.object(principal.sys, "platform", "win32"),
            patch.object(principal, "_WindowsHostApi", return_value=api),
        ):
            self.assertEqual(principal.observe_native_host(), principal.observe_native_host())
            with self.assertRaises(principal.WindowsNativeUnavailable):
                principal.observe_native_host()

    def test_ordinary_interactive_token_and_limits_of_filtered_membership(self):
        user, admin, interactive = "S-1-5-21-111-1001", "S-1-5-32-544", "S-1-5-4"

        def admitted(
            elevation=3,
            identity=user,
            session=1,
            admin_flags=16,
            logon=interactive,
            flags=7,
            extra=(),
        ):
            groups = ((admin, admin_flags), (logon, flags), *extra)
            return principal._ordinary_token(elevation, identity, session, groups)

        self.assertTrue(admitted())
        self.assertTrue(admitted(admin_flags=17))
        self.assertTrue(principal._ordinary_token(1, user, 1, (("S-1-5-32-545", 7),)))
        for kwargs in (
            {"elevation": 2},
            {"elevation": 1},
            {"elevation": 0},
            {"session": 0},
            {"session": 0xFFFFFFFF},
            {"flags": 16},
            {"admin_flags": 7},
            {"admin_flags": 0},
            {"admin_flags": 20},
            {"admin_flags": 24},
            {"identity": "S-1-5-80-123"},
            {"identity": "S-1-5-82-123"},
            {"logon": "S-1-5-2"},
            {"extra": (("S-1-5-3", 7),)},
            {"extra": (("S-1-5-6", 7),)},
        ):
            with self.subTest(case=kwargs):
                self.assertFalse(admitted(**kwargs))

    def test_synthetic_windows_feature_builds_register_after_abi_token_and_primitive_checks(self):
        for build, role, architecture, abi in (
            (26100, 3, "x86_64", _X64_ABI),
            (26300, 1, "x86_64", _X64_ABI),
            (26300, 1, "arm64", _X64_ABI),
            (26200, 1, "x86_64", _X64_ABI),
            (28000, 1, "arm64", _ARM_ABI),
        ):
            context = Mock()
            native_facts = (f"10.0.{build}", f"nt.{build}.product.{role}", architecture, "revision")
            with (
                self.subTest(build=build, role=role, architecture=architecture, abi=abi),
                patch.object(runtime.sys, "platform", "win32"),
                patch.object(runtime.os, "name", "nt"),
                patch.object(runtime, "_observe_interpreter_identity", return_value=abi),
                patch.object(runtime, "observe_native_host", return_value=native_facts),
                patch.object(
                    runtime,
                    "check_launch_primitives",
                    side_effect=lambda context=context: self.assertEqual(context.mock_calls, []),
                ) as primitives,
            ):
                runtime.register(context)
            primitives.assert_called_once_with()
            context.provide_capability.assert_called_once()
            context.declare_computer_resource_resolver.assert_called_once()
            context.declare_provider_contract.assert_called_once()

    def test_unavailable_platform_or_incompatible_interpreter_registers_nothing(self):
        for operating_system, platform, implementation, version, level, abi, debug, gil, host in (
            ("posix", "darwin", *_X64_ABI, "x86_64"),
            ("nt", "win32", "pypy", *_X64_ABI[1:], "x86_64"),
            ("nt", "win32", "cpython", (3, 15), *_X64_ABI[2:], "x86_64"),
            ("nt", "win32", "cpython", (3, 14), "candidate", *_X64_ABI[3:], "x86_64"),
            ("nt", "win32", *_X64_ABI[:4], 1, 0, "x86_64"),
            ("nt", "win32", *_X64_ABI[:4], 0, 1, "x86_64"),
            ("nt", "win32", *_X64_ABI[:4], None, None, "x86_64"),
            ("nt", "win32", *_X64_ABI[:3], "cp314-win32", 0, 0, "x86_64"),
            ("nt", "win32", *_ARM_ABI, "x86_64"),
            ("nt", "win32", *_X64_ABI, "unknown"),
        ):
            context = Mock()
            interpreter = implementation, version, level, abi, debug, gil
            with (
                self.subTest(platform=platform, interpreter=interpreter, host=host),
                patch.object(runtime.sys, "platform", platform),
                patch.object(runtime.os, "name", operating_system),
                patch.object(runtime, "_observe_interpreter_identity", return_value=interpreter),
                patch.object(
                    runtime,
                    "observe_native_host",
                    return_value=("10.0.26100", "nt.26100.product.3", host, "rev"),
                ),
                patch.object(runtime, "check_launch_primitives") as primitives,
                self.assertRaises(runtime.LocalWindowsProviderUnavailableError) as caught,
            ):
                runtime.register(context)
            self.assertEqual(context.mock_calls, [])
            self.assertIsNone(caught.exception.__context__)
            primitives.assert_not_called()

    def test_missing_principal_or_native_primitive_has_no_registration_or_exception_context(self):
        for source in ("principal", "primitives"):
            context = Mock()
            with (
                self.subTest(source=source),
                patch.object(runtime.sys, "platform", "win32"),
                patch.object(runtime.os, "name", "nt"),
                patch.object(runtime, "_observe_interpreter_identity", return_value=_X64_ABI),
                patch.object(
                    runtime,
                    "observe_native_host",
                    return_value=("10.0.26100", "nt.26100.product.3", "x86_64", "rev"),
                ) as observe,
                patch.object(runtime, "check_launch_primitives") as primitives,
                self.assertRaises(runtime.LocalWindowsProviderUnavailableError) as caught,
            ):
                failing = observe if source == "principal" else primitives
                failing.side_effect = OSError("private diagnostic detail")
                runtime.register(context)
            if source == "principal":
                primitives.assert_not_called()
            self.assertEqual(context.mock_calls, [])
            self.assertIsNone(caught.exception.__context__)
            self.assertNotIn("private", str(caught.exception))

    def test_native_platform_observer_refuses_unsupported_role_and_machine(self):
        for os_major, platform, role, process, machine in (
            (10, 2, 2, 0, 0x8664),
            (10, 2, 3, 0x14C, 0x8664),
            (10, 2, 1, 0, 0x14C),
            (10, 1, 1, 0, 0x8664),
            (6, 2, 1, 0, 0x8664),
        ):
            api = object.__new__(principal._WindowsHostApi)
            api.nt, api.kernel = Mock(), Mock()

            def version(target, fields=(os_major, platform, role)):
                value = ctypes.cast(target, ctypes.POINTER(principal._Version)).contents
                value.major, value.platform, value.product_type = fields
                return 0

            def machines(_handle, process_machine, native_machine, values=(process, machine)):
                ctypes.cast(process_machine, ctypes.POINTER(ctypes.c_ushort))[0] = values[0]
                ctypes.cast(native_machine, ctypes.POINTER(ctypes.c_ushort))[0] = values[1]
                return 1

            api.nt.RtlGetVersion.side_effect = version
            api.kernel.IsWow64Process2.side_effect = machines
            with (
                self.subTest(os_major=os_major, role=role, process=process, machine=machine),
                self.assertRaises(principal.WindowsNativeUnavailable),
            ):
                api.platform()

    @unittest.skipUnless(sys.platform == "win32", "native Windows handles required")
    def test_native_registration_verifies_private_attributes_without_process_and_closes_handles(
        self,
    ):
        for rejected_attribute in (None, 0x20002, 0x2000D):
            context = Mock()
            api = native.NativeApi()
            update = api.update_attributes

            def update_or_refuse(
                buffer,
                flags,
                key,
                value,
                size,
                prior,
                returned,
                *,
                refuse=rejected_attribute,
                apply=update,
            ):
                if key == refuse:
                    return 0
                return apply(buffer, flags, key, value, size, prior, returned)

            with (
                self.subTest(rejected_attribute=rejected_attribute),
                patch.object(native, "NativeApi", return_value=api),
                patch.object(api, "create_process") as create,
                patch.object(api, "update_attributes", side_effect=update_or_refuse) as attributes,
                patch.object(api, "delete_attributes", wraps=api.delete_attributes) as delete,
                patch.object(api, "close", wraps=api.close) as close,
            ):
                if rejected_attribute is None:
                    runtime.register(context)
                    context.provide_capability.assert_called_once()
                else:
                    with self.assertRaises(runtime.LocalWindowsProviderUnavailableError):
                        runtime.register(context)
                    self.assertEqual(context.mock_calls, [])
                create.assert_not_called()
                delete.assert_called_once()
                self.assertEqual(len(close.call_args_list), 7)
                self.assertEqual(len({entry.args[0] for entry in close.call_args_list}), 7)
                self.assertEqual(
                    [entry.args[2] for entry in attributes.call_args_list],
                    [0x20002] if rejected_attribute == 0x20002 else [0x20002, 0x2000D],
                )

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
