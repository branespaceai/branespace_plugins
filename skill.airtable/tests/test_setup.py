"""The user's terminal lines, the token files and the setup steps in setup.md and README.md.

The token lines run in bash and zsh with a stand-in for Ortie, in a temporary home, and the
README's read block is pasted into interactive bash and zsh on a pseudo-terminal; curl runs
against a test server on this computer's loopback address. Nothing contacts Airtable.
"""

from __future__ import annotations

import contextlib
import os
import re
import select
import shutil
import signal
import stat
import subprocess
import tempfile
import threading
import time
import tomllib
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from tests.policy import classify
from tests.support import (
    API,
    AUTHORIZE,
    CHECK_LINE,
    CURL_CHECK_LINE,
    ENV_LINE,
    FOLDER_CHECK_LINE,
    HEADER_FORMAT,
    INSTALL_LINES,
    PREFIX,
    READ_SCOPES,
    READ_TOKEN_LINES,
    README_MD,
    REDIRECT,
    REMOVAL_LINES,
    REMOVE_WRITE_LINE,
    REPORT_PREFIX,
    ROUTES,
    SETUP_MD,
    TOKEN_CHARACTERS,
    TOKEN_ENDPOINT,
    USER_TERMINAL_LINES,
    WRITE_SCOPES,
    WRITE_TOKEN_LINES,
    fenced_blocks,
    normalized,
    read_text,
    section,
    sh_lines,
)

# Fake tokens, built from parts so that no file holds a whole token-shaped value.
TOKEN = "oaa" + "Tst0" * 4 + "." + "v1" + "." + "payload-_~+/=" * 3 + "." + "0a1b" * 8
SAVED = (TOKEN, "a" * 20, TOKEN_CHARACTERS, "x" * 2000)
REFUSED = (
    "", "a" * 19, TOKEN + " ", " " + TOKEN, TOKEN[:20] + " " + TOKEN[20:], TOKEN + '"',
    TOKEN + "\\", TOKEN + "$(id)", "`id`" + TOKEN, TOKEN + "'", TOKEN + ",", TOKEN + ":",
    TOKEN + ";", TOKEN + "%", TOKEN + "*", TOKEN + "?", TOKEN + "[a]", TOKEN + "\t",
    TOKEN + "\nheader = x", "%s" + TOKEN, TOKEN + "\x01",
    # Letters outside A to Z, which a range such as A-Z matches in macOS's bash 3.2 under a UTF-8
    # locale: accented letters, a sharp s and full-width letters.
    TOKEN + "\u00e9", "\u00c9" + TOKEN, TOKEN[:20] + "\u00df" + TOKEN[20:], TOKEN + "\uff41",
    TOKEN + "\uff21", TOKEN + "\u0430",
)
NOTHING_SAVED = REPORT_PREFIX + "none; nothing was saved"
FAKE_ORTIE = """#!/bin/sh
printf '%s\\n' "$*" >> "$FAKE_LOG"
[ "$1" = -a ] || exit 2
case "$3 $4" in
"token refresh") exit "${FAKE_REFRESH:-0}" ;;
"token show") printf '%s\\n' "$FAKE_TOKEN"; exit "${FAKE_SHOW:-0}" ;;
esac
exit 2
"""
# After the block: the umask, then whether the block's variables are still set.
AFTER = 'umask; printf "%s|%s\\n" "${AIRTABLE_TOKEN-unset}" "${AIRTABLE_FILE-unset}"'
# Stand-ins that record their environment, then run the real program.
SPY = """#!/bin/sh
/usr/bin/env >> "$FAKE_ENV_LOG"
exec /bin/NAME "$@"
"""
# A stand-in for rm that, with FAKE_WAITS naming a file, waits as a slow disk would once that file
# exists, and creates it otherwise: the block's first rm, of the old token file, comes before
# Ortie, and its second, in the line that saves the token, once the block holds the token.
SLOW_RM = """#!/bin/sh
if [ -n "$FAKE_WAITS" ]; then
  if [ -e "$FAKE_WAITS" ]; then echo "fake rm waits"; sleep 30; fi
  : > "$FAKE_WAITS"
fi
exec /bin/rm "$@"
"""
WAITING = b"fake rm waits"
CONTROL_C = b"\x03"
BRACKETED_ON, BRACKETED_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# Asked of the shell after the pasted block: its own block variables and its umask.
ASK = b'echo "[${AIRTABLE_TOKEN-unset}|${AIRTABLE_FILE-unset}|$(umask)]"\r'
ANSWER = re.compile(rb"\[([^\]|\r\n]*)\|([^\]|\r\n]*)\|([0-7]+)\]\r\n")


