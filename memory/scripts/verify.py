#!/usr/bin/env python3
"""Verify Local Vector Memory against installed Branespace Core."""

from __future__ import annotations

import argparse
import importlib.machinery
import importlib.util
import json
import os
import signal
import stat
import subprocess
import sys
import sysconfig
import tempfile
import time
import unittest
from contextlib import suppress
from pathlib import Path
from typing import Any

# -I omits the script directory. Add only this fixed tooling directory, never
# a caller-supplied import path or a Core source tree in installed mode.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from verify_sources import (  # noqa: E402
    VerificationError,
    _development_snapshot,
    _repository_state,
    _resolve_repository_root,
)

_ROOT = Path(__file__).resolve().parents[1]
_SOURCE_ENVIRONMENT_KEYS = (
    "BRANESPACE_CORE_COMMIT",
    "BRANESPACE_CORE_ROOT",
    "BRANESPACE_REPO",
    "PYTHONHOME",
    "PYTHONPATH",
)
_INSTALLED_TEST_MODULES = (
    "test_local_vector_memory_contract",
    "test_local_vector_memory_management",
    "test_local_vector_memory_revectorization",
    "test_local_vector_memory_strategy",
    "test_local_vector_memory_structured_retention",
    "test_local_vector_memory_verification",
)
_SOURCE_TEST_MODULES = (
    *_INSTALLED_TEST_MODULES,
    "test_local_vector_memory_core_acceptance",
)
_EXPECTED_TEST_COUNTS = {"installed": 68, "source": 72}
_TEST_TIMEOUT_SECONDS = 180
_RUFF_TIMEOUT_SECONDS = 60
_PROCESS_CLEANUP_SECONDS = 5
_TRUSTED_CHILD_PATH = "/usr/bin:/bin"


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Run the Memory-owned unittest and Ruff gates against an installed "
            "Core artifact."
        )
    )
    parser.add_argument("--installed-core", action="store_true")
    parser.add_argument(
        "--_test-child", choices=("installed", "source"), help=argparse.SUPPRESS
    )
    parser.add_argument("--_provider-root", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--_expected-core-root", type=Path, help=argparse.SUPPRESS)
    return parser


def _parse_args(argv: list[str]) -> argparse.Namespace:
    parser = _parser()
    arguments = parser.parse_args(argv)
    if arguments._test_child is not None:
        if (
            arguments.installed_core
            or arguments._provider_root is None
            or arguments._expected_core_root is None
        ):
            parser.error("internal test-child arguments are invalid")
        return arguments
    if not arguments.installed_core:
        parser.error("--installed-core is required")
    return arguments


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve(strict=True).relative_to(root.resolve(strict=True))
    except OSError, ValueError:
        return False
    return True


def _installed_core_package_root(
    prefix: Path,
    *,
    purelib: Path | None = None,
) -> Path:
    raw_purelib = sysconfig.get_path("purelib") if purelib is None else str(purelib)
    if not isinstance(raw_purelib, str) or not raw_purelib:
        raise VerificationError("selected Python has no exact purelib path")
    if not prefix.is_absolute() or not Path(raw_purelib).is_absolute():
        raise VerificationError("selected Python prefix and purelib must be absolute")
    try:
        lexical_prefix = prefix.absolute()
        canonical_prefix = lexical_prefix.resolve(strict=True)
        lexical_purelib = Path(raw_purelib).absolute()
        canonical_purelib = lexical_purelib.resolve(strict=True)
        canonical_purelib.relative_to(canonical_prefix)
        package_root = lexical_purelib / "branespace"
        package_status = package_root.lstat()
        canonical_package_root = package_root.resolve(strict=True)
        init_path = package_root / "__init__.py"
        init_status = init_path.lstat()
        canonical_init_path = init_path.resolve(strict=True)
    except (OSError, ValueError) as error:
        raise VerificationError(
            "installed Core package is unavailable below selected Python purelib"
        ) from error
    if (
        lexical_prefix != canonical_prefix
        or lexical_purelib != canonical_purelib
        or not canonical_purelib.is_dir()
        or not stat.S_ISDIR(package_status.st_mode)
        or canonical_package_root != package_root
        or not stat.S_ISREG(init_status.st_mode)
        or canonical_init_path != init_path
    ):
        raise VerificationError(
            "installed Core package root is not one canonical purelib package"
        )
    return package_root


def _require_installed_core_spec(
    package_root: Path,
    *,
    spec: Any | None = None,
) -> Path:
    selected_spec = importlib.util.find_spec("branespace") if spec is None else spec
    expected_origin = package_root / "__init__.py"
    if (
        selected_spec is None
        or getattr(selected_spec, "loader", None) is None
        or getattr(selected_spec, "origin", None) != str(expected_origin)
        or tuple(getattr(selected_spec, "submodule_search_locations", ()) or ())
        != (str(package_root),)
    ):
        raise VerificationError(
            f"selected branespace import spec is not exact: {package_root}"
        )
    try:
        origin = Path(selected_spec.origin).absolute()
        canonical_origin = origin.resolve(strict=True)
        status = origin.lstat()
    except (OSError, TypeError) as error:
        raise VerificationError(
            "selected branespace import spec is unavailable"
        ) from error
    if (
        origin != expected_origin
        or canonical_origin != expected_origin
        or not stat.S_ISREG(status.st_mode)
    ):
        raise VerificationError(
            f"selected branespace import spec aliases another file: {origin}"
        )
    return origin


def _require_module_origin(module: Any, root: Path, *, label: str) -> Path:
    value = getattr(module, "__file__", None)
    if not isinstance(value, str):
        raise VerificationError(f"{label} has no file origin")
    origin = Path(value).resolve(strict=True)
    if not _is_within(origin, root):
        raise VerificationError(f"{label} resolved outside {root}: {origin}")
    return origin


def _require_installed_module_origin(
    module: Any,
    package_root: Path,
    *,
    label: str,
    exact_package: bool = False,
) -> Path:
    value = getattr(module, "__file__", None)
    if not isinstance(value, str):
        raise VerificationError(f"{label} has no file origin")
    if not Path(value).is_absolute():
        raise VerificationError(f"{label} has a non-absolute file origin: {value}")
    try:
        origin = Path(value).absolute()
        canonical_origin = origin.resolve(strict=True)
        status = origin.lstat()
        canonical_origin.relative_to(package_root)
    except (OSError, ValueError) as error:
        raise VerificationError(
            f"{label} resolved outside installed Core package: {value}"
        ) from error
    if (
        origin != canonical_origin
        or not stat.S_ISREG(status.st_mode)
        or (exact_package and origin != package_root / "__init__.py")
    ):
        raise VerificationError(
            f"{label} does not have one canonical installed origin: {origin}"
        )
    return origin


def _require_namespace_origin(module: Any, package_root: Path, *, label: str) -> Path:
    parts = label.split(".")
    if (
        parts[0] != "branespace"
        or len(parts) < 2
        or not all(p.isidentifier() for p in parts)
    ):
        raise VerificationError("Core namespace identity is invalid")
    expected = package_root.joinpath(*parts[1:])
    spec = getattr(module, "__spec__", None)
    locations = tuple(getattr(spec, "submodule_search_locations", ()) or ())
    if (
        getattr(module, "__name__", None) != label
        or getattr(module, "__file__", None) is not None
        or getattr(spec, "name", None) != label
        or getattr(spec, "origin", None) is not None
        or type(getattr(spec, "loader", None))
        is not importlib.machinery.NamespaceLoader
        or locations != (str(expected),)
        or tuple(getattr(module, "__path__", ())) != locations
        or expected.resolve(strict=True) != expected
        or not expected.is_dir()
    ):
        raise VerificationError(f"{label} has no exact selected namespace origin")
    return expected


def _require_loaded_core_origins(expected_root: Path, *, installed: bool) -> int:
    modules = tuple(
        (name, module)
        for name, module in sys.modules.items()
        if module is not None
        and (name == "branespace" or name.startswith("branespace."))
    )
    for name, module in modules:
        if getattr(module, "__file__", None) is None:
            package_root = expected_root if installed else expected_root / "branespace"
            _require_namespace_origin(module, package_root, label=name)
        elif installed:
            _require_installed_module_origin(module, expected_root, label=name)
        else:
            _require_module_origin(module, expected_root, label=name)
    if not modules:
        raise VerificationError("no Branespace Core modules were loaded")
    return len(modules)


ContractIdentity = tuple[str, str, str]
CapabilityReferenceShape = tuple[tuple[str, ContractIdentity], ...]


def _expected_manifest_references() -> tuple[
    CapabilityReferenceShape,
    CapabilityReferenceShape,
    tuple[str, ContractIdentity],
]:
    from branespace.kernel.domain.memory import memory_operations as memory
    from branespace.plugin_api.contracts.models import embed_v1, infer_structured_v1

    provides = (
        (
            memory.MEMORY_OBSERVE_CAPABILITY_NAME,
            (
                memory.MEMORY_OBSERVE_CONTRACT_STEWARD_PLUGIN_ID,
                memory.MEMORY_OBSERVE_CONTRACT_ID,
                memory.MEMORY_OBSERVE_CONTRACT_DIGEST,
            ),
        ),
        (
            memory.MEMORY_RECALL_CAPABILITY_NAME,
            (
                memory.MEMORY_RECALL_CONTRACT_STEWARD_PLUGIN_ID,
                memory.MEMORY_RECALL_CONTRACT_ID,
                memory.MEMORY_RECALL_CONTRACT_DIGEST,
            ),
        ),
        (
            memory.MEMORY_REVECTORIZE_CAPABILITY_NAME,
            (
                memory.MEMORY_REVECTORIZE_CONTRACT_STEWARD_PLUGIN_ID,
                memory.MEMORY_REVECTORIZE_CONTRACT_ID,
                memory.MEMORY_REVECTORIZE_CONTRACT_DIGEST,
            ),
        ),
        (
            memory.MEMORY_ITEMS_QUERY_CAPABILITY_NAME,
            (
                memory.MEMORY_ITEMS_QUERY_CONTRACT_STEWARD_PLUGIN_ID,
                memory.MEMORY_ITEMS_QUERY_CONTRACT_ID,
                memory.MEMORY_ITEMS_QUERY_CONTRACT_DIGEST,
            ),
        ),
        (
            memory.MEMORY_ITEM_FORGET_CAPABILITY_NAME,
            (
                memory.MEMORY_ITEM_FORGET_CONTRACT_STEWARD_PLUGIN_ID,
                memory.MEMORY_ITEM_FORGET_CONTRACT_ID,
                memory.MEMORY_ITEM_FORGET_CONTRACT_DIGEST,
            ),
        ),
    )
    requirements = (
        (
            infer_structured_v1.MODEL_INFER_CAPABILITY_NAME,
            (
                infer_structured_v1.MODEL_INFER_CONTRACT_STEWARD_PLUGIN_ID,
                infer_structured_v1.MODEL_INFER_STRUCTURED_CONTRACT_ID,
                infer_structured_v1.MODEL_INFER_STRUCTURED_CONTRACT_DIGEST,
            ),
        ),
        (
            embed_v1.MODEL_EMBED_CAPABILITY_NAME,
            (
                embed_v1.MODEL_EMBED_CONTRACT_STEWARD_PLUGIN_ID,
                embed_v1.MODEL_EMBED_CONTRACT_ID,
                embed_v1.MODEL_EMBED_CONTRACT_DIGEST,
            ),
        ),
    )
    return (
        provides,
        requirements,
        (
            "revectorize",
            provides[2][1],
        ),
    )


def _contract_identity(reference: Any) -> ContractIdentity:
    return (
        reference.steward_plugin_id,
        reference.contract_id,
        reference.contract_digest,
    )


def _require_exact_manifest_reference_shape(
    manifest: Any,
    *,
    provides: CapabilityReferenceShape,
    requirements: CapabilityReferenceShape,
    settings_action: tuple[str, ContractIdentity],
) -> None:
    actual_provides = manifest.capabilities.provides
    if len(actual_provides) != len(provides) or any(
        len(provided.contract_references) != 1 for provided in actual_provides
    ):
        raise VerificationError(
            f"Memory manifest must provide {len(provides)} singly referenced contracts"
        )
    if (
        tuple(
            (provided.name, _contract_identity(provided.contract_references[0]))
            for provided in actual_provides
        )
        != provides
    ):
        raise VerificationError(
            "Memory manifest provided contract identities or directions are not exact"
        )

    actual_requirements = manifest.capabilities.contract_requirements
    if (
        manifest.capabilities.requires != tuple(name for name, _ in requirements)
        or len(actual_requirements) != len(requirements)
        or any(len(requirement.accepts) != 1 for requirement in actual_requirements)
    ):
        raise VerificationError(
            "Memory manifest must require two singly referenced contracts"
        )
    if (
        tuple(
            (requirement.name, _contract_identity(requirement.accepts[0]))
            for requirement in actual_requirements
        )
        != requirements
    ):
        raise VerificationError(
            "Memory manifest required contract identities or directions are not exact"
        )

    if (
        len(manifest.settings_actions) != 1
        or manifest.settings_actions[0].id != settings_action[0]
        or _contract_identity(manifest.settings_actions[0].operation_contract_reference)
        != settings_action[1]
    ):
        raise VerificationError(
            "Memory revectorize settings action does not select its Core contract"
        )


def _require_manifest_compatibility(provider_root: Path) -> None:
    from branespace.app.runtime.plugins.manifest_io import load_plugin_manifest
    from branespace.kernel.domain.extensions.plugins import ManifestValidationPhase

    manifest = load_plugin_manifest(
        provider_root / "plugin.json",
        phase=ManifestValidationPhase.ACTIVATION,
    )
    provides, requirements, settings_action = _expected_manifest_references()
    _require_exact_manifest_reference_shape(
        manifest,
        provides=provides,
        requirements=requirements,
        settings_action=settings_action,
    )


def _result_is_exact(result: unittest.TestResult, *, expected_count: int) -> bool:
    return (
        result.testsRun == expected_count
        and not result.errors
        and not result.failures
        and not result.skipped
        and not result.expectedFailures
        and not result.unexpectedSuccesses
        and result.wasSuccessful()
    )


def _run_test_child(mode: str, provider_root: Path, expected_core_root: Path) -> int:
    if sys.version_info[:2] != (3, 14):
        raise VerificationError(
            f"Python 3.14 is required, got {sys.version.split()[0]}"
        )
    tests_root = provider_root / "tests"
    sys.path[:0] = [str(tests_root), str(provider_root)]
    if mode == "source":
        sys.path.insert(2, str(expected_core_root))
    else:
        _require_installed_invocation_flags()
        internally_selected = _installed_core_package_root(Path(sys.prefix))
        if expected_core_root != internally_selected:
            raise VerificationError(
                "installed child Core package root differs from selected Python"
            )
        _require_installed_core_spec(expected_core_root)

    import branespace

    if mode == "installed":
        core_origin = _require_installed_module_origin(
            branespace,
            expected_core_root,
            label="branespace",
            exact_package=True,
        )
    else:
        core_origin = _require_module_origin(
            branespace, expected_core_root, label="branespace"
        )
    _require_manifest_compatibility(provider_root)
    modules = _INSTALLED_TEST_MODULES if mode == "installed" else _SOURCE_TEST_MODULES
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.TestLoader().loadTestsFromNames(modules)
    )
    summary = {
        "core_modules": _require_loaded_core_origins(
            expected_core_root,
            installed=mode == "installed",
        ),
        "core_origin": str(core_origin),
        "errors": len(result.errors),
        "expected_failures": len(result.expectedFailures),
        "failures": len(result.failures),
        "mode": mode,
        "skipped": len(result.skipped),
        "tests_run": result.testsRun,
        "unexpected_successes": len(result.unexpectedSuccesses),
    }
    print(
        "memory-verifier-test-summary=" + json.dumps(summary, sort_keys=True),
        flush=True,
    )
    return int(not _result_is_exact(result, expected_count=_EXPECTED_TEST_COUNTS[mode]))


