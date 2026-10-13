"""Open one fixed web page or local HTML page in the user's own browser.

macOS: /usr/bin/open through the bounded runner, as before.
Linux: an absolute xdg-open, only inside a graphical session. It runs detached
in its own session, so a browser it starts in the foreground is never killed;
its exit status is awaited for a bounded time.
Windows: os.startfile (ShellExecute), with no subprocess.
Elsewhere: unavailable, so callers show the address for manual use.

opener_available() answers, opening nothing, whether that opener exists here,
so a caller can offer the manual path instead of an action that must fail.

The stdlib webbrowser module is deliberately unused: it may choose a console
browser that takes over the server's terminal and blocks.
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import threading

from .native_process import (
    ProcessUnavailable,
    absolute_directory,
    closed_environment,
    run_bounded,
)

MAX_TARGET_CHARS = 16_384
# A desktop session's own variables; xdg-open and the browser need them.
_DESKTOP = (
    "DBUS_SESSION_BUS_ADDRESS",
    "DESKTOP_SESSION",
    "DISPLAY",
    "WAYLAND_DISPLAY",
    "XAUTHORITY",
    "XDG_CONFIG_DIRS",
    "XDG_CONFIG_HOME",
    "XDG_CURRENT_DESKTOP",
    "XDG_DATA_DIRS",
    "XDG_DATA_HOME",
    "XDG_RUNTIME_DIR",
    "XDG_SESSION_DESKTOP",
    "XDG_SESSION_TYPE",
    "KDE_FULL_SESSION",
    "KDE_SESSION_VERSION",
    "GNOME_DESKTOP_SESSION_ID",
    "BROWSER",
    "LANG",
    "LANGUAGE",
    "LC_ALL",
)
_OPENER_PATH = "/usr/local/bin:/usr/bin:/bin:/snap/bin"


def _system() -> str:
    """The running OS; tests replace this seam to exercise another OS's branch."""
    return sys.platform


def _valid_target(target, system: str) -> bool:
    """A web address or an absolute .html file; never an option or other file type."""
    if type(target) is not str or not 0 < len(target) <= MAX_TARGET_CHARS:
        return False
    if any(ord(c) < 32 or ord(c) == 127 for c in target):
        return False
    if target.startswith(("https://", "http://")):
        return True
    # Opening any other file hands it to its registered handler, perhaps a program.
    return absolute_directory(target, system=system) and target.lower().endswith((".html", ".htm"))


def _desktop_environment() -> dict[str, str]:
    environment = closed_environment()
    environment["PATH"] = _OPENER_PATH
    for name in _DESKTOP:
        value = os.environ.get(name)
        if type(value) is str and value and "\0" not in value:
            environment[name] = value
    return environment


def _xdg_open() -> str | None:
    found = shutil.which("xdg-open")
    if not found or not os.path.isabs(found):
        return None
    try:
        resolved = os.path.realpath(found, strict=True)
        info = os.stat(resolved)
    except OSError, ValueError:
        return None
    if not stat.S_ISREG(info.st_mode) or not os.access(resolved, os.X_OK):
        return None
    # The validated absolute name itself, so the program still sees argv[0] xdg-open.
    return found


def _graphical_session() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _open_linux(target: str, timeout: float) -> bool:
    if not _graphical_session():
        return False
    opener = _xdg_open()
    if opener is None:
        return False
    try:
        process = subprocess.Popen(
            (opener, target),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            env=_desktop_environment(),
            cwd="/",
            start_new_session=True,
            close_fds=True,
        )
    except OSError:
        return False
    try:
        return process.wait(timeout=timeout) == 0
    except subprocess.TimeoutExpired:
        # Still running: perhaps the browser itself. It is left alone (reaped
        # whenever it exits), and the caller reports an uncertain outcome.
        threading.Thread(target=process.wait, name="open-target-reaper", daemon=True).start()
        raise ProcessUnavailable("process_timeout", started=True) from None


def _open_windows(target: str, timeout: float) -> bool:
    outcome = {}

    def launch():
        try:
            os.startfile(target)
            outcome["opened"] = True
        except OSError, ValueError:
            outcome["opened"] = False

    thread = threading.Thread(target=launch, name="open-target", daemon=True)
    thread.start()
    thread.join(timeout)
    if thread.is_alive():
        raise ProcessUnavailable("process_timeout", started=True)
    return outcome.get("opened") is True


def opener_available() -> bool:
    """Whether open_target has an opener to try on this computer. Starts nothing.

    True is no promise that a browser will show the page; open_target still
    reports refusal and uncertainty.
    """
    system = _system()
    if system == "darwin":
        return os.path.isfile("/usr/bin/open") and os.access("/usr/bin/open", os.X_OK)
    if system == "linux":
        return _graphical_session() and _xdg_open() is not None
    if system == "win32":
        return callable(getattr(os, "startfile", None))
    return False


def open_target(target: str, *, timeout: float = 10) -> bool:
    """Open ``target``: True when the OS accepted it, False when it could not start.

    Raises ProcessUnavailable (started=True) when the outcome is unknown, and
    ValueError for a target that is not a web address or absolute .html file.
    """
    system = _system()
    if not _valid_target(target, system):
        raise ValueError("invalid_open_target")
    if type(timeout) not in (int, float) or not 0 < timeout <= 60:
        raise ValueError("invalid_open_timeout")
    if system == "darwin":
        result = run_bounded(
            ("/usr/bin/open", target), timeout=timeout, environment=closed_environment()
        )
        return result.returncode == 0
    if system == "linux":
        return _open_linux(target, timeout)
    if system == "win32":
        return _open_windows(target, timeout)
    return False
