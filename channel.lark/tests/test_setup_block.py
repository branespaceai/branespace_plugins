"""The README's commands as a person runs them, against a stand-in `branespace`.

The secret block is pasted, as the README says, on a pty that acts like a terminal
(skill.activecampaign's helper): bracketed-paste markers only while the shell has
turned that mode on, Return as CR, and the secret pasted only once the block asks
for it. It runs in bash without and with bracketed paste, in bash with an
inherited DEBUG trap, in zsh with bracketed paste, in zsh without it and in zsh
with POSIX_JOBS, with and without the block's last line break, once with
Control-Z and `fg` at its prompt and once with the block pasted again there; it is
ended with Control-D or Control-C at its prompt or by bash's TMOUT, and Control-Z,
Control-C or Control-\\ is pressed while the connection is created. Nothing here
starts Core or contacts Lark; the secret is a fake.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import select
import shlex
import shutil
import signal
import string
import subprocess
import sys
import tempfile
import time
import unittest
from collections.abc import Callable
from pathlib import Path

from lark_channel.routing import app_id, platform, require_app_secret
from tests.doubles import APP_SECRET

ROOT = Path(__file__).parents[1]
PLUGIN = "ai.branespace.channel.lark"
CONNECTION_TYPE = PLUGIN + ".connection.app"
SETTINGS = '{"app_id":"APP_ID","platform":"lark"}'
# Spaces in every folder show that the README quotes each variable.
DEV_HOME, CORE, PLUGINS = "/dev home/b s", "/core main", "/plugins repo"
ROOTS = ["--plugin-source-root", CORE + "/plugins", "--plugin-source-root", PLUGINS]
ONBOARD = [
    "connections",
    "onboard",
    "--home",
    DEV_HOME,
    *ROOTS,
    "--connection-type-id",
    CONNECTION_TYPE,
    "--display-name",
    "Lark",
    "--set-default",
]
KEY_BLOCK_CALL = [*ONBOARD, "--secret-values-json-stdin", "--settings-json", SETTINGS]
ENV_BLOCK_CALL = [
    *ONBOARD,
    "--settings-json",
    SETTINGS,
    "--secret-refs-json",
    '{"app_secret":"env:LARK_APP_SECRET"}',
]
INSTALL_CALLS = [
    ["plugins", "install", PLUGIN, "--home", DEV_HOME, *ROOTS],
    ["plugins", "enable", PLUGIN, "--home", DEV_HOME],
    ["plugins", "activate", PLUGIN, "--home", DEV_HOME, *ROOTS],
]
# The block's lines pinned literally: no trace, export or old value of the secret; no job
# control, no Control-Z, no inherited DEBUG trap and no core dumps; a loop that prompts visibly,
# reads hidden, empties what ended without Return and stops there, and asks again after an empty
# line or anything but what require_app_secret accepts (the characters listed: in a UTF-8 locale,
# macOS's bash 3.2 lets accented letters through a range such as `A-Z`); Control-Z back once the
# loop ends; then the onboarding call, made only with a secret; last, word that no connection was
# made when the loop ended without a secret, as a secret pasted after that would go to the shell.
FIRST_LINE = "set +x +a; unset LARK_APP_SECRET"
SECOND_LINE = "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0"
PROMPT = "App Secret (hidden), then Return: "
ACCEPTED = string.ascii_uppercase + string.ascii_lowercase + string.digits + "_-"
READ_LOOP = [
    "LARK_APP_SECRET=",
    'while [ -z "$LARK_APP_SECRET" ]; do',
    f"  printf '{PROMPT}'",
    "  read -rs LARK_APP_SECRET || { LARK_APP_SECRET=; break; }",
    "  printf '\\n'",
    f"  case $LARK_APP_SECRET in *[^{ACCEPTED}]*) LARK_APP_SECRET= ;; esac",
    "  [ ${#LARK_APP_SECRET} -ge 16 ] && [ ${#LARK_APP_SECRET} -le 128 ] || LARK_APP_SECRET=",
    "done",
    "trap - TSTP",
]
ONBOARD_LINE = (
    '[ -n "$LARK_APP_SECRET" ] && printf \'{"app_secret":"%s"}\' "$LARK_APP_SECRET" | '
    "branespace connections onboard \\"
)
NOTHING_MADE = "No connection was made."
NO_SECRET_LINE = f"[ -n \"$LARK_APP_SECRET\" ] || printf '\\n{NOTHING_MADE}\\n'"
# The prompt as printf shows it; the echoed block has the same text between quotes.
SHOWN_PROMPT = re.compile(rb"(?<!')" + re.escape(PROMPT.encode()) + rb"(?!')")
# Records the core-dump limit it inherited (`ulimit -c`, the soft one), then never dumps
# core (`ulimit -c 0` for itself and what it runs, not for the block's shell): when
# Control-\ made it and the block's shell dump core into one folder at once, the kernel,
# which removes `core` and creates it anew exclusively, at times let one of the two dumps
# fail. Then it records each call's arguments, one per line, its environment, and the
# input of a call that reads its secret from standard input. With FAKE_WAITS set it then
# waits, as a slow onboarding would, until Control-C; with FAKE_PAUSES it becomes one
# Python process that ignores Control-Z and pauses until `fg` resumes the job (at most 10
# seconds) before it reports, so that Control-Z stops only the block's shell.
FAKE = """#!/bin/sh
ulimit -c >> {limits}
ulimit -c 0
printf '%s\\n' "$@" -- >> {calls}
env >> {environments}
case " $* " in *" --secret-values-json-stdin "*) cat > {stdin} ;; esac
if [ -n "$FAKE_WAITS" ]; then echo "fake branespace waits"; sleep 30; fi
if [ -n "$FAKE_PAUSES" ]; then exec {python} -I -c '{pause}'; fi
echo "fake branespace ran"
"""
# Modelled on skill.todoist's _waiting_stand_in.
PAUSE = (
    "import signal, time\n"
    "resumed = []\n"
    "signal.signal(signal.SIGTSTP, signal.SIG_IGN)\n"
    "signal.signal(signal.SIGCONT, lambda *_: resumed.append(1))\n"
    'print("fake branespace pauses", flush=True)\n'
    "deadline = time.monotonic() + 10\n"
    "while not resumed and time.monotonic() < deadline:\n"
    "    time.sleep(0.05)\n"
    'print("fake branespace ran")\n'
)
DONE = b"fake branespace ran"
WAITING = b"fake branespace waits"
PAUSING = b"fake branespace pauses"
CONTROL_C, CONTROL_D, CONTROL_Z, CONTROL_BACKSLASH = b"\x03", b"\x04", b"\x1a", b"\x1c"
_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# zsh -f keeps no history file unless told to; bash writes HISTFILE when it exits.
_HISTORY_ON = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY"
# bash 5.1 and later turn bracketed paste on; off, bash runs pasted lines one at a time
# as macOS's bash 3.2 does, which has no such setting (bash 4.4 and later have it).
_BASH_PASTE_OFF = "bind 'set enable-bracketed-paste off' 2>/dev/null"
_BASH_PASTE_ON = "bind 'set enable-bracketed-paste on'"
_BASH = ["--noprofile", "--norc", "-i"]
# Each is the shell, its options, a prelude, and whether the block goes in as a bracketed
# paste (None: as the bash version decides). bash with a DEBUG trap that its subshells
# inherit (`set -T` or `extdebug`), and zsh with POSIX_JOBS, which leaves job control on in
# the block, must still reach the prompt. Bracketed paste in bash needs bash 4.4 or later.
VARIANTS = {
    "bash": ("bash", _BASH, _BASH_PASTE_OFF, False),
    "bash, set -T and a DEBUG trap": ("bash", _BASH, "set -T; trap ': dbg' DEBUG", None),
    "bash, extdebug and a DEBUG trap": (
        "bash", _BASH, "shopt -s extdebug; trap ': dbg' DEBUG", None
    ),
    "bash, bracketed paste": ("bash", _BASH, _BASH_PASTE_ON, True),
    "zsh, bracketed paste": ("zsh", ["-f", "-i"], _HISTORY_ON, True),
    "zsh, no bracketed paste": (
        "zsh", ["-f", "-i"], _HISTORY_ON + "; unset zle_bracketed_paste", False
    ),
    "zsh, POSIX_JOBS": ("zsh", ["-f", "-i"], _HISTORY_ON + "; setopt POSIX_JOBS", True),
}


def sh_block(marker: str) -> str:
    text = (ROOT / "README.md").read_text("utf-8")
    blocks = re.findall(r"^```sh\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
    [block] = [block for block in blocks if marker in block]
    return block


def said_nothing_was_made(screen: str) -> int:
    """How often the block said that no connection was made, as a line of its own after its
    first question. The pasted block shows both, but between quotes, as its `printf`s."""
    asked = re.search(rf"(?<!'){re.escape(PROMPT)}(?!')", screen)
    words = rf"(?m)^{re.escape(NOTHING_MADE)}\r$"
    return len(re.findall(words, screen[asked.end():])) if asked else 0


def program(name: str) -> str | None:
    """/bin/bash is 3.2 on macOS, without bracketed paste; zsh where installed."""
    return f"/bin/{name}" if os.path.exists(f"/bin/{name}") else shutil.which(name)


def bash_version(found: str) -> tuple[int, int]:
    done = subprocess.run(
        [found, "--noprofile", "--norc", "-c", 'echo "${BASH_VERSINFO[0]} ${BASH_VERSINFO[1]}"'],
        capture_output=True, text=True, timeout=30, check=True,
    )
    major, minor = done.stdout.split()
    return int(major), int(minor)


def save_state(path: Path) -> str:
    """A command that writes the shell's options, its traps and its own value of the
    block's name to `path`: what a second paste of the block must leave alone."""
    return (
        '{ echo "$-"; echo "${LARK_APP_SECRET-unset}"; trap; } > '
        + shlex.quote(str(path)) + " 2>/dev/null"
    )


