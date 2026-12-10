"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import contextlib
import json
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
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from tests.policy import classify
from tests.support import (
    COMMANDS_MD,
    CONFIG_FILE,
    CONFIG_HOME,
    CONFIG_INDEX,
    CURL_CHECK_LINE,
    DOCUMENTS,
    ENV_LINE,
    FOLDER_CHECK_LINE,
    HEADER_FORMAT,
    INSTALL_LINES,
    KEY_CHECK_URL,
    KEY_LINES,
    KEY_PROMPT,
    LOCAL_CHECK_LINE,
    LOCAL_PREFIX,
    README_MD,
    REMOVE_LINE,
    ROUTES,
    SETUP_MD,
    SKILL_MD,
    URLS,
    USER_TERMINAL_LINES,
    WEB_CHECK_LINE,
    WEB_PREFIX,
    fenced_blocks,
    normalized,
    prose,
    read_text,
    request,
    section,
    sh_lines,
    url,
)

# Fake keys only, in the shape that Zotero's server makes, 24 ASCII letters and digits, built
# from pieces so that no file holds a key-shaped run.
KEY = "TestKey0" + "AbCdEfGh" + "12345678"
OTHER_KEY = "ZYXWVUTS" + "rqponmlk" + "98765432"
DIGITS = "0123456789" * 2 + "0123"
# Each value typed at `read -rs`, and the key it saves: `read` drops spaces around the line.
SAVED = {KEY: KEY, OTHER_KEY: OTHER_KEY, DIGITS: DIGITS, "  " + KEY + "  ": KEY}
# Values that would break the file's quoted line, or are not 24 characters long. The letters
# outside A to Z are ones that a range such as A-Z matches in macOS's bash 3.2 under a UTF-8
# locale: an accented letter, a sharp s and full-width letters. Each of those values is 24
# characters long, so only the spelled-out class of the `case` line refuses it there.
REFUSED = (
    "", KEY[:23], KEY + "x", KEY[:12] + " " + KEY[12:23], KEY[:23] + '"', KEY[:23] + "\\",
    KEY[:23] + "'", KEY[:23] + "$", KEY[:19] + "$(id)", "`id`" + KEY[:20], KEY[:23] + "-",
    KEY[:23] + ",", KEY[:23] + "\t",
    KEY[:23] + "\u00e9", "\u00c9" + KEY[:23], KEY[:10] + "\u00df" + KEY[10:23],
    KEY[:8] + "\uff41" + KEY[8:23], KEY[:23] + "\uff21",
)
NOTHING_SAVED = "Zotero key file: none; nothing was saved\n"
SAVED_REPORT = "Zotero key file: zotero.curl\n"
# What the key line prints for one line typed at it: its prompt, and the line break after the
# hidden input.
ASKED = KEY_PROMPT + "\n"


def _header(key: str) -> str:
    """The file's one line, which curl reads as the header to send."""
    return HEADER_FORMAT % key + "\n"


def _setup_message(path: Path) -> list[str]:
    return [
        block for block in fenced_blocks(read_text(path), "text")
        if block.startswith("Zotero setup")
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


def _run(command: list[str], script: str, home: str, key: str, locale: str = "C"):
    return subprocess.run(
        [*command, script], input=f"{key}\n", capture_output=True, text=True, encoding="utf-8",
        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale, "LC_ALL": locale}, cwd=home,
        timeout=30, check=False,
    )


def _curl() -> tuple[str, tuple[int, ...]]:
    """The system curl and its version, or skip the test."""
    curl = shutil.which("curl", path="/usr/bin:/bin")
    if curl is None:
        raise unittest.SkipTest("curl is not installed here")
    words = subprocess.run([curl, "--version"], capture_output=True, text=True, timeout=30,
                           check=False).stdout.split()
    version = tuple(int(part) for part in re.findall(r"[0-9]+", words[1])[:3])
    if version < (7, 83, 0):
        raise unittest.SkipTest(f"curl {words[1]} is older than the forms need")
    return curl, version


_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# The line the key lines print last, as the terminal shows it; not the block's own echo, which
# holds `%s` in its place.
_REPORTED = re.compile(rb"Zotero key file: (?!%s)[^\r\n]*\r\n")
CONTROL_C = b"\x03"
# Typed after the block: what the shell still holds. Its output, unlike its echo, has no %s.
CHECK = 'printf \'CHECK:[%s][%s][%s]\\n\' "${ZOTERO_KEY-unset}" "${ZOTERO_FILE-unset}" "$(umask -S)"'
_CHECKED = re.compile(rb"CHECK:\[(?!%s)[^\r\n]*\r\n")
CLEAN = "CHECK:[unset][unset][u=rwx,g=rx,o=rx]"


