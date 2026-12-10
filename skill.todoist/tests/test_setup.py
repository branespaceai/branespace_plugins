"""The user's terminal lines and the key file in setup.md and README.md."""

from __future__ import annotations

import contextlib
import functools
import os
import re
import select
import shlex
import shutil
import signal
import stat
import string
import subprocess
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
    DOCUMENTS,
    ENV_LINE,
    INSTALL_LINES,
    KEY_LINES,
    PREFIX,
    README_MD,
    SETUP_MD,
    TOKEN_CHARACTERS,
    TOKEN_CHECK_LINE,
    TOKEN_LENGTH,
    TOKEN_PROMPT,
    USER_TERMINAL_LINES,
    fenced_blocks,
    normalized,
    read_text,
    sh_lines,
)

UNEXPECTED = "Unexpected characters: nothing was saved.\n"
NOT_A_TOKEN = "Not a 40-character API token: nothing was saved.\n"
# Fake tokens only, built from fragments so that the repository's secret scan does not match this
# file. The lines accept 40 ASCII letters and digits and nothing else; read -rs drops the spaces
# around a token.
_VALID = "test" + "0123456789" * 3 + "abcdef"
_TOKENS = {
    _VALID: None,
    "Z9" * 20: None,
    "  " + _VALID + "  ": None,
    "": NOT_A_TOKEN,
    "   ": NOT_A_TOKEN,
    "c" * 39: NOT_A_TOKEN,
    "c" * 41: NOT_A_TOKEN,
    'a"b' + "c" * 37: UNEXPECTED,
    "a\\b" + "c" * 37: UNEXPECTED,
    "a b" + "c" * 37: UNEXPECTED,
    "a-b" + "c" * 37: UNEXPECTED,
    "a_b" + "c" * 37: UNEXPECTED,
    "a$b" + "c" * 37: UNEXPECTED,
    "a\tb" + "c" * 37: UNEXPECTED,
    "t\xe9" + "c" * 38: UNEXPECTED,
    "t\uff21" + "c" * 38: UNEXPECTED,
    "t\U00000435" + "c" * 38: UNEXPECTED,
    "c" * 39 + "\U0000200b": UNEXPECTED,
}


@functools.cache
def _locales() -> tuple[str, ...]:
    """C and a UTF-8 locale that bash accepts here: en_US.UTF-8, as on macOS, or else C.UTF-8,
    as in a python:3.14-slim container, which has no en_US.UTF-8."""
    for name in ("en_US.UTF-8", "C.UTF-8"):
        probe = subprocess.run(
            [shutil.which("bash") or "bash", "--noprofile", "--norc", "-c", ":"],
            env={"PATH": "/usr/bin:/bin", "LANG": name, "LC_ALL": name},
            capture_output=True, text=True, check=False,
        )
        if probe.returncode == 0 and not probe.stderr:
            return ("C", name)
    return ("C",)


def _shells() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name)
        if program:
            shells[name] = [program, *options]
    return shells


def _run(command: list[str], script: str, token: str, home: str, locale: str = "C"):
    environment = {"HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale, "LC_ALL": locale}
    return subprocess.run(
        [*command, script], input=token + "\n", capture_output=True, text=True,
        env=environment, cwd=home, timeout=30, check=False,
    )


def _header(token: str) -> str:
    return 'header = "Authorization: Bearer ' + token + '"\n'


_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
CONTROL_C = b"\x03"
CONTROL_Z = b"\x1a"
# Typed after the block: what the shell still holds. Its output, unlike its echo, has no %s.
CHECK = 'printf \'CHECK:[%s][%s]\\n\' "${TD_TOKEN-unset}" "$(umask -S)"'
_CHECKED = re.compile(rb"CHECK:\[(?!%s)[^\r\n]*\r\n")
CLEAN = "CHECK:[unset][u=rwx,g=rx,o=rx]"


def _paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                    value: str, interrupt: bool = False,
                    suspend: bool = False) -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the token and press Return,
    or press Control-C instead of Return if `interrupt`; then type CHECK, and exit. With
    `suspend`, press Control-Z at the prompt before pasting and, if that stops the block,
    type `fg` to resume it, as a user would.

    Like a real terminal, the pty wraps a paste in bracketed-paste markers only while the shell
    has turned that mode on, Return sends CR, and input goes out a little at a time while the
    screen is read. Each step waits until the shell has printed nothing for a moment and the tty
    or the screen shows the state it needs; the deadline only ends a test that would otherwise
    hang. Returns the steps that never came, everything the screen showed and the shell's wait
    status. Adapted from skill.activecampaign's tests/test_setup.py (pull request 72)."""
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
        # If Control-Z stopped the block, the shell's prompt is back and the user types fg.
        if suspend and not (send("Control-Z", CONTROL_Z)
                            and settle("after Control-Z", lambda: True)
                            and (asked() or (send("type fg", b"fg\r")
                                             and settle("after fg", lambda: True)))):
            return
        if not paste("paste the token", value):
            return
        if not send("Control-C" if interrupt else "Return after the token",
                    CONTROL_C if interrupt else b"\r"):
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
        with contextlib.suppress(ProcessLookupError):
            if missed:
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, screen.decode("utf-8", "replace"), status


