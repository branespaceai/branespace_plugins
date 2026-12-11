"""The README's commands as a person runs them, against a stand-in `branespace`.

The key block is pasted into bash and zsh on a pty that behaves like a terminal:
a paste is wrapped in bracketed-paste markers only while the shell has turned that
mode on, and Return is a carriage return. The steps are the README's own; other cases
press Control-Z at the block's question and type `fg`, paste the block a second time
there, end there with Control-D or Control-C or let bash's TMOUT end the wait, or
press Control-Z, Control-C or Control-\\ while the stand-in runs. Nothing here starts
Core or contacts a server; the key is a fake.
"""

from __future__ import annotations

import contextlib
import itertools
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

from tests.doubles import API_KEY
from zulip_channel.routing import require_api_key, server_url

ROOT = Path(__file__).parents[1]
PLUGIN = "ai.branespace.channel.zulip"
CONNECTION_TYPE = PLUGIN + ".connection.bot"
SETTINGS = '{"bot_email":"BOT_EMAIL","server_url":"https://your-organization.zulipchat.com"}'
# Spaces in every folder show that the README quotes each variable.
DEV_HOME, CORE, PLUGINS = "/dev home/b s", "/core main", "/plugins repo"
ROOTS = ["--plugin-source-root", CORE + "/plugins", "--plugin-source-root", PLUGINS]
ONBOARD = [
    "connections", "onboard", "--home", DEV_HOME, *ROOTS,
    "--connection-type-id", CONNECTION_TYPE, "--display-name", "Zulip", "--set-default",
]
KEY_BLOCK_CALL = [*ONBOARD, "--secret-values-json-stdin", "--settings-json", SETTINGS]
ENV_BLOCK_CALL = [
    *ONBOARD, "--settings-json", SETTINGS, "--secret-refs-json",
    '{"api_key":"env:ZULIP_BOT_API_KEY"}',
]
INSTALL_CALLS = [
    ["plugins", "install", PLUGIN, "--home", DEV_HOME, *ROOTS],
    ["plugins", "enable", PLUGIN, "--home", DEV_HOME],
    ["plugins", "activate", PLUGIN, "--home", DEV_HOME, *ROOTS],
]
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
DONE = "fake branespace ran"
WAITING = "fake branespace waits"
PAUSING = "fake branespace pauses"
CONTROL_C, CONTROL_D, CONTROL_Z, CONTROL_BACKSLASH = b"\x03", b"\x04", b"\x1a", b"\x1c"
KEY_PROMPT = "Zulip bot API key (hidden), then Return: "
# The block's first two lines, inside the parentheses: no trace, export or old value
# of the key; then no job control, no Control-Z, no inherited DEBUG trap and no core
# dumps.
FIRST_LINES = [
    "set +x +a; unset ZULIP_BOT_API_KEY",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
]
# Inside the loop, anything but what require_api_key accepts, 32 ASCII letters or
# digits, is emptied, so the loop asks again. The characters are listed: in a UTF-8
# locale, macOS's bash 3.2 lets accented letters through a range such as `A-Z`.
LETTERS_AND_DIGITS = string.ascii_uppercase + string.ascii_lowercase + string.digits
KEY_CHECK = [
    f"  case $ZULIP_BOT_API_KEY in *[^{LETTERS_AND_DIGITS}]*) ZULIP_BOT_API_KEY= ;; esac",
    "  [ ${#ZULIP_BOT_API_KEY} -eq 32 ] || ZULIP_BOT_API_KEY=",
]
# A loop that ends without a key, at the end of the input or when bash's TMOUT ends the
# wait, says so: a key pasted after that would go to the shell.
NOTHING_MADE = "No connection was made."
NO_KEY_LINE = f"[ -n \"$ZULIP_BOT_API_KEY\" ] || printf '\\n{NOTHING_MADE}\\n'"
# In ksh93, `read -s` saves the line it reads to the history; its line editor shows it.
SHELLS_ONLY = (
    "The block is for bash and zsh: in ksh93, `read -s` saves what it reads to the "
    "shell's history, and the key shows as you paste it."
)
STEPS = (
    "Paste the block and press Return. When it asks for the key, paste the key and "
    "press Return; nothing is shown. While it asks, Control-Z does nothing and "
    "Control-C cancels."
)
ONLY_WHEN_ASKED = (
    "Paste the key only after the question appears: pasted at the shell prompt or "
    "together with the block, it would be shown on the screen and kept in the shell "
    "history."
)
# zsh -f keeps no history file unless told to; bash writes HISTFILE when it exits.
ZSH_HISTORY = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY"
# bash 5.1 and later turn bracketed paste on; off, bash runs pasted lines one at a time
# as macOS's bash 3.2 does, which has no such setting (bash 4.4 and later have it).
BASH_PASTE_OFF = "bind 'set enable-bracketed-paste off' 2>/dev/null"
BASH_PASTE_ON = "bind 'set enable-bracketed-paste on'"
BRACKETED_ON, BRACKETED_OFF = b"\x1b[?2004h", b"\x1b[?2004l"


