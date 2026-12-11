"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import functools
import os
import re
import shlex
import shutil
import stat
import subprocess
import tempfile
import unittest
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
from tests.terminal import (
    CLEAN,
    CORE_PRELUDE,
    core_file_name,
    files_holding,
    paste_on_a_pty,
    pty_variants,
    states,
    waiting_stand_in,
)

SAVED = "ActiveCampaign key file: activecampaign.curl\n"
NOT_SAVED = "ActiveCampaign key file: none; this key was not saved\n"
# Fake keys only. ActiveCampaign does not document the key's format, so the lines accept at least 20
# ASCII letters, digits and hyphens and nothing else (bash with nocasematch also lets through a few
# letters whose lowercase form is listed: see AGENTS.md); read -rs drops the spaces around a key.
# The refused keys but the short ones are long enough that only their odd character refuses them.
_LONG = "-ABC-xyz-0123456789"
_KEYS = {
    "0123456789abcdef0123456789abcdef": True,
    "Test-Key-ABC-xyz-0123": True,
    "Test-Key-ABC-xyz-012": True,
    "  test-key-with-spaces-around  ": True,
    "Test-Key-ABC-xyz-01": False,
    "fg": False,
    "": False,
    "   ": False,
    "test key" + _LONG: False,
    'test"key' + _LONG: False,
    "test'key" + _LONG: False,
    "test\\key" + _LONG: False,
    "test$key" + _LONG: False,
    "test:key" + _LONG: False,
    "test%key" + _LONG: False,
    "test\tkey" + _LONG: False,
    "t\xe9st-key" + _LONG: False,
    "t\U00000435st-key" + _LONG: False,
    "test-key\U0000200b" + _LONG: False,
    # An arrow key pressed at the hidden prompt, which a terminal sends as ESC [ D.
    "test-key\x1b[D" + _LONG: False,
}


