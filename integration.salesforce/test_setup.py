"""The README's terminal block that stores the Salesforce External Client App's consumer secret.

Pasted as the README says, in bash 3.2 or zsh, with or without bracketed paste, it keeps the
secret off the screen and out of the shell history and hands it to `branespace` on standard
input. A stand-in for `branespace` records what it receives; nothing here runs Core or contacts
Salesforce, and the secret is fake."""

from __future__ import annotations

import contextlib
import os
import re
import resource
import select
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from collections.abc import Callable
from pathlib import Path

README = Path(__file__).resolve().with_name("README.md")

# What the secret lines show when they wait for the secret.
SECRET_PROMPT = "Salesforce consumer secret (hidden), then Return: "
ONBOARD_LINE = (
    '[ -z "$SALESFORCE_CONSUMER_SECRET" ] || '
    'printf \'{"client_secret":"%s"}\' "$SALESFORCE_CONSUMER_SECRET" | '
    '"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard '
    "--connection-type-id ai.branespace.integration.salesforce.mcp "
    "--display-name Salesforce "
    "--settings-json "
    '\'{"endpoint":"https://api.salesforce.com/platform/mcp/v1/platform/sobject-reads"}\' '
    '--secret-values-json-stdin --home "$BRANESPACE_HOME" "${ROOTS[@]}"'
)
# Characters that a secret never has but a shell command does: the loop empties a value with any of
# them, with a space, a tab or another control character, or with fewer than 16 characters, such as
# `fg`, and asks again. A quote or a backslash would also break the JSON object that hands the
# secret over.
REFUSED_CHARACTERS = "'\"();$|&<>\\`"
SECRET_MIN_LENGTH = 16
# Written in one block, in this order. The parentheses make the shell read the whole pasted block
# before it runs any line, so `read -rs` waits for the secret even in a shell that runs pasted lines
# one at a time (macOS's bash 3.2), and make the block a subshell, so the secret ends with it
# however it ends. Its first line turns off tracing and exporting and drops the name, for the block
# only. Its second turns off job control in the block and makes it ignore Control-Z: stopped at the
# prompt and resumed with `fg`, it would show the secret as it is pasted, and with job control on,
# as zsh with POSIX_JOBS leaves it, zsh would refuse the trap. It also drops a DEBUG trap inherited
# from a bash with functrace or extdebug, which in bash 5.1 and 5.2 can give the terminal back to
# the user's shell partway through a block, for example after two outside commands (none comes
# before the read here, so the line is a safeguard). Its `ulimit -c 0` keeps the block and
# `branespace` from leaving a core file, which would hold the secret. The secret is read in a loop
# that shows its prompt and asks again after an empty line, so the Return that the user presses
# after pasting the block is harmless whether or not the shell is already running it, and after
# anything that cannot be the secret: `fg` typed after Control-Z, or a line of the block pasted a
# second time, would otherwise be sent, and the secret pasted next would run as a command.
# `trap - TSTP` after the loop lets Control-Z stop the block again: under the trap, zsh hung after
# Control-Z while `branespace` ran. The line after it says that nothing was sent if the loop ended
# without a secret. The shell's own printf hands the secret to `branespace` on standard input, so it
# is in no command line, no history and no other process's argv. `branespace` runs only when a
# secret was entered, so Control-D at the prompt calls nothing, and the block then ends with
# status 0, which keeps a shell with errexit open.
SECRET_LINES = (
    "(",
    "set +x +a; unset SALESFORCE_CONSUMER_SECRET",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    'SALESFORCE_CONSUMER_SECRET=; while [ -z "$SALESFORCE_CONSUMER_SECRET" ]; do '
    f"printf '{SECRET_PROMPT}'; "
    "read -rs SALESFORCE_CONSUMER_SECRET || { SALESFORCE_CONSUMER_SECRET=; break; }; "
    "printf '\\n'; "
    'case "$SALESFORCE_CONSUMER_SECRET" in *[[:space:][:cntrl:]'
    + "".join("\\" + c for c in REFUSED_CHARACTERS)
    + "]*) SALESFORCE_CONSUMER_SECRET= ;; "
    + "?" * SECRET_MIN_LENGTH
    + "*) ;; *) SALESFORCE_CONSUMER_SECRET= ;; esac; done",
    "trap - TSTP",
    "[ -n \"$SALESFORCE_CONSUMER_SECRET\" ] || printf '\\nNothing was sent.\\n'",
    ONBOARD_LINE,
    ")",
)
# Run afterwards, in a block of its own, with the connection ID that the secret lines print.
SOURCE_LINE = (
    '"$BRANESPACE_CORE/.venv/bin/branespace" agent-tools remote-sources create '
    "--connection CONNECTION_ID --display-name Salesforce --authentication oauth_bearer "
    '--home "$BRANESPACE_HOME" "${ROOTS[@]}"'
)
# Step 2 sets ROOTS in the user's shell; a subshell keeps it. The stand-in receives the
# documented arguments with ROOTS and BRANESPACE_HOME expanded.
_ROOTS = ("--plugin-source-root", "/core/plugins", "--plugin-source-root", "/plugins")
_STEP_2 = "ROOTS=(" + " ".join(_ROOTS) + ")"
_BRANESPACE_HOME = "/nonexistent/branespace-home"
_ONBOARD_ARGUMENTS = [
    "connections",
    "onboard",
    "--connection-type-id",
    "ai.branespace.integration.salesforce.mcp",
    "--display-name",
    "Salesforce",
    "--settings-json",
    '{"endpoint":"https://api.salesforce.com/platform/mcp/v1/platform/sobject-reads"}',
    "--secret-values-json-stdin",
    "--home",
    _BRANESPACE_HOME,
    *_ROOTS,
]
_PRINTED = "connection_id: connection-1"
# Fake secret only.
_SECRET = "fake-salesforce-secret-" + "0123456789abcdef"
_STDIN = '{"client_secret":"' + _SECRET + '"}'
_ENDED = "\nNothing was sent.\n"  # printed when the loop ends without a secret


