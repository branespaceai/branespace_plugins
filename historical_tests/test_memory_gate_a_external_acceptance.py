from __future__ import annotations

import ast
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

_MEMORY_ROOT = Path(__file__).resolve().parents[1]
_FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "memory_gate_a_semantic_fixture.py"
_CORE_PROOF_PATHS = (
    "tests/memory_gate_a_database_proof.py",
    "tests/memory_gate_a_graph_proof.py",
    "tests/memory_gate_a_lifecycle_proof.py",
    "tests/memory_gate_a_projection_provider_fixture.py",
    "tests/memory_gate_a_proof.py",
    "tests/memory_gate_a_semantic_fixture.py",
    "tests/memory_gate_a_semantic_host_proof.py",
    "tests/test_memory_gate_a_proof.py",
)
_CORE_MODULE_NAMES = (
    "tests.memory_gate_a_projection_provider_fixture",
    "tests.memory_gate_a_semantic_host_proof",
    "tests.test_memory_gate_a_proof",
)
_HISTORICAL_CORE_BASELINE = "70afaa51b1c61060aae5be770c3adf88325ee661"


def _core_root() -> Path:
    raw_root = os.environ.get("BRANESPACE_CORE_ROOT")
    if raw_root is None:
        raise RuntimeError("BRANESPACE_CORE_ROOT must identify the accepted Core checkout.")
    root = Path(raw_root).expanduser().resolve(strict=True)
    if not (root / "pyproject.toml").is_file() or not (root / ".git").exists():
        raise RuntimeError("BRANESPACE_CORE_ROOT is not a Core checkout.")
    return root


def _proof_baseline() -> str:
    value = (_MEMORY_ROOT / "PROOF_CORE_BASELINE").read_text(encoding="utf-8").strip()
    if len(value) != 40 or any(character not in "0123456789abcdef" for character in value):
        raise RuntimeError("PROOF_CORE_BASELINE is invalid.")
    return value


def _git(core_root: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        ("git", "-C", str(core_root), *arguments),
        check=False,
        capture_output=True,
        timeout=10,
    )


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
    except ValueError:
        return False
    return True


def _validate_core_proof_checkout(core_root: Path, proof_baseline: str) -> None:
    ancestor = _git(
        core_root,
        "merge-base",
        "--is-ancestor",
        proof_baseline,
        "HEAD",
    )
    if ancestor.returncode != 0:
        raise RuntimeError(
            "the accepted Core proof is not an ancestor of HEAD: "
            + ancestor.stderr.decode("utf-8", errors="replace")
        )
    changed = _git(
        core_root,
        "diff",
        "--name-only",
        proof_baseline,
        "--",
        *_CORE_PROOF_PATHS,
    )
    if changed.returncode != 0:
        raise RuntimeError(
            "Core proof comparison failed: " + changed.stderr.decode("utf-8", errors="replace")
        )
    if changed.stdout:
        names = changed.stdout.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"Core proof sources differ from the accepted baseline: {names}")
    if (_MEMORY_ROOT / "CORE_BASELINE").read_text(encoding="utf-8").strip() != (
        _HISTORICAL_CORE_BASELINE
    ):
        raise RuntimeError("the historical Memory CORE_BASELINE was changed")


def _require_module_within_core(module_name: str, core_root: Path) -> None:
    module = sys.modules.get(module_name)
    if module is None:
        return
    module_file = getattr(module, "__file__", None)
    if module_file is None or not _is_within(
        Path(module_file).resolve(strict=True),
        core_root,
    ):
        raise RuntimeError(f"module {module_name!r} is not loaded from Core")


_CORE_ROOT = _core_root()
_PROOF_BASELINE = _proof_baseline()
_FIXTURE_RESOLVED = _FIXTURE_PATH.resolve(strict=True)
if not _FIXTURE_RESOLVED.is_file() or not _is_within(
    _FIXTURE_RESOLVED,
    _MEMORY_ROOT.resolve(strict=True),
):
    raise RuntimeError("the semantic fixture must be a regular Memory-repository file")
_validate_core_proof_checkout(_CORE_ROOT, _PROOF_BASELINE)
if str(_CORE_ROOT) not in sys.path:
    sys.path.insert(0, str(_CORE_ROOT))
for _module_name in ("tests", *_CORE_MODULE_NAMES):
    _require_module_within_core(_module_name, _CORE_ROOT)

