"""Pinned Node.js helper identity and its fixed, explicit installation."""

from __future__ import annotations

import hashlib
import json
import ntpath
import os
import posixpath
import re
import secrets
import shutil
import stat
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

from .devices import DeviceUnavailable, private_directory, state_root
from .native_process import (
    ProcessUnavailable,
    absolute_directory,
    absolute_executable,
    closed_environment,
    run_bounded,
)

NODE_MINIMUM = (22, 13)
BAILEYS_VERSION = "7.0.0-rc14"
HELPER_SOURCES = ("auth_state.mjs", "main.mjs", "messages.mjs", "package-lock.json", "package.json")
_MAX_NODE_BYTES = 512 * 1024 * 1024
_MAX_TREE_ENTRIES = 20_000
_MAX_TREE_BYTES = 512 * 1024 * 1024
_VERSION = re.compile(r"v([0-9]{1,4})\.([0-9]{1,4})\.([0-9]{1,4})")
# The C runtime may end Windows console output with CRLF.
_VERSION_OUTPUT = re.compile(_VERSION.pattern + r"\r?\n?")
_HELPER_DIRECTORY = re.compile(r"[0-9a-f]{32}")
_digests: dict[tuple, str] = {}
_versions: dict[tuple, tuple[int, int, int]] = {}
_digests_guard = threading.Lock()


def _system() -> str:
    """The running OS; tests replace this seam to exercise another OS's branch."""
    return sys.platform


class HelperUnavailable(RuntimeError):
    """A content-free helper identity failure."""


@dataclass(frozen=True, repr=False)
class Node:
    path: str
    digest: str
    version: tuple[int, int, int]

    @property
    def label(self) -> str:
        return ".".join(map(str, self.version))


@dataclass(frozen=True, repr=False)
class HelperIdentity:
    node_path: str
    node_digest: str
    helper_digest: str
    helper_dir: str