def _pty_variants(case: unittest.TestCase) -> dict[str, tuple[str, list[str], str]]:
    """bash without bracketed paste, as macOS's bash 3.2 runs, also with a DEBUG trap under set -T
    or extdebug; where installed, zsh with and without bracketed paste and zsh with POSIX_JOBS,
    which leaves job control on in the block; each starting from umask 022 so that CHECK shows
    whether the block's umask 077 stayed behind."""
    history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY; umask 022"
    shells = _shells()
    case.assertIn("bash", shells)
    # bash 5 turns bracketed paste on; off, it runs pasted lines one at a time as macOS's bash
    # 3.2 does, which ignores the setting.
    bash_prelude = "umask 022; bind 'set enable-bracketed-paste off' 2>/dev/null"
    variants = {"bash": ("bash", ["--noprofile", "--norc", "-i"], bash_prelude)}
    # functrace or extdebug with a DEBUG trap, as bash-preexec can set them: the block inherits the
    # trap, which in bash 5.1 and 5.2 gives the terminal back to the shell after `mkdir` and
    # `chmod`; bash 3.2 and 5.3 keep it, so there these variants pass without the line too.
    for name, option in (("functrace", "set -T"), ("extdebug", "shopt -s extdebug")):
        variants[f"bash, {name} and a DEBUG trap"] = (
            "bash", ["--noprofile", "--norc", "-i"], f"{bash_prelude}; {option}; trap ': dbg' DEBUG"
        )
    if "zsh" in shells:
        variants["zsh, bracketed paste"] = ("zsh", ["-f", "-i"], history_on)
        variants["zsh, no bracketed paste"] = (
            "zsh", ["-f", "-i"], history_on + "; unset zle_bracketed_paste"
        )
        variants["zsh, POSIX_JOBS"] = (
            "zsh", ["-f", "-i"], history_on + "; setopt POSIX_JOBS"
        )
    return variants


def _terminal(home: str) -> dict[str, str]:
    return {
        "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color", "LANG": "C",
        "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
    }