class Workspace:
    """A home folder with a stand-in `branespace` first on PATH."""

    def __init__(self, folder: str):
        self.folder = Path(folder)
        tools = self.folder / "bin"
        tools.mkdir()
        self.calls, self.stdin = self.folder / "calls", self.folder / "stdin"
        self.environments, self.history = self.folder / "environments", self.folder / "history"
        self.limits = self.folder / "limits"
        fake = tools / "branespace"
        fake.write_text(
            FAKE.format(
                calls=shlex.quote(str(self.calls)),
                stdin=shlex.quote(str(self.stdin)),
                environments=shlex.quote(str(self.environments)),
                limits=shlex.quote(str(self.limits)),
                python=shlex.quote(sys.executable),
                pause=PAUSE,
            ),
            "utf-8",
        )
        fake.chmod(0o700)
        self.environment = {
            "HOME": folder,
            "PATH": f"{tools}:/usr/bin:/bin",
            "TERM": "xterm-256color",
            "LANG": "C",
            "PS1": "$ ",
            "HISTFILE": str(self.history),
            "BRANESPACE_DEV_HOME": DEV_HOME,
            "BRANESPACE_CORE": CORE,
            "BRANESPACE_PLUGINS": PLUGINS,
        }

    def recorded(self) -> list[list[str]]:
        if not self.calls.exists():
            return []
        calls, current = [], []
        for line in self.calls.read_text("utf-8").splitlines():
            if line == "--":
                calls.append(current)
                current = []
            else:
                current.append(line)
        return calls


