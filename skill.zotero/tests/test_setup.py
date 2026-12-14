"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import json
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

from tests.policy import classify
from tests.server import FORBIDDEN_BODY, Recorder, local_prefix_to, serve, system_curl
from tests.support import (
    COMMANDS_MD,
    CONFIG_FILE,
    CONFIG_HOME,
    CONFIG_INDEX,
    CURL_CHECK_LINE,
    DOCUMENTS,
    ENV_LINE,
    FOLDER_CHECK_LINE,
    HEADER_FORMAT,
    INSTALL_LINES,
    KEY_CHECK_URL,
    KEY_LINES,
    KEY_PROMPT,
    LOCAL_CHECK_LINE,
    LOCAL_PREFIX,
    README_MD,
    REMOVE_LINE,
    ROUTES,
    SETUP_MD,
    SKILL_MD,
    URLS,
    USER_TERMINAL_LINES,
    WEB_CHECK_LINE,
    WEB_PREFIX,
    fenced_blocks,
    normalized,
    prose,
    read_text,
    request,
    section,
    sh_lines,
    url,
)
from tests.terminal import (
    BRACKETED,
    CLEAN,
    PASTE_MODE_OFF,
    PASTE_MODE_ON,
    TRAP_LOG,
    WAITS,
    bash_and_zsh,
    core_files_can_be_turned_on,
    core_files_land_here,
    files_holding,
    locales_to_try,
    paste_on_a_pty,
    printed_after_the_question,
    pty_env,
    pty_variants,
    run_key_lines,
    waiting_stand_in,
)

# Fake keys only, in the shape that Zotero's server makes, 24 ASCII letters and digits, built
# from pieces so that no file holds a key-shaped run.
KEY = "TestKey0" + "AbCdEfGh" + "12345678"
OTHER_KEY = "ZYXWVUTS" + "rqponmlk" + "98765432"
DIGITS = "0123456789" * 2 + "0123"
# Each value typed at `read -rs`, and the key it saves: `read` drops spaces around the line.
SAVED = {KEY: KEY, OTHER_KEY: OTHER_KEY, DIGITS: DIGITS, "  " + KEY + "  ": KEY}
# Values that would break the file's quoted line, or are not 24 characters long, such as a
# `fg` typed at the prompt out of habit. The letters outside A to Z are ones that a range such
# as A-Z matches in macOS's bash 3.2 under a UTF-8 locale: an accented letter, a sharp s and
# full-width letters. Each of those values is 24 characters long, so only the spelled-out class
# of the `case` line refuses it there, as it does the Left arrow key pressed at the hidden
# prompt, which puts ESC [ D into the line.
REFUSED = (
    "", KEY[:23], KEY + "x", KEY[:12] + " " + KEY[12:23], KEY[:23] + '"', KEY[:23] + "\\",
    KEY[:23] + "'", KEY[:23] + "$", KEY[:19] + "$(id)", "`id`" + KEY[:20], KEY[:23] + "-",
    KEY[:23] + ",", KEY[:23] + "\t", "fg",
    KEY[:23] + "\u00e9", "\u00c9" + KEY[:23], KEY[:10] + "\u00df" + KEY[10:23],
    KEY[:8] + "\uff41" + KEY[8:23], KEY[:23] + "\uff21", KEY[:21] + "\x1b[D",
)
NOTHING_SAVED = "Zotero key file: none; nothing was saved\n"
SAVED_REPORT = "Zotero key file: zotero.curl\n"
# What the key line prints for one line typed at it: its prompt, and the line break after the
# hidden input.
ASKED = KEY_PROMPT + "\n"


def _header(key: str) -> str:
    """The file's one line, which curl reads as the header to send."""
    return HEADER_FORMAT % key + "\n"


def _files(folder: Path) -> dict[str, str]:
    """What each file in the key folder holds; nothing if there is no folder yet."""
    if not folder.exists():
        return {}
    return {path.name: path.read_text(encoding="utf-8") for path in sorted(folder.iterdir())}


def _setup_message(path: Path) -> list[str]:
    return [
        block for block in fenced_blocks(read_text(path), "text")
        if block.startswith("Zotero setup")
    ]