def sh_block(marker: str) -> str:
    text = (ROOT / "README.md").read_text("utf-8")
    blocks = re.findall(r"^```sh\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
    [block] = [block for block in blocks if marker in block]
    return block


def said_nothing_was_made(screen: str) -> int:
    """How often the block said that no connection was made, as a line of its own after its
    first question. The pasted block shows both, but between quotes, as its `printf`s."""
    asked = re.search(rf"(?<!'){re.escape(KEY_PROMPT)}(?!')", screen)
    words = rf"(?m)^{re.escape(NOTHING_MADE)}\r$"
    return len(re.findall(words, screen[asked.end():])) if asked else 0


def shells() -> dict[str, str]:
    """bash (/bin/bash is 3.2 on macOS, without bracketed paste), and zsh where installed."""
    found = {}
    for name in ("bash", "zsh"):
        program = f"/bin/{name}" if os.path.exists(f"/bin/{name}") else shutil.which(name)
        if program:
            found[name] = program
    return found


def bash_version(program: str) -> tuple[int, int]:
    done = subprocess.run(
        [program, "--noprofile", "--norc", "-c", 'echo "${BASH_VERSINFO[0]} ${BASH_VERSINFO[1]}"'],
        capture_output=True, text=True, timeout=30, check=True,
    )
    major, minor = done.stdout.split()
    return int(major), int(minor)


def pty_variants(found: dict[str, str]) -> list[tuple[str, str, list[str], str, bool | None]]:
    """bash without bracketed paste, as macOS's bash 3.2 runs; bash with a DEBUG trap that
    its subshells inherit (`set -T` or `extdebug`), with bracketed paste as the bash
    version has it; bash with bracketed paste on, where bash 4.4 or later runs; and, where
    installed, zsh with and without bracketed paste and zsh with POSIX_JOBS, which leaves
    job control on in the block. Each is a name, the program, its options, a prelude, and
    whether the block goes in as a bracketed paste (None: as the bash version decides)."""
    bash, zsh = ["--noprofile", "--norc", "-i"], ["-f", "-i"]
    variants = [
        ("bash", found["bash"], bash, BASH_PASTE_OFF, False),
        ("bash with set -T and a DEBUG trap", found["bash"], bash,
         "set -T; trap ': dbg' DEBUG", None),
        ("bash with extdebug and a DEBUG trap", found["bash"], bash,
         "shopt -s extdebug; trap ': dbg' DEBUG", None),
    ]
    if bash_version(found["bash"]) >= (4, 4):
        variants.append(("bash with bracketed paste", found["bash"], bash, BASH_PASTE_ON, True))
    if "zsh" in found:
        variants += [
            ("zsh", found["zsh"], zsh, ZSH_HISTORY, True),
            ("zsh without bracketed paste", found["zsh"], zsh,
             ZSH_HISTORY + "; unset zle_bracketed_paste", False),
            ("zsh with POSIX_JOBS", found["zsh"], zsh, ZSH_HISTORY + "; setopt POSIX_JOBS", True),
        ]
    return variants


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
                calls=shlex.quote(str(self.calls)), stdin=shlex.quote(str(self.stdin)),
                environments=shlex.quote(str(self.environments)),
                limits=shlex.quote(str(self.limits)),
                python=shlex.quote(sys.executable), pause=PAUSE,
            ),
            "utf-8",
        )
        fake.chmod(0o700)
        self.environment = {
            "HOME": folder, "PATH": f"{tools}:/usr/bin:/bin", "TERM": "xterm-256color",
            "LANG": "C", "PS1": "$ ", "HISTFILE": str(self.history),
            "BRANESPACE_DEV_HOME": DEV_HOME, "BRANESPACE_CORE": CORE,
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


def save_state(path: Path) -> str:
    """A command that writes the shell's options, its traps and its own value of the
    block's name to `path`: what a second paste of the block must leave alone."""
    return (
        '{ echo "$-"; echo "${ZULIP_BOT_API_KEY-unset}"; trap; } > '
        + shlex.quote(str(path)) + " 2>/dev/null"
    )


def follow_the_steps(
    argv: list[str], environment: dict, prelude: str, block: str, key: str | None,
    interrupt: bool = False, suspend: bool = False, *, repaste: bool = False,
    pause: bool = False, sigquit: bool = False, press: bytes | None = b"\r",
    value: str = "unset", epilogue: str = "",
):
    """Do what the README tells the user, in an interactive shell on a pty that acts
    like a terminal: paste the block and press Return; then, once the block asks (its
    prompt ends the screen and `read -s` waits, with ICANON on and ECHO off), paste the
    key and press Return. Then ask the shell for its own value of the block's name, which
    must be `value`, type `epilogue` and exit.

    As a user might, with `suspend` press Control-Z at the question and, as that does
    nothing, type `fg` and Return; with `repaste` paste the block again there; `press`
    Control-D or Control-C instead of Return, after the key or, with no `key`, at once,
    or with `press` None nothing, for bash's TMOUT to end the wait; with `interrupt`
    press Control-C once the stand-in waits; with `pause` press Control-Z while the
    stand-in pauses and type `fg` once the shell says the block stopped; with `sigquit`
    press Control-\\ while it pauses.

    Like a real terminal, the pty wraps a paste in ESC[200~ and ESC[201~ only while
    the shell's last word on bracketed paste was ESC[?2004h, and sends pasted line
    breaks and Return as CR. Each step waits until the shell has printed nothing for a
    moment and the tty or the screen shows the state it needs; the deadline only ends
    a test that would otherwise hang. Returns the steps that never came, whether the
    block went in as a bracketed paste, everything the screen showed and the shell's
    wait status. Adapted from skill.activecampaign's and skill.trello's
    tests/test_setup.py.
    """
    import pty
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # The child becomes the shell.
        try:
            # As a terminal does, start the shell with SIGINT and SIGTSTP at their defaults
            # and unblocked: a runner that ignores SIGINT (nohup, a background job) would pass
            # that on, and bash would then ignore Control-C; and bash (3.2 and 5.2) hands a
            # blocked SIGTSTP on to the block, so Control-Z would not stop one without the trap.
            signal.signal(signal.SIGINT, signal.SIG_DFL)
            signal.signal(signal.SIGTSTP, signal.SIG_DFL)
            signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGINT, signal.SIGTSTP})
            os.execve(argv[0], argv, environment)
        finally:
            os._exit(127)
    screen = bytearray()
    missed: list[str] = []
    wrapped: list[bool] = []

    def read_screen(seconds: float) -> bool:
        """Read what the shell prints within `seconds`; False once it has closed the pty."""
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
            screen.endswith(KEY_PROMPT.encode())
            and bool(modes & termios.ICANON)
            and not modes & termios.ECHO
        )

    def paste(text: str) -> None:
        data = text.replace("\n", "\r").encode()
        wrapped.append(screen.rfind(BRACKETED_ON) > screen.rfind(BRACKETED_OFF))
        if wrapped[-1]:
            data = b"\x1b[200~" + data + b"\x1b[201~"
        # A terminal's input queue holds about 1 KB on macOS, little more than the block:
        # send 256 bytes at a time and read the screen in between.
        for start in range(0, len(data), 256):
            os.write(fd, data[start : start + 256])
            read_screen(0.05)

    def follow() -> None:
        # Each step returns at the first state that never comes.
        if not settle("line editor", editing):
            return
        if prelude:
            os.write(fd, prelude.encode() + b"\r")
            if not settle("line editor after the prelude", editing):
                return
        paste(block)
        if not settle("pasted block", lambda: True):
            return
        os.write(fd, b"\r")
        if not settle("key prompt", asked):
            return
        if suspend:
            # Control-Z does nothing at the question, so the user types fg: a wrong key.
            os.write(fd, CONTROL_Z)
            if not settle("after Control-Z", lambda: True):
                return
            os.write(fd, b"fg\r")
            if not settle("key prompt after fg", asked):
                return
        if repaste:
            # The clipboard still holds the block: each of its lines is a wrong key.
            paste(block)
            if not settle("key prompt after the second paste", asked):
                return
        if key is not None:
            paste(key)
        if press is not None:
            os.write(fd, press)
        if press == CONTROL_D and key is not None:
            # bash's read takes a first Control-D as the end of a line without a line
            # break and waits on; a second ends its input. zsh's read ends at the first.
            if not settle("after Control-D", lambda: True):
                return
            if asked():
                os.write(fd, CONTROL_D)
        if interrupt:
            if not settle("stand-in waiting", lambda: WAITING.encode() in screen):
                return
            os.write(fd, CONTROL_C)
        elif pause or sigquit:
            if not settle("stand-in pausing", lambda: PAUSING.encode() in screen):
                return
            if sigquit:
                os.write(fd, CONTROL_BACKSLASH)
            else:
                os.write(fd, CONTROL_Z)
                if not settle(
                    "block stopped",
                    lambda: re.search(rb"Stopped|suspended", screen) is not None and editing(),
                ):
                    return
                os.write(fd, b"fg\r")
        reported = press != b"\r" or interrupt or sigquit
        if not settle(
            "line editor after the block",
            lambda: editing() and (reported or DONE.encode() in screen),
        ):
            return
        os.write(fd, b'echo "[${ZULIP_BOT_API_KEY-unset}]"\r')
        if not settle(
            "value check", lambda: f"[{value}]\r\n".encode() in screen and editing()
        ):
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
        follow()
    finally:
        if missed:
            # A step that never came may leave a job on the terminal, such as a subshell
            # that keeps the processor busy: end the terminal's foreground group, then
            # the shell.
            with contextlib.suppress(OSError):
                group = os.tcgetpgrp(fd)
                if group > 1 and group != os.getpgrp():
                    os.killpg(group, signal.SIGKILL)
            with contextlib.suppress(ProcessLookupError):
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, wrapped[:1] == [True], screen.decode("utf-8", "replace"), status