def _paste_on_a_pty(
    argv: list[str],
    environment: dict[str, str],
    prelude: str,
    block: str,
    value: str | None,
    interrupt: bool = False,
    suspend: bool = False,
    *,
    repaste: bool = False,
    pause: bool = False,
    sigquit: bool = False,
    press: bytes | None = b"\r",
    kept: str = "unset",
    epilogue: str = "",
) -> tuple[list[str], str, int, bool, int]:
    """Do what the README tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the secret (none when
    `value` is None) and `press` Return, Control-D or Control-C, or with `press` None nothing,
    for bash's TMOUT to end the wait; then ask the shell for its own value of the block's name,
    which must be `kept`, type `epilogue` and exit.

    As a user might, with `suspend` press Control-Z at the prompt and, as that does nothing,
    type `fg` and Return; with `repaste` paste the block again there, each piece of it once the
    block asks again, so that none is echoed between two reads and each line shows the prompt
    once; with `interrupt` press Control-C once the stand-in is running; with `pause` press
    Control-Z while the stand-in pauses and type `fg` once the shell says the block stopped;
    with `sigquit` press Control-\\ while it pauses.

    Like a real terminal, the pty wraps a paste in bracketed-paste markers only while the shell
    has turned that mode on, and Return sends CR. Each step waits until the shell has printed
    nothing for a moment and the tty or the screen shows the state it needs; the deadline only
    ends a test that would otherwise hang. Returns the steps that never came, everything the
    screen showed, the shell's wait status, whether the block was pasted in bracketed-paste
    mode, and how often the prompt had shown before Return. Copied from skill.activecampaign's
    tests/test_setup.py, with Control-D, Control-C, Control-Z, a second paste, those two
    observations and the value check added."""
    import pty
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # The child becomes the shell.
        try:
            # As a terminal does, start the shell with SIGINT and SIGTSTP at their defaults and
            # unblocked: a runner that ignores SIGINT (nohup, a background job) would pass that
            # on, and bash would then ignore Control-C; and bash (3.2 and 5.2) hands a blocked
            # SIGTSTP on to the block, so Control-Z would not stop one without the trap.
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            signal.signal(signal.SIGTSTP, signal.SIG_DFL)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT, signal.SIGTSTP})
            os.execve(argv[0], argv, environment)
        finally:
            os._exit(127)
    screen = bytearray()
    missed: list[str] = []
    seen = {"bracketed": False, "early": 0}

    def read_screen(seconds: float) -> bool:
        """Read what the shell prints within `seconds`; False once it has closed the terminal."""
        if not select.select([fd], [], [], seconds)[0]:
            return True
        try:
            chunk = os.read(fd, 65536)
        except OSError:
            return False
        screen.extend(chunk)
        return bool(chunk)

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
        return (
            screen.endswith(PROMPT.encode())
            and bool(modes & termios.ICANON)
            and not modes & termios.ECHO
        )

    def bracketed() -> bool:
        return screen.rfind(_PASTE_MODE_ON) > screen.rfind(_PASTE_MODE_OFF)

    def paste(text: str, each: Callable[[], bool] | None = None) -> bool:
        data = text.encode()
        if bracketed():
            data = b"\x1b[200~" + data + b"\x1b[201~"
        # A terminal's input queue holds about 1 KB on macOS, little more than the block:
        # send 256 bytes at a time and read the screen in between, or, with `each`, wait
        # for that state after each piece.
        for start in range(0, len(data), 256):
            os.write(fd, data[start : start + 256])
            if each is None:
                read_screen(0.05)
            elif not settle(f"state after {start + 256} bytes", each):
                return False
        return True

    def follow_the_readme() -> None:
        # Each step returns at the first state that never comes.
        if not settle("line editor", editing):
            return
        if prelude:
            os.write(fd, prelude.encode() + b"\r")
            if not settle("line editor after the prelude", editing):
                return
        seen["bracketed"] = bracketed()
        paste(block)
        if not settle("pasted block", lambda: True):
            return
        seen["early"] = len(SHOWN_PROMPT.findall(screen))
        os.write(fd, b"\r")
        if not settle("secret prompt", asked):
            return
        if suspend:
            # Control-Z does nothing at the prompt, so the user types fg: a wrong secret.
            os.write(fd, CONTROL_Z)
            if not settle("after Control-Z", lambda: True):
                return
            os.write(fd, b"fg\r")
            if not settle("secret prompt after fg", asked):
                return
        if repaste:
            # The clipboard still holds the block: each of its lines is a wrong secret. A
            # terminal echoes what arrives while the block is between two reads, so where
            # the pieces fell decided how often the prompt seemed to show; here each piece
            # waits until the block asks again.
            if not paste(block, asked):
                return
            if not settle("secret prompt after the second paste", asked):
                return
        if value is not None:
            paste(value)
        if press is not None:
            os.write(fd, press)
        if press == CONTROL_D and value is not None:
            # bash's read takes a first Control-D as the end of a line without a line break
            # and waits on; a second ends its input. zsh's read ends at the first.
            if not settle("after Control-D", lambda: True):
                return
            if asked():
                os.write(fd, CONTROL_D)
        elif press == b"\r":
            if not settle(
                "report",
                lambda: (
                    WAITING if interrupt else PAUSING if pause or sigquit else DONE
                ) in screen,
            ):
                return
            if interrupt:
                os.write(fd, CONTROL_C)
            elif sigquit:
                os.write(fd, CONTROL_BACKSLASH)
            elif pause:
                os.write(fd, CONTROL_Z)
                if not settle(
                    "block stopped",
                    lambda: re.search(rb"Stopped|suspended", screen) is not None and editing(),
                ):
                    return
                os.write(fd, b"fg\r")
                if not settle("report after fg", lambda: DONE in screen):
                    return
        if not settle("line editor after the block", editing):
            return
        os.write(fd, b'echo "[${LARK_APP_SECRET-unset}]"\r')
        if not settle("value check", lambda: f"[{kept}]\r\n".encode() in screen and editing()):
            return
        if epilogue:
            os.write(fd, epilogue.encode() + b"\r")
            if not settle("line editor after the epilogue", editing):
                return
        os.write(fd, b"exit\r")
        deadline = time.monotonic() + 15
        while read_screen(0.05):
            if time.monotonic() > deadline:
                missed.append("exit")
                return

    try:
        follow_the_readme()
    finally:
        if missed:
            # A step that never came may leave a job on the terminal, such as a subshell that
            # keeps the processor busy: end the terminal's foreground group, then the shell.
            with contextlib.suppress(OSError):
                group = os.tcgetpgrp(fd)
                if group > 1 and group != os.getpgrp():
                    os.killpg(group, signal.SIGKILL)
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, screen.decode("utf-8", "replace"), status, seen["bracketed"], seen["early"]


