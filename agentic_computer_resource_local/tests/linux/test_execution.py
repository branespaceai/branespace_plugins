"""Actual Linux mechanics only; source-host skips never establish readiness."""

from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
import time
import unittest

from branespace.plugin_api.contracts.computer.trusted_host_v1 import (
    COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
    ComputerExecutionRequest,
)
from branespace_computer_local_linux import custody, execution, launch, resources, runtime
from branespace_computer_local_linux.errors import LocalLinuxExecutionOutcomeUnknownError
from branespace_computer_local_linux.types import _LinuxExecutionPolicy


class LinuxNativeExecutionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        try:
            runtime._require_supported_host()
        except runtime.LocalLinuxProviderUnavailableError:
            raise unittest.SkipTest("requires the exact native Linux R&D envelope") from None
        if not launch._qualified_popen_launch_implementation():
            raise unittest.SkipTest("requires qualified native POSIX launcher")

    def run_python(self, program, arguments=(), *, timeout=3, stdout=786432, cancel=lambda: False):
        with tempfile.TemporaryDirectory() as cwd:
            request = ComputerExecutionRequest.from_payload(
                {
                    "schema_version": 1,
                    "executable": sys.executable,
                    "arguments": ["-I", "-B", "-c", program, *arguments],
                    "cwd": cwd,
                },
                contract_id=COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
            )
            policy = _LinuxExecutionPolicy(
                deadline_monotonic_ns=time.monotonic_ns() + int(timeout * 1e9),
                stdout_limit_bytes=stdout,
            )
            return execution.execute(request, policy=policy, cancellation_requested=cancel).payload

    def test_real_descriptor_and_independent_core_host_facts_match(self):
        from branespace.app.runtime.computer.host import resolve_local_computer_host_facts

        resource = resources.resolve_local_linux_current_user_resource()
        facts = resolve_local_computer_host_facts()
        self.assertEqual(
            (
                resource.platform_family,
                resource.platform_release,
                resource.platform_build,
                resource.architecture,
            ),
            (
                facts.platform_family,
                facts.platform_release,
                facts.platform_build,
                facts.architecture,
            ),
        )
        self.assertEqual(resource.provider_resource_id, "local_linux.current_user")
        self.assertEqual(
            resource.shell_profiles[0].executable, os.path.realpath("/bin/sh", strict=True)
        )
        self.assertNotEqual(resource.provider_principal_revision, facts.host_principal_revision)

    def test_real_literal_argv_empty_whitespace_unicode_and_no_shell(self):
        args = ["", "two words", "$(touch nope)", 'a"b', "ě"]
        result = self.run_python("import json,sys;print(json.dumps(sys.argv[1:]))", args)
        self.assertEqual(result["outcome"], "completed")
        self.assertEqual(json.loads(base64.b64decode(result["stdout"]["data_base64"])), args)
        self.assertTrue(result["stdout"]["complete"])

    def test_real_binary_streams_and_nonzero_exit(self):
        result = self.run_python(
            'import os;os.write(1,b"\\x00\\xff");os.write(2,b"err");raise SystemExit(7)'
        )
        self.assertEqual(result["outcome"], "completed")
        self.assertEqual(result["termination"], {"kind": "exit_code", "code": 7})
        self.assertEqual(base64.b64decode(result["stdout"]["data_base64"]), b"\x00\xff")
        self.assertEqual(base64.b64decode(result["stderr"]["data_base64"]), b"err")

    def test_real_environment_is_sealed_and_stdin_eof(self):
        result = self.run_python(
            'import json,os,sys;print(json.dumps({"keys":sorted(os.environ),"stdin":sys.stdin.buffer.read().hex()}))'
        )
        observed = json.loads(base64.b64decode(result["stdout"]["data_base64"]))
        self.assertEqual(
            observed["keys"], ["HOME", "LANG", "LC_ALL", "LOGNAME", "PATH", "PWD", "TMPDIR", "USER"]
        )
        self.assertEqual(observed["stdin"], "")

    def test_real_deadline_and_output_limit_preserve_known_termination(self):
        started = time.monotonic()
        result = self.run_python("import time;time.sleep(20)", timeout=0.15)
        self.assertEqual(result["outcome"], "deadline_exceeded")
        self.assertLess(time.monotonic() - started, 4)
        result = self.run_python('import os;os.write(1,b"x"*10000)', stdout=128)
        self.assertEqual(result["outcome"], "output_limit_exceeded")
        self.assertEqual(base64.b64decode(result["stdout"]["data_base64"]), b"x" * 128)
        self.assertFalse(result["stdout"]["complete"])

    def test_real_precancel_never_dispatches(self):
        result = self.run_python('raise RuntimeError("should not run")', cancel=lambda: True)
        self.assertEqual(result, {"schema_version": 1, "outcome": "cancelled"})

    def test_real_launch_failure_is_not_success_or_uncertain_retry(self):
        request = ComputerExecutionRequest.from_payload(
            {
                "schema_version": 1,
                "executable": "/definitely/no/linux/provider-test",
                "arguments": [],
                "cwd": "/tmp",
            },
            contract_id=COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
        )
        result = execution.execute(
            request,
            policy=_LinuxExecutionPolicy(deadline_monotonic_ns=time.monotonic_ns() + 3_000_000_000),
            cancellation_requested=lambda: False,
        ).payload
        self.assertEqual(result, {"schema_version": 1, "outcome": "launch_failed"})

    def test_real_competing_reap_becomes_unknown_without_reusing_pid(self):
        request = ComputerExecutionRequest.from_payload(
            {
                "schema_version": 1,
                "executable": sys.executable,
                "arguments": ["-I", "-B", "-c", "raise SystemExit(9)"],
                "cwd": "/tmp",
            },
            contract_id=COMPUTER_EXECUTE_TRUSTED_HOST_POSIX_ARGV_CONTRACT_ID,
        )
        policy = _LinuxExecutionPolicy(deadline_monotonic_ns=time.monotonic_ns() + 3_000_000_000)
        process = launch._spawn_process(execution._launch_spec(request), policy, lambda: False)
        exact = custody._ProcessCustody(process)
        waited, status = os.waitpid(exact.pid, 0)
        self.assertEqual(waited, exact.pid)
        self.assertEqual(os.waitstatus_to_exitcode(status), 9)
        try:
            with self.assertRaises(LocalLinuxExecutionOutcomeUnknownError) as raised:
                custody._observe_direct_termination(exact, operations=execution._REAL_OPERATIONS)
            self.assertEqual(raised.exception.code, "child_custody_lost")
            self.assertTrue(exact.custody_lost)
            custody._emergency_cleanup(
                exact,
                selector=None,
                streams=None,
                policy=policy,
                operations=execution._REAL_OPERATIONS,
            )
        finally:
            process.stdout.close()
            process.stderr.close()
