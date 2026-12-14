"""Portable contract probes for the Windows custody-handle handoff."""

from __future__ import annotations

import ast
import ctypes
import os
import subprocess
import sys
import threading
import unittest
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import branespace_perplexity_http_transport as transport
from tests import test_http_transport as transport_tests
from tests import test_http_transport_real_child as real_child_tests


class WindowsHTTPTransportContractTests(unittest.TestCase):
    transport = transport

    @contextmanager
    def windows_api(self, *, reset_failure: bool = False, spawn_failure: bool = False):
        handles = SimpleNamespace(get_osfhandle=Mock(return_value=4196))
        startup = SimpleNamespace(lpAttributeList=None)
        process = transport_tests._LateSpawnProcess()
        inherit_calls = []

        def inherit(handle, enabled):
            inherit_calls.append((handle, enabled))
            if reset_failure and not enabled:
                raise OSError("private reset failure")

        def launch(*args, **kwargs):
            self.assertEqual(inherit_calls, [(4196, True)])
            if spawn_failure:
                raise OSError("private spawn failure")
            return process

        with (
            patch.object(self.transport.os, "name", "nt"),
            patch.dict(sys.modules, {"msvcrt": handles}),
            patch.object(
                self.transport.os, "set_handle_inheritable", side_effect=inherit, create=True
            ),
            patch.object(
                self.transport.subprocess, "STARTUPINFO", return_value=startup, create=True
            ),
            patch.object(self.transport.subprocess, "Popen", side_effect=launch) as popen,
        ):
            yield handles, startup, process, inherit_calls, popen

    def test_exact_native_read_handle_is_passed_and_then_made_noninheritable(self) -> None:
        with self.windows_api() as (handles, startup, process, inheritance, popen):
            self.assertIs(self.transport._spawn_transport_process(73), process)
        handles.get_osfhandle.assert_called_once_with(73)
        args, kwargs = popen.call_args
        self.assertEqual(args[0][-1], "4196")
        self.assertEqual(args[0][:4], (sys.executable, "-I", "-B", "-c"))
        self.assertIs(args[0][4], self.transport._HTTP_TRANSPORT_CHILD_PROGRAM)
        self.assertEqual(startup.lpAttributeList, {"handle_list": [4196]})
        self.assertIs(kwargs["startupinfo"], startup)
        self.assertIs(kwargs["close_fds"], True)
        self.assertIs(kwargs["shell"], False)
        self.assertIs(kwargs["stdin"], subprocess.PIPE)
        self.assertIs(kwargs["stdout"], subprocess.PIPE)
        self.assertIs(kwargs["stderr"], subprocess.DEVNULL)
        self.assertNotIn("pass_fds", kwargs)
        self.assertEqual(inheritance, [(4196, True), (4196, False)])
        self.assertEqual(process.communicate_inputs, [])

    def test_failed_spawn_restores_inheritability_without_a_request(self) -> None:
        with (
            self.windows_api(spawn_failure=True) as (_, _, process, inheritance, popen),
            self.assertRaisesRegex(OSError, "spawn failure"),
        ):
            self.transport._spawn_transport_process(73)
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(inheritance, [(4196, True), (4196, False)])
        self.assertEqual(process.communicate_inputs, [])

    def test_reset_failure_reaps_the_unpublished_child_without_request_bytes(self) -> None:
        with (
            self.windows_api(reset_failure=True) as (_, _, process, inheritance, popen),
            self.assertRaisesRegex(OSError, "reset failure"),
        ):
            self.transport._spawn_transport_process(73)
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(inheritance, [(4196, True), (4196, False)])
        self.assertEqual(process.kill_calls, 1)
        self.assertEqual(process.communicate_inputs, [None])
        self.assertTrue(process.reaped.is_set())

    def test_failed_inheritability_change_never_spawns(self) -> None:
        with (
            self.windows_api() as (_, _, _, _, popen),
            patch.object(self.transport.os, "set_handle_inheritable", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            self.transport._spawn_transport_process(73)
        popen.assert_not_called()

    def test_posix_keeps_the_exact_descriptor_handoff(self) -> None:
        with (
            patch.object(self.transport.os, "name", "posix"),
            patch.object(self.transport.subprocess, "Popen") as popen,
        ):
            self.transport._spawn_transport_process(73)
        args, kwargs = popen.call_args
        self.assertEqual(args[0][-1], "73")
        self.assertEqual(args[0][:4], (sys.executable, "-I", "-B", "-c"))
        self.assertEqual(kwargs["pass_fds"], (73,))
        self.assertIs(kwargs["close_fds"], True)
        self.assertIs(kwargs["shell"], False)
        self.assertIs(kwargs["stdin"], subprocess.PIPE)
        self.assertIs(kwargs["stdout"], subprocess.PIPE)
        # The child's own stderr is discarded, so nothing it prints can leak.
        self.assertIs(kwargs["stderr"], subprocess.DEVNULL)
        self.assertNotIn("startupinfo", kwargs)

    def test_child_adopts_handle_as_binary_noninheritable_descriptor(self) -> None:
        tree = ast.parse(self.transport._HTTP_TRANSPORT_CHILD_PROGRAM)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "custody_descriptor"
        )
        namespace = {
            "os": SimpleNamespace(
                name="nt", O_RDONLY=0, O_BINARY=32768, O_NOINHERIT=128, close=Mock()
            )
        }
        exec(
            compile(ast.Module(body=[function], type_ignores=[]), "<child-custody>", "exec"),
            namespace,
        )
        adopt = Mock(return_value=7)
        with patch.dict(sys.modules, {"msvcrt": SimpleNamespace(open_osfhandle=adopt)}):
            self.assertEqual(namespace["custody_descriptor"]("4196"), 7)
            adopt.assert_called_once_with(4196, 32768 | 128)
            for value in ("0", "-1", "not a handle"):
                with self.subTest(value=value), self.assertRaises(ValueError):
                    namespace["custody_descriptor"](value)
        self.assertEqual(adopt.call_count, 1)
        namespace["os"].name = "posix"
        self.assertEqual(namespace["custody_descriptor"]("7"), 7)
        for value in ("0", "1", "2"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                namespace["custody_descriptor"](value)

    def test_rejected_child_descriptor_is_closed_before_request_access(self) -> None:
        tree = ast.parse(self.transport._HTTP_TRANSPORT_CHILD_PROGRAM)
        function = next(
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "custody_descriptor"
        )
        child_os = SimpleNamespace(
            name="nt", O_RDONLY=0, O_BINARY=32768, O_NOINHERIT=128, close=Mock()
        )
        namespace = {"os": child_os}
        exec(
            compile(ast.Module(body=[function], type_ignores=[]), "<child-custody>", "exec"),
            namespace,
        )
        with (
            patch.dict(
                sys.modules, {"msvcrt": SimpleNamespace(open_osfhandle=Mock(return_value=1))}
            ),
            self.assertRaises(ValueError),
        ):
            namespace["custody_descriptor"]("4196")
        child_os.close.assert_called_once_with(1)

    def test_pipe_writer_is_not_given_to_windows_process(self) -> None:
        read_fd, write_fd = os.pipe()
        try:
            with self.windows_api() as (handles, _, _, _, _):
                self.transport._spawn_transport_process(read_fd)
            self.assertEqual(handles.get_osfhandle.call_args_list, [call(read_fd)])
            self.assertFalse(os.get_inheritable(write_fd))
        finally:
            os.close(read_fd)
            os.close(write_fd)

    def test_child_handle_adoption_failure_prevents_request_read_or_send(self) -> None:
        tree = ast.parse(self.transport._HTTP_TRANSPORT_CHILD_PROGRAM)
        functions = [
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name in {"custody_descriptor", "main"}
        ]
        namespace = {
            "os": SimpleNamespace(
                name="nt", O_RDONLY=0, O_BINARY=32768, O_NOINHERIT=128, close=Mock()
            ),
            "sys": SimpleNamespace(argv=["child", "4196"]),
            "threading": SimpleNamespace(Thread=Mock()),
            "custody_monitor": Mock(),
            "read_input": Mock(),
            "perform": Mock(),
            "write_frame": Mock(),
            "ConnectionState": SimpleNamespace(established=False),
            "NETWORK_FAILURE": b"N",
            "PROVIDER_FAILED": b"F",
            "NO_BODY": b"-",
        }
        exec(
            compile(ast.Module(body=functions, type_ignores=[]), "<child-main>", "exec"), namespace
        )
        with patch.dict(
            sys.modules, {"msvcrt": SimpleNamespace(open_osfhandle=Mock(side_effect=OSError))}
        ):
            self.assertEqual(namespace["main"](), 0)
        namespace["read_input"].assert_not_called()
        namespace["perform"].assert_not_called()
        namespace["threading"].Thread.assert_not_called()
        # Nothing was read or sent, so the failure is definite.
        namespace["write_frame"].assert_called_once_with(b"F", b"-", b"")

    def test_late_windows_spawn_restores_handle_and_reaps_without_request(self) -> None:
        entered, release = threading.Event(), threading.Event()
        with self.windows_api() as (_, _, process, inheritance, _):

            def delayed(*args, **kwargs):
                entered.set()
                release.wait(2)
                return process

            try:
                with patch.object(self.transport.subprocess, "Popen", side_effect=delayed):
                    with self.assertRaisesRegex(
                        self.transport.PerplexityHttpTransportError, "provider failed"
                    ):
                        self.transport.run_perplexity_http_transport_process(
                            transport_tests.request(),
                            timeout=0.02,
                        )
                    self.assertTrue(entered.is_set())
                    self.assertEqual(process.communicate_inputs, [])
                    release.set()
                    self.assertTrue(process.reaped.wait(1))
                self.assertEqual(inheritance, [(4196, True), (4196, False)])
                self.assertEqual(process.communicate_inputs, [None])
                self.assertEqual(process.kill_calls, 1)
            finally:
                release.set()

    def test_windows_cancellation_reaps_without_a_second_dispatch(self) -> None:
        with (
            self.windows_api() as (_, _, process, inheritance, popen),
            patch.object(
                process, "communicate", side_effect=[KeyboardInterrupt, (b"", b"")]
            ) as communicate,
            self.assertRaises(KeyboardInterrupt),
        ):
            self.transport.run_perplexity_http_transport_process(
                transport_tests.request(), timeout=1
            )
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(process.kill_calls, 1)
        self.assertEqual(communicate.call_count, 2)
        self.assertIsInstance(communicate.call_args_list[0].kwargs["input"], bytes)
        self.assertEqual(communicate.call_args_list[1], call())
        self.assertEqual(inheritance, [(4196, True), (4196, False)])

    def test_windows_spawn_failure_is_sanitized_and_never_retried(self) -> None:
        with (
            self.windows_api(spawn_failure=True) as (_, _, process, _, popen),
            self.assertRaises(self.transport.PerplexityHttpTransportError) as raised,
        ):
            self.transport.run_perplexity_http_transport_process(
                transport_tests.request(), timeout=1
            )
        self.assertEqual(raised.exception.failure_code, "provider_failed")
        self.assertEqual(str(raised.exception), "provider failed")
        self.assertEqual(popen.call_count, 1)
        self.assertEqual(process.communicate_inputs, [])

    def test_windows_liveness_probe_does_not_signal_the_process(self) -> None:
        kernel = SimpleNamespace(OpenProcess=Mock(return_value=4196), CloseHandle=Mock())

        def exit_code(handle, code):
            self.assertEqual(handle, 4196)
            code._obj.value = 259
            return 1

        kernel.GetExitCodeProcess = Mock(side_effect=exit_code)
        with (
            patch.object(real_child_tests.os, "name", "nt"),
            patch.object(real_child_tests.os, "kill") as kill,
            patch.object(ctypes, "WinDLL", return_value=kernel, create=True),
        ):
            self.assertTrue(real_child_tests.pid_exists(123))
        kernel.OpenProcess.assert_called_once_with(0x1000, False, 123)
        kernel.CloseHandle.assert_called_once_with(4196)
        kill.assert_not_called()