class UserTerminalTests(unittest.TestCase):
    def test_a_pasted_key_block_keeps_the_key_off_the_screen_and_out_of_history(self) -> None:
        # The setup says: paste the block and press Return, then paste the key when the block
        # asks for it. A pasted block behaves differently per shell: macOS's bash 3.2 (and zsh
        # without bracketed paste) runs a block that ends in a line break at once, so that Return
        # reaches the read, while zsh with bracketed paste (the macOS default) waits for it. The
        # parentheses and the loop that asks again after an empty line keep the key out of the
        # prompt in every case, with or without the block's last line break, and the subshell
        # leaves neither the key nor its umask in the shell. The block ignores Control-Z at the
        # prompt: stopped there and resumed with `fg`, it would show the key as it is pasted. A
        # `fg` typed there all the same is refused like any line that is not a key, and an old
        # key file stays until the key comes. Fake keys only, and no curl.
        for name, (shell, options, prelude) in pty_variants(self).items():
            bracketed = name in BRACKETED
            for ending, suspend in (("\n", False), ("", False), ("\n", True)):
                label = (name, repr(ending), "Control-Z" if suspend else "")
                with tempfile.TemporaryDirectory() as home:
                    folder = Path(home, ".config", "brane-zotero")
                    old = {"zotero.curl": _header(OTHER_KEY)} if suspend else {}
                    if suspend:
                        folder.mkdir(parents=True, mode=0o700)
                        (folder / "zotero.curl").write_text(_header(OTHER_KEY), encoding="utf-8")
                    missed, screen, status = paste_on_a_pty(
                        [shell, *options], pty_env(home), prelude,
                        "\n".join(KEY_LINES) + ending, KEY, suspend=suspend,
                        checkpoint=lambda folder=folder, old=old, label=label: self.assertEqual(
                            _files(folder), old, label),
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    self.assertNotIn(KEY, screen, label)
                    self.assertNotRegex(screen, r"Stopped|suspended", label)
                    self.assertIn(SAVED_REPORT.replace("\n", "\r\n"), screen, label)
                    self.assertIn(CLEAN, screen, label)
                    # The variant ran as named: the shell pasted in bracketed-paste mode in the
                    # variants named so and in zsh with POSIX_JOBS, and bash never did otherwise:
                    # macOS's bash 3.2 has no bracketed paste, and a newer bash has it on only
                    # until the prelude turns it off.
                    mode_on = PASTE_MODE_ON.decode()
                    if bracketed:
                        self.assertIn(mode_on, screen, label)
                    elif mode_on in screen:
                        # The mode goes off when the shell accepts the prelude, and stays off.
                        prelude_run = screen.index(PASTE_MODE_OFF.decode())
                        self.assertNotIn(mode_on, screen[prelude_run:], label)
                    if name.startswith("bash") and sys.platform == "darwin":
                        self.assertNotIn(mode_on, screen, label)
                    # A block that ran at once asked twice: the Return after it was an empty line.
                    # A `fg` typed at the prompt was asked again too. Each time, the hidden line
                    # leaves the prompt followed only by a line break; in the block's own echo a
                    # quote follows it.
                    self.assertEqual(screen.count(KEY_PROMPT + "\r\n"),
                                     (2 if ending and not bracketed else 1) + (1 if suspend else 0),
                                     label)
                    recorded = Path(home, "history").read_text(encoding="utf-8", errors="replace")
                    self.assertIn("read -rs ZOTERO_KEY", recorded, label)
                    self.assertNotIn(KEY, recorded, label)
                    self.assertEqual(_files(folder), {"zotero.curl": _header(KEY)}, label)
                    self.assertEqual(stat.S_IMODE((folder / "zotero.curl").stat().st_mode),
                                     0o600, label)
                    # No other file holds the key, the trap's log included: the trap with `set -T`
                    # ran in the block until `trap - DEBUG`, after `trap '' TSTP`.
                    self.assertEqual(files_holding(home, KEY, folder / "zotero.curl"), [], label)
                    if "set -T" in name:
                        logged = Path(home, TRAP_LOG).read_text(encoding="utf-8").splitlines()
                        self.assertIn("TSTP", logged, label)

    def test_control_c_after_pasting_the_key_leaves_nothing_behind(self) -> None:
        # Control-C instead of Return: the terminal drops the pasted key and the subshell ends;
        # with braces, zsh would skip the rest and leave the umask changed. Fake key, no curl.
        for name, (shell, options, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], pty_env(home), prelude, "\n".join(KEY_LINES) + "\n", KEY,
                    interrupt=True,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertIn(CLEAN, screen, name)
                self.assertNotIn(KEY, screen, name)
                recorded = Path(home, "history").read_text(encoding="utf-8", errors="replace")
                self.assertNotIn(KEY, recorded, name)
                self.assertEqual(list(Path(home, ".config", "brane-zotero").iterdir()), [], name)

    def test_control_d_after_pasting_the_key_saves_nothing_and_keeps_the_old_file(self) -> None:
        # Control-D instead of Return ends the loop: `read` hands back the pasted key without a
        # line break and fails (zsh at the first Control-D, bash at the second), and
        # `{ ZOTERO_KEY=; break; }` drops it. An old key file stays as it was. The report counts
        # only as printed after the block's last question, past its echo. Fake keys only.
        for name, (shell, options, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                folder = Path(home, ".config", "brane-zotero")
                folder.mkdir(parents=True, mode=0o700)
                (folder / "zotero.curl").write_text(_header(OTHER_KEY), encoding="utf-8")
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], pty_env(home), prelude, "\n".join(KEY_LINES) + "\n", KEY,
                    end_of_input=True,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertEqual(printed_after_the_question(screen, NOTHING_SAVED), 1, name)
                self.assertNotIn(KEY, screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertEqual(_files(folder), {"zotero.curl": _header(OTHER_KEY)}, name)

    def test_a_second_paste_of_the_block_is_refused_and_leaves_the_shell_as_it_was(self) -> None:
        # The clipboard usually still holds the block, so a user may paste it again at the
        # prompt. Each of its lines is refused there and asked for again, so none runs in the
        # user's own shell: the shell keeps its options (`$-`, with job control, xtrace and
        # allexport on), its umask, its traps and its ZOTERO_KEY, and only the key pasted after
        # them is saved, and in no other file. Fake key only.
        state = ('printf \'CHECK:[%s][%s][%s][%s]\\n\' "$-" "$(umask)" "${ZOTERO_KEY-unset}" '
                 '"$(trap)"')
        for name, (shell, options, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                user = (f"{prelude}; PS4='+ '; trap ': user trap' DEBUG; ZOTERO_KEY=kept; "
                        f"set -x -a; {state}")
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], pty_env(home), user, "\n".join(KEY_LINES) + "\n", KEY,
                    paste_again=True, check=state,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                before, after = re.findall(r"CHECK:\[(?!%s)[^\r\n]*", screen)
                self.assertEqual(after, before, name)
                flags, mask, value, traps = before[len("CHECK:["):-1].split("][")
                self.assertTrue({"m", "x", "a"} <= set(flags), (name, flags))
                self.assertEqual((mask[-3:], value), ("022", "kept"), name)
                self.assertIn(": user trap", traps, name)
                self.assertNotIn(KEY, screen, name)
                folder = Path(home, ".config", "brane-zotero")
                self.assertEqual(_files(folder), {"zotero.curl": _header(KEY)}, name)
                self.assertEqual(files_holding(home, KEY, folder / "zotero.curl"), [], name)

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
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], pty_env(home, f"{home}/tools:/usr/bin:/bin"), prelude,
                    "\n".join(KEY_LINES) + "\n", KEY, stop_at=WAITS,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertRegex(screen, r"suspended|Stopped", name)
                self.assertIn(SAVED_REPORT.replace("\n", "\r\n"), screen, name)
                self.assertNotIn(KEY, screen, name)
                self.assertIn(CLEAN, screen, name)
                key_file = Path(home, ".config", "brane-zotero", "zotero.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(KEY), name)
                self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, name)
                self.assertEqual(files_holding(home, KEY, key_file), [], name)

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
                missed, screen, status = paste_on_a_pty(
                    [shell, *options], pty_env(home, f"{tools}:/usr/bin:/bin"),
                    prelude + "; ulimit -c unlimited; mkdir ~/cwd; cd ~/cwd; "
                    "(sh -c 'kill -QUIT $$'; :) 2>/dev/null",
                    "\n".join(KEY_LINES) + "\n", KEY, quit_at=WAITS,
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertTrue(Path(home, "cwd", "core").is_file(), name)
                self.assertNotIn("core dumped", screen, name)
                self.assertEqual(files_holding(home, KEY), [], name)
                self.assertNotIn(KEY, screen, name)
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
            missed, screen, status = paste_on_a_pty(
                [shell, *options], pty_env(home), f"{prelude}; readonly TMOUT=5",
                "\n".join(KEY_LINES) + "\n", "",
            )
            self.assertEqual(missed, [], screen)
            self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0)
            self.assertEqual(printed_after_the_question(screen, NOTHING_SAVED), 1)
            self.assertIn(CLEAN, screen)
            self.assertEqual(_files(Path(home, ".config", "brane-zotero")), {})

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
                    r"(^| )-[kvoLHdFX]( |$)|--insecure|--trace|--data|\becho\b|\bexport\b"
                    r"|\bsudo\b|\bcat\b|history|\bset -x\b|[?&]key=",
                    (path.name, line),
                )

    def test_the_key_is_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        # The shell reads the whole block, up to `)`, before it runs any line of it, and runs it
        # in a subshell whose first line turns off tracing and exporting and drops the names.
        self.assertEqual(len(KEY_LINES), 19)
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset ZOTERO_KEY ZOTERO_FILE")
        # Its second line, in every copy, turns off job control in the block (zsh with POSIX_JOBS
        # leaves it on there: `read` fails, and the trap is refused), makes Control-Z do nothing at
        # the prompt (stopped there and resumed with `fg`, the block went on waiting with the
        # terminal's echo on), drops a DEBUG trap that `set -T` or `extdebug` passed on (in bash 5.1
        # and 5.2 it handed the terminal back to the shell after `chmod`, and the block stopped in
        # `read -rs`; in any bash it could read the key from `$_` after the save line), and turns
        # off core files (with them on, Control-\ after the read left one that held the key).
        self.assertEqual(KEY_LINES[2], "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0")
        # Both names start empty, so the lines after the loop run under `set -u` too. The loop
        # asks with a visible prompt, reads without echo and asks again after an empty line, so
        # the Return after the paste never counts as the key; the end of input ends it with
        # nothing, even after a key typed without a line break.
        self.assertEqual(
            KEY_LINES[3:11],
            (f"mkdir -p -m 700 {CONFIG_HOME}", f"chmod 700 {CONFIG_HOME}", "umask 077",
             "ZOTERO_KEY= ZOTERO_FILE=", 'while [ -z "$ZOTERO_KEY" ]; do',
             f"  printf '{KEY_PROMPT}'", "  read -rs ZOTERO_KEY || { ZOTERO_KEY=; break; }",
             "  printf '\\n'"),
        )
        self.assertEqual(KEY_PROMPT, "Zotero API key (hidden), then Return: ")
        # In the loop, a line that is not ASCII letters and digits only, exactly 24 of them, is
        # cleared and asked for again. The characters are listed one by one: in a UTF-8 locale,
        # macOS's bash 3.2 lets a range such as A-Z match accented and full-width letters.
        self.assertEqual(
            KEY_LINES[11:14],
            ('  case "$ZOTERO_KEY" in '
             "*[^0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz]*) ZOTERO_KEY= ;; "
             "esac",
             "  [ ${#ZOTERO_KEY} -eq 24 ] || ZOTERO_KEY=", "done"),
        )
        # Once the key is read, Control-Z stops the block again, with `rm` or `chmod`, and `fg`
        # resumes it; ignored, zsh's block waited without end for a stopped command. Only a key
        # names the file.
        self.assertEqual(KEY_LINES[14:16],
                         ("trap - TSTP", '[ -n "$ZOTERO_KEY" ] && ZOTERO_FILE=zotero.curl'))
        # printf is a shell builtin in zsh and bash, so the key reaches no program's argv, and
        # the file holds exactly the one header line that curl reads with -K. `command rm -f`
        # first removes an old file or a link in its place, and runs no `rm` alias or function of
        # the user's shell, such as a trash wrapper that would keep the old file; `>|` writes
        # even under noclobber, and any failure clears the name that the last line reports.
        target = f"{CONFIG_HOME}/$ZOTERO_FILE"
        self.assertEqual(
            shlex.split(KEY_LINES[16]),
            ["[", "-n", "$ZOTERO_FILE", "]", "&&", "command", "rm", "-f", target, "&&", "printf",
             'header = "Zotero-API-Key: %s"\\n', "$ZOTERO_KEY", ">|", target, "&&", "chmod",
             "600", target, "||", "ZOTERO_FILE="],
        )
        self.assertEqual(shlex.split(KEY_LINES[17]),
                         ["printf", "Zotero key file: %s\\n", "${ZOTERO_FILE:-none; nothing was saved}"])
        # No `unset` at the end: the key ends with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "ZOTERO_" in line],
                         [line.strip() for line in KEY_LINES if "ZOTERO_" in line] * 2)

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
        # A shell that traces (`set -x`), exports everything (`set -a`) or already exports the
        # names: the first line keeps the key out of the trace and out of the environment of
        # `mkdir`, `rm` and `chmod`, whose stand-ins log it. Where the hard core-file limit is
        # unlimited, the shell turns core files on and logs its own limit, `unlimited`, and the
        # stand-ins log the one they inherit: the second line's `ulimit -c 0` turns them off for
        # what the block runs, and without it they inherit `unlimited`, on macOS too, where the
        # Control-\ test skips. Under a lower hard limit, bash refuses `ulimit -c unlimited` and zsh
        # stops there, so the stand-ins could inherit 0 without the line too: that check reports a
        # skip, and the others still run. The shell also has an `rm` function, then an `rm` alias,
        # that record any call: a user's wrapper that moves files to a trash folder would keep the
        # old key file there. `command rm` skips both and runs the stand-in. Fake key only.
        if not (cores := core_files_can_be_turned_on()):
            with self.subTest("the core-file limit that the stand-ins inherit"):
                self.skipTest("the runner's hard core-file limit is not unlimited")
        wrappers = {"function": 'rm() { echo "$@" >> ~/rm-calls; }',
                    "alias": "shopt -s expand_aliases 2>/dev/null; alias rm='echo >> ~/rm-calls'"}
        runs = [(f"{shell}, rm {kind}", command, wrapper)
                for shell, command in bash_and_zsh().items() for kind, wrapper in wrappers.items()]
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
                           "export ZOTERO_KEY=old ZOTERO_FILE=old\nset -x -a\n")
                # zsh parses a whole -c string before running it: aliases need a script file.
                script = Path(home, "script")
                script.write_text(prelude + "\n".join(KEY_LINES) + "\n", encoding="utf-8")
                result = run_key_lines(command[:-1], str(script), home, KEY)
                self.assertEqual(result.returncode, 0, (label, result.stderr))
                self.assertTrue(result.stdout.endswith(SAVED_REPORT), label)
                self.assertFalse(Path(home, "rm-calls").exists(), label)
                self.assertNotIn(KEY, result.stdout + result.stderr, label)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, label)  # mkdir, chmod, rm, chmod
                self.assertNotRegex(environments, r"(?m)^ZOTERO_(KEY|FILE)=", label)
                if cores:  # the shell's own limit, then the one that the stand-ins inherited
                    limits = re.findall(r"(?m)^(shell )?core: (.*)$", environments)
                    self.assertEqual(limits[0], ("shell ", "unlimited"), label)
                    self.assertEqual(limits[1:], [("", "0")] * 4, label)
                key_file = Path(home, ".config", "brane-zotero", "zotero.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), _header(KEY), label)

    def test_key_lines_save_only_well_formed_keys_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake keys in a temporary home, without the user's startup
        # files, in the C locale and in a UTF-8 one; nothing here runs curl or contacts Zotero.
        script = "\n".join(KEY_LINES)
        shells = bash_and_zsh()
        self.assertIn("bash", shells)
        locales = locales_to_try()
        if sys.platform == "darwin":
            self.assertEqual(len(locales), 2, locales)
            self.assertIn("zsh", shells)
        cases = [*SAVED.items(), *((value, None) for value in REFUSED)]
        for shell, command in shells.items():
            for locale in locales:
                for value, saved in cases:
                    self._check_key_lines(command, script, (shell, locale, value), saved)

    def _check_key_lines(self, command: list[str], script: str, label: tuple[str, ...],
                         saved: str | None) -> None:
        _, locale, value = label
        with tempfile.TemporaryDirectory() as home:
            result = run_key_lines(command, script, home, value, locale)
            self.assertEqual(result.returncode, 0, (label, result.stderr))
            self.assertEqual(result.stderr, "", label)
            folder = Path(home, ".config", "brane-zotero")
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, label)
            written = sorted(entry.name for entry in folder.iterdir())
            if value.strip():
                self.assertNotIn(value.strip(), result.stdout, label)
            if saved is None:
                # The loop asks again after a line that cannot be a key, an empty one included,
                # and the end of the input then ends it.
                self.assertEqual(written, [], label)
                self.assertEqual(result.stdout, ASKED + KEY_PROMPT + NOTHING_SAVED, label)
                return
            self.assertEqual(written, ["zotero.curl"], label)
            self.assertEqual(result.stdout, ASKED + SAVED_REPORT, label)
            key_file = folder / "zotero.curl"
            self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
            self.assertEqual(key_file.read_text(encoding="utf-8"), _header(saved), label)

    def test_empty_lines_are_asked_again_and_the_end_of_input_saves_nothing(self) -> None:
        # The Return that a user presses after a block that ran at once is an empty line, and a
        # `fg` typed out of habit is no key: the block asks again instead of taking either. The
        # end of the input ends the loop with nothing saved, even right after a key without a
        # line break, as Control-D after a pasted key does in a terminal. A user's shell may also
        # have `set -u` (zsh's NO_UNSET), under which a name never set stops the block before its
        # report, and `set -e`, under which a block that ends in a failure ends the shell too: the
        # block starts both names empty and ends with status 0 when nothing is saved. Fake keys
        # only.
        script = "\n".join(KEY_LINES)
        shells = dict(bash_and_zsh())
        for name, command in list(shells.items()):
            for flags in ("-u", "-eu"):
                shells[f"{name} {flags}"] = [*command[:-1], flags, command[-1]]
        for shell, command in shells.items():
            for typed, stdout, saved in (
                ("\n\n" + KEY + "\n", ASKED * 3 + SAVED_REPORT, True),
                (" \n\t\n" + KEY + "\n", ASKED * 3 + SAVED_REPORT, True),
                ("", KEY_PROMPT + NOTHING_SAVED, False),
                ("fg\n" + KEY + "\n", ASKED * 2 + SAVED_REPORT, True),
                ("\n", ASKED + KEY_PROMPT + NOTHING_SAVED, False),
                (KEY, KEY_PROMPT + NOTHING_SAVED, False),
                ("\n" + KEY, ASKED + KEY_PROMPT + NOTHING_SAVED, False),
            ):
                label = (shell, typed)
                with tempfile.TemporaryDirectory() as home:
                    result = subprocess.run(
                        [*command, script], input=typed, capture_output=True, text=True,
                        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C", "LC_ALL": "C"},
                        cwd=home, timeout=30, check=False,
                    )
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertEqual(result.stdout, stdout, label)
                    key_file = Path(home, ".config", "brane-zotero", "zotero.curl")
                    self.assertEqual(key_file.exists(), saved, label)
                    if saved:
                        self.assertEqual(key_file.read_text(encoding="utf-8"), _header(KEY),
                                         label)

    def test_key_lines_replace_a_file_under_noclobber_and_report_a_failed_write(self) -> None:
        # Some users set noclobber in their shell, an old key file may be read-only or a link to a
        # file elsewhere, and a write can fail. None of them may leave an old key in place, write
        # through a link, or end in a report of a file that was not written. Fake keys only.
        for shell, command in bash_and_zsh().items():
            for option in ("set -o noclobber\n", ""):
                for existing in ("file", "read-only file", "link", "folder"):
                    self._check_replacement(command, option, existing, (shell, option, existing))

    def _check_replacement(self, command: list[str], option: str, existing: str,
                           label: tuple[str, ...]) -> None:
        with tempfile.TemporaryDirectory() as home:
            folder = Path(home, ".config", "brane-zotero")
            folder.mkdir(parents=True, mode=0o700)
            target = folder / "zotero.curl"
            elsewhere = Path(home, "elsewhere.curl")
            if existing == "folder":
                target.mkdir()
            elif existing == "link":
                elsewhere.write_text(_header(OTHER_KEY), encoding="utf-8")
                elsewhere.chmod(0o644)
                target.symlink_to(elsewhere)
            else:
                target.write_text(_header(OTHER_KEY), encoding="utf-8")
                target.chmod(0o400 if existing == "read-only file" else 0o644)
            result = run_key_lines(command, option + "\n".join(KEY_LINES), home, KEY)
            self.assertEqual(result.returncode, 0, (label, result.stderr))
            self.assertNotIn(KEY, result.stdout + result.stderr, label)
            if existing == "folder":
                self.assertNotEqual(result.stderr, "", label)
                self.assertEqual(result.stdout, ASKED + NOTHING_SAVED, label)
                self.assertTrue(target.is_dir(), label)
                return
            self.assertEqual(result.stderr, "", label)
            self.assertEqual(result.stdout, ASKED + SAVED_REPORT, label)
            self.assertFalse(target.is_symlink(), label)
            self.assertEqual(target.read_text(encoding="utf-8"), _header(KEY), label)
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
            if existing == "link":
                self.assertEqual(elsewhere.read_text(encoding="utf-8"), _header(OTHER_KEY), label)

    def test_curl_sends_the_documented_header_from_the_file(self) -> None:
        # The file the lines write is a curl configuration file that makes curl send Zotero's
        # documented Zotero-API-Key header. A test server on the loopback address records it;
        # nothing contacts Zotero, and the key is fake.
        curl, _ = system_curl()
        with tempfile.TemporaryDirectory() as home, serve() as port:
            saved = run_key_lines(bash_and_zsh()["bash"], "\n".join(KEY_LINES), home, KEY)
            self.assertEqual(saved.returncode, 0)
            config = Path(home, ".config", "brane-zotero", "zotero.curl")
            target = f"http://127.0.0.1:{port}/{ROUTES['ITEM']}"
            result = subprocess.run(
                [curl, "-q", "-sS", "--max-time", "10", "-K", str(config), target],
                capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"},
                timeout=30, check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
        ((_, headers),) = Recorder.seen
        self.assertEqual([value for name, value in headers if name == "Zotero-API-Key"], [KEY])

    def test_the_local_prefix_sends_no_key_and_ignores_curlrc(self) -> None:
        # commands.md: on the local route curl sends only its default headers, no key, cookie or
        # file, and `-q` keeps the user's ~/.curlrc out. The test home holds a .curlrc that
        # would add a header and a key file; a test server on the loopback address records what
        # arrives. Nothing contacts Zotero.
        curl, _ = system_curl()
        with tempfile.TemporaryDirectory() as home, serve() as port:
            Path(home, "key.curl").write_text(_header(KEY), encoding="utf-8")
            Path(home, ".curlrc").write_text(
                'header = "X-From-Curlrc: 1"\nconfig = "' + home + '/key.curl"\n',
                encoding="utf-8",
            )
            result = local_prefix_to(curl, port, "users/0/groups?v=3&format=json&limit=100",
                                      home)
            self.assertEqual((result.returncode, result.stdout), (0, b"[]"), result.stderr)
        ((path, headers),) = Recorder.seen
        self.assertEqual(path, "/api/users/0/groups?v=3&format=json&limit=100")
        self.assertEqual([name for name, _ in headers], ["Host", "User-Agent", "Accept"])
        self.assertEqual(dict(headers)["Host"], f"127.0.0.1:{port}")
        self.assertTrue(dict(headers)["User-Agent"].startswith("curl/"), headers)
        self.assertEqual(dict(headers)["Accept"], "*/*")
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn("curl's default headers `Host: 127.0.0.1:23119`, `User-Agent: curl/` and "
                      "its version, and `Accept: */*`: no key, cookie or file", commands)

    def test_the_local_prefix_reports_refusals_and_stops_large_replies(self) -> None:
        # SKILL.md, Reading results and When a command fails: a refusal gives exit code 22 with
        # the error body on stdout, a reply over 700,000 bytes gives exit code 63, and no
        # redirect is followed. A test server on the loopback address answers; nothing contacts
        # Zotero.
        curl, version = system_curl()
        with tempfile.TemporaryDirectory() as home, serve() as port:
            refused = local_prefix_to(curl, port, "users/0/forbidden?v=3", home)
            self.assertEqual((refused.returncode, refused.stdout), (22, FORBIDDEN_BODY))
            self.assertIn(b"(22)", refused.stderr)
            self.assertIn(b"403", refused.stderr)
            if version == (8, 7, 1):
                self.assertEqual(refused.stderr,
                                 b"curl: (22) The requested URL returned error: 403\n")
            stated = local_prefix_to(curl, port, "users/0/large-stated?v=3", home)
            self.assertEqual((stated.returncode, stated.stdout), (63, b""), stated.stderr)
            if version >= (8, 4, 0):
                unstated = local_prefix_to(curl, port, "users/0/large-unstated?v=3", home)
                self.assertEqual(unstated.returncode, 63, unstated.stderr)
                self.assertLessEqual(len(unstated.stdout), 700_000)
            Recorder.seen = []
            moved = local_prefix_to(curl, port, "users/0/moved?v=3", home)
            self.assertEqual((moved.returncode, moved.stdout), (0, b""), moved.stderr)
            self.assertEqual([path for path, _ in Recorder.seen], ["/api/users/0/moved?v=3"])
        skill = normalized(read_text(SKILL_MD))
        self.assertIn("`curl: (22) The requested URL returned error: 403`", skill)

    def test_curl_without_a_usable_key_file(self) -> None:
        # commands.md, exit code 26: curl 7.83.0 or newer stops before it sends anything when
        # CONFIG is missing or unreadable, but an empty file or a folder in its place does not
        # stop curl 8.7.1, which then sends the request without the key. A test server on the
        # loopback address records what arrives; nothing contacts Zotero.
        curl, version = system_curl()
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn("An empty key file, or a folder in its place, is no such case: curl 8.7.1 "
                      "then sends the request without the key (tested against a local test "
                      "server)", commands)
        with tempfile.TemporaryDirectory() as home, serve() as port:
            cases = {"missing": Path(home, "missing.curl"), "empty": Path(home, "empty.curl"),
                     "folder": Path(home, "folder.curl")}
            cases["empty"].write_text("", encoding="utf-8")
            cases["folder"].mkdir()
            if os.geteuid() != 0:  # root reads any file
                cases["unreadable"] = Path(home, "unreadable.curl")
                cases["unreadable"].write_text(_header(KEY), encoding="utf-8")
                cases["unreadable"].chmod(0)
            for case, config in cases.items():
                Recorder.seen = []
                result = subprocess.run(
                    [curl, "-q", "-sS", "--max-time", "10", "-K", str(config),
                     f"http://127.0.0.1:{port}/{ROUTES['ITEM']}"],
                    capture_output=True, text=True,
                    env={"HOME": home, "PATH": "/usr/bin:/bin"}, timeout=30, check=False,
                )
                sent = [[value for name, value in headers if name == "Zotero-API-Key"]
                        for _, headers in Recorder.seen]
                if case in ("missing", "unreadable"):
                    self.assertEqual(result.returncode, 26, (case, result.stderr))
                    self.assertEqual(sent, [], case)
                else:
                    self.assertTrue(all(found == [] for found in sent), case)
                    if version == (8, 7, 1):
                        self.assertEqual((result.returncode, sent), (0, [[]]),
                                         (case, result.stderr))

    def test_environment_check_prints_names_only(self) -> None:
        words = shlex.split(ENV_LINE)
        self.assertEqual(words[:4], ["env", "|", "grep", "-oiE"])
        self.assertTrue(words[4].startswith("^(") and words[4].endswith(")="), words[4])
        self.assertEqual(
            words[4][2:-2].split("|"),
            ["https?_proxy", "all_proxy", "no_proxy", "ssl_cert_file", "ssl_cert_dir",
             "curl_ca_bundle"],
        )

    def test_check_lines(self) -> None:
        # zsh reads an unquoted word that starts with `=` as a command lookup, and `?` as a file
        # pattern.
        self.assertIn(" --proto '=http' --proto-redir '=http' ", LOCAL_CHECK_LINE)
        self.assertTrue(LOCAL_CHECK_LINE.endswith(f" '{URLS['LOCAL']['GROUPS']}'"))
        words = shlex.split(LOCAL_CHECK_LINE)
        self.assertEqual(words, ["curl", *LOCAL_PREFIX[1:], URLS["LOCAL"]["GROUPS"]])
        self.assertEqual(classify(("/usr/bin/curl", *words[1:])), ("LOCAL", "GROUPS"))
        self.assertIn(" --proto '=https' --proto-redir '=https' ", WEB_CHECK_LINE)
        self.assertTrue(WEB_CHECK_LINE.endswith(f" '{KEY_CHECK_URL}' | sed '/\"key\"/d'"))
        words = shlex.split(WEB_CHECK_LINE)
        self.assertEqual(
            words,
            ["curl", *WEB_PREFIX[1:CONFIG_INDEX], CONFIG_FILE, KEY_CHECK_URL, "|", "sed",
             '/"key"/d'],
        )
        self.assertEqual(KEY_CHECK_URL, "https://api.zotero.org/keys/current?v=3")
        # The key check is the user's own: no form of the skill reads /keys/.
        config = "/Users/alice" + CONFIG_FILE.removeprefix("~")
        with self.assertRaises(AssertionError):
            classify(("/usr/bin/curl", *WEB_PREFIX[1:CONFIG_INDEX], config, KEY_CHECK_URL))
        self.assertEqual(shlex.split(REMOVE_LINE), ["rm", "-f", CONFIG_FILE])
        self.assertEqual(shlex.split(CURL_CHECK_LINE), ["ls", "-lL", "$(command -v curl)"])
        self.assertEqual(shlex.split(FOLDER_CHECK_LINE),
                         ["ls", "-ld", "~/.config", CONFIG_HOME, CONFIG_FILE])

    def test_the_key_check_drops_the_key_line(self) -> None:
        # Zotero's server indents its JSON (formatJSON with JSON_PRETTY_PRINT), so the key of
        # /keys/current sits on a line of its own. The sed of the check line drops that line and
        # keeps the rest; a reply on one line would show nothing at all. A fake reply only.
        sed = shutil.which("sed", path="/usr/bin:/bin")
        if sed is None:
            self.skipTest("sed is not installed here")
        reply = {"key": KEY, "userID": 1234567, "username": "alice",
                 "access": {"user": {"library": True, "files": True}}}
        script = shlex.split(WEB_CHECK_LINE)[-1]
        pretty = subprocess.run([sed, script], input=json.dumps(reply, indent=4) + "\n",
                                capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual(pretty.returncode, 0, pretty.stderr)
        self.assertNotIn(KEY, pretty.stdout)
        for kept in ('"userID": 1234567', '"username": "alice"', '"library": true'):
            self.assertIn(kept, pretty.stdout)
        flat = subprocess.run([sed, script], input=json.dumps(reply) + "\n",
                              capture_output=True, text=True, timeout=30, check=False)
        self.assertEqual((flat.returncode, flat.stdout), (0, ""))


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Turn on Zotero's local API", "3. Create a read-only API key",
             "4. Check the environment", "5. Save the key in a curl configuration file",
             "6. Check it", "7. Tell the Agent the routes and paths", "8. First live use"],
        )
        for heading in ("Replacing the key", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))

    def test_both_state_the_same_setup_facts(self) -> None:
        # Short facts, not sentences, so that either page's wording can change.
        for path in (README_MD, SETUP_MD):
            text = normalized(prose(read_text(path)))
            for fact in (
                "7.76.0", "7.83.0", "without the key", "7.81.0", "8.4.0", "Windows PowerShell",
                "`ls -lL`", "`root`", "`-rwxr-xr-x`",
                '"Allow other applications on this computer to communicate with Zotero"',
                "off by default", "without any password", "other accounts",
                "Zotero's documentation warns that local programs can read the library",
                '"Allow", "Always Allow" and "Deny"', '"Clear Write Authorizations"',
                "`127.0.0.1` only", "forward the port", "port 23119",
                "`extensions.zotero.httpServer.port`", "`Local API is not enabled`",
                "exit code 7, `Failed to connect`", "`https://www.zotero.org/settings/keys`",
                '"Allow library access"', '"Allow notes access" and "Allow write access" off',
                '"Default Group Permissions"', "Read Only", "never Read/Write",
                "into a conversation", "username", "user ID", "`umask 077`", "`read -rs`",
                "`>|`", "`noclobber`", "`unset`", "24 characters", "24 ASCII letters and digits",
                "`(` and `)` make the shell read every line before it runs any", "subshell",
                "Control-C", "`set +x +a`",
                "press", "Return", "`Zotero API key (hidden), then Return:`",
                "run a pasted block at once", "zsh with bracketed paste, wait for Return",
                "asks again after an empty line", "the Return after the paste is never taken as "
                "the key", "show it and keep it in its history", "bash 3.2",
                "spelled out one by one", "accented letters", "history reference",
                "`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0` acts in the block only",
                "turns off core files", "`ulimit -c unlimited`", "Control-\\ while the block runs",
                "a core file, in the current folder or wherever the system keeps them", "zsh 5.9",
                "does not come back after that `fg`", "may or may not have written the new one",
                "`nocasematch`", "the Kelvin sign and the capital I with a dot above",
                "turns off job control in the block", "makes Control-Z do nothing",
                "resumed with `fg`", "drops a DEBUG trap", "`POSIX_JOBS`", "`set -T`",
                "show its prompt and end at once", "hand the terminal back to",
                "stop in `read -rs`", "`extdebug`", "bash 5.1 and 5.2",
                "Control-Z does nothing at the prompt", "Control-C cancels the block",
                "`fg` typed at the prompt out of habit", "pasted a second time",
                "Control-D ends the loop and drops what", "an old key file stays as it was",
                "`trap - TSTP`, right after the loop", "gives Control-Z back once the key is read",
                "`fg` resumes it", "names `zotero.curl` only once a key was read",
                "`drwx------`", "`-rw-------`", "without `~`", "`sed '/\"key\"/d'`",
                "on a line of its own", "nothing at all would show", "`userID`", "`username`",
                "`access`", "uses this request: its reply holds the key", "not verified",
                "`ZOTERO_KEY= ZOTERO_FILE=`, before the loop, starts both names empty", "`set -u`",
                "if it also has `set -e`, would exit", "`TMOUT`",
                "Control-C, not Return, to drop it", "Control-Y brings it back", "`command rm -f`",
                "Control-U would keep it in the shell's kill ring", "in the locales tried",
                "The block is for bash or zsh", "`read -s` does not hide the key", "trash folder",
                "not an alias or function of the same name", "the terminal shows it",
            ):
                self.assertIn(fact, text, (path.name, fact))

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        text = prose(read_text(SETUP_MD))
        self.assertNotRegex(re.sub(r"`[^`]*`", "", text), r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", text)
        self.assertRegex(prose(read_text(README_MD)), r"\byour own terminal\b")

    def test_first_live_use_checks_small_steps(self) -> None:
        steps = section(read_text(SETUP_MD), "## 8. First live use")
        items = [normalized(item) for item in re.split(r"\n[0-9]\. ", "\n" + steps)[1:]]
        self.assertEqual(len(items), 3)
        phrases = ("the top-level collections of", "a search for an item whose title",
                   "a citation of that item")
        for item, phrase in zip(items, phrases, strict=True):
            self.assertIn(phrase, item)
        readme = normalized(section(read_text(README_MD), "### 8. First live use"))
        for phrase in (*phrases, "one route at a time", "the key out of any report"):
            self.assertIn(phrase, readme)
        self.assertIn("one route at a time", normalized(steps))

    def test_setup_message_names_the_routes_the_paths_and_the_user_id(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["routes", "curl", "user ID", "config"])
        self.assertEqual(fields["routes"], "local, web")
        self.assertTrue(fields["config"].endswith("/.config/brane-zotero/zotero.curl"))
        local = request("LOCAL", "GROUPS", curl=fields["curl"])
        web = request("WEB", "GROUPS", curl=fields["curl"], config=fields["config"],
                      USER_ID=fields["user ID"])
        self.assertEqual(classify(local), ("LOCAL", "GROUPS"))
        self.assertEqual(classify(web), ("WEB", "GROUPS"))
        self.assertEqual(web[-1], url("WEB", "GROUPS", USER_ID="1234567"))
        self.assertNotIn("key", message.lower())
        for path in (README_MD, SETUP_MD):
            text = normalized(read_text(path))
            for fact in ("`routes` is `local`, `web` or `local, web`",
                         "only the `routes` and `curl` lines"):
                self.assertIn(fact, text, (path.name, fact))


if __name__ == "__main__":
    unittest.main()
