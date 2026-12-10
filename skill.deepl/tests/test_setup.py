"""The user's terminal lines, the key files and the setup steps in setup.md and README.md."""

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
import time
import unittest
from collections.abc import Callable
from pathlib import Path

from tests.policy import classify, key_file_of
from tests.support import (
    CHECK_LINES,
    CONFIG_HOME,
    DOCUMENTS,
    ENV_LINE,
    HOSTS,
    INSTALL_LINES,
    KEY_LINES,
    KEY_PROMPT,
    PREFIX,
    README_MD,
    REMOVE_LINE,
    SETUP_MD,
    USER_TERMINAL_LINES,
    fenced_blocks,
    normalized,
    prose,
    read_text,
    section,
    sh_lines,
)

# Fake keys only, never DeepL's shapes: the routing depends on the suffix and the characters.
_ROUTED = {
    "test-free-key:fx": "free.curl",
    "  test-free-key-2:fx  ": "free.curl",
    "Test-Paid-Key-0123": "pro.curl",
    "test-admin-key:adm": None,
    "test:fx:fx": None,
    "test-key:FX": None,
    "": None,
    "test key:fx": None,
    'test"key': None,
    "test\\key": None,
    "test$key": None,
    "test/key:fx": None,
    # Letters outside A to Z, which a range such as A-Z matches in macOS's bash 3.2 under a
    # UTF-8 locale.
    "test-k\u00e9y:fx": None,
    "Stra\u00dfe-Key": None,
    "test-\uff41-key": None,
}


def _setup_message(path: Path) -> list[str]:
    return [
        block for block in fenced_blocks(read_text(path), "text") if block.startswith("DeepL setup")
    ]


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


def _shells() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name)
        if program:
            shells[name] = [program, *options]
    return shells


_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# The line the key lines print last, as the terminal shows it; not the block's own echo, which
# holds `%s` in its place.
_REPORTED = re.compile(rb"DeepL key file: (?!%s)[^\r\n]*\r\n")
CONTROL_C = b"\x03"
# Typed after the block: what the shell still holds. Its output, unlike its echo, has no %s.
CHECK = 'printf \'CHECK:[%s][%s][%s]\\n\' "${DEEPL_KEY-unset}" "${DEEPL_FILE-unset}" "$(umask -S)"'
_CHECKED = re.compile(rb"CHECK:\[(?!%s)[^\r\n]*\r\n")
CLEAN = "CHECK:[unset][unset][u=rwx,g=rx,o=rx]"


def _paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                    value: str, interrupt: bool = False) -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the key and press Return, or
    press Control-C instead of Return if `interrupt`; then type CHECK, and exit.

    Like a real terminal, the pty wraps a paste in bracketed-paste markers only while the shell
    has turned that mode on, Return sends CR, and input goes out a little at a time while the
    screen is read. Each step waits until the shell has printed nothing for a moment and the tty
    or the screen shows the state it needs; the deadline only ends a test that would otherwise
    hang. Returns the steps that never came, everything the screen showed and the shell's wait
    status. Adapted from skill.trello's tests/test_setup.py."""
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
    """What the key lines print after their prompts: the line naming the file written."""
    if not stdout.startswith(KEY_PROMPT):
        return stdout
    return stdout.rsplit(KEY_PROMPT, 1)[1].removeprefix("\n")


