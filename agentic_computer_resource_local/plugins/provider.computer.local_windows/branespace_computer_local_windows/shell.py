"""Observe the optional inbox Windows PowerShell executable without launching it."""

from __future__ import annotations

import ctypes as c
import hashlib
import os
import stat
from pathlib import Path, PureWindowsPath

from branespace.plugin_api.contracts.computer.trusted_host_v1 import ComputerResourceShellProfile

from .errors import WindowsNativeUnavailable
from .native import NativeApi

_MAX_IMAGE_BYTES = 16 * 1024 * 1024


def _shell_path(system_directory: str) -> PureWindowsPath:
    directory = PureWindowsPath(system_directory)
    if (
        not directory.is_absolute()
        or len(directory.drive) != 2
        or not directory.drive[0].isascii()
        or not directory.drive[0].isalpha()
        or directory.drive[1] != ":"
        or ".." in directory.parts
        or str(directory) != system_directory
    ):
        raise WindowsNativeUnavailable()
    return directory / "WindowsPowerShell" / "v1.0" / "powershell.exe"


def _route(path: Path) -> tuple:
    observations = []
    for ancestor in reversed(path.parents):
        info = ancestor.lstat()
        if (
            not stat.S_ISDIR(info.st_mode)
            or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
            or not info.st_ino
        ):
            raise WindowsNativeUnavailable()
        observations.append((info.st_dev, info.st_ino))
    return tuple(observations)


def _file_identity(info: os.stat_result) -> tuple:
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT
        or not info.st_ino
        or not 0 < info.st_size <= _MAX_IMAGE_BYTES
    ):
        raise WindowsNativeUnavailable()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _require_inbox_product(path: Path) -> None:
    # Read the native file's localized PE version information as data. The
    # translation's internal/original names are invariant across display languages.
    version = c.WinDLL("version.dll", winmode=0x800)  # LOAD_LIBRARY_SEARCH_SYSTEM32
    size_of = version.GetFileVersionInfoSizeW
    size_of.argtypes, size_of.restype = [c.c_wchar_p, c.POINTER(c.c_uint32)], c.c_uint32
    read = version.GetFileVersionInfoW
    read.argtypes, read.restype = [c.c_wchar_p, c.c_uint32, c.c_uint32, c.c_void_p], c.c_int
    query = version.VerQueryValueW
    query.argtypes = [c.c_void_p, c.c_wchar_p, c.POINTER(c.c_void_p), c.POINTER(c.c_uint)]
    query.restype = c.c_int
    size = size_of(str(path), None)
    if not 0 < size <= 1024 * 1024:
        raise WindowsNativeUnavailable()
    data = c.create_string_buffer(size)
    if not read(str(path), 0, size, data):
        raise WindowsNativeUnavailable()

    pointer, length = c.c_void_p(), c.c_uint()
    if not query(data, r"\VarFileInfo\Translation", c.byref(pointer), c.byref(length)):
        raise WindowsNativeUnavailable()
    if not pointer.value or not 4 <= length.value <= 256 or length.value % 4:
        raise WindowsNativeUnavailable()
    translations = (c.c_uint16 * (length.value // 2)).from_buffer_copy(
        c.string_at(pointer.value, length.value)
    )
    for language, codepage in zip(translations[::2], translations[1::2], strict=True):
        prefix = rf"\StringFileInfo\{language:04x}{codepage:04x}"
        for field, expected in (
            ("InternalName", {"powershell", "powershell.exe"}),
            ("OriginalFilename", {"powershell.exe", "powershell.exe.mui"}),
            ("CompanyName", {"microsoft corporation"}),
        ):
            if not query(data, prefix + "\\" + field, c.byref(pointer), c.byref(length)):
                break
            if not pointer.value or not 1 < length.value <= 128:
                break
            if c.wstring_at(pointer.value, length.value - 1).casefold() not in expected:
                break
        else:
            return
    raise WindowsNativeUnavailable()


def _executable_revision(path: Path) -> str:
    route = _route(path)
    identity = _file_identity(path.lstat())
    with path.open("rb") as stream:
        if _file_identity(os.fstat(stream.fileno())) != identity:
            raise WindowsNativeUnavailable()
        _require_inbox_product(path)
        data = stream.read(identity[2] + 1)
        if (
            len(data) != identity[2]
            or _file_identity(os.fstat(stream.fileno())) != identity
            or _file_identity(path.lstat()) != identity
            or _route(path) != route
        ):
            raise WindowsNativeUnavailable()
    return "sha256:" + hashlib.sha256(data).hexdigest()


def inbox_powershell_profiles() -> tuple[ComputerResourceShellProfile, ...]:
    try:
        api = NativeApi()
        path = _shell_path(api.directory(api.system_directory))
        return (
            ComputerResourceShellProfile(
                shell_profile_id="shell.windows.powershell.desktop.v1",
                executable=str(path),
                executable_revision=_executable_revision(Path(path)),
                dialect_id="shell.powershell.desktop.v1",
            ),
        )
    except OSError, ValueError, WindowsNativeUnavailable:
        return ()
