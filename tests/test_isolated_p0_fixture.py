from __future__ import annotations

import importlib.util
import json
import platform
import subprocess
import sys
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURE_DIR = PROJECT_ROOT / "tests" / "fixtures" / "isolated_p0"


def load_fixture_module():
    spec = importlib.util.spec_from_file_location(
        "isolated_p0_fixture_private", FIXTURE_DIR / "fixture.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


p0 = load_fixture_module()


class IsolatedP0FixtureTests(unittest.TestCase):
    def test_current_non_target_host_is_explicit_no_go(self) -> None:
        evidence = p0.unavailable_evidence()
        self.assertEqual("NO_GO", evidence["overall"])
        self.assertFalse(evidence["full_isolated_runner_authorized"])
        if platform.system() != "Linux" or platform.machine() != "x86_64":
            self.assertEqual("FAIL", evidence["probes"]["ISO-P01"]["status"])
        for test_id in ("ISO-D01", "ISO-C01", "ISO-B01", "ISO-L01"):
            self.assertEqual("NOT_RUN", evidence["probes"][test_id]["status"])
        self.assertNotEqual("PASS", evidence["probes"]["ISO-P01"]["status"])

    def test_executable_status_command_returns_nonzero_no_go(self) -> None:
        completed = subprocess.run(
            [sys.executable, str(FIXTURE_DIR / "fixture.py")],
            check=False,
            capture_output=True,
            text=True,
        )
        self.assertEqual(2, completed.returncode)
        evidence = json.loads(completed.stdout)
        self.assertEqual("NO_GO", evidence["overall"])

    def test_clone_probe_has_one_atomic_clone_site_and_no_numeric_migration(self) -> None:
        source = (FIXTURE_DIR / "clone_barrier_probe.c").read_text(
            encoding="utf-8"
        )
        self.assertEqual(1, source.count("SYS_clone3"))
        self.assertIn("CLONE_INTO_CGROUP | CLONE_PIDFD", source)
        self.assertNotIn('openat(leaf_fd, "cgroup.procs", O_WR', source)
        self.assertNotIn('write(member_fd', source)
        self.assertIn("payload_marker_seen", source)

    def test_barrier_requires_ready_pidfd_exact_release_and_eof(self) -> None:
        trampoline = (FIXTURE_DIR / "trampoline.c").read_text(encoding="utf-8")
        probe = (FIXTURE_DIR / "clone_barrier_probe.c").read_text(
            encoding="utf-8"
        )
        self.assertIn("SCM_RIGHTS", trampoline)
        self.assertIn("SYS_pidfd_open", trampoline)
        self.assertIn("release.magic != RELEASE_MAGIC", trampoline)
        self.assertIn("count != 0", trampoline)
        self.assertIn("usleep(200000U)", probe)
        self.assertIn("!leaf_members_are_exact(leaf_fd, child)", probe)
        self.assertIn('strcmp(mode, "bad-release")', probe)
        self.assertIn('strcmp(mode, "eof")', probe)
        self.assertIn("!injection_ok", probe)
        self.assertIn("WEXITSTATUS(status) != 11", probe)
        self.assertGreaterEqual(probe.count("limits_are_exact(leaf_fd)"), 2)
        self.assertIn("wait_child_exact", probe)
        self.assertIn("!leaf_is_empty(leaf_fd)", probe)

    def test_admission_primitive_is_anonymous_one_operation_and_incomplete(self) -> None:
        source = (FIXTURE_DIR / "admission_probe.c").read_text(encoding="utf-8")
        self.assertIn("SOCK_SEQPACKET | SOCK_CLOEXEC", source)
        self.assertIn("SCM_CREDENTIALS", source)
        self.assertIn("F_ADD_SEALS", source)
        self.assertIn("PR_SET_DUMPABLE", source)
        self.assertIn("host_to_long_lived_owner_delivery_unproven", source)
        self.assertIn("memcmp(message.plan_bytes, plan", source)
        self.assertNotIn("plan_tag", source)
        self.assertNotIn("bind(", source)
        self.assertNotIn("listen(", source)
        self.assertNotIn("accept(", source)

    def test_lifecycle_unit_has_exact_supervision_properties(self) -> None:
        unit = (FIXTURE_DIR / "fixture-lifecycle.service.in").read_text(
            encoding="utf-8"
        )
        self.assertEqual(
            (FIXTURE_DIR / "fixture-lifecycle.service.in").read_bytes(),
            p0.LIFECYCLE_UNIT_TEMPLATE,
        )
        for exact in (
            "Type=notify",
            "NotifyAccess=main",
            "Delegate=cpu memory pids",
            "KillMode=control-group",
            "WatchdogSec=1s",
            "WatchdogSignal=SIGKILL",
            "SendSIGKILL=yes",
            "TimeoutStopSec=2s",
            "Restart=on-failure",
        ):
            self.assertIn(exact, unit)

    def test_only_lifecycle_main_calls_watchdog_and_capture_stub_is_same_tree(self) -> None:
        source = (FIXTURE_DIR / "lifecycle_owner.c").read_text(encoding="utf-8")
        self.assertEqual(1, source.count('notify_manager("WATCHDOG=1")'))
        self.assertIn('"p0-capture-stub"', source)
        self.assertNotIn("dlopen", source)
        self.assertNotIn("SCM_RIGHTS", source)
        self.assertNotIn("plugin", source.lower())

    def test_run_wrappers_require_exact_root_owned_static_build_receipt(self) -> None:
        source = (FIXTURE_DIR / "fixture.py").read_text(encoding="utf-8")
        self.assertIn("fixture-build-receipt.json", source)
        self.assertIn("os.O_NOFOLLOW", source)
        self.assertIn("pt_interp_absent", source)
        self.assertIn("wrong_fixture_elf", source)
        self.assertIn("build_receipt_binary_mismatch", source)
        self.assertIn("source_snapshot_records", source)
        self.assertIn("source_changed_during_fixture_build", source)
        self.assertIn('"PATH": "/usr/bin:/bin"', source)
        self.assertIn('cwd="/"', source)
        self.assertGreaterEqual(source.count("_read_verified_build_receipt(build_dir)"), 4)

    def test_lifecycle_pass_is_emitted_only_after_aggregated_cleanup(self) -> None:
        source = (FIXTURE_DIR / "fixture.py").read_text(encoding="utf-8")
        cleanup_guard = source.index('if cleanup_errors:')
        result_print = source.index(
            'print(json.dumps(result, sort_keys=True, separators=(",", ":")))'
        )
        self.assertLess(cleanup_guard, result_print)
        for marker in (
            "systemctl_stop_failed",
            "service_pidfd_residue",
            "service_cgroup_residue",
            "unit_unlink_failed",
            "daemon_reload_failed",
            "unit_removal_readback_failed",
        ):
            self.assertIn(marker, source)
        self.assertIn('if _unit_property(unit, "DropInPaths")', source)
        self.assertIn("verified_build.source_snapshots", source)
        self.assertIn("LIFECYCLE_UNIT_TEMPLATE", source)
        self.assertIn('"ExecCondition"', source)
        self.assertIn('"ExecStopPostEx"', source)
        self.assertIn('"ExecStartEx"', source)
        self.assertIn("flags= ;", source)
        self.assertIn('r"/[A-Za-z0-9._/-]+"', source)
        self.assertIn("pidfd_observation_invalid", source)
        self.assertIn("UnitWriteFailure", source)
        self.assertIn("path_may_exist", source)

    def test_native_receipt_parser_rejects_non_object_or_trailing_json(self) -> None:
        with self.assertRaises(p0.P0Unavailable):
            p0._one_json_object("[]", "test")
        with self.assertRaises(p0.P0Unavailable):
            p0._one_json_object('{}\n{}', "test")

    def test_native_sources_compile_to_non_linux_unavailable_stubs(self) -> None:
        if platform.system() == "Linux":
            self.skipTest("Non-Linux stub compile is checked on the development host")
        # The repository verifier compiles the trusted sources separately; this
        # test ensures every isolated translation unit has a non-Linux branch.
        for name in p0.NATIVE_TARGETS:
            for source_name in p0.NATIVE_TARGETS[name]:
                source = (FIXTURE_DIR / source_name).read_text(encoding="utf-8")
                self.assertIn("#if defined(__linux__)", source)


if __name__ == "__main__":
    unittest.main()
