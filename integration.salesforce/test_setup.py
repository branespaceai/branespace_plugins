"""The README's terminal block that stores the Salesforce External Client App's consumer secret.

Pasted as the README says, in bash 3.2 or zsh, with or without bracketed paste, it keeps the
secret off the screen and out of the shell history and hands it to `branespace` on standard
input. A stand-in for `branespace` records what it receives; nothing here runs Core or contacts
Salesforce, and the secret is fake."""

from __future__ import annotations

import contextlib
import os
import re
import select
import shlex
import shutil
import signal
import subprocess
import tempfile
import time
import unittest
from collections.abc import Callable
from pathlib import Path

README = Path(__file__).resolve().with_name("README.md")

# What the secret lines show when they wait for the secret.
SECRET_PROMPT = "Salesforce consumer secret (hidden), then Return: "
ONBOARD_LINE = (
    '[ -n "$SALESFORCE_CONSUMER_SECRET" ] && '
    'printf \'{"client_secret":"%s"}\' "$SALESFORCE_CONSUMER_SECRET" | '
    '"$BRANESPACE_CORE/.venv/bin/branespace" connections onboard '
    "--connection-type-id ai.branespace.integration.salesforce.mcp "
    "--display-name Salesforce "
    "--settings-json "
    '\'{"endpoint":"https://api.salesforce.com/platform/mcp/v1/platform/sobject-reads"}\' '
    '--secret-values-json-stdin --home "$BRANESPACE_HOME" "${ROOTS[@]}"'
)
# Written in one block, in this order. The parentheses make the shell read the whole pasted block
# before it runs any line, so `read -rs` waits for the secret even in a shell that runs pasted lines
# one at a time (macOS's bash 3.2), and make the block a subshell, so the secret ends with it
# however it ends. Its first line turns off tracing and exporting and drops the name, for the block
# only. Its second turns off job control in the block and makes it ignore Control-Z: stopped at the
# prompt and resumed with `fg`, it would show the secret as it is pasted, and with job control on,
# as zsh with POSIX_JOBS leaves it, zsh would refuse the trap. It also drops a DEBUG trap inherited
# from a bash with functrace or extdebug, which in bash 5.1 and 5.2 can give the terminal back to
# the user's shell partway through a block, for example after two outside commands (none comes
# before the read here, so the line is a safeguard). The secret is read in a loop that shows its
# prompt and asks again after an empty line, so the Return that the user presses after pasting the
# block is harmless whether or not the shell is already running it. The shell's own printf hands the
# secret to `branespace` on standard input, so it is in no command line, no history and no other
# process's argv. `branespace` runs only when a secret was entered, so Control-D at the prompt calls
# nothing.
SECRET_LINES = (
    "(",
    "set +x +a; unset SALESFORCE_CONSUMER_SECRET",
    "set +m; trap '' TSTP; trap - DEBUG",
    'SALESFORCE_CONSUMER_SECRET=; while [ -z "$SALESFORCE_CONSUMER_SECRET" ]; do '
    f"printf '{SECRET_PROMPT}'; "
    "read -rs SALESFORCE_CONSUMER_SECRET || break; printf '\\n'; done",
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
CONTROL_C = b"\x03"
CONTROL_Z = b"\x1a"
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
    interrupt: bool = False,
    suspend: bool = False,
) -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the secret and press Return,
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
        # If Control-Z stopped the block, the shell's prompt is back and the user types fg.
        if suspend and not (
            send("Control-Z", CONTROL_Z)
            and settle("after Control-Z", lambda: True)
            and (asked() or (send("type fg", b"fg\r") and settle("after fg", lambda: True)))
        ):
            return
        if not paste("paste the secret", value):
            return
        if not send(
            "Control-C" if interrupt else "Return after the secret",
            CONTROL_C if interrupt else b"\r",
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
        with contextlib.suppress(ProcessLookupError):
            if missed:
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, screen.decode("utf-8", "replace"), status


def _pty_variants(case: unittest.TestCase) -> dict[str, tuple[str, list[str], str]]:
    """bash without bracketed paste, as macOS's bash 3.2 runs, also with a DEBUG trap under set -T
    or extdebug; where installed, zsh with and without bracketed paste and zsh with POSIX_JOBS,
    which leaves job control on in the block; each starting from umask 022 and with ROOTS set as
    step 2 sets it."""
    history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY; umask 022"
    shells = _shells()
    case.assertIn("bash", shells)
    # bash 5 turns bracketed paste on; off, it runs pasted lines one at a time as macOS's bash
    # 3.2 does, which ignores the setting.
    bash_prelude = "umask 022; bind 'set enable-bracketed-paste off' 2>/dev/null; " + _STEP_2
    variants = {"bash": ("bash", ["--noprofile", "--norc", "-i"], bash_prelude)}
    # functrace or extdebug with a DEBUG trap, as bash-preexec can set them: the block inherits the
    # trap, which in bash 5.1 and 5.2 can give the terminal back to the shell partway through a
    # block, for example after two outside commands; this block asks before it runs any, so these
    # variants pass without the line too.
    for name, option in (("functrace", "set -T"), ("extdebug", "shopt -s extdebug")):
        variants[f"bash, {name} and a DEBUG trap"] = (
            "bash",
            ["--noprofile", "--norc", "-i"],
            f"{bash_prelude}; {option}; trap ': dbg' DEBUG",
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
        # `trap - DEBUG` then drops an inherited DEBUG trap: under functrace or extdebug, bash would
        # run it in the block, where bash 5.1 and 5.2 can give the terminal back to the user's
        # shell. Only this pin guards the line here.
        self.assertEqual(SECRET_LINES[2], "set +m; trap '' TSTP; trap - DEBUG")
        # The loop names what it waits for, says that nothing will show, and asks again after an
        # empty line, such as the Return pressed after a block that bash 3.2 is already running.
        self.assertEqual(
            SECRET_LINES[3],
            (
                'SALESFORCE_CONSUMER_SECRET=; while [ -z "$SALESFORCE_CONSUMER_SECRET" ]; '
                "do printf 'Salesforce consumer secret (hidden), then Return: '; "
                "read -rs SALESFORCE_CONSUMER_SECRET || break; printf '\\n'; done"
            ),
        )
        # Nothing runs without a secret: Control-D at the prompt ends the loop with an empty one.
        # printf is a shell builtin in zsh and bash, so the secret reaches no program's argv; it
        # goes to `branespace` on standard input, as the JSON object that Core reads there.
        words = shlex.split(ONBOARD_LINE)
        self.assertEqual(
            words[:10],
            [
                "[",
                "-n",
                "$SALESFORCE_CONSUMER_SECRET",
                "]",
                "&&",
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
            "`set +m; trap '' TSTP; trap - DEBUG`",
            "`POSIX_JOBS`",
            "`functrace`",
            "`extdebug`",
            "Control-Z",
            "Control-D",
        ):
            self.assertIn(fact, after)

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
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            for breaks, ending, suspend in (
                ("\n", "\n", False),
                ("\n", "", False),
                ("\r", "\r", False),
                ("\r", "", False),
                ("\n", "\n", True),
            ):
                label = (name, repr(breaks), repr(ending), "Control-Z" if suspend else "")
                with tempfile.TemporaryDirectory() as home:
                    tools = _fake_core(home)
                    missed, screen, status = _paste_on_a_pty(
                        [shells[shell][0], *options],
                        _terminal(home),
                        prelude,
                        breaks.join(SECRET_LINES) + ending,
                        _SECRET,
                        suspend=suspend,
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

    @_POSIX_ONLY
    def test_control_c_after_pasting_the_secret_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted secret, and the subshell
        # ends before `branespace` runs. bash and zsh skip the rest of a brace group after
        # Control-C, so braces would have left an empty SALESFORCE_CONSUMER_SECRET set.
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                tools = _fake_core(home)
                missed, screen, status = _paste_on_a_pty(
                    [shells[shell][0], *options],
                    _terminal(home),
                    prelude,
                    "\n".join(SECRET_LINES) + "\n",
                    _SECRET,
                    interrupt=True,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertIn(CLEAN, screen, name)
                self.assertNotIn(_SECRET, screen, name)
                self.assertNotIn(
                    _SECRET,
                    Path(home, "history").read_text(encoding="utf-8", errors="replace"),
                    name,
                )
                self.assertFalse((tools / "stdin").exists(), name)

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
    def test_end_of_input_at_the_prompt_ends_the_block_without_branespace(self) -> None:
        # Control-D at the prompt ends the loop with an empty secret, and `branespace` runs only
        # when a secret was entered, so nothing is called. Without `|| break` the loop would ask
        # forever.
        for shell, command in _shells().items():
            with tempfile.TemporaryDirectory() as home:
                tools = _fake_core(home)
                try:
                    result = _run(command, "\n".join(SECRET_LINES), "", home)
                except subprocess.TimeoutExpired:
                    self.fail(f"{shell}: the block never ended")
                self.assertEqual((result.stdout, result.stderr), (SECRET_PROMPT, ""), shell)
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