class KeyBlockTests(unittest.TestCase):
    def test_the_key_block_is_at_most_1024_bytes(self):
        # Without bracketed paste, bash 3.2 on macOS at times garbled a pasted block past
        # its 1,024th byte: in this batch's review, padded blocks of up to 1,040 bytes were
        # never garbled (96 runs), but 3 of 36 were at 1,064 bytes and 15 of 36 at 1,200.
        # Counted as pasted, with the final line break. Should the block grow past it,
        # shorten wording, such as the words after the loop, never a protective line.
        block = sh_block("read -rs")
        self.assertTrue(block.endswith(")\n"))
        self.assertLessEqual(len(block.encode()), 1024)

    def test_the_key_block_is_a_whole_subshell_that_reads_in_a_loop(self):
        lines = sh_block("read -rs").splitlines()
        # Parentheses, not braces: the key ends with the subshell however the block
        # ends, where zsh skips the rest of a brace group (its `unset`) after Control-C.
        # Its first line turns tracing and exporting off and drops the name; the second,
        # right after it, turns job control off (zsh with POSIX_JOBS would refuse the
        # trap), makes Control-Z do nothing at the prompt (stopped there and resumed with
        # `fg`, the block would show the key as it is pasted), drops a DEBUG trap, a
        # safeguard here: the block starts no program before it asks, so without the drop
        # it still works on a pty, and only this pin notices; and turns core dumps off for
        # the block and the programs it starts. The loop asks again after an empty line
        # (the Return after a block bash 3.2 already runs) and after anything but a key;
        # input that ends without Return leaves the key empty. After the loop, Control-Z
        # works again and the key, if there is one, is sent; last, a loop that ended
        # without a key says that no connection was made, which ends the block with
        # status 0.
        self.assertEqual(
            lines[:12],
            [
                "(",
                *FIRST_LINES,
                "ZULIP_BOT_API_KEY=",
                'while [ -z "$ZULIP_BOT_API_KEY" ]; do',
                f"  printf '{KEY_PROMPT}'",
                "  read -rs ZULIP_BOT_API_KEY || { ZULIP_BOT_API_KEY=; break; }",
                "  printf '\\n'",
                *KEY_CHECK,
                "done",
                "trap - TSTP",
            ],
        )
        self.assertTrue(lines[12].startswith('[ -n "$ZULIP_BOT_API_KEY" ] && printf '))
        self.assertTrue(lines[-3].startswith("  --settings-json "), lines[-3])
        self.assertEqual(lines[-2:], [NO_KEY_LINE, ")"])
        self.assertNotIn("!", "\n".join(lines))  # zsh reads ! as a history reference.

    def test_the_readme_says_to_press_return_and_to_paste_the_key_only_when_asked(self):
        # Pasted at the shell's prompt or together with the block, before the block asks
        # for it, the key would be shown and kept in the history. So the paragraph that
        # leads to the block ends with the steps, and the one after it says why.
        paragraphs = (ROOT / "README.md").read_text("utf-8").split("\n\n")
        [at] = [i for i, part in enumerate(paragraphs) if "read -rs ZULIP_BOT_API_KEY" in part]
        before, after = (" ".join(paragraphs[i].split()) for i in (at - 1, at + 1))
        self.assertTrue(before.endswith(STEPS), before)
        self.assertTrue(
            after.startswith(
                "The parentheses make the shell read the whole block before it runs any of "
                "it, and the loop asks again after an empty line"
            ),
            after,
        )
        self.assertIn(SHELLS_ONLY, before)
        for phrase in (
            "bash 3.2", "zsh (the macOS default)", ONLY_WHEN_ASKED,
            "The parentheses also run the block in a subshell, so the key is gone from the "
            "shell when the block ends, even if you press Control-C while the connection is "
            "being created.",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, after)

    def test_the_readme_says_what_the_first_two_lines_do_in_the_block(self):
        # The paragraph after that one explains the two lines inside the parentheses,
        # which act in the block only, not in the user's own shell.
        paragraphs = (ROOT / "README.md").read_text("utf-8").split("\n\n")
        [at] = [i for i, part in enumerate(paragraphs) if "read -rs ZULIP_BOT_API_KEY" in part]
        text = " ".join(paragraphs[at + 2].split())
        self.assertTrue(
            text.startswith("Inside the parentheses, the first two lines act in the block only."),
            text,
        )
        for phrase in (
            f"`{FIRST_LINES[0]}`", "traces its commands", "exports every variable",
            "`branespace`", "drops any variable of the same name", f"`{FIRST_LINES[1]}`",
            "turns off job control in the block", "`POSIX_JOBS`", "refuse the trap",
            "makes Control-Z do nothing while the block waits", "`fg`",
            "drops a DEBUG trap that the block inherited", "`set -T`", "`extdebug`",
            "In bash 5.1 and 5.2,", "is a safeguard", "`ulimit -c 0` turns off core dumps",
            "`ulimit -c unlimited`", "Control-\\ while the connection is created",
            "a core dump holding the key", "a `core` file in the current folder on Linux",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_the_readme_says_what_the_loop_takes_and_when_control_z_works_again(self):
        # The next paragraph explains the check inside the loop, the line that says when
        # no connection was made, and `trap - TSTP` after the loop.
        paragraphs = (ROOT / "README.md").read_text("utf-8").split("\n\n")
        [at] = [i for i, part in enumerate(paragraphs) if "read -rs ZULIP_BOT_API_KEY" in part]
        text = " ".join(paragraphs[at + 3].split())
        self.assertTrue(
            text.startswith(
                "Inside the loop, the block checks that what it reads looks like a Zulip API "
                "key, "
            ),
            text,
        )
        for phrase in (
            "32 ASCII letters or digits", "asks again", "`fg`", "pasted a second time",
            "none runs in your shell", "listed one by one", "bash 3.2", "UTF-8",
            "Control-D", "nothing is sent", f'"{NOTHING_MADE}"', "`TMOUT`",
            "paste the block again before the key",
            "If bash's `TMOUT` ended the wait after you had pasted the key but before you pressed "
            "Return, the key is now on your shell's command line, shown: press Control-C, not "
            "Return, to drop it (Control-U would keep it in the shell's kill ring, from which "
            "Control-Y brings it back), then paste the block again.",
            "`trap - TSTP`", "suspends the block", "`fg` resumes it", "zsh would hang",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_the_readme_names_zsh_s_race_after_fg_and_what_to_do(self):
        # The paragraph after that one: in zsh 5.9 the block's shell now and then spins
        # after `fg`, once `branespace` has finished; Control-C ends it.
        paragraphs = (ROOT / "README.md").read_text("utf-8").split("\n\n")
        [at] = [i for i, part in enumerate(paragraphs) if "read -rs ZULIP_BOT_API_KEY" in part]
        text = " ".join(paragraphs[at + 4].split())
        self.assertTrue(
            text.startswith(
                "In zsh 5.9, now and then your shell's prompt does not come back after `fg`"
            ),
            text,
        )
        for phrase in (
            "a race in zsh", "`branespace` still finishes", "whether it created the connection",
            "Control-C then ends the block", "After `bg` instead of `fg`",
            "`jobs` may still show the block running", "`kill %1`",
            '`branespace connections list --home "$BRANESPACE_DEV_HOME"`',
            "a second connection",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_the_example_settings_are_the_connections_own(self):
        manifest = json.loads((ROOT / "plugin.json").read_text("utf-8"))
        [connection] = manifest["connection_types"]
        self.assertEqual(connection["id"], CONNECTION_TYPE)
        settings = json.loads(SETTINGS)
        self.assertEqual(set(settings), set(connection["settings_schema"]["properties"]))
        self.assertEqual(server_url(settings["server_url"]), settings["server_url"])
        self.assertEqual(require_api_key(API_KEY), API_KEY)

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_the_key_stays_hidden_however_the_shell_takes_a_paste(self):
        # macOS's bash 3.2 runs a pasted block that ends in a line break at once, so the
        # Return pressed after it reaches `read` as an empty line, which the loop skips.
        # zsh with bracketed paste (the macOS default) holds the block until Return. A
        # block copied without its final line break waits for Return in every shell.
        # Pasted at the prompt instead, the key would be shown and kept in the history.
        # Control-Z at the prompt does nothing: stopped there and resumed with `fg`, the
        # block would show the key as it is pasted. `fg`, typed then, is a wrong key, and
        # the block asks again. With POSIX_JOBS or an inherited DEBUG trap, it still asks.
        found = shells()
        self.assertIn("bash", found)
        block = sh_block("read -rs").rstrip("\n")
        for name, program, options, prelude, expect_bracketed in pty_variants(found):
            for ending, suspend in (("\n", False), ("", False), ("\n", True)):
                with (
                    self.subTest(shell=name, final_line_break=bool(ending), control_z=suspend),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    workspace = Workspace(folder)
                    missed, bracketed, screen, status = follow_the_steps(
                        [program, *options], workspace.environment, prelude, block + ending,
                        API_KEY, suspend=suspend,
                    )
                    self.assertEqual(missed, [], screen)
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
                    if expect_bracketed is not None:
                        self.assertIs(bracketed, expect_bracketed)
                    self.assertNotIn(API_KEY, screen)
                    self.assertNotRegex(screen, r"Stopped|suspended")
                    self.assertIn(DONE, screen)
                    self.assertIn("[unset]", screen)
                    self.assertTrue(workspace.history.exists())
                    history = workspace.history.read_text("utf-8", errors="replace")
                    self.assertNotIn(API_KEY, history)
                    self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                    self.assertEqual(
                        workspace.stdin.read_text("utf-8"), f'{{"api_key":"{API_KEY}"}}'
                    )

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_a_second_paste_at_the_question_leaves_the_shell_as_it_was(self):
        # The clipboard usually still holds the block. Pasted again at the question, its
        # lines go to `read` one by one and each is a wrong key, so none runs in the
        # user's shell: its job control, traps, tracing, exporting and own value of the
        # name stay as they were, and the key pasted next is the one sent, once.
        found = shells()
        self.assertIn("bash", found)
        block = sh_block("read -rs")
        for name, program, options, prelude, _ in pty_variants(found):
            with self.subTest(shell=name), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                before, after = workspace.folder / "before", workspace.folder / "after"
                setup = "; ".join(
                    part for part in (
                        prelude, "ZULIP_BOT_API_KEY=old; set -x -a; trap ': dbg' DEBUG",
                        save_state(before),
                    ) if part
                )
                missed, _, screen, status = follow_the_steps(
                    [program, *options], workspace.environment, setup, block, API_KEY,
                    repaste=True, value="old", epilogue=save_state(after),
                )
                self.assertEqual(missed, [], screen)
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
                state = before.read_text("utf-8")
                self.assertLessEqual({"a", "m", "x"}, set(state.split("\n")[0]), state)
                self.assertIn("DEBUG", state)
                self.assertEqual(after.read_text("utf-8"), state)
                self.assertNotIn(API_KEY, screen)
                history = workspace.history.read_text("utf-8", errors="replace")
                self.assertNotIn(API_KEY, history)
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertEqual(
                    workspace.stdin.read_text("utf-8"), f'{{"api_key":"{API_KEY}"}}'
                )

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_control_d_or_control_c_at_the_question_creates_no_connection(self):
        # Control-C at the question cancels. Control-D ends the input there, also after a
        # key pasted without Return: `read` then returns that key with a failure, the
        # block empties it and says that no connection was made. (bash's read takes a
        # first Control-D as the end of a line and waits on, so there the steps press it
        # twice.)
        found = shells()
        self.assertIn("bash", found)
        block = sh_block("read -rs")
        for name, program, options, prelude, _ in pty_variants(found):
            if name not in ("bash", "zsh"):
                continue
            for key, press in ((None, CONTROL_D), (API_KEY, CONTROL_D), (None, CONTROL_C)):
                with (
                    self.subTest(shell=name, key_pasted=key is not None, press=press),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    workspace = Workspace(folder)
                    missed, _, screen, status = follow_the_steps(
                        [program, *options], workspace.environment, prelude, block, key,
                        press=press,
                    )
                    self.assertEqual(missed, [], screen)
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
                    self.assertNotIn(API_KEY, screen)
                    self.assertNotIn(DONE, screen)
                    said = said_nothing_was_made(screen)
                    self.assertEqual(said, 1 if press == CONTROL_D else 0, screen)
                    self.assertIn("[unset]", screen)
                    self.assertEqual(workspace.recorded(), [])
                    self.assertFalse(workspace.stdin.exists())

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_when_bash_tmout_ends_the_wait_the_block_says_no_connection_was_made(self):
        # bash's TMOUT, which hardened servers often set read-only, is also the default
        # timeout of `read`: the loop then ends without a key, and the block says so, as a
        # key pasted after that would go to the shell, shown and kept in its history.
        # TMOUT also ends an idle bash at its own prompt, so the steps go on at once.
        found = shells()
        self.assertIn("bash", found)
        block = sh_block("read -rs")
        for name, program, options, prelude, _ in pty_variants(found):
            if name not in ("bash", "bash with bracketed paste"):
                continue
            with self.subTest(shell=name), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                missed, _, screen, status = follow_the_steps(
                    [program, *options], workspace.environment, prelude + "; TMOUT=3", block,
                    None, press=None,
                )
                self.assertEqual(missed, [], screen)
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
                self.assertEqual(said_nothing_was_made(screen), 1, screen)
                self.assertNotIn(DONE, screen)
                self.assertIn("[unset]", screen)
                self.assertEqual(workspace.recorded(), [])
                self.assertFalse(workspace.stdin.exists())

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_control_z_while_the_connection_is_created_stops_the_block_until_fg(self):
        # After the loop, `trap - TSTP` gives Control-Z back: with the trap still set, it
        # did nothing in bash while `branespace` ran, and left zsh's subshell busy until
        # Control-C. The stand-in here is one Python process that ignores Control-Z and
        # waits until `fg` resumes the job, so that only the block's shell stops, and
        # without `trap - TSTP` nothing stops. When a zsh 5.9 subshell and its child both
        # stop, `fg` now and then resumes the subshell first, which then takes the child
        # for stopped and spins without reaping it until Control-C: a race in zsh, which
        # the README names and this test leaves out.
        found = shells()
        self.assertIn("bash", found)
        block = sh_block("read -rs")
        for name, program, options, prelude, _ in pty_variants(found):
            with self.subTest(shell=name), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                environment = dict(workspace.environment, FAKE_PAUSES="1")
                missed, _, screen, status = follow_the_steps(
                    [program, *options], environment, prelude, block, API_KEY, pause=True
                )
                self.assertEqual(missed, [], screen)
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
                self.assertRegex(screen, r"Stopped|suspended")
                self.assertEqual(screen.count(DONE), 1, screen)
                self.assertNotIn(API_KEY, screen)
                self.assertIn("[unset]", screen)
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertEqual(
                    workspace.stdin.read_text("utf-8"), f'{{"api_key":"{API_KEY}"}}'
                )

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_programs_the_block_starts_inherit_no_core_dumps(self):
        # The block's `ulimit -c 0` reaches the programs it starts: with core dumps allowed in
        # the user's shell (`ulimit -c unlimited`, as the shell records), the stand-in must
        # find 0 as the limit it inherited. Without `ulimit -c 0`, or with `trap 'exit 1'
        # QUIT` in its place, which spares only the block's shell, it finds the shell's
        # limit. Unlike the Control-\ test, it needs no particular core_pattern.
        import resource
        if resource.getrlimit(resource.RLIMIT_CORE)[1] != resource.RLIM_INFINITY:
            self.skipTest("a hard core-dump limit keeps the shell from allowing core dumps")
        found = shells()
        block = sh_block("read -rs")
        for name, program, options, prelude, _ in pty_variants(found):
            with self.subTest(shell=name), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                limits = "ulimit -c unlimited; ulimit -c > ~/shell-limit"
                setup = "; ".join(part for part in (prelude, limits) if part)
                missed, _, screen, status = follow_the_steps(
                    [program, *options], workspace.environment, setup, block, API_KEY
                )
                self.assertEqual(missed, [], screen)
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
                shell_limit = (workspace.folder / "shell-limit").read_text("utf-8")
                self.assertEqual(shell_limit.split(), ["unlimited"])
                self.assertEqual(workspace.limits.read_text("utf-8").split(), ["0"])
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_control_backslash_while_the_connection_is_created_leaves_no_core_file(self):
        # With core dumps allowed in the user's shell (`ulimit -c unlimited`), pressing
        # Control-\ while `branespace` runs ends the block, and its shell, which holds the
        # key, dumped core: where Linux writes core files to the current folder, as with the
        # kernel's default pattern `core`, that left a file with the key. The block's
        # `ulimit -c 0` turns core dumps off for itself and the programs it starts. First a
        # program that quits in that folder leaves a `core` file there, which shows that one
        # from the block could be written (`; :` keeps bash from running sh in place of the
        # subshell, whose report of it goes nowhere); it is set aside as `sh.core`. The
        # stand-in never dumps core (see FAKE): when it did, it raced the block's shell for
        # the folder's `core`, and bash at times reported "Quit" without "(core dumped)"
        # and left only the stand-in's core, which never holds the key. The folder must
        # hold no `core` at all, whatever the screen says.
        import resource
        core_pattern, uses_pid = (
            Path("/proc/sys/kernel", name) for name in ("core_pattern", "core_uses_pid")
        )
        if not core_pattern.exists() or core_pattern.read_text("utf-8").strip() != "core" or (
            uses_pid.exists() and uses_pid.read_text("utf-8").strip() != "0"
        ) or resource.getrlimit(resource.RLIMIT_CORE)[1] != resource.RLIM_INFINITY:
            self.skipTest("this system writes no file named core to the current folder")
        found = shells()
        self.assertIn("bash", found)
        block = sh_block("read -rs")
        for name, program, options, prelude, _ in pty_variants(found):
            with self.subTest(shell=name), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                setup = "; ".join(
                    part for part in (
                        prelude, "ulimit -c unlimited", "mkdir ~/cwd", "cd ~/cwd",
                        "(sh -c 'kill -QUIT $$'; :) 2>/dev/null", "mv core sh.core",
                    ) if part
                )
                environment = dict(workspace.environment, FAKE_PAUSES="1")
                missed, _, screen, status = follow_the_steps(
                    [program, *options], environment, setup, block, API_KEY, sigquit=True
                )
                self.assertEqual(missed, [], screen)
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
                here = workspace.folder / "cwd"
                self.assertTrue((here / "sh.core").is_file())
                self.assertNotIn("core dumped", screen)
                self.assertEqual(sorted(path.name for path in here.iterdir()), ["sh.core"])
                # No file in the home folder holds the key, but the stand-in's record of
                # what it read.
                holding = [
                    str(path.relative_to(workspace.folder))
                    for path in sorted(workspace.folder.rglob("*"))
                    if path.is_file() and path != workspace.stdin
                    and API_KEY.encode() in path.read_bytes()
                ]
                self.assertEqual(holding, [])
                self.assertNotIn(DONE, screen)
                self.assertNotIn(API_KEY, screen)
                self.assertIn("[unset]", screen)
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertEqual(
                    workspace.stdin.read_text("utf-8"), f'{{"api_key":"{API_KEY}"}}'
                )

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_control_c_while_the_connection_is_created_leaves_no_key(self):
        # zsh drops the rest of a brace group after Control-C, `unset` included, so the
        # key would stay in the shell; the subshell takes it along however it ends.
        found = shells()
        self.assertIn("bash", found)
        block = sh_block("read -rs")
        for name, program, options, prelude, _ in pty_variants(found):
            with self.subTest(shell=name), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                environment = dict(workspace.environment, FAKE_WAITS="1")
                missed, _, screen, status = follow_the_steps(
                    [program, *options], environment, prelude, block, API_KEY, interrupt=True
                )
                self.assertEqual(missed, [], screen)
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
                self.assertNotIn(API_KEY, screen)
                self.assertIn("[unset]", screen)
                self.assertNotIn(DONE, screen)
                history = workspace.history.read_text("utf-8", errors="replace")
                self.assertNotIn(API_KEY, history)
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])

    @unittest.skipUnless(os.name == "posix", "needs a POSIX shell")
    def test_the_loop_asks_again_for_anything_but_a_key(self):
        # Only what require_api_key accepts ends the loop: not `fg`, typed after a
        # Control-Z that did nothing, not a line of the block pasted again, not a key one
        # character short or long or with a character outside the set, such as an arrow
        # key pressed at the hidden prompt (ESC [ D), 32 characters in all. In a UTF-8
        # locale, macOS's bash 3.2 would let the accented letter through a range such as
        # `a-z`.
        wrong = [
            "fg", API_KEY[:-1], API_KEY + "k", API_KEY[:-1] + "-", API_KEY[:-1] + chr(0xE9),
            API_KEY[:29] + "\x1b[D", *sh_block("read -rs").splitlines(),
        ]
        for value in wrong:
            with self.subTest(value=value):
                self.assertRaises(ValueError, require_api_key, value)
        given = "\n".join([*wrong, API_KEY, ""]).encode("utf-8")
        for shell, program in shells().items():
            with self.subTest(shell=shell), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                options = ["--noprofile", "--norc"] if shell == "bash" else ["-f"]
                done = subprocess.run(
                    [program, *options, "-c", sh_block("read -rs")],
                    env=dict(workspace.environment, LC_ALL="en_US.UTF-8"),
                    input=given,
                    capture_output=True,
                    timeout=30,
                    check=False,
                )
                stdout = done.stdout.decode("utf-8", "replace")
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertEqual(stdout, f"{KEY_PROMPT}\n" * (len(wrong) + 1) + f"{DONE}\n")
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertEqual(
                    workspace.stdin.read_text("utf-8"), f'{{"api_key":"{API_KEY}"}}'
                )

    @unittest.skipUnless(os.name == "posix", "needs a POSIX shell")
    def test_without_a_key_nothing_runs(self):
        # Input that ends before Return leaves no key: `read` returns what it read with a
        # failure, and the block empties it before it leaves the loop. Last, it says that
        # no connection was made, which ends it with status 0, also under `set -eu`: with
        # 1, a shell with `set -e` would close as the block ended, and `-u` shows that this
        # ending reads no unset variable, such as the BRANESPACE_ ones that only the
        # onboarding line needs.
        block = sh_block("read -rs")
        for shell, program in shells().items():
            endings = (("nothing", ""), ("a key", API_KEY), ("fg, a key", "fg\n" + API_KEY))
            for (label, given), strict in itertools.product(endings, ([], ["-eu"])):
                with (
                    self.subTest(shell=shell, input=label, options=strict),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    workspace = Workspace(folder)
                    environment = {
                        name: value for name, value in workspace.environment.items()
                        if not (strict and name.startswith("BRANESPACE_"))
                    }
                    options = ["--noprofile", "--norc"] if shell == "bash" else ["-f"]
                    done = subprocess.run(
                        [program, *options, *strict, "-c", block], env=environment, input=given,
                        capture_output=True, text=True, timeout=30, check=False,
                    )
                    self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
                    self.assertEqual(done.stderr, "")
                    self.assertEqual(workspace.recorded(), [])
                    self.assertFalse(workspace.stdin.exists())
                    self.assertNotIn(DONE, done.stdout)
                    self.assertTrue(done.stdout.endswith(f"\n{NOTHING_MADE}\n"), done.stdout)

    @unittest.skipUnless(os.name == "posix", "needs a POSIX shell")
    def test_the_key_block_neither_traces_nor_exports_the_key(self):
        # A user's shell may trace its commands (`set -x`), export every variable (`set -a`)
        # or already export the block's name, as the `env:` reference asks. The block's first
        # line turns tracing and exporting off and drops the name, in the block only: no trace
        # shows the key, the stand-in gets it on its standard input alone, and the shell keeps
        # its own value. Fake key only.
        script = (
            "export ZULIP_BOT_API_KEY=old\nset -x -a\n" + sh_block("read -rs")
            + "printf '[%s]\\n' \"$ZULIP_BOT_API_KEY\"\n"
        )
        for shell, program in shells().items():
            with self.subTest(shell=shell), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                options = ["--noprofile", "--norc"] if shell == "bash" else ["-f"]
                done = subprocess.run(
                    [program, *options, "-c", script],
                    env=workspace.environment,
                    input=API_KEY + "\n",
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertNotIn(API_KEY, done.stdout + done.stderr)
                self.assertEqual(done.stdout, f"{KEY_PROMPT}\n{DONE}\n[old]\n")
                self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                self.assertEqual(
                    workspace.stdin.read_text("utf-8"), f'{{"api_key":"{API_KEY}"}}'
                )
                environment = workspace.environments.read_text("utf-8")
                self.assertNotRegex(environment, r"(?m)^ZULIP_BOT_API_KEY=")
                self.assertNotIn(API_KEY, environment)

    @unittest.skipUnless(os.name == "posix", "needs a POSIX shell")
    def test_the_other_commands_pass_exactly_the_documented_arguments(self):
        for shell, program in shells().items():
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
                        [program, *options, "-c", sh_block(marker)],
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