def _shells() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name, path="/bin:/usr/bin")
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


def _block(lines: tuple[str, ...]) -> str:
    return "\n".join(lines) + "\n"


def _blocks(path: Path) -> list[str]:
    return fenced_blocks(read_text(path), "sh")


class _Home:
    """A temporary home with a stand-in for Ortie on the PATH."""

    def __init__(self) -> None:
        self.root = Path(tempfile.mkdtemp())
        self.home = self.root / "home"
        self.home.mkdir()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        ortie = self.bin / "ortie"
        ortie.write_text(FAKE_ORTIE, encoding="ascii")
        ortie.chmod(0o755)
        self.log = self.root / "ortie.log"
        self.folder = self.home / ".config" / "brane-airtable"

    def close(self) -> None:
        for path in self.root.rglob("*"):
            if path.is_dir() and not path.is_symlink():
                path.chmod(0o700)
        shutil.rmtree(self.root)

    def run(self, shell: list[str], script: str, token: str, locale: str = "C",
            refresh: int = 0, show: int = 0) -> subprocess.CompletedProcess:
        environment = {
            "HOME": str(self.home), "PATH": f"{self.bin}:/usr/bin:/bin", "LANG": locale,
            "LC_ALL": locale, "FAKE_TOKEN": token, "FAKE_LOG": str(self.log),
            "FAKE_REFRESH": str(refresh), "FAKE_SHOW": str(show),
            "FAKE_ENV_LOG": str(self.root / "env.log"),
        }
        return subprocess.run(
            [*shell, script], capture_output=True, text=True, encoding="utf-8", errors="replace",
            env=environment, cwd=self.home, timeout=30, check=False,
        )

    def calls(self) -> list[str]:
        return self.log.read_text(encoding="utf-8").splitlines() if self.log.exists() else []


