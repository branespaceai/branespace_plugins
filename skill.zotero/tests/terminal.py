"""The pseudo-terminal on which test_setup.py follows the setup, acting like a user's terminal,
the shells it pastes in, and the shells and locales that run the key lines without a terminal.

Kept apart from test_setup.py since 2026-12-10, when the tests of the key block's second line
took that file past the 900 lines that test_repository_hygiene.py allows; the list of shells
followed when the tests of the review's fixes took it there again, the shells and locales
without a terminal when the tests of the later fixes did, and the shell's environment on the
terminal and the function that runs the key lines without one when the tests of the fixes of
2026-12-11 did.
"""

from __future__ import annotations

import contextlib
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import time
import unittest
from collections.abc import Callable
from pathlib import Path

from tests.support import KEY_PROMPT

PASTE_MODE_ON, PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# The line the key lines print last, as the terminal shows it; not the block's own echo, which
# holds `%s` in its place.
_REPORTED = re.compile(rb"Zotero key file: (?!%s)[^\r\n]*\r\n")
CONTROL_C = b"\x03"
CONTROL_D = b"\x04"
CONTROL_Z = b"\x1a"
CONTROL_BACKSLASH = b"\x1c"
# Typed after the block: what the shell still holds. Its output, unlike its echo, has no %s.
CHECK = 'printf \'CHECK:[%s][%s][%s]\\n\' "${ZOTERO_KEY-unset}" "${ZOTERO_FILE-unset}" "$(umask -S)"'
_CHECKED = re.compile(rb"CHECK:\[(?!%s)[^\r\n]*\r\n")
CLEAN = "CHECK:[unset][unset][u=rwx,g=rx,o=rx]"


def pty_env(home: str, path: str = "/usr/bin:/bin") -> dict[str, str]:
    """The environment of the shell on the pseudo-terminal, in a temporary home."""
    return {"HOME": home, "PATH": path, "TERM": "xterm-256color", "LANG": "C", "PS1": "$ ",
            "HISTFILE": str(Path(home, "history"))}


def paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                   value: str, *, suspend: bool = False, paste_again: bool = False,
                   checkpoint: Callable[[], None] | None = None, interrupt: bool = False,
                   end_of_input: bool = False, stop_at: str = "", quit_at: str = "",
                   check: str = CHECK) -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the key and press Return;
    then type `check`, and exit.

    Before the key, `suspend` presses Control-Z and then types `fg` and Return, as a user would
    whether or not that stopped the block, and `paste_again` pastes the block once more, as from
    a clipboard that still holds it; after either, the block must ask again. `checkpoint` runs
    just before the key is pasted; with no `value`, nothing is pasted, and the block must end by
    itself with its report, as when bash's TMOUT ends `read`. After the key, `interrupt` presses
    Control-C instead of Return, and `end_of_input` Control-D, and once more if the block still
    asks (bash takes the first one as the end of a line without a line break). With `stop_at`,
    it presses Return, then Control-Z once the screen shows that text, and types `fg` and Return
    once the shell's line editor is back; with `quit_at`, it presses Control-\\ there instead and
    goes on once the line editor is back, without waiting for a report.

    Like a real terminal, the pty wraps a paste in bracketed-paste markers only while the shell
    has turned that mode on, Return sends CR, and input goes out a little at a time while the
    screen is read. Each step waits until the shell has printed nothing for a moment and the tty
    or the screen shows the state it needs; the deadline only ends a test that would otherwise
    hang, and then the terminal's foreground process group and the shell are killed. Returns
    the steps that never came, everything the screen showed and the shell's wait status. Adapted
    from skill.activecampaign's tests/test_setup.py."""
    import pty
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # The child becomes the shell.
        try:
            # As a terminal does, start the shell with SIGINT and SIGTSTP at their defaults and
            # unblocked. bash (3.2 and 5.2) hands an ignored or blocked SIGINT and a blocked
            # SIGTSTP on to the block: under a runner that ignores SIGINT, as a background job of
            # a non-interactive shell does, Control-C would not end the block, and with SIGTSTP
            # blocked, Control-Z would not stop one without the trap.
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            signal.signal(signal.SIGTSTP, signal.SIG_DFL)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT, signal.SIGTSTP})
            os.execve(argv[0], argv, environment)
        finally:
            os._exit(127)
    os.set_blocking(fd, False)
    screen = bytearray()
    missed: list[str] = []

    def read_screen(seconds: float) -> bool:
        """Read what the shell prints within `seconds`; False once it has closed the terminal."""
        if not select.select([fd], [], [], seconds)[0]:
            return True
        try:
            chunk = os.read(fd, 65536)
        except BlockingIOError:
            return True
        except OSError:
            return False
        screen.extend(chunk)
        return bool(chunk)

    def send(step: str, data: bytes) -> bool:
        """Type or paste `data`, reading the screen meanwhile. One blocking write of more than the
        pty's input queue (about 1 KiB on macOS) would deadlock with a shell that waits for its
        own output to be read, as zsh does when it sets the tty between pasted lines."""
        deadline = time.monotonic() + 15
        while data:
            readable, writable = select.select([fd], [fd], [], 0.3)[:2]
            if (readable and not read_screen(0)) or time.monotonic() > deadline:
                missed.append(step)
                return False
            if writable:
                with contextlib.suppress(BlockingIOError):
                    data = data[os.write(fd, data[:256]):]
        return True

    def settle(step: str, until: Callable[[], bool]) -> bool:
        deadline = time.monotonic() + 15
        while True:
            size = len(screen)
            if not read_screen(0.3) or time.monotonic() > deadline:
                missed.append(step)
                return False
            if len(screen) == size and until():
                return True

    def editing() -> bool:
        # The shell's line editor reads one key at a time, with ICANON off.
        return not termios.tcgetattr(fd)[3] & termios.ICANON

    def asked() -> bool:
        modes = termios.tcgetattr(fd)[3]
        return (screen.endswith(KEY_PROMPT.encode()) and bool(modes & termios.ICANON)
                and not modes & termios.ECHO)

    def reported() -> bool:
        return _REPORTED.search(screen) is not None

    def paste(step: str, text: str) -> bool:
        data = text.encode()
        if screen.rfind(PASTE_MODE_ON) > screen.rfind(PASTE_MODE_OFF):
            data = b"\x1b[200~" + data + b"\x1b[201~"
        return send(step, data)

    def follow_the_setup() -> None:
        # Each step returns at the first state that never comes.
        if not settle("line editor", editing):
            return
        if prelude and not (send("prelude", prelude.encode() + b"\r")
                            and settle("line editor after the prelude", editing)):
            return
        if not (paste("paste the block", block) and settle("pasted block", lambda: True)
                and send("Return after the block", b"\r") and settle("key prompt", asked)):
            return
        # If Control-Z stopped the block, the shell's prompt is back and `fg` resumes it; if
        # not, the block reads `fg` as a line typed at its prompt.
        if suspend and not (send("Control-Z", CONTROL_Z)
                            and settle("after Control-Z", lambda: True)
                            and send("type fg", b"fg\r")
                            and settle("key prompt after fg", asked)):
            return
        if paste_again and not (paste("paste the block again", block)
                                and settle("key prompt after the second paste", asked)):
            return
        if checkpoint is not None:
            checkpoint()
        if not value:
            if not settle("report without a key", reported):
                return
        elif not paste("paste the key", value):
            return
        elif interrupt:
            if not send("Control-C", CONTROL_C):
                return
        elif end_of_input:
            if not (send("Control-D", CONTROL_D) and settle("after Control-D", lambda: True)
                    and (not asked() or send("Control-D again", CONTROL_D))
                    and settle("report", reported)):
                return
        elif quit_at:
            if not (send("Return after the key", b"\r")
                    and settle(quit_at, lambda: quit_at.encode() in screen)
                    and send("Control-\\ after the read", CONTROL_BACKSLASH)):
                return
        elif not (send("Return after the key", b"\r")
                  and (not stop_at
                       or (settle(stop_at, lambda: stop_at.encode() in screen)
                           and send("Control-Z after the read", CONTROL_Z)
                           and settle("line editor after Control-Z", editing)
                           and send("type fg", b"fg\r")))
                  and settle("report", reported)):
            return
        checks = len(_CHECKED.findall(screen))
        if not (settle("line editor after the block", editing)
                and send("type the check", check.encode() + b"\r")
                and settle("check", lambda: len(_CHECKED.findall(screen)) > checks and editing())
                and send("type exit", b"exit\r")):
            return
        deadline = time.monotonic() + 15
        while read_screen(0.05):
            if time.monotonic() > deadline:
                missed.append("exit")
                return

    try:
        follow_the_setup()
    except BaseException:
        missed.append("the test itself failed")
        raise
    finally:
        if missed:
            # A block left waiting for a stopped command (zsh, with Control-Z still ignored in
            # the block) runs in a process group of its own: kill the terminal's foreground group
            # first, then the shell. Once the shell has closed the terminal, tcgetpgrp gives 0
            # (macOS and Linux), and killpg(0) would kill this test's own group, the runner too.
            with contextlib.suppress(OSError):
                group = os.tcgetpgrp(fd)
                if 0 < group != os.getpgrp():
                    os.killpg(group, signal.SIGKILL)
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, screen.decode("utf-8", "replace"), status


