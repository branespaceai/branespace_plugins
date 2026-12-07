"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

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
import tempfile
import time
import unittest
from collections.abc import Callable
from pathlib import Path

from tests.policy import check_api, classify
from tests.support import (
    CHECK_LINE,
    CONFIG_FILE,
    CONFIG_HOME,
    DOCUMENTS,
    ENV_LINE,
    INSTALL_LINES,
    KEY_CHARACTERS,
    KEY_LINES,
    KEY_PROMPT,
    LIST_LINE,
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

SAVED = "ActiveCampaign key file: activecampaign.curl\n"
NOT_SAVED = "ActiveCampaign key file: none; this key was not saved\n"
# Fake keys only. ActiveCampaign does not document the key's format, so the lines accept ASCII
# letters, digits and hyphens and nothing else; read -rs drops the spaces around a key.
_KEYS = {
    "0123456789abcdef0123456789abcdef": True,
    "Test-Key-ABC-xyz-0123": True,
    "  test-key-with-spaces-around  ": True,
    "": False,
    "   ": False,
    "test key": False,
    'test"key': False,
    "test'key": False,
    "test\\key": False,
    "test$key": False,
    "test:key": False,
    "test%key": False,
    "test\tkey": False,
    "t\xe9st-key": False,
    "t\U00000435st-key": False,
    "test-key\U0000200b": False,
}
_LOCALES = ("C", "en_US.UTF-8")


def _setup_message(path: Path) -> list[str]:
    return [
        block
        for block in fenced_blocks(read_text(path), "text")
        if block.startswith("ActiveCampaign setup")
    ]


def _shells() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name)
        if program:
            shells[name] = [program, *options]
    return shells