@functools.cache
def _locales() -> tuple[str, ...]:
    """C and a UTF-8 locale that bash accepts here: en_US.UTF-8, as on macOS, or else C.UTF-8,
    as in a python:3.14-slim container, which has no en_US.UTF-8."""
    for name in ("en_US.UTF-8", "C.UTF-8"):
        probe = subprocess.run(
            [shutil.which("bash") or "bash", "--noprofile", "--norc", "-c", ":"],
            env={"PATH": "/usr/bin:/bin", "LANG": name, "LC_ALL": name},
            capture_output=True, text=True, timeout=30, check=False,
        )
        if probe.returncode == 0 and not probe.stderr:
            return ("C", name)
    return ("C",)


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
        # parentheses and the loop that asks again after an empty line keep the key out of the
        # prompt in every case, with or without the block's last line break, and the subshell
        # leaves neither the key nor its umask in the shell. The block ignores Control-Z at the
        # prompt: stopped there and resumed with `fg`, it would show the key as it is pasted. A
        # user who then types `fg` anyway, or pastes the block again, gives the loop lines that
        # it turns down: taken as the key, they would end the block, and the key pasted next, or
        # the rest of the block, would go to the shell. The second paste goes to a shell with
        # xtrace, allexport and a DEBUG trap set, which the rest of the block would have changed.
        # Fake key only.
        key = "test-pasted-key-0123"
        cases = (("\n", "Return"), ("", "Return"), ("\n", "Control-Z"), ("\n", "paste again"))
        for name, (argv, prelude) in pty_variants(self).items():
            for ending, action in cases:
                label = (name, repr(ending), action)
                first = prelude + ("; set -x -a; trap ': dbg' DEBUG" if action == "paste again"
                                   else "")
                with tempfile.TemporaryDirectory() as home:
                    history = Path(home, "history")
                    environment = {
                        "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                        "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                    }
                    missed, screen, status = paste_on_a_pty(
                        argv, environment, first, "\n".join(KEY_LINES) + ending, key, action
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertNotIn(key, screen, label)
                    self.assertNotRegex(screen, r"Stopped|suspended", label)
                    self.assertIn("\n" + SAVED.replace("\n", "\r\n"), screen, label)
                    self.assertIn(CLEAN, screen, label)
                    self.assertEqual(*states(home), label)
                    recorded = history.read_text(encoding="utf-8", errors="replace")
                    self.assertIn("read -rs AC_KEY", recorded, label)
                    self.assertNotIn(key, recorded, label)
                    key_file = Path(home, ".config", "brane-activecampaign", "activecampaign.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"),
                                     f'header = "Api-Token: {key}"\n', label)
                    self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                    self.assertEqual(files_holding(home, (key,), key_file), [], label)
                    if "set -T" in name:  # its DEBUG trap logged `$_` (see pty_variants)
                        self.assertTrue(Path(home, "trap.log").read_text(encoding="utf-8"), label)

    def test_control_c_after_pasting_the_key_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted key, and the subshell ends.
        # zsh skips the rest of a brace group after Control-C, so braces would have left the
        # umask changed and an empty AC_KEY set. Fake key only.
        key = "test-pasted-key-0123"
        for name, (argv, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                history = Path(home, "history")
                environment = {
                    "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                }
                missed, screen, status = paste_on_a_pty(
                    argv, environment, prelude, "\n".join(KEY_LINES) + "\n", key, "Control-C"
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertIn(CLEAN, screen, name)
                self.assertEqual(*states(home), name)
                self.assertNotIn(key, screen, name)
                self.assertNotIn(key, history.read_text(encoding="utf-8", errors="replace"), name)
                self.assertEqual(
                    list(Path(home, ".config", "brane-activecampaign").iterdir()), [], name
                )
                self.assertEqual(files_holding(home, (key,)), [], name)

    def test_control_d_after_pasting_the_key_saves_nothing(self) -> None:
        # Control-D instead of Return makes `read` fail. zsh's `read` fails at once and keeps the
        # key pasted before it in AC_KEY, and bash's at the second Control-D; the loop clears
        # AC_KEY then, so the block saves nothing and an old key file stays as it was. Fake keys
        # only.
        key, old_key = "test-pasted-key-0123", "Old-Test-Key-0123-ABC"
        old = f'header = "Api-Token: {old_key}"\n'
        for name, (argv, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                folder = Path(home, ".config", "brane-activecampaign")
                folder.mkdir(parents=True, mode=0o700)
                target = folder / "activecampaign.curl"
                target.write_text(old, encoding="utf-8")
                target.chmod(0o600)
                history = Path(home, "history")
                environment = {
                    "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                }
                missed, screen, status = paste_on_a_pty(
                    argv, environment, prelude, "\n".join(KEY_LINES) + "\n", key, "Control-D"
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                # Right after the question, never on the pasted block's echo of its own lines.
                self.assertIn(KEY_PROMPT + NOT_SAVED.replace("\n", "\r\n"), screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertEqual(*states(home), name)
                self.assertNotIn(key, screen, name)
                self.assertNotIn(key, history.read_text(encoding="utf-8", errors="replace"), name)
                self.assertEqual(target.read_text(encoding="utf-8"), old, name)
                self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, name)
                self.assertEqual(files_holding(home, (key,)), [], name)

    def test_control_z_while_the_key_is_saved_stops_the_block_until_fg(self) -> None:
        # Once the loop has the key, `trap - TSTP` lets Control-Z stop the block again; under the
        # trap nothing stops here. A stand-in for the save line's `rm` ignores Control-Z and
        # waits for `fg`, which gives the time, and only the block's shell stops: with its child
        # stopped too, zsh 5.9 races at `fg` and can leave the block spinning, with or without
        # the block's traps (see waiting_stand_in). Fake key only.
        key = "test-pasted-key-0123"
        for name, (argv, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                Path(home, "tools").mkdir()
                waiting_stand_in(Path(home, "tools", "rm"), "/bin/rm")
                environment = {
                    "HOME": home, "PATH": f"{home}/tools:/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
                }
                missed, screen, status = paste_on_a_pty(
                    argv, environment, prelude, "\n".join(KEY_LINES) + "\n", key,
                    "Control-Z after Return",
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertRegex(screen, r"Stopped|suspended", name)
                self.assertNotIn(key, screen, name)
                self.assertIn("\n" + SAVED.replace("\n", "\r\n"), screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertEqual(*states(home), name)
                key_file = Path(home, ".config", "brane-activecampaign", "activecampaign.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"),
                                 f'header = "Api-Token: {key}"\n', name)
                self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, name)
                self.assertEqual(files_holding(home, (key,), key_file), [], name)

    def test_control_backslash_while_the_key_is_saved_leaves_no_core_file(self) -> None:
        # Where the user's shell allows core files, Control-\ (SIGQUIT) after the read would end
        # the block with a core file that holds the key, in the current folder where the kernel's
        # core_pattern is `core` (in a container, the Docker host's, as on Docker Desktop, where
        # this was measured). `ulimit -c 0` keeps the block from writing one. The stand-in
        # for `rm` gets Control-\ too and dumps nothing (core_files=False): when both dumped,
        # the block's dump sometimes failed, and without `ulimit -c 0` the test passed in 4 of 20
        # runs in the container. A core file that `sh` dumps there first shows that one could be
        # written (see CORE_PRELUDE). Where core files go elsewhere (macOS writes them to
        # /cores), this test is skipped. Fake key only.
        core = core_file_name(self)
        key = "test-pasted-key-0123"
        for name, (argv, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                Path(home, "tools").mkdir()
                waiting_stand_in(Path(home, "tools", "rm"), "/bin/rm", core_files=False)
                environment = {
                    "HOME": home, "PATH": f"{home}/tools:/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
                }
                missed, screen, status = paste_on_a_pty(
                    argv, environment, prelude + CORE_PRELUDE,
                    "\n".join(KEY_LINES) + "\n", key, "Control-\\ after Return",
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                # Control-\ ended the block before its report.
                for report in (SAVED, NOT_SAVED):
                    self.assertNotIn(report.replace("\n", "\r\n"), screen, name)
                self.assertNotIn(key, screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertEqual(*states(home), name)
                # sh's core file is there; the block wrote none, and no file holds a fake value.
                self.assertTrue(Path(home, "cwd", core).is_file(), name)
                self.assertNotIn("core dumped", screen, name)
                self.assertEqual(files_holding(home, (key,)), [], name)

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
            # And what the keys that a user may try there do.
            self.assertIn("At the prompt, Control-Z does nothing, and Control-C cancels the block "
                          "without saving anything.", after, path.name)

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
        # The parentheses make a shell read the whole pasted block before `read -rs` runs, and make
        # it a subshell whose first line turns off tracing and exporting and drops the names.
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset AC_KEY AC_FILE")
        # The second line makes the block ignore Control-Z, which would stop it at the prompt and,
        # after `fg`, leave the terminal echoing the key as it is pasted. `set +m` comes first: zsh
        # with POSIX_JOBS leaves job control on in the block, where `read` would fail, and refuses
        # the trap, which ends the block before its prompt. A DEBUG trap inherited through `set -T`
        # or extdebug gives the terminal back to the user's shell after `mkdir` and `chmod` in bash
        # 5.1 and 5.2, which stops the block at its prompt, and in any bash it would get the key
        # from `$_`. `ulimit -c 0` keeps the block, and the commands it runs, from writing a core
        # file, which would hold the key, when Control-\ ends the block in a shell that allows core
        # files. Every copy has it right after the first line.
        self.assertEqual(KEY_LINES[2], "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0")
        for path in (SETUP_MD, README_MD):
            lines = sh_lines(path)
            first = lines.index(KEY_LINES[1])
            self.assertEqual(lines[first + 1], KEY_LINES[2], path.name)
            self.assertEqual(lines.count(KEY_LINES[2]), 1, path.name)
        self.assertEqual(KEY_LINES[3:6], (f"mkdir -p -m 700 {CONFIG_HOME}",
                                          f"chmod 700 {CONFIG_HOME}", "umask 077"))
        # The loop names what it waits for, says that nothing will show, and asks again until it
        # has a key: after an empty line, such as the Return pressed after a block that bash 3.2
        # is already running, and after anything but 20 or more of the listed characters, such
        # as `fg` typed when Control-Z did nothing or a line of the block pasted again, either of
        # which would otherwise end the block and leave what is pasted next to the user's shell.
        # When `read` fails (Control-D), it clears AC_KEY, which zsh fills from a line ended by
        # Control-D, and ends.
        self.assertEqual(
            KEY_LINES[6],
            f'AC_KEY=; while [ -z "$AC_KEY" ]; do printf \'{KEY_PROMPT}\'; '
            "read -rs AC_KEY || { AC_KEY=; break; }; printf '\\n'; "
            f'case "$AC_KEY" in *[^{KEY_CHARACTERS}]*) AC_KEY= ;; esac; '
            "[ ${#AC_KEY} -ge 20 ] || AC_KEY=; done",
        )
        self.assertEqual(KEY_PROMPT, "ActiveCampaign API key (hidden), then Return: ")
        # The letters are listed one by one, never as a range that a locale can widen, and the
        # pattern says `[^...]`: no line holds `!`, which zsh reads as a history reference.
        self.assertNotRegex(KEY_LINES[6], r"[A-Za-z0-9]-[A-Za-z0-9]|\[!")
        # Once the loop has the key, Control-Z stops the block again: while the block ignores
        # it, zsh lets `rm` and `chmod` stop at Control-Z, and its block then spins. Every copy
        # has the line right after the loop.
        self.assertEqual(KEY_LINES[7], "trap - TSTP")
        for path in (SETUP_MD, README_MD):
            lines = sh_lines(path)
            self.assertEqual(lines[lines.index(KEY_LINES[6]) + 1], "trap - TSTP", path.name)
            self.assertEqual(lines.count("trap - TSTP"), 1, path.name)
        # Only a key that the loop took names the file.
        self.assertEqual(KEY_LINES[8],
                         '[ -n "$AC_KEY" ] && AC_FILE=activecampaign.curl || AC_FILE=')
        # `command rm -f` removes an old file or a link in its place, past any `rm` alias or
        # function of the user's shell, printf is a shell builtin in zsh and bash, so the key
        # reaches no program's argv, `>|` writes even under noclobber, the file holds exactly the
        # one header line that curl reads with -K, and a failed step clears the name that the
        # next line reports.
        target = f"{CONFIG_HOME}/$AC_FILE"
        self.assertEqual(
            shlex.split(KEY_LINES[9]),
            ["[", "-n", "$AC_FILE", "]", "&&", "command", "rm", "-f", target, "&&", "printf",
             'header = "Api-Token: %s"\\n', "$AC_KEY", ">|", target, "&&", "chmod", "600", target,
             "||", "AC_FILE="],
        )
        self.assertEqual(len(KEY_LINES), 12)
        # No `unset` at the end: the key ends with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "AC_KEY" in line],
                         [line for line in KEY_LINES if "AC_KEY" in line] * 2)
        self.assertEqual(lines.count("("), 2)
        self.assertEqual(lines.count(")"), 2)

    def test_the_key_block_fits_in_the_terminal_input_queue_of_macos(self) -> None:
        # macOS's bash 3.2 has no bracketed paste: it reads a paste a line at a time and sets the
        # tty between lines, and macOS's tty input queue holds 1024 bytes. In the pty tests on a
        # busy Mac a longer block sometimes arrived garbled from byte 1026 on, part of its last
        # line replaced by that line's start, so that the block never closed or ran without its
        # report: this block padded to 1064 bytes in 3 of 36 runs and to 1200 bytes in 15 of 36,
        # never at 760 to 1040 bytes (0 of 96). Every copy, with its last line break, as a user
        # copies it, stays within 1024.
        size = len(("\n".join(KEY_LINES) + "\n").encode())
        self.assertLessEqual(size, 1024)
        for path in (SETUP_MD, README_MD):
            sizes = [len(block.encode()) for block in fenced_blocks(read_text(path), "sh")
                     if "read -rs" in block]
            self.assertEqual(sizes, [size], path.name)

    def test_key_lines_neither_trace_nor_export_the_key(self) -> None:
        # A user's shell may trace commands (`set -x`), export every variable (`set -a`) or
        # already export the block's names. The first line turns tracing and exporting off and
        # drops the names, for the block only, so no trace shows the key and `mkdir`, `rm` and
        # `chmod` never receive it. The stand-ins log their environment and the core-file limit
        # they inherit, and run the real commands. Fake key only.
        key = "test-traced-key-0123"
        for shell, command in _shells().items():
            with tempfile.TemporaryDirectory() as home:
                tools, log = Path(home, "tools"), Path(home, "environments")
                tools.mkdir()
                for name in ("mkdir", "rm", "chmod"):
                    (tools / name).write_text(
                        f'#!/bin/sh\n/usr/bin/env >> "{log}"\nulimit -c >> "{log}.core"\n'
                        f'exec /bin/{name} "$@"\n',
                        encoding="utf-8",
                    )
                    (tools / name).chmod(0o755)
                prelude = (f"PATH={tools}:/usr/bin:/bin\n"
                           "export AC_KEY=old AC_FILE=old\n"
                           f'ulimit -c "$(ulimit -Hc)"; ulimit -c > "{log}.shell"\n'
                           "set -x -a\n")
                result = _run(command, prelude + "\n".join(KEY_LINES), key, home)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertTrue(result.stdout.endswith(SAVED), shell)
                self.assertNotIn(key, result.stdout + result.stderr, shell)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, shell)  # mkdir, chmod, rm, chmod
                self.assertNotRegex(environments, r"(?m)^AC_(KEY|FILE)=", shell)
                # From the shell's limit, raised to the hard one (unlimited on macOS and in the
                # container), to the block's 0; at a hard limit of 0 they get 0 without the block.
                with self.subTest(shell=shell, check="the core-file limit of the stand-ins"):
                    if Path(f"{log}.shell").read_text().split() == ["0"]:
                        self.skipTest("hard core-file limit 0: `ulimit -c 0` cannot be told apart")
                    self.assertEqual(Path(f"{log}.core").read_text().split(), ["0"] * 4, shell)
                key_file = Path(home, ".config", "brane-activecampaign", "activecampaign.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"),
                                 f'header = "Api-Token: {key}"\n', shell)

    def test_the_save_line_runs_rm_itself_not_an_alias_or_function_of_the_user(self) -> None:
        # An `rm` alias or function of the user's shell, such as a trash wrapper, would run in
        # the block and could keep the old key file in a trash folder: `command rm` runs the
        # program. Each one here logs its call. The block is read from a file after the alias is
        # set, as a shell reads a paste; bash expands aliases there only with expand_aliases.
        # Fake keys only.
        key = "Test-Key-ABC-xyz-0123"
        for shell, command in _shells().items():
            aliases = "shopt -s expand_aliases\n" if shell == "bash" else ""
            for wrapper in ('rm() { echo rm >> ~/rm.log; command rm "$@"; }',
                            "alias rm='echo rm >> ~/rm.log; command rm'"):
                with tempfile.TemporaryDirectory() as home:
                    Path(home, "block.sh").write_text("\n".join(KEY_LINES) + "\n", encoding="utf-8")
                    result = _run(command, f"{aliases}{wrapper}\n. ~/block.sh", key, home)
                    self.assertEqual((result.returncode, result.stderr, result.stdout),
                                     (0, "", f"{KEY_PROMPT}\n{SAVED}"), (shell, wrapper))
                    self.assertFalse(Path(home, "rm.log").exists(), (shell, wrapper))

    def test_key_lines_save_only_a_plain_key_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake keys in a temporary home, without the user's
        # startup files, in the C locale and in a UTF-8 one; nothing here runs curl or contacts
        # ActiveCampaign.
        script = "\n".join(KEY_LINES)
        shells = _shells()
        self.assertIn("bash", shells)
        for shell, command in shells.items():
            for locale in _locales():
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
            for locale in _locales():
                with tempfile.TemporaryDirectory() as home:
                    results.append(
                        _report(_run(command, ranged, "t\xe9st-key" + _LONG, home, locale).stdout)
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
        key = "Test-Key-0123-ABC-xyz"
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

    def test_the_end_of_the_input_at_the_prompt_keeps_an_old_key_file(self) -> None:
        # Control-D makes `read` fail, as the end of the input does here: at an empty prompt, or
        # after a key without a line break, which `read` would have left in AC_KEY. The loop clears
        # AC_KEY and ends, so nothing is removed or written and an old key file stays as it was.
        # Also with `set -u` (no name may be read unset) and `set -e` (no command may fail): the
        # block, last in the script, must exit 0, since a failed block would close a user's shell
        # that has `set -e` (its `mkdir` and `chmod` succeed here; one that fails, as when
        # ~/.config is a file, exits 1). Fake keys only.
        script = "\n".join(KEY_LINES)
        old_key = "Old-Test-Key-0123-ABC"
        old = f'header = "Api-Token: {old_key}"\n'
        cases = [(options, typed) for options in ("", "set -u\n", "set -e\n")
                 for typed in ("", "Test-Key-ABC-xyz-0123")]
        for shell, command in _shells().items():
            for options, typed in cases:
                with tempfile.TemporaryDirectory() as home:
                    folder = Path(home, ".config", "brane-activecampaign")
                    folder.mkdir(parents=True, mode=0o700)
                    target = folder / "activecampaign.curl"
                    target.write_text(old, encoding="utf-8")
                    target.chmod(0o600)
                    result = subprocess.run(
                        [*command, options + script], input=typed, capture_output=True, text=True,
                        env={"HOME": home, "PATH": "/usr/bin:/bin"}, cwd=home, timeout=30,
                        check=False,
                    )
                    label = (shell, options, typed)
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertEqual(result.stdout, KEY_PROMPT + NOT_SAVED, label)
                    self.assertEqual(target.read_text(encoding="utf-8"), old, label)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)

    def test_a_read_timeout_at_the_prompt_says_that_no_key_was_saved(self) -> None:
        # bash's TMOUT, which hardened profiles set read-only (`readonly TMOUT=900`), is also the
        # timeout of `read`: when it runs out at the prompt, `read` fails as at Control-D, and the
        # block says that no key was saved and keeps an old key file. A key pasted before that
        # without Return, or after it, goes to the shell (see the known limits in AGENTS.md). One
        # second here, with the input left open, under `set -u`. Fake keys only.
        old_key = "Old-Test-Key-0123-ABC"
        old = f'header = "Api-Token: {old_key}"\n'
        for bash in dict.fromkeys(("/bin/bash", shutil.which("bash") or "/bin/bash")):
            with tempfile.TemporaryDirectory() as home:
                folder = Path(home, ".config", "brane-activecampaign")
                folder.mkdir(parents=True, mode=0o700)
                target = folder / "activecampaign.curl"
                target.write_text(old, encoding="utf-8")
                read_end, write_end = os.pipe()
                try:
                    result = subprocess.run(
                        [bash, "--noprofile", "--norc", "-c",
                         "readonly TMOUT=1\nset -u\n" + "\n".join(KEY_LINES)],
                        stdin=read_end, capture_output=True, text=True,
                        env={"HOME": home, "PATH": "/usr/bin:/bin"}, cwd=home, timeout=30,
                        check=False,
                    )
                finally:
                    os.close(read_end)
                    os.close(write_end)
                self.assertEqual((result.returncode, result.stderr), (0, ""), bash)
                self.assertEqual(result.stdout, KEY_PROMPT + NOT_SAVED, bash)
                self.assertEqual(target.read_text(encoding="utf-8"), old, bash)

    def test_a_debug_trap_of_the_users_bash_never_gets_the_key(self) -> None:
        # With bash's `set -T`, which bash-preexec can turn on, a DEBUG trap set before the block
        # also runs in it, before each command, and `$_` there is the last argument of the command
        # before: before the save line's `chmod`, the key. bash-preexec's trap passes `"$_"` on.
        # `trap - DEBUG` drops the trap early in the block, in any bash. Fake keys only.
        trap = "set -T; trap 'printf \"%s\\n\" \"$_\" >> \"$HOME/trap.log\"' DEBUG\n"
        key = "Test-Key-ABC-xyz-0123"
        with tempfile.TemporaryDirectory() as home:
            result = _run(_shells()["bash"], trap + "\n".join(KEY_LINES), key, home)
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            self.assertEqual(result.stdout, f"{KEY_PROMPT}\n{SAVED}")
            seen = Path(home, "trap.log").read_text(encoding="utf-8").splitlines()
            # The trap ran in the block: it got `unset`'s last argument before the next line.
            self.assertIn("AC_FILE", seen)
            self.assertEqual([line for line in seen if key in line], [])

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
                "`(` and `)`", "subshell", "Control-C", "`set +x +a`",
                "`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, acts in the block only",
                "keeps the block from writing a core file",
                "allows core files and Control-\\ ends the block",
                "turns off job control in the block", "`POSIX_JOBS`", "`read` fails",
                "can't trap SIGTSTP in interactive shells", "refuse the trap that follows",
                "before its prompt", "Had the block ended at once under `POSIX_JOBS`",
                "makes Control-Z do nothing while the block waits", "resumed with `fg`",
                "drops a DEBUG trap that the block inherited",
                "in bash 5.1 and 5.2 with the `set -T` or `extdebug` option",
                "hand the terminal back to", "after the block's `mkdir` and `chmod`",
                "show its prompt and stop there", "on the screen and into its history",
                "at least 20 characters", "the loop asks again for anything else",
                "for stopped after Control-Z", "pasted a second time", "read hidden and never run",
                "does not document the key's format or length", "as after Control-D",
                "`TMOUT`", "shell's command line",
                "ended the wait after", "pressed Return, the key is now on",
                "Control-C, not Return, to drop it", "kill ring", "Control-Y brings it back",
                "keep a key pasted without Return before Control-D",
                "`trap - TSTP` lets Control-Z stop the block again once it has the key",
                "lets `rm` and `chmod` stop at Control-Z while the block ignores it",
                "spinning until Control-C", "finishes after `fg`",
                "in zsh 5.9", "prompt does not come back after that `fg`",
                "a race in zsh itself, with or without the block's traps",
                "without writing the new one", "running the block again saves the key",
                "bash with its `nocasematch` option set",
                "whose lowercase form is listed, such as the Kelvin sign",
                "pasted lines one at a time", "would run as a command",
                "`command rm -f` first removes", "an `rm` alias or function", "bash or zsh",
                "ksh93", "a symbolic link in its place", "`ls -ld`",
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