# Shown by a stand-in that ignores Control-Z and waits until `fg` resumes it.
WAITS = "stand-in waits for Control-Z"


def waiting_stand_in(path: Path, *command: str) -> None:
    """Write a stand-in that shows WAITS, ignores Control-Z and waits until `fg` resumes the job
    (at most 10 seconds), then runs `command` with its own arguments and Control-Z at its default.
    It is Python, which starts no other process while it waits. So Control-Z stops only the
    block's shell, and `fg` resumes no stopped command with it: when a zsh 5.9 subshell and its
    command both stop, `fg` now and then resumes the subshell first, which then takes the command
    for stopped and spins without reaping it, with or without the block's traps and in a plain
    `( ... )` too (a race in zsh; Control-C ends it). Adapted from skill.todoist's
    tests/test_setup.py."""
    path.write_text(
        f"#!{sys.executable}\nimport os, signal, sys, time\nresumed = []\n"
        "signal.signal(signal.SIGTSTP, signal.SIG_IGN)\n"
        "signal.signal(signal.SIGCONT, lambda *_: resumed.append(1))\n"
        f"print({WAITS!r}, file=sys.stderr, flush=True)\n"
        "deadline = time.monotonic() + 10\n"
        "while not resumed and time.monotonic() < deadline:\n    time.sleep(0.05)\n"
        "signal.signal(signal.SIGTSTP, signal.SIG_DFL)\n"
        f"os.execv({command[0]!r}, [*{list(command)!r}, *sys.argv[1:]])\n",
        encoding="utf-8",
    )
    path.chmod(0o755)


def core_files_can_be_turned_on() -> bool:
    """Whether a shell here may turn core files on with `ulimit -c unlimited`: only where the hard
    core-file limit is unlimited, as on macOS and in a container with Docker Desktop's defaults.
    Under a lower hard limit, bash refuses that command and zsh sets the soft limit to the hard
    one, 0 under `* hard core 0` in limits.conf, so what the block runs could inherit no core
    files without its `ulimit -c 0` too."""
    import resource

    return resource.getrlimit(resource.RLIMIT_CORE)[1] == resource.RLIM_INFINITY


