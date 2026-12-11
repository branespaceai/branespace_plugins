"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import contextlib
import json
import os
import re
import resource
import select
import shlex
import signal
import stat
import string
import tempfile
import time
import unittest
from collections.abc import Callable
from pathlib import Path

from tests.policy import classify
from tests.support import (
    _RAISE_CORE_LIMIT,
    _WAITS,
    API,
    CHECK_LINE,
    CONFIG_FILE,
    CONFIG_HOME,
    ENV_LINE,
    KEY_LINES,
    PREFIX,
    README_MD,
    SETUP_MD,
    TOKEN_CHARACTERS,
    TOKEN_CHECK_LINE,
    TOKEN_MIN_LENGTH,
    TOKEN_PROMPT,
    VERSION_HEADER,
    _header,
    _locales,
    _prose,
    _pty_variants,
    _run,
    _setup_message,
    _shells,
    _terminal,
    _waiting_stand_in,
    body,
    fenced_blocks,
    normalized,
    read_text,
    request,
    sh_lines,
)

# Fake tokens only, built from fragments so that the repository's secret scan does not match this
# file. The loop keeps a token of at least 16 ASCII letters, digits, `.`, `_` and `-` and asks
# again after anything else; read -rs drops the spaces around a token.
_VALID = "ey" + "JhbGciOiJIUzI1NiJ9." + "ey" + "J0aWQiOjF9.abc_DEF-123"
_TOKENS = {  # value: whether the lines save it
    _VALID: True,
    "abc123": False,
    "  " + _VALID + "  ": True,
    "": False,
    "   ": False,
    "fg": False,
    "c" * 15: False,
    "c" * 16: True,
    'a"b' + "c" * 16: False,
    "a\\b" + "c" * 16: False,
    "a b" + "c" * 16: False,
    "a=b" + "c" * 16: False,
    "a+b/c" + "c" * 16: False,
    "a$b" + "c" * 16: False,
    "a\tb" + "c" * 16: False,
    "t\xe9st" + "c" * 16: False,
    "t\uff21st" + "c" * 16: False,
    "t\U00000435st" + "c" * 16: False,
    "test\U0000200b" + "c" * 16: False,
}


_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
CONTROL_C, CONTROL_D, CONTROL_Z, CONTROL_BACKSLASH = b"\x03", b"\x04", b"\x1a", b"\x1c"
# Typed after the block: what the shell still holds. Its output, unlike its echo, has no %s.
CHECK = 'printf \'CHECK:[%s][%s]\\n\' "${MD_TOKEN-unset}" "$(umask -S)"'
_CHECKED = re.compile(rb"CHECK:\[(?!%s)[^\r\n]*\r\n")
CLEAN = "CHECK:[unset][u=rwx,g=rx,o=rx]"
_ENDED = "\nNothing was saved.\n"  # printed when the loop ends without a token


def _paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                    value: str, before: str = "", end: bytes = b"\r",
                    stop_at: str = "", quit_at: str = "") -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the token and press `end`,
    Return, Control-C or Control-D; then type CHECK, and exit. `before` is typed or pasted at the
    prompt first, such as Control-Z and `fg` or the block once more, after which the block has to
    ask again. With `stop_at`, press Control-Z once the screen shows that text after the token,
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
        return (screen.endswith(TOKEN_PROMPT.encode()) and bool(modes & termios.ICANON)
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
                and send("Return after the block", b"\r") and settle("token prompt", asked)):
            return
        if before and not (paste("before the token", before)
                           and settle("token prompt again", asked)):
            return
        if not (paste("paste the token", value) and send("after the token", end)):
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