class UserTerminalTests(unittest.TestCase):
    def test_a_pasted_key_block_keeps_the_key_off_the_screen_and_out_of_history(self) -> None:
        # The setup says: paste the block and press Return, then paste the key when asked. A
        # pasted block behaves differently per shell: bash 3.2 (and zsh without bracketed
        # paste) runs a block that ends in a line break at once, so that Return reaches the
        # read, while zsh with bracketed paste (the macOS default) waits for it. The parentheses
        # and the loop that asks again after an empty line keep the key out of the prompt in
        # every case, with or without the block's last line break, and the subshell leaves
        # neither the key nor its umask in the shell. Fake key only.
        key = "test-pasted-key-0123:fx"
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            for ending in ("\n", ""):
                with tempfile.TemporaryDirectory() as home:
                    label = (name, ending)
                    history = Path(home, "history")
                    environment = {
                        "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                        "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                    }
                    missed, screen, status = _paste_on_a_pty(
                        [shells[shell][0], *options], environment, prelude,
                        "\n".join(KEY_LINES) + ending, key,
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertNotIn(key, screen, label)
                    self.assertIn("DeepL key file: free.curl", screen, label)
                    self.assertIn(CLEAN, screen, label)
                    self.assertTrue(history.exists(), label)
                    recorded = history.read_text(encoding="utf-8", errors="replace")
                    self.assertIn("read -rs DEEPL_KEY", recorded, label)
                    self.assertNotIn(key, recorded, label)
                    self.assertEqual(
                        Path(home, ".config", "brane-deepl", "free.curl").read_text(
                            encoding="utf-8"),
                        f'header = "Authorization: DeepL-Auth-Key {key}"\n',
                        label,
                    )

    def test_control_c_after_pasting_the_key_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted key, and the subshell ends.
        # zsh skips the rest of a brace group after Control-C, so braces would have left the
        # umask changed and an empty DEEPL_KEY set. Fake key only.
        key = "test-pasted-key-0123:fx"
        shells = _shells()
        for name, (shell, options, prelude) in _pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                history = Path(home, "history")
                environment = {
                    "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                }
                missed, screen, status = _paste_on_a_pty(
                    [shells[shell][0], *options], environment, prelude,
                    "\n".join(KEY_LINES) + "\n", key, interrupt=True,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertIn(CLEAN, screen, name)
                self.assertNotIn(key, screen, name)
                self.assertNotIn(key, history.read_text(encoding="utf-8", errors="replace"), name)
                self.assertEqual(list(Path(home, ".config", "brane-deepl").iterdir()), [], name)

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
                    r"(^| )-[kvoLHdFX]( |$)|--insecure|--trace|--data|DEEPL_AUTH_KEY|\becho\b"
                    r"|\bexport\b|\bsudo\b|\bcat\b|history|\bset -x\b",
                    (path.name, line),
                )

    def test_key_is_read_hidden_routed_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        # The parentheses make a shell read the whole pasted block before `read -rs` runs, and make
        # it a subshell whose first line turns off tracing and exporting and drops the names.
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset DEEPL_KEY DEEPL_FILE")
        self.assertEqual(
            KEY_LINES[2:6],
            (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}", "umask 077",
             f'DEEPL_KEY=; while [ -z "$DEEPL_KEY" ]; do printf \'{KEY_PROMPT}\'; '
             "read -rs DEEPL_KEY || break; printf '\\n'; done"),
        )
        # printf is a shell builtin in zsh and bash, so the key reaches no program's argv, and
        # the file holds exactly the one header line that curl reads with -K.
        words = shlex.split(KEY_LINES[7])
        # `rm -f` first removes an old file or a link in its place, so nothing is written through
        # a link; `>|` writes even under noclobber; a failure clears the name it reports.
        self.assertEqual(
            words[:11],
            ["[", "-n", "$DEEPL_FILE", "]", "&&", "rm", "-f", f"{CONFIG_HOME}/$DEEPL_FILE", "&&",
             "printf", 'header = "Authorization: DeepL-Auth-Key %s"\\n'],
        )
        self.assertEqual(words[11:14], ["$DEEPL_KEY", ">|", f"{CONFIG_HOME}/$DEEPL_FILE"])
        self.assertEqual(words[-2:], ["||", "DEEPL_FILE="])
        # No `unset` at the end: the key ends with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "DEEPL_KEY" in line],
                         [line for line in KEY_LINES if "DEEPL_KEY" in line] * 2)

    def test_key_lines_neither_trace_nor_export_the_key(self) -> None:
        # A user's shell may trace commands (`set -x`), export every variable (`set -a`) or
        # already export the block's names. The first line turns tracing and exporting off and
        # drops the names, for the block only, so no trace shows the key and `mkdir` and `chmod`
        # never receive it. The stand-ins log their environment and run the real commands. Fake
        # key only.
        key = "test-traced-key-0123:fx"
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
                           "export DEEPL_KEY=old DEEPL_FILE=old\n"
                           "set -x -a\n")
                result = subprocess.run(
                    [*command, prelude + "\n".join(KEY_LINES)], input=key + "\n",
                    capture_output=True, text=True, cwd=home, timeout=30, check=False,
                    env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
                )
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertTrue(result.stdout.endswith("DeepL key file: free.curl\n"), shell)
                self.assertNotIn(key, result.stdout + result.stderr, shell)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, shell)  # mkdir, chmod, rm, chmod
                self.assertNotRegex(environments, r"(?m)^DEEPL_(KEY|FILE)=", shell)
                self.assertEqual(
                    Path(home, ".config", "brane-deepl", "free.curl").read_text(encoding="utf-8"),
                    f'header = "Authorization: DeepL-Auth-Key {key}"\n', shell,
                )

    def test_key_lines_route_each_key_to_its_file_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake keys in a temporary home, without the user's
        # startup files; nothing here runs curl or contacts DeepL.
        script = "\n".join(KEY_LINES)
        shells = _shells()
        self.assertIn("bash", shells)
        locales = _locales()
        if sys.platform == "darwin":
            self.assertEqual(len(locales), 2, locales)
        cases = [(shell, locale, key) for shell in shells for locale in locales for key in _ROUTED]
        for shell, locale, key in cases:
            command, expected = shells[shell], _ROUTED[key]
            with tempfile.TemporaryDirectory() as home:
                environment = {
                    "HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale, "LC_ALL": locale
                }
                result = subprocess.run(
                    [*command, script], input=key + "\n", capture_output=True, text=True,
                    env=environment, cwd=home, timeout=30, check=False,
                )
                label = (shell, locale, key)
                self.assertEqual(result.returncode, 0, (label, result.stderr))
                self.assertEqual(result.stderr, "", label)
                folder = Path(home, ".config", "brane-deepl")
                self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, label)
                written = sorted(entry.name for entry in folder.iterdir())
                if key.strip():
                    self.assertNotIn(key.strip(), result.stdout, label)
                self.assertTrue(result.stdout.startswith(KEY_PROMPT), label)
                if expected is None:
                    self.assertEqual(written, [], label)
                    self.assertEqual(
                        _report(result.stdout), "DeepL key file: none; this key was not saved\n",
                        label,
                    )
                    continue
                self.assertEqual(written, [expected], label)
                self.assertEqual(_report(result.stdout), f"DeepL key file: {expected}\n", label)
                key_file = folder / expected
                self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                self.assertEqual(
                    key_file.read_text(encoding="utf-8"),
                    f'header = "Authorization: DeepL-Auth-Key {key.strip()}"\n',
                    label,
                )

    def test_key_lines_replace_a_key_under_noclobber_and_report_a_failed_write(self) -> None:
        # Some users set noclobber in their shell, an old key file may be read-only or a link to a
        # file elsewhere, and a write can fail. None of them may leave an old key in place, write
        # through a link, or end in a report of a file that was not written. Fake keys only.
        script = "\n".join(KEY_LINES)
        for shell, command in _shells().items():
            for key, name, existing in (("test-free-key:fx", "free.curl", "file"),
                                        ("test-free-key:fx", "free.curl", "read-only file"),
                                        ("Test-Paid-Key-0123", "pro.curl", "link"),
                                        ("Test-Paid-Key-0123", "pro.curl", "folder")):
                with tempfile.TemporaryDirectory() as home:
                    folder = Path(home, ".config", "brane-deepl")
                    folder.mkdir(parents=True, mode=0o700)
                    target, elsewhere = folder / name, Path(home, "elsewhere.curl")
                    if existing == "folder":
                        target.mkdir()
                    elif existing == "link":
                        elsewhere.write_text("old\n", encoding="utf-8")
                        target.symlink_to(elsewhere)
                    else:
                        target.write_text("old\n", encoding="utf-8")
                        target.chmod(0o400 if existing == "read-only file" else 0o644)
                    result = subprocess.run(
                        [*command, "set -o noclobber\n" + script], input=key + "\n",
                        capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"},
                        cwd=home, timeout=30, check=False,
                    )
                    label = (shell, existing)
                    self.assertEqual(result.returncode, 0, (label, result.stderr))
                    self.assertNotIn(key, result.stdout + result.stderr, label)
                    if existing != "folder":
                        self.assertEqual(result.stderr, "", label)
                        self.assertEqual(_report(result.stdout), f"DeepL key file: {name}\n", label)
                        self.assertFalse(target.is_symlink(), label)
                        self.assertEqual(
                            target.read_text(encoding="utf-8"),
                            f'header = "Authorization: DeepL-Auth-Key {key}"\n', label,
                        )
                        self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
                        if existing == "link":
                            self.assertEqual(elsewhere.read_text(encoding="utf-8"), "old\n", label)
                    else:
                        self.assertNotEqual(result.stderr, "", label)
                        self.assertEqual(
                            _report(result.stdout), "DeepL key file: none; this key was not saved\n",
                            label,
                        )

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:4], ["env", "|", "grep", "-oiE"])
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        self.assertEqual(
            words[4][2:-2].split("|"),
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_lines_use_the_fixed_prefix_and_the_usage_check(self) -> None:
        self.assertEqual(set(CHECK_LINES), set(HOSTS))
        for key_file, line in CHECK_LINES.items():
            # zsh reads an unquoted word that starts with `=` as a command lookup.
            self.assertIn(" --proto '=https' --proto-redir '=https' ", line)
            words = shlex.split(line)
            self.assertEqual(words[0], "curl")
            self.assertEqual(tuple(words[1:15]), PREFIX[1:-1])
            self.assertEqual(words[15], f"{CONFIG_HOME}/{key_file}")
            self.assertEqual(words[16:], [HOSTS[key_file] + "v2/usage"])
            config = "/Users/alice" + words[15].removeprefix("~")
            request = ("/usr/bin/curl", *words[1:15], config, *words[16:])
            self.assertEqual(classify(request), "check usage")
            self.assertEqual(key_file_of(request), key_file)
        self.assertEqual(shlex.split(REMOVE_LINE),
                         ["rm", "-f", *(f"{CONFIG_HOME}/{name}" for name in HOSTS)])


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Create a dedicated DeepL API key", "3. Check the environment",
             "4. Save the key in a curl configuration file", "5. Check it",
             "6. Tell the Agent the paths", "7. First live use"],
        )
        self.assertIn("\n## Removing access\n", setup)
        self.assertIn("\n### Removing access\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))

    def test_both_state_the_same_setup_facts(self) -> None:
        # Short facts, not sentences, so that either page's wording can change.
        for path in (README_MD, SETUP_MD):
            text = normalized(prose(read_text(path)))
            for fact in (
                "7.83.0", "without the key", "7.81.0", "Windows PowerShell", "regional hosts",
                "`translate:text`", "`languages:read`", "`usage:read`", "API Developer",
                "key limits (not verified)", "`:fx`", "`:adm`", "full access", "`umask 077`",
                "`read -rs`", "`>|`", "`noclobber`", "`unset`", "`DEEPL_AUTH_KEY`",
                "subshell", "Control-C", "`set +x +a`", "`rm -f`", "symbolic link",
                "`drwx------`", "`-rw-------`", "history reference", "without `~`",
                "without personal data", "Deactivate key",
            ):
                self.assertIn(fact, text, (path.name, fact))
            # DeepL's permissions page names the plans with scoped keys; only key limits are
            # left unclear.
            self.assertNotIn("not verified for free plans", text, path.name)

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        text = prose(read_text(SETUP_MD))
        # Code spans are literal names, such as DeepL's `.../your-account/keys` page.
        self.assertNotRegex(re.sub(r"`[^`]*`", "", text), r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", text)
        self.assertRegex(prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_checks_small_steps(self) -> None:
        steps = section(read_text(SETUP_MD), "## 7. First live use")
        items = [normalized(item) for item in re.split(r"\n[0-9]\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 4)
        phrases = ("a usage check", "a list of the languages for text translation",
                   "one translation of a short sentence without personal data",
                   "a usage check again")
        for item, phrase in zip(items, phrases, strict=True):
            self.assertIn(phrase, item)
        readme = normalized(section(read_text(README_MD), "### 7. First live use"))
        for phrase in phrases:
            self.assertIn(phrase, readme)

    def test_setup_message_names_only_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        self.assertTrue(fields["config"].endswith("/.config/brane-deepl/free.curl"))
        request = (fields["curl"], *PREFIX[1:-1], fields["config"], HOSTS["free.curl"] + "v2/usage")
        self.assertEqual(classify(request), "check usage")
        self.assertNotIn(":fx", message)
        self.assertNotIn("Auth-Key", message)


if __name__ == "__main__":
    unittest.main()