def core_files_land_here() -> bool:
    """Whether a core file lands as `core` in the current folder of the process that dumps it, as
    on Linux when /proc/sys/kernel/core_pattern is `core` and core_uses_pid is 0, and whether a
    shell here may turn core files on with `ulimit -c unlimited`. Elsewhere (macOS, or a
    core_pattern that hands core files to systemd-coredump or apport) the core-file test skips."""
    try:
        pattern = Path("/proc/sys/kernel/core_pattern").read_text(encoding="utf-8").strip()
        with_pid = Path("/proc/sys/kernel/core_uses_pid").read_text(encoding="utf-8").strip()
    except OSError:
        return False
    return pattern == "core" and with_pid == "0" and core_files_can_be_turned_on()


# The file in the home folder to which the DEBUG trap of the variant with `set -T` appends `$_`
# before each command.
TRAP_LOG = "debug-trap"


def files_holding(home: str, value: str, but: Path | None = None) -> list[str]:
    """The files under `home`, other than `but`, that hold `value`, such as the shell's history,
    TRAP_LOG or a core file."""
    return [path.relative_to(home).as_posix() for path in sorted(Path(home).rglob("*"))
            if path.is_file() and path != but and value.encode() in path.read_bytes()]


def printed_after_the_question(screen: str, line: str) -> int:
    """How often the screen shows `line`, ended as the terminal ends it, after the block's last
    question: only what the block printed then, not its echo, which comes before and holds the
    words of its report too."""
    return screen.rpartition(KEY_PROMPT)[2].count(line.removesuffix("\n") + "\r\n")


def bash_and_zsh() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files, to run the key
    lines without a terminal."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name)
        if program:
            shells[name] = [program, *options]
    return shells


def locales_to_try() -> list[str]:
    """The C locale, and a UTF-8 locale where one is installed."""
    try:
        listed = subprocess.run(
            ["locale", "-a"], capture_output=True, text=True, timeout=30, check=False
        ).stdout.split()
    except OSError:
        listed = []
    utf8 = [name for name in ("en_US.UTF-8", "en_US.utf8", "C.UTF-8", "C.utf8") if name in listed]
    return ["C", *utf8[:1]]


def run_key_lines(command: list[str], script: str, home: str, key: str, locale: str = "C"):
    """Run `script`, the key lines or the path of a file holding them, with `command` from
    bash_and_zsh (less its `-c` for a file), in a temporary home and `locale`, without a terminal,
    with `key` and a line break as its input."""
    return subprocess.run(
        [*command, script], input=f"{key}\n", capture_output=True, text=True, encoding="utf-8",
        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale, "LC_ALL": locale}, cwd=home,
        timeout=30, check=False,
    )


def _bash_version(bash: str) -> tuple[int, ...]:
    result = subprocess.run(
        [bash, "--noprofile", "--norc", "-c", 'echo "${BASH_VERSINFO[0]} ${BASH_VERSINFO[1]}"'],
        capture_output=True, text=True, timeout=30, check=False,
    )
    return tuple(int(part) for part in result.stdout.split())