def _sh_blocks(text: str) -> list[str]:
    return re.findall(r"^```sh\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)


def _shells() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name)
        if program:
            shells[name] = [program, *options]
    return shells


def _fake_core(home: str) -> Path:
    """A stand-in for Core's `branespace` that adds its arguments, standard input and
    environment to its records, so a second call would show, and prints a connection ID as
    `connections onboard` does."""
    tools = Path(home, "core", ".venv", "bin")
    tools.mkdir(parents=True)
    stand_in = tools / "branespace"
    stand_in.write_text(
        '#!/bin/sh\nhere=$(dirname "$0")\ncat >> "$here/stdin"\n'
        'printf \'%s\\n\' "$@" >> "$here/arguments"\n/usr/bin/env >> "$here/environment"\n'
        f"printf '{_PRINTED}\\n'\n",
        encoding="utf-8",
    )
    stand_in.chmod(0o700)
    return tools


def _environment(home: str) -> dict[str, str]:
    return {
        "HOME": home,
        "PATH": "/usr/bin:/bin",
        "LANG": "C",
        "LC_ALL": "C",
        "BRANESPACE_CORE": str(Path(home, "core")),
        "BRANESPACE_HOME": _BRANESPACE_HOME,
    }


def _run(command: list[str], script: str, typed: str, home: str):
    return subprocess.run(
        [*command, _STEP_2 + "\n" + script],
        input=typed,
        capture_output=True,
        text=True,
        env=_environment(home),
        cwd=home,
        timeout=30,
        check=False,
    )


_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
CONTROL_C, CONTROL_D, CONTROL_Z, CONTROL_BACKSLASH = b"\x03", b"\x04", b"\x1a", b"\x1c"
# Typed after the block: what the shell still holds. Its output, unlike its echo, has no %s.
CHECK = 'printf \'CHECK:[%s][%s]\\n\' "${SALESFORCE_CONSUMER_SECRET-unset}" "$(umask -S)"'
_CHECKED = re.compile(rb"CHECK:\[(?!%s)[^\r\n]*\r\n")
CLEAN = "CHECK:[unset][u=rwx,g=rx,o=rx]"