def _private_temp_root(value: Path) -> Path:
    try:
        root = value.absolute()
        status = root.lstat()
        resolved = root.resolve(strict=True)
    except OSError as error:
        raise VerificationError("private verifier temp root is unavailable") from error
    if (
        root != resolved
        or not stat.S_ISDIR(status.st_mode)
        or status.st_uid != os.geteuid()
        or stat.S_IMODE(status.st_mode) != 0o700
    ):
        raise VerificationError("private verifier temp root is not canonical")
    return root


def _controlled_environment(temp_root: Path) -> dict[str, str]:
    private_root = _private_temp_root(temp_root)
    return {
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "HOME": str(private_root),
        "LANG": "C",
        "LC_ALL": "C",
        "PATH": _TRUSTED_CHILD_PATH,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONHASHSEED": "0",
        "PYTHONNOUSERSITE": "1",
        "TMPDIR": str(private_root),
        "TZ": "UTC",
        "XDG_CACHE_HOME": str(private_root),
        "XDG_CONFIG_HOME": str(private_root),
    }


def _require_installed_mode_environment() -> None:
    configured = tuple(name for name in _SOURCE_ENVIRONMENT_KEYS if name in os.environ)
    if configured:
        raise VerificationError(
            "installed Core mode forbids source-path environment: "
            + ", ".join(configured)
        )


