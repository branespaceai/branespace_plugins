"""The user's terminal lines and the key file in setup.md and README.md."""

from __future__ import annotations

import contextlib
import os
import re
import resource
import select
import shlex
import signal
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from collections.abc import Callable
from pathlib import Path

from tests.policy import classify
from tests.support import (
    API,
    CHECK_LINE,
    CONFIG_FILE,
    CONFIG_HOME,
    ENV_LINE,
    KEY_ALPHABET,
    KEY_CHECK_LINE,
    KEY_LENGTH,
    KEY_LINES,
    KEY_PROMPT,
    PREFIX,
    README_MD,
    SETUP_MD,
    VERSION_HEADER,
    _locales,
    _pty_variants,
    _shells,
    _terminal,
    fenced_blocks,
    read_text,
    sh_lines,
)

# The loop's key check as regular expressions over the shell's "LENGTH KEY" word: the first
# branch refuses any character but the listed hexadecimal digits after `key_`, the second keeps a
# key of the documented length, and every other value is refused.
_REFUSE = re.compile(rf"{KEY_LENGTH} key_.*[^{KEY_ALPHABET}].*", re.DOTALL)
_KEEP = re.compile(rf"{KEY_LENGTH} key_.*", re.DOTALL)


# Fake keys only, built from fragments so that the repository's secret scan does not match this
# file. The loop keeps `key_` and 128 lower-case hexadecimal digits and asks again after anything
# else; read -rs drops the spaces around a key.
_VALID = "key" + "_" + "0123456789abcdef" * 8
_KEYS = {  # value: whether the lines save it
    _VALID: True, "  " + _VALID + "  ": True, "key" + "_" + "f" * 128: True,
    "": False, "   ": False, "fg": False,
    "key" + "_" + "0" * 127: False, "key" + "_" + "0" * 129: False,
    "KEY" + "_" + "0" * 128: False, "key" + "_" + "A" * 128: False,
    "key" + "_" + "0" * 126 + '"x': False, "key" + "_" + "0" * 127 + "\\": False,
    "key" + "_" + "0" * 126 + " x": False, "key" + "_" + "0" * 127 + "$": False,
}


def _key_check(value: str) -> str:
    """What the loop's case does with a key the user pasted."""
    word = f"{len(value)} {value}"
    if _REFUSE.fullmatch(word):
        return "unexpected"
    if _KEEP.fullmatch(word):
        return "kept"
    return "not a key"