class TokenLineTests(unittest.TestCase):
    def setUp(self) -> None:
        self.shells = _shells()
        if "bash" not in self.shells:
            self.skipTest("bash is not installed")

    def run_block(self, name: str, token: str, *, lines: tuple[str, ...] = READ_TOKEN_LINES,
                  before: str = "umask 022", locale: str = "C", refresh: int = 0, show: int = 0,
                  prepare=None) -> tuple[_Home, list[str], subprocess.CompletedProcess]:
        home = _Home()
        self.addCleanup(home.close)
        if prepare:
            prepare(home)
        result = home.run(self.shells[name], before + "\n" + _block(lines) + AFTER, token,
                          locale, refresh, show)
        return home, result.stdout.splitlines(), result

    def assert_saved(self, home: _Home, output: list[str], result, token: str, name: str,
                     file: str = "read.curl", shell: str = "bash") -> None:
        label = f"{shell} {token[:30]!r}"
        self.assertEqual(result.stderr, "", label)
        self.assertEqual(output[0], REPORT_PREFIX + file, label)
        path = home.folder / file
        self.assertFalse(path.is_symlink(), label)
        self.assertTrue(path.is_file(), label)
        self.assertEqual(path.read_text(encoding="utf-8"), HEADER_FORMAT % token + "\n", label)
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600, label)
        self.assertEqual(stat.S_IMODE(home.folder.stat().st_mode), 0o700, label)
        self.assertNotIn(token, result.stdout + result.stderr, label)
        self.assertFalse(any(token in call for call in home.calls()), label)
        account = "airtable-write" if file == "write.curl" else "airtable-read"
        self.assertEqual(home.calls(), [f"-a {account} token refresh", f"-a {account} token show"])
        self.assertIn(output[1], ("0022", "022"), label)
        self.assertEqual(output[2], "unset|unset", label)

    def assert_nothing_saved(self, home: _Home, output: list[str], label: str) -> None:
        self.assertEqual(output[0], NOTHING_SAVED, label)
        self.assertIn(output[1], ("0022", "022"), label)
        self.assertEqual(output[2], "unset|unset", label)

    def test_well_formed_tokens_are_saved_in_bash_and_zsh(self) -> None:
        for shell in self.shells:
            for locale in _locales():
                for token in SAVED:
                    home, output, result = self.run_block(shell, token, locale=locale)
                    self.assert_saved(home, output, result, token, shell, shell=shell)

    def test_malformed_tokens_are_refused_in_bash_and_zsh(self) -> None:
        for shell in self.shells:
            for locale in _locales():
                for token in REFUSED:
                    label = f"{shell} {locale} {token!r}"
                    home, output, _ = self.run_block(shell, token, locale=locale)
                    self.assert_nothing_saved(home, output, label)
                    self.assertFalse((home.folder / "read.curl").exists(), label)

    def test_a_failed_run_leaves_no_old_token_file(self) -> None:
        # The block removes the old token file right after `umask 077`, before it asks Ortie, so
        # that "none; nothing was saved" also means that no token file is left.
        for lines, name in ((READ_TOKEN_LINES, "read.curl"), (WRITE_TOKEN_LINES, "write.curl")):
            def old(home: _Home, name: str = name) -> None:
                home.folder.mkdir(parents=True)
                (home.folder / name).write_text(HEADER_FORMAT % "old-fake-token" + "\n",
                                                encoding="ascii")

            for shell in self.shells:
                for refresh, token, case in ((1, TOKEN, "refresh fails"),
                                             (0, TOKEN + " ", "token refused")):
                    label = f"{shell} {name} {case}"
                    home, output, _ = self.run_block(shell, token, lines=lines, refresh=refresh,
                                                     prepare=old)
                    self.assert_nothing_saved(home, output, label)
                    self.assertFalse((home.folder / name).exists(), label)

    def test_set_e_in_the_users_shell_does_not_end_the_block(self) -> None:
        # With a file where the folder should be, mkdir fails; without `+e` at its start, a
        # shell with `set -e` would end the block there, before its report, and then itself.
        def file(home: _Home) -> None:
            home.folder.parent.mkdir(parents=True)
            home.folder.write_text("not a folder\n", encoding="ascii")

        for shell in self.shells:
            home, output, result = self.run_block(shell, TOKEN, before="umask 022; set -e",
                                                  prepare=file)
            self.assert_nothing_saved(home, output, shell)
            self.assertEqual(result.returncode, 0, shell)
            self.assertEqual(home.folder.read_text(encoding="ascii"), "not a folder\n", shell)

    def test_a_failing_ortie_saves_nothing(self) -> None:
        for shell in self.shells:
            home, output, _ = self.run_block(shell, TOKEN, refresh=1)
            self.assert_nothing_saved(home, output, shell)
            self.assertEqual(home.calls(), ["-a airtable-read token refresh"])
            self.assertFalse((home.folder / "read.curl").exists())
            home, output, _ = self.run_block(shell, TOKEN, show=1)
            self.assert_nothing_saved(home, output, shell)
            self.assertFalse((home.folder / "read.curl").exists())

    def test_the_write_block_names_the_write_sign_in(self) -> None:
        for shell in self.shells:
            home, output, result = self.run_block(shell, TOKEN, lines=WRITE_TOKEN_LINES)
            self.assert_saved(home, output, result, TOKEN, shell, "write.curl", shell)
            removed = home.run(self.shells[shell], REMOVE_WRITE_LINE, "")
            self.assertEqual(removed.returncode, 0)
            self.assertFalse((home.folder / "write.curl").exists())

    def test_an_old_file_is_replaced_under_noclobber_and_read_only(self) -> None:
        def old(home: _Home) -> None:
            home.folder.mkdir(parents=True)
            (home.folder / "read.curl").write_text("old\n", encoding="ascii")
            (home.folder / "read.curl").chmod(0o400)

        for shell, noclobber in (("bash", "set -o noclobber"), ("zsh", "setopt noclobber")):
            if shell not in self.shells:
                continue
            home, output, result = self.run_block(shell, TOKEN, before="umask 022; " + noclobber,
                                                  prepare=old)
            self.assert_saved(home, output, result, TOKEN, shell, shell=shell)

    def test_a_link_in_the_files_place_is_replaced_not_followed(self) -> None:
        def link(home: _Home) -> None:
            home.folder.mkdir(parents=True)
            (home.root / "elsewhere").write_text("keep\n", encoding="ascii")
            (home.folder / "read.curl").symlink_to(home.root / "elsewhere")

        for shell in self.shells:
            home, output, result = self.run_block(shell, TOKEN, prepare=link)
            self.assert_saved(home, output, result, TOKEN, shell, shell=shell)
            self.assertEqual((home.root / "elsewhere").read_text(encoding="ascii"), "keep\n")

    def test_a_folder_or_a_file_in_the_way_saves_nothing(self) -> None:
        def folder(home: _Home) -> None:
            (home.folder / "read.curl").mkdir(parents=True)

        def file(home: _Home) -> None:
            home.folder.parent.mkdir(parents=True)
            home.folder.write_text("not a folder\n", encoding="ascii")

        for shell in self.shells:
            for prepare in (folder, file):
                home, output, _ = self.run_block(shell, TOKEN, prepare=prepare)
                self.assert_nothing_saved(home, output, f"{shell} {prepare.__name__}")
                self.assertFalse((home.folder / "read.curl").is_file())

    def test_the_folder_is_made_private(self) -> None:
        def loose(home: _Home) -> None:
            home.folder.mkdir(parents=True)
            home.folder.chmod(0o755)

        def read_only(home: _Home) -> None:
            home.folder.mkdir(parents=True)
            home.folder.chmod(0o500)

        for shell in self.shells:
            for prepare in (loose, read_only):
                home, output, result = self.run_block(shell, TOKEN, prepare=prepare)
                self.assert_saved(home, output, result, TOKEN, shell, shell=shell)

    def test_the_users_umask_stays_as_it_was(self) -> None:
        # The block's `umask 077` ends with its subshell.
        for shell in self.shells:
            home, output, _ = self.run_block(shell, TOKEN, before="umask 027")
            self.assertIn(output[1], ("0027", "027"), shell)

    def test_tracing_and_exported_names_pass_the_token_to_nothing(self) -> None:
        # The user's shell may trace commands, export every variable or export a variable that
        # the block uses: `set +x +a` and `unset` at the start of its subshell keep the token off
        # the screen and out of the environment of `rm` and `chmod`.
        def spies(home: _Home) -> None:
            for name in ("rm", "chmod"):
                spy = home.bin / name
                spy.write_text(SPY.replace("NAME", name), encoding="ascii")
                spy.chmod(0o755)

        before = "umask 022; export AIRTABLE_TOKEN=mine AIRTABLE_FILE=mine; set -x -a"
        for shell in self.shells:
            home, output, result = self.run_block(shell, TOKEN, before=before, prepare=spies)
            self.assertNotIn(TOKEN, result.stdout + result.stderr, shell)
            self.assertEqual(output[0], REPORT_PREFIX + "read.curl", shell)
            self.assertEqual(output[2], "mine|mine", shell)
            # chmod 700 of the folder, rm -f of the old file before Ortie and again before
            # writing, and chmod 600 of the file; FAKE_TOKEN is the stand-in's own input.
            environments = (home.root / "env.log").read_text(encoding="utf-8").splitlines()
            self.assertEqual(sum(line.startswith("FAKE_LOG=") for line in environments), 4)
            self.assertFalse([line for line in environments if line.startswith("AIRTABLE_")
                              or TOKEN in line and not line.startswith("FAKE_TOKEN=")], shell)
            self.assertEqual((home.folder / "read.curl").read_text(encoding="ascii"),
                             HEADER_FORMAT % TOKEN + "\n", shell)

    def test_printf_is_the_shells_own(self) -> None:
        # The token passes only through printf, so it is in no other program's arguments.
        for shell, check, expected in (("bash", "type -t printf", "builtin"),
                                       ("zsh", "whence -w printf", "printf: builtin")):
            if shell in self.shells:
                result = subprocess.run([*self.shells[shell], check], capture_output=True,
                                        text=True, timeout=30, check=False)
                self.assertEqual(result.stdout.strip(), expected)