def _require_installed_invocation_flags(flags: Any = sys.flags) -> None:
    if not (
        flags.isolated == 1
        and flags.ignore_environment == 1
        and flags.no_user_site == 1
        and flags.safe_path
        and flags.dont_write_bytecode == 1
        and flags.no_site == 0
    ):
        raise VerificationError(
            "installed Core verification requires canonical Python -I -B flags"
        )


def _selected_interpreter(path: Path, *, prefix: Path) -> Path:
    if not path.is_absolute():
        raise VerificationError(f"selected Python path must be absolute: {path}")
    try:
        interpreter = path.absolute()
        required_prefix = prefix.resolve(strict=True)
        interpreter.relative_to(required_prefix)
        parent = interpreter.parent.resolve(strict=True)
        parent.relative_to(required_prefix)
        entry_status = interpreter.lstat()
        target = interpreter.resolve(strict=True)
    except (OSError, ValueError) as error:
        raise VerificationError(
            f"selected Python is outside its required prefix: {path}"
        ) from error
    if (
        not (stat.S_ISREG(entry_status.st_mode) or stat.S_ISLNK(entry_status.st_mode))
        or not target.is_file()
        or not os.access(interpreter, os.X_OK)
    ):
        raise VerificationError(f"selected Python is not executable: {interpreter}")
    return interpreter


