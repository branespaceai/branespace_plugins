"""The pseudo-terminal on which test_setup.py follows the setup, as a user's terminal would.

Kept apart from test_setup.py since 2026-12-10, when the tests of Control-Z, Control-D and a second
paste of the key block took that file past the 900 lines that test_repository_hygiene.py allows.
"""

from __future__ import annotations

import contextlib
import os
import re
import select
import shlex
import shutil
import signal
import subprocess
import sys
import time
import unittest
from collections.abc import Callable
from pathlib import Path

from tests.support import KEY_PROMPT

_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# The line the key lines print last, as the terminal shows it; not the block's own echo, which
# holds `%s` in its place.
_REPORTED = re.compile(rb"ActiveCampaign key file: (?!%s)[^\r\n]*\r\n")
CONTROL_C = b"\x03"
CONTROL_D = b"\x04"
CONTROL_Z = b"\x1a"
CONTROL_BACKSLASH = b"\x1c"
# Typed after the block: what the shell still holds. Its output, unlike its echo, has no %s.
CHECK = 'printf \'CHECK:[%s][%s][%s]\\n\' "${AC_KEY-unset}" "${AC_FILE-unset}" "$(umask -S)"'
_CHECKED = re.compile(rb"CHECK:\[(?!%s)[^\r\n]*\r\n")
CLEAN = "CHECK:[unset][unset][u=rwx,g=rx,o=rx]"
# Typed with the prelude and again with CHECK: the shell's one-letter options (job control,
# xtrace, allexport), its umask, the block's names and its traps, into $HOME/state.before and
# $HOME/state.after, which must match.
STATE = ('{ printf \'%s\\n\' "$-" "$(umask)" "${AC_KEY-unset}" "${AC_FILE-unset}"; trap; } '
         '> "$HOME/state.WHEN"')


def states(home: str) -> tuple[str, str]:
    """What STATE recorded before the block and after it."""
    before, after = (Path(home, f"state.{when}").read_text(encoding="utf-8")
                     for when in ("before", "after"))
    return before, after


# Shown by a stand-in that ignores Control-Z and waits until `fg` resumes it.
WAITS = "stand-in waits for Control-Z"


def files_holding(home: str, values: tuple[str, ...], kept: Path | None = None) -> list[str]:
    """The files under `home`, but the key file `kept`, that hold one of `values`: a history, a
    DEBUG trap's log or a core file, for example."""
    return sorted(str(path.relative_to(home)) for path in Path(home).rglob("*")
                  if path.is_file() and path != kept
                  and any(value.encode() in path.read_bytes() for value in values))


