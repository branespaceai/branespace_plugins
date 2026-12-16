"""The read token block pasted on a pseudo-terminal into an interactive bash and zsh.

The setup tells the user to paste the block into their terminal and press Return. These tests do
that with a stand-in for Ortie, fake tokens and a temporary home, with the user's own `set -x`,
`set -a`, `set -e`, an exported DROPBOX_TOKEN and Control-C. Nothing contacts Dropbox, runs the
real Ortie or curl, or uses a real token.
"""

from __future__ import annotations

import contextlib
import os
import re
import select
import shutil
import signal
import stat
import sys
import tempfile
import time
import unittest
from collections.abc import Callable

from tests.support import READ_FILE_NAME, READ_LINES
from tests.test_setup import FAKE, OLD, _header, _home, _stand_in

# A stand-in for `rm` and `chmod` that logs any DROPBOX_TOKEN it finds in its environment and then
# runs the real program. When the home folder holds `rm-waits`, the second `rm`, the one right
# before the write, first waits, as a slow command would, so that the test can press Control-C in
# the middle of the block while it holds the token; the first `rm` runs before Ortie.
_WRAPPER = """#!/bin/sh
[ -n "${{DROPBOX_TOKEN+set}}" ] && printf '%s saw %s\\n' "${{0##*/}}" "$DROPBOX_TOKEN" >> "$HOME/leaks"
if [ "${{0##*/}}" = rm ] && [ -e "$HOME/rm-waits" ]; then
  [ -e "$HOME/rm-ran" ] && {{ echo "fake rm: waiting" >&2; sleep 30; }}
  : >> "$HOME/rm-ran"
fi
exec {program} "$@"
"""
_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# The report and the probe as the terminal shows their output, not the lines' own echo, which
# holds `%s` in their place.
_REPORTED = re.compile(rb"Dropbox read token file: (?!%s)[^\r\n]*\r\n")
_PROBE = ("printf 'probe:%s:%s:%s\\n' \"${DROPBOX_TOKEN-unset}\" \"${DROPBOX_FILE-unset}\" "
          '"$(umask)"')
_PROBED = re.compile(rb"probe:(?!%s)([^:\r\n]*):([^:\r\n]*):([0-7]+)\r\n")