def _paste_on_a_pty(
    argv: list[str],
    environment: dict[str, str],
    prelude: str,
    block: str,
    value: str,
    before: str = "",
    end: bytes = b"\r",
    stop_at: str = "",
    quit_at: str = "",
) -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the secret and press `end`,
    Return, Control-C or Control-D; then type CHECK, and exit. `before` is typed or pasted at the
    prompt first, such as Control-Z and `fg` or the block once more, after which the block has to
    ask again. With `stop_at`, press Control-Z once the screen shows that text after the secret,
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

    def asked() -> bool:
        modes = termios.tcgetattr(fd)[3]
        return (
            screen.endswith(SECRET_PROMPT.encode())
            and bool(modes & termios.ICANON)
            and not modes & termios.ECHO
        )

    def paste(step: str, text: str) -> bool:
        data = text.encode()
        if screen.rfind(_PASTE_MODE_ON) > screen.rfind(_PASTE_MODE_OFF):
            data = b"\x1b[200~" + data + b"\x1b[201~"
        return send(step, data)

    def follow_the_setup() -> None:
        # Each step returns at the first state that never comes.
        if not settle("line editor", editing):
            return
        if prelude and not (
            send("prelude", prelude.encode() + b"\r")
            and settle("line editor after the prelude", editing)
        ):
            return
        if not (
            paste("paste the block", block)
            and settle("pasted block", lambda: True)
            and send("Return after the block", b"\r")
            and settle("secret prompt", asked)
        ):
            return
        if before and not (
            paste("before the secret", before) and settle("secret prompt again", asked)
        ):
            return
        if not (paste("paste the secret", value) and send("after the secret", end)):
            return
        # bash's read takes a Control-D after a paste as the end of the line, and only a second
        # one as the end of the input; zsh's read ends at the first.
        if end == CONTROL_D and not (
            settle("after Control-D", lambda: True)
            and (not asked() or send("Control-D again", CONTROL_D))
        ):
            return
        if stop_at and not (
            settle(stop_at, lambda: stop_at.encode() in screen)
            and send("Control-Z after the read", CONTROL_Z)
            and settle("line editor after Control-Z", editing)
            and send("type fg", b"fg\r")
        ):
            return
        if quit_at and not (
            settle(quit_at, lambda: quit_at.encode() in screen)
            and send("Control-\\ after the read", CONTROL_BACKSLASH)
        ):
            return
        if not (
            settle("line editor after the block", editing)
            and send("type the check", CHECK.encode() + b"\r")
            and settle("check", lambda: _CHECKED.search(screen) is not None and editing())
            and send("type exit", b"exit\r")
        ):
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


