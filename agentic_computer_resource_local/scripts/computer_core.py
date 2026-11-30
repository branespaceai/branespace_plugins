"""Installed Core artifact and inert contract-catalog checks for the macOS verifier."""

from __future__ import annotations

import hashlib
import importlib
import importlib.machinery
import importlib.metadata
import os
import stat
import sys
import sysconfig
from dataclasses import dataclass
from pathlib import Path
from types import ModuleType

import computer_sources as sources

CORE_CATALOG_ROOT_ENV = "BRANESPACE_CORE_CATALOG_ROOT"


FORBIDDEN_CORE_SOURCE_ENV = (
    "BRANESPACE_CORE_COMMIT",
    "BRANESPACE_CORE_ROOT",
    "BRANESPACE_REPO",
    "PYTHONHOME",
    "PYTHONPATH",
)


COMPUTER_STEWARD_PLUGIN_ID = "ai.branespace.core.computer_resources"


COMPUTER_CONTRACT_ID = "computer.execute.trusted_host.posix_argv.v1"


COMPUTER_CONTRACT_DIGEST = "sha256:5f3e7cc852e6b57e0b670d3bb3b52aaac0d50364a1ef3c06c7618f07617c267c"


@dataclass(frozen=True, slots=True)
class CoreCatalogSnapshot:
    root: Path
    manifest_sha256: str


def _installed_core_package_root() -> Path:
    if (
        sys.flags.isolated != 1
        or sys.flags.dont_write_bytecode != 1
        or sys.flags.no_user_site != 1
        or any(name in os.environ for name in FORBIDDEN_CORE_SOURCE_ENV)
    ):
        raise sources.VerificationError("installed Core verification is not isolated")
    try:
        purelib = Path(sysconfig.get_path("purelib")).resolve(strict=True)
        core = importlib.import_module("branespace")
        core_file = Path(core.__file__).resolve(strict=True)
        distribution_root = Path(
            importlib.metadata.distribution("branespace").locate_file("")
        ).resolve(strict=True)
    except (AttributeError, ImportError, OSError, RuntimeError) as exc:
        raise sources.VerificationError("installed Core artifact is unavailable") from exc
    package_root = core_file.parent
    if (
        core_file.name != "__init__.py"
        or package_root.parent != purelib
        or distribution_root != purelib
        or not package_root.is_dir()
    ):
        raise sources.VerificationError("Core resolved outside the installed artifact")
    _require_loaded_core_provenance(package_root)
    return package_root


def _installed_core_file_snapshot(
    package_root: Path,
) -> tuple[tuple[str, int, int, str], ...]:
    records: list[tuple[str, int, int, str]] = []
    try:
        root_metadata = package_root.lstat()
    except OSError as exc:
        raise sources.VerificationError("installed Core artifact inventory is unavailable") from exc
    if (
        not stat.S_ISDIR(root_metadata.st_mode)
        or root_metadata.st_uid != os.getuid()
        or stat.S_IMODE(root_metadata.st_mode) & 0o022
    ):
        raise sources.VerificationError("installed Core artifact inventory is invalid")
    for candidate in sorted(package_root.rglob("*")):
        relative = candidate.relative_to(package_root).as_posix()
        try:
            before = candidate.lstat()
        except OSError as exc:
            raise sources.VerificationError(
                "installed Core artifact inventory is unavailable"
            ) from exc
        if stat.S_ISDIR(before.st_mode):
            if before.st_uid != os.getuid() or stat.S_IMODE(before.st_mode) & 0o022:
                raise sources.VerificationError("installed Core artifact inventory is invalid")
            continue
        if not stat.S_ISREG(before.st_mode) or before.st_uid != os.getuid():
            raise sources.VerificationError("installed Core artifact inventory is invalid")
        try:
            contents = candidate.read_bytes()
            after = candidate.lstat()
        except OSError as exc:
            raise sources.VerificationError(
                "installed Core artifact inventory is unavailable"
            ) from exc
        mode = stat.S_IMODE(before.st_mode)
        if (
            mode & 0o022
            or sources._stable_file_identity(before) != sources._stable_file_identity(after)
            or len(contents) != before.st_size
        ):
            raise sources.VerificationError("installed Core artifact inventory is invalid")
        records.append((relative, mode, len(contents), hashlib.sha256(contents).hexdigest()))
    if not records:
        raise sources.VerificationError("installed Core artifact inventory is empty")
    return tuple(records)


