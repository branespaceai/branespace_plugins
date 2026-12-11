"""The user's terminal lines, the key files and the setup steps in setup.md and README.md."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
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
from tests.terminal import (
    BRACKETED,
    CLEAN,
    PASTE_MODE_ON,
    TRAP_LOG,
    WAITS,
    core_files_can_be_turned_on,
    core_files_land_here,
    files_holding,
    paste_on_a_pty,
    printed_after_the_question,
    pty_variants,
    waiting_stand_in,
)


def _fake_key(first: str = "0123abcd") -> str:
    """A fake key in DeepL's shape, 8-4-4-4-12 hexadecimal digits joined by hyphens, built from
    pieces so that no file holds a key-shaped run."""
    return "-".join((first, "0123", "4567", "89ab", "cdef01234567"))


# Fake keys only.
FREE_KEY = _fake_key() + ":fx"
PRO_KEY = _fake_key("ABCDEF98")
# The last line when no key was saved.
NOT_SAVED = "DeepL key file: none; this key was not saved\n"
# Each value typed at the prompt before the end of input, and the file it goes to; None where the
# loop asks again and the end of input then saves nothing.
_ROUTED = {
    FREE_KEY: "free.curl",
    "  " + _fake_key("ab12cd34") + ":fx  ": "free.curl",
    PRO_KEY: "pro.curl",
    _fake_key() + ":adm": None,
    FREE_KEY + ":fx": None,
    _fake_key() + ":FX": None,
    "": None,
    "fg": None,
    # Hexadecimal digits and hyphens alone, but not in DeepL's groups: only the loop's second
    # `case` line refuses these.
    "cafe": None,
    "-": None,
    _fake_key()[:-1] + ":fx": None,
    _fake_key() + "0": None,
    _fake_key().replace("-", "") + "0000": None,
    "-".join(("0123abc", "d0123", "4567", "89ab", "cdef01234567")): None,
    # Hyphens in the places of digits, which `?` in the second line matches too: only the first
    # line's `*-*-*-*-*-*`, more than four hyphens, refuses these.
    "-" * 36: None,
    "-" * 36 + ":fx": None,
    _fake_key()[:-1] + "-": None,
    # A character that is not a hexadecimal digit or a hyphen.
    _fake_key().replace("-", " ", 1) + ":fx": None,
    _fake_key()[:-1] + "g": None,
    _fake_key()[:-1] + '"': None,
    _fake_key()[:-1] + "\\": None,
    _fake_key()[:-1] + "$": None,
    "/" + _fake_key()[1:] + ":fx": None,
    # The Left arrow key pressed at the hidden prompt, which puts ESC [ D into the line.
    _fake_key()[:-3] + "\x1b[D:fx": None,
    # Letters outside A to Z, which a range such as A-Z matches in macOS's bash 3.2 under a
    # UTF-8 locale.
    _fake_key()[:-1] + "\u00e9:fx": None,
    "\u00df" + _fake_key()[1:]: None,
    _fake_key()[:-1] + "\uff41": None,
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


def _header(key: str) -> str:
    """The key file's one line, which curl reads as the header to send."""
    return f'header = "Authorization: DeepL-Auth-Key {key}"\n'


