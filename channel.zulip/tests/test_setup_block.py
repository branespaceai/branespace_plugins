"""The README's commands as a person runs them, against a stand-in `branespace`.

The key block is pasted into bash and zsh on a pty that behaves like a terminal:
a paste is wrapped in bracketed-paste markers only while the shell has turned that
mode on, and Return is a carriage return. The steps are the README's own, and one
test also presses Control-C while the stand-in waits. Nothing here starts Core or
contacts a server; the key is a fake.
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
import subprocess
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
# Records each call's arguments, one per line, and the input of a call that reads
# its secret from standard input; with FAKE_WAITS set it then waits, as a slow
# onboarding would, until Control-C.
FAKE = """#!/bin/sh
printf '%s\\n' "$@" -- >> {calls}
case " $* " in *" --secret-values-json-stdin "*) cat > {stdin} ;; esac
if [ -n "$FAKE_WAITS" ]; then echo "fake branespace waits"; sleep 30; fi
echo "fake branespace ran"
"""
DONE = "fake branespace ran"
WAITING = "fake branespace waits"
CONTROL_C = b"\x03"
KEY_PROMPT = "Zulip bot API key (hidden), then Return: "
STEPS = (
    "Paste the block and press Return. When it asks for the key, paste the key and "
    "press Return; nothing is shown."
)
ONLY_WHEN_ASKED = (
    "Paste the key only after the question appears: pasted at the shell prompt or "
    "together with the block, it would be shown on the screen and kept in the shell "
    "history."
)
# zsh -f keeps no history file unless told to; bash writes HISTFILE when it exits.
ZSH_HISTORY = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY"
BRACKETED_ON, BRACKETED_OFF = b"\x1b[?2004h", b"\x1b[?2004l"


def sh_block(marker: str) -> str:
    text = (ROOT / "README.md").read_text("utf-8")
    blocks = re.findall(r"^```sh\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
    [block] = [block for block in blocks if marker in block]
    return block


def shells() -> dict[str, str]:
    """bash (/bin/bash is 3.2 on macOS, without bracketed paste), and zsh where installed."""
    found = {}
    for name in ("bash", "zsh"):
        program = f"/bin/{name}" if os.path.exists(f"/bin/{name}") else shutil.which(name)
        if program:
            found[name] = program
    return found


class Workspace:
    """A home folder with a stand-in `branespace` first on PATH."""

    def __init__(self, folder: str):
        self.folder = Path(folder)
        tools = self.folder / "bin"
        tools.mkdir()
        self.calls, self.stdin = self.folder / "calls", self.folder / "stdin"
        self.history = self.folder / "history"
        fake = tools / "branespace"
        fake.write_text(
            FAKE.format(calls=shlex.quote(str(self.calls)), stdin=shlex.quote(str(self.stdin))),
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


def follow_the_steps(
    argv: list[str], environment: dict, prelude: str, block: str, key: str,
    interrupt: bool = False,
):
    """Do what the README tells the user, in an interactive shell on a pty that acts
    like a terminal: paste the block and press Return; then, once the block asks (its
    prompt ends the screen and `read -s` waits, with ICANON on and ECHO off), paste the
    key and press Return; with `interrupt`, press Control-C once the stand-in waits.
    Then ask the shell whether the key is still set, and exit.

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
            # As a terminal does: a runner that ignores SIGINT (nohup, a background job) would
            # pass that on, and bash would then ignore Control-C.
            signal.signal(signal.SIGINT, signal.SIG_DFL)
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
        os.write(fd, b"\x1b[200~" + data + b"\x1b[201~" if wrapped[-1] else data)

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
        paste(key)
        os.write(fd, b"\r")
        if interrupt:
            if not settle("stand-in waiting", lambda: WAITING.encode() in screen):
                return
            os.write(fd, CONTROL_C)
            if not settle("line editor after Control-C", editing):
                return
        elif not settle(
            "line editor after the block", lambda: DONE.encode() in screen and editing()
        ):
            return
        os.write(fd, b'echo "[${ZULIP_BOT_API_KEY-unset}]"\r')
        if not settle("key check", lambda: b"[unset]\r\n" in screen and editing()):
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
        with contextlib.suppress(ProcessLookupError):
            if missed:
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, wrapped[:1] == [True], screen.decode("utf-8", "replace"), status


