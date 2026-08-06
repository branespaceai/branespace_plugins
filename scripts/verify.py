#!/usr/bin/env python3
"""Verify Local Vector Memory against a frozen release Core baseline."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[1]
_FROZEN_ADR121_BASELINE_PATH = _ROOT / "acceptance" / "adr121-core-baseline.json"
_RELEASE_BASELINE_PATH = _ROOT / "acceptance" / "production-core-baseline.json"
_PRODUCTION_TEST_PATTERN = "test_local_vector_memory_*.py"
_BASELINE_FIELDS = frozenset(
    {
        "adr",
        "verification_tier",
        "core_commit",
        "core_status",
        "plugin_id",
        "plugin_version",
        "manifest_contract_digest",
        "runtime_artifact_revision",
        "migration_checksums",
        "contract_digests",
    }
)
_CONTRACT_STEWARDS = {
    "memory.observe.v1": ("core.memory", "ai.branespace.core.memory"),
    "memory.recall.v1": ("core.memory", "ai.branespace.core.memory"),
    "memory.revectorize.v1": ("core.memory", "ai.branespace.core.memory"),
    "model.embed.v1": ("core.models", "ai.branespace.core.models"),
    "model.infer.v1": ("core.models", "ai.branespace.core.models"),
}


class VerificationError(RuntimeError):
    """Raised when exact compatibility evidence does not match."""


def _closed_json_object(path: Path) -> dict[str, Any]:
    def object_from_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise VerificationError(f"duplicate JSON field in {path.name}: {key}")
            result[key] = value
        return result

    try:
        value = json.loads(
            path.read_text(encoding="utf-8"), object_pairs_hook=object_from_pairs
        )
    except (OSError, UnicodeError, ValueError) as error:
        raise VerificationError(f"could not read {path.name}") from error
    if type(value) is not dict:
        raise VerificationError(f"{path.name} must contain one JSON object")
    return value


def _required_string(value: Any, *, name: str) -> str:
    if type(value) is not str or not value or value != value.strip():
        raise VerificationError(
            f"baseline field {name} must be a non-empty exact string"
        )
    return value


def _required_digest(value: Any, *, name: str, prefix: bool = True) -> str:
    digest = _required_string(value, name=name)
    expected_length = 71 if prefix else 64
    hexadecimal = digest.removeprefix("sha256:") if prefix else digest
    if (
        len(digest) != expected_length
        or (prefix and not digest.startswith("sha256:"))
        or len(hexadecimal) != 64
        or any(character not in "0123456789abcdef" for character in hexadecimal)
    ):
        raise VerificationError(
            f"baseline field {name} is not a lowercase SHA-256 digest"
        )
    return digest


def _release_baseline() -> dict[str, Any]:
    if not _RELEASE_BASELINE_PATH.is_file():
        raise VerificationError(
            "the production release baseline is not frozen; "
            "candidate verification cannot substitute for a release pin"
        )
    baseline = _closed_json_object(_RELEASE_BASELINE_PATH)
    if frozenset(baseline) != _BASELINE_FIELDS:
        raise VerificationError("production release baseline fields are not exact")
    if baseline["adr"] != "ADR-121":
        raise VerificationError("production release baseline authority is invalid")
    if baseline["verification_tier"] != "release_pinned":
        raise VerificationError("production release baseline tier is invalid")
    if baseline["core_status"] != "clean_including_untracked":
        raise VerificationError("production release clean-tree policy is invalid")
    core_commit = _required_string(baseline["core_commit"], name="core_commit")
    if len(core_commit) != 40 or any(c not in "0123456789abcdef" for c in core_commit):
        raise VerificationError("baseline field core_commit is not a full Git commit")
    _required_string(baseline["plugin_id"], name="plugin_id")
    _required_string(baseline["plugin_version"], name="plugin_version")
    _required_digest(
        baseline["manifest_contract_digest"], name="manifest_contract_digest"
    )
    _required_digest(
        baseline["runtime_artifact_revision"], name="runtime_artifact_revision"
    )

    migrations = baseline["migration_checksums"]
    expected_migrations = {
        "migrations/001_memory.sql",
        "migrations/002_revectorization_invariants.sql",
    }
    if type(migrations) is not dict or set(migrations) != expected_migrations:
        raise VerificationError("baseline migration checksums are not exact")
    for migration_path in sorted(expected_migrations):
        _required_digest(
            migrations[migration_path],
            name=f"migration_checksums.{migration_path}",
            prefix=False,
        )

    contracts = baseline["contract_digests"]
    if type(contracts) is not dict or set(contracts) != set(_CONTRACT_STEWARDS):
        raise VerificationError("baseline contract digests are not exact")
    for contract_id, digest in contracts.items():
        _required_digest(digest, name=f"contract_digests.{contract_id}")
    return baseline


def _core_root() -> Path:
    raw_root = os.environ.get("BRANESPACE_CORE_ROOT")
    if raw_root is None:
        raise VerificationError(
            "BRANESPACE_CORE_ROOT must identify the exact Core checkout"
        )
    try:
        core_root = Path(raw_root).expanduser().resolve(strict=True)
    except OSError as error:
        raise VerificationError("BRANESPACE_CORE_ROOT could not be resolved") from error
    if (
        not (core_root / "pyproject.toml").is_file()
        or not (core_root / ".git").exists()
    ):
        raise VerificationError("BRANESPACE_CORE_ROOT is not a Core checkout")
    return core_root


def _git(core_root: Path, *arguments: str) -> subprocess.CompletedProcess[bytes]:
    try:
        return subprocess.run(
            ("git", "-C", str(core_root), *arguments),
            check=False,
            capture_output=True,
            timeout=15,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise VerificationError("Core Git inspection failed") from error


def _core_head(core_root: Path) -> str:
    head = _git(core_root, "rev-parse", "--verify", "HEAD")
    if head.returncode != 0:
        raise VerificationError("Core HEAD could not be read")
    try:
        value = head.stdout.decode("ascii", errors="strict").strip()
    except UnicodeError as error:
        raise VerificationError("Core HEAD is not ASCII") from error
    if len(value) != 40 or any(c not in "0123456789abcdef" for c in value):
        raise VerificationError("Core HEAD is not a full Git commit")
    return value


def _core_status(core_root: Path) -> bytes:
    status = _git(core_root, "status", "--porcelain=v1", "--untracked-files=all")
    if status.returncode != 0:
        raise VerificationError("Core worktree status could not be read")
    return status.stdout


def _require_exact_clean_core(core_root: Path, baseline: dict[str, Any]) -> None:
    if _core_head(core_root) != baseline["core_commit"]:
        raise VerificationError(
            "Core HEAD does not equal the production release baseline"
        )
    if _core_status(core_root):
        raise VerificationError(
            "Core worktree must be clean, including untracked files"
        )


def _require_equal(actual: Any, expected: Any, *, name: str) -> None:
    if actual != expected:
        raise VerificationError(
            f"{name} does not match the production release baseline"
        )


def _artifact_evidence(core_root: Path) -> dict[str, Any]:
    if str(core_root) not in sys.path:
        sys.path.insert(0, str(core_root))

    from branespace.app.runtime.plugin_manifest_io import load_plugin_manifest
    from branespace.app.runtime.plugin_runtime_artifacts import (
        stage_plugin_runtime_artifacts,
    )
    from branespace.data_layer.sqlite.plugins.migrations import load_plugin_migrations
    from branespace.kernel.domain.capabilities.contract_manifests import (
        capability_contract_digest,
    )
    from branespace.kernel.domain.extensions.plugins import ManifestValidationPhase
    from branespace.kernel.services.plugins.activation import manifest_contract_digest

    import branespace

    module_path = Path(branespace.__file__).resolve(strict=True)
    if not module_path.is_relative_to(core_root):
        raise VerificationError(
            "branespace was not imported from the verified Core checkout"
        )

    manifest = load_plugin_manifest(
        _ROOT / "plugin.json",
        phase=ManifestValidationPhase.ACTIVATION,
    )
    actual_manifest_contract_digest = manifest_contract_digest(manifest)

    with tempfile.TemporaryDirectory() as temporary:
        stage = stage_plugin_runtime_artifacts(
            app_home=Path(temporary),
            plugin_id=manifest.id,
            source_root=_ROOT,
            artifact_paths=manifest.runtime_artifacts,
        )

    migrations = {
        migration.migration_path: migration.checksum
        for migration in load_plugin_migrations(
            plugin_root=_ROOT,
            migration_paths=manifest.migrations,
        )
    }

    steward_manifests: dict[str, Any] = {}
    actual_contracts: dict[str, str] = {}
    for contract_id, (directory, steward_id) in _CONTRACT_STEWARDS.items():
        steward = steward_manifests.get(directory)
        if steward is None:
            steward = load_plugin_manifest(
                core_root / "plugins" / directory / "plugin.json",
                phase=ManifestValidationPhase.SOURCE,
            )
            steward_manifests[directory] = steward
        package = next(
            (
                item
                for item in steward.capabilities.contracts
                if item.contract_id == contract_id
            ),
            None,
        )
        if package is None or steward.id != steward_id:
            raise VerificationError(f"Core steward package is missing: {contract_id}")
        actual_contracts[contract_id] = capability_contract_digest(
            steward_plugin_id=steward.id,
            package=package,
        )
    manifest_references = {
        reference.contract_id: reference.contract_digest
        for provided in manifest.capabilities.provides
        for reference in provided.contract_references
    }
    manifest_references.update(
        {
            reference.contract_id: reference.contract_digest
            for requirement in manifest.capabilities.contract_requirements
            for reference in requirement.accepts
        }
    )
    if manifest_references != actual_contracts:
        raise VerificationError(
            "plugin contract references do not match the supplied Core checkout"
        )
    return {
        "plugin_id": manifest.id,
        "plugin_version": manifest.version,
        "manifest_contract_digest": actual_manifest_contract_digest,
        "runtime_artifact_revision": stage.runtime_artifact_revision,
        "migration_checksums": migrations,
        "contract_digests": actual_contracts,
    }


def _verify_artifacts(core_root: Path, baseline: dict[str, Any]) -> None:
    evidence = _artifact_evidence(core_root)
    for name in (
        "plugin_id",
        "plugin_version",
        "manifest_contract_digest",
        "runtime_artifact_revision",
        "migration_checksums",
        "contract_digests",
    ):
        _require_equal(evidence[name], baseline[name], name=name.replace("_", " "))


def _run_tests(core_root: Path) -> None:
    environment = {
        "BRANESPACE_CORE_ROOT": str(core_root),
        "PATH": os.environ.get("PATH", ""),
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONPATH": str(core_root),
    }
    try:
        completed = subprocess.run(
            (
                sys.executable,
                "-B",
                "-m",
                "unittest",
                "discover",
                "-s",
                "tests",
                "-p",
                _PRODUCTION_TEST_PATTERN,
                "-v",
            ),
            cwd=_ROOT,
            env=environment,
            check=False,
            timeout=120,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise VerificationError("Memory test suite could not be executed") from error
    if completed.returncode != 0:
        raise VerificationError("Memory test suite failed")


def main() -> int:
    try:
        baseline = _release_baseline()
        core_root = _core_root()
        _require_exact_clean_core(core_root, baseline)
        _verify_artifacts(core_root, baseline)
        _run_tests(core_root)
        _require_exact_clean_core(core_root, baseline)
    except VerificationError as error:
        sys.stderr.write(f"Memory release verification failed: {error}\n")
        return 1
    sys.stdout.write("Local Vector Memory pinned release verification passed.\n")
    return 0


def candidate_main() -> int:
    try:
        core_root = _core_root()
        core_commit = _core_head(core_root)
        evidence = _artifact_evidence(core_root)
        _run_tests(core_root)
        if _core_head(core_root) != core_commit:
            raise VerificationError("Core HEAD changed during candidate verification")
        evidence.update(
            {
                "core_commit": core_commit,
                "core_status": (
                    "dirty_unpinned" if _core_status(core_root) else "clean_unpinned"
                ),
                "verification_tier": "candidate_unpinned",
            }
        )
    except VerificationError as error:
        sys.stderr.write(f"Memory candidate verification failed: {error}\n")
        return 1
    sys.stdout.write(
        "NON-RELEASE: Local Vector Memory candidate verification passed; "
        "this does not satisfy pinned release verification.\n"
    )
    sys.stdout.write(json.dumps(evidence, sort_keys=True, separators=(",", ":")) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