def _paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                    value: str, interrupt: bool = False) -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; once the block asks (its prompt ends the screen
    and `read -s` waits, with ICANON on and ECHO off), paste the key and press Return, or
    Control-C if `interrupt`; then type CHECK, and exit. Like a terminal, the pty brackets a
    paste only while the shell has that mode on, Return sends CR, and input goes out a little
    at a time while the screen is read. Each step waits until the screen is still and the tty or
    the screen shows the state it needs; the deadline only ends a test that would otherwise
    hang. Returns the steps that never came, the screen and the shell's wait status. Copied
    from skill.activecampaign's tests/test_setup.py."""
    import pty
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # The child becomes the shell.
        try:
            signal.signal(signal.SIGINT, signal.SIG_DFL)  # as a terminal starts its shell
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
        """Type or paste `data` a little at a time, reading the screen meanwhile: one blocking
        write over the pty's input queue (about 1 KiB) deadlocks with zsh between pasted lines."""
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
                and send("Return after the block", b"\r") and settle("key prompt", asked)
                and paste("paste the key", value)):
            return
        if interrupt:
            if not send("Control-C", CONTROL_C):
                return
        elif not (send("Return after the key", b"\r")
                  and settle("report", lambda: _REPORTED.search(screen) is not None)):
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
    """macOS's bash 3.2 (elsewhere bash on PATH) and zsh with and without bracketed paste, each
    from umask 022, so that CHECK shows whether the block's umask 077 stayed behind."""
    history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY; umask 022"
    shells = _shells()
    case.assertIn("bash", shells)
    # On macOS, the system's bash 3.2, which has no bracketed paste, not a newer one on PATH.
    bash = "/bin/bash" if sys.platform == "darwin" else shells["bash"][0]
    variants = {"bash": (bash, ["--noprofile", "--norc", "-i"], "umask 022")}
    if "zsh" in shells:
        variants["zsh, bracketed paste"] = (shells["zsh"][0], ["-f", "-i"], history_on)
        variants["zsh, no bracketed paste"] = (
            shells["zsh"][0], ["-f", "-i"], history_on + "; unset zle_bracketed_paste"
        )
    return variants


# What the test server answers for each path; every other path gets Zotero's 404 text.
_FORBIDDEN_BODY = b"Local API is not enabled\n"
_LARGE = 700_001


class _Recorder(BaseHTTPRequestHandler):
    """A stand-in for whatever answers on the loopback address: it records each request."""

    seen: list[tuple[str, list[tuple[str, str]]]] = []

    def do_GET(self) -> None:  # noqa: N802
        type(self).seen.append((self.path, list(self.headers.items())))
        path = self.path.split("?")[0]
        if path.endswith("/forbidden"):
            self._answer(403, _FORBIDDEN_BODY, length=True)
        elif path.endswith("/large-stated"):
            self._answer(200, b"x" * _LARGE, length=True)
        elif path.endswith("/large-unstated"):
            self._answer(200, b"x" * _LARGE, length=False)
        elif path.endswith("/moved"):
            self.send_response(302)
            self.send_header("Location", "/api/users/0/elsewhere")
            self.send_header("Content-Length", "0")
            self.end_headers()
        else:
            self._answer(200, b"[]", length=True)

    def _answer(self, status: int, body: bytes, *, length: bool) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "text/plain")
        if length:
            self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        # curl hangs up on a reply over its --max-filesize.
        with contextlib.suppress(ConnectionError):
            self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


@contextlib.contextmanager
def _server() -> Iterator[int]:
    """A recording test server on the loopback address; yields its port."""
    _Recorder.seen = []
    server = HTTPServer(("127.0.0.1", 0), _Recorder)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()


def _local_prefix_to(curl: str, port: int, path: str, home: str) -> subprocess.CompletedProcess:
    """The LOCAL prefix exactly, aimed at the test server's port instead of 23119."""
    target = f"http://127.0.0.1:{port}/api/{path}"
    return subprocess.run(
        [curl, *LOCAL_PREFIX[1:], target], capture_output=True,
        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"}, cwd=home,
        timeout=60, check=False,
    )