def _paste(argv: list[str], environment: dict[str, str], prelude: str, block: str,
           interrupt: bool, report: str) -> tuple[list[str], bytes, int]:
    """Do what setup step 7 says in an interactive shell on a pty: paste the block and press
    Return, and wait for the line `report`; with `interrupt`, press Control-C instead once the
    stand-in for rm waits, when the block already holds the token. Then ask the shell for the
    block's variables and its umask, and exit.

    Like a real terminal, the pty starts the shell with Control-C at its default action, wraps a
    paste in ESC[200~ and ESC[201~ only while the shell's last word on bracketed paste was
    ESC[?2004h, sends line breaks and Return as CR, and sends input a little at a time while the
    screen is read. Each step waits until the shell has printed nothing for a moment and the tty
    or the screen shows the state it needs; the deadline only ends a test that would otherwise
    hang. Returns the steps that never came, everything the screen showed and the shell's wait
    status. Adapted from channel.zulip's tests/test_setup_block.py and skill.trello's
    tests/test_setup.py.
    """
    import pty
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # The child becomes the shell.
        try:
            # A terminal starts its shell with SIGINT at its default action. A test runner started
            # with SIGINT ignored (by nohup, or as a background job of a script) would pass that
            # on, and the block's subshell in bash 3.2 would then ignore Control-C.
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            os.execve(argv[0], argv, environment)
        finally:
            os._exit(127)
    os.set_blocking(fd, False)
    screen = bytearray()
    missed: list[str] = []

    def read_screen(seconds: float) -> bool:
        """Read what the shell prints within `seconds`; False once it has closed the pty."""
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
        """Type or paste `data` at most 256 bytes at a time, reading the screen meanwhile. One
        blocking write of more than the pty's input queue (about 1 KiB on macOS) would deadlock
        with a shell that waits for its own output to be read, so a longer block would hang."""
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

    def settle(step: str, until) -> bool:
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

    def follow() -> None:
        # Each step returns at the first state that never comes.
        if not (settle("line editor", editing) and send("prelude", prelude.encode() + b"\r")
                and settle("line editor after the prelude", editing)):
            return
        data = block.replace("\n", "\r").encode()
        if screen.rfind(BRACKETED_ON) > screen.rfind(BRACKETED_OFF):
            data = b"\x1b[200~" + data + b"\x1b[201~"
        if not (send("paste the block", data) and settle("pasted block", lambda: True)
                and send("Return after the block", b"\r")):
            return
        if interrupt:
            if not (settle("stand-in waiting", lambda: WAITING in screen)
                    and send("Control-C", CONTROL_C)
                    and settle("line editor after Control-C", editing)):
                return
        elif not settle("line editor after the block",
                        lambda: (report + "\r\n").encode() in screen and editing()):
            return
        if not (send("ask", ASK)
                and settle("answer", lambda: ANSWER.search(screen) is not None and editing())
                and send("exit", b"exit\r")):
            return
        deadline = time.monotonic() + 15
        while read_screen(0.05):
            if time.monotonic() > deadline:
                missed.append("exit")
                return

    try:
        follow()
    finally:
        with contextlib.suppress(ProcessLookupError):
            if missed:
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, bytes(screen), status


@unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
class PastedBlockTests(unittest.TestCase):
    """Setup step 7 as a person does it: the read block pasted into an interactive shell."""

    def paste(self, interrupt: bool = False, options: str = "", prepare=None,
              report: str = REPORT_PREFIX + "read.curl",
              ) -> list[tuple[str, _Home, list[str], bytes, int]]:
        found = {name: shutil.which(name, path="/bin:/usr/bin") for name in ("bash", "zsh")}
        if not found["bash"]:
            self.skipTest("bash is not installed")
        # macOS's /bin/bash is 3.2, without bracketed paste; zsh has it unless it is unset.
        variants = [("bash", [found["bash"], "--noprofile", "--norc", "-i"], "umask 022")]
        if found["zsh"]:
            variants += [("zsh", [found["zsh"], "-f", "-i"], "umask 022"),
                         ("zsh without bracketed paste", [found["zsh"], "-f", "-i"],
                          "umask 022; unset zle_bracketed_paste")]
        [block] = [block for block in _blocks(README_MD) if "AIRTABLE_FILE=read.curl" in block]
        runs = []
        for name, argv, prelude in variants:
            home = _Home()
            self.addCleanup(home.close)
            slow = home.bin / "rm"
            slow.write_text(SLOW_RM, encoding="ascii")
            slow.chmod(0o755)
            if prepare:
                prepare(home)
            environment = {
                "HOME": str(home.home), "PATH": f"{home.bin}:/usr/bin:/bin",
                "TERM": "xterm-256color", "LANG": "C", "LC_ALL": "C", "PS1": "$ ",
                "FAKE_TOKEN": TOKEN, "FAKE_LOG": str(home.log), "FAKE_REFRESH": "0",
                "FAKE_SHOW": "0",
            }
            if interrupt:
                environment["FAKE_WAITS"] = str(home.root / "rm-ran")
            runs.append((name, home, *_paste(argv, environment, prelude + options, block,
                                             interrupt, report)))
        return runs

    def assert_nothing_left(self, screen: bytes, status: int, missed: list[str]) -> None:
        self.assertEqual(missed, [], screen)
        self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, status)
        self.assertNotIn(TOKEN.encode(), screen)
        token, file, umask = ANSWER.findall(screen)[-1]
        self.assertEqual((token, file), (b"unset", b"unset"))
        self.assertIn(umask, (b"0022", b"022"))

    def test_the_pasted_block_runs_whole_and_leaves_nothing_in_the_shell(self) -> None:
        for name, home, missed, screen, status in self.paste(interrupt=False):
            with self.subTest(shell=name):
                self.assert_nothing_left(screen, status, missed)
                self.assertIn((REPORT_PREFIX + "read.curl").encode(), screen)
                path = home.folder / "read.curl"
                self.assertEqual(path.read_text(encoding="ascii"), HEADER_FORMAT % TOKEN + "\n")
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_control_c_while_the_token_is_held_leaves_no_token(self) -> None:
        # zsh skips the rest of a brace group after Control-C, `unset` included, so the token
        # and `umask 077` would stay in the shell; the subshell takes them along.
        for name, home, missed, screen, status in self.paste(interrupt=True):
            with self.subTest(shell=name):
                self.assert_nothing_left(screen, status, missed)
                self.assertIn(WAITING, screen)
                self.assertNotIn(REPORT_PREFIX.encode() + b"read.curl", screen)
                self.assertEqual(home.calls(), ["-a airtable-read token refresh",
                                                "-a airtable-read token show"])
                self.assertFalse((home.folder / "read.curl").exists())

    def test_set_e_ends_neither_the_block_nor_the_shell(self) -> None:
        # With a file where the folder should be, mkdir fails. `set +e` keeps the block going to
        # its report; without it, `set -e` would end the block there and then close the shell.
        def file(home: _Home) -> None:
            home.folder.parent.mkdir(parents=True)
            home.folder.write_text("not a folder\n", encoding="ascii")

        for name, home, missed, screen, status in self.paste(options="; set -e", prepare=file,
                                                              report=NOTHING_SAVED):
            with self.subTest(shell=name):
                self.assert_nothing_left(screen, status, missed)
                self.assertIn((NOTHING_SAVED + "\r\n").encode(), screen)
                self.assertEqual(home.folder.read_text(encoding="ascii"), "not a folder\n")


