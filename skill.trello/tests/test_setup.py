"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import contextlib
import os
import re
import select
import shlex
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from collections.abc import Callable
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from tests.policy import classify
from tests.support import (
    API,
    CHECK_LINE,
    COMMANDS_MD,
    CONFIG_FILE,
    CONFIG_HOME,
    CURL_CHECK_LINE,
    DOCUMENTS,
    ENV_LINE,
    FOLDER_CHECK_LINE,
    HEADER_FORMAT,
    INSTALL_LINES,
    KEY_LINES,
    KEY_PROMPT,
    PREFIX,
    README_MD,
    REMOVE_LINE,
    ROUTES,
    SETUP_MD,
    TOKEN_PROMPT,
    USER_TERMINAL_LINES,
    fenced_blocks,
    normalized,
    prose,
    read_text,
    section,
    sh_lines,
)

# Fake values only, built so that no file holds a run of hexadecimal characters: a key of 32
# hexadecimal characters, as Trello's OpenAPI description gives it, a token of 64, as in its
# example, and other letters and digits.
KEY = "0123456789abcdef" * 2
TOKEN = "fedcba9876543210" * 4
SAVED = {
    (KEY, TOKEN): (KEY, TOKEN),
    ("  " + KEY + "  ", TOKEN + "  "): (KEY, TOKEN),
    ("testkeyAAAAAAAAAAAAA0123", "testtokenBBBBBBBBBBBB4567"): (
        "testkeyAAAAAAAAAAAAA0123", "testtokenBBBBBBBBBBBB4567"),
}
# Values that would break the file's quoted line, or are too short to be a key or a token.
REFUSED = (
    ("", TOKEN), (KEY, ""), ("", ""), ("short", TOKEN), (KEY, "t" * 19), ("k" * 19, TOKEN),
    (KEY + '"', TOKEN), (KEY, TOKEN + "\\"), (KEY[:10] + " " + KEY[10:], TOKEN),
    (KEY + "-x", TOKEN), (KEY, TOKEN + "$(id)"), (KEY, "`id`" + TOKEN), (KEY + ",", TOKEN),
    (KEY, TOKEN + "'"),
    # Letters outside A to Z, which a range such as A-Z matches in macOS's bash 3.2 under a UTF-8
    # locale: an accented letter, a sharp s and full-width letters.
    (KEY + "\u00e9", TOKEN), ("\u00c9" + KEY, TOKEN), (KEY, TOKEN[:20] + "\u00df" + TOKEN[20:]),
    (KEY[:8] + "\uff41" + KEY[8:], TOKEN), (KEY, TOKEN + "\uff21"),
)
NOTHING_SAVED = "Trello key file: none; nothing was saved\n"
SAVED_OUTPUT = f"{KEY_PROMPT}\n{TOKEN_PROMPT}\nTrello key file: trello.curl\n"


def _header(key: str, token: str) -> str:
    """The file's one line: curl reads the escaped quotes inside the quoted header value."""
    return HEADER_FORMAT % (key, token) + "\n"


def _setup_message(path: Path) -> list[str]:
    return [
        block for block in fenced_blocks(read_text(path), "text")
        if block.startswith("Trello setup")
    ]


def _shells() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name)
        if program:
            shells[name] = [program, *options]
    return shells


def _locales() -> list[str]:
    """The C locale, and a UTF-8 locale where one is installed."""
    try:
        listed = subprocess.run(
            ["locale", "-a"], capture_output=True, text=True, timeout=30, check=False
        ).stdout.split()
    except OSError:
        listed = []
    utf8 = [name for name in ("en_US.UTF-8", "en_US.utf8", "C.UTF-8", "C.utf8") if name in listed]
    return ["C", *utf8[:1]]