class UserTerminalTests(unittest.TestCase):
    def test_a_pasted_key_block_keeps_the_key_off_the_screen_and_out_of_history(self) -> None:
        # The setup says: paste the block and press Return, then paste the key when the block
        # asks for it. A pasted block behaves differently per shell: macOS's bash 3.2 (and zsh
        # without bracketed paste) runs a block that ends in a line break at once, so that Return
        # reaches the read, while zsh with bracketed paste (the macOS default) waits for it. The
        # parentheses and the loop that asks again after an empty line keep the key out of the
        # prompt in every case, with or without the block's last line break, and the subshell
        # leaves neither the key nor its umask in the shell. Fake key only, and no curl.
        for name, (shell, options, prelude) in _pty_variants(self).items():
            for ending in ("\n", ""):
                label = (name, repr(ending))
                with tempfile.TemporaryDirectory() as home:
                    history = Path(home, "history")
                    environment = {
                        "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                        "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                    }
                    missed, screen, status = _paste_on_a_pty(
                        [shell, *options], environment, prelude, "\n".join(KEY_LINES) + ending,
                        KEY,
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertNotIn(KEY, screen, label)
                    self.assertIn(SAVED_REPORT.replace("\n", "\r\n"), screen, label)
                    self.assertIn(CLEAN, screen, label)
                    # The variant ran as named: zsh pasted in bracketed-paste mode, zsh without
                    # it never turned it on again after the prelude, and macOS's bash 3.2 never
                    # had it. A newer bash, as on Linux, turns it on by itself.
                    mode_on = _PASTE_MODE_ON.decode()
                    if name == "zsh, bracketed paste":
                        self.assertIn(mode_on, screen, label)
                    elif name == "zsh, no bracketed paste":
                        # The mode goes off when zsh accepts the prelude, and stays off.
                        prelude_run = screen.index(_PASTE_MODE_OFF.decode())
                        self.assertNotIn(mode_on, screen[prelude_run:], label)
                    elif sys.platform == "darwin":
                        self.assertNotIn(mode_on, screen, label)
                    bracketed = name != "zsh, no bracketed paste" and mode_on in screen
                    # A block that ran at once asked twice: the Return after it was an empty line.
                    # Each time, the hidden line leaves the prompt followed only by a line break;
                    # in the block's own echo a quote follows it.
                    self.assertEqual(screen.count(KEY_PROMPT + "\r\n"),
                                     2 if ending and not bracketed else 1, label)
                    recorded = history.read_text(encoding="utf-8", errors="replace")
                    self.assertIn("read -rs ZOTERO_KEY", recorded, label)
                    self.assertNotIn(KEY, recorded, label)
                    key_file = Path(home, ".config", "brane-zotero", "zotero.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"), _header(KEY), label)
                    self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)

    def test_control_c_after_pasting_the_key_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted key and the subshell ends;
        # with braces, zsh would skip the rest and leave the umask changed. Fake key, no curl.
        for name, (shell, options, prelude) in _pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                history = Path(home, "history")
                environment = {
                    "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                }
                missed, screen, status = _paste_on_a_pty(
                    [shell, *options], environment, prelude, "\n".join(KEY_LINES) + "\n", KEY,
                    interrupt=True,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertIn(CLEAN, screen, name)
                self.assertNotIn(KEY, screen, name)
                self.assertNotIn(KEY, history.read_text(encoding="utf-8", errors="replace"), name)
                self.assertEqual(list(Path(home, ".config", "brane-zotero").iterdir()), [], name)

    def test_setup_says_to_press_return_and_to_paste_the_key_only_when_asked(self) -> None:
        # Pasting the key at the shell's prompt, before the block asks for it, would show it and
        # keep it in the history; so both pages say to press Return after the block and to wait.
        for path in (SETUP_MD, README_MD):
            text = read_text(path)
            start = text.index(KEY_LINES[-2])
            after = normalized(text[start:text.index("\n\n", text.index("```", start) + 4)])
            self.assertRegex(after, r"[Pp]astes? the whole block and press(es)? Return\.",
                             path.name)
            self.assertIn("When it asks for the key", after, path.name)
            self.assertRegex(after, r"[Nn]ever pastes? the key before the block asks for it",
                             path.name)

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
                    r"|\bsudo\b|\bcat\b|history|\bset -x\b|[?&]key=",
                    (path.name, line),
                )

    def test_the_key_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        # The shell reads the whole block, up to `)`, before it runs any line of it, and runs it
        # in a subshell whose first line turns off tracing and exporting and drops the names.
        self.assertEqual(len(KEY_LINES), 11)
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset ZOTERO_KEY ZOTERO_FILE")
        self.assertEqual(
            KEY_LINES[2:5],
            (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}", "umask 077"),
        )
        # The key is asked for with a visible prompt, read without echo, and asked for again
        # after an empty line, so the Return after the paste never counts as the key; end of
        # input stops the loop.
        lexer = shlex.shlex(KEY_LINES[5], posix=True, punctuation_chars=True)
        lexer.whitespace_split = True
        self.assertEqual(
            list(lexer),
            ["ZOTERO_KEY=", ";", "while", "[", "-z", "$ZOTERO_KEY", "]", ";", "do", "printf",
             "Zotero API key (hidden), then Return: ", ";", "read", "-rs", "ZOTERO_KEY", "||",
             "break", ";", "printf", "\\n", ";", "done"],
        )
        self.assertEqual(KEY_PROMPT, "Zotero API key (hidden), then Return: ")
        # Nothing is written unless the key is ASCII letters and digits only, exactly 24 of them.
        # The characters are listed one by one: in a UTF-8 locale, macOS's bash 3.2 lets a range
        # such as A-Z match accented and full-width letters.
        self.assertEqual(
            shlex.split(KEY_LINES[6]),
            ["case", "$ZOTERO_KEY", "in",
             "*[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz]*)",
             "ZOTERO_FILE=", ";;", "*)", "ZOTERO_FILE=zotero.curl", ";;", "esac"],
        )
        self.assertEqual(KEY_LINES[7], "[ ${#ZOTERO_KEY} -eq 24 ] || ZOTERO_FILE=")
        # printf is a shell builtin in zsh and bash, so the key reaches no program's argv, and
        # the file holds exactly the one header line that curl reads with -K. `rm -f` first
        # removes an old file or a link in its place, `>|` writes even under noclobber, and any
        # failure clears the name that the last line reports.
        target = f"{CONFIG_HOME}/$ZOTERO_FILE"
        self.assertEqual(
            shlex.split(KEY_LINES[8]),
            ["[", "-n", "$ZOTERO_FILE", "]", "&&", "rm", "-f", target, "&&", "printf",
             'header = "Zotero-API-Key: %s"\\n', "$ZOTERO_KEY", ">|", target, "&&", "chmod",
             "600", target, "||", "ZOTERO_FILE="],
        )
        self.assertEqual(shlex.split(KEY_LINES[9]),
                         ["printf", "Zotero key file: %s\\n", "${ZOTERO_FILE:-none; nothing was saved}"])
        # No `unset` at the end: the key ends with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "ZOTERO_" in line],
                         [line for line in KEY_LINES if "ZOTERO_" in line] * 2)

    def test_key_lines_neither_trace_nor_export_the_key(self) -> None:
        # A shell that traces (`set -x`), exports everything (`set -a`) or already exports the
        # names: the first line keeps the key out of the trace and out of the environment of
        # `mkdir`, `rm` and `chmod`, whose stand-ins log it. Fake key only.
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
                           "export ZOTERO_KEY=old ZOTERO_FILE=old\n"
                           "set -x -a\n")
                result = _run(command, prelude + "\n".join(KEY_LINES), home, KEY)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertTrue(result.stdout.endswith(SAVED_REPORT), shell)
                self.assertNotIn(KEY, result.stdout + result.stderr, shell)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, shell)  # mkdir, chmod, rm, chmod
                self.assertNotRegex(environments, r"(?m)^ZOTERO_(KEY|FILE)=", shell)
                key_file = Path(home, ".config", "brane-zotero", "zotero.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(KEY), shell)

    def test_key_lines_save_only_well_formed_keys_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake keys in a temporary home, without the user's startup
        # files, in the C locale and in a UTF-8 one; nothing here runs curl or contacts Zotero.
        script = "\n".join(KEY_LINES)
        shells = _shells()
        self.assertIn("bash", shells)
        locales = _locales()
        if sys.platform == "darwin":
            self.assertEqual(len(locales), 2, locales)
            self.assertIn("zsh", shells)
        cases = [*SAVED.items(), *((value, None) for value in REFUSED)]
        for shell, command in shells.items():
            for locale in locales:
                for value, saved in cases:
                    self._check_key_lines(command, script, (shell, locale, value), saved)

    def _check_key_lines(self, command: list[str], script: str, label: tuple[str, ...],
                         saved: str | None) -> None:
        _, locale, value = label
        with tempfile.TemporaryDirectory() as home:
            result = _run(command, script, home, value, locale)
            self.assertEqual(result.returncode, 0, (label, result.stderr))
            self.assertEqual(result.stderr, "", label)
            folder = Path(home, ".config", "brane-zotero")
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, label)
            written = sorted(entry.name for entry in folder.iterdir())
            if value.strip():
                self.assertNotIn(value.strip(), result.stdout, label)
            # An empty line is asked for again, and the end of the input then stops the loop.
            asked = ASKED if value.strip(" \t") else ASKED + KEY_PROMPT
            if saved is None:
                self.assertEqual(written, [], label)
                self.assertEqual(result.stdout, asked + NOTHING_SAVED, label)
                return
            self.assertEqual(written, ["zotero.curl"], label)
            self.assertEqual(result.stdout, asked + SAVED_REPORT, label)
            key_file = folder / "zotero.curl"
            self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
            self.assertEqual(key_file.read_text(encoding="utf-8"), _header(saved), label)

    def test_empty_lines_are_asked_again_and_the_end_of_input_saves_nothing(self) -> None:
        # The Return that a user presses after a block that ran at once is an empty line: the
        # block asks again instead of taking it as the key. Fake keys only.
        script = "\n".join(KEY_LINES)
        for shell, command in _shells().items():
            for typed, stdout, saved in (
                ("\n\n" + KEY + "\n", ASKED * 3 + SAVED_REPORT, True),
                (" \n\t\n" + KEY + "\n", ASKED * 3 + SAVED_REPORT, True),
                ("", KEY_PROMPT + NOTHING_SAVED, False),
                ("\n", ASKED + KEY_PROMPT + NOTHING_SAVED, False),
            ):
                label = (shell, typed)
                with tempfile.TemporaryDirectory() as home:
                    result = subprocess.run(
                        [*command, script], input=typed, capture_output=True, text=True,
                        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
                        cwd=home, timeout=30, check=False,
                    )
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertEqual(result.stdout, stdout, label)
                    key_file = Path(home, ".config", "brane-zotero", "zotero.curl")
                    self.assertEqual(key_file.exists(), saved, label)
                    if saved:
                        self.assertEqual(key_file.read_text(encoding="utf-8"), _header(KEY),
                                         label)

    def test_key_lines_replace_a_file_under_noclobber_and_report_a_failed_write(self) -> None:
        # Some users set noclobber in their shell, an old key file may be read-only or a link to a
        # file elsewhere, and a write can fail. None of them may leave an old key in place, write
        # through a link, or end in a report of a file that was not written. Fake keys only.
        for shell, command in _shells().items():
            for option in ("set -o noclobber\n", ""):
                for existing in ("file", "read-only file", "link", "folder"):
                    self._check_replacement(command, option, existing, (shell, option, existing))

    def _check_replacement(self, command: list[str], option: str, existing: str,
                           label: tuple[str, ...]) -> None:
        with tempfile.TemporaryDirectory() as home:
            folder = Path(home, ".config", "brane-zotero")
            folder.mkdir(parents=True, mode=0o700)
            target = folder / "zotero.curl"
            elsewhere = Path(home, "elsewhere.curl")
            if existing == "folder":
                target.mkdir()
            elif existing == "link":
                elsewhere.write_text(_header(OTHER_KEY), encoding="utf-8")
                elsewhere.chmod(0o644)
                target.symlink_to(elsewhere)
            else:
                target.write_text(_header(OTHER_KEY), encoding="utf-8")
                target.chmod(0o400 if existing == "read-only file" else 0o644)
            result = _run(command, option + "\n".join(KEY_LINES), home, KEY)
            self.assertEqual(result.returncode, 0, (label, result.stderr))
            self.assertNotIn(KEY, result.stdout + result.stderr, label)
            if existing == "folder":
                self.assertNotEqual(result.stderr, "", label)
                self.assertEqual(result.stdout, ASKED + NOTHING_SAVED, label)
                self.assertTrue(target.is_dir(), label)
                return
            self.assertEqual(result.stderr, "", label)
            self.assertEqual(result.stdout, ASKED + SAVED_REPORT, label)
            self.assertFalse(target.is_symlink(), label)
            self.assertEqual(target.read_text(encoding="utf-8"), _header(KEY), label)
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
            if existing == "link":
                self.assertEqual(elsewhere.read_text(encoding="utf-8"), _header(OTHER_KEY), label)

    def test_curl_sends_the_documented_header_from_the_file(self) -> None:
        # The file the lines write is a curl configuration file that makes curl send Zotero's
        # documented Zotero-API-Key header. A test server on the loopback address records it;
        # nothing contacts Zotero, and the key is fake.
        curl, _ = _curl()
        with tempfile.TemporaryDirectory() as home, _server() as port:
            self.assertEqual(_run(_shells()["bash"], "\n".join(KEY_LINES), home, KEY).returncode,
                             0)
            config = Path(home, ".config", "brane-zotero", "zotero.curl")
            target = f"http://127.0.0.1:{port}/{ROUTES['ITEM']}"
            result = subprocess.run(
                [curl, "-q", "-sS", "--max-time", "10", "-K", str(config), target],
                capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"},
                timeout=30, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
        ((_, headers),) = _Recorder.seen
        self.assertEqual([value for name, value in headers if name == "Zotero-API-Key"], [KEY])

    def test_the_local_prefix_sends_no_key_and_ignores_curlrc(self) -> None:
        # commands.md: on the local route curl sends only its default headers, no key, cookie or
        # file, and `-q` keeps the user's ~/.curlrc out. The test home holds a .curlrc that
        # would add a header and a key file; a test server on the loopback address records what
        # arrives. Nothing contacts Zotero.
        curl, _ = _curl()
        with tempfile.TemporaryDirectory() as home, _server() as port:
            Path(home, "key.curl").write_text(_header(KEY), encoding="utf-8")
            Path(home, ".curlrc").write_text(
                'header = "X-From-Curlrc: 1"\nconfig = "' + home + '/key.curl"\n',
                encoding="utf-8",
            )
            result = _local_prefix_to(curl, port, "users/0/groups?v=3&format=json&limit=100",
                                      home)
            self.assertEqual((result.returncode, result.stdout), (0, b"[]"), result.stderr)
        ((path, headers),) = _Recorder.seen
        self.assertEqual(path, "/api/users/0/groups?v=3&format=json&limit=100")
        self.assertEqual([name for name, _ in headers], ["Host", "User-Agent", "Accept"])
        self.assertEqual(dict(headers)["Host"], f"127.0.0.1:{port}")
        self.assertTrue(dict(headers)["User-Agent"].startswith("curl/"), headers)
        self.assertEqual(dict(headers)["Accept"], "*/*")
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn("curl's default headers `Host: 127.0.0.1:23119`, `User-Agent: curl/` and "
                      "its version, and `Accept: */*`: no key, cookie or file", commands)

    def test_the_local_prefix_reports_refusals_and_stops_large_replies(self) -> None:
        # SKILL.md, Reading results and When a command fails: a refusal gives exit code 22 with
        # the error body on stdout, a reply over 700,000 bytes gives exit code 63, and no
        # redirect is followed. A test server on the loopback address answers; nothing contacts
        # Zotero.
        curl, version = _curl()
        with tempfile.TemporaryDirectory() as home, _server() as port:
            refused = _local_prefix_to(curl, port, "users/0/forbidden?v=3", home)
            self.assertEqual((refused.returncode, refused.stdout), (22, _FORBIDDEN_BODY))
            self.assertIn(b"(22)", refused.stderr)
            self.assertIn(b"403", refused.stderr)
            if version == (8, 7, 1):
                self.assertEqual(refused.stderr,
                                 b"curl: (22) The requested URL returned error: 403\n")
            stated = _local_prefix_to(curl, port, "users/0/large-stated?v=3", home)
            self.assertEqual((stated.returncode, stated.stdout), (63, b""), stated.stderr)
            if version >= (8, 4, 0):
                unstated = _local_prefix_to(curl, port, "users/0/large-unstated?v=3", home)
                self.assertEqual(unstated.returncode, 63, unstated.stderr)
                self.assertLessEqual(len(unstated.stdout), 700_000)
            _Recorder.seen = []
            moved = _local_prefix_to(curl, port, "users/0/moved?v=3", home)
            self.assertEqual((moved.returncode, moved.stdout), (0, b""), moved.stderr)
            self.assertEqual([path for path, _ in _Recorder.seen], ["/api/users/0/moved?v=3"])
        skill = normalized(read_text(SKILL_MD))
        self.assertIn("`curl: (22) The requested URL returned error: 403`", skill)

    def test_curl_without_a_usable_key_file(self) -> None:
        # commands.md, exit code 26: curl 7.83.0 or newer stops before it sends anything when
        # CONFIG is missing or unreadable, but an empty file or a folder in its place does not
        # stop curl 8.7.1, which then sends the request without the key. A test server on the
        # loopback address records what arrives; nothing contacts Zotero.
        curl, version = _curl()
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn("An empty key file, or a folder in its place, is no such case: curl 8.7.1 "
                      "then sends the request without the key (tested against a local test "
                      "server)", commands)
        with tempfile.TemporaryDirectory() as home, _server() as port:
            cases = {"missing": Path(home, "missing.curl"), "empty": Path(home, "empty.curl"),
                     "folder": Path(home, "folder.curl")}
            cases["empty"].write_text("", encoding="utf-8")
            cases["folder"].mkdir()
            if os.geteuid() != 0:  # root reads any file
                cases["unreadable"] = Path(home, "unreadable.curl")
                cases["unreadable"].write_text(_header(KEY), encoding="utf-8")
                cases["unreadable"].chmod(0)
            for case, config in cases.items():
                _Recorder.seen = []
                result = subprocess.run(
                    [curl, "-q", "-sS", "--max-time", "10", "-K", str(config),
                     f"http://127.0.0.1:{port}/{ROUTES['ITEM']}"],
                    capture_output=True, text=True,
                    env={"HOME": home, "PATH": "/usr/bin:/bin"}, timeout=30, check=False,
                )
                sent = [[value for name, value in headers if name == "Zotero-API-Key"]
                        for _, headers in _Recorder.seen]
                if case in ("missing", "unreadable"):
                    self.assertEqual(result.returncode, 26, (case, result.stderr))
                    self.assertEqual(sent, [], case)
                else:
                    self.assertTrue(all(found == [] for found in sent), case)
                    if version == (8, 7, 1):
                        self.assertEqual((result.returncode, sent), (0, [[]]),
                                         (case, result.stderr))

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
        self.assertIn(" --proto '=http' --proto-redir '=http' ", LOCAL_CHECK_LINE)
        self.assertTrue(LOCAL_CHECK_LINE.endswith(f" '{URLS['LOCAL']['GROUPS']}'"))
        words = shlex.split(LOCAL_CHECK_LINE)
        self.assertEqual(words, ["curl", *LOCAL_PREFIX[1:], URLS["LOCAL"]["GROUPS"]])
        self.assertEqual(classify(("/usr/bin/curl", *words[1:])), ("LOCAL", "GROUPS"))
        self.assertIn(" --proto '=https' --proto-redir '=https' ", WEB_CHECK_LINE)
        self.assertTrue(WEB_CHECK_LINE.endswith(f" '{KEY_CHECK_URL}' | sed '/\"key\"/d'"))
        words = shlex.split(WEB_CHECK_LINE)
        self.assertEqual(
            words,
            ["curl", *WEB_PREFIX[1:CONFIG_INDEX], CONFIG_FILE, KEY_CHECK_URL, "|", "sed",
             '/"key"/d'],
        )
        self.assertEqual(KEY_CHECK_URL, "https://api.zotero.org/keys/current?v=3")
        # The key check is the user's own: no form of the skill reads /keys/.
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        with self.assertRaises(AssertionError):
            classify(("/usr/bin/curl", *WEB_PREFIX[1:CONFIG_INDEX], config, KEY_CHECK_URL))
        self.assertEqual(shlex.split(REMOVE_LINE), ["rm", "-f", CONFIG_FILE])
        self.assertEqual(shlex.split(CURL_CHECK_LINE), ["ls", "-lL", "$(command -v curl)"])
        self.assertEqual(shlex.split(FOLDER_CHECK_LINE),
                         ["ls", "-ld", "~/.config", CONFIG_HOME, CONFIG_FILE])

    def test_the_key_check_drops_the_key_line(self) -> None:
        # Zotero's server indents its JSON (formatJSON with JSON_PRETTY_PRINT), so the key of
        # /keys/current sits on a line of its own. The sed of the check line drops that line and
        # keeps the rest; a reply on one line would show nothing at all. A fake reply only.
        sed = shutil.which("sed", path="/usr/bin:/bin")
        if sed is None:
            self.skipTest("sed is not installed here")
        reply = {"key": KEY, "userID": 1234567, "username": "alice",
                 "access": {"user": {"library": True, "files": True}}}
        script = shlex.split(WEB_CHECK_LINE)[-1]
        pretty = subprocess.run([sed, script], input=json.dumps(reply, indent=4) + "\n",
                                capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(pretty.returncode, 0, pretty.stderr)
        self.assertNotIn(KEY, pretty.stdout)
        for kept in ('"userID": 1234567', '"username": "alice"', '"library": true'):
            self.assertIn(kept, pretty.stdout)
        flat = subprocess.run([sed, script], input=json.dumps(reply) + "\n",
                              capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual((flat.returncode, flat.stdout), (0, ""))


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Turn on Zotero's local API", "3. Create a read-only API key",
             "4. Check the environment", "5. Save the key in a curl configuration file",
             "6. Check it", "7. Tell the Agent the routes and paths", "8. First live use"],
        )
        for heading in ("Replacing the key", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))

    def test_both_state_the_same_setup_facts(self) -> None:
        # Short facts, not sentences, so that either page's wording can change.
        for path in (README_MD, SETUP_MD):
            text = normalized(prose(read_text(path)))
            for fact in (
                "7.76.0", "7.83.0", "without the key", "7.81.0", "8.4.0", "Windows PowerShell",
                "`ls -lL`", "`root`", "`-rwxr-xr-x`",
                '"Allow other applications on this computer to communicate with Zotero"',
                "off by default", "without any password", "other accounts",
                "Zotero's documentation warns that local programs can read the library",
                '"Allow", "Always Allow" and "Deny"', '"Clear Write Authorizations"',
                "`127.0.0.1` only", "forward the port", "port 23119",
                "`extensions.zotero.httpServer.port`", "`Local API is not enabled`",
                "exit code 7, `Failed to connect`", "`https://www.zotero.org/settings/keys`",
                '"Allow library access"', '"Allow notes access" and "Allow write access" off',
                '"Default Group Permissions"', "Read Only", "never Read/Write",
                "into a conversation", "username", "user ID", "`umask 077`", "`read -rs`",
                "`>|`", "`noclobber`", "`unset`", "24 characters", "24 ASCII letters and digits",
                "`(` and `)` make the shell read every line before it runs any", "subshell",
                "Control-C", "`set +x +a`",
                "press", "Return", "`Zotero API key (hidden), then Return:`",
                "run a pasted block at once", "zsh with bracketed paste, wait for Return",
                "asks again after an empty line", "the Return after the paste is never taken as "
                "the key", "show it and keep it in its history", "bash 3.2",
                "spelled out one by one", "accented letters", "history reference",
                "`drwx------`", "`-rw-------`", "without `~`", "`sed '/\"key\"/d'`",
                "on a line of its own", "nothing at all would show", "`userID`", "`username`",
                "`access`", "uses this request: its reply holds the key", "not verified",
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
        phrases = ("the top-level collections of", "a search for an item whose title",
                   "a citation of that item")
        for item, phrase in zip(items, phrases, strict=True):
            self.assertIn(phrase, item)
        readme = normalized(section(read_text(README_MD), "### 8. First live use"))
        for phrase in (*phrases, "one route at a time", "the key out of any report"):
            self.assertIn(phrase, readme)
        self.assertIn("one route at a time", normalized(steps))

    def test_setup_message_names_the_routes_the_paths_and_the_user_id(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["routes", "curl", "user ID", "config"])
        self.assertEqual(fields["routes"], "local, web")
        self.assertTrue(fields["config"].endswith("/.config/brane-zotero/zotero.curl"))
        local = request("LOCAL", "GROUPS", curl=fields["curl"])
        web = request("WEB", "GROUPS", curl=fields["curl"], config=fields["config"],
                      USER_ID=fields["user ID"])
        self.assertEqual(classify(local), ("LOCAL", "GROUPS"))
        self.assertEqual(classify(web), ("WEB", "GROUPS"))
        self.assertEqual(web[-1], url("WEB", "GROUPS", USER_ID="1234567"))
        self.assertNotIn("key", message.lower())
        for path in (README_MD, SETUP_MD):
            text = normalized(read_text(path))
            for fact in ("`routes` is `local`, `web` or `local, web`",
                         "only the `routes` and `curl` lines"):
                self.assertIn(fact, text, (path.name, fact))


if __name__ == "__main__":
    unittest.main()