def _run(command: list[str], script: str, key: str, home: str, locale: str = "C"):
    environment = {"HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale, "LC_ALL": locale}
    return subprocess.run(
        [*command, script], input=key + "\n", capture_output=True, text=True,
        env=environment, cwd=home, timeout=30, check=False,
    )


_PASTE_MODE_ON, _PASTE_MODE_OFF = b"\x1b[?2004h", b"\x1b[?2004l"
# The line the key lines print last, as the terminal shows it; not the block's own echo, which
# holds `%s` in its place.
_REPORTED = re.compile(rb"ActiveCampaign key file: (?!%s)[^\r\n]*\r\n")


def _paste_on_a_pty(argv: list[str], environment: dict[str, str], prelude: str, block: str,
                    value: str) -> tuple[list[str], str, int]:
    """Do what the setup tells the user, in an interactive shell on a pty that acts like a
    terminal: paste the block and press Return; then, once the block asks (its prompt ends the
    screen and `read -s` waits, with ICANON on and ECHO off), paste the key and press Return; then
    exit.

    Like a real terminal, the pty wraps a paste in bracketed-paste markers only while the shell
    has turned that mode on, and Return sends CR. Each step waits until the shell has printed
    nothing for a moment and the tty or the screen shows the state it needs; the deadline only
    ends a test that would otherwise hang. Returns the steps that never came, everything the
    screen showed and the shell's wait status. Adapted from skill.deepl's and skill.trello's
    tests/test_setup.py."""
    import pty
    import termios

    pid, fd = pty.fork()
    if pid == 0:  # The child becomes the shell.
        try:
            os.execve(argv[0], argv, environment)
        finally:
            os._exit(127)
    screen = bytearray()
    missed: list[str] = []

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
        return (screen.endswith(KEY_PROMPT.encode()) and bool(modes & termios.ICANON)
                and not modes & termios.ECHO)

    def paste(text: str) -> None:
        data = text.encode()
        if screen.rfind(_PASTE_MODE_ON) > screen.rfind(_PASTE_MODE_OFF):
            data = b"\x1b[200~" + data + b"\x1b[201~"
        os.write(fd, data)

    def follow_the_setup() -> None:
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
        paste(value)
        os.write(fd, b"\r")
        if not (settle("report", lambda: _REPORTED.search(screen) is not None)
                and settle("line editor after the block", editing)):
            return
        os.write(fd, b"exit\r")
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
    return missed, screen.decode("utf-8", "replace"), status


def _report(stdout: str) -> str:
    """What the key lines print after their last prompt: the line naming the file written."""
    if KEY_PROMPT not in stdout:
        return stdout
    return stdout.rsplit(KEY_PROMPT, 1)[1].removeprefix("\n")


class UserTerminalTests(unittest.TestCase):
    def test_a_pasted_key_block_keeps_the_key_off_the_screen_and_out_of_history(self) -> None:
        # The setup says: paste the block and press Return, then paste the key when the block
        # asks for it. A pasted block behaves differently per shell: bash 3.2 (and zsh without
        # bracketed paste) runs a block that ends in a line break at once, so that Return
        # reaches the read, while zsh with bracketed paste (the macOS default) waits for it. The
        # braces and the loop that asks again after an empty line keep the key out of the prompt
        # in every case, with or without the block's last line break. Fake key only.
        key = "test-pasted-key-0123"
        history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY"
        shells = _shells()
        self.assertIn("bash", shells)
        variants = {"bash": ("bash", ["--noprofile", "--norc", "-i"], "")}
        if "zsh" in shells:
            variants["zsh, bracketed paste"] = ("zsh", ["-f", "-i"], history_on)
            variants["zsh, no bracketed paste"] = (
                "zsh", ["-f", "-i"], history_on + "; unset zle_bracketed_paste"
            )
        for name, (shell, options, prelude) in variants.items():
            for ending in ("\n", ""):
                label = (name, repr(ending))
                with tempfile.TemporaryDirectory() as home:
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
                    self.assertIn(SAVED.replace("\n", "\r\n"), screen, label)
                    recorded = history.read_text(encoding="utf-8", errors="replace")
                    self.assertIn("read -rs AC_KEY", recorded, label)
                    self.assertNotIn(key, recorded, label)
                    key_file = Path(home, ".config", "brane-activecampaign", "activecampaign.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"),
                                     f'header = "Api-Token: {key}"\n', label)
                    self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)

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
                    r"|\bsudo\b|\bcat\b|history|\bset -x\b",
                    (path.name, line),
                )

    def test_key_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        # The braces make a shell read the whole pasted block before `read -rs` runs.
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("{", "}"))
        self.assertEqual(
            KEY_LINES[1:5],
            (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}", "umask 077",
             f'AC_KEY=; while [ -z "$AC_KEY" ]; do printf \'{KEY_PROMPT}\'; '
             "read -rs AC_KEY || break; printf '\\n'; done"),
        )
        # The loop names what it waits for, says that nothing will show, and asks again after an
        # empty line, such as the Return pressed after a block that bash 3.2 is already running.
        self.assertEqual(KEY_PROMPT, "ActiveCampaign API key (hidden), then Return: ")
        # The letters are listed one by one, never as a range that a locale can widen.
        self.assertIn(f"*[^{KEY_CHARACTERS}]*|''", KEY_LINES[5])
        self.assertNotRegex(KEY_LINES[5], r"[A-Za-z0-9]-[A-Za-z0-9]")
        # `rm -f` removes an old file or a link in its place, printf is a shell builtin in zsh
        # and bash, so the key reaches no program's argv, `>|` writes even under noclobber, the
        # file holds exactly the one header line that curl reads with -K, and a failed step
        # clears the name that the next line reports.
        target = f"{CONFIG_HOME}/$AC_FILE"
        self.assertEqual(
            shlex.split(KEY_LINES[6]),
            ["[", "-n", "$AC_FILE", "]", "&&", "rm", "-f", target, "&&", "printf",
             'header = "Api-Token: %s"\\n', "$AC_KEY", ">|", target, "&&", "chmod", "600", target,
             "||", "AC_FILE="],
        )
        self.assertEqual(KEY_LINES[-2], "unset AC_KEY AC_FILE")
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "AC_KEY" in line],
                         [line for line in KEY_LINES if "AC_KEY" in line] * 2)
        self.assertEqual(lines.count("{"), 2)
        self.assertEqual(lines.count("}"), 2)

    def test_key_lines_save_only_a_plain_key_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake keys in a temporary home, without the user's
        # startup files, in the C locale and in a UTF-8 one; nothing here runs curl or contacts
        # ActiveCampaign.
        script = "\n".join(KEY_LINES)
        shells = _shells()
        self.assertIn("bash", shells)
        for shell, command in shells.items():
            for locale in _LOCALES:
                for key, saved in _KEYS.items():
                    with tempfile.TemporaryDirectory() as home:
                        result = _run(command, script, key, home, locale)
                        label = (shell, locale, key)
                        self.assertEqual(result.returncode, 0, (label, result.stderr))
                        self.assertEqual(result.stderr, "", label)
                        folder = Path(home, ".config", "brane-activecampaign")
                        self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, label)
                        written = sorted(entry.name for entry in folder.iterdir())
                        if key.strip():
                            self.assertNotIn(key.strip(), result.stdout, label)
                        self.assertTrue(result.stdout.startswith(KEY_PROMPT), label)
                        if not saved:
                            self.assertEqual(written, [], label)
                            self.assertEqual(_report(result.stdout), NOT_SAVED, label)
                            continue
                        self.assertEqual(written, ["activecampaign.curl"], label)
                        self.assertEqual(result.stdout, f"{KEY_PROMPT}\n{SAVED}", label)
                        key_file = folder / "activecampaign.curl"
                        self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                        self.assertEqual(
                            key_file.read_text(encoding="utf-8"),
                            f'header = "Api-Token: {key.strip()}"\n', label,
                        )

    def test_a_range_would_let_an_accented_key_through_somewhere(self) -> None:
        # Why the letters are listed: the same line with ranges accepts the accented letter in
        # at least one shell and locale here (bash 3.2 under a UTF-8 locale on macOS); where no
        # shell does, this check has nothing to show and is skipped.
        ranged = "\n".join(line.replace(KEY_CHARACTERS, "A-Za-z0-9-") for line in KEY_LINES)
        results = []
        for command in _shells().values():
            for locale in _LOCALES:
                with tempfile.TemporaryDirectory() as home:
                    results.append(
                        _report(_run(command, ranged, "t\xe9st-key", home, locale).stdout)
                    )
        if SAVED not in results:
            self.skipTest("no shell here widens a range to accented letters")
        self.assertIn(NOT_SAVED, results)

    def test_key_lines_replace_a_key_under_noclobber_and_report_a_failed_write(self) -> None:
        # Some users set noclobber in their shell, an old key file may be read-only or a link to
        # a file elsewhere, such as in a synced folder of dotfiles, and a write can fail. None of
        # them may leave an old key in place, write through a link, or end in a report of a file
        # that was not written. Fake keys only.
        script = "set -o noclobber\n" + "\n".join(KEY_LINES)
        key = "Test-Key-0123"
        for shell, command in _shells().items():
            for existing in ("file", "read-only file", "link", "folder"):
                with tempfile.TemporaryDirectory() as home:
                    folder = Path(home, ".config", "brane-activecampaign")
                    folder.mkdir(parents=True, mode=0o700)
                    target = folder / "activecampaign.curl"
                    elsewhere = Path(home, "elsewhere.curl")
                    if existing == "folder":
                        target.mkdir()
                    elif existing == "link":
                        elsewhere.write_text("old\n", encoding="utf-8")
                        elsewhere.chmod(0o644)
                        target.symlink_to(elsewhere)
                    else:
                        target.write_text("old\n", encoding="utf-8")
                        target.chmod(0o400 if existing == "read-only file" else 0o644)
                    result = _run(command, script, key, home)
                    label = (shell, existing)
                    self.assertEqual(result.returncode, 0, (label, result.stderr))
                    self.assertNotIn(key, result.stdout + result.stderr, label)
                    if existing == "folder":
                        self.assertNotEqual(result.stderr, "", label)
                        self.assertEqual(_report(result.stdout), NOT_SAVED, label)
                        continue
                    self.assertEqual(result.stderr, "", label)
                    self.assertEqual(result.stdout, f"{KEY_PROMPT}\n{SAVED}", label)
                    self.assertFalse(target.is_symlink(), label)
                    self.assertEqual(target.read_text(encoding="utf-8"),
                                     f'header = "Api-Token: {key}"\n', label)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
                    if existing == "link":
                        self.assertEqual(elsewhere.read_text(encoding="utf-8"), "old\n", label)
                        self.assertEqual(stat.S_IMODE(elsewhere.stat().st_mode), 0o644, label)

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:4], ["env", "|", "grep", "-oiE"])
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        self.assertEqual(
            words[4][2:-2].split("|"),
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_line_uses_the_fixed_prefix_and_the_account_check(self) -> None:
        # zsh reads an unquoted word that starts with `=` as a command lookup.
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:-1])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(words[16:], ["https://ACCOUNT.api-us1.com/api/3/users/me"])
        # With the user's address in place of the example, it is the skill's ME form.
        config = "/Users/alice" + words[15].removeprefix("~")
        url = words[16].replace("ACCOUNT", "example")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, url)), "ME")
        self.assertEqual(shlex.split(REMOVE_LINE), ["rm", "-f", CONFIG_FILE])
        # The listing shows both folders and the file themselves, so that a link shows as one.
        self.assertEqual(shlex.split(LIST_LINE),
                         ["ls", "-ld", "~/.config", CONFIG_HOME, CONFIG_FILE])


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Create a dedicated user and copy its API address and key",
             "3. Check the environment", "4. Save the key in a curl configuration file",
             "5. Check it", "6. Tell the Agent the paths and the address", "7. First live use"],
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
                "7.87.0", "7.83.0", "without the key", "7.81.0", "8.4.0", "Windows PowerShell",
                "describes no scopes", "`pgContactAdd`", "`pgContactEdit`", "`pgDeal`",
                "`pgDealNoteAdd`", "`pgDealListAll`", "`pgDealReassign`", "(inferred)",
                "seeing all deals is inferred from its name", "finds and reads only the deals it "
                "owns", "Developer tab", "paid seat", "(not verified)", "`umask 077`",
                "`read -rs`", "`>|`", "`noclobber`", "`unset`", "listed one by one",
                "`{` and `}`", "pasted lines one at a time", "would run as a command",
                "`rm -f` first removes", "a symbolic link in its place", "`ls -ld`",
                "may start with `l`", "`drwx------`", "`-rw-------`",
                "own name as owner", "An error ending in `404`", "no account has the name",
                "does not fail with exit code 6", "history reference", "without `~`",
                "`.api-us1.com`", "in lower case", "/api/3", "no automation",
                "a key reset through the API stops the previous key", "not verified",
            ):
                self.assertIn(fact, text, (path.name, fact))
            self.assertNotIn("mistyped address", text, path.name)
            # The least-privilege advice names exactly these group permissions.
            (advised,) = re.findall(r"The reference names these group permissions (.*?);", text)
            self.assertEqual(
                re.findall(r"`([^`]+)`", advised),
                ["pgContactAdd", "pgContactEdit", "pgDeal", "pgDealNoteAdd", "pgDealListAll",
                 "pgDealReassign"],
                path.name,
            )

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        text = prose(read_text(SETUP_MD))
        self.assertNotRegex(re.sub(r"`[^`]*`", "", text), r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("Never run any command on this page, and never read the file it creates",
                      normalized(text))
        self.assertRegex(prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_checks_small_steps(self) -> None:
        steps = section(read_text(SETUP_MD), "## 7. First live use")
        items = [normalized(item) for item in re.split(r"\n[0-9]\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 4)
        phrases = ("a setup check", "a search for one contact",
                   "one note on a test contact", "a read of that contact's notes")
        for item, phrase in zip(items, phrases, strict=True):
            self.assertIn(phrase, item)
        readme = normalized(section(read_text(README_MD), "### 7. First live use"))
        for text in (readme, normalized(steps)):
            for phrase in (*phrases, "created in ActiveCampaign with an email address of",
                           "no automation of", "nothing to real contacts or deals",
                           "the key out of any report"):
                self.assertIn(phrase, text)

    def test_setup_message_names_the_two_paths_and_the_address(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config", "api"])
        self.assertTrue(fields["config"].endswith("/.config/brane-activecampaign/activecampaign"
                                                  ".curl"))
        self.assertEqual(check_api(fields["api"]), "example")
        request = (fields["curl"], *PREFIX[1:-1], fields["config"],
                   fields["api"] + "/api/3/users/me")
        self.assertEqual(classify(request), "ME")
        self.assertNotIn("Api-Token", message)


if __name__ == "__main__":
    unittest.main()