class UserTerminalTests(unittest.TestCase):
    def test_a_pasted_token_block_keeps_the_token_off_the_screen_and_out_of_history(self) -> None:
        # The setup says: paste the block and press Return, then paste the token when the block asks
        # for it. A pasted block behaves differently per shell: bash 3.2 (and zsh without bracketed
        # paste) runs a block that ends in a line break at once, so that Return reaches the read,
        # while zsh with bracketed paste (the macOS default) waits for it. The parentheses and the
        # loop that asks again after an empty line keep the token out of the prompt in every case,
        # with LF or CR line breaks (terminals paste CR) and with or without the last one, and the
        # subshell leaves neither the token nor its umask in the shell. The block ignores Control-Z
        # at the prompt: stopped there and resumed with `fg`, it would show the token as it is
        # pasted. Fake token only.
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            for breaks, ending, suspend in (("\n", "\n", False), ("\n", "", False),
                                            ("\r", "\r", False), ("\r", "", False),
                                            ("\n", "\n", True)):
                label = (name, repr(breaks), repr(ending), "Control-Z" if suspend else "")
                with tempfile.TemporaryDirectory() as home:
                    missed, screen, status = _paste_on_a_pty(
                        [shells[shell][0], *options], _terminal(home), prelude,
                        breaks.join(KEY_LINES) + ending, _VALID, suspend=suspend,
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertNotIn(_VALID, screen, label)
                    self.assertNotRegex(screen, r"Stopped|suspended", label)
                    # Printed lines only; the terminal wraps the echo of the block itself.
                    self.assertNotRegex(screen, r"(?m)^(Unexpected characters|Not a 40-char)",
                                        label)
                    self.assertIn(CLEAN, screen, label)
                    recorded = Path(home, "history").read_text(encoding="utf-8",
                                                               errors="replace")
                    self.assertIn("read -rs TD_TOKEN", recorded, label)
                    self.assertNotIn(_VALID, recorded, label)
                    key_file = Path(home, ".config", "brane-todoist", "todoist.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID),
                                     label)
                    self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)

    def test_control_c_after_pasting_the_token_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted token, and the subshell ends.
        # bash and zsh skip the rest of a brace group after Control-C, so braces would have left
        # the umask changed and an empty TD_TOKEN set. Fake token only.
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                missed, screen, status = _paste_on_a_pty(
                    [shells[shell][0], *options], _terminal(home), prelude,
                    "\n".join(KEY_LINES) + "\n", _VALID, interrupt=True,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertIn(CLEAN, screen, name)
                self.assertNotIn(_VALID, screen, name)
                self.assertNotIn(_VALID, Path(home, "history").read_text(encoding="utf-8",
                                                                         errors="replace"), name)
                self.assertEqual(list(Path(home, ".config", "brane-todoist").iterdir()), [],
                                 name)

    def test_setup_says_to_press_return_and_to_paste_the_token_only_when_asked(self) -> None:
        # Pasting the token at the shell's prompt, before the block asks for it, would show it
        # and keep it in the history; so both pages say to press Return after the block and to
        # wait.
        for path in (SETUP_MD, README_MD):
            text = read_text(path)
            start = text.index(TOKEN_CHECK_LINE)
            after = normalized(text[start:text.index("\n\n", text.index("```", start) + 4)])
            self.assertRegex(after, r"[Pp]astes? the whole block and press(es)? Return\.",
                             path.name)
            self.assertIn("When it asks for the token", after, path.name)
            self.assertRegex(after, r"[Nn]ever pastes? the token before the block asks for it",
                             path.name)

    def test_an_empty_line_makes_the_token_lines_ask_again(self) -> None:
        # The Return that the user presses after pasting a block that bash 3.2 already runs
        # reaches the read as an empty line: the loop asks again and takes the token from the
        # next line. Fake token only.
        for shell, command in _shells().items():
            with tempfile.TemporaryDirectory() as home:
                result = _run(command, "\n".join(KEY_LINES), "\n" + _VALID, home)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertEqual(result.stdout, f"{TOKEN_PROMPT}\n" * 2, shell)
                key_file = Path(home, ".config", "brane-todoist", "todoist.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID), shell)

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
                prelude = f"PATH={tools}:/usr/bin:/bin\nexport TD_TOKEN=old\nset -x -a\n"
                result = _run(command, prelude + "\n".join(KEY_LINES), _VALID, home)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertEqual(result.stdout, TOKEN_PROMPT + "\n", shell)
                self.assertNotIn(_VALID, result.stdout + result.stderr, shell)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, shell)  # mkdir, chmod, rm, chmod
                self.assertNotRegex(environments, r"(?m)^TD_TOKEN=", shell)
                self.assertNotIn(_VALID, environments, shell)
                key_file = Path(home, ".config", "brane-todoist", "todoist.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(_VALID), shell)

    def test_token_lines_save_only_a_plain_token_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake tokens in a temporary home, without the user's
        # startup files, in the C locale and in a UTF-8 one; nothing here runs curl or contacts
        # Todoist.
        script = "\n".join(KEY_LINES)
        shells = _shells()
        self.assertIn("bash", shells)
        for shell, command in shells.items():
            for locale in _locales():
                for token, refusal in _TOKENS.items():
                    with tempfile.TemporaryDirectory() as home:
                        result = _run(command, script, token, home, locale)
                        label = (shell, locale, token)
                        self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                        folder = Path(home, ".config", "brane-todoist")
                        self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, label)
                        written = sorted(entry.name for entry in folder.iterdir())
                        if token.strip():
                            self.assertNotIn(token.strip(), result.stdout + result.stderr, label)
                        self.assertTrue(result.stdout.startswith(TOKEN_PROMPT), label)
                        if refusal is not None:
                            # The token's own Return, then, for an empty one, the prompt again
                            # and the end of the input.
                            self.assertIn(result.stdout,
                                          (f"{TOKEN_PROMPT}\n{refusal}",
                                           f"{TOKEN_PROMPT}\n{TOKEN_PROMPT}{refusal}"), label)
                            self.assertEqual(written, [], label)
                            continue
                        self.assertEqual(result.stdout, f"{TOKEN_PROMPT}\n", label)
                        self.assertEqual(written, ["todoist.curl"], label)
                        key_file = folder / "todoist.curl"
                        self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                        self.assertEqual(key_file.read_text(encoding="utf-8"),
                                         _header(token.strip()), label)

    def test_a_range_would_let_an_accented_token_through_somewhere(self) -> None:
        # Why the letters are listed: the same line with ranges accepts the accented letter in
        # at least one shell and locale here (bash 3.2 under a UTF-8 locale on macOS); where no
        # shell does, this check has nothing to show and is skipped.
        ranged = "\n".join(line.replace(TOKEN_CHARACTERS, "A-Za-z0-9") for line in KEY_LINES)
        accented = "t\xe9" + "c" * 38
        results = []
        for command in _shells().values():
            for locale in _locales():
                with tempfile.TemporaryDirectory() as home:
                    _run(command, ranged, accented, home, locale)
                    results.append(Path(home, ".config", "brane-todoist", "todoist.curl")
                                   .exists())
        if not any(results):
            self.skipTest("no shell here widens a range to accented letters")
        self.assertFalse(all(results))

    def test_token_lines_replace_an_old_file_or_a_link_even_under_noclobber(self) -> None:
        # An old file may be read-only or a link to a file elsewhere, such as in a synced folder
        # of dotfiles, and some users set noclobber. A folder in the file's place stops the lines
        # with an error before anything is written or its mode changes. Fake token only.
        script = "set -o noclobber\n" + "\n".join(KEY_LINES)
        for shell, command in _shells().items():
            for existing in ("file", "read-only file", "link", "folder"):
                with tempfile.TemporaryDirectory() as home:
                    folder = Path(home, ".config", "brane-todoist")
                    folder.mkdir(parents=True, mode=0o700)
                    target, elsewhere = folder / "todoist.curl", Path(home, "elsewhere.curl")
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
                    self.assertNotIn(_VALID, result.stdout + result.stderr, label)
                    if existing == "folder":
                        self.assertNotEqual(result.returncode, 0, label)
                        self.assertIn("todoist.curl", result.stderr, label)
                        self.assertEqual(list(target.iterdir()), [], label)
                        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o755, label)
                        continue
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertFalse(target.is_symlink(), label)
                    self.assertEqual(target.read_text(encoding="utf-8"), _header(_VALID), label)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
                    if existing == "link":
                        self.assertEqual(elsewhere.read_text(encoding="utf-8"), "old\n", label)

    def test_user_lines_are_the_documented_setup_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(
                    set(sh_lines(path)) & USER_TERMINAL_LINES, f"{path.name} repeats setup lines"
                )
        for path in (SETUP_MD, README_MD):
            for line in sh_lines(path):
                self.assertNotRegex(
                    line.replace("command -v", "command").replace("read -rs", "read"),
                    r"(^| )-[kvoLdFGXH]( |$)|--insecure|--trace|--data|TODOIST_API_TOKEN"
                    r"|TODOIST_TOKEN|\becho\b|\bexport TD|\bsudo\b|\bcat\b|history|/api/v1/user"
                    r"|/sync|[0-9a-f]{40}",
                    (path.name, line),
                )

    def test_token_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh")
                      if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        # The parentheses make a shell read the whole pasted block before `read -rs` runs, and
        # make it a subshell whose first line turns off tracing and exporting and drops the name.
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset TD_TOKEN")
        # Its second line makes it ignore Control-Z, which would stop it at the prompt and, after
        # `fg`, leave the terminal echoing the token as it is pasted. `set +m` comes first: zsh with
        # POSIX_JOBS leaves job control on in the block and would refuse the trap. `trap - DEBUG`
        # then drops an inherited DEBUG trap: under functrace or extdebug, bash runs it in the
        # block, where bash 5.1 and 5.2 give the terminal back to the user's shell after `mkdir` and
        # `chmod`.
        self.assertEqual(KEY_LINES[2], "set +m; trap '' TSTP; trap - DEBUG")
        self.assertEqual(KEY_LINES[5:7], (
            "umask 077",
            f'TD_TOKEN=; while [ -z "$TD_TOKEN" ]; do printf \'{TOKEN_PROMPT}\'; '
            "read -rs TD_TOKEN || break; printf '\\n'; done",
        ))
        # The loop names what it waits for, says that nothing will show, and asks again after an
        # empty line, such as the Return pressed after a block that bash 3.2 is already running.
        self.assertEqual(TOKEN_PROMPT, "Todoist API token (hidden), then Return: ")
        self.assertEqual(KEY_LINES[7], TOKEN_CHECK_LINE)
        # The file is written only when every character is an ASCII letter or digit and the
        # token has 40 characters; printf is a shell builtin in zsh and bash, so the token
        # reaches no program's argv, and the file holds exactly the one header line that curl
        # reads with -K. The letters are listed one by one, never as a range that a locale can
        # widen.
        words = shlex.split(TOKEN_CHECK_LINE)
        self.assertEqual(words[:4], ["case", "$TD_TOKEN", "in", f"*[^{TOKEN_CHARACTERS}]*)"])
        self.assertEqual(TOKEN_CHARACTERS,
                         string.ascii_uppercase + string.ascii_lowercase + string.digits)
        self.assertNotIn("-", words[3])
        # `rm -f` removes an old file or a link in its place first, `>|` writes even under
        # noclobber, and chmod runs only after a write.
        write = words.index("?" * TOKEN_LENGTH + ")")
        self.assertEqual(words[write : write + 15],
                         ["?" * TOKEN_LENGTH + ")", "rm", "-f", CONFIG_FILE, "&&", "printf",
                          'header = "Authorization: Bearer %s"\\n', "$TD_TOKEN", ">|",
                          CONFIG_FILE, "&&", "chmod", "600", CONFIG_FILE, ";;"])
        self.assertEqual(words[-5:], ["*)", "printf",
                                      "Not a 40-character API token: nothing was saved.\\n", ";;",
                                      "esac"])
        self.assertEqual(TOKEN_CHECK_LINE.count(" >| "), 1)
        self.assertNotIn(" > ", TOKEN_CHECK_LINE)
        self.assertLess(TOKEN_CHECK_LINE.index("Unexpected"), TOKEN_CHECK_LINE.index(" rm -f "))
        self.assertNotIn("!", TOKEN_CHECK_LINE)  # no history expansion in an interactive shell
        for text in ("echo", "Todoist-Version", "pk_"):
            self.assertNotIn(text, TOKEN_CHECK_LINE)
        self.assertEqual(KEY_LINES[8:], (")",))
        self.assertEqual(KEY_LINES[3:5],
                         (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}"))
        # No `unset` at the end: the token ends with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "TD_TOKEN" in line],
                         [line for line in KEY_LINES if "TD_TOKEN" in line] * 2)
        self.assertEqual(lines.count("("), 2)
        self.assertEqual(lines.count(")"), 2)

    def test_token_check_matches_the_documented_character_set(self) -> None:
        # The shell patterns, read as regular expressions: the first refuses exactly what would
        # break the curl configuration line, and the second keeps only tokens of 40 characters.
        refuse = re.compile(f"[^{TOKEN_CHARACTERS}]")
        write = re.compile(".{40}", re.DOTALL)
        # Built from fragments so that the repository's secret scan does not match this file.
        for token in ("0123456789abcdef" + "0123456789abcdef" + "01234567", "a" * 40,
                      "Z9" * 20):
            self.assertIsNone(refuse.search(token), token)
            self.assertIsNotNone(write.fullmatch(token), token)
        for token in ('a"b' + "c" * 37, "a\\b" + "c" * 37, "a b" + "c" * 37, "a\tb" + "c" * 37,
                      "Bearer " + "a" * 33, "a=b" + "c" * 37, "a+b/" + "c" * 36,
                      "caf\u00e9" + "c" * 36, "a-b" + "c" * 37, "a_b" + "c" * 37):
            self.assertIsNotNone(refuse.search(token), token)
        for token in ("", "a" * 39, "a" * 41, "abc"):
            self.assertTrue(refuse.search(token) or not write.fullmatch(token), token)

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

    def test_check_line_uses_the_fixed_prefix_and_the_projects_read(self) -> None:
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        self.assertTrue(CHECK_LINE.endswith(f" '{API}projects?limit=50'"))
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:15])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(words[16:], [API + "projects?limit=50"])
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])),
                         "PROJECTS")
        # The check never reads the user's record, whose reply holds the token.
        self.assertNotIn("/user", CHECK_LINE)


if __name__ == "__main__":
    unittest.main()