def _run(command: list[str], script: str, key: str, home: str, locale: str = "C"):
    environment = {"HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale, "LC_ALL": locale}
    return subprocess.run(
        [*command, script], input=key + "\n", capture_output=True, text=True,
        env=environment, cwd=home, timeout=30, check=False,
    )


def _header(key: str) -> str:
    return 'header = "Authorization: Bearer ' + key + '"\n'


_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
CONTROL_C, CONTROL_D, CONTROL_Z, CONTROL_BACKSLASH = b"\x03", b"\x04", b"\x1a", b"\x1c"
# Typed after the block: what the shell still holds. Its output, unlike its echo, has no %s.
CHECK = 'printf \'CHECK:[%s][%s]\\n\' "${RW_KEY-unset}" "$(umask -S)"'
_CHECKED = re.compile(rb"CHECK:\[(?!%s)[^\r\n]*\r\n")
CLEAN = "CHECK:[unset][u=rwx,g=rx,o=rx]"
_ENDED = "\nNothing was saved.\n"  # printed when the loop ends without a key


def _paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                    value: str, before: str = "", end: bytes = b"\r",
                    stop_at: str = "", quit_at: str = "") -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the key and press `end`,
    Return, Control-C or Control-D; then type CHECK, and exit. `before` is typed or pasted at the
    prompt first, such as Control-Z and `fg` or the block once more, after which the block has to
    ask again. With `stop_at`, press Control-Z once the screen shows that text after the key,
    and type `fg` once the shell's prompt is back; with `quit_at`, press Control-\\ there instead.

    Like a real terminal, the pty wraps a paste in bracketed-paste markers only while the shell
    has turned that mode on, Return sends CR, and input goes out a little at a time while the
    screen is read. Each step waits until the shell has printed nothing for a moment and the tty
    or the screen shows the state it needs; the deadline only ends a test that would otherwise
    hang, and then the terminal's foreground job is killed with the shell. Returns the steps
    that never came, everything the screen showed and the shell's wait status. Adapted from
    skill.activecampaign's tests/test_setup.py (pull request 72)."""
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

    def paste(step: str, text: str) -> bool:
        data = text.encode()
        if screen.rfind(_PASTE_MODE_ON) > screen.rfind(_PASTE_MODE_OFF):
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
        if before and not (paste("before the key", before)
                           and settle("key prompt again", asked)):
            return
        if not (paste("paste the key", value) and send("after the key", end)):
            return
        # bash's read takes a Control-D after a paste as the end of the line, and only a second
        # one as the end of the input; zsh's read ends at the first.
        if end == CONTROL_D and not (settle("after Control-D", lambda: True)
                                     and (not asked() or send("Control-D again", CONTROL_D))):
            return
        if stop_at and not (settle(stop_at, lambda: stop_at.encode() in screen)
                            and send("Control-Z after the read", CONTROL_Z)
                            and settle("line editor after Control-Z", editing)
                            and send("type fg", b"fg\r")):
            return
        if quit_at and not (settle(quit_at, lambda: quit_at.encode() in screen)
                            and send("Control-\\ after the read", CONTROL_BACKSLASH)):
            return
        if not (settle("line editor after the block", editing)
                and send("type the check", CHECK.encode() + b"\r")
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
            # A block that hangs, as zsh's did after Control-Z, is the terminal's foreground job
            # (none once the shell has closed the terminal; killpg(0) would kill this test run too).
            with contextlib.suppress(OSError):
                if 0 < (group := os.tcgetpgrp(fd)) != os.getpgrp():
                    os.killpg(group, signal.SIGKILL)
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, screen.decode("utf-8", "replace"), status


# Shown by a stand-in that ignores Control-Z and waits until `fg` resumes it.
_WAITS = "stand-in waits for Control-Z"
_HARD_CORE = resource.getrlimit(resource.RLIMIT_CORE)[1]
_RAISE_CORE_LIMIT = "; ulimit -S -c 1" if _HARD_CORE == resource.RLIM_INFINITY else ""


def _waiting_stand_in(path: Path, *command: str) -> None:
    """Write a stand-in that shows _WAITS, ignores Control-Z and waits until `fg` resumes the job
    (at most 10 seconds), then runs `command` with its own arguments and Control-Z at its default.
    It is Python, which starts no other process while it waits. Only the block's shell stops: when
    a zsh 5.9 subshell and its child both stop, `fg` now and then resumes the subshell first, which
    then takes the child for stopped and spins without reaping it, with or without the block's
    traps (a race in zsh; Control-C ends it). It leaves no core file: Control-\\ reaches it too,
    and of two dumps to `core` at once one can fail, which could be the one the test looks for.
    It first records the soft limit for core files that it inherits, in ~/limit."""
    path.write_text(
        f"#!{sys.executable}\nimport os, resource, signal, sys, time\nresumed = []\n"
        "limit = resource.getrlimit(resource.RLIMIT_CORE)[0]\n"
        "open(os.path.expanduser('~/limit'), 'w').write(str(limit))\n"
        "resource.setrlimit(resource.RLIMIT_CORE, (0, 0))\n"
        "signal.signal(signal.SIGTSTP, signal.SIG_IGN)\n"
        "signal.signal(signal.SIGCONT, lambda *_: resumed.append(1))\n"
        f"print({_WAITS!r}, file=sys.stderr, flush=True)\n"
        "deadline = time.monotonic() + 10\n"
        "while not resumed and time.monotonic() < deadline:\n    time.sleep(0.05)\n"
        "signal.signal(signal.SIGTSTP, signal.SIG_DFL)\n"
        f"os.execv({command[0]!r}, [*{list(command)!r}, *sys.argv[1:]])\n",
        encoding="utf-8",
    )
    path.chmod(0o755)


class UserTerminalTests(unittest.TestCase):
    def test_a_pasted_key_block_keeps_the_key_off_the_screen_and_out_of_history(self) -> None:
        # The setup says: paste the block and press Return, then paste the key when the block asks
        # for it. A pasted block behaves differently per shell: bash 3.2 (and zsh without bracketed
        # paste) runs a block that ends in a line break at once, so that Return reaches the read,
        # while zsh with bracketed paste (the macOS default) waits for it. The parentheses and the
        # loop that asks again after an empty line keep the key out of the prompt in every case,
        # with LF or CR line breaks (terminals paste CR) and with or without the last one, and the
        # subshell leaves neither the key nor its umask in the shell, nor the key in any file but
        # the saved one (see _pty_variants). The block ignores Control-Z at the prompt: stopped
        # there and resumed with `fg`, it would show the key as it is pasted. Fake key only.
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            # The last two press Control-Z at the prompt and type `fg`, or paste the block
            # once more, before the key.
            for breaks, ending, before in (("\n", "\n", ""), ("\n", "", ""), ("\r", "\r", ""),
                                           ("\r", "", ""), ("\n", "\n", "\x1afg\r"),
                                           ("\r", "", "again")):
                block = breaks.join(KEY_LINES) + ending
                label = (name, repr(breaks), repr(ending), repr(before))
                with tempfile.TemporaryDirectory() as home:
                    missed, screen, status = _paste_on_a_pty(
                        [shells[shell][0], *options], _terminal(home), prelude, block, _VALID,
                        before=block + "\r" if before == "again" else before,
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertNotIn(_VALID, screen, label)
                    self.assertNotRegex(screen, r"Stopped|suspended", label)
                    self.assertIn(CLEAN, screen, label)
                    recorded = Path(home, "history").read_text(encoding="utf-8",
                                                               errors="replace")
                    self.assertIn("read -rs RW_KEY", recorded, label)
                    self.assertNotIn(_VALID, recorded, label)
                    key_file = Path(home, ".config", "brane-runway", "runway.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID),
                                     label)
                    self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                    self.assertEqual([path for path in Path(home).rglob("*") if path.is_file()
                                      and _VALID.encode() in path.read_bytes()], [key_file], label)
                    self.assertEqual(Path(home, "dbg").is_file(), "DEBUG" in name, label)

    def test_control_c_or_d_after_pasting_the_key_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted key, and the subshell ends.
        # bash and zsh skip the rest of a brace group after Control-C, so braces would have left the
        # umask changed and an empty RW_KEY set. Control-D instead of Return ends the read, in bash
        # only at a second Control-D (see _paste_on_a_pty), and the loop drops what was pasted, so
        # nothing is saved either, as the block then says, on a line of its own; the echo of the
        # pasted block shows those words in the middle of a line. Fake key only.
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            for end in (CONTROL_C, CONTROL_D):
                label = (name, repr(end))
                with tempfile.TemporaryDirectory() as home:
                    missed, screen, status = _paste_on_a_pty(
                        [shells[shell][0], *options], _terminal(home), prelude,
                        "\n".join(KEY_LINES) + "\n", _VALID, end=end,
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertIn(CLEAN, screen, label)
                    self.assertIs(_ENDED.replace("\n", "\r\n") in screen, end == CONTROL_D, label)
                    self.assertNotIn(_VALID, screen, label)
                    self.assertNotIn(_VALID, Path(home, "history").read_text(
                        encoding="utf-8", errors="replace"), label)
                    self.assertEqual(os.listdir(Path(home, ".config", "brane-runway")), [], label)

    def test_control_z_after_the_read_stops_the_block_until_fg(self) -> None:
        # After the loop, `trap - TSTP` lets Control-Z stop the block again: under the trap, zsh
        # left a command that the block runs, such as `rm`, neither stopped nor finished. A stand-in
        # for `rm` that ignores Control-Z and waits for `fg` gives the time, and only the block's
        # shell stops (see _waiting_stand_in). Where the hard limit for core files is unlimited, the
        # shell's soft limit is one block, so the stand-in's record shows whether the block's
        # `ulimit -c 0` reached it (macOS starts at 0). Fake key only.
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                Path(home, "tools").mkdir()
                _waiting_stand_in(Path(home, "tools", "rm"), "/bin/rm")
                missed, screen, status = _paste_on_a_pty(
                    [shells[shell][0], *options],
                    {**_terminal(home), "PATH": f"{home}/tools:/usr/bin:/bin"},
                    prelude + _RAISE_CORE_LIMIT, "\n".join(KEY_LINES) + "\n", _VALID,
                    stop_at=_WAITS,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertRegex(screen, r"Stopped|suspended", name)
                self.assertIn(CLEAN, screen, name)
                self.assertNotIn(_VALID, screen, name)
                key_file = Path(home, ".config", "brane-runway", "runway.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID), name)
                if _RAISE_CORE_LIMIT:
                    self.assertEqual(Path(home, "limit").read_text(encoding="utf-8"), "0", name)

    def test_control_backslash_after_the_read_leaves_no_core_file(self) -> None:
        # With core files on, Control-\ while the block runs a command after the read (here a
        # stand-in for `rm`) left a core file holding the key in the current folder; `ulimit -c 0`
        # prevents it. Runs where core files go there, which a `sh` killed first checks; in a
        # container, that depends on the Docker host's core_pattern (`core` on Docker Desktop).
        pattern = Path("/proc/sys/kernel/core_pattern")
        if (not pattern.exists() or re.match(r"\||.*/", pattern.read_text())
                or resource.getrlimit(resource.RLIMIT_CORE)[1] != resource.RLIM_INFINITY):
            self.skipTest("core files do not go to the current folder here")
        on = "; ulimit -c unlimited; mkdir ~/cwd; cd ~/cwd; (sh -c 'kill -QUIT $$'; :) 2>/dev/null"
        for name, (shell, options, prelude) in _pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                Path(home, "tools").mkdir()
                _waiting_stand_in(Path(home, "tools", "rm"), "/bin/rm")
                missed, screen, _ = _paste_on_a_pty(
                    [_shells()[shell][0], *options],
                    {**_terminal(home), "PATH": f"{home}/tools:/usr/bin:/bin"},
                    prelude + on, "\n".join(KEY_LINES) + "\n", _VALID, quit_at=_WAITS,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertNotIn("core dumped", screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertTrue(any(Path(home, "cwd").iterdir()), name)  # the `sh`'s core file
                self.assertFalse([path for path in Path(home).rglob("*")
                                  if path.is_file() and _VALID.encode() in path.read_bytes()], name)

    def test_an_empty_line_makes_the_key_lines_ask_again(self) -> None:
        # The Return that the user presses after pasting a block that bash 3.2 already runs
        # reaches the read as an empty line: the loop asks again and takes the key from the
        # next line. Fake key only.
        for shell, command in _shells().items():
            with tempfile.TemporaryDirectory() as home:
                result = _run(command, "\n".join(KEY_LINES), "\n" + _VALID, home)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertEqual(result.stdout, f"{KEY_PROMPT}\n" * 2, shell)
                key_file = Path(home, ".config", "brane-runway", "runway.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID), shell)

    def test_a_read_that_times_out_says_that_nothing_was_saved(self) -> None:
        # bash's TMOUT, if the user's shell sets it, ends a read that waits that many seconds; the
        # loop then ends as after Control-D, and the block says so. The read here waits on a FIFO
        # that the script holds open itself.
        script = 'mkfifo "$HOME/in"; exec 0<>"$HOME/in"; TMOUT=1\n' + "\n".join(KEY_LINES)
        with tempfile.TemporaryDirectory() as home:
            result = _run(_shells()["bash"], script, "", home)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (0, f"{KEY_PROMPT}{_ENDED}", ""))

    def test_key_lines_neither_trace_nor_export_the_key(self) -> None:
        # A user's shell may trace commands (`set -x`), export every variable (`set -a`) or already
        # export the block's name. The first line turns tracing and exporting off and drops the
        # name, for the block only, so no trace shows the key and `mkdir`, `rm` and `chmod` never
        # receive it. The stand-ins log their environment and run the real commands. Fake key only.
        for shell, command in _shells().items():
            with tempfile.TemporaryDirectory() as home:
                tools, log = Path(home, "tools"), Path(home, "environments")
                tools.mkdir()
                for name in ("mkdir", "rm", "chmod"):
                    (tools / name).write_text(
                        f'#!/bin/sh\n/usr/bin/env >> "{log}"\nexec /bin/{name} "$@"\n',
                        encoding="utf-8",
                    )
                    (tools / name).chmod(0o755)
                prelude = f"PATH={tools}:/usr/bin:/bin\nexport RW_KEY=old\nset -x -a\n"
                result = _run(command, prelude + "\n".join(KEY_LINES), _VALID, home)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertEqual(result.stdout, KEY_PROMPT + "\n", shell)
                self.assertNotIn(_VALID, result.stdout + result.stderr, shell)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, shell)  # mkdir, chmod, rm, chmod
                self.assertNotRegex(environments, r"(?m)^RW_KEY=", shell)
                self.assertNotIn(_VALID, environments, shell)
                key_file = Path(home, ".config", "brane-runway", "runway.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID), shell)

    def test_key_lines_refuse_an_accented_key_in_both_locales(self) -> None:
        # In a UTF-8 locale, macOS's bash 3.2 lets a range such as a-f take in accented and
        # full-width letters, so the `case` in the loop lists the digits one by one. In the C locale
        # such a letter is two or three bytes, and the key too long. Fake keys only.
        for letter in ("\xe9", "\uff21"):
            key = "key" + "_" + "0" * 127 + letter
            for shell, command in _shells().items():
                for locale in _locales():
                    with tempfile.TemporaryDirectory() as home:
                        result = _run(command, "\n".join(KEY_LINES), key, home, locale)
                        label = (letter, shell, locale)
                        # The loop asks again, and the end of the input ends it.
                        self.assertEqual((result.returncode, result.stdout, result.stderr),
                                         (0, f"{KEY_PROMPT}\n{KEY_PROMPT}{_ENDED}", ""), label)
                        folder = Path(home, ".config", "brane-runway")
                        self.assertEqual(list(folder.iterdir()), [], label)

    def test_key_lines_save_only_a_plain_key_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake keys in a temporary home, without the user's startup
        # files, in the C locale and in a UTF-8 one, and under `set -eu`, as some users' shells run;
        # nothing here runs curl or contacts Runway.
        script = "set -eu\n" + "\n".join(KEY_LINES)
        shells = _shells()
        self.assertIn("bash", shells)
        for shell, command in shells.items():
            for locale in _locales():
                for key, saved in _KEYS.items():
                    with tempfile.TemporaryDirectory() as home:
                        result = _run(command, script, key, home, locale)
                        label = (shell, locale, key)
                        self.assertEqual(result.stderr, "", label)
                        folder = Path(home, ".config", "brane-runway")
                        self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, label)
                        written = sorted(entry.name for entry in folder.iterdir())
                        if key.strip():
                            self.assertNotIn(key.strip(), result.stdout + result.stderr, label)
                        self.assertTrue(result.stdout.startswith(KEY_PROMPT), label)
                        if not saved:
                            # The key's own Return, then the prompt again, and the end of the input,
                            # after which the block saves nothing, says so and ends with status 0,
                            # which keeps a shell with errexit open.
                            self.assertEqual((result.returncode, result.stdout),
                                             (0, f"{KEY_PROMPT}\n{KEY_PROMPT}{_ENDED}"), label)
                            self.assertEqual(written, [], label)
                            continue
                        self.assertEqual((result.returncode, result.stdout),
                                         (0, f"{KEY_PROMPT}\n"), label)
                        self.assertEqual(written, ["runway.curl"], label)
                        key_file = folder / "runway.curl"
                        self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                        self.assertEqual(key_file.read_text(encoding="utf-8"),
                                         _header(key.strip()), label)

    def test_key_lines_replace_an_old_file_or_a_link_even_under_noclobber(self) -> None:
        # An old file may be read-only or a link to a file elsewhere, such as in a synced folder of
        # dotfiles, and some users set noclobber or have an alias or a function named `rm`, which
        # `command` skips. A folder in the file's place stops the lines with an error before
        # anything is written or its mode changes. Fake key only.
        script = "set -o noclobber; rm() { touch ~/called; }\n" + "\n".join(KEY_LINES)
        for shell, command in _shells().items():
            for existing in ("file", "read-only file", "link", "folder"):
                with tempfile.TemporaryDirectory() as home:
                    folder = Path(home, ".config", "brane-runway")
                    folder.mkdir(parents=True, mode=0o700)
                    target, elsewhere = folder / "runway.curl", Path(home, "elsewhere.curl")
                    if existing == "folder":
                        target.mkdir()
                        target.chmod(0o755)
                    elif existing == "link":
                        elsewhere.write_text("old\n", encoding="utf-8")
                        target.symlink_to(elsewhere)
                    else:
                        target.write_text("old\n", encoding="utf-8")
                        target.chmod(0o400 if existing == "read-only file" else 0o644)
                    result = _run(command, script, _VALID, home)
                    label = (shell, existing)
                    self.assertFalse(Path(home, "called").exists(), label)
                    self.assertNotIn(_VALID, result.stdout + result.stderr, label)
                    if existing == "folder":
                        self.assertNotEqual(result.returncode, 0, label)
                        self.assertIn("runway.curl", result.stderr, label)
                        self.assertEqual(list(target.iterdir()), [], label)
                        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o755, label)
                        continue
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertFalse(target.is_symlink(), label)
                    self.assertEqual(target.read_text(encoding="utf-8"), _header(_VALID), label)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
                    if existing == "link":
                        self.assertEqual(elsewhere.read_text(encoding="utf-8"), "old\n", label)

    def test_key_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh")
                      if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        # The parentheses make a shell read the whole pasted block before `read -rs` runs, and
        # make it a subshell whose first line turns off tracing and exporting and drops the name.
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset RW_KEY")
        # Its second line makes it ignore Control-Z, which would stop it at the prompt and, after
        # `fg`, leave the terminal echoing the key as it is pasted. `set +m` comes first: zsh with
        # POSIX_JOBS leaves job control on in the block and would refuse the trap. `trap - DEBUG`
        # then drops an inherited DEBUG trap: under functrace or extdebug, bash runs it in the
        # block, where bash 5.1 and 5.2 give the terminal back to the user's shell after `mkdir` and
        # `chmod`. `ulimit -c 0` turns off core files, which would hold the key.
        self.assertEqual(KEY_LINES[2], "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0")
        self.assertEqual(KEY_LINES[5:8], ("umask 077", KEY_CHECK_LINE, "trap - TSTP"))
        # The loop names what it waits for, says that nothing will show, and asks again after an
        # empty line, such as the Return pressed after a block that bash 3.2 is already running, and
        # after anything that cannot be the key: `fg` typed after Control-Z, or a line of the block
        # pasted once more, would else be saved, and the key pasted next would run as a command.
        # Control-D empties the key and ends the loop.
        self.assertEqual(KEY_PROMPT, "Runway API key (hidden), then Return: ")
        self.assertEqual(
            KEY_CHECK_LINE,
            f'RW_KEY=; while [ -z "$RW_KEY" ]; do printf \'{KEY_PROMPT}\'; '
            "read -rs RW_KEY || { RW_KEY=; break; }; printf '\\n'; "
            f'case "${{#RW_KEY}} $RW_KEY" in "{KEY_LENGTH} key_"*[^{KEY_ALPHABET}]*) RW_KEY= ;; '
            f'"{KEY_LENGTH} key_"*) ;; *) RW_KEY= ;; esac; done',
        )
        # A key is `key_` and 128 lower-case hexadecimal digits, which are listed one by one, and
        # `[^` stands where `[!` would start history expansion in an interactive shell.
        self.assertEqual((KEY_LENGTH, KEY_ALPHABET), (132, "0123456789abcdef"))
        # Under `trap '' TSTP`, zsh left a command such as `rm` neither stopped nor finished after
        # Control-Z; `trap - TSTP` after the loop lets Control-Z stop the block again.
        # A loop that ends without a key, after Control-D or once bash's TMOUT has ended the read,
        # says so: after a silent end, the user could paste the key at the shell's prompt.
        self.assertEqual(KEY_LINES[8], "[ -n \"$RW_KEY\" ] || printf '\\nNothing was saved.\\n'")
        # The file is written only with a key, and without one the line ends with status 0, which
        # keeps a shell with errexit open; printf is a shell builtin in zsh and bash, so the key
        # reaches no program's argv, and the file holds exactly the one header line that curl reads
        # with -K. `command rm -f` removes an old file or a link in its place first, past an alias
        # or a function named rm, `>|` writes even under noclobber, and chmod runs only after a
        # write.
        self.assertEqual(shlex.split(KEY_LINES[9]),
                         ["[", "-z", "$RW_KEY", "]", "||", "{", "command", "rm", "-f", CONFIG_FILE,
                          "&&", "printf", 'header = "Authorization: Bearer %s"\\n', "$RW_KEY", ">|",
                          CONFIG_FILE, "&&", "chmod", "600", CONFIG_FILE + ";", "}"])
        block = "\n".join(KEY_LINES)
        self.assertNotIn("!", block)  # no history expansion in an interactive shell
        for text in (" > ", "echo"):
            self.assertNotIn(text, block)
        self.assertEqual(KEY_LINES[10:], (")",))
        self.assertEqual(KEY_LINES[3:5],
                         (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}"))
        # No `unset` at the end: the key ends with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "RW_KEY" in line],
                         [line for line in KEY_LINES if "RW_KEY" in line] * 2)
        self.assertEqual(lines.count("("), 2)
        self.assertEqual(lines.count(")"), 2)

    def test_key_check_matches_the_documented_shape(self) -> None:
        # Runway's troubleshooting guide: `key_` followed by 128 hexadecimal characters.
        self.assertEqual(KEY_ALPHABET, "0123456789abcdef")
        self.assertEqual(KEY_LENGTH, len("key_") + 128)
        # Built from fragments so that the repository's secret scan does not match this file.
        for key in ("key" + "_" + "0" * 128, "key" + "_" + "ab12" * 32, "key" + "_" + "f" * 128):
            self.assertEqual(_key_check(key), "kept", key[:12])
        for key in ("key" + "_" + "0" * 127 + "G", "key" + "_" + "A" * 128,
                    "key" + "_" + "0" * 127 + " ", "key" + "_" + "0" * 126 + '"x',
                    "key" + "_" + "0" * 127 + "\\", "key" + "_" + "0" * 127 + "\u00e9",
                    "key" + "_" + "0" * 127 + "\n"):
            self.assertEqual(_key_check(key), "unexpected", key[-3:])
        for key in ("", "key" + "_", "key" + "_" + "0" * 127, "key" + "_" + "0" * 129,
                    "KEY" + "_" + "0" * 128, "kex" + "_" + "0" * 128, "0" * 132,
                    "Bearer key" + "_" + "0" * 121):
            self.assertEqual(_key_check(key), "not a key", key[:12])

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:3], ["env", "|", "grep"])
        self.assertEqual(words[3], "-oiE")
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        self.assertEqual(
            words[4][2:-2].split("|"),
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_line_uses_the_fixed_prefix_and_the_org_read(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        self.assertIn(f" -H '{VERSION_HEADER}' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(tuple(words[16:18]), PREFIX[16:])
        self.assertEqual(words[18:], [API + "organization"])
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])), "ORG")


if __name__ == "__main__":
    unittest.main()