def _process_group_exists(process_group: int) -> bool:
    try:
        os.killpg(process_group, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    process_group = process.pid
    if _process_group_exists(process_group):
        with suppress(ProcessLookupError):
            os.killpg(process_group, signal.SIGTERM)
    try:
        process.wait(timeout=_PROCESS_CLEANUP_SECONDS)
    except subprocess.TimeoutExpired:
        with suppress(ProcessLookupError):
            os.killpg(process_group, signal.SIGKILL)
        try:
            process.wait(timeout=_PROCESS_CLEANUP_SECONDS)
        except subprocess.TimeoutExpired as error:
            raise VerificationError(
                "verification process leader could not be reaped"
            ) from error
    if _process_group_exists(process_group):
        with suppress(ProcessLookupError):
            os.killpg(process_group, signal.SIGKILL)
        deadline = time.monotonic() + _PROCESS_CLEANUP_SECONDS
        while _process_group_exists(process_group) and time.monotonic() < deadline:
            time.sleep(0.02)
    if _process_group_exists(process_group):
        raise VerificationError("verification descendant process cleanup failed")


def _run_checked(
    command: tuple[str, ...],
    environment: dict[str, str],
    timeout: int,
    *,
    phase: str,
) -> None:
    print(f"verify-phase={phase}", flush=True)
    try:
        process = subprocess.Popen(
            command,
            cwd=_ROOT,
            env=environment,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as error:
        raise VerificationError(f"verification phase could not run: {phase}") from error
    try:
        return_code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired as error:
        _terminate_process_group(process)
        raise VerificationError(f"verification phase timed out: {phase}") from error
    except BaseException:
        _terminate_process_group(process)
        raise
    if _process_group_exists(process.pid):
        _terminate_process_group(process)
        raise VerificationError(f"verification phase left descendants: {phase}")
    if return_code != 0:
        raise VerificationError(f"verification phase failed: {phase}")


def _run_child(
    mode: str,
    provider_root: Path,
    expected_core_root: Path,
    interpreter: Path,
    environment: dict[str, str],
) -> None:
    _run_checked(
        (
            str(interpreter),
            "-I",
            "-B",
            str(Path(__file__).resolve()),
            "--_test-child",
            mode,
            "--_provider-root",
            str(provider_root),
            "--_expected-core-root",
            str(expected_core_root),
        ),
        environment,
        _TEST_TIMEOUT_SECONDS,
        phase=f"{mode}-tests",
    )


def _run_ruff(interpreter: Path, environment: dict[str, str]) -> None:
    ruff = (interpreter.parent / "ruff").resolve(strict=True)
    if (
        not ruff.is_file()
        or not os.access(ruff, os.X_OK)
        or not _is_within(ruff, interpreter.parent.parent)
    ):
        raise VerificationError(f"Ruff is unavailable beside selected Python: {ruff}")
    _run_checked(
        (str(ruff), "check", "--no-cache", "."),
        environment,
        _RUFF_TIMEOUT_SECONDS,
        phase="ruff-check",
    )
    _run_checked(
        (str(ruff), "format", "--check", "--no-cache", "."),
        environment,
        _RUFF_TIMEOUT_SECONDS,
        phase="ruff-format",
    )


def _verify_parent() -> dict[str, str]:
    if sys.version_info[:2] != (3, 14):
        raise VerificationError(
            f"Python 3.14 is required, got {sys.version.split()[0]}"
        )
    provider_root = _resolve_repository_root(_ROOT, label="Memory repository")
    provider_before = _repository_state(provider_root)
    _require_installed_mode_environment()
    _require_installed_invocation_flags()
    prefix = Path(sys.prefix)
    expected_core_root = _installed_core_package_root(prefix)
    interpreter = _selected_interpreter(Path(sys.executable), prefix=prefix)

    with tempfile.TemporaryDirectory(
        prefix="branespace-memory-verifier-",
        dir=str(Path("/tmp").resolve(strict=True)),
    ) as temporary:
        environment = _controlled_environment(Path(temporary).resolve(strict=True))
        _run_child(
            "installed",
            _ROOT,
            expected_core_root,
            interpreter,
            environment,
        )
        _run_ruff(interpreter, environment)
    if (
        _repository_state(provider_root, expected_commit=provider_before.commit)
        != provider_before
    ):
        raise VerificationError("Memory repository changed during verification")
    return {
        "core_mode": "installed",
        "provider_commit": provider_before.commit,
        "provider_subdirectory": _ROOT.relative_to(provider_root).as_posix(),
        "provider_tracked_digest": provider_before.tracked_digest,
        "result": "passed",
    }


def candidate_main() -> int:
    """Run the full source-only R&D check without release-cleanliness claims."""

    raw_core_root = os.environ.get("BRANESPACE_CORE_ROOT")
    if raw_core_root is None:
        print(
            "Memory candidate verification failed: BRANESPACE_CORE_ROOT is required",
            file=sys.stderr,
        )
        return 1
    try:
        core_root = _resolve_repository_root(
            Path(raw_core_root).expanduser().absolute(), label="Core repository"
        )
        provider_root = _resolve_repository_root(_ROOT, label="Memory repository")
        provider_before = _development_snapshot(provider_root)
        core_before = _development_snapshot(core_root)
        interpreter = _selected_interpreter(
            Path(sys.executable), prefix=Path(sys.prefix)
        )
        with tempfile.TemporaryDirectory(
            prefix="branespace-memory-candidate-",
            dir=str(Path("/tmp").resolve(strict=True)),
        ) as temporary:
            environment = _controlled_environment(Path(temporary).resolve(strict=True))
            _run_child("source", _ROOT, core_root, interpreter, environment)
            _run_ruff(interpreter, environment)
        if _development_snapshot(provider_root) != provider_before:
            raise VerificationError(
                "Memory repository changed during candidate verification"
            )
        if _development_snapshot(core_root) != core_before:
            raise VerificationError(
                "Core repository changed during candidate verification"
            )
    except (OSError, VerificationError) as error:
        print(f"Memory candidate verification failed: {error}", file=sys.stderr)
        return 1
    summary = {
        "core_commit": core_before[0],
        "core_status": "dirty_unpinned" if core_before[1] else "clean_unpinned",
        "provider_commit": provider_before[0],
        "provider_subdirectory": _ROOT.relative_to(provider_root).as_posix(),
        "provider_status": "dirty_unpinned" if provider_before[1] else "clean_unpinned",
        "verification_tier": "candidate_unpinned",
    }
    print(
        "NON-RELEASE: Local Vector Memory candidate verification passed; "
        "this does not satisfy installed-Core release verification."
    )
    print(json.dumps(summary, sort_keys=True, separators=(",", ":")))
    return 0


def main(argv: list[str] | None = None) -> int:
    try:
        arguments = _parse_args(sys.argv[1:] if argv is None else argv)
        if arguments._test_child is not None:
            return _run_test_child(
                arguments._test_child,
                arguments._provider_root.resolve(strict=True),
                arguments._expected_core_root.resolve(strict=True),
            )
        summary = _verify_parent()
    except (OSError, VerificationError) as error:
        print(f"Memory verification failed: {error}", file=sys.stderr)
        return 1
    print("memory-verifier-result=" + json.dumps(summary, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