def _files(folder: Path) -> dict[str, str]:
    """What each file in the key folder holds."""
    return {path.name: path.read_text(encoding="utf-8") for path in sorted(folder.iterdir())}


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
        # neither the key nor its umask in the shell. The block ignores Control-Z at the prompt:
        # stopped there and resumed with `fg`, it would show the key as it is pasted. A `fg`
        # typed there all the same is refused like any line that cannot be a key, and an old
        # `pro.curl` stays until the key comes. Fake key only.
        for name, (shell, options, prelude) in pty_variants(self).items():
            for ending, suspend in (("\n", False), ("", False), ("\n", True)):
                with tempfile.TemporaryDirectory() as home:
                    label = (name, repr(ending), "Control-Z" if suspend else "")
                    history = Path(home, "history")
                    environment = {
                        "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                        "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                    }
                    folder = Path(home, ".config", "brane-deepl")
                    old = {"pro.curl": "old\n"} if suspend else {}
                    if suspend:
                        folder.mkdir(parents=True, mode=0o700)
                        (folder / "pro.curl").write_text("old\n", encoding="utf-8")
                    missed, screen, status = paste_on_a_pty(
                        [shell, *options], environment, prelude, "\n".join(KEY_LINES) + ending,
                        FREE_KEY, suspend=suspend,
                        checkpoint=lambda folder=folder, old=old, label=label: self.assertEqual(
                            _files(folder) if folder.exists() else {}, old, label),
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertNotIn(FREE_KEY, screen, label)
                    self.assertNotRegex(screen, r"Stopped|suspended", label)
                    self.assertIn("DeepL key file: free.curl", screen, label)
                    self.assertIn(CLEAN, screen, label)
                    if name in BRACKETED:
                        self.assertIn(PASTE_MODE_ON.decode(), screen, label)
                    self.assertTrue(history.exists(), label)
                    recorded = history.read_text(encoding="utf-8", errors="replace")
                    self.assertIn("read -rs DEEPL_KEY", recorded, label)
                    self.assertNotIn(FREE_KEY, recorded, label)
                    self.assertEqual(_files(folder), {**old, "free.curl": _header(FREE_KEY)}, label)
                    # No other file holds the key, the trap's log included: the trap with `set -T`
                    # ran in the block until `trap - DEBUG`, after `trap '' TSTP`.
                    self.assertEqual(files_holding(home, FREE_KEY, folder / "free.curl"), [], label)
                    if "set -T" in name:
                        logged = Path(home, TRAP_LOG).read_text(encoding="utf-8").splitlines()
                        self.assertIn("TSTP", logged, label)

    def test_control_c_after_pasting_the_key_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted key, and the subshell ends.
        # zsh skips the rest of a brace group after Control-C, so braces would have left the
        # umask changed and an empty DEEPL_KEY set. Fake key only.
        for name, (shell, options, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                history = Path(home, "history")
                environment = {
                    "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(history),
                }
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], environment, prelude, "\n".join(KEY_LINES) + "\n",
                    FREE_KEY, interrupt=True,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertIn(CLEAN, screen, name)
                self.assertNotIn(FREE_KEY, screen, name)
                self.assertNotIn(FREE_KEY, history.read_text(encoding="utf-8", errors="replace"),
                                 name)
                self.assertEqual(list(Path(home, ".config", "brane-deepl").iterdir()), [], name)

    def test_control_d_after_pasting_the_key_saves_nothing_and_keeps_the_old_file(self) -> None:
        # Control-D instead of Return ends the loop: `read` hands back the pasted key without a
        # line break and fails (zsh at the first Control-D, bash at the second), and
        # `{ DEEPL_KEY=; break; }` drops it. An old key file stays as it was. The report counts
        # only as printed after the block's last question, past its echo. Fake key only.
        for name, (shell, options, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                environment = {
                    "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
                }
                folder = Path(home, ".config", "brane-deepl")
                folder.mkdir(parents=True, mode=0o700)
                (folder / "free.curl").write_text("old\n", encoding="utf-8")
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], environment, prelude, "\n".join(KEY_LINES) + "\n",
                    FREE_KEY, end_of_input=True,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertEqual(printed_after_the_question(screen, NOT_SAVED), 1, name)
                self.assertNotIn(FREE_KEY, screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertEqual(_files(folder), {"free.curl": "old\n"}, name)

    def test_a_second_paste_of_the_block_is_refused_and_leaves_the_shell_as_it_was(self) -> None:
        # The clipboard usually still holds the block, so a user may paste it again at the
        # prompt. Each of its lines is refused there and asked for again, so none runs in the
        # user's own shell: the shell keeps its options (`$-`, with job control, xtrace and
        # allexport on), its umask, its traps and its DEEPL_KEY, and only the key pasted after
        # them is saved, and in no other file. Fake key only.
        state = ('printf \'CHECK:[%s][%s][%s][%s]\\n\' "$-" "$(umask)" "${DEEPL_KEY-unset}" '
                 '"$(trap)"')
        for name, (shell, options, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                environment = {
                    "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
                }
                user = (f"{prelude}; PS4='+ '; trap ': user trap' DEBUG; DEEPL_KEY=kept; "
                        f"set -x -a; {state}")
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], environment, user, "\n".join(KEY_LINES) + "\n",
                    FREE_KEY, paste_again=True, check=state,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                before, after = re.findall(r"CHECK:\[(?!%s)[^\r\n]*", screen)
                self.assertEqual(after, before, name)
                flags, mask, value, traps = before[len("CHECK:["):-1].split("][")
                self.assertTrue({"m", "x", "a"} <= set(flags), (name, flags))
                self.assertEqual((mask[-3:], value), ("022", "kept"), name)
                self.assertIn(": user trap", traps, name)
                self.assertNotIn(FREE_KEY, screen, name)
                folder = Path(home, ".config", "brane-deepl")
                self.assertEqual(_files(folder), {"free.curl": _header(FREE_KEY)}, name)
                self.assertEqual(files_holding(home, FREE_KEY, folder / "free.curl"), [], name)

    def test_control_z_while_the_key_is_saved_stops_the_block_and_fg_resumes_it(self) -> None:
        # `trap - TSTP` gives Control-Z back once the key is read: Control-Z then stops the block
        # while it runs a command, here a stand-in `rm` that waits for `fg`, and `fg` resumes it;
        # without the line, nothing stops here. The stand-in ignores Control-Z, so that only the
        # block stops: in zsh 5.9, `fg` resuming a subshell together with its stopped command can,
        # rarely, leave the subshell spinning (a race in zsh, seen in a plain `( ... )` as well;
        # see waiting_stand_in). Fake key only.
        for name, (shell, options, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                Path(home, "tools").mkdir()
                waiting_stand_in(Path(home, "tools", "rm"), "/bin/rm")
                environment = {
                    "HOME": home, "PATH": f"{home}/tools:/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
                }
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], environment, prelude, "\n".join(KEY_LINES) + "\n",
                    FREE_KEY, stop_at=WAITS,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertRegex(screen, r"suspended|Stopped", name)
                self.assertIn("DeepL key file: free.curl", screen, name)
                self.assertNotIn(FREE_KEY, screen, name)
                self.assertIn(CLEAN, screen, name)
                key_file = Path(home, ".config", "brane-deepl", "free.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(FREE_KEY), name)
                self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, name)
                self.assertEqual(files_holding(home, FREE_KEY, key_file), [], name)

    @unittest.skipUnless(core_files_land_here(), "core files do not land as `core` here")
    def test_control_backslash_while_the_key_is_saved_leaves_no_core_file(self) -> None:
        # With core files on in the user's shell, Control-\ after the read ended the block with a
        # core file in the current folder that held the key. `ulimit -c 0` turns them off for the
        # block and the commands it runs, here a stand-in `rm` that waits. First, as a positive
        # control, a `sh` dumps core in that folder (`; :` keeps the shell from exec'ing it, and its
        # message is hidden), so the test fails if no core file would land there at all. Only where
        # a core file lands as `core` in the current folder, as on Linux with a core_pattern of
        # `core`. Fake key only.
        for name, (shell, options, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                tools = Path(home, "tools")
                tools.mkdir()
                # The stand-in gets Control-\ too. With core files off for it alone, its own core
                # file cannot take the place of the block's: both would be `core` in this folder,
                # written at once, and one of the two dumps can then fail (the kernel removes `core`
                # and creates it anew, exclusively), so that the shell says "Quit" without "(core
                # dumped)".
                waiting_stand_in(tools / "waiting-rm", "/bin/rm")
                Path(tools, "rm").write_text(
                    f'#!/bin/sh\nulimit -c 0\nexec "{tools}/waiting-rm" "$@"\n', encoding="utf-8"
                )
                Path(tools, "rm").chmod(0o755)
                environment = {
                    "HOME": home, "PATH": f"{tools}:/usr/bin:/bin", "TERM": "xterm-256color",
                    "LANG": "C", "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
                }
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], environment,
                    prelude + "; ulimit -c unlimited; mkdir ~/cwd; cd ~/cwd; "
                    "(sh -c 'kill -QUIT $$'; :) 2>/dev/null",
                    "\n".join(KEY_LINES) + "\n", FREE_KEY, quit_at=WAITS,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertTrue(Path(home, "cwd", "core").is_file(), name)
                self.assertNotIn("core dumped", screen, name)
                self.assertEqual(files_holding(home, FREE_KEY), [], name)
                self.assertNotIn(FREE_KEY, screen, name)
                self.assertIn(CLEAN, screen, name)

    def test_tmout_ending_the_read_ends_the_block_with_its_not_saved_report(self) -> None:
        # bash's TMOUT, often set read-only on shared servers, also ends `read` after as many
        # seconds: the loop then ends with no key, and the block's last line says that nothing was
        # saved, so the user knows not to paste the key at the shell's prompt, where it would show
        # and go into the history. A key pasted but not entered by then stays in the terminal's
        # input and comes up on the shell's command line, where Return would run it and put it in
        # the history (seen in bash 3.2.57 and 5.2.15, not tested here); the setup pages say to drop
        # it with Control-C, not Return: Control-U would keep it in readline's kill ring, from which
        # Control-Y brings it back. The block sets no timeout of its own on `read`: overriding an
        # administrator's TMOUT is not its to do. TMOUT ends the user's shell, too, after as many
        # seconds at its prompt, so the harness types the check at once. Nothing is pasted at the
        # key prompt.
        shell, options, prelude = pty_variants(self)["bash"]
        with tempfile.TemporaryDirectory() as home:
            environment = {
                "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color", "LANG": "C",
                "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
            }
            missed, screen, status = paste_on_a_pty(
                [shell, *options], environment, f"{prelude}; readonly TMOUT=5",
                "\n".join(KEY_LINES) + "\n", "",
            )
            self.assertEqual(missed, [], screen)
            self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
            self.assertEqual(printed_after_the_question(screen, NOT_SAVED), 1)
            self.assertIn(CLEAN, screen)
            self.assertEqual(_files(Path(home, ".config", "brane-deepl")), {})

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
            self.assertIn("Control-Z does nothing at the prompt", after, path.name)
            self.assertIn("Control-C cancels the block", after, path.name)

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
        self.assertEqual(len(KEY_LINES), 19)
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset DEEPL_KEY DEEPL_FILE")
        # Its second line, in every copy, turns off job control in the block (zsh with POSIX_JOBS
        # leaves it on there: `read` fails, and the trap is refused), makes Control-Z do nothing at
        # the prompt (stopped there and resumed with `fg`, the block went on waiting with the
        # terminal's echo on), drops a DEBUG trap that `set -T` or `extdebug` passed on (in bash 5.1
        # and 5.2 it handed the terminal back to the shell after `chmod`, and the block stopped in
        # `read -rs`; in any bash it could read the key from `$_` after the save line), and turns
        # off core files (with them on, Control-\ after the read left one that held the key).
        self.assertEqual(KEY_LINES[2], "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0")
        # Both names start empty, so the lines after the loop run under `set -u` too. The loop asks
        # with a visible prompt and reads without echo; the end of input ends it with nothing, even
        # after a key typed without a line break.
        self.assertEqual(
            KEY_LINES[3:11],
            (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}", "umask 077",
             "DEEPL_KEY= DEEPL_FILE=", 'while [ -z "$DEEPL_KEY" ]; do',
             f"  printf '{KEY_PROMPT}'", "  read -rs DEEPL_KEY || { DEEPL_KEY=; break; }",
             "  printf '\\n'"),
        )
        # In the loop, a line not shaped like a DeepL key is cleared and asked for again:
        # hexadecimal digits and hyphens only, in groups of 8, 4, 4, 4 and 12, alone or before
        # `:fx`. The digits are listed one by one: in a UTF-8 locale, macOS's bash 3.2 lets a range
        # such as A-Z match accented and full-width letters. `?` matches a hyphen too, so the first
        # line also refuses more than four of them: 36 hyphens were saved as a key.
        self.assertEqual(
            KEY_LINES[11:14],
            ('  case "${DEEPL_KEY%:fx}" in *[^0123456789abcdefABCDEF-]*|*-*-*-*-*-*) '
             "DEEPL_KEY= ;; esac",
             '  case "${DEEPL_KEY%:fx}" in ????????-????-????-????-????????????) ;; '
             "*) DEEPL_KEY= ;; esac",
             "done"),
        )
        # Once the key is read, Control-Z stops the block again, with `rm` or `chmod`, and `fg`
        # resumes it; ignored, zsh's block waited without end for a stopped command.
        self.assertEqual(KEY_LINES[14], "trap - TSTP")
        # The suffix picks the file.
        self.assertEqual(
            KEY_LINES[15],
            'case "$DEEPL_KEY" in *:fx) DEEPL_FILE=free.curl ;; ?*) DEEPL_FILE=pro.curl ;; esac',
        )
        # printf is a shell builtin in zsh and bash, so the key reaches no program's argv, and
        # the file holds exactly the one header line that curl reads with -K.
        words = shlex.split(KEY_LINES[16])
        # `command rm -f` first removes an old file or a link in its place, so nothing is written
        # through a link, and runs no `rm` alias or function of the user's shell, such as a trash
        # wrapper that would keep the old file; `>|` writes even under noclobber; a failure clears
        # the name it reports.
        self.assertEqual(
            words[:12],
            ["[", "-n", "$DEEPL_FILE", "]", "&&", "command", "rm", "-f",
             f"{CONFIG_HOME}/$DEEPL_FILE", "&&", "printf",
             'header = "Authorization: DeepL-Auth-Key %s"\\n'],
        )
        self.assertEqual(words[12:15], ["$DEEPL_KEY", ">|", f"{CONFIG_HOME}/$DEEPL_FILE"])
        self.assertEqual(words[-2:], ["||", "DEEPL_FILE="])
        # No `unset` at the end: the key ends with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "DEEPL_KEY" in line],
                         [line.strip() for line in KEY_LINES if "DEEPL_KEY" in line] * 2)

    def test_the_key_block_fits_in_the_terminal_input_queue_of_macos(self) -> None:
        # macOS's bash 3.2 has no bracketed paste, and on a busy Mac it at times garbled a pasted
        # block past its 1,024th byte: in this batch, skill.activecampaign's block padded to 1,064
        # bytes arrived garbled in 3 of 36 pastes and padded to 1,200 in 15 of 36, never at 760 to
        # 1,040 bytes (0 of 96), as skill.trello's tests record. Each copy, with its last line
        # break, as a user copies it, stays within 1,024 bytes; should the block grow past that,
        # shorten it without dropping a part that protects the key.
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh")
                      if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertTrue(blocks[0].endswith(")\n"), path.name)
            self.assertLessEqual(len(blocks[0].encode()), 1024, path.name)

    def test_key_lines_neither_trace_nor_export_the_key_nor_allow_core_files(self) -> None:
        # A user's shell may trace commands (`set -x`), export every variable (`set -a`) or already
        # export the block's names. The first line turns tracing and exporting off and drops the
        # names, for the block only, so no trace shows the key and `mkdir` and `chmod` never receive
        # it. The stand-ins log their environment and run the real commands. Where the hard
        # core-file limit is unlimited, the shell turns core files on and logs its own limit,
        # `unlimited`, and the stand-ins log the one they inherit: the second line's `ulimit -c 0`
        # turns them off for what the block runs, and without it they inherit `unlimited`, on macOS
        # too, where the Control-\ test skips. Under a lower hard limit, bash refuses
        # `ulimit -c unlimited` and zsh stops there, so the stand-ins could inherit 0 without the
        # line too: that check reports a skip, and the others still run. The shell also has an `rm`
        # function, then an `rm` alias, that record any call: a user's wrapper that moves files to a
        # trash folder would keep the old key file there. `command rm` skips both and runs the
        # stand-in. Fake key only.
        key = FREE_KEY
        if not (cores := core_files_can_be_turned_on()):
            with self.subTest("the core-file limit that the stand-ins inherit"):
                self.skipTest("the runner's hard core-file limit is not unlimited")
        wrappers = {"function": 'rm() { echo "$@" >> ~/rm-calls; }',
                    "alias": "shopt -s expand_aliases 2>/dev/null; alias rm='echo >> ~/rm-calls'"}
        runs = [(f"{shell}, rm {kind}", command, wrapper)
                for shell, command in _shells().items() for kind, wrapper in wrappers.items()]
        for label, command, wrapper in runs:
            with tempfile.TemporaryDirectory() as home:
                tools, log = Path(home, "tools"), Path(home, "environments")
                tools.mkdir()
                for name in ("mkdir", "rm", "chmod"):
                    (tools / name).write_text(
                        f'#!/bin/sh\n{{ /usr/bin/env; printf "core: %s\\n" "$(ulimit -c)"; }}'
                        f' >> "{log}"\nexec /bin/{name} "$@"\n',
                        encoding="utf-8",
                    )
                    (tools / name).chmod(0o755)
                prelude = (f"PATH={tools}:/usr/bin:/bin\n{wrapper}\nulimit -c unlimited\n"
                           f'printf "shell core: %s\\n" "$(ulimit -c)" >> "{log}"\n'
                           "export DEEPL_KEY=old DEEPL_FILE=old\nset -x -a\n")
                # zsh parses a whole -c string before running it: aliases need a script file.
                script = Path(home, "script")
                script.write_text(prelude + "\n".join(KEY_LINES) + "\n", encoding="utf-8")
                result = subprocess.run(
                    [*command[:-1], str(script)], input=key + "\n",
                    capture_output=True, text=True, cwd=home, timeout=30, check=False,
                    env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
                )
                self.assertEqual(result.returncode, 0, (label, result.stderr))
                self.assertTrue(result.stdout.endswith("DeepL key file: free.curl\n"), label)
                self.assertFalse(Path(home, "rm-calls").exists(), label)
                self.assertNotIn(key, result.stdout + result.stderr, label)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, label)  # mkdir, chmod, rm, chmod
                self.assertNotRegex(environments, r"(?m)^DEEPL_(KEY|FILE)=", label)
                if cores:  # the shell's own limit, then the one that the stand-ins inherited
                    limits = re.findall(r"(?m)^(shell )?core: (.*)$", environments)
                    self.assertEqual(limits[0], ("shell ", "unlimited"), label)
                    self.assertEqual(limits[1:], [("", "0")] * 4, label)
                self.assertEqual(
                    Path(home, ".config", "brane-deepl", "free.curl").read_text(encoding="utf-8"),
                    f'header = "Authorization: DeepL-Auth-Key {key}"\n', label,
                )

    def test_key_lines_route_each_key_to_its_file_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake keys in a temporary home, without the user's
        # startup files; nothing here runs curl or contacts DeepL. A value that cannot be a key
        # is asked for again, and the end of input then saves nothing.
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
                # The prompt, and the line break after the hidden input; after a value that
                # cannot be a key, the prompt once more, where the end of input ends the loop.
                asked = KEY_PROMPT + "\n" + ("" if expected else KEY_PROMPT)
                self.assertEqual(
                    result.stdout,
                    f"{asked}DeepL key file: {expected or 'none; this key was not saved'}\n",
                    label,
                )
                if expected is None:
                    self.assertEqual(written, [], label)
                    continue
                self.assertEqual(written, [expected], label)
                key_file = folder / expected
                self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                self.assertEqual(
                    key_file.read_text(encoding="utf-8"),
                    f'header = "Authorization: DeepL-Auth-Key {key.strip()}"\n',
                    label,
                )

    def test_the_end_of_input_right_after_a_key_saves_nothing(self) -> None:
        # What Control-D after a pasted key does in a terminal: `read` hands back the key
        # without a line break and fails, and the loop drops it. A user's shell may also have
        # `set -u` (zsh's NO_UNSET), under which a name never set stops the block before its
        # report, and `set -e`, under which a block that ends in a failure ends the shell too: the
        # block starts both names empty and ends with status 0 when nothing is saved. Fake keys
        # only.
        script = "\n".join(KEY_LINES)
        shells = dict(_shells())
        for name, command in list(shells.items()):
            for flags in ("-u", "-eu"):
                shells[f"{name} {flags}"] = [*command[:-1], flags, command[-1]]
        for shell, command in shells.items():
            for typed, asked in ((FREE_KEY, KEY_PROMPT), (PRO_KEY, KEY_PROMPT),
                                 ("\n" + FREE_KEY, KEY_PROMPT + "\n" + KEY_PROMPT)):
                with tempfile.TemporaryDirectory() as home:
                    result = subprocess.run(
                        [*command, script], input=typed, capture_output=True, text=True,
                        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
                        cwd=home, timeout=30, check=False,
                    )
                    label = (shell, typed)
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertEqual(
                        result.stdout, asked + "DeepL key file: none; this key was not saved\n",
                        label,
                    )
                    self.assertEqual(_files(Path(home, ".config", "brane-deepl")), {}, label)

    def test_key_lines_replace_a_key_under_noclobber_and_report_a_failed_write(self) -> None:
        # Some users set noclobber in their shell, an old key file may be read-only or a link to a
        # file elsewhere, and a write can fail. None of them may leave an old key in place, write
        # through a link, or end in a report of a file that was not written. Fake keys only.
        script = "\n".join(KEY_LINES)
        for shell, command in _shells().items():
            for key, name, existing in ((FREE_KEY, "free.curl", "file"),
                                        (FREE_KEY, "free.curl", "read-only file"),
                                        (PRO_KEY, "pro.curl", "link"),
                                        (PRO_KEY, "pro.curl", "folder")):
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
                "subshell", "Control-C", "`set +x +a`", "`command rm -f`", "symbolic link",
                "`drwx------`", "`-rw-------`", "history reference", "without `~`",
                "without personal data", "Deactivate key",
                "`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, acts in the block only",
                "turns off core files", "`ulimit -c unlimited`", "Control-\\ while the block runs",
                "a core file, in the current folder or wherever the system keeps them", "zsh 5.9",
                "does not come back after that `fg`", "may or may not have written the new one",
                "turns off job control in the block", "makes Control-Z do nothing",
                "resumed with `fg`", "drops a DEBUG trap", "`POSIX_JOBS`", "`set -T`",
                "show its prompt and end at once", "hand the terminal back to",
                "stop in `read -rs`", "`extdebug`", "bash 5.1 and 5.2",
                "Control-Z does nothing at the prompt", "Control-C cancels the block",
                "32 hexadecimal digits in groups of 8, 4, 4, 4 and 12", "`fg` typed",
                "pasted a second time", "Control-D ends the loop and drops what",
                "an old key file stays as it was", "`trap - TSTP`, right after the loop",
                "gives Control-Z back once the key is read", "`fg` resumes it",
                "`case` line after the loop picks the file",
                "`DEEPL_KEY= DEEPL_FILE=`, before the loop, starts both names empty", "`set -u`",
                "if it also has `set -e`, would exit", "more than four hyphens", "`TMOUT`",
                "Control-C, not Return, to drop it", "Control-Y brings it back", "trash folder",
                "Control-U would keep it in the shell's kill ring",
                "not an alias or function of the same name", "The block is for bash or zsh",
                "`read -s` does not hide the key", "the terminal shows it",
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