def _require_namespace_provenance(module_name: str, module: object, package_root: Path) -> None:
    parts = module_name.split(".")
    if parts[0] != "branespace" or len(parts) < 2 or not all(part.isidentifier() for part in parts):
        raise sources.VerificationError("loaded Core namespace identity is invalid")
    expected = package_root.joinpath(*parts[1:])
    spec = getattr(module, "__spec__", None)
    if (
        not isinstance(module, ModuleType)
        or getattr(module, "__name__", None) != module_name
        or not isinstance(spec, importlib.machinery.ModuleSpec)
        or spec.name != module_name
        or spec.origin is not None
        or type(spec.loader) is not importlib.machinery.NamespaceLoader
        or getattr(module, "__loader__", None) is not spec.loader
    ):
        raise sources.VerificationError("loaded Core namespace provenance is invalid")
    try:
        if (
            tuple(spec.submodule_search_locations or ()) == (str(expected),)
            and tuple(module.__path__) == (str(expected),)
            and expected.is_dir()
            and expected.resolve(strict=True) == expected
            and not (expected / "__init__.py").exists()
        ):
            return
    except (AttributeError, KeyError, OSError, RuntimeError, TypeError) as exc:
        raise sources.VerificationError("loaded Core namespace provenance is invalid") from exc
    raise sources.VerificationError("loaded Core namespace provenance is invalid")


def _require_loaded_core_provenance(package_root: Path) -> None:
    saw_package = False
    for module_name, module in tuple(sys.modules.items()):
        if module_name != "branespace" and not module_name.startswith("branespace."):
            continue
        module_file = getattr(module, "__file__", None)
        if module_file is None:
            _require_namespace_provenance(module_name, module, package_root)
            continue
        if not isinstance(module_file, str):
            raise sources.VerificationError("loaded Core module provenance is incomplete")
        try:
            actual_path = Path(module_file).resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise sources.VerificationError("loaded Core module provenance is invalid") from exc
        if not actual_path.is_relative_to(package_root):
            raise sources.VerificationError("Core source-tree import crossed artifact isolation")
        saw_package = saw_package or module_name == "branespace"
    if not saw_package:
        raise sources.VerificationError("installed Core package was not loaded")


def _core_catalog_snapshot() -> CoreCatalogSnapshot:
    selected = os.environ.get(CORE_CATALOG_ROOT_ENV)
    if not selected:
        raise sources.VerificationError("exact Core contract catalog root was not supplied")
    candidate = Path(selected)
    try:
        root = candidate.resolve(strict=True)
    except OSError as exc:
        raise sources.VerificationError("exact Core contract catalog root is unavailable") from exc
    if not candidate.is_absolute() or candidate.absolute() != root or not root.is_dir():
        raise sources.VerificationError("exact Core contract catalog root is not canonical")
    manifest_path = root / "core.computer_resources" / "plugin.json"
    try:
        root_metadata = root.lstat()
        if root_metadata.st_uid != os.getuid() or stat.S_IMODE(root_metadata.st_mode) & 0o022:
            raise sources.VerificationError("Core computer contract catalog is invalid")
        inventory: set[str] = set()
        for item in root.rglob("*"):
            metadata = item.lstat()
            relative = item.relative_to(root).as_posix()
            if metadata.st_uid != os.getuid() or stat.S_IMODE(metadata.st_mode) & 0o022:
                raise sources.VerificationError("Core computer contract catalog is invalid")
            if stat.S_ISDIR(metadata.st_mode):
                inventory.add(relative + "/")
            elif stat.S_ISREG(metadata.st_mode):
                inventory.add(relative)
            else:
                raise sources.VerificationError("Core computer contract catalog is invalid")
        if inventory != {
            "core.computer_resources/",
            "core.computer_resources/plugin.json",
        }:
            raise sources.VerificationError("Core computer contract catalog inventory is invalid")
        before = manifest_path.lstat()
        manifest_bytes = manifest_path.read_bytes()
        after = manifest_path.lstat()
        if (
            not stat.S_ISREG(before.st_mode)
            or before.st_uid != os.getuid()
            or stat.S_IMODE(before.st_mode) & 0o022
            or sources._stable_file_identity(before) != sources._stable_file_identity(after)
            or len(manifest_bytes) != before.st_size
        ):
            raise sources.VerificationError("Core computer contract catalog is invalid")
        from branespace.app.runtime.plugins.manifest_io import load_plugin_manifest
        from branespace.kernel.domain.capabilities.contract_manifests import (
            capability_contract_digest,
        )
        from branespace.kernel.domain.extensions.plugins import ManifestValidationPhase

        manifest = load_plugin_manifest(
            manifest_path,
            phase=ManifestValidationPhase.SOURCE,
        )
        packages = tuple(
            package
            for package in manifest.capabilities.contracts
            if package.contract_id == COMPUTER_CONTRACT_ID
        )
    except Exception as exc:
        raise sources.VerificationError("Core computer contract catalog is invalid") from exc
    if (
        manifest.id != COMPUTER_STEWARD_PLUGIN_ID
        or len(packages) != 1
        or capability_contract_digest(
            steward_plugin_id=COMPUTER_STEWARD_PLUGIN_ID,
            package=packages[0],
        )
        != COMPUTER_CONTRACT_DIGEST
    ):
        raise sources.VerificationError("Core computer contract catalog is incompatible")
    return CoreCatalogSnapshot(
        root=root,
        manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
    )