class UserTerminalTests(unittest.TestCase):
    def test_a_pasted_token_block_keeps_the_token_off_the_screen_and_out_of_history(self) -> None:
        # The setup says: paste the block and press Return, then paste the token when the block asks
        # for it. A pasted block behaves differently per shell: bash 3.2 (and zsh without bracketed
        # paste) runs a block that ends in a line break at once, so that Return reaches the read,
        # while zsh with bracketed paste (the macOS default) waits for it. The parentheses and the
        # loop that asks again after an empty line keep the token out of the prompt in every case,
        # with LF or CR line breaks (terminals paste CR) and with or without the last one, and the
        # subshell leaves neither the token nor its umask in the shell, nor the token in any file
        # but the saved one (see _pty_variants). The block ignores Control-Z at the prompt: stopped
        # there and resumed with `fg`, it would show the token as it is pasted. Fake token only.
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            # The last two press Control-Z at the prompt and type `fg`, or paste the block
            # once more, before the token.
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
                    recorded = Path(home, "history").read_text(encoding="utf-8", errors="replace")
                    self.assertIn("read -rs MD_TOKEN", recorded, label)
                    self.assertNotIn(_VALID, recorded, label)
                    key_file = Path(home, ".config", "brane-monday", "monday.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID), label)
                    self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                    self.assertEqual([path for path in Path(home).rglob("*") if path.is_file()
                                      and _VALID.encode() in path.read_bytes()], [key_file], label)
                    self.assertEqual(Path(home, "dbg").is_file(), "DEBUG" in name, label)

    def test_control_c_or_d_after_pasting_the_token_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted token, and the subshell ends.
        # bash and zsh skip the rest of a brace group after Control-C, so braces would have left the
        # umask changed and an empty MD_TOKEN set. Control-D instead of Return ends the read, in
        # bash only at a second Control-D (see _paste_on_a_pty), and the loop drops what was pasted,
        # so nothing is saved either, as the block then says, on a line of its own; the echo of the
        # pasted block shows those words in the middle of a line. Fake token only.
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
                    self.assertEqual(list(Path(home, ".config", "brane-monday").iterdir()), [],
                                     label)

    def test_control_z_after_the_read_stops_the_block_until_fg(self) -> None:
        # After the loop, `trap - TSTP` lets Control-Z stop the block again: under the trap, zsh
        # left a command that the block runs, such as `rm`, neither stopped nor finished. A stand-in
        # for `rm` that ignores Control-Z and waits for `fg` gives the time, and only the block's
        # shell stops (see _waiting_stand_in). Where the hard limit for core files is unlimited, the
        # shell's soft limit is one block, so the stand-in's record shows whether the block's
        # `ulimit -c 0` reached it (macOS starts at 0). Fake token only.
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
                key_file = Path(home, ".config", "brane-monday", "monday.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID), name)
                if _RAISE_CORE_LIMIT:
                    self.assertEqual(Path(home, "limit").read_text(encoding="utf-8"), "0", name)

    def test_control_backslash_after_the_read_leaves_no_core_file(self) -> None:
        # With core files on, Control-\ while the block runs a command after the read (here a
        # stand-in for `rm`) left a core file holding the token in the current folder; `ulimit -c 0`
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

    def test_an_empty_line_makes_the_token_lines_ask_again(self) -> None:
        # The Return that the user presses after pasting a block that bash 3.2 already runs
        # reaches the read as an empty line: the loop asks again and takes the token from the
        # next line. Fake token only.
        for shell, command in _shells().items():
            with tempfile.TemporaryDirectory() as home:
                result = _run(command, "\n".join(KEY_LINES), "\n" + _VALID, home)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertEqual(result.stdout, f"{TOKEN_PROMPT}\n" * 2, shell)
                key_file = Path(home, ".config", "brane-monday", "monday.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID), shell)

    def test_a_read_that_times_out_says_that_nothing_was_saved(self) -> None:
        # bash's TMOUT, if the user's shell sets it, ends a read that waits that many seconds; the
        # loop then ends as after Control-D, and the block says so. The read here waits on a FIFO
        # that the script holds open itself.
        script = 'mkfifo "$HOME/in"; exec 0<>"$HOME/in"; TMOUT=1\n' + "\n".join(KEY_LINES)
        with tempfile.TemporaryDirectory() as home:
            result = _run(_shells()["bash"], script, "", home)
        self.assertEqual((result.returncode, result.stdout, result.stderr),
                         (0, f"{TOKEN_PROMPT}{_ENDED}", ""))

    def test_token_lines_neither_trace_nor_export_the_token(self) -> None:
        # A user's shell may trace commands (`set -x`), export every variable (`set -a`) or already
        # export the block's name. The first line turns tracing and exporting off and drops the
        # name, for the block only, so no trace shows the token and `mkdir`, `rm` and `chmod` never
        # receive it. The stand-ins log their environment and run the real commands. Fake token
        # only.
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
                prelude = f"PATH={tools}:/usr/bin:/bin\nexport MD_TOKEN=old\nset -x -a\n"
                result = _run(command, prelude + "\n".join(KEY_LINES), _VALID, home)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertEqual(result.stdout, TOKEN_PROMPT + "\n", shell)
                self.assertNotIn(_VALID, result.stdout + result.stderr, shell)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, shell)  # mkdir, chmod, rm, chmod
                self.assertNotRegex(environments, r"(?m)^MD_TOKEN=", shell)
                self.assertNotIn(_VALID, environments, shell)
                key_file = Path(home, ".config", "brane-monday", "monday.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID), shell)

    def test_token_lines_save_only_a_plain_token_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake tokens in a temporary home, without the user's startup
        # files, in the C locale and in a UTF-8 one, and under `set -eu`, as some users' shells run;
        # nothing here runs curl or contacts monday.com.
        script = "set -eu\n" + "\n".join(KEY_LINES)
        shells = _shells()
        self.assertIn("bash", shells)
        for shell, command in shells.items():
            for locale in _locales():
                for token, saved in _TOKENS.items():
                    with tempfile.TemporaryDirectory() as home:
                        result = _run(command, script, token, home, locale)
                        label = (shell, locale, token)
                        self.assertEqual(result.stderr, "", label)
                        folder = Path(home, ".config", "brane-monday")
                        self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, label)
                        written = sorted(entry.name for entry in folder.iterdir())
                        if token.strip():
                            self.assertNotIn(token.strip(), result.stdout + result.stderr, label)
                        self.assertTrue(result.stdout.startswith(TOKEN_PROMPT), label)
                        if not saved:
                            # The token's own Return, then the prompt again, and the end of the
                            # input, after which the block saves nothing, says so and ends with
                            # status 0, which keeps a shell with errexit open.
                            self.assertEqual((result.returncode, result.stdout),
                                             (0, f"{TOKEN_PROMPT}\n{TOKEN_PROMPT}{_ENDED}"), label)
                            self.assertEqual(written, [], label)
                            continue
                        self.assertEqual((result.returncode, result.stdout),
                                         (0, f"{TOKEN_PROMPT}\n"), label)
                        self.assertEqual(written, ["monday.curl"], label)
                        key_file = folder / "monday.curl"
                        self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                        self.assertEqual(key_file.read_text(encoding="utf-8"),
                                         _header(token.strip()), label)

    def test_a_range_would_let_an_accented_token_through_somewhere(self) -> None:
        # Why the letters are listed: the same line with ranges accepts the accented letter in
        # at least one shell and locale here (bash 3.2 under a UTF-8 locale on macOS); where no
        # shell does, this check has nothing to show and is skipped.
        ranged = "\n".join(line.replace(TOKEN_CHARACTERS, "A-Za-z0-9._-") for line in KEY_LINES)
        accented = "t\xe9st" + "c" * 16
        results = []
        for command in _shells().values():
            for locale in _locales():
                with tempfile.TemporaryDirectory() as home:
                    _run(command, ranged, accented, home, locale)
                    results.append(Path(home, ".config", "brane-monday", "monday.curl")
                                   .exists())
        if not any(results):
            self.skipTest("no shell here widens a range to accented letters")
        self.assertFalse(all(results))

    def test_token_lines_replace_an_old_file_or_a_link_even_under_noclobber(self) -> None:
        # An old file may be read-only or a link to a file elsewhere, such as in a synced folder of
        # dotfiles, and some users set noclobber or have an alias or a function named `rm`, which
        # `command` skips. A folder in the file's place stops the lines with an error before
        # anything is written or its mode changes. Fake token only.
        script = "set -o noclobber; rm() { touch ~/called; }\n" + "\n".join(KEY_LINES)
        for shell, command in _shells().items():
            for existing in ("file", "read-only file", "link", "folder"):
                with tempfile.TemporaryDirectory() as home:
                    folder = Path(home, ".config", "brane-monday")
                    folder.mkdir(parents=True, mode=0o700)
                    target, elsewhere = folder / "monday.curl", Path(home, "elsewhere.curl")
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
                        self.assertIn("monday.curl", result.stderr, label)
                        self.assertEqual(list(target.iterdir()), [], label)
                        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o755, label)
                        continue
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertFalse(target.is_symlink(), label)
                    self.assertEqual(target.read_text(encoding="utf-8"), _header(_VALID), label)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
                    if existing == "link":
                        self.assertEqual(elsewhere.read_text(encoding="utf-8"), "old\n", label)

    def test_token_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        # The parentheses make a shell read the whole pasted block before `read -rs` runs, and
        # make it a subshell whose first line turns off tracing and exporting and drops the name.
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset MD_TOKEN")
        # Its second line makes it ignore Control-Z, which would stop it at the prompt and, after
        # `fg`, leave the terminal echoing the token as it is pasted. `set +m` comes first: zsh with
        # POSIX_JOBS leaves job control on in the block and would refuse the trap. `trap - DEBUG`
        # then drops a DEBUG trap that the block inherits (see _pty_variants), under which bash 5.1
        # and 5.2 give the terminal back to the user's shell after `mkdir` and `chmod`.
        # `ulimit -c 0` turns off core files, which would hold the token.
        self.assertEqual(KEY_LINES[2], "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0")
        self.assertEqual(KEY_LINES[5:8], ("umask 077", TOKEN_CHECK_LINE, "trap - TSTP"))
        # The loop names what it waits for, says that nothing will show, and asks again after an
        # empty line, such as the Return pressed after a block that bash 3.2 is already running, and
        # after anything that cannot be the token: `fg` typed after Control-Z, or a line of the
        # block pasted once more, would else be saved, and the token pasted next would run as a
        # command. Control-D empties the token and ends the loop.
        self.assertEqual(TOKEN_PROMPT, "monday.com API token (hidden), then Return: ")
        self.assertEqual(
            TOKEN_CHECK_LINE,
            f'MD_TOKEN=; while [ -z "$MD_TOKEN" ]; do printf \'{TOKEN_PROMPT}\'; '
            "read -rs MD_TOKEN || { MD_TOKEN=; break; }; printf '\\n'; "
            f'case "$MD_TOKEN" in *[^{TOKEN_CHARACTERS}]*) MD_TOKEN= ;; '
            + "?" * TOKEN_MIN_LENGTH + "*) ;; *) MD_TOKEN= ;; esac; done",
        )
        # A token has at least 16 ASCII letters, digits, `.`, `_` and `-`, so that it cannot break
        # the quoted header line, and a shorter word, such as `fg`, is no token. The letters are
        # listed one by one, never as a range that a locale can widen, the hyphen comes last, and
        # `[^` stands where `[!` would start history expansion in an interactive shell.
        self.assertEqual((TOKEN_CHARACTERS, TOKEN_MIN_LENGTH), (
            string.ascii_uppercase + string.ascii_lowercase + string.digits + "._-", 16))
        # Under `trap '' TSTP`, zsh left a command such as `rm` neither stopped nor finished after
        # Control-Z; `trap - TSTP` after the loop lets Control-Z stop the block again.
        # A loop that ends without a token, after Control-D or once bash's TMOUT has ended the read,
        # says so: after a silent end, the user could paste the token at the shell's prompt.
        self.assertEqual(KEY_LINES[8], "[ -n \"$MD_TOKEN\" ] || printf '\\nNothing was saved.\\n'")
        # The file is written only with a token, and without one the line ends with status 0, which
        # keeps a shell with errexit open; printf is a shell builtin in zsh and bash, so the token
        # reaches no program's argv, and the file holds exactly the one header line that curl reads
        # with -K: no Bearer and no version line. `command rm -f` removes an old file or a link in
        # its place first, past an alias or a function named rm, `>|` writes even under noclobber,
        # and chmod runs only after a write.
        self.assertEqual(shlex.split(KEY_LINES[9]),
                         ["[", "-z", "$MD_TOKEN", "]", "||", "{", "command", "rm", "-f",
                          CONFIG_FILE, "&&", "printf", 'header = "Authorization: %s"\\n',
                          "$MD_TOKEN", ">|", CONFIG_FILE, "&&", "chmod", "600", CONFIG_FILE + ";",
                          "}"])
        block = "\n".join(KEY_LINES)
        self.assertNotIn("!", block)  # no history expansion in an interactive shell
        for text in (" > ", "echo", "Bearer", "API-Version"):
            self.assertNotIn(text, block)
        self.assertEqual(KEY_LINES[10:], (")",))
        self.assertEqual(KEY_LINES[3:5], (f"mkdir -p -m 700 {CONFIG_HOME}",
                                          f"chmod 700 {CONFIG_HOME}"))
        # No `unset` at the end: the token ends with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "MD_TOKEN" in line],
                         [line for line in KEY_LINES if "MD_TOKEN" in line] * 2)
        self.assertEqual(lines.count("("), 2)
        self.assertEqual(lines.count(")"), 2)

    def test_token_check_pattern_matches_the_documented_character_set(self) -> None:
        # The shell pattern's set, read as a regular expression, refuses exactly what would break
        # the curl configuration line.
        pattern = re.compile(f"[^{re.escape(TOKEN_CHARACTERS)}]")
        # Built from fragments so that the repository's secret scan does not match this file.
        for token in ("ey" + "JhbGciOiJIUzI1NiJ9." + "ey" + "J0aWQiOjF9.abc_DEF-123", "abc123"):
            self.assertIsNone(pattern.search(token), token)
        for token in ('a"b', "a\\b", "a b", "a\tb", "Bearer x", "a=b", "a+b/c", "caf\u00e9"):
            self.assertIsNotNone(pattern.search(token), token)

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:3], ["env", "|", "grep"])
        self.assertEqual(words[3], "-oiE")
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        names = words[4][2:-2].split("|")
        self.assertEqual(
            names,
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_line_uses_the_fixed_prefix_and_check(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        self.assertIn(f" -H '{VERSION_HEADER}' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(tuple(words[16:18]), PREFIX[16:])
        self.assertEqual(words[18:], ["--json", body("CHECK"), API])
        # The single-quoted body holds nothing that zsh or bash would expand.
        self.assertFalse(set(body("CHECK")) & set("'$`!\\"))
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])), "CHECK")


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Get the personal API token", "3. Check the environment",
             "4. Save the token in a curl configuration file", "5. Check it",
             "6. Tell the Agent the paths", "7. First live use"],
        )
        for heading in ("Replacing the token", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "`https://api.monday.com/v2`",
                "Developers, then API token (some pages call it My access tokens)",
                "Administration, Connections, Personal API token",
                "viewers, guests and deactivated users cannot",
                "under Administration, Permissions (from monday.com's support pages; not "
                "verified)",
                "The token has all permission scopes and acts as",
                "including deleting boards and items, and it cannot be limited to reading or to "
                "some boards",
                "monday.com documents no expiry",
                "legacy app tokens stopped working on 2026-10-01, and the newer OAuth tokens "
                "expire",
                "are the only limits",
                "disposable classic board without consequential automations",
                "need curl 7.83.0 or newer: 7.82.0 added `--json`",
                "stops with exit code 26 when the `-K` file cannot be opened",
                "curl 7.82.0 carries on and sends the request without the token",
                "with no warning under the skill's `-sS`",
                "8.4.0",
                "Ubuntu 22.04 ships curl 7.81.0, which is too old",
                "Core's computer resource runs on macOS, Linux and Windows, but on Windows a "
                "conversation may run only Windows PowerShell commands, each approved on its own, "
                "not the `/usr/bin/env` commands this skill uses, so the skill cannot run there",
                "Branespace runs curl without them",
                "`CURL_HOME` does not matter",
                "`umask 077`",
                "`read -rs`",
                "`case` in the loop keeps the token only when it holds nothing but letters, "
                "digits, `.`, `_` and `-`",
                "(that every monday.com token passes this check is not verified)",
                "Control-D at the prompt leaves an old file as it was",
                "`printf` is built into the shell",
                "`command rm -f` first removes an old file, or a symbolic link in its place",
                "`command` skips an alias or a function named `rm`",
                "Control-C, not Return, to drop it (Control-U would keep it in the shell's",
                "in ksh, `read -rs` would show the token and save it in the shell history",
                "`bg` instead of `fg`, the block can spin in the background until",
                "`kill` with its job number", "pressed Return, the token is now on",
                "never written through that link",
                "`>|` writes the new file even when",
                "`noclobber` option is set",
                "`chmod 600` keeps it readable only by",
                "`(` and `)`",
                "pasted lines one at a time",
                "would run as a command",
                "subshell",
                "Control-C",
                "`set +x +a`",
                "`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`",
                "`POSIX_JOBS`",
                "`functrace`",
                "`extdebug`",
                "Control-Z",
                "asks again after an empty line",
                "`fg` typed after Control-Z",
                "a line of the block pasted a second time",
                "At the prompt, Control-Z does nothing, and Control-C cancels",
                "the trap has no effect once",
                "naming TSTP, a known limit",
                "`trap - TSTP` after the loop lets Control-Z stop the block again",
                "`ulimit -c 0` turns off core files for the block",
                "a race in zsh itself",
                "If the block prints \"Nothing was saved.\", it has ended without a",
                "a bash that sets `TMOUT`",
                "the line after `trap - TSTP` says \"Nothing was saved.\"",
                "Control-D on an empty line ends it",
                "`nocasematch` option set, the check also lets through",
                "and has at least 16 characters",
                "listed one by one",
                "no `Bearer`",
                "no `API-Version` line",
                "`MONDAY_API_TOKEN`",
                "`drwx------`",
                "`-rw-------`",
                "is the skill's CHECK",
                "`\"value\":\"2026-07\"`",
                "zsh, the default shell on macOS",
                "the quotes around `API-Version: 2026-07` keep it one argument",
                "without `~`",
                "only the two paths",
                "a change of one text column of a test item",
                "shows how monday.com keeps the line break",
                "which ends the old token at once and also breaks every other integration that "
                "uses it",
                "Where exactly the regenerate button is shown is not verified.",
                "Deleting the key file alone does not end the token.",
            ):
                self.assertIn(phrase, normal, phrase)
        # setup.md also says that the block keeps a shell with errexit open.
        self.assertIn("the block ends with status 0, which keeps a shell with `errexit` "
                      "on open", normalized(setup))

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = _prose(read_text(SETUP_MD))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)
        self.assertRegex(_prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_reads_before_it_changes(self) -> None:
        steps = re.search(r"## 7\. First live use\n(.*?)\n## ", read_text(SETUP_MD), re.DOTALL)[1]
        items = [normalized(item) for item in re.split(r"\n[0-9]\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 8)
        for item, phrase in zip(
            items,
            ("a CHECK", "a list of the boards", "a read of one board", "a list of that board's "
             "items", "a read of one item, its updates and the names of its files",
             "a change of one text column", "a new test item", "a plain-text update"),
            strict=True,
        ):
            self.assertIn(phrase, item)
        for item in items[5:]:
            self.assertIn("a read that confirms it", item)

    def test_setup_message_names_only_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        arguments = request("CHECK", curl=fields["curl"], config=fields["config"])
        self.assertEqual(classify(arguments), "CHECK")
        self.assertTrue(fields["config"].endswith("/.config/brane-monday/monday.curl"))
        self.assertEqual(json.loads(arguments[-2])["variables"], {})


if __name__ == "__main__":
    unittest.main()