class _Recorder(BaseHTTPRequestHandler):
    received: list[tuple[str, list[str] | None]] = []

    def do_GET(self) -> None:  # noqa: N802
        type(self).received.append((self.path, self.headers.get_all("Authorization")))
        self.send_response(200)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *args: object) -> None:
        pass


class CurlTokenFileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.curl = shutil.which("curl", path="/usr/bin:/bin")
        if cls.curl is None:
            raise unittest.SkipTest("curl is not installed")
        cls.server = HTTPServer(("127.0.0.1", 0), _Recorder)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_address[1]}/v0/{ROUTES['WHOAMI']}"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()

    def fetch(self, file: Path) -> tuple[int, list]:
        _Recorder.received.clear()
        result = subprocess.run(
            [self.curl, "-q", "-sS", "--max-time", "10", "-K", str(file), self.url],
            capture_output=True, timeout=30, check=False,
            env={"PATH": "/usr/bin:/bin", "HOME": str(file.parent), "LANG": "C", "LC_ALL": "C"},
        )
        return result.returncode, list(_Recorder.received)

    def test_curl_sends_the_documented_header_from_the_written_file(self) -> None:
        shell = _shells().get("bash")
        if shell is None:
            self.skipTest("bash is not installed")
        home = _Home()
        self.addCleanup(home.close)
        result = home.run(shell, _block(READ_TOKEN_LINES), TOKEN)
        self.assertEqual(result.stdout, REPORT_PREFIX + "read.curl\n")
        code, received = self.fetch(home.folder / "read.curl")
        self.assertEqual(code, 0)
        self.assertEqual(received, [("/v0/meta/whoami", ["Bearer " + TOKEN])])

    def test_curl_without_a_usable_token_file(self) -> None:
        # commands.md, exit code 26: a missing file stops curl before it sends anything; an empty
        # file, or a folder in its place, lets curl send the request without a token.
        root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, root)
        (root / "empty.curl").write_text("", encoding="ascii")
        (root / "folder.curl").mkdir()
        self.assertEqual(self.fetch(root / "missing.curl"), (26, []))
        for name in ("empty.curl", "folder.curl"):
            self.assertEqual(self.fetch(root / name), (0, [("/v0/meta/whoami", None)]), name)
        row = normalized(read_text(SETUP_MD.parent / "commands.md"))
        self.assertIn("An empty token file, or a folder in its place, is no such case: curl "
                      "8.7.1 then sends the request without a token", row)


