from __future__ import annotations

import importlib.machinery
import os
import sys
from pathlib import Path
from types import ModuleType

CORE_CONTRACT_CATALOG_ENV = "BRANESPACE_AGENTIC_ENGINE_CORE_CONTRACT_CATALOG"
CORE_IMPORT_ROOT_ENV = "BRANESPACE_AGENTIC_ENGINE_CORE_IMPORT_ROOT"
CORE_MODE_ENV = "BRANESPACE_AGENTIC_ENGINE_CORE_MODE"
INSTALLED_CORE_MODE = "installed"
SOURCE_CORE_MODE = "source"
SOURCE_CORE_ENVIRONMENT = (
    "BRANESPACE_CORE_COMMIT",
    "BRANESPACE_CORE_ROOT",
    "BRANESPACE_REPO",
    "PYTHONHOME",
    "PYTHONPATH",
)


def core_mode() -> str:
    mode = os.environ.get(CORE_MODE_ENV, SOURCE_CORE_MODE)
    if mode not in (INSTALLED_CORE_MODE, SOURCE_CORE_MODE):
        raise AssertionError(f"unsupported Agentic Engine Core mode: {mode!r}")
    return mode


def source_core_repository() -> Path:
    if core_mode() == INSTALLED_CORE_MODE:
        raise AssertionError("installed Core mode has no Core source repository")
    value = os.environ.get("BRANESPACE_REPO")
    if value is None or not value or value != value.strip():
        raise AssertionError("BRANESPACE_REPO is required in source Core mode")
    return _required_directory(
        value,
        label="BRANESPACE_REPO",
    )


def core_contract_catalog() -> Path:
    if core_mode() == INSTALLED_CORE_MODE:
        value = os.environ.get(CORE_CONTRACT_CATALOG_ENV)
        if value is None:
            raise AssertionError(f"{CORE_CONTRACT_CATALOG_ENV} is required")
        return _required_directory(value, label=CORE_CONTRACT_CATALOG_ENV)
    return source_core_repository() / "plugins"


def prepare_core_import() -> None:
    if core_mode() == INSTALLED_CORE_MODE:
        populated = tuple(name for name in SOURCE_CORE_ENVIRONMENT if name in os.environ)
        if populated:
            raise AssertionError(
                "installed Core mode forbids Core source-path environment: " + ", ".join(populated)
            )
        import branespace

        _require_module_under(branespace, _installed_core_root(), label="branespace")
        return

    repository = source_core_repository()
    package = repository / "branespace"
    if not package.is_dir():
        raise AssertionError(f"BRANESPACE_REPO does not expose branespace: {repository}")
    repository_text = str(repository)
    if repository_text not in sys.path:
        sys.path.insert(0, repository_text)


def assert_loaded_core_origins() -> None:
    if core_mode() != INSTALLED_CORE_MODE:
        return
    expected_root = _installed_core_root()
    loaded = 0
    for module_name, module in tuple(sys.modules.items()):
        if module_name != "branespace" and not module_name.startswith("branespace."):
            continue
        if not isinstance(module, ModuleType):
            raise AssertionError(f"loaded Core module is invalid: {module_name}")
        _require_module_under(module, expected_root, label=module_name)
        loaded += 1
    if loaded == 0:
        raise AssertionError("no installed Core modules were loaded")


def _installed_core_root() -> Path:
    value = os.environ.get(CORE_IMPORT_ROOT_ENV)
    if value is None:
        raise AssertionError(f"{CORE_IMPORT_ROOT_ENV} is required")
    return _required_directory(value, label=CORE_IMPORT_ROOT_ENV)


def _require_module_under(module: ModuleType, root: Path, *, label: str) -> Path:
    origin = getattr(module, "__file__", None)
    if origin is None:
        parts = label.split(".")
        if (
            parts[0] != "branespace"
            or len(parts) < 2
            or not all(part.isidentifier() for part in parts)
        ):
            raise AssertionError(f"Invalid Core namespace identity: {label}")
        expected = root.joinpath(*parts[1:])
        spec = getattr(module, "__spec__", None)
        locations = tuple(getattr(spec, "submodule_search_locations", ()) or ())
        if (
            getattr(module, "__name__", None) != label
            or getattr(spec, "name", None) != label
            or getattr(spec, "origin", None) is not None
            or type(getattr(spec, "loader", None)) is not importlib.machinery.NamespaceLoader
            or locations != (str(expected),)
            or tuple(getattr(module, "__path__", ())) != locations
            or not expected.is_dir()
            or expected.resolve(strict=True) != expected
        ):
            raise AssertionError(f"{label} has no exact Core namespace origin")
        return expected
    if not isinstance(origin, str):
        raise AssertionError(f"{label} has no file import origin")
    resolved = Path(origin).resolve(strict=True)
    try:
        resolved.relative_to(root)
    except ValueError as exc:
        raise AssertionError(f"{label} resolved outside installed Core: {resolved}") from exc
    return resolved


def _required_directory(value: str, *, label: str) -> Path:
    candidate = Path(value)
    if not candidate.is_absolute():
        raise AssertionError(f"{label} must be absolute")
    try:
        resolved = candidate.resolve(strict=True)
    except OSError as exc:
        raise AssertionError(f"{label} is unavailable") from exc
    if not resolved.is_dir():
        raise AssertionError(f"{label} must name a directory")
    return resolved