class SecretBlockTests(unittest.TestCase):
    def test_the_secret_block_is_at_most_1024_bytes(self):
        # Without bracketed paste, bash 3.2 on macOS at times garbled a pasted block past
        # its 1,024th byte: in this batch's review, padded blocks of up to 1,040 bytes were
        # never garbled (96 runs), but 3 of 36 were at 1,064 bytes and 15 of 36 at 1,200.
        # Counted as pasted, with the final line break. Should the block grow past it,
        # shorten wording, such as the words after the loop, never a protective line.
        block = sh_block("read -rs")
        self.assertTrue(block.endswith(")\n"))
        self.assertLessEqual(len(block.encode()), 1024)

    def test_the_secret_block_prompts_and_reads_hidden_in_a_subshell(self):
        # Parentheses, not braces: the secret ends with the subshell however the block
        # ends, where zsh skips the rest of a brace group (its `unset`) after Control-C.
        # Its first line turns tracing and exporting off and drops the name; the second,
        # right after it, turns job control off (zsh with POSIX_JOBS would refuse the
        # trap), makes Control-Z do nothing at the prompt (stopped there and resumed with
        # `fg`, the block would show the secret as it is pasted), drops a DEBUG trap, a
        # safeguard here: the block starts no program before it asks, so without the drop
        # it still works on a pty, and only this pin notices; and turns core dumps off for
        # the block and the programs it starts. After the loop the secret, if there is one,
        # is sent; last, a loop that ended without a secret says that no connection was
        # made, which ends the block with status 0.
        lines = sh_block("read -rs").splitlines()
        self.assertEqual(lines[:13], ["(", FIRST_LINE, SECOND_LINE, *READ_LOOP, ONBOARD_LINE])
        self.assertTrue(lines[-3].startswith("  --settings-json "), lines[-3])
        self.assertEqual(lines[-2:], [NO_SECRET_LINE, ")"])
        self.assertNotIn("!", "\n".join(lines))  # zsh reads ! as a history reference.

    def test_the_readme_says_to_press_return_and_to_paste_the_secret_only_when_asked(self):
        # Pasting the secret at the shell's prompt, before the block asks for it, would show
        # it and keep it in the history.
        text = (ROOT / "README.md").read_text("utf-8")
        start = text.index("For a checkout, the block below")
        end = text.index("\n\n", text.index("```\n\n", start) + 5)  # The paragraph after it.
        after = " ".join(text[start:end].split())
        for pattern in (
            r"Paste the whole block and press Return\.",
            r"Use bash or zsh only: in ksh93, `read -s` saves what it reads to the shell's "
            r"history, and the secret shows as you paste it\.",
            r"When it asks for the App Secret, paste the secret and press Return",
            r"Never paste the secret before the block asks for it",
            r"At the prompt, Control-Z does nothing and Control-C cancels\.",
            r"bash 3\.2 runs a block that ends in a line break as soon as it is pasted",
            r"zsh[^.]*waits for Return",
            r"parentheses make the shell read the whole block before it runs any of it",
            r"subshell, so the secret is gone[^.]*Control-C",
            r"Control-D at the prompt ends the block without creating the connection, also "
            r"after a secret pasted without Return \(twice in bash\)",
        ):
            with self.subTest(pattern=pattern):
                self.assertRegex(after, pattern)

    def test_the_readme_says_what_the_first_two_lines_do_in_the_block(self):
        # The paragraph after the one that follows the block explains the two lines inside
        # the parentheses, which act in the block only, not in the user's own shell.
        paragraphs = (ROOT / "README.md").read_text("utf-8").split("\n\n")
        [at] = [i for i, part in enumerate(paragraphs) if "read -rs LARK_APP_SECRET" in part]
        paragraph = " ".join(paragraphs[at + 2].split())
        self.assertTrue(
            paragraph.startswith(
                "Inside the parentheses, the first two lines act in the block only."
            ),
            paragraph,
        )
        for phrase in (
            f"`{FIRST_LINE}`", "traces its commands", "exports every variable", "`branespace`",
            "drops any variable of the same name", f"`{SECOND_LINE}`",
            "turns off job control in the block", "`POSIX_JOBS`", "refuse the trap",
            "makes Control-Z do nothing while the block waits", "`fg`",
            "drops a DEBUG trap that the block inherited", "`set -T`", "`extdebug`",
            "In bash 5.1 and 5.2,", "is a safeguard", "`ulimit -c 0` turns off core dumps",
            "`ulimit -c unlimited`", "Control-\\ while the connection is created",
            "a core dump holding the secret", "a `core` file in the current folder on Linux",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, paragraph)

    def test_the_readme_says_what_the_loop_takes_and_when_control_z_works_again(self):
        # The next paragraph explains the check inside the loop, the line that says when
        # no connection was made, and `trap - TSTP` after the loop.
        paragraphs = (ROOT / "README.md").read_text("utf-8").split("\n\n")
        [at] = [i for i, part in enumerate(paragraphs) if "read -rs LARK_APP_SECRET" in part]
        paragraph = " ".join(paragraphs[at + 3].split())
        self.assertTrue(
            paragraph.startswith(
                "Inside the loop, the block checks that what it reads looks like an App "
                "Secret the plugin accepts, "
            ),
            paragraph,
        )
        for phrase in (
            "16 to 128 ASCII letters, digits, `-` or `_`", "asks again", "`fg`",
            "pasted a second time", "none runs in your shell", "listed one by one",
            "bash 3.2", "UTF-8", f'"{NOTHING_MADE}"', "`TMOUT`",
            "paste the block again before the secret",
            "If bash's `TMOUT` ended the wait after you had pasted the secret but before you "
            "pressed Return, the secret is now on your shell's command line, shown: press "
            "Control-C, not Return, to drop it (Control-U would keep it in the shell's kill "
            "ring, from which Control-Y brings it back), then paste the block again.",
            "`trap - TSTP`", "suspends the block", "`fg` resumes it", "zsh would hang",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, paragraph)

    def test_the_readme_names_zsh_s_race_after_fg_and_what_to_do(self):
        # The paragraph after that one: in zsh 5.9 the block's shell now and then spins
        # after `fg`, once `branespace` has finished; Control-C ends it.
        paragraphs = (ROOT / "README.md").read_text("utf-8").split("\n\n")
        [at] = [i for i, part in enumerate(paragraphs) if "read -rs LARK_APP_SECRET" in part]
        paragraph = " ".join(paragraphs[at + 4].split())
        self.assertTrue(
            paragraph.startswith(
                "In zsh 5.9, now and then your shell's prompt does not come back after `fg`"
            ),
            paragraph,
        )
        for phrase in (
            "a race in zsh", "`branespace` still finishes", "whether it created the connection",
            "Control-C then ends the block", "After `bg` instead of `fg`",
            "`jobs` may still show the block running", "`kill %1`",
            '`branespace connections list --home "$BRANESPACE_DEV_HOME"`',
            "a second connection",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, paragraph)

    def test_the_example_settings_are_the_connections_own(self):
        manifest = json.loads((ROOT / "plugin.json").read_text("utf-8"))
        [connection] = manifest["connection_types"]
        self.assertEqual(connection["id"], CONNECTION_TYPE)
        settings = json.loads(SETTINGS)
        self.assertEqual(set(settings), set(connection["settings_schema"]["properties"]))
        self.assertEqual(platform(settings["platform"]), "lark")
        self.assertEqual(settings["app_id"], "APP_ID")  # A placeholder the README names.
        self.assertEqual(app_id("cli_a1b2c3d4"), "cli_a1b2c3d4")
        self.assertEqual(require_app_secret(APP_SECRET), APP_SECRET)

    def follow(
        self, variant: str, ending: str, value: str | None, *, interrupt=False, suspend=False,
        repaste=False, pause=False, sigquit=False, press=b"\r", setup="",
    ):
        shell, options, prelude, expect_bracketed = VARIANTS[variant]
        found = program(shell)
        if found is None:
            self.skipTest(f"{shell} is not installed")
        if expect_bracketed and shell == "bash" and bash_version(found) < (4, 4):
            self.skipTest("bash before 4.4 has no bracketed paste")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        workspace = Workspace(folder.name)
        if interrupt:
            workspace.environment["FAKE_WAITS"] = "1"
        if pause or sigquit:
            workspace.environment["FAKE_PAUSES"] = "1"
        if sigquit:
            # Core dumps allowed, as `ulimit -c unlimited` does, in a folder of their own,
            # where a program that quits first leaves a `core` file (`; :` keeps bash from
            # running sh in place of the subshell, whose report of it goes nowhere), which
            # is then set aside as `sh.core`.
            setup = "; ".join(
                part for part in (
                    setup, "ulimit -c unlimited", "mkdir ~/cwd", "cd ~/cwd",
                    "(sh -c 'kill -QUIT $$'; :) 2>/dev/null", "mv core sh.core",
                ) if part
            )
        prelude = "; ".join(part for part in (prelude, setup) if part)
        kept, epilogue = "unset", ""
        if repaste:
            # The user's shell traces, exports, keeps job control, a DEBUG trap and its own
            # value of the name; a second paste of the block must change none of them.
            prelude = "; ".join(
                part for part in (
                    prelude, "LARK_APP_SECRET=old; set -x -a; trap ': dbg' DEBUG",
                    save_state(workspace.folder / "before"),
                ) if part
            )
            kept, epilogue = "old", save_state(workspace.folder / "after")
        block = sh_block("read -rs").rstrip("\n") + ending
        missed, screen, status, bracketed, early = _paste_on_a_pty(
            [found, *options], workspace.environment, prelude, block, value, interrupt, suspend,
            repaste=repaste, pause=pause, sigquit=sigquit, press=press, kept=kept,
            epilogue=epilogue,
        )
        self.assertEqual(missed, [], screen)
        self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
        if expect_bracketed is not None:
            self.assertEqual(bracketed, expect_bracketed)
        # A shell that ran the block on paste read the Return as an empty line and asked again;
        # `fg`, and each line of the block pasted again, is a wrong secret and asked again.
        extra = int(suspend) + (len(block.splitlines()) if repaste else 0)
        self.assertEqual(len(SHOWN_PROMPT.findall(screen.encode())), early + 1 + extra, screen)
        self.assertIn(f"[{kept}]", screen)
        history = workspace.history.read_text("utf-8", errors="replace")
        self.assertIn("read -rs LARK_APP_SECRET", history)
        return workspace, screen, history, early

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_a_pasted_secret_block_keeps_the_secret_off_the_screen_and_out_of_history(self):
        # bash 3.2 (and zsh without bracketed paste) runs a block that ends in a line break
        # at once, so the Return pressed after it reaches the read; zsh with bracketed paste
        # (the macOS default) waits for it. The parentheses and the loop keep the secret
        # out of the shell's prompt either way. Control-Z at the prompt does nothing:
        # stopped there and resumed with `fg`, the block would show the secret as it is
        # pasted. `fg`, typed then, is a wrong secret, and the block asks again. Fake
        # secret only.
        for variant in VARIANTS:
            for ending, suspend in (("\n", False), ("", False), ("\n", True)):
                with self.subTest(variant=variant, ending=ending, control_z=suspend):
                    workspace, screen, history, early = self.follow(
                        variant, ending, APP_SECRET, suspend=suspend
                    )
                    self.assertNotIn(APP_SECRET, screen)
                    self.assertNotIn(APP_SECRET, history)
                    self.assertNotRegex(screen, r"Stopped|suspended")
                    self.assertIn(DONE.decode(), screen)
                    self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                    self.assertEqual(
                        workspace.stdin.read_text("utf-8"), f'{{"app_secret":"{APP_SECRET}"}}'
                    )
                    bracketed = VARIANTS[variant][3]
                    if bracketed or not ending:
                        self.assertEqual(early, 0)  # Nothing runs before Return.
                    elif bracketed is False:
                        self.assertEqual(early, 1)  # Without bracketed paste it runs at once.

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_a_second_paste_at_the_prompt_leaves_the_shell_as_it_was(self):
        # The clipboard usually still holds the block. Pasted again at the prompt, its lines
        # go to `read` one by one and each is a wrong secret, so none runs in the user's
        # shell: its job control, traps, tracing, exporting and own value of the name stay
        # as they were, and the secret pasted next is the one sent, once. Fake secret only.
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                workspace, screen, history, _ = self.follow(
                    variant, "\n", APP_SECRET, repaste=True
                )
                state = (workspace.folder / "before").read_text("utf-8")
                self.assertLessEqual({"a", "m", "x"}, set(state.split("\n")[0]), state)
                self.assertIn("DEBUG", state)
                self.assertEqual((workspace.folder / "after").read_text("utf-8"), state)
                self.assertNotIn(APP_SECRET, screen)
                self.assertNotIn(APP_SECRET, history)
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertEqual(
                    workspace.stdin.read_text("utf-8"), f'{{"app_secret":"{APP_SECRET}"}}'
                )

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_control_d_or_control_c_at_the_prompt_creates_no_connection(self):
        # Control-C at the prompt cancels. Control-D ends the input there, also after a
        # secret pasted without Return: `read` then returns that secret with a failure, the
        # block empties it and says that no connection was made. (bash's read takes a first
        # Control-D as the end of a line and waits on, so there the steps press it twice.)
        # Fake secret only.
        for variant in ("bash", "zsh, bracketed paste"):
            for value, press in ((None, CONTROL_D), (APP_SECRET, CONTROL_D), (None, CONTROL_C)):
                with self.subTest(variant=variant, secret_pasted=value is not None, press=press):
                    workspace, screen, history, _ = self.follow(variant, "\n", value, press=press)
                    self.assertNotIn(APP_SECRET, screen)
                    self.assertNotIn(APP_SECRET, history)
                    self.assertEqual(workspace.recorded(), [])
                    self.assertFalse(workspace.stdin.exists())
                    self.assertNotIn(DONE.decode(), screen)
                    said = said_nothing_was_made(screen)
                    self.assertEqual(said, 1 if press == CONTROL_D else 0, screen)

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_when_bash_tmout_ends_the_wait_the_block_says_no_connection_was_made(self):
        # bash's TMOUT, which hardened servers often set read-only, is also the default
        # timeout of `read`: the loop then ends without a secret, and the block says so, as
        # a secret pasted after that would go to the shell, shown and kept in its history.
        # TMOUT also ends an idle bash at its own prompt, so the steps go on at once. Fake
        # secret only.
        for variant in ("bash", "bash, bracketed paste"):
            with self.subTest(variant=variant):
                workspace, screen, history, _ = self.follow(
                    variant, "\n", None, press=None, setup="TMOUT=3"
                )
                self.assertEqual(said_nothing_was_made(screen), 1, screen)
                self.assertNotIn(DONE.decode(), screen)
                self.assertEqual(workspace.recorded(), [])
                self.assertFalse(workspace.stdin.exists())

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_control_z_while_the_connection_is_created_stops_the_block_until_fg(self):
        # After the loop, `trap - TSTP` gives Control-Z back: with the trap still set, it did
        # nothing in bash while `branespace` ran, and left zsh's subshell busy until
        # Control-C. The stand-in here is one Python process that ignores Control-Z and
        # waits until `fg` resumes the job, so that only the block's shell stops, and
        # without `trap - TSTP` nothing stops. When a zsh 5.9 subshell and its child both
        # stop, `fg` now and then resumes the subshell first, which then takes the child for
        # stopped and spins without reaping it until Control-C: a race in zsh, which the
        # README names and this test leaves out.
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                workspace, screen, history, _ = self.follow(
                    variant, "\n", APP_SECRET, pause=True
                )
                self.assertRegex(screen, r"Stopped|suspended")
                self.assertEqual(screen.count(DONE.decode()), 1, screen)
                self.assertNotIn(APP_SECRET, screen)
                self.assertNotIn(APP_SECRET, history)
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertEqual(
                    workspace.stdin.read_text("utf-8"), f'{{"app_secret":"{APP_SECRET}"}}'
                )

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_programs_the_block_starts_inherit_no_core_dumps(self):
        # The block's `ulimit -c 0` reaches the programs it starts: with core dumps allowed in
        # the user's shell (`ulimit -c unlimited`, as the shell records), the stand-in must
        # find 0 as the limit it inherited. Without `ulimit -c 0`, or with `trap 'exit 1'
        # QUIT` in its place, which spares only the block's shell, it finds the shell's
        # limit. Unlike the Control-\ test, it needs no particular core_pattern. Fake secret only.
        import resource
        if resource.getrlimit(resource.RLIMIT_CORE)[1] != resource.RLIM_INFINITY:
            self.skipTest("a hard core-dump limit keeps the shell from allowing core dumps")
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                limits = "ulimit -c unlimited; ulimit -c > ~/shell-limit"
                workspace, screen, history, _ = self.follow(variant, "\n", APP_SECRET, setup=limits)
                shell_limit = (workspace.folder / "shell-limit").read_text("utf-8")
                self.assertEqual(shell_limit.split(), ["unlimited"])
                self.assertEqual(workspace.limits.read_text("utf-8").split(), ["0"])
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertNotIn(APP_SECRET, screen)
                self.assertNotIn(APP_SECRET, history)

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_control_backslash_while_the_connection_is_created_leaves_no_core_file(self):
        # With core dumps allowed in the user's shell (`ulimit -c unlimited`), pressing
        # Control-\ while `branespace` runs ends the block, and its shell, which holds the
        # secret, dumped core: where Linux writes core files to the current folder, as with
        # the kernel's default pattern `core`, that left a file with the secret. The block's
        # `ulimit -c 0` turns core dumps off for itself and the programs it starts. The
        # `core` file that a program quitting there first leaves, set aside as `sh.core`,
        # shows that one from the block could be written. The stand-in never dumps core
        # (see FAKE): when it did, it raced the block's shell for the folder's `core`, and
        # bash at times reported "Quit" without "(core dumped)" and left only the
        # stand-in's core, which never holds the secret. The folder must hold no `core` at
        # all, whatever the screen says. Fake secret only.
        import resource
        core_pattern, uses_pid = (
            Path("/proc/sys/kernel", name) for name in ("core_pattern", "core_uses_pid")
        )
        if not core_pattern.exists() or core_pattern.read_text("utf-8").strip() != "core" or (
            uses_pid.exists() and uses_pid.read_text("utf-8").strip() != "0"
        ) or resource.getrlimit(resource.RLIMIT_CORE)[1] != resource.RLIM_INFINITY:
            self.skipTest("this system writes no file named core to the current folder")
        for variant in VARIANTS:
            with self.subTest(variant=variant):
                workspace, screen, history, _ = self.follow(
                    variant, "\n", APP_SECRET, sigquit=True
                )
                here = workspace.folder / "cwd"
                self.assertTrue((here / "sh.core").is_file())
                self.assertNotIn("core dumped", screen)
                self.assertEqual(sorted(path.name for path in here.iterdir()), ["sh.core"])
                # No file in the home folder holds the secret, but the stand-in's record of
                # what it read.
                holding = [
                    str(path.relative_to(workspace.folder))
                    for path in sorted(workspace.folder.rglob("*"))
                    if path.is_file() and path != workspace.stdin
                    and APP_SECRET.encode() in path.read_bytes()
                ]
                self.assertEqual(holding, [])
                self.assertNotIn(DONE.decode(), screen)
                self.assertNotIn(APP_SECRET, screen)
                self.assertNotIn(APP_SECRET, history)
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertEqual(
                    workspace.stdin.read_text("utf-8"), f'{{"app_secret":"{APP_SECRET}"}}'
                )

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_control_c_while_the_connection_is_created_leaves_no_secret_in_the_shell(self):
        # In zsh, Control-C during a brace group skips its `unset`, and the secret stays in
        # the shell; a subshell takes it along however it ends. Fake secret only.
        for variant in ("bash", "zsh, bracketed paste"):
            with self.subTest(variant=variant):
                workspace, screen, history, _ = self.follow(
                    variant, "\n", APP_SECRET, interrupt=True
                )
                self.assertNotIn(APP_SECRET, screen)
                self.assertNotIn(APP_SECRET, history)
                self.assertIn(WAITING.decode(), screen)
                self.assertNotIn(DONE.decode(), screen)
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])

    @unittest.skipUnless(os.name == "posix", "needs a POSIX shell")
    def test_the_loop_asks_again_for_anything_but_a_secret_and_sends_no_partial_one(self):
        # Only what require_app_secret accepts ends the loop: not `fg`, typed after a
        # Control-Z that did nothing, not a line of the block pasted again, not a secret too
        # short or too long or with a character outside the set, such as an arrow key
        # pressed at the hidden prompt (ESC [ D). In a UTF-8 locale, macOS's bash 3.2 would
        # let the accented letter through a range such as `a-z`. Input that ends before
        # Return sends nothing: `read` returns what it read with a failure, and the block
        # empties it and says that no connection was made. Fake secret only.
        wrong = [
            "fg", APP_SECRET[:15], APP_SECRET + "s" * 97, APP_SECRET[:-1] + "+",
            APP_SECRET[:-1] + chr(0xE9), APP_SECRET[:-3] + "\x1b[D",
            *sh_block("read -rs").splitlines(),
        ]
        for value in wrong:
            with self.subTest(value=value):
                self.assertRaises(ValueError, require_app_secret, value)
        prompts = f"{PROMPT}\n" * (len(wrong) + 1)
        nothing = f"\n{NOTHING_MADE}\n"
        for shell in ("bash", "zsh"):
            found = program(shell)
            if found is None:
                continue
            for given, stdout, calls in (
                ("\n".join([*wrong, APP_SECRET, ""]), prompts + f"{DONE.decode()}\n", 1),
                (APP_SECRET, PROMPT + nothing, 0),
                ("fg\n" + APP_SECRET, f"{PROMPT}\n{PROMPT}{nothing}", 0),
            ):
                with (
                    self.subTest(shell=shell, lines=given.count("\n"), calls=calls),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    workspace = Workspace(folder)
                    options = ["--noprofile", "--norc"] if shell == "bash" else ["-f"]
                    done = subprocess.run(
                        [found, *options, "-c", sh_block("read -rs")],
                        env=dict(workspace.environment, LC_ALL="en_US.UTF-8"),
                        input=given.encode("utf-8"),
                        capture_output=True,
                        timeout=30,
                        check=False,
                    )
                    self.assertEqual(done.stdout.decode("utf-8", "replace"), stdout)
                    self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL] * calls)
                    if calls:
                        self.assertEqual(
                            workspace.stdin.read_text("utf-8"),
                            f'{{"app_secret":"{APP_SECRET}"}}',
                        )
                    else:
                        self.assertFalse(workspace.stdin.exists())

    @unittest.skipUnless(os.name == "posix", "needs a POSIX shell")
    def test_without_a_secret_the_block_ends_with_status_0_under_set_eu(self):
        # Input that ends before Return (nothing, a secret, or `fg` and a secret) leaves no
        # secret, so `[ -n ... ] && ...` fails: the line that says no connection was made
        # comes last and ends the block with status 0, as with 1 a shell with `set -e` would
        # close as the block ended. `-u` shows that this ending reads no unset variable,
        # such as the BRANESPACE_ ones that only the onboarding line needs. Fake secret only.
        block = sh_block("read -rs")
        for shell in ("bash", "zsh"):
            found = program(shell)
            if found is None:
                continue
            endings = {"nothing": "", "a secret": APP_SECRET, "fg, a secret": "fg\n" + APP_SECRET}
            for label, given in endings.items():
                with self.subTest(shell=shell, input=label), tempfile.TemporaryDirectory() as home:
                    workspace = Workspace(home)
                    environment = dict(workspace.environment)
                    for name in ("BRANESPACE_DEV_HOME", "BRANESPACE_CORE", "BRANESPACE_PLUGINS"):
                        del environment[name]
                    options = ["--noprofile", "--norc"] if shell == "bash" else ["-f"]
                    done = subprocess.run(
                        [found, *options, "-eu", "-c", block], env=environment, input=given,
                        capture_output=True, text=True, timeout=30, check=False,
                    )
                    self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                    self.assertTrue(done.stdout.endswith(f"\n{NOTHING_MADE}\n"), done.stdout)
                    self.assertEqual(done.stderr, "")
                    self.assertEqual(workspace.recorded(), [])
                    self.assertFalse(workspace.stdin.exists())

    @unittest.skipUnless(os.name == "posix", "needs a POSIX shell")
    def test_the_secret_block_neither_traces_nor_exports_the_secret(self):
        # A user's shell may trace its commands (`set -x`), export every variable (`set -a`)
        # or already export the block's name, as the `env:` reference asks. The block's first
        # line turns tracing and exporting off and drops the name, in the block only: no trace
        # shows the secret, the stand-in gets it on its standard input alone, and the shell
        # keeps its own value. Fake secret only.
        script = (
            "export LARK_APP_SECRET=old\nset -x -a\n" + sh_block("read -rs")
            + "printf '[%s]\\n' \"$LARK_APP_SECRET\"\n"
        )
        for shell in ("bash", "zsh"):
            found = program(shell)
            if found is None:
                continue
            with self.subTest(shell=shell), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                options = ["--noprofile", "--norc"] if shell == "bash" else ["-f"]
                done = subprocess.run(
                    [found, *options, "-c", script],
                    env=workspace.environment,
                    input=APP_SECRET + "\n",
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertNotIn(APP_SECRET, done.stdout + done.stderr)
                self.assertEqual(done.stdout, f"{PROMPT}\n{DONE.decode()}\n[old]\n")
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertEqual(
                    workspace.stdin.read_text("utf-8"), f'{{"app_secret":"{APP_SECRET}"}}'
                )
                environment = workspace.environments.read_text("utf-8")
                self.assertNotRegex(environment, r"(?m)^LARK_APP_SECRET=")
                self.assertNotIn(APP_SECRET, environment)

    @unittest.skipUnless(os.name == "posix", "needs a POSIX shell")
    def test_the_other_commands_pass_exactly_the_documented_arguments(self):
        for shell in ("bash", "zsh"):
            found = program(shell)
            if found is None:
                continue
            for marker, expected in (
                ("branespace plugins install", INSTALL_CALLS),
                ("--secret-refs-json", [ENV_BLOCK_CALL]),
            ):
                with (
                    self.subTest(shell=shell, block=marker),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    workspace = Workspace(folder)
                    options = ["--noprofile", "--norc"] if shell == "bash" else ["-f"]
                    done = subprocess.run(
                        [found, *options, "-c", sh_block(marker)],
                        env=workspace.environment,
                        stdin=subprocess.DEVNULL,
                        capture_output=True,
                        text=True,
                        timeout=30,
                        check=False,
                    )
                    self.assertEqual(done.returncode, 0, done.stderr)
                    self.assertEqual(workspace.recorded(), expected)
                    self.assertFalse(workspace.stdin.exists())


if __name__ == "__main__":
    unittest.main()