def _run(command: list[str], script: str, home: str, key: str, token: str, locale: str = "C"):
    return subprocess.run(
        [*command, script], input=f"{key}\n{token}\n", capture_output=True, text=True,
        encoding="utf-8",
        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale, "LC_ALL": locale}, cwd=home,
        timeout=30, check=False,
    )


_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# The line the key lines print last, as the terminal shows it; not the block's own echo, which
# holds `%s` in its place.
_REPORTED = re.compile(rb"Trello key file: (?!%s)[^\r\n]*\r\n")
CONTROL_C = b"\x03"
# Typed after the block: what the shell still holds. The output, unlike the echoed command, has no %s.
CHECK = 'printf \'CHECK:[%s][%s][%s]\\n\' "${TRELLO_KEY-unset}" "${TRELLO_TOKEN-unset}" "$(umask -S)"'
_CHECKED = re.compile(rb"CHECK:\[(?!%s)[^\r\n]*\r\n")
CLEAN = "CHECK:[unset][unset][u=rwx,g=rx,o=rx]"


def _paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                    values: tuple[str, str], interrupt_at: str | None = None,
                    ) -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, each time the block asks (its prompt ends
    the screen and `read -s` waits, with ICANON on and ECHO off), paste the next value and press
    Return, or press Control-C at the prompt `interrupt_at`; then type CHECK, and exit.

    Like a real terminal, the pty wraps a paste in bracketed-paste markers only while the shell
    has turned that mode on, Return sends CR, and input goes out a little at a time while the
    screen is read. Each step waits until the shell has printed nothing for a moment and the tty
    or the screen shows the state it needs; the deadline only ends a test that would otherwise
    hang. Returns the steps that never came, everything the screen showed and the shell's wait
    status."""
    import pty
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # The child becomes the shell.
        try:
            # As a terminal does: a runner that ignores SIGINT (nohup, a background job) would
            # pass that on, and bash would then ignore Control-C.
            signal.signal(signal.SIGINT, signal.SIG_DFL)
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

    def asking(prompt: str) -> Callable[[], bool]:
        def check() -> bool:
            modes = termios.tcgetattr(fd)[3]
            return (screen.endswith(prompt.encode()) and bool(modes & termios.ICANON)
                    and not modes & termios.ECHO)
        return check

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
                and send("Return after the block", b"\r")):
            return
        for prompt, value in zip((KEY_PROMPT, TOKEN_PROMPT), values, strict=True):
            if not settle(prompt, asking(prompt)):
                return
            if prompt == interrupt_at:
                if not send("Control-C", CONTROL_C):
                    return
                break
            if not (paste("paste " + prompt, value) and send("Return after " + prompt, b"\r")):
                return
        else:
            if not settle("report", lambda: _REPORTED.search(screen) is not None):
                return
        if not settle("line editor after the block", editing):
            return
        if not (send("type the check", CHECK.encode() + b"\r")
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
    """bash 3.2 and, where installed, zsh with and without bracketed paste, each starting from
    umask 022 so that CHECK shows whether the block's umask 077 stayed behind."""
    history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY; umask 022"
    shells = _shells()
    case.assertIn("bash", shells)
    variants = {"bash": ("bash", ["--noprofile", "--norc", "-i"], "umask 022")}
    if "zsh" in shells:
        variants["zsh, bracketed paste"] = ("zsh", ["-f", "-i"], history_on)
        variants["zsh, no bracketed paste"] = (
            "zsh", ["-f", "-i"], history_on + "; unset zle_bracketed_paste"
        )
    return variants


def _report(stdout: str) -> str:
    """What the key lines print after their last prompt: the line naming the file written."""
    for prompt in (TOKEN_PROMPT, KEY_PROMPT):
        if prompt in stdout:
            return stdout.rsplit(prompt, 1)[1].removeprefix("\n")
    return stdout


class _Recorder(BaseHTTPRequestHandler):
    headers_seen: list[str] = []

    def do_GET(self) -> None:  # noqa: N802
        type(self).headers_seen.append(self.headers.get("Authorization", ""))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *args: object) -> None:
        pass