def _file_digest(path: Path) -> str:
    """SHA-256 of one regular file, memoized by its exact stat identity."""
    info = os.stat(path)
    key = (str(path), info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    with _digests_guard:
        cached = _digests.get(key)
    if cached is not None:
        return cached
    with path.open("rb") as stream:
        digest = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
    with _digests_guard:
        if len(_digests) > 50_000:
            _digests.clear()
        _digests[key] = digest
    return digest


def release_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "whatsapp_helper"


def release_digest() -> str:
    """Digest of this plugin release's helper sources, as staged by Core."""
    digest = hashlib.sha256()
    for name in HELPER_SOURCES:
        path = release_dir() / name
        digest.update(name.encode() + b"\0" + _file_digest(path).encode() + b"\n")
    return "sha256:" + digest.hexdigest()


def helper_dir() -> Path:
    return state_root() / "helper" / release_digest().removeprefix("sha256:")[:32]


def _fixed_nodes(system: str) -> tuple[str, ...]:
    if system == "darwin":
        return "/opt/homebrew/bin/node", "/usr/local/bin/node"
    if system == "linux":
        return (
            "/usr/local/bin/node",
            "/usr/bin/node",
            "/home/linuxbrew/.linuxbrew/bin/node",
            str(Path.home() / ".linuxbrew" / "bin" / "node"),
        )
    if system == "win32":
        # The official installer's default folder.
        base = os.environ.get("ProgramFiles")
        if absolute_directory(base, system="win32"):
            return (ntpath.join(base, "nodejs", "node.exe"),)
    return ()


def _node_candidates():
    system = _system()
    on_path = shutil.which("node")
    # A relative answer names the current directory, which Windows searches first.
    listed = (on_path,) if absolute_executable(on_path, system=system) else ()
    for candidate in (*_fixed_nodes(system), *listed):
        yield Path(candidate)
    if system == "win32":
        return
    versions = Path.home() / ".nvm" / "versions" / "node"
    found = []
    try:
        for entry in versions.iterdir():
            match = _VERSION.fullmatch(entry.name)
            if match and (entry / "bin" / "node").exists():
                found.append((tuple(map(int, match.groups())), entry / "bin" / "node"))
    except OSError:
        pass
    for _, path in sorted(found, reverse=True):
        yield path


def node_version(path: str) -> tuple[int, int, int] | None:
    """The executable's reported version, memoized by its exact stat identity."""
    try:
        info = os.stat(path)
    except OSError:
        return None
    key = (path, info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    with _digests_guard:
        if key in _versions:
            return _versions[key]
    try:
        result = run_bounded(
            (path, "--version"), timeout=5, limit=256, environment=environment(path)
        )
        match = _VERSION_OUTPUT.fullmatch(result.stdout.decode("ascii"))
    except ProcessUnavailable, UnicodeError, ValueError:
        return None
    if result.returncode or match is None:
        return None
    version = tuple(map(int, match.groups()))
    with _digests_guard:
        _versions[key] = version
    return version


def find_node() -> tuple[Node | None, tuple[int, int, int] | None]:
    """The first supported Node.js, or the version of an unsupported one found."""
    seen, too_old = set(), None
    for candidate in _node_candidates():
        try:
            resolved = candidate.resolve(strict=True)
            info = resolved.stat()
        except OSError:
            continue
        if resolved in seen or not stat.S_ISREG(info.st_mode) or not os.access(resolved, os.X_OK):
            continue
        seen.add(resolved)
        if not 0 < info.st_size <= _MAX_NODE_BYTES or "," in str(resolved):
            continue
        version = node_version(str(resolved))
        if version is None:
            continue
        if version[:2] < NODE_MINIMUM:
            too_old = too_old or version
            continue
        return Node(str(resolved), _file_digest(resolved), version), too_old
    return None, too_old


def _npm_folders(node: Path) -> tuple[Path, ...]:
    if _system() == "win32":
        # The official installer and zip keep npm beside node.exe.
        return (node.parent / "node_modules" / "npm",)
    if len(node.parents) < 2:
        return ()
    prefix = node.parents[1]
    return (
        prefix / "lib" / "node_modules" / "npm",
        prefix / "libexec" / "lib" / "node_modules" / "npm",
        # Debian's npm package: /usr/share/nodejs/npm beside /usr/bin/node.
        prefix / "share" / "nodejs" / "npm",
    )


def npm_cli(node: Node) -> Path | None:
    """npm's CLI script installed beside this exact Node.js."""
    for folder in _npm_folders(Path(node.path)):
        script = folder / "bin" / "npm-cli.js"
        if script.is_file():
            return script
    if _system() == "win32":
        return None
    npm = shutil.which("npm")
    if npm:
        script = Path(npm).resolve().parent / "npm-cli.js"
        if script.is_file() and script.parents[2].name == "node_modules":
            return script
    return None


def tree_digest(root: Path) -> str:
    """Relative paths, executable bits, file digests and symlink targets."""
    lines, entries, total = [], 0, 0
    pending = [root]
    while pending:
        directory = pending.pop()
        with os.scandir(directory) as iterator:
            for entry in iterator:
                entries += 1
                if entries > _MAX_TREE_ENTRIES:
                    raise HelperUnavailable("helper_tree_too_large")
                path = Path(entry.path)
                relative = path.relative_to(root).as_posix()
                if entry.is_junction():
                    # A Windows junction is not a symlink, yet it would lead outside the tree.
                    raise HelperUnavailable("helper_tree_unavailable")
                if entry.is_symlink():
                    lines.append(f"L\0{relative}\0{os.readlink(path)}\n")
                elif entry.is_dir(follow_symlinks=False):
                    pending.append(path)
                elif entry.is_file(follow_symlinks=False):
                    info = entry.stat(follow_symlinks=False)
                    total += info.st_size
                    if total > _MAX_TREE_BYTES:
                        raise HelperUnavailable("helper_tree_too_large")
                    executable = "1" if info.st_mode & 0o111 else "0"
                    lines.append(f"F\0{relative}\0{executable}\0{_file_digest(path)}\n")
                else:
                    raise HelperUnavailable("helper_tree_unavailable")
    digest = hashlib.sha256()
    for line in sorted(lines):
        digest.update(line.encode("utf-8", "surrogateescape"))
    return "sha256:" + digest.hexdigest()


def installed_digest() -> str | None:
    """The installed helper's pinned tree digest, or None when not current."""
    directory = helper_dir()
    try:
        info = os.lstat(directory)
    except FileNotFoundError:
        return None
    except OSError:
        raise HelperUnavailable("helper_unavailable") from None
    # lstat reports a Windows junction as a plain directory; refuse it like a symlink.
    if not stat.S_ISDIR(info.st_mode) or directory.is_junction() or "," in str(directory):
        raise HelperUnavailable("helper_unavailable")
    try:
        for name in HELPER_SOURCES:
            if (directory / name).read_bytes() != (release_dir() / name).read_bytes():
                return None
        package = json.loads(
            (directory / "node_modules/@whiskeysockets/baileys/package.json").read_text("utf-8")
        )
        if type(package) is not dict or package.get("version") != BAILEYS_VERSION:
            return None
        return tree_digest(directory)
    except OSError, UnicodeError, ValueError, RecursionError:
        return None


def identity(node: Node) -> HelperIdentity | None:
    digest = installed_digest()
    if digest is None:
        return None
    return HelperIdentity(node.path, node.digest, digest, str(helper_dir()))


def require_identity(settings) -> HelperIdentity:
    """Re-derive the exact pinned Node.js and helper; any drift fails closed."""
    node, _ = find_node()
    current = identity(node) if node else None
    if current is None or (
        settings["node_path"],
        settings["node_digest"],
        settings["helper_digest"],
    ) != (
        current.node_path,
        current.node_digest,
        current.helper_digest,
    ):
        raise HelperUnavailable("helper_identity_changed")
    return current


def environment(node_path: str) -> dict[str, str]:
    # A closed environment: no NODE_OPTIONS, npm configuration or proxy injection.
    folder = (ntpath if _system() == "win32" else posixpath).dirname(node_path)
    return {**closed_environment((folder,)), "NODE_ENV": "production"}


def command(current: HelperIdentity, mode: str, device: Path) -> tuple[str, ...]:
    """Node's permission model limits files to the helper and one device folder."""
    if mode not in ("link", "session", "logout") or "," in str(device):
        raise HelperUnavailable("helper_unavailable")
    directory = current.helper_dir
    return (
        current.node_path,
        "--no-addons",
        "--permission",
        f"--allow-fs-read={directory}",
        f"--allow-fs-read={device}",
        f"--allow-fs-write={device}",
        str(Path(directory) / "main.mjs"),
        mode,
        str(device),
    )


def install(node: Node) -> tuple[str, str]:
    """Install the locked dependencies. Returns (state, reason_code)."""
    script = npm_cli(node)
    if script is None:
        return "failed", "npm_missing"
    try:
        root = private_directory(state_root() / "helper")
    except DeviceUnavailable:
        return "failed", "state_directory_unavailable"
    staging = root / (".staging-" + secrets.token_hex(8))
    try:
        staging.mkdir(mode=0o700)
        for name in HELPER_SOURCES:
            (staging / name).write_bytes((release_dir() / name).read_bytes())
            os.chmod(staging / name, 0o600)
        env = environment(node.path)
        # Install scripts and peer/optional media libraries are never run or added.
        result = run_bounded(
            (
                node.path,
                str(script),
                "ci",
                "--omit=peer",
                "--omit=dev",
                "--ignore-scripts",
                "--no-audit",
                "--no-fund",
                "--no-update-notifier",
                "--loglevel=error",
            ),
            timeout=220,
            environment=env,
            cwd=str(staging),
        )
        if result.returncode:
            return "outcome_unknown", "helper_install_incomplete"
        check = run_bounded(
            (
                node.path,
                "--no-addons",
                "--input-type=module",
                "-e",
                "await import('@whiskeysockets/baileys'); await import('qrcode'); await import('pino');",
            ),
            timeout=30,
            limit=4096,
            environment=env,
            cwd=str(staging),
        )
        if check.returncode:
            return "outcome_unknown", "helper_check_failed"
        final = root / release_digest().removeprefix("sha256:")[:32]
        previous = None
        if final.exists():
            previous = root / (".previous-" + secrets.token_hex(8))
            final.rename(previous)
        staging.rename(final)
        for entry in root.iterdir():
            if (
                entry != final
                and not entry.is_symlink()
                and entry.is_dir()
                and (_HELPER_DIRECTORY.fullmatch(entry.name) or entry.name.startswith(".previous-"))
            ):
                shutil.rmtree(entry, ignore_errors=True)
        return "completed", "helper_installed"
    except ProcessUnavailable as exc:
        return ("outcome_unknown" if exc.started else "failed"), exc.code
    except OSError, UnicodeError:
        return "outcome_unknown", "helper_install_incomplete"
    finally:
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