class KeyBlockTests(unittest.TestCase):
    def test_the_key_block_is_a_whole_subshell_that_reads_in_a_loop(self):
        lines = sh_block("read -rs").splitlines()
        # Parentheses, not braces: the key ends with the subshell however the block
        # ends, where zsh skips the rest of a brace group (its `unset`) after Control-C.
        # An empty line (the Return after a block bash 3.2 already runs) asks again.
        self.assertEqual(
            lines[:7],
            [
                "(",
                "ZULIP_BOT_API_KEY=",
                'while [ -z "$ZULIP_BOT_API_KEY" ]; do',
                f"  printf '{KEY_PROMPT}'",
                "  read -rs ZULIP_BOT_API_KEY || break",
                "  printf '\\n'",
                "done",
            ],
        )
        self.assertTrue(lines[7].startswith('[ -n "$ZULIP_BOT_API_KEY" ] && printf '))
        self.assertTrue(lines[-2].startswith("  --settings-json "), lines[-2])
        self.assertEqual(lines[-1], ")")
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
        for phrase in (
            "bash 3.2", "zsh (the macOS default)", ONLY_WHEN_ASKED,
            "The parentheses also run the block in a subshell, so the key is gone from the "
            "shell when the block ends, even if you press Control-C while the connection is "
            "being created.",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, after)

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
        found = shells()
        self.assertIn("bash", found)
        variants = [("bash", found["bash"], ["--noprofile", "--norc", "-i"], "", None)]
        if "zsh" in found:
            variants += [
                ("zsh", found["zsh"], ["-f", "-i"], ZSH_HISTORY, True),
                (
                    "zsh without bracketed paste", found["zsh"], ["-f", "-i"],
                    ZSH_HISTORY + "; unset zle_bracketed_paste", False,
                ),
            ]
        block = sh_block("read -rs").rstrip("\n")
        for name, program, options, prelude, expect_bracketed in variants:
            for ending in ("\n", ""):
                with (
                    self.subTest(shell=name, final_line_break=bool(ending)),
                    tempfile.TemporaryDirectory() as folder,
                ):
                    workspace = Workspace(folder)
                    missed, bracketed, screen, status = follow_the_steps(
                        [program, *options], workspace.environment, prelude, block + ending,
                        API_KEY,
                    )
                    self.assertEqual(missed, [], screen)
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
                    if expect_bracketed is not None:
                        self.assertIs(bracketed, expect_bracketed)
                    self.assertNotIn(API_KEY, screen)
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
    def test_control_c_while_the_connection_is_created_leaves_no_key(self):
        # zsh drops the rest of a brace group after Control-C, `unset` included, so the
        # key would stay in the shell; the subshell takes it along however it ends.
        found = shells()
        self.assertIn("bash", found)
        variants = [("bash", found["bash"], ["--noprofile", "--norc", "-i"], "")]
        if "zsh" in found:
            variants += [
                ("zsh", found["zsh"], ["-f", "-i"], ZSH_HISTORY),
                (
                    "zsh without bracketed paste", found["zsh"], ["-f", "-i"],
                    ZSH_HISTORY + "; unset zle_bracketed_paste",
                ),
            ]
        block = sh_block("read -rs")
        for name, program, options, prelude in variants:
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
    def test_without_a_key_nothing_runs(self):
        block = sh_block("read -rs")
        for shell, program in shells().items():
            with self.subTest(shell=shell), tempfile.TemporaryDirectory() as folder:
                workspace = Workspace(folder)
                options = ["--noprofile", "--norc"] if shell == "bash" else ["-f"]
                done = subprocess.run(
                    [program, *options, "-c", block],
                    env=workspace.environment,
                    stdin=subprocess.DEVNULL,
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                self.assertEqual(workspace.recorded(), [], done.stdout + done.stderr)
                self.assertFalse(workspace.stdin.exists())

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
