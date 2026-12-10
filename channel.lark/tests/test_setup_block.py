"""The README's commands as a person runs them, against a stand-in `branespace`.

The secret block is pasted, as the README says, on a pty that acts like a terminal
(skill.activecampaign's helper): bracketed-paste markers only while the shell has
turned that mode on, Return as CR, and the secret pasted only once the block asks
for it. It runs in bash, in zsh with bracketed paste and in zsh without it, with
and without the block's last line break, and is ended with Control-D at its
prompt or Control-C while the connection is created. Nothing here starts Core or
contacts Lark; the secret is a fake.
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
# The block's first lines, pinned literally: a loop that prompts visibly, reads hidden,
# asks again after an empty line and stops at end of input; then one onboarding call,
# made only with a secret.
PROMPT = "App Secret (hidden), then Return: "
READ_LOOP = (
    'LARK_APP_SECRET=; while [ -z "$LARK_APP_SECRET" ]; do printf '
    f"'{PROMPT}'; read -rs LARK_APP_SECRET || break; printf '\\n'; done"
)
ONBOARD_LINE = (
    '[ -n "$LARK_APP_SECRET" ] && printf \'{"app_secret":"%s"}\' "$LARK_APP_SECRET" | '
    "branespace connections onboard \\"
)
# The prompt as printf shows it; the echoed block has the same text between quotes.
SHOWN_PROMPT = re.compile(rb"(?<!')" + re.escape(PROMPT.encode()) + rb"(?!')")
# Records each call's arguments, one per line, and the input of a call that reads
# its secret from standard input; with FAKE_WAITS set it then waits, as a slow
# onboarding would, until Control-C.
FAKE = """#!/bin/sh
printf '%s\\n' "$@" -- >> {calls}
case " $* " in *" --secret-values-json-stdin "*) cat > {stdin} ;; esac
if [ -n "$FAKE_WAITS" ]; then echo "fake branespace waits"; sleep 30; fi
echo "fake branespace ran"
"""
DONE = b"fake branespace ran"
WAITING = b"fake branespace waits"
CONTROL_C, CONTROL_D = b"\x03", b"\x04"
_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# zsh -f keeps no history file unless told to; bash writes HISTFILE when it exits.
_HISTORY_ON = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY"
VARIANTS = {
    "bash": ("bash", ["--noprofile", "--norc", "-i"], ""),
    "zsh, bracketed paste": ("zsh", ["-f", "-i"], _HISTORY_ON),
    "zsh, no bracketed paste": ("zsh", ["-f", "-i"], _HISTORY_ON + "; unset zle_bracketed_paste"),
}


def sh_block(marker: str) -> str:
    text = (ROOT / "README.md").read_text("utf-8")
    blocks = re.findall(r"^```sh\n(.*?)^```$", text, re.MULTILINE | re.DOTALL)
    [block] = [block for block in blocks if marker in block]
    return block


def program(name: str) -> str | None:
    """/bin/bash is 3.2 on macOS, without bracketed paste; zsh where installed."""
    return f"/bin/{name}" if os.path.exists(f"/bin/{name}") else shutil.which(name)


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
) -> tuple[list[str], str, int, bool, int]:
    """Do what the README tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the secret and press Return,
    or press Control-D when `value` is None; with `interrupt`, press Control-C once the
    stand-in is running; then ask whether the secret is still set, and exit.

    Like a real terminal, the pty wraps a paste in bracketed-paste markers only while the shell
    has turned that mode on, and Return sends CR. Each step waits until the shell has printed
    nothing for a moment and the tty or the screen shows the state it needs; the deadline only
    ends a test that would otherwise hang. Returns the steps that never came, everything the
    screen showed, the shell's wait status, whether the block was pasted in bracketed-paste
    mode, and how often the prompt had shown before Return. Copied from skill.activecampaign's
    tests/test_setup.py, with Control-D, Control-C, those two observations and the unset check
    added."""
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

    def paste(text: str) -> None:
        data = text.encode()
        if bracketed():
            data = b"\x1b[200~" + data + b"\x1b[201~"
        os.write(fd, data)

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
        if value is None:
            os.write(fd, CONTROL_D)
        else:
            paste(value)
            os.write(fd, b"\r")
            if not settle("report", lambda: (WAITING if interrupt else DONE) in screen):
                return
            if interrupt:
                os.write(fd, CONTROL_C)
        if not settle("line editor after the block", editing):
            return
        os.write(fd, b'echo "[${LARK_APP_SECRET-unset}]"\r')
        if not settle("secret unset", lambda: b"[unset]" in screen):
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
        with contextlib.suppress(ProcessLookupError):
            if missed:
                os.kill(pid, signal.SIGKILL)
        status = os.waitpid(pid, 0)[1]
        os.close(fd)
    return missed, screen.decode("utf-8", "replace"), status, seen["bracketed"], seen["early"]


class SecretBlockTests(unittest.TestCase):
    def test_the_secret_block_prompts_and_reads_hidden_in_a_subshell(self):
        # Parentheses, not braces: the secret ends with the subshell however the block
        # ends, where zsh skips the rest of a brace group (its `unset`) after Control-C.
        lines = sh_block("read -rs").splitlines()
        self.assertEqual(lines[:3], ["(", READ_LOOP, ONBOARD_LINE])
        self.assertEqual(lines[-1], ")")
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
            r"When it asks for the App Secret, paste the secret and press Return",
            r"Never paste the secret before the block asks for it",
            r"bash 3\.2 runs a block that ends in a line break as soon as it is pasted",
            r"zsh[^.]*waits for Return",
            r"parentheses make the shell read the whole block before it runs any of it",
            r"subshell, so the secret is gone[^.]*Control-C",
            r"Control-D",
        ):
            with self.subTest(pattern=pattern):
                self.assertRegex(after, pattern)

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

    def follow(self, variant: str, ending: str, value: str | None, *, interrupt=False):
        shell, options, prelude = VARIANTS[variant]
        found = program(shell)
        if found is None:
            self.skipTest(f"{shell} is not installed")
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        workspace = Workspace(folder.name)
        if interrupt:
            workspace.environment["FAKE_WAITS"] = "1"
        block = sh_block("read -rs").rstrip("\n") + ending
        missed, screen, status, bracketed, early = _paste_on_a_pty(
            [found, *options], workspace.environment, prelude, block, value, interrupt
        )
        self.assertEqual(missed, [], screen)
        self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
        if variant.startswith("zsh"):
            self.assertEqual(bracketed, variant == "zsh, bracketed paste")
        # A shell that ran the block on paste read the Return as an empty line and asked again.
        self.assertEqual(len(SHOWN_PROMPT.findall(screen.encode())), early + 1, screen)
        self.assertIn("[unset]", screen)
        history = workspace.history.read_text("utf-8", errors="replace")
        self.assertIn("read -rs LARK_APP_SECRET", history)
        return workspace, screen, history, early

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_a_pasted_secret_block_keeps_the_secret_off_the_screen_and_out_of_history(self):
        # bash 3.2 (and zsh without bracketed paste) runs a block that ends in a line break
        # at once, so the Return pressed after it reaches the read; zsh with bracketed paste
        # (the macOS default) waits for it. The parentheses and the loop keep the secret
        # out of the shell's prompt either way. Fake secret only.
        for variant in VARIANTS:
            for ending in ("\n", ""):
                with self.subTest(variant=variant, ending=ending):
                    workspace, screen, history, early = self.follow(variant, ending, APP_SECRET)
                    self.assertNotIn(APP_SECRET, screen)
                    self.assertNotIn(APP_SECRET, history)
                    self.assertIn(DONE.decode(), screen)
                    self.assertEqual(workspace.recorded(), [KEY_BLOCK_CALL])
                    self.assertEqual(
                        workspace.stdin.read_text("utf-8"), f'{{"app_secret":"{APP_SECRET}"}}'
                    )
                    if variant == "zsh, bracketed paste" or not ending:
                        self.assertEqual(early, 0)  # Nothing runs before Return.
                    elif variant == "bash" and os.uname().sysname == "Darwin":
                        self.assertEqual(early, 1)  # macOS's bash 3.2 runs it at once.

    @unittest.skipUnless(os.name == "posix", "needs a POSIX terminal")
    def test_control_d_at_the_prompt_creates_no_connection(self):
        for variant in ("bash", "zsh, bracketed paste"):
            with self.subTest(variant=variant):
                workspace, screen, _, _ = self.follow(variant, "\n", None)
                self.assertEqual(workspace.recorded(), [])
                self.assertFalse(workspace.stdin.exists())
                self.assertNotIn(DONE.decode(), screen)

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