def waiting_stand_in(path: Path, *command: str, core_files: bool = True) -> None:
    """Write a stand-in that shows WAITS, ignores Control-Z and waits until `fg` resumes the job
    (at most 10 seconds), then runs `command` with its own arguments and Control-Z at its default.
    It is Python, which starts no other process while it waits. Only the block's shell stops: when
    a zsh 5.9 subshell and its child both stop, `fg` now and then resumes the subshell first, which
    then takes the child for stopped and spins without reaping it, with or without the block's
    traps (a race in zsh; Control-C ends it). The same helper as skill.todoist's.

    With core_files=False, `path` is an sh wrapper that turns core files off for the stand-in
    only and then becomes it (`exec`), so that at Control-\\ only the block could write a core
    file: the kernel removes an old `core` and then creates the file only if none is there, so
    of two processes that dump into one folder at once, one can fail, and when that was the
    block, the shell showed "Quit" without "core dumped"."""
    script = path if core_files else path.with_name(path.name + ".waits")
    script.write_text(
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
    script.chmod(0o755)
    if not core_files:
        path.write_text(f"#!/bin/sh\nulimit -c 0\nexec {shlex.quote(str(script))} \"$@\"\n",
                        encoding="utf-8")
        path.chmod(0o755)


def paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                    value: str, action: str = "Return") -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: type the prelude, paste the block and press Return; then, once the block asks (its
    prompt ends the screen and `read -s` waits, with ICANON on and ECHO off), do `action`; then
    type CHECK, and exit. STATE goes with the prelude and with CHECK. `action` is one of:
    - "Return": paste the key and press Return;
    - "Control-C": paste the key and press Control-C instead of Return;
    - "Control-D": paste the key and press Control-D instead of Return, and once more if the
      block still waits: bash's `read` takes the first one after text as the end of a line
      without a line break, and a user who sees nothing happen presses it again;
    - "Control-Z": press Control-Z and, as a user who takes the block for stopped would, type
      `fg` and Return; once the block asks again, paste the key and press Return;
    - "paste again": paste the block a second time, as from a clipboard that still holds it;
      once the block asks again, paste the key and press Return;
    - "Control-Z after Return": paste the key and press Return; once a stand-in from
      waiting_stand_in() shows WAITS, press Control-Z, and once the shell's line editor is back,
      type `fg`;
    - "Control-\\ after Return": paste the key and press Return; once a stand-in from
      waiting_stand_in() shows WAITS, press Control-\\, which ends the block before its report.

    Like a real terminal, the pty wraps a paste in bracketed-paste markers only while the shell
    has turned that mode on, Return sends CR, and input goes out a little at a time while the
    screen is read. Each step waits until the shell has printed nothing for a moment and the tty
    or the screen shows the state it needs; the deadline only ends a test that would otherwise
    hang. Returns the steps that never came, everything the screen showed and the shell's wait
    status. Adapted from skill.deepl's and skill.trello's pty harnesses."""
    import pty
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # The child becomes the shell.
        try:
            # As a terminal does, start the shell with SIGINT, SIGQUIT and SIGTSTP at their
            # defaults and unblocked. bash hands an ignored or blocked SIGINT and a blocked
            # SIGTSTP on to the block: under a runner that ignores SIGINT, as a background job of
            # a non-interactive shell does, Control-C would not end the block, and with SIGTSTP
            # blocked, Control-Z would not stop a block without the trap. SIGQUIT likewise, so
            # that Control-\ ends the block, as the core file test needs.
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            signal.signal(signal.SIGQUIT, signal.SIG_DFL)
            signal.signal(signal.SIGTSTP, signal.SIG_DFL)
            signal.pthread_sigmask(signal.SIG_UNBLOCK,
                                   {signal.SIGINT, signal.SIGQUIT, signal.SIGTSTP})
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
        if screen.rfind(_PASTE_MODE_ON) > screen.rfind(_PASTE_MODE_OFF):
            data = b"\x1b[200~" + data + b"\x1b[201~"
        return send(step, data)

    def follow_the_setup() -> None:
        # Each step returns at the first state that never comes.
        if not settle("line editor", editing):
            return
        if not (send("prelude", f"{prelude}; {STATE.replace('WHEN', 'before')}\r".encode())
                and settle("line editor after the prelude", editing)):
            return
        if not (paste("paste the block", block) and settle("pasted block", lambda: True)
                and send("Return after the block", b"\r") and settle("key prompt", asked)):
            return
        if action == "Control-Z" and not (
            send("Control-Z", CONTROL_Z) and settle("after Control-Z", lambda: True)
            and send("type fg", b"fg\r") and settle("key prompt after fg", asked)
        ):
            return
        if action == "paste again" and not (
            paste("paste the block again", block) and settle("key prompt after the block", asked)
        ):
            return
        if not paste("paste the key", value):
            return
        if action == "Control-C":
            if not send("Control-C", CONTROL_C):
                return
        elif action == "Control-D":
            if not (send("Control-D", CONTROL_D) and settle("after Control-D", lambda: True)
                    and (not asked() or send("Control-D again", CONTROL_D))
                    and settle("report", reported)):
                return
        elif action == "Control-\\ after Return":
            if not (send("Return after the key", b"\r")
                    and settle("stand-in waits", lambda: WAITS.encode() in screen)
                    and send("Control-\\", CONTROL_BACKSLASH)):
                return
        elif not (send("Return after the key", b"\r")
                  and (action != "Control-Z after Return" or (
                      settle("stand-in waits", lambda: WAITS.encode() in screen)
                      and send("Control-Z", CONTROL_Z)
                      and settle("line editor after Control-Z", editing)
                      and send("type fg", b"fg\r")))
                  and settle("report", reported)):
            return
        check = f"{CHECK}; {STATE.replace('WHEN', 'after')}\r".encode()
        if not (settle("line editor after the block", editing)
                and send("type the check", check)
                and settle("check", lambda: _CHECKED.search(screen) is not None and editing())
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
            # End what still runs in the terminal, such as a block that spins after a Control-Z,
            # as zsh's does when it ignores the signal: first the foreground process group, then
            # the shell. Once the shell has gone, tcgetpgrp() gives 0, which to killpg() would
            # mean this process's own group.
            with contextlib.suppress(OSError):
                group = os.tcgetpgrp(fd)
                if group > 1 and group != os.getpgrp():
                    os.killpg(group, signal.SIGKILL)
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, screen.decode("utf-8", "replace"), status


# Typed after a shell's prelude by the core file tests: allow core files, go to an empty folder,
# and let `sh` dump a core there first, which shows that one can be written in that folder (a
# folder named `core` there would stop it). `; :` keeps the subshell from becoming `sh`, and
# 2>/dev/null takes its report off the screen.
CORE_PRELUDE = ("; ulimit -c unlimited; mkdir ~/cwd; cd ~/cwd; "
                "(sh -c 'kill -QUIT $$'; :) 2>/dev/null")


def core_file_name(case: unittest.TestCase) -> str:
    """The name of the core file that the kernel writes in the current folder; or skip `case`
    where core_pattern is a path or a pipe (macOS has no /proc, and writes cores to /cores), where
    the name gets a process ID, or where the hard limit keeps core files off."""
    import resource

    kernel = Path("/proc/sys/kernel")
    name = (kernel / "core_pattern").read_text().strip() if kernel.is_dir() else ""
    uses_pid = kernel / "core_uses_pid"
    if not re.fullmatch(r"[\w.-]+", name) or (
        uses_pid.is_file() and uses_pid.read_text().strip() != "0"
    ):
        case.skipTest("core files do not go to the current folder under a fixed name here")
    if resource.getrlimit(resource.RLIMIT_CORE)[1] != resource.RLIM_INFINITY:
        case.skipTest("the hard limit keeps core files off here")
    return name


def newer_bash() -> str | None:
    """/bin/bash or the first bash on PATH if it is bash 4.4 or later, which can take a paste
    with bracketed-paste markers; macOS's /bin/bash is 3.2."""
    for program in dict.fromkeys(("/bin/bash", shutil.which("bash") or "/bin/bash")):
        if not os.access(program, os.X_OK):
            continue
        version = subprocess.run(
            [program, "--noprofile", "--norc", "-c",
             'echo "${BASH_VERSINFO[0]}.${BASH_VERSINFO[1]}"'],
            capture_output=True, text=True, timeout=30, check=False,
        ).stdout.strip()
        if tuple(int(part) for part in version.split(".")) >= (4, 4):
            return program
    return None