class CheckLineTests(unittest.TestCase):
    def test_check_lines_give_the_documented_arguments(self) -> None:
        # Each shell splits the step 8 line into the WHOAMI form, `~` expanded and the quotes
        # removed; zsh would read an unquoted `=https` as a command lookup.
        for name, shell in _shells().items():
            home = _Home()
            self.addCleanup(home.close)
            script = 'curl() { printf "%s\\n" "$@"; }\n' + CHECK_LINE
            result = home.run(shell, script, "")
            self.assertEqual(result.returncode, 0, name)
            self.assertEqual(
                result.stdout.splitlines(),
                [*PREFIX[1:-1], f"{home.home}/.config/brane-airtable/read.curl",
                 API + ROUTES["WHOAMI"]],
                name,
            )
        filled = ["/usr/bin/curl", *CHECK_LINE.split()[1:]]
        filled = [word.strip("'") for word in filled]
        filled[filled.index("-K") + 1] = "/Users/alice/.config/brane-airtable/read.curl"
        self.assertEqual(classify(filled), "WHOAMI")

    def test_environment_check_prints_names_only(self) -> None:
        shell = _shells().get("bash")
        if shell is None:
            self.skipTest("bash is not installed")
        result = subprocess.run(
            [*shell, ENV_LINE], capture_output=True, text=True, timeout=30, check=False,
            env={"PATH": "/usr/bin:/bin", "HTTPS_PROXY": "http://user:secret@proxy:8080",
                 "no_proxy": "localhost", "CURL_CA_BUNDLE": "/x.pem", "OTHER": "1"},
        )
        self.assertEqual(sorted(result.stdout.split()),
                         ["CURL_CA_BUNDLE=", "HTTPS_PROXY=", "no_proxy="])

    def test_folder_check_shows_private_modes(self) -> None:
        shell = _shells().get("bash")
        if shell is None:
            self.skipTest("bash is not installed")
        home = _Home()
        self.addCleanup(home.close)
        home.run(shell, "umask 022\n" + _block(READ_TOKEN_LINES), TOKEN)
        result = home.run(shell, FOLDER_CHECK_LINE, "")
        modes = [line.split()[0] for line in result.stdout.splitlines()]
        self.assertEqual(len(modes), 3)
        self.assertTrue(modes[0].startswith("d"))
        self.assertTrue(modes[1].startswith("drwx------"))
        self.assertTrue(modes[2].startswith("-rw-------"))
        self.assertIn(CURL_CHECK_LINE, sh_lines(SETUP_MD))