def _paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                    interrupt: bool) -> tuple[list[str], bytes, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: run the prelude (the user's own settings), paste the block and press Return; then,
    if `interrupt`, press Control-C while the block's second `rm` waits, when the block already
    holds the token; then print the terminal's own DROPBOX_TOKEN, DROPBOX_FILE and umask, and exit.

    Like a real terminal, the pty starts the shell with Control-C at its default action, wraps a
    paste in bracketed-paste markers only while the shell has turned that mode on, sends line
    breaks and Return as CR, and sends input at most 256 bytes at a time while the screen is read.
    Each step waits until the shell has printed nothing for a moment and the tty or the screen
    shows the state it needs; the deadlines, writes included, only end a test that would otherwise
    hang. Returns the steps that never came, everything the screen showed and the shell's wait
    status. The chunked send and the SIGINT reset follow skill.airtable's tests/test_setup.py."""
    import pty
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # The child becomes the shell.
        try:
            # A terminal starts its shell with SIGINT at its default action. A test runner started
            # with SIGINT ignored (by nohup, or as a background job of a script) would pass that
            # on, and bash would then ignore Control-C in the block's subshell.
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
        """Type or paste `data` at most 256 bytes at a time, reading the screen meanwhile. One
        blocking write of more than the pty's input queue (about 1 KiB on macOS) can deadlock with
        a shell that waits for its own output to be read, so a longer block would hang."""
        deadline = time.monotonic() + 15
        while data:
            readable, writable = select.select([fd], [fd], [], 0.3)[:2]
            if (readable and not read_screen(0)) or time.monotonic() > deadline:
                missed.append(step)
                return False
            if writable:
                with contextlib.suppress(BlockingIOError):
                    data = data[os.write(fd, data[:256]) :]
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

    def follow_the_setup() -> None:
        # Each step returns at the first state that never comes.
        if not settle("line editor", editing):
            return
        if prelude and not (send("prelude", prelude.encode() + b"\r")
                            and settle("line editor after the prelude", editing)):
            return
        data = block.replace("\n", "\r").encode()
        if screen.rfind(_PASTE_MODE_ON) > screen.rfind(_PASTE_MODE_OFF):
            data = b"\x1b[200~" + data + b"\x1b[201~"
        if not (send("paste the block", data) and settle("pasted block", lambda: True)
                and send("Return after the block", b"\r")):
            return
        if interrupt:
            if not (settle("waiting rm", lambda: b"fake rm: waiting" in screen)
                    and send("Control-C", b"\x03")):
                return
        elif not settle("report", lambda: _REPORTED.search(screen) is not None):
            return
        if not (settle("line editor after the block", editing)
                and send("probe", _PROBE.encode() + b"\r")
                and settle("probe", lambda: _PROBED.search(screen) is not None)
                and send("exit", b"exit\r")):
            return
        deadline = time.monotonic() + 15
        while read_screen(0.05):
            if time.monotonic() > deadline:
                missed.append("exit")
                return

    try:
        follow_the_setup()
    finally:
        with contextlib.suppress(ProcessLookupError):
            if missed:
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, bytes(screen), status


class PastedBlockTests(unittest.TestCase):
    def test_a_pasted_block_leaves_no_token_in_the_terminal_or_other_programs(self) -> None:
        # The setup says: paste the block and press Return. The block runs in a subshell that
        # first turns off `set -e`, `set -x` and `set -a` and drops an inherited DROPBOX_TOKEN, so
        # a user's tracing, exporting or own variable shows the token nowhere and hands it to no
        # program, a failing command ends neither the block nor the terminal, and Control-C leaves
        # neither the token nor `umask 077` in the terminal. macOS's bash 3.2 runs a pasted block
        # that ends in a line break at once, and zsh with bracketed paste (its default) waits for
        # Return. Fake values only; nothing here runs curl.
        programs: dict[str, str] = {}
        for name in ("bash", "zsh"):
            for path in (f"/bin/{name}", shutil.which(name)):
                if path and os.path.exists(path):
                    programs.setdefault(name, path)
        self.assertIn("bash", programs)
        if sys.platform == "darwin":
            self.assertIn("zsh", programs)
        options = {"bash": ["--noprofile", "--norc", "-i"], "zsh": ["-f", "-i"]}
        # (name, the user's own setting, the paste's ending, Control-C, Ortie's flags). Under
        # `set -e` a failed `token refresh` must neither end the block before its report nor close
        # the shell, and when Ortie fails altogether no old token file may stay behind.
        cases = (
            ("plain, final line break", "", "\n", False, ()),
            ("set -x", "set -x", "", False, ()),
            ("set -a", "set -a", "", False, ()),
            ("set -e, refresh fails", "set -e", "", False, ("refresh-fails",)),
            ("set -e, Ortie fails, old file", "set -e", "", False,
             ("refresh-fails", "show-fails")),
            ("exported", "export DROPBOX_TOKEN=keepme DROPBOX_FILE=mine", "", False, ()),
            ("Control-C", "", "", True, ("rm-waits",)),
        )
        variants = [(shell, *case) for shell in programs for case in cases]
        if "zsh" in programs:
            variants.append(("zsh", "no bracketed paste", "unset zle_bracketed_paste", "", False,
                             ()))
        for shell, name, setting, ending, interrupt, flags in variants:
            label = (shell, name)
            with tempfile.TemporaryDirectory() as root:
                home = _home(root, FAKE, *flags)
                for program in ("rm", "chmod"):
                    _stand_in(home, program, _WRAPPER)
                path = home / ".config" / "brane-dropbox" / READ_FILE_NAME
                if "old file" in name:
                    path.parent.mkdir(parents=True, mode=0o700)
                    path.write_text(_header(OLD), encoding="utf-8")
                environment = {"HOME": str(home), "PATH": f"{home}/bin:/usr/bin:/bin",
                               "TERM": "xterm-256color", "LANG": "C", "PS1": "$ "}
                prelude = "; ".join(part for part in ("umask 022", setting) if part)
                missed, screen, status = _paste_on_a_pty(
                    [programs[shell], *options[shell]], environment, prelude,
                    "\n".join(READ_LINES) + ending, interrupt)
                text = screen.decode("utf-8", "replace")
                self.assertEqual(missed, [], (label, text))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                self.assertNotIn(FAKE, text, label)
                self.assertFalse((home / "leaks").exists(), label)
                (token, file_name, mask) = _PROBED.search(screen).groups()
                exported = name == "exported"
                self.assertEqual((token, file_name), (b"keepme", b"mine") if exported
                                 else (b"unset", b"unset"), label)
                self.assertEqual(int(mask, 8), 0o022, label)
                if interrupt:
                    self.assertFalse(path.exists(), label)
                    self.assertIsNone(_REPORTED.search(screen), label)
                    continue
                if "show-fails" in flags:
                    self.assertIn(b"Dropbox read token file: none; nothing was saved\r\n", screen,
                                  label)
                    self.assertFalse(path.exists(), label)
                    continue
                self.assertIn(b"Dropbox read token file: read.curl\r\n", screen, label)
                self.assertEqual(path.read_text(encoding="utf-8"), _header(FAKE), label)
                self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600, label)


if __name__ == "__main__":
    unittest.main()