from tests.memory_gate_a_projection_provider_fixture import (  # noqa: E402
    MemoryGateAProjectionProviderFixture,
)
from tests.memory_gate_a_semantic_host_proof import (  # noqa: E402
    canonical_memory_gate_a_json_bytes,
)
from tests.test_memory_gate_a_proof import (  # noqa: E402
    _FRESH_PHASE_ONE_SCRIPT,
    _MemoryGateAEnvironment,
)

for _module_name in ("tests", *_CORE_MODULE_NAMES):
    _require_module_within_core(_module_name, _CORE_ROOT)


class MemoryGateAExternalAcceptanceTests(unittest.TestCase):
    def test_proof_baseline_is_ancestor_and_proof_sources_are_unchanged(self) -> None:
        _validate_core_proof_checkout(_CORE_ROOT, _PROOF_BASELINE)
        self.assertEqual(
            (_MEMORY_ROOT / "CORE_BASELINE").read_text(encoding="utf-8").strip(),
            _HISTORICAL_CORE_BASELINE,
        )

    def test_external_fixture_is_core_free_and_directly_executable(self) -> None:
        source = _FIXTURE_PATH.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(_FIXTURE_PATH))
        allowed_imports = {
            "__future__": {"annotations"},
            "hashlib": set(),
            "json": set(),
            "sys": set(),
            "typing": {"NoReturn"},
        }
        forbidden_imports: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                imported_names = {alias.name for alias in node.names}
                if module not in allowed_imports or imported_names != allowed_imports[module]:
                    forbidden_imports.append(module)
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if alias.name not in allowed_imports or allowed_imports[alias.name]:
                        forbidden_imports.append(alias.name)
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id in {"__import__", "eval", "exec"}
            ):
                forbidden_imports.append(node.func.id)
        self.assertEqual(forbidden_imports, [])

        request = {
            "literal_envelope": {"schema_version": 1, "text": "external fixture"},
            "literal_utf8_bytes": len(b"external fixture"),
            "operation_correlation": "external-direct-probe",
            "phase": "create",
            "protocol_version": 1,
            "scope_anchor": {"target_id": "scope", "target_type": "brane"},
            "source_anchors": [],
        }
        completed = subprocess.run(
            (sys.executable, "-I", "-S", "-B", str(_FIXTURE_PATH), "memory_operation"),
            input=canonical_memory_gate_a_json_bytes(request) + b"\n",
            check=False,
            capture_output=True,
            timeout=10,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr.decode("utf-8"))
        self.assertEqual(completed.stderr, b"")
        result = json.loads(completed.stdout.decode("utf-8"))
        self.assertEqual(result["outcome"], "proposed")

    def test_external_fixture_completes_both_phases_through_core(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            environment = _MemoryGateAEnvironment.create(
                Path(temporary),
                literal_text="external Memory Gate-A acceptance",
                semantic_fixture_source=_FIXTURE_PATH,
            )

            materialized = environment.phase_one()
            completed = environment.resume()

            self.assertEqual(materialized.state, "materialized")
            self.assertEqual(completed.state, "completed")
            self.assertTrue(completed.provider_invoked)
            self.assertEqual(environment.graph_counts(), (1, 3))
            self.assertEqual(environment.provider_counts(), (1, 1))
            self.assertEqual(len(environment.receipt_events()), 1)

    def test_external_fixture_resumes_after_fresh_phase_one_process_exit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            environment = _MemoryGateAEnvironment.create(
                Path(temporary),
                literal_text="external fresh-process continuation",
                operation_correlation="external-restart-operation",
                semantic_fixture_source=_FIXTURE_PATH,
            )
            configuration = environment.child_phase_one_config()
            child = subprocess.run(
                (sys.executable, "-B", "-c", _FRESH_PHASE_ONE_SCRIPT),
                cwd=_CORE_ROOT,
                env={
                    "PATH": os.environ.get("PATH", ""),
                    "PYTHONDONTWRITEBYTECODE": "1",
                },
                input=canonical_memory_gate_a_json_bytes(configuration),
                check=False,
                capture_output=True,
                timeout=30,
            )
            self.assertEqual(child.returncode, 0, child.stderr.decode("utf-8"))
            self.assertEqual(child.stderr, b"")
            self.assertEqual(child.stdout, b'{"state":"materialized"}\n')

            resumed = environment.resume(
                operation_correlation="external-restart-operation",
                provider_handler=MemoryGateAProjectionProviderFixture(),
            )

            self.assertEqual(resumed.state, "completed")
            self.assertEqual(
                resumed.materialization.literal_text,
                "external fresh-process continuation",
            )
            self.assertTrue(resumed.provider_invoked)
            self.assertEqual(environment.provider_counts(), (1, 1))


if __name__ == "__main__":
    unittest.main()