def _pty_variants(case: unittest.TestCase) -> dict[str, tuple[str, list[str], str]]:
    """bash without bracketed paste, as macOS's bash 3.2 runs, also with a DEBUG trap under set -T
    or extdebug, and with it on where bash is 4.4 or later; where installed, zsh with and without
    bracketed paste and zsh with POSIX_JOBS, which leaves job control on in the block; each starting
    from umask 022 and with ROOTS set as step 2 sets it."""
    history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY; umask 022"
    shells = _shells()
    case.assertIn("bash", shells)
    # bash 5 turns bracketed paste on; off, it runs pasted lines one at a time as macOS's bash
    # 3.2 does, which ignores the setting.
    bash_prelude = "umask 022; bind 'set enable-bracketed-paste off' 2>/dev/null; " + _STEP_2
    variants = {"bash": ("bash", ["--noprofile", "--norc", "-i"], bash_prelude)}
    # functrace or extdebug with a DEBUG trap, as bash-preexec can set them: the block inherits the
    # trap (not with extdebug alone in bash 3.2), which in bash 5.1 and 5.2 can give the terminal
    # back to the shell partway through a block, for example after two outside commands; this block
    # asks before it runs any. The trap appends $_ and the secret's variable to ~/dbg, which the
    # paste test checks for the secret: $_ never holds it, as printf runs in a pipeline, but the
    # variable does once read, wherever the block inherits the trap and has not dropped it.
    for name, option in (("functrace", "set -T"), ("extdebug", "shopt -s extdebug")):
        debug = (
            f"{bash_prelude}; {option}; "
            "trap 'echo \"$_ ${SALESFORCE_CONSUMER_SECRET-}\" >>~/dbg' DEBUG"
        )
        variants[f"bash, {name} and a DEBUG trap"] = ("bash", variants["bash"][1], debug)
    # One variant keeps bracketed paste on where bash has it (4.4 and later; default from 5.1).
    version = subprocess.run(
        [shells["bash"][0], "--noprofile", "--norc", "-c", 'echo "${BASH_VERSINFO[@]:0:2}"'],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    if tuple(int(part) for part in version if part.isdigit()) >= (4, 4):
        variants["bash, bracketed paste"] = (
            "bash",
            ["--noprofile", "--norc", "-i"],
            "umask 022; bind 'set enable-bracketed-paste on'; " + _STEP_2,
        )
    if "zsh" in shells:
        variants["zsh, bracketed paste"] = ("zsh", ["-f", "-i"], history_on + "; " + _STEP_2)
        variants["zsh, no bracketed paste"] = (
            "zsh",
            ["-f", "-i"],
            history_on + "; unset zle_bracketed_paste; " + _STEP_2,
        )
        variants["zsh, POSIX_JOBS"] = (
            "zsh",
            ["-f", "-i"],
            history_on + "; setopt POSIX_JOBS; " + _STEP_2,
        )
    return variants


def _terminal(home: str) -> dict[str, str]:
    return {
        **_environment(home),
        "TERM": "xterm-256color",
        "PS1": "$ ",
        "HISTFILE": str(Path(home, "history")),
    }


# The block is for bash and zsh, and the terminal tests need a pseudo-terminal.
_POSIX_ONLY = unittest.skipUnless(os.name == "posix", "needs bash, zsh and a pseudo-terminal")


class SecretLinesTests(unittest.TestCase):
    def test_secret_is_read_hidden_and_handed_over_on_standard_input(self) -> None:
        blocks = _sh_blocks(README.read_text(encoding="utf-8"))
        secret_blocks = [block for block in blocks if "read -rs" in block]
        self.assertEqual(len(secret_blocks), 1)
        self.assertEqual(tuple(secret_blocks[0].splitlines()), SECRET_LINES)
        # The parentheses make a shell read the whole pasted block before `read -rs` runs, and
        # make it a subshell whose first line turns off tracing and exporting and drops the name.
        self.assertEqual((SECRET_LINES[0], SECRET_LINES[-1]), ("(", ")"))
        self.assertEqual(SECRET_LINES[1], "set +x +a; unset SALESFORCE_CONSUMER_SECRET")
        # Its second line makes it ignore Control-Z, which would stop it at the prompt and, after
        # `fg`, leave the terminal echoing the secret as it is pasted. `set +m` comes first: zsh
        # with POSIX_JOBS leaves job control on in the block and would refuse the trap.
        # `trap - DEBUG` then drops a DEBUG trap that the block inherits (see _pty_variants), under
        # which bash 5.1 and 5.2 can give the terminal back to the user's shell; without the line,
        # the paste test finds the secret in the trap's record. `ulimit -c 0` turns off core files,
        # which would hold the secret.
        self.assertEqual(SECRET_LINES[2], "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0")
        # The loop names what it waits for, says that nothing will show, and asks again after an
        # empty line, such as the Return pressed after a block that bash 3.2 is already running, and
        # after anything that cannot be the secret: `fg` typed after Control-Z, or a line of the
        # block pasted once more, would else be sent, and the secret pasted next would run as a
        # command. Control-D empties the secret and ends the loop. The secret's format is not
        # checked: the loop refuses only what a secret never has but a shell command does, which
        # would also break the JSON object (a space or a tab, a quote, a parenthesis, `;`, `$`, `|`,
        # `&`, `<`, `>`, a backslash or a backtick), a control character, such as the Escape that an
        # arrow key sends, and fewer than 16 characters.
        self.assertEqual(
            SECRET_LINES[3],
            (
                'SALESFORCE_CONSUMER_SECRET=; while [ -z "$SALESFORCE_CONSUMER_SECRET" ]; '
                "do printf 'Salesforce consumer secret (hidden), then Return: '; "
                "read -rs SALESFORCE_CONSUMER_SECRET || { SALESFORCE_CONSUMER_SECRET=; break; }; "
                "printf '\\n'; "
                'case "$SALESFORCE_CONSUMER_SECRET" in *[[:space:][:cntrl:]'
                + "".join("\\" + c for c in REFUSED_CHARACTERS)
                + "]*) SALESFORCE_CONSUMER_SECRET= ;; "
                + "?" * SECRET_MIN_LENGTH
                + "*) ;; *) SALESFORCE_CONSUMER_SECRET= ;; esac; done"
            ),
        )
        self.assertEqual((REFUSED_CHARACTERS, SECRET_MIN_LENGTH), ("'\"();$|&<>\\`", 16))
        # No `!` in the block: history expansion in an interactive shell would take it.
        self.assertNotIn("!", "\n".join(SECRET_LINES))
        # Under `trap '' TSTP`, zsh left `branespace` neither stopped nor finished after
        # Control-Z: `trap - TSTP` after the loop lets Control-Z stop the block again.
        # A loop that ends without a secret, after Control-D or once bash's TMOUT has ended the
        # read, says so: after a silent end, the user could paste the secret at the shell's prompt.
        self.assertEqual(
            SECRET_LINES[4:7],
            (
                "trap - TSTP",
                "[ -n \"$SALESFORCE_CONSUMER_SECRET\" ] || printf '\\nNothing was sent.\\n'",
                ONBOARD_LINE,
            ),
        )
        # Nothing runs without a secret: Control-D at the prompt ends the loop with an empty one,
        # and the line then ends with status 0, which keeps a shell with errexit open. printf is a
        # shell builtin in zsh and bash, so the secret reaches no program's argv; it goes to
        # `branespace` on standard input, as the JSON object that Core reads there.
        words = shlex.split(ONBOARD_LINE)
        self.assertEqual(
            words[:10],
            [
                "[",
                "-z",
                "$SALESFORCE_CONSUMER_SECRET",
                "]",
                "||",
                "printf",
                '{"client_secret":"%s"}',
                "$SALESFORCE_CONSUMER_SECRET",
                "|",
                "$BRANESPACE_CORE/.venv/bin/branespace",
            ],
        )
        self.assertEqual(words[10:], [*_ONBOARD_ARGUMENTS[:10], "$BRANESPACE_HOME", "${ROOTS[@]}"])
        # No `unset` at the end: the secret ends with the subshell.
        self.assertEqual(sum("unset" in line for line in SECRET_LINES), 1)
        # The source needs the connection ID that the secret lines print, so it is created in
        # the next block, on its own.
        self.assertEqual(blocks[blocks.index(secret_blocks[0]) + 1], SOURCE_LINE + "\n")
        self.assertEqual(sum(SOURCE_LINE in block for block in blocks), 1)

    def test_readme_says_to_press_return_and_to_paste_the_secret_only_when_asked(self) -> None:
        # Pasting the secret at the shell's prompt, before the block asks for it, would show it
        # and keep it in the history; so the README says to press Return after the block and to
        # wait.
        text = README.read_text(encoding="utf-8")
        start = text.index(ONBOARD_LINE)
        after = " ".join(text[start : text.index("\n\n", text.index("```", start) + 4)].split())
        self.assertIn("Paste the whole block and press Return.", after)
        self.assertIn("When it asks for the secret", after)
        self.assertIn("Never paste the secret before the block asks for it.", after)
        # It also says what the second line and the check before `branespace` are for.
        for fact in (
            "`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`",
            "`POSIX_JOBS`",
            "`functrace`",
            "`extdebug`",
            "Control-Z",
            "Control-D",
            "`fg` typed after Control-Z",
            "a line of the block pasted a second time",
            "fewer than 16 characters",
            "`trap - TSTP` after the loop lets Control-Z stop the block again",
            "`ulimit -c 0` turns off core files for the block",
            "a race in zsh itself",
            'If the block prints "Nothing was sent.", it has ended without a',
            "a bash that sets `TMOUT`",
            'the line after `trap - TSTP` says "Nothing was sent."',
            "refuses a value with a control character",
            "Control-D on an empty line ends it",
            "At the prompt, Control-Z does nothing, and Control-C cancels",
            "Control-C, not Return, to drop it (Control-U would keep it in the shell's",
            "in ksh, `read -rs` would show the secret and save it in the shell history",
            "`bg` instead of `fg`, the block can spin in the background until",
            "`kill` with its job number",
            "pressed Return, the secret is now on",
            "ends with status 0, which keeps a shell with `errexit` on open",
            "the trap has no effect once",
            "naming TSTP, a known limit",
        ):
            self.assertIn(fact, after)

    def test_the_pasted_block_stays_within_1024_bytes(self) -> None:
        # Without bracketed paste, macOS's bash 3.2 now and then garbled a pasted block longer than
        # 1,024 bytes, so the block stays within that.
        self.assertLessEqual(len(("\n".join(SECRET_LINES) + "\n").encode()), 1024)

    @_POSIX_ONLY
    def test_a_pasted_secret_block_keeps_the_secret_off_the_screen_and_out_of_history(self) -> None:
        # The README says: paste the block and press Return, then paste the secret when the block
        # asks for it. A pasted block behaves differently per shell: bash 3.2 (and zsh without
        # bracketed paste) runs a block that ends in a line break at once, so that Return reaches
        # the read, while zsh with bracketed paste (the macOS default) waits for it. The parentheses
        # and the loop that asks again after an empty line keep the secret out of the prompt in
        # every case, with LF or CR line breaks (terminals paste CR) and with or without the last
        # one, and the subshell leaves no secret in the shell. The block ignores Control-Z at the
        # prompt: stopped there and resumed with `fg`, it would show the secret as it is pasted.
        # The last two cases press Control-Z at the prompt and type `fg`, or paste the block once
        # more, before the secret: the loop takes them, refuses them and asks again.
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            for breaks, ending, before in (
                ("\n", "\n", ""),
                ("\n", "", ""),
                ("\r", "\r", ""),
                ("\r", "", ""),
                ("\n", "\n", "\x1afg\r"),
                ("\r", "", "again"),
            ):
                block = breaks.join(SECRET_LINES) + ending
                label = (name, repr(breaks), repr(ending), repr(before))
                with tempfile.TemporaryDirectory() as home:
                    tools = _fake_core(home)
                    missed, screen, status = _paste_on_a_pty(
                        [shells[shell][0], *options],
                        _terminal(home),
                        prelude,
                        block,
                        _SECRET,
                        before=block + "\r" if before == "again" else before,
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertNotIn(_SECRET, screen, label)
                    self.assertNotRegex(screen, r"Stopped|suspended", label)
                    self.assertIn(_PRINTED, screen, label)
                    self.assertIn(CLEAN, screen, label)
                    recorded = Path(home, "history").read_text(encoding="utf-8", errors="replace")
                    self.assertIn("read -rs SALESFORCE_CONSUMER_SECRET", recorded, label)
                    self.assertNotIn(_SECRET, recorded, label)
                    self.assertEqual((tools / "stdin").read_text(encoding="utf-8"), _STDIN, label)
                    self.assertEqual(
                        (tools / "arguments").read_text(encoding="utf-8").splitlines(),
                        _ONBOARD_ARGUMENTS,
                        label,
                    )
                    self.assertNotIn(
                        _SECRET, (tools / "environment").read_text(encoding="utf-8"), label
                    )
                    # No other file holds it, such as ~/dbg (see _pty_variants).
                    self.assertEqual(
                        [
                            path
                            for path in Path(home).rglob("*")
                            if path.is_file() and _SECRET.encode() in path.read_bytes()
                        ],
                        [tools / "stdin"],
                        label,
                    )
                    self.assertEqual(Path(home, "dbg").is_file(), "DEBUG" in name, label)

    @_POSIX_ONLY
    def test_control_c_or_d_after_pasting_the_secret_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted secret, and the subshell
        # ends before `branespace` runs. bash and zsh skip the rest of a brace group after
        # Control-C, so braces would have left an empty SALESFORCE_CONSUMER_SECRET set.
        # Control-D instead of Return ends the read, in bash only at a second Control-D (see
        # _paste_on_a_pty), and the loop drops what was pasted, so nothing is sent either, as
        # the block then says, on a line of its own; the echo of the pasted block shows those
        # words in the middle of a line.
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            for end in (CONTROL_C, CONTROL_D):
                label = (name, repr(end))
                with tempfile.TemporaryDirectory() as home:
                    tools = _fake_core(home)
                    missed, screen, status = _paste_on_a_pty(
                        [shells[shell][0], *options],
                        _terminal(home),
                        prelude,
                        "\n".join(SECRET_LINES) + "\n",
                        _SECRET,
                        end=end,
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertIn(CLEAN, screen, label)
                    self.assertIs(_ENDED.replace("\n", "\r\n") in screen, end == CONTROL_D, label)
                    self.assertNotIn(_SECRET, screen, label)
                    self.assertNotIn(
                        _SECRET,
                        Path(home, "history").read_text(encoding="utf-8", errors="replace"),
                        label,
                    )
                    self.assertFalse((tools / "stdin").exists(), label)

    @_POSIX_ONLY
    def test_control_z_while_branespace_runs_stops_the_block_until_fg(self) -> None:
        # After the loop, `trap - TSTP` lets Control-Z stop the block again: under the trap, zsh
        # left `branespace` neither stopped nor finished. A stand-in that ignores Control-Z, waits
        # for `fg` and then runs the recording one gives the time, and only the block's shell stops
        # (see _waiting_stand_in). Where the hard limit for core files is unlimited, the shell's
        # soft limit is one block, so the stand-in's record shows whether the block's `ulimit -c 0`
        # reached it (macOS starts at 0).
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                tools = _fake_core(home)
                (tools / "branespace").rename(tools / "branespace.sh")
                _waiting_stand_in(tools / "branespace", "/bin/sh", str(tools / "branespace.sh"))
                missed, screen, status = _paste_on_a_pty(
                    [shells[shell][0], *options],
                    _terminal(home),
                    prelude + _RAISE_CORE_LIMIT,
                    "\n".join(SECRET_LINES) + "\n",
                    _SECRET,
                    stop_at=_WAITS,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertRegex(screen, r"Stopped|suspended", name)
                self.assertIn(_PRINTED, screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertNotIn(_SECRET, screen, name)
                self.assertEqual((tools / "stdin").read_text(encoding="utf-8"), _STDIN, name)
                if _RAISE_CORE_LIMIT:
                    self.assertEqual(Path(home, "limit").read_text(encoding="utf-8"), "0", name)

    @_POSIX_ONLY
    def test_control_backslash_while_branespace_runs_leaves_no_core_file(self) -> None:
        # With core files on, Control-\ while `branespace` runs (here a stand-in, see
        # _waiting_stand_in) left a core file holding the secret in the current folder;
        # `ulimit -c 0` prevents it. Runs where core files go there, which a `sh` killed first
        # checks, in a folder of its own (in the home folder, `core` is the fake Core's); in a
        # container, that depends on the Docker host's core_pattern (`core` on Docker Desktop).
        pattern = Path("/proc/sys/kernel/core_pattern")
        if (
            not pattern.exists()
            or re.match(r"\||.*/", pattern.read_text())
            or resource.getrlimit(resource.RLIMIT_CORE)[1] != resource.RLIM_INFINITY
        ):
            self.skipTest("core files do not go to the current folder here")
        on = "; ulimit -c unlimited; mkdir ~/cwd; cd ~/cwd; (sh -c 'kill -QUIT $$'; :) 2>/dev/null"
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                tools = _fake_core(home)
                (tools / "branespace").rename(tools / "branespace.sh")
                _waiting_stand_in(tools / "branespace", "/bin/sh", str(tools / "branespace.sh"))
                missed, screen, _ = _paste_on_a_pty(
                    [shells[shell][0], *options],
                    _terminal(home),
                    prelude + on,
                    "\n".join(SECRET_LINES) + "\n",
                    _SECRET,
                    quit_at=_WAITS,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertNotIn("core dumped", screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertTrue(any(Path(home, "cwd").iterdir()), name)  # the `sh`'s core file
                self.assertFalse((tools / "stdin").exists(), name)
                self.assertFalse(
                    [
                        path
                        for path in Path(home).rglob("*")
                        if path.is_file() and _SECRET.encode() in path.read_bytes()
                    ],
                    name,
                )

    @_POSIX_ONLY
    def test_an_empty_line_makes_the_secret_lines_ask_again(self) -> None:
        # The Return that the user presses after pasting a block that bash 3.2 already runs
        # reaches the read as an empty line: the loop asks again and takes the secret from the
        # next line.
        for shell, command in _shells().items():
            with tempfile.TemporaryDirectory() as home:
                tools = _fake_core(home)
                result = _run(command, "\n".join(SECRET_LINES), "\n" + _SECRET + "\n", home)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertEqual(result.stdout, f"{SECRET_PROMPT}\n" * 2 + _PRINTED + "\n", shell)
                self.assertEqual((tools / "stdin").read_text(encoding="utf-8"), _STDIN, shell)

    @_POSIX_ONLY
    def test_a_read_that_times_out_says_that_nothing_was_sent(self) -> None:
        # bash's TMOUT, if the user's shell sets it, ends a read that waits that many seconds; the
        # loop then ends as after Control-D, and the block says so. The read here waits on a FIFO
        # that the script holds open itself.
        script = 'mkfifo "$HOME/in"; exec 0<>"$HOME/in"; TMOUT=1\n' + "\n".join(SECRET_LINES)
        with tempfile.TemporaryDirectory() as home:
            tools = _fake_core(home)
            result = _run(_shells()["bash"], script, "", home)
            self.assertFalse((tools / "stdin").exists())
        self.assertEqual(
            (result.returncode, result.stdout, result.stderr), (0, f"{SECRET_PROMPT}{_ENDED}", "")
        )

    @_POSIX_ONLY
    def test_secret_lines_send_only_what_can_be_a_secret(self) -> None:
        # `fg`, a line of the block, a value with a space, a tab, another control character or one
        # of REFUSED_CHARACTERS, or one shorter than 16 characters makes the loop ask again, and the
        # end of the input then ends the block without `branespace`, with status 0 under `set -eu`
        # too. Fake values only.
        values = {
            "c" * 16: True,
            "fg": False,
            "c" * 15: False,
            "a b" + "c" * 16: False,
            "a\tb" + "c" * 16: False,
            "a\x1b[Ab" + "c" * 16: False,
            "a\x7fb" + "c" * 16: False,
            **dict.fromkeys(SECRET_LINES, False),
            **{"a" + character + "b" + "c" * 16: False for character in REFUSED_CHARACTERS},
        }
        script = "set -eu\n" + "\n".join(SECRET_LINES)
        for shell, command in _shells().items():
            for value, sent in values.items():
                with tempfile.TemporaryDirectory() as home:
                    tools = _fake_core(home)
                    result = _run(command, script, value + "\n", home)
                    label = (shell, value)
                    self.assertEqual(result.stderr, "", label)
                    if not sent:
                        self.assertEqual(
                            (result.returncode, result.stdout),
                            (0, f"{SECRET_PROMPT}\n{SECRET_PROMPT}{_ENDED}"),
                            label,
                        )
                        self.assertFalse((tools / "stdin").exists(), label)
                        continue
                    self.assertEqual(
                        (result.returncode, result.stdout),
                        (0, f"{SECRET_PROMPT}\n{_PRINTED}\n"),
                        label,
                    )
                    self.assertEqual(
                        (tools / "stdin").read_text(encoding="utf-8"),
                        '{"client_secret":"' + value + '"}',
                        label,
                    )

    @_POSIX_ONLY
    def test_end_of_input_at_the_prompt_ends_the_block_without_branespace(self) -> None:
        # Control-D at the prompt ends the loop with an empty secret, and `branespace` runs only
        # when a secret was entered, so nothing is called. Without the `break` the loop would ask
        # forever. Under `set -eu`, as some users' shells run, the block ends with status 0: 1 would
        # close such a shell.
        for shell, command in _shells().items():
            with tempfile.TemporaryDirectory() as home:
                tools = _fake_core(home)
                try:
                    result = _run(command, "set -eu\n" + "\n".join(SECRET_LINES), "", home)
                except subprocess.TimeoutExpired:
                    self.fail(f"{shell}: the block never ended")
                self.assertEqual(
                    (result.returncode, result.stdout, result.stderr),
                    (0, SECRET_PROMPT + _ENDED, ""),
                    shell,
                )
                self.assertFalse((tools / "stdin").exists(), shell)

    @_POSIX_ONLY
    def test_secret_lines_neither_trace_nor_export_the_secret(self) -> None:
        # A user's shell may trace commands (`set -x`), export every variable (`set -a`) or
        # already export the block's name. The first line turns tracing and exporting off and
        # drops the name, for the block only, so no trace shows the secret and `branespace`
        # never receives it in its environment.
        for shell, command in _shells().items():
            with tempfile.TemporaryDirectory() as home:
                tools = _fake_core(home)
                prelude = "export SALESFORCE_CONSUMER_SECRET=old\nset -x -a\n"
                result = _run(command, prelude + "\n".join(SECRET_LINES), _SECRET + "\n", home)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertNotIn(_SECRET, result.stdout + result.stderr, shell)
                environment = (tools / "environment").read_text(encoding="utf-8")
                self.assertNotRegex(environment, r"(?m)^SALESFORCE_CONSUMER_SECRET=", shell)
                self.assertNotIn(_SECRET, environment, shell)
                self.assertEqual((tools / "stdin").read_text(encoding="utf-8"), _STDIN, shell)


if __name__ == "__main__":
    unittest.main()