def pty_variants(case: unittest.TestCase) -> dict[str, tuple[str, list[str], str]]:
    """The shell's path, options and prelude: bash without bracketed paste, as macOS's bash 3.2
    runs, plain and with a DEBUG trap that `set -T` or `extdebug` passes on to the block (in bash
    5.1 and 5.2 the trap handed the terminal back to the shell after the block's `chmod`, and the
    block stopped in `read -rs`; with `set -T`, the trap appends `$_` to TRAP_LOG in the home
    folder, where it wrote the key after the save line without the block's `trap - DEBUG`, in any
    bash), bash with bracketed paste where bash 4.4 or newer runs, and, where installed, zsh with
    and without bracketed paste and with POSIX_JOBS, which leaves job control on in the block.
    Each starts from umask 022, so that CHECK shows whether the block's umask 077 stayed
    behind."""
    # What each part of the key lines has a behaviour test in, found by removing it:
    # - `set +m`: zsh with POSIX_JOBS only, which without it refuses `trap '' TSTP` ("can't trap
    #   SIGTSTP in interactive shells") and ends the block before its first prompt.
    # - `trap '' TSTP`: Control-Z at the prompt, in every variant but zsh with POSIX_JOBS, which
    #   ignores Control-Z there anyway; that variant does not exercise the trap.
    # - `trap - DEBUG`: the two DEBUG-trap variants where bash 5.1 or 5.2 runs, as in a Linux
    #   container, where they stop in `read -rs`; and in any bash, macOS's 3.2 included, the
    #   variant with `set -T`, whose trap appends `$_` to TRAP_LOG: after the save line `$_` holds
    #   the key, which the pastes that save it then find there (files_holding).
    # - `trap - TSTP`: Control-Z while the key is saved, in every variant: without it, nothing
    #   stops there, since the stand-in `rm` ignores Control-Z as well.
    # - `ulimit -c 0`: Control-\ while the key is saved, with core files on, in every variant, but
    #   only where a core file lands as `core` in the current folder (core_files_land_here), as
    #   in a container when the Docker host's core_pattern is `core`, as on Docker Desktop; the
    #   test skips on macOS. Where the hard core-file limit is unlimited, as on macOS and in that
    #   container (core_files_can_be_turned_on), the stand-ins of the xtrace test check that they
    #   inherit no core files from a shell that turned them on; elsewhere that check reports a
    #   skip.
    # - The checks in the loop: `fg` after Control-Z and the second paste, in every variant, and
    #   the values in REFUSED. Without the length line, `fg` and the block's `done` pass the
    #   `case` line, so those pastes still fail; the length line alone refuses `fg` and every
    #   line of the block, so without the `case` line only the values in REFUSED fail.
    # - `{ ZOTERO_KEY=; break; }`: Control-D after the key, in every variant, and the end of
    #   input right after a key.
    # - `ZOTERO_KEY= ZOTERO_FILE=`: the end of input under `set -u`, where ZOTERO_FILE was unset.
    # - `command` before `rm -f`: the xtrace test, whose shell has an `rm` function and then an
    #   `rm` alias that record any call.
    history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY; umask 022"
    shells = {name: shutil.which(name) for name in ("bash", "zsh")}
    case.assertIsNotNone(shells["bash"])
    # On macOS, the system's bash 3.2, which has no bracketed paste, not a newer one on PATH.
    # bash 5.1 and newer turn bracketed paste on; off, bash runs pasted lines one at a time as
    # bash 3.2 does, which ignores the setting.
    bash = "/bin/bash" if sys.platform == "darwin" else shells["bash"]
    plain = "umask 022; bind 'set enable-bracketed-paste off' 2>/dev/null"
    variants = {
        "bash": (bash, ["--noprofile", "--norc", "-i"], plain),
        "bash, set -T and a DEBUG trap": (
            bash, ["--noprofile", "--norc", "-i"],
            plain + f"; set -T; trap 'printf \"%s\\n\" \"$_\" >> ~/{TRAP_LOG}' DEBUG",
        ),
        "bash, extdebug and a DEBUG trap": (
            bash, ["--noprofile", "--norc", "-i"], plain + "; shopt -s extdebug; trap ': dbg' DEBUG"
        ),
    }
    if _bash_version(bash) >= (4, 4):
        variants["bash, bracketed paste"] = (
            bash, ["--noprofile", "--norc", "-i"], "umask 022; bind 'set enable-bracketed-paste on'"
        )
    if shells["zsh"]:
        variants["zsh, bracketed paste"] = (shells["zsh"], ["-f", "-i"], history_on)
        variants["zsh, no bracketed paste"] = (
            shells["zsh"], ["-f", "-i"], history_on + "; unset zle_bracketed_paste"
        )
        variants["zsh, POSIX_JOBS"] = (
            shells["zsh"], ["-f", "-i"], history_on + "; setopt POSIX_JOBS"
        )
    return variants


# The variants that paste in bracketed-paste mode.
BRACKETED = frozenset({"bash, bracketed paste", "zsh, bracketed paste", "zsh, POSIX_JOBS"})