def pty_variants(case: unittest.TestCase) -> dict[str, tuple[list[str], str]]:
    """Each shell's command and the line typed first, which starts it from umask 022 so that
    CHECK shows whether the block's umask 077 stayed behind: /bin/bash without bracketed paste,
    also with `set -T` or `extdebug` and a DEBUG trap, as bash-preexec can set them; a bash of
    4.4 or later with bracketed paste on, where one is installed; and, where zsh is installed,
    zsh with and without bracketed paste and with POSIX_JOBS, which leaves job control on in the
    block."""
    # Which variant exercises which part of the block's second line and of the loop:
    # - every variant: `trap '' TSTP` (Control-Z at the prompt), the check in the loop (`fg`
    #   typed after that Control-Z, a second paste of the block) and `trap - TSTP` (Control-Z
    #   during the save: without it zsh's block spins and bash's ignores it);
    # - "zsh, POSIX_JOBS": `set +m`, without which `read` fails and zsh refuses the trap;
    # - the two bash variants with a DEBUG trap: `trap - DEBUG`, without which bash 5.1 and 5.2,
    #   as in the container, stop the block at its prompt; and any bash, 3.2 too, would hand
    #   the trap the key in `$_`: the `set -T` variant's trap appends `$_` to trap.log in the
    #   home, and the tests check that no file but the key file holds the key;
    # - "bash, bracketed paste" (bash 5.2 in the container; macOS ships only bash 3.2): the block
    #   arrives as one paste that bash runs only after Return, as zsh does.
    # /bin/bash, not the first bash on PATH: on macOS it is bash 3.2, which users run there. Since
    # 5.1, bash turns bracketed paste on; off, it runs pasted lines one at a time as bash 3.2 does,
    # which ignores the setting.
    bash = ["/bin/bash", "--noprofile", "--norc", "-i"]
    case.assertTrue(os.access(bash[0], os.X_OK), bash[0])
    bash_prelude = "umask 022; bind 'set enable-bracketed-paste off' 2>/dev/null"
    variants = {
        "bash": (bash, bash_prelude),
        "bash, set -T and a DEBUG trap": (
            bash, bash_prelude + "; set -T; trap 'printf \"%s\\n\" \"$_\" >> ~/trap.log' DEBUG"
        ),
        "bash, extdebug and a DEBUG trap": (
            bash, bash_prelude + "; shopt -s extdebug; trap ': dbg' DEBUG"
        ),
    }
    newer = newer_bash()
    if newer:
        variants["bash, bracketed paste"] = (
            [newer, "--noprofile", "--norc", "-i"],
            "umask 022; bind 'set enable-bracketed-paste on'",
        )
    zsh = shutil.which("zsh")
    if zsh:
        history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY; umask 022"
        variants["zsh, bracketed paste"] = ([zsh, "-f", "-i"], history_on)
        variants["zsh, no bracketed paste"] = (
            [zsh, "-f", "-i"], history_on + "; unset zle_bracketed_paste"
        )
        variants["zsh, POSIX_JOBS"] = ([zsh, "-f", "-i"], history_on + "; setopt POSIX_JOBS")
    return variants