class UserTerminalTests(unittest.TestCase):
    def test_a_pasted_key_block_keeps_the_values_off_the_screen_and_out_of_history(self) -> None:
        # The setup says: paste the block and press Return, then paste the key and the token when
        # the block asks for each. A pasted block behaves differently per shell: bash 3.2 (and zsh
        # without bracketed paste) runs a block that ends in a line break at once, so that Return
        # reaches the first read, while zsh with bracketed paste (the macOS default) waits for it.
        # The parentheses and the loops that ask again after an empty line keep both values out of
        # the prompt in every case, with or without the block's last line break, and the subshell
        # leaves neither value nor its umask in the shell. Fake values only; nothing runs curl.
        variants = _pty_variants(self)
        shells = _shells()
        for name, (shell, options, prelude) in variants.items():
            for ending in ("\n", ""):
                label = (name, repr(ending))
                with tempfile.TemporaryDirectory() as home:
                    history = Path(home, "history")
                    environment = {
                        "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                        "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                    }
                    missed, screen, status = _paste_on_a_pty(
                        [shells[shell][0], *options], environment, prelude,
                        "\n".join(KEY_LINES) + ending, (KEY, TOKEN),
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    for value in (KEY, TOKEN):
                        self.assertNotIn(value, screen, label)
                    self.assertIn("Trello key file: trello.curl\r\n", screen, label)
                    self.assertIn(CLEAN, screen, label)
                    recorded = history.read_text(encoding="utf-8", errors="replace")
                    for line in ("read -rs TRELLO_KEY", "read -rs TRELLO_TOKEN"):
                        self.assertIn(line, recorded, label)
                    for value in (KEY, TOKEN):
                        self.assertNotIn(value, recorded, label)
                    key_file = Path(home, ".config", "brane-trello", "trello.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"), _header(KEY, TOKEN),
                                     label)
                    self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)

    def test_control_c_at_the_token_prompt_leaves_nothing_behind(self) -> None:
        # zsh skips the rest of a brace group after Control-C, so a key already read would have
        # stayed in the shell; the subshell takes the key and the umask with it.
        for name, (shell, options, prelude) in _pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                history = Path(home, "history")
                environment = {
                    "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                }
                missed, screen, status = _paste_on_a_pty(
                    [_shells()[shell][0], *options], environment, prelude,
                    "\n".join(KEY_LINES) + "\n", (KEY, TOKEN), interrupt_at=TOKEN_PROMPT,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertIn(CLEAN, screen, name)
                self.assertNotIn(KEY, screen, name)
                self.assertNotIn(KEY, history.read_text(encoding="utf-8", errors="replace"), name)
                self.assertFalse(Path(home, ".config", "brane-trello", "trello.curl").exists())

    def test_setup_says_to_press_return_and_to_paste_each_value_only_when_asked(self) -> None:
        # Pasting the key at the shell's prompt, before the block asks for it, would show it and
        # keep it in the history; so both pages say to press Return after the block and to wait.
        for path in (SETUP_MD, README_MD):
            text = read_text(path)
            start = text.index(KEY_LINES[-2])
            after = normalized(text[start:text.index("\n\n", text.index("```", start) + 4)])
            self.assertRegex(after, r"[Pp]astes? the whole block and press(es)? Return\.",
                             path.name)
            self.assertRegex(after, r"[Nn]ever pastes? the key or the token before the block "
                                    r"asks for it", path.name)
            self.assertIn("When it asks for the key", after, path.name)
            self.assertIn("when it asks for the token", after, path.name)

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
                # zsh reads `!` as a history reference in an interactive terminal.
                self.assertNotIn("!", line, (path.name, line))
                self.assertNotRegex(
                    line.replace("command -v", "command").replace("read -rs", "read"),
                    r"(^| )-[kvoLHdFX]( |$)|--insecure|--trace|--data|\becho\b|\bexport\b"
                    r"|\bsudo\b|\bcat\b|history|\bset -x\b|[?&](key|token)=",
                    (path.name, line),
                )

    def test_values_are_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        # The shell reads the whole block, up to `}`, before it runs any line of it.
        self.assertEqual(len(KEY_LINES), 12)
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset TRELLO_KEY TRELLO_TOKEN TRELLO_FILE")
        self.assertEqual(
            KEY_LINES[2:7],
            (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}", "umask 077",
             f'TRELLO_KEY=; while [ -z "$TRELLO_KEY" ]; do printf \'{KEY_PROMPT}\'; '
             "read -rs TRELLO_KEY || break; printf '\\n'; done",
             f'TRELLO_TOKEN=; while [ -z "$TRELLO_TOKEN" ]; do printf \'{TOKEN_PROMPT}\'; '
             "read -rs TRELLO_TOKEN || break; printf '\\n'; done"),
        )
        # Each loop names what it waits for, says that nothing will show, and asks again after an
        # empty line, such as the Return pressed after a block that bash 3.2 is already running.
        self.assertEqual((KEY_PROMPT, TOKEN_PROMPT), ("Trello API key (hidden), then Return: ",
                                                      "Trello token (hidden), then Return: "))
        # Nothing is written unless both values are ASCII letters and digits only, at least 20
        # each. The characters are listed one by one: in a UTF-8 locale, macOS's bash 3.2 lets a
        # range such as A-Z match accented and full-width letters.
        self.assertEqual(
            shlex.split(KEY_LINES[7]),
            ["case", "$TRELLO_KEY$TRELLO_TOKEN", "in",
             "*[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz]*)",
             "TRELLO_FILE=", ";;", "*)", "TRELLO_FILE=trello.curl", ";;", "esac"],
        )
        self.assertEqual(KEY_LINES[8], "[ ${#TRELLO_KEY} -ge 20 ] && [ ${#TRELLO_TOKEN} -ge 20 ] "
                                       "|| TRELLO_FILE=")
        # printf is a shell builtin in zsh and bash, so neither value reaches a program's argv,
        # and the file holds exactly the one header line that curl reads with -K. `rm -f` first
        # removes an old file or a link in its place, `>|` writes even under noclobber, and any
        # failure clears the name that the last line reports.
        target = f"{CONFIG_HOME}/$TRELLO_FILE"
        self.assertEqual(
            shlex.split(KEY_LINES[9]),
            ["[", "-n", "$TRELLO_FILE", "]", "&&", "rm", "-f", target, "&&", "printf",
             HEADER_FORMAT.replace("\\", "\\\\") + "\\n", "$TRELLO_KEY", "$TRELLO_TOKEN", ">|",
             target, "&&", "chmod", "600", target, "||", "TRELLO_FILE="],
        )
        self.assertEqual(shlex.split(KEY_LINES[10]),
                         ["printf", "Trello key file: %s\\n", "${TRELLO_FILE:-none; nothing was saved}"])
        # No `unset` at the end: the values end with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "TRELLO_" in line],
                         [line for line in KEY_LINES if "TRELLO_" in line] * 2)

    def test_key_lines_save_only_well_formed_values_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake values in a temporary home, without the user's
        # startup files, in the C locale and in a UTF-8 one; nothing here runs curl or contacts
        # Trello.
        script = "\n".join(KEY_LINES)
        shells = _shells()
        self.assertIn("bash", shells)
        locales = _locales()
        if sys.platform == "darwin":
            self.assertEqual(len(locales), 2, locales)
        cases = [*((values, saved) for values, saved in SAVED.items()),
                 *((values, None) for values in REFUSED)]
        for shell, command in shells.items():
            for locale in locales:
                for (key, token), saved in cases:
                    self._check_key_lines(command, script, (shell, locale, key, token), saved)

    def _check_key_lines(self, command: list[str], script: str, label: tuple[str, ...],
                         saved: tuple[str, str] | None) -> None:
        _, locale, key, token = label
        with tempfile.TemporaryDirectory() as home:
            result = _run(command, script, home, key, token, locale)
            self.assertEqual(result.returncode, 0, (label, result.stderr))
            self.assertEqual(result.stderr, "", label)
            folder = Path(home, ".config", "brane-trello")
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, label)
            written = sorted(entry.name for entry in folder.iterdir())
            for value in (key.strip(), token.strip()):
                if value:
                    self.assertNotIn(value, result.stdout, label)
            self.assertTrue(result.stdout.startswith(KEY_PROMPT), label)
            if saved is None:
                self.assertEqual(written, [], label)
                self.assertEqual(_report(result.stdout), NOTHING_SAVED, label)
                return
            self.assertEqual(written, ["trello.curl"], label)
            self.assertEqual(result.stdout, SAVED_OUTPUT, label)
            key_file = folder / "trello.curl"
            self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
            self.assertEqual(key_file.read_text(encoding="utf-8"), _header(*saved), label)

    def test_key_lines_replace_a_file_under_noclobber_and_report_a_failed_write(self) -> None:
        # Some users set noclobber in their shell, an old key file may be read-only or a link to a
        # file elsewhere, and a write can fail. None of them may leave an old key in place, write
        # through a link, or end in a report of a file that was not written. Fake values only.
        script = "set -o noclobber\n" + "\n".join(KEY_LINES)
        for shell, command in _shells().items():
            for existing in ("file", "read-only file", "link", "folder"):
                with tempfile.TemporaryDirectory() as home:
                    folder = Path(home, ".config", "brane-trello")
                    folder.mkdir(parents=True, mode=0o700)
                    target = folder / "trello.curl"
                    elsewhere = Path(home, "elsewhere.curl")
                    if existing == "folder":
                        target.mkdir()
                    elif existing == "link":
                        elsewhere.write_text("old\n", encoding="utf-8")
                        elsewhere.chmod(0o644)
                        target.symlink_to(elsewhere)
                    else:
                        target.write_text("old\n", encoding="utf-8")
                        target.chmod(0o400 if existing == "read-only file" else 0o644)
                    result = _run(command, script, home, KEY, TOKEN)
                    label = (shell, existing)
                    self.assertEqual(result.returncode, 0, (label, result.stderr))
                    self.assertNotIn(KEY, result.stdout + result.stderr, label)
                    self.assertNotIn(TOKEN, result.stdout + result.stderr, label)
                    if existing == "folder":
                        self.assertNotEqual(result.stderr, "", label)
                        self.assertEqual(_report(result.stdout), NOTHING_SAVED, label)
                        continue
                    self.assertEqual(result.stderr, "", label)
                    self.assertEqual(result.stdout, SAVED_OUTPUT, label)
                    self.assertFalse(target.is_symlink(), label)
                    self.assertEqual(target.read_text(encoding="utf-8"), _header(KEY, TOKEN))
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
                    if existing == "link":
                        self.assertEqual(elsewhere.read_text(encoding="utf-8"), "old\n", label)

    def test_key_lines_neither_trace_nor_export_the_values(self) -> None:
        # A user's shell may trace commands (`set -x`), export every variable (`set -a`) or
        # already export the block's names. The first line turns tracing and exporting off and
        # drops the names, for the block only, so no trace shows a value and `mkdir`, `rm` and
        # `chmod` never receive one. The stand-ins log their environment and run the real
        # commands. Fake values only.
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
                prelude = (f"PATH={tools}:/usr/bin:/bin\n"
                           "export TRELLO_KEY=old TRELLO_TOKEN=old TRELLO_FILE=old\n"
                           "set -x -a\n")
                result = _run(command, prelude + "\n".join(KEY_LINES), home, KEY, TOKEN)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertEqual(result.stdout, SAVED_OUTPUT, shell)
                for value in (KEY, TOKEN):
                    self.assertNotIn(value, result.stdout + result.stderr, shell)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, shell)  # mkdir, chmod, rm, chmod
                self.assertNotIn("TRELLO_", environments, shell)
                key_file = Path(home, ".config", "brane-trello", "trello.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(KEY, TOKEN), shell)

    def test_curl_sends_the_documented_header_from_the_file(self) -> None:
        # The file the lines write is a curl configuration file that makes curl send Trello's
        # documented Authorization header. A test server on the loopback address records it;
        # nothing contacts Trello, and the values are fake.
        curl = shutil.which("curl", path="/usr/bin:/bin")
        if curl is None:
            self.skipTest("curl is not installed here")
        _Recorder.headers_seen = []
        server = HTTPServer(("127.0.0.1", 0), _Recorder)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as home:
                command = _shells()["bash"]
                self.assertEqual(_run(command, "\n".join(KEY_LINES), home, KEY, TOKEN).returncode,
                                 0)
                config = Path(home, ".config", "brane-trello", "trello.curl")
                port = server.server_address[1]
                result = subprocess.run(
                    [curl, "-q", "-sS", "--max-time", "10", "-K", str(config),
                     f"http://127.0.0.1:{port}/1/{ROUTES['ME']}"],
                    capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"},
                    timeout=30, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(
            _Recorder.headers_seen,
            [f'OAuth oauth_consumer_key="{KEY}", oauth_token="{TOKEN}"'],
        )

    def test_curl_without_a_usable_key_file(self) -> None:
        # commands.md, exit code 26: curl 7.83.0 or newer stops before it sends anything when
        # CONFIG is missing or unreadable, but an empty file or a folder in its place does not
        # stop curl 8.7.1, which then sends the request without the key and the token. A test
        # server on the loopback address records what arrives; nothing contacts Trello.
        curl = shutil.which("curl", path="/usr/bin:/bin")
        if curl is None:
            self.skipTest("curl is not installed here")
        words = subprocess.run([curl, "--version"], capture_output=True, text=True, timeout=30,
                               check=False).stdout.split()
        version = tuple(int(part) for part in re.findall(r"[0-9]+", words[1])[:3])
        if version < (7, 83, 0):
            self.skipTest(f"curl {words[1]} is older than the forms need")
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn("An empty key file, or a folder in its place, is no such case: curl 8.7.1 "
                      "then sends the request without the key and the token", commands)
        server = HTTPServer(("127.0.0.1", 0), _Recorder)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as home:
                cases = {"missing": Path(home, "missing.curl"), "empty": Path(home, "empty.curl"),
                         "folder": Path(home, "folder.curl")}
                cases["empty"].write_text("", encoding="utf-8")
                cases["folder"].mkdir()
                if os.geteuid() != 0:  # root reads any file
                    cases["unreadable"] = Path(home, "unreadable.curl")
                    cases["unreadable"].write_text(_header(KEY, TOKEN), encoding="utf-8")
                    cases["unreadable"].chmod(0)
                port = server.server_address[1]
                for case, config in cases.items():
                    _Recorder.headers_seen = []
                    result = subprocess.run(
                        [curl, "-q", "-sS", "--max-time", "10", "-K", str(config),
                         f"http://127.0.0.1:{port}/1/{ROUTES['ME']}"],
                        capture_output=True, text=True,
                        env={"HOME": home, "PATH": "/usr/bin:/bin"}, timeout=30, check=False,
                    )
                    if case in ("missing", "unreadable"):
                        self.assertEqual(result.returncode, 26, (case, result.stderr))
                        self.assertEqual(_Recorder.headers_seen, [], case)
                    else:
                        self.assertEqual(set(_Recorder.headers_seen) - {""}, set(), case)
                        if version == (8, 7, 1):
                            self.assertEqual((result.returncode, _Recorder.headers_seen),
                                             (0, [""]), (case, result.stderr))
        finally:
            server.shutdown()
            server.server_close()

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:4], ["env", "|", "grep", "-oiE"])
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        self.assertEqual(
            words[4][2:-2].split("|"),
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_lines(self) -> None:
        # zsh reads an unquoted word that starts with `=` as a command lookup, and `?` as a file
        # pattern.
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:-1])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(words[16:], [API + ROUTES["ME"]])
        self.assertTrue(CHECK_LINE.endswith(f" '{API}{ROUTES['ME']}'"))
        config = "/Users/alice" + words[15].removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])), "ME")
        self.assertEqual(shlex.split(REMOVE_LINE), ["rm", "-f", CONFIG_FILE])
        self.assertEqual(shlex.split(CURL_CHECK_LINE), ["ls", "-lL", "$(command -v curl)"])
        self.assertEqual(shlex.split(FOLDER_CHECK_LINE),
                         ["ls", "-ld", "~/.config", CONFIG_HOME, CONFIG_FILE])


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Create an API key", "3. Create a token",
             "4. Check the environment", "5. Save the key and the token in a curl configuration "
             "file", "6. Check it", "7. Tell the Agent the paths", "8. First live use"],
        )
        for heading in ("Replacing the token", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))

    def test_both_state_the_same_setup_facts(self) -> None:
        # Short facts, not sentences, so that either page's wording can change.
        for path in (README_MD, SETUP_MD):
            text = normalized(prose(read_text(path)))
            for fact in (
                "7.83.0", "without the key and the token", "7.81.0", "8.4.0",
                "Windows PowerShell", "`ls -lL`", "`root`", "`-rwxr-xr-x`",
                "`https://trello.com/apps/admin`", "Joint Development Agreement",
                "Atlassian's Developer Terms", "Generate a new API Key", "never paste",
                "into a conversation",
                "`scope=read`", "`scope=read,write`", "Never `account`", "`1hour`", "`1day`",
                "`30days`", "`never`", "whole account", "32 hexadecimal", "not verified",
                "`umask 077`", "`read -rs`", "`>|`", "`noclobber`", "`unset`",
                "`(` and `)` make the shell read every line before it runs any", "subshell",
                "Control-C", "`set +x +a`",
                "one at a time", "bash 3.2", "spelled out one by one", "accented letters",
                "history reference", "`drwx------`", "`-rw-------`", "without `~`",
                "`invalid token`", "Revoke", "Applications",
            ):
                self.assertIn(fact, text, (path.name, fact))

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        text = prose(read_text(SETUP_MD))
        self.assertNotRegex(re.sub(r"`[^`]*`", "", text), r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", text)
        self.assertRegex(prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_checks_small_steps(self) -> None:
        steps = section(read_text(SETUP_MD), "## 8. First live use")
        items = [normalized(item) for item in re.split(r"\n[0-9]\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 3)
        phrases = ("open boards", "the lists of one board and the cards of one list",
                   "one new card, one comment on it, one change of its name or due date, and "
                   "archiving it, each approved on its own")
        for item, phrase in zip(items, phrases, strict=True):
            self.assertIn(phrase, item)
        self.assertIn("with a read and write token, on a test board of", items[2])
        readme = normalized(section(read_text(README_MD), "### 8. First live use"))
        for phrase in (*phrases, "on a test board of your own without other members"):
            self.assertIn(phrase, readme)

    def test_setup_message_names_only_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        self.assertTrue(fields["config"].endswith("/.config/brane-trello/trello.curl"))
        request = (fields["curl"], *PREFIX[1:-1], fields["config"], API + ROUTES["ME"])
        self.assertEqual(classify(request), "ME")
        for word in ("key", "token", "OAuth"):
            self.assertNotIn(word, message)


if __name__ == "__main__":
    unittest.main()