class SetupStepsTests(unittest.TestCase):
    def steps(self, path: Path, marker: str) -> dict[str, str]:
        text = read_text(path)
        if path == README_MD:
            text = section(text, "## Setup")
        parts = re.split(rf"^{marker} ", text, flags=re.MULTILINE)[1:]
        return {part.split("\n", 1)[0]: part for part in parts}

    def test_readme_and_setup_share_the_same_steps(self) -> None:
        setup = self.steps(SETUP_MD, "##")
        readme = self.steps(README_MD, "###")
        titles = [f"{n}. {title}" for n, title in enumerate(
            ("Check curl", "Install Ortie", "Check the environment",
             "Register the OAuth integrations", "Configure Ortie", "Sign in with Ortie",
             "Write the token files", "Check it", "Tell the Agent the paths",
             "First live use"), 1)]
        self.assertEqual(list(setup), [*titles, "Renewing the token files", "Removing access"])
        self.assertEqual(list(readme), list(setup))
        for title in setup:
            for language in ("sh", "toml", "text"):
                self.assertEqual(fenced_blocks(setup[title], language),
                                 fenced_blocks(readme[title], language), f"{title} {language}")

    def test_user_lines_are_the_documented_setup_only(self) -> None:
        setup = set(sh_lines(SETUP_MD))
        self.assertEqual(setup, set(USER_TERMINAL_LINES))
        self.assertEqual(set(sh_lines(README_MD)), set(USER_TERMINAL_LINES) | set(INSTALL_LINES))
        blocks = _blocks(SETUP_MD)
        self.assertIn(_block(READ_TOKEN_LINES), blocks)
        self.assertIn(_block(WRITE_TOKEN_LINES), blocks)
        self.assertIn("\n".join(REMOVAL_LINES) + "\n", blocks)

    def test_the_token_blocks_run_whole_in_a_subshell(self) -> None:
        # Parentheses, not braces: the token and `umask 077` end with the subshell however the
        # block ends; `set +e +x +a` and `unset` come before anything else, and the old token
        # file goes right after `umask 077`, before Ortie.
        for lines, name in ((READ_TOKEN_LINES, "read.curl"), (WRITE_TOKEN_LINES, "write.curl")):
            self.assertEqual(lines[:3],
                             ("(", "set +e +x +a", "unset AIRTABLE_TOKEN AIRTABLE_FILE"))
            self.assertEqual(lines[-1], ")")
            self.assertEqual([line for line in lines if "umask" in line], ["umask 077"])
            self.assertEqual([line for line in lines if "unset" in line], [lines[2]])
            self.assertEqual(lines[lines.index("umask 077") + 1],
                             f"rm -f ~/.config/brane-airtable/{name}")
        for path in (SETUP_MD, README_MD):
            text = normalized(read_text(path))
            for fact in ("The parentheses make the shell read the whole block before it runs any "
                         "of it", "They also run the block in a subshell: the token and the "
                         "`umask 077` end with the block however it ends, even after Control-C",
                         "The block starts with `set +e +x +a`, because `set -e` would end the "
                         "block at the first failing command, before its last line, and close a "
                         "shell that has it on; a shell that traces commands would print the "
                         "token; and one that exports every variable would pass it to other "
                         "programs.", "It then runs `unset AIRTABLE_TOKEN AIRTABLE_FILE`, so that "
                         "an exported variable of the same name does not pass the token on",
                         "The block removes the old token file first, so a run that fails leaves "
                         "no token file and the last line's \"none\" is true.",
                         "if anything failed; then no token file is left, since the block removes "
                         "the old one first." if path == README_MD else "or the file could not "
                         "be written; then no token file is left, since the block removes the "
                         "old one first."):
                self.assertIn(fact, text, f"{path.name}: {fact}")

    def test_both_state_the_same_setup_facts(self) -> None:
        for path in (SETUP_MD, README_MD):
            text = normalized(read_text(path))
            for fact in ("Paste the whole block into bash or zsh and press Return",
                         "Airtable token file: read.curl",
                         "Airtable token file: none; nothing was saved", "60 minutes",
                         "never through another program's command line" if path == README_MD
                         else "never a command-line argument of another program",
                         "`noclobber`", "at least 20 characters",
                         "bash 3.2 lets a range such as `A-Z` match accented letters",
                         REDIRECT, "`data.records:read` and `schema.bases:read`",
                         "`data.records:write` alone", "no client secret" if path == SETUP_MD
                         else "generate no client secret", "about half",
                         "https://airtable.com/create/oauth", "not verified",
                         "find a record by a text with a space in it",
                         "Never paste" if path == README_MD else "never pasted"):
                self.assertIn(fact, text, f"{path.name}: {fact}")

    def test_ortie_configuration_parses_with_least_privilege(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = fenced_blocks(read_text(path), "toml")
            self.assertEqual(len(blocks), 2, path.name)
            accounts = tomllib.loads(blocks[0])["accounts"]
            self.assertEqual(list(accounts), ["airtable-read", "airtable-write"])
            for name, scopes in (("airtable-read", READ_SCOPES), ("airtable-write", WRITE_SCOPES)):
                account = accounts[name]
                self.assertEqual(account["endpoints"], {
                    "authorization": AUTHORIZE, "token": TOKEN_ENDPOINT, "redirection": REDIRECT})
                self.assertEqual(account["scopes"], scopes)
                self.assertIs(account["auto-refresh"], True)
                self.assertNotIn("client-secret", account)
                self.assertNotIn("pkce", account)
                self.assertEqual(account["storage"]["read"]["command"], [
                    "/usr/bin/security", "find-generic-password", "-s", "ortie", "-a", name,
                    "-w"])
                self.assertEqual(
                    account["storage"]["write"]["command"],
                    f'/usr/bin/security add-generic-password -U -s ortie -a {name} -w "$(cat)"')
            linux = tomllib.loads(blocks[1])["storage"]
            self.assertEqual(linux["read"]["command"], [
                "/usr/bin/secret-tool", "lookup", "service", "ortie", "account", "airtable-read"])
            self.assertEqual(linux["write"]["command"], "/usr/bin/secret-tool store --label "
                             "ortie/airtable-read service ortie account airtable-read")

    def test_setup_message_names_only_the_paths(self) -> None:
        for path in (SETUP_MD, README_MD):
            messages = [block for block in fenced_blocks(read_text(path), "text")
                        if block.startswith("Airtable setup")]
            self.assertEqual(len(messages), 1, path.name)
            lines = messages[0].splitlines()
            self.assertEqual([line.split(": ")[0] for line in lines[1:]],
                             ["curl", "read token file", "write token file"])
            curl, read, write = (line.split(": ", 1)[1] for line in lines[1:])
            head = [curl, *PREFIX[1:-1]]
            self.assertEqual(classify([*head, read, API + ROUTES["WHOAMI"]]), "WHOAMI")
            self.assertEqual(classify([*head, write, API + ROUTES["WHOAMI"]]), "WHOAMI")
            self.assertEqual(classify([*head, write, "--json", '{"fields":{"fld1VnoyuotSTyxW1"'
                                       ':"x"},"returnFieldsByFieldId":true}',
                                       API + "appLkNDICXNqxSDhG/tbltp8DGLhqbUmjK1"]), "CREATE")

    def test_setup_is_written_for_the_user(self) -> None:
        text = normalized(read_text(SETUP_MD))
        self.assertIn("The Agent never runs any command on this page, never runs Ortie and "
                      "never reads the token files", text)
        self.assertNotRegex(text, r"\byou\b")


if __name__ == "__main__":
    unittest.main()
