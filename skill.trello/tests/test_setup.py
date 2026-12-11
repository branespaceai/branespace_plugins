"""The user's terminal lines, the key file and the setup steps in setup.md and README.md."""

from __future__ import annotations

import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from tests.policy import classify
from tests.support import (
    API,
    CHECK_LINE,
    COMMANDS_MD,
    CONFIG_FILE,
    CONFIG_HOME,
    CURL_CHECK_LINE,
    DOCUMENTS,
    ENV_LINE,
    FOLDER_CHECK_LINE,
    HEADER_FORMAT,
    INSTALL_LINES,
    KEY_CHARACTERS,
    KEY_LINES,
    KEY_PROMPT,
    PREFIX,
    README_MD,
    REMOVE_LINE,
    ROUTES,
    SETUP_MD,
    TOKEN_PROMPT,
    USER_TERMINAL_LINES,
    checked_locales,
    fenced_blocks,
    header_line,
    last_report,
    normalized,
    old_key_file,
    prose,
    read_text,
    run_key_lines,
    section,
    sh_lines,
    shell_commands,
)
from tests.terminal import (
    CLEAN,
    CORE_PRELUDE,
    core_file_name,
    files_holding,
    paste_on_a_pty,
    pty_variants,
    states,
    terminal_environment,
    waiting_stand_in,
)

# Fake values only, built so that no file holds a run of hexadecimal characters: a key of 32
# hexadecimal characters, as Trello's OpenAPI description gives it, a token of 64, as in its
# example, and other letters and digits.
KEY = "0123456789abcdef" * 2
TOKEN = "fedcba9876543210" * 4
SAVED = {
    (KEY, TOKEN): (KEY, TOKEN),
    ("  " + KEY + "  ", TOKEN + "  "): (KEY, TOKEN),
    ("testkeyAAAAAAAAAAAAA0123", "testtokenBBBBBBBBBBBB4567"): (
        "testkeyAAAAAAAAAAAAA0123", "testtokenBBBBBBBBBBBB4567"),
}
# Values that would break the file's quoted line, or are too short to be a key or a token, such
# as `fg` typed after a Control-Z that did nothing.
REFUSED = (
    ("", TOKEN), (KEY, ""), ("", ""), ("short", TOKEN), (KEY, "t" * 19), ("k" * 19, TOKEN),
    ("fg", TOKEN), (KEY, "fg"),
    (KEY + '"', TOKEN), (KEY, TOKEN + "\\"), (KEY[:10] + " " + KEY[10:], TOKEN),
    (KEY + "-x", TOKEN), (KEY, TOKEN + "$(id)"), (KEY, "`id`" + TOKEN), (KEY + ",", TOKEN),
    (KEY, TOKEN + "'"),
    # Letters outside A to Z, which a range such as A-Z matches in macOS's bash 3.2 under a UTF-8
    # locale: an accented letter, a sharp s and full-width letters.
    (KEY + "\u00e9", TOKEN), ("\u00c9" + KEY, TOKEN), (KEY, TOKEN[:20] + "\u00df" + TOKEN[20:]),
    (KEY[:8] + "\uff41" + KEY[8:], TOKEN), (KEY, TOKEN + "\uff21"),
    # Arrow keys pressed at a hidden prompt, which a terminal sends as ESC [ D and ESC [ A.
    (KEY[:16] + "\x1b[D" + KEY[16:], TOKEN), (KEY, TOKEN + "\x1b[A"),
)
NOTHING_SAVED = "Nothing was saved.\n"
SAVED_OUTPUT = f"{KEY_PROMPT}\n{TOKEN_PROMPT}\nTrello key file: trello.curl\n"


def _setup_message(path: Path) -> list[str]:
    return [
        block for block in fenced_blocks(read_text(path), "text")
        if block.startswith("Trello setup")
    ]


class _Recorder(BaseHTTPRequestHandler):
    headers_seen: list[str] = []

    def do_GET(self) -> None:  # noqa: N802
        type(self).headers_seen.append(self.headers.get("Authorization", ""))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *args: object) -> None:
        pass


class UserTerminalTests(unittest.TestCase):
    def test_a_pasted_key_block_keeps_the_values_off_the_screen_and_out_of_history(self) -> None:
        # The setup says: paste the block and press Return, then paste the key and the token when
        # the block asks for each. A pasted block behaves differently per shell: bash 3.2 (and zsh
        # without bracketed paste) runs a block that ends in a line break at once, so that Return
        # reaches the first read, while zsh with bracketed paste (the macOS default) waits for it.
        # The parentheses, and the loop that asks for the key again after an empty line, keep both
        # values out of the prompt in every case, with or without the block's last line break, and
        # the subshell leaves neither value nor its umask in the shell. The block ignores Control-Z
        # at either prompt: stopped there and resumed with `fg`, it would show the value as it is
        # pasted. A user who then types `fg` anyway, or pastes the block again, gives the loop lines
        # that it turns down, asking again for the same value and keeping a key it took: taken as
        # a value, they would let what is pasted next, or the rest of the block, go to the shell.
        # A key pasted with its line break, then Return, leaves an empty line at the token prompt.
        # The second paste goes to a shell with xtrace, allexport and a DEBUG trap set, which the
        # rest of the block would have changed. Fake values only; nothing runs curl.
        cases = (("\n", {}), ("", {}), ("\n", {KEY_PROMPT: "Control-Z"}),
                 ("\n", {TOKEN_PROMPT: "Control-Z"}), ("\n", {KEY_PROMPT: "paste again"}),
                 ("\n", {TOKEN_PROMPT: "paste again"}), ("\n", {KEY_PROMPT: "with a line break"}))
        names = {KEY_PROMPT: "the key", TOKEN_PROMPT: "the token"}
        for name, (argv, prelude) in pty_variants(self).items():
            for ending, actions in cases:
                label = (name, repr(ending),
                         *(f"{action} at {names[prompt]}" for prompt, action in actions.items()))
                first = prelude + ("; set -x -a; trap ': dbg' DEBUG"
                                   if "paste again" in actions.values() else "")
                with tempfile.TemporaryDirectory() as home:
                    history = Path(home, "history")
                    environment = terminal_environment(home)
                    missed, screen, status = paste_on_a_pty(
                        argv, environment, first, "\n".join(KEY_LINES) + ending, (KEY, TOKEN),
                        actions,
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    for value in (KEY, TOKEN):
                        self.assertNotIn(value, screen, label)
                    self.assertNotRegex(screen, r"Stopped|suspended", label)
                    self.assertIn("\nTrello key file: trello.curl\r\n", screen, label)
                    self.assertIn(CLEAN, screen, label)
                    self.assertEqual(*states(home), label)
                    recorded = history.read_text(encoding="utf-8", errors="replace")
                    for line in ("read -rs TRELLO_KEY", "read -rs TRELLO_TOKEN"):
                        self.assertIn(line, recorded, label)
                    for value in (KEY, TOKEN):
                        self.assertNotIn(value, recorded, label)
                    key_file = Path(home, ".config", "brane-trello", "trello.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"), header_line(KEY, TOKEN),
                                     label)
                    self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
                    self.assertEqual(files_holding(home, (KEY, TOKEN), key_file), [], label)
                    if "set -T" in name:  # its DEBUG trap logged `$_` (see pty_variants)
                        self.assertTrue(Path(home, "trap.log").read_text(encoding="utf-8"), label)

    def test_control_c_at_the_token_prompt_leaves_nothing_behind(self) -> None:
        # zsh skips the rest of a brace group after Control-C, so a key already read would have
        # stayed in the shell; the subshell takes the key and the umask with it.
        for name, (argv, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                history = Path(home, "history")
                environment = terminal_environment(home)
                missed, screen, status = paste_on_a_pty(
                    argv, environment, prelude, "\n".join(KEY_LINES) + "\n", (KEY, TOKEN),
                    {TOKEN_PROMPT: "Control-C"},
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertIn(CLEAN, screen, name)
                self.assertEqual(*states(home), name)
                self.assertNotIn(KEY, screen, name)
                self.assertNotIn(KEY, history.read_text(encoding="utf-8", errors="replace"), name)
                self.assertFalse(Path(home, ".config", "brane-trello", "trello.curl").exists())
                self.assertEqual(files_holding(home, (KEY, TOKEN)), [], name)

    def test_control_d_after_pasting_a_value_saves_nothing(self) -> None:
        # Control-D instead of Return makes `read` fail. zsh's `read` fails at once and keeps the
        # value pasted before it, and bash's at the second Control-D; the loop then ends without a
        # token, which it clears at the token prompt, so the block saves nothing and an old key
        # file stays as it was. Fake values only.
        old = header_line("testkeyAAAAAAAAAAAAA0123", "testtokenBBBBBBBBBBBB4567")
        for name, (argv, prelude) in pty_variants(self).items():
            for prompt in (KEY_PROMPT, TOKEN_PROMPT):
                label = (name, prompt)
                with tempfile.TemporaryDirectory() as home:
                    target = old_key_file(home, old)
                    history = Path(home, "history")
                    environment = terminal_environment(home)
                    missed, screen, status = paste_on_a_pty(
                        argv, environment, prelude, "\n".join(KEY_LINES) + "\n", (KEY, TOKEN),
                        {prompt: "Control-D"},
                    )
                    self.assertEqual(missed, [], (label, screen))
                    self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, label)
                    # Right after the question: the pasted block's echo holds the same words.
                    self.assertIn(prompt + NOTHING_SAVED.replace("\n", "\r\n"), screen, label)
                    self.assertIn(CLEAN, screen, label)
                    self.assertEqual(*states(home), label)
                    recorded = history.read_text(encoding="utf-8", errors="replace")
                    for value in (KEY, TOKEN):
                        self.assertNotIn(value, screen, label)
                        self.assertNotIn(value, recorded, label)
                    self.assertEqual(target.read_text(encoding="utf-8"), old, label)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
                    self.assertEqual(files_holding(home, (KEY, TOKEN)), [], label)

    def test_control_z_while_the_values_are_saved_stops_the_block_until_fg(self) -> None:
        # Once the loop has both values, `trap - TSTP` lets Control-Z stop the block again;
        # under the trap nothing stops here. A stand-in for the save line's `rm` ignores
        # Control-Z and waits for `fg`, which gives the time, and only the block's shell stops:
        # with its child stopped too, zsh 5.9 races at `fg` and can leave the block spinning,
        # with or without the block's traps (see waiting_stand_in). Fake values only.
        for name, (argv, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                Path(home, "tools").mkdir()
                waiting_stand_in(Path(home, "tools", "rm"), "/bin/rm")
                environment = terminal_environment(home, f"{home}/tools:/usr/bin:/bin")
                missed, screen, status = paste_on_a_pty(
                    argv, environment, prelude, "\n".join(KEY_LINES) + "\n", (KEY, TOKEN),
                    {TOKEN_PROMPT: "Control-Z after Return"},
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                self.assertRegex(screen, r"Stopped|suspended", name)
                for value in (KEY, TOKEN):
                    self.assertNotIn(value, screen, name)
                self.assertIn("\nTrello key file: trello.curl\r\n", screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertEqual(*states(home), name)
                key_file = Path(home, ".config", "brane-trello", "trello.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), header_line(KEY, TOKEN),
                                 name)
                self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, name)
                self.assertEqual(files_holding(home, (KEY, TOKEN), key_file), [], name)

    def test_control_backslash_while_the_values_are_saved_leaves_no_core_file(self) -> None:
        # Where the user's shell allows core files, Control-\ (SIGQUIT) after the reads would end
        # the block with a core file that holds the values, in the current folder where the
        # kernel's core_pattern is `core` (in a container, the Docker host's, as on Docker
        # Desktop). `ulimit -c 0` keeps the block from writing one. The stand-in for `rm` gets
        # Control-\ too and dumps nothing (core_files=False): when both dumped, the block's dump
        # sometimes failed, and without `ulimit -c 0` the test passed in 4 of 20 runs in the
        # container. A core file that `sh` dumps there first shows that one could be written (see
        # CORE_PRELUDE). Elsewhere (macOS writes core files to /cores) it is skipped. Fake values.
        core = core_file_name(self)
        for name, (argv, prelude) in pty_variants(self).items():
            with tempfile.TemporaryDirectory() as home:
                Path(home, "tools").mkdir()
                waiting_stand_in(Path(home, "tools", "rm"), "/bin/rm", core_files=False)
                environment = terminal_environment(home, f"{home}/tools:/usr/bin:/bin")
                missed, screen, status = paste_on_a_pty(
                    argv, environment, prelude + CORE_PRELUDE,
                    "\n".join(KEY_LINES) + "\n", (KEY, TOKEN),
                    {TOKEN_PROMPT: "Control-\\ after Return"},
                )
                self.assertEqual(missed, [], (name, screen))
                self.assertTrue(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, name)
                # Control-\ ended the block before its report.
                for report in ("Trello key file: trello.curl\r\n",
                               NOTHING_SAVED.replace("\n", "\r\n")):
                    self.assertNotIn(report, screen, name)
                for value in (KEY, TOKEN):
                    self.assertNotIn(value, screen, name)
                self.assertIn(CLEAN, screen, name)
                self.assertEqual(*states(home), name)
                # sh's core file is there; the block wrote none, and no file holds a fake value.
                self.assertTrue(Path(home, "cwd", core).is_file(), name)
                self.assertNotIn("core dumped", screen, name)
                self.assertEqual(files_holding(home, (KEY, TOKEN)), [], name)

    def test_setup_says_to_press_return_and_to_paste_each_value_only_when_asked(self) -> None:
        # Pasting the key at the shell's prompt, before the block asks for it, would show it and
        # keep it in the history; so both pages say to press Return after the block and to wait.
        for path in (SETUP_MD, README_MD):
            text = read_text(path)
            start = text.index(KEY_LINES[-2])
            after = normalized(text[start:text.index("\n\n", text.index("```", start) + 4)])
            self.assertRegex(after, r"[Pp]astes? the whole block and press(es)? Return\.",
                             path.name)
            self.assertRegex(after, r"[Nn]ever pastes? the key or the token before the block "
                                    r"asks for it", path.name)
            self.assertIn("When it asks for the key", after, path.name)
            self.assertIn("when it asks for the token", after, path.name)
            # And what the keys that a user may try there do.
            self.assertIn("At either prompt, Control-Z does nothing, and Control-C cancels the "
                          "block without saving anything.", after, path.name)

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
                    r"|\bsudo\b|\bcat\b|history|\bset -x\b|[?&](key|token)=",
                    (path.name, line),
                )

    def test_values_are_read_hidden_checked_and_written_by_the_shell_itself(self) -> None:
        for path in (SETUP_MD, README_MD):
            blocks = [block for block in fenced_blocks(read_text(path), "sh") if "read -rs" in block]
            self.assertEqual(len(blocks), 1, path.name)
            self.assertEqual(tuple(blocks[0].splitlines()), KEY_LINES, path.name)
        # The shell reads the whole block, up to `)`, before it runs any line of it.
        self.assertEqual(len(KEY_LINES), 10)
        self.assertEqual((KEY_LINES[0], KEY_LINES[-1]), ("(", ")"))
        self.assertEqual(KEY_LINES[1], "set +x +a; unset TRELLO_KEY TRELLO_TOKEN")
        # The second line makes the block ignore Control-Z, which would stop it at a prompt and,
        # after `fg`, leave the terminal echoing the value as it is pasted. `set +m` comes first:
        # zsh with POSIX_JOBS leaves job control on in the block, where `read` would fail, and
        # refuses the trap, which ends the block before its first prompt. A DEBUG trap inherited
        # through `set -T` or extdebug gives the terminal back to the user's shell after `mkdir` and
        # `chmod` in bash 5.1 and 5.2, which stops the block at its first prompt, and in any bash it
        # would get the token from `$_`. `ulimit -c 0` keeps the block, and the commands it runs,
        # from writing a core file, which would hold the values, when Control-\ ends the block in a
        # shell that allows core files. Every copy has it right after the first line.
        self.assertEqual(KEY_LINES[2], "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0")
        for path in (SETUP_MD, README_MD):
            lines = sh_lines(path)
            first = lines.index(KEY_LINES[1])
            self.assertEqual(lines[first + 1], KEY_LINES[2], path.name)
            self.assertEqual(lines.count(KEY_LINES[2]), 1, path.name)
        self.assertEqual(KEY_LINES[3:6], (f"mkdir -p -m 700 {CONFIG_HOME}",
                                          f"chmod 700 {CONFIG_HOME}", "umask 077"))
        # One loop names what it waits for before each value and says that nothing will show. It
        # reads one value per pass, the key while it is shorter than 20 characters, else the token,
        # until the token has at least 20, and after each value clears the token, else the key, if
        # either holds a character that is not listed: it asks again only for the value it turned
        # down (an empty line, such as the Return after a block that bash 3.2 already runs or after
        # a key pasted with its line break, or `fg` after a Control-Z that did nothing) and keeps a
        # key it took. Listed one by one: macOS's bash 3.2 lets A-Z match accented letters in a
        # UTF-8 locale. A failed `read` ends the loop without a token, cleared at the token's read,
        # where zsh keeps a line ended by Control-D. The names set first let it run under `set -u`.
        self.assertEqual(
            KEY_LINES[6],
            "TRELLO_KEY= TRELLO_TOKEN=; while [ ${#TRELLO_TOKEN} -lt 20 ]; do if "
            f"[ ${{#TRELLO_KEY}} -lt 20 ]; then printf '{KEY_PROMPT}'; read -rs TRELLO_KEY || "
            f"break; else printf '{TOKEN_PROMPT}'; read -rs TRELLO_TOKEN || {{ TRELLO_TOKEN=; "
            "break; }; fi; printf '\\n'; "
            f'case "$TRELLO_KEY$TRELLO_TOKEN" in *[^{KEY_CHARACTERS}]*) [ -n "$TRELLO_TOKEN" ] && '
            "TRELLO_TOKEN= || TRELLO_KEY= ;; esac; done",
        )
        self.assertEqual(KEY_CHARACTERS,
                         "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")
        self.assertEqual((KEY_PROMPT, TOKEN_PROMPT), ("Trello API key (hidden), then Return: ",
                                                      "Trello token (hidden), then Return: "))
        # The pattern says `[^...]`: no line holds `!`, which zsh reads as a history reference.
        self.assertNotRegex(KEY_LINES[6], r"\[!")
        # Once the loop has both values, Control-Z stops the block again: while the block
        # ignores it, zsh lets `rm` and `chmod` stop at Control-Z, and its block then spins.
        # Every copy has the line right after the loop.
        self.assertEqual(KEY_LINES[7], "trap - TSTP")
        for path in (SETUP_MD, README_MD):
            lines = sh_lines(path)
            self.assertEqual(lines[lines.index(KEY_LINES[6]) + 1], "trap - TSTP", path.name)
            self.assertEqual(lines.count("trap - TSTP"), 1, path.name)
        # Only a token, which the loop keeps only with a key, starts the save. printf is a shell
        # builtin in zsh and bash, so neither value reaches a program's argv, and the file holds
        # exactly the one header line that curl reads with -K. `command rm -f` first removes an
        # old file or a link in its place, past any `rm` alias or function of the user's shell,
        # `>|` writes even under noclobber, and the line ends by naming the file, or, after any
        # failure, by saying that nothing was saved.
        self.assertEqual(
            shlex.split(KEY_LINES[8]),
            ["[", "-n", "$TRELLO_TOKEN", "]", "&&", "command", "rm", "-f", CONFIG_FILE, "&&",
             "printf", HEADER_FORMAT.replace("\\", "\\\\") + "\\n", "$TRELLO_KEY", "$TRELLO_TOKEN",
             ">|", CONFIG_FILE, "&&", "chmod", "600", CONFIG_FILE, "&&", "printf",
             "Trello key file: trello.curl\\n", "||", "printf", "Nothing was saved.\\n"],
        )
        # No `unset` at the end: the values end with the subshell.
        self.assertEqual(sum("unset" in line for line in KEY_LINES), 1)
        lines = [line for path in (SETUP_MD, README_MD) for line in sh_lines(path)]
        self.assertEqual([line for line in lines if "TRELLO_" in line],
                         [line for line in KEY_LINES if "TRELLO_" in line] * 2)

    def test_the_key_block_fits_in_the_terminal_input_queue_of_macos(self) -> None:
        # macOS's bash 3.2 has no bracketed paste: it reads a paste a line at a time and sets the
        # tty between lines, and macOS's tty input queue holds 1024 bytes. In the pty tests on a
        # busy Mac a longer block sometimes arrived garbled from byte 1026 on, part of its last
        # line replaced by that line's start, so that the block never closed or ran without its
        # report: ActiveCampaign's block padded to 1064 bytes in 3 of 36 runs and to 1200 bytes in
        # 15 of 36, never at 760 to 1040 bytes (0 of 96). This block was 1305 bytes before its one
        # loop. Every copy, with its last line break, as a user copies it, stays within 1024.
        size = len(("\n".join(KEY_LINES) + "\n").encode())
        self.assertLessEqual(size, 1024)
        for path in (SETUP_MD, README_MD):
            sizes = [len(block.encode()) for block in fenced_blocks(read_text(path), "sh")
                     if "read -rs" in block]
            self.assertEqual(sizes, [size], path.name)

    def test_the_loop_asks_again_only_for_the_value_it_turned_down(self) -> None:
        # An empty or short key, or one with a character that is not listed, brings the key prompt
        # back; then the same for the token, with the key kept. Under `set -u`, which some users
        # set: `TRELLO_KEY= TRELLO_TOKEN=` before the loop keeps the unset names from ending the
        # block. Fake values only.
        typed = ("", "fg", "k" * 19, KEY + '"', KEY + "\u00e9", KEY,
                 "", "fg", "t" * 19, TOKEN + "\u00e9", TOKEN + '"', TOKEN)
        shown = f"{KEY_PROMPT}\n" * 6 + f"{TOKEN_PROMPT}\n" * 6 + "Trello key file: trello.curl\n"
        for shell, command in shell_commands().items():
            for locale in checked_locales():
                label = (shell, locale)
                with tempfile.TemporaryDirectory() as home:
                    result = subprocess.run(
                        [*command, "set -u\n" + "\n".join(KEY_LINES)],
                        input="\n".join(typed) + "\n", capture_output=True, text=True,
                        encoding="utf-8",
                        env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": locale,
                             "LC_ALL": locale}, cwd=home, timeout=30, check=False,
                    )
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertEqual(result.stdout, shown, label)
                    key_file = Path(home, ".config", "brane-trello", "trello.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"), header_line(KEY, TOKEN),
                                     label)

    def test_an_empty_line_or_fg_at_the_token_prompt_keeps_the_key(self) -> None:
        # A key pasted with its line break, then Return as the setup says, leaves an empty line at
        # the token prompt, and Control-Z there, then `fg` and Return, leaves `fg`. Either brings
        # the token prompt back with the key kept, so a user who pastes the token at each prompt
        # saves the key and the token, never the token twice. Fake values only.
        shown = f"{KEY_PROMPT}\n{TOKEN_PROMPT}\n{TOKEN_PROMPT}\nTrello key file: trello.curl\n"
        for shell, command in shell_commands().items():
            for typed in ("", "fg"):
                with tempfile.TemporaryDirectory() as home:
                    script = "\n".join(KEY_LINES)
                    result = run_key_lines(command, script, home, KEY, typed, TOKEN, TOKEN)
                    self.assertEqual((result.returncode, result.stderr, result.stdout),
                                     (0, "", shown), (shell, typed))
                    key_file = Path(home, ".config", "brane-trello", "trello.curl")
                    self.assertEqual(key_file.read_text(encoding="utf-8"),
                                     header_line(KEY, TOKEN), (shell, typed))

    def test_key_lines_save_only_well_formed_values_in_bash_and_zsh(self) -> None:
        # Run the documented lines with fake values in a temporary home, without the user's
        # startup files, in the C locale and in a UTF-8 one; nothing here runs curl or contacts
        # Trello.
        script = "\n".join(KEY_LINES)
        shells = shell_commands()
        self.assertIn("bash", shells)
        locales = checked_locales()
        if sys.platform == "darwin":
            self.assertEqual(len(locales), 2, locales)
        cases = [*((values, saved) for values, saved in SAVED.items()),
                 *((values, None) for values in REFUSED)]
        for shell, command in shells.items():
            for locale in locales:
                for (key, token), saved in cases:
                    self._check_key_lines(command, script, (shell, locale, key, token), saved)

    def _check_key_lines(self, command: list[str], script: str, label: tuple[str, ...],
                         saved: tuple[str, str] | None) -> None:
        _, locale, key, token = label
        with tempfile.TemporaryDirectory() as home:
            result = run_key_lines(command, script, home, key, token, locale=locale)
            self.assertEqual(result.returncode, 0, (label, result.stderr))
            self.assertEqual(result.stderr, "", label)
            folder = Path(home, ".config", "brane-trello")
            self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700, label)
            written = sorted(entry.name for entry in folder.iterdir())
            for value in (key.strip(), token.strip()):
                if value:
                    self.assertNotIn(value, result.stdout, label)
            self.assertTrue(result.stdout.startswith(KEY_PROMPT), label)
            if saved is None:
                self.assertEqual(written, [], label)
                self.assertEqual(last_report(result.stdout), NOTHING_SAVED, label)
                return
            self.assertEqual(written, ["trello.curl"], label)
            self.assertEqual(result.stdout, SAVED_OUTPUT, label)
            key_file = folder / "trello.curl"
            self.assertEqual(stat.S_IMODE(key_file.stat().st_mode), 0o600, label)
            self.assertEqual(key_file.read_text(encoding="utf-8"), header_line(*saved), label)

    def test_key_lines_replace_a_file_under_noclobber_and_report_a_failed_write(self) -> None:
        # Some users set noclobber in their shell, an old key file may be read-only or a link to a
        # file elsewhere, and a write can fail. None of them may leave an old key in place, write
        # through a link, or end in a report of a file that was not written. Fake values only.
        script = "set -o noclobber\n" + "\n".join(KEY_LINES)
        for shell, command in shell_commands().items():
            for existing in ("file", "read-only file", "link", "folder"):
                with tempfile.TemporaryDirectory() as home:
                    folder = Path(home, ".config", "brane-trello")
                    folder.mkdir(parents=True, mode=0o700)
                    target = folder / "trello.curl"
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
                    result = run_key_lines(command, script, home, KEY, TOKEN)
                    label = (shell, existing)
                    self.assertEqual(result.returncode, 0, (label, result.stderr))
                    self.assertNotIn(KEY, result.stdout + result.stderr, label)
                    self.assertNotIn(TOKEN, result.stdout + result.stderr, label)
                    if existing == "folder":
                        self.assertNotEqual(result.stderr, "", label)
                        self.assertEqual(last_report(result.stdout), NOTHING_SAVED, label)
                        continue
                    self.assertEqual(result.stderr, "", label)
                    self.assertEqual(result.stdout, SAVED_OUTPUT, label)
                    self.assertFalse(target.is_symlink(), label)
                    self.assertEqual(target.read_text(encoding="utf-8"), header_line(KEY, TOKEN))
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)
                    if existing == "link":
                        self.assertEqual(elsewhere.read_text(encoding="utf-8"), "old\n", label)

    def test_the_end_of_the_input_at_a_prompt_keeps_an_old_key_file(self) -> None:
        # Control-D makes `read` fail, as the end of the input does here: at an empty prompt, or
        # after a value without a line break, which `read` would have left in the variable. The
        # loop ends without a token, which it clears at the token prompt, and nothing is removed
        # or written, so an old key file stays as it was. Also with `set -u` (no name may be read
        # unset) and `set -e` (no command may fail): the block, last in the script, must exit 0,
        # since a failed block would close a user's shell that has `set -e` (its `mkdir` and
        # `chmod` succeed here; one that fails, as when ~/.config is a file, exits 1). Fake values.
        script = "\n".join(KEY_LINES)
        old = header_line("testkeyAAAAAAAAAAAAA0123", "testtokenBBBBBBBBBBBB4567")
        at_the_key, at_the_token = KEY_PROMPT, f"{KEY_PROMPT}\n{TOKEN_PROMPT}"
        ends = (("", at_the_key), (KEY, at_the_key), (KEY + "\n", at_the_token),
                (f"{KEY}\n{TOKEN}", at_the_token))
        cases = [(options, *end) for options in ("", "set -u\n", "set -e\n") for end in ends]
        for shell, command in shell_commands().items():
            for options, typed, shown in cases:
                with tempfile.TemporaryDirectory() as home:
                    target = old_key_file(home, old)
                    result = subprocess.run(
                        [*command, options + script], input=typed, capture_output=True, text=True,
                        encoding="utf-8", env={"HOME": home, "PATH": "/usr/bin:/bin"},
                        cwd=home, timeout=30, check=False,
                    )
                    label = (shell, options, typed)
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertEqual(result.stdout, shown + NOTHING_SAVED, label)
                    self.assertEqual(target.read_text(encoding="utf-8"), old, label)
                    self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600, label)

    def test_a_read_timeout_at_a_prompt_says_that_nothing_was_saved(self) -> None:
        # bash's TMOUT, which hardened profiles set read-only (`readonly TMOUT=900`), is also the
        # timeout of `read`: when it runs out at a prompt, `read` fails as at Control-D, and the
        # block says that nothing was saved and keeps an old key file. A value pasted before that
        # without Return, or after it, goes to the shell (see the known limits in AGENTS.md). One
        # second here, with the input left open before the key or after it, under `set -u`. Fake
        # values only.
        old = header_line("testkeyAAAAAAAAAAAAA0123", "testtokenBBBBBBBBBBBB4567")
        for bash in dict.fromkeys(("/bin/bash", shutil.which("bash") or "/bin/bash")):
            for sent, shown in (("", KEY_PROMPT), (KEY + "\n", f"{KEY_PROMPT}\n{TOKEN_PROMPT}")):
                with tempfile.TemporaryDirectory() as home:
                    target = old_key_file(home, old)
                    read_end, write_end = os.pipe()
                    os.write(write_end, sent.encode())
                    try:
                        result = subprocess.run(
                            [bash, "--noprofile", "--norc", "-c",
                             "readonly TMOUT=1\nset -u\n" + "\n".join(KEY_LINES)],
                            stdin=read_end, capture_output=True, text=True, encoding="utf-8",
                            env={"HOME": home, "PATH": "/usr/bin:/bin"}, cwd=home, timeout=30,
                            check=False,
                        )
                    finally:
                        os.close(read_end)
                        os.close(write_end)
                    label = (bash, sent)
                    self.assertEqual((result.returncode, result.stderr), (0, ""), label)
                    self.assertEqual(result.stdout, shown + NOTHING_SAVED, label)
                    self.assertEqual(target.read_text(encoding="utf-8"), old, label)

    def test_a_debug_trap_of_the_users_bash_never_gets_a_value(self) -> None:
        # With bash's `set -T`, which bash-preexec can turn on, a DEBUG trap set before the block
        # also runs in it, before each command, and `$_` there is the last argument of the command
        # before: before the save line's `chmod`, the token. bash-preexec's trap passes `"$_"` on.
        # `trap - DEBUG` drops the trap early in the block, in any bash. Fake values only.
        trap = "set -T; trap 'printf \"%s\\n\" \"$_\" >> \"$HOME/trap.log\"' DEBUG\n"
        with tempfile.TemporaryDirectory() as home:
            result = subprocess.run(
                [*shell_commands()["bash"], trap + "\n".join(KEY_LINES)], input=f"{KEY}\n{TOKEN}\n",
                capture_output=True, text=True, encoding="utf-8",
                env={"HOME": home, "PATH": "/usr/bin:/bin"}, cwd=home, timeout=30, check=False,
            )
            self.assertEqual((result.returncode, result.stderr), (0, ""))
            self.assertEqual(result.stdout, SAVED_OUTPUT)
            seen = Path(home, "trap.log").read_text(encoding="utf-8").splitlines()
            # The trap ran in the block: it got `unset`'s last argument before the next line.
            self.assertIn("TRELLO_TOKEN", seen)
            self.assertEqual([line for line in seen if KEY in line or TOKEN in line], [])

    def test_key_lines_neither_trace_nor_export_the_values(self) -> None:
        # A user's shell may trace commands (`set -x`), export every variable (`set -a`) or
        # already export the block's names. The first line turns tracing and exporting off and
        # drops the names, for the block only, so no trace shows a value and `mkdir`, `rm` and
        # `chmod` never receive one. The stand-ins log their environment and the core-file limit
        # they inherit, and run the real commands. Fake values only.
        for shell, command in shell_commands().items():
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
                           "export TRELLO_KEY=old TRELLO_TOKEN=old\n"
                           f'ulimit -c "$(ulimit -Hc)"; ulimit -c > "{log}.shell"\n'
                           "set -x -a\n")
                result = run_key_lines(command, prelude + "\n".join(KEY_LINES), home, KEY, TOKEN)
                self.assertEqual(result.returncode, 0, (shell, result.stderr))
                self.assertEqual(result.stdout, SAVED_OUTPUT, shell)
                for value in (KEY, TOKEN):
                    self.assertNotIn(value, result.stdout + result.stderr, shell)
                environments = log.read_text(encoding="utf-8")
                self.assertEqual(environments.count("PATH="), 4, shell)  # mkdir, chmod, rm, chmod
                self.assertNotIn("TRELLO_", environments, shell)
                # From the shell's limit, raised to the hard one (unlimited on macOS and in the
                # container), to the block's 0; at a hard limit of 0 they get 0 without the block.
                with self.subTest(shell=shell, check="the core-file limit of the stand-ins"):
                    if Path(f"{log}.shell").read_text().split() == ["0"]:
                        self.skipTest("hard core-file limit 0: `ulimit -c 0` cannot be told apart")
                    self.assertEqual(Path(f"{log}.core").read_text().split(), ["0"] * 4, shell)
                key_file = Path(home, ".config", "brane-trello", "trello.curl")
                self.assertEqual(key_file.read_text(encoding="utf-8"), header_line(KEY, TOKEN),
                                 shell)

    def test_the_save_line_runs_rm_itself_not_an_alias_or_function_of_the_user(self) -> None:
        # A user's `rm` alias or function, such as a trash wrapper, could keep the old key file in a
        # trash folder: `command rm` runs the program. Each logs its call here. The block is read
        # after the alias is set, as a paste is (bash needs expand_aliases). Fake values only.
        for shell, command in shell_commands().items():
            aliases = "shopt -s expand_aliases\n" if shell == "bash" else ""
            for wrapper in ('rm() { echo rm >> ~/rm.log; command rm "$@"; }',
                            "alias rm='echo rm >> ~/rm.log; command rm'"):
                with tempfile.TemporaryDirectory() as home:
                    Path(home, "block.sh").write_text("\n".join(KEY_LINES) + "\n", encoding="utf-8")
                    result = run_key_lines(command, f"{aliases}{wrapper}\n. ~/block.sh", home,
                                           KEY, TOKEN)
                    self.assertEqual((result.returncode, result.stderr, result.stdout),
                                     (0, "", SAVED_OUTPUT), (shell, wrapper))
                    self.assertFalse(Path(home, "rm.log").exists(), (shell, wrapper))

    def test_curl_sends_the_documented_header_from_the_file(self) -> None:
        # The file the lines write is a curl configuration file that makes curl send Trello's
        # documented Authorization header. A test server on the loopback address records it;
        # nothing contacts Trello, and the values are fake.
        curl = shutil.which("curl", path="/usr/bin:/bin")
        if curl is None:
            self.skipTest("curl is not installed here")
        _Recorder.headers_seen = []
        server = HTTPServer(("127.0.0.1", 0), _Recorder)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as home:
                command = shell_commands()["bash"]
                saved = run_key_lines(command, "\n".join(KEY_LINES), home, KEY, TOKEN)
                self.assertEqual(saved.returncode, 0)
                config = Path(home, ".config", "brane-trello", "trello.curl")
                port = server.server_address[1]
                result = subprocess.run(
                    [curl, "-q", "-sS", "--max-time", "10", "-K", str(config),
                     f"http://127.0.0.1:{port}/1/{ROUTES['ME']}"],
                    capture_output=True, text=True, env={"HOME": home, "PATH": "/usr/bin:/bin"},
                    timeout=30, check=False,
                )
                self.assertEqual(result.returncode, 0, result.stderr)
        finally:
            server.shutdown()
            server.server_close()
        self.assertEqual(
            _Recorder.headers_seen,
            [f'OAuth oauth_consumer_key="{KEY}", oauth_token="{TOKEN}"'],
        )

    def test_curl_without_a_usable_key_file(self) -> None:
        # commands.md, exit code 26: curl 7.83.0 or newer stops before it sends anything when
        # CONFIG is missing or unreadable, but an empty file or a folder in its place does not
        # stop curl 8.7.1, which then sends the request without the key and the token. A test
        # server on the loopback address records what arrives; nothing contacts Trello.
        curl = shutil.which("curl", path="/usr/bin:/bin")
        if curl is None:
            self.skipTest("curl is not installed here")
        words = subprocess.run([curl, "--version"], capture_output=True, text=True, timeout=30,
                               check=False).stdout.split()
        version = tuple(int(part) for part in re.findall(r"[0-9]+", words[1])[:3])
        if version < (7, 83, 0):
            self.skipTest(f"curl {words[1]} is older than the forms need")
        commands = normalized(read_text(COMMANDS_MD))
        self.assertIn("An empty key file, or a folder in its place, is no such case: curl 8.7.1 "
                      "then sends the request without the key and the token", commands)
        server = HTTPServer(("127.0.0.1", 0), _Recorder)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with tempfile.TemporaryDirectory() as home:
                cases = {"missing": Path(home, "missing.curl"), "empty": Path(home, "empty.curl"),
                         "folder": Path(home, "folder.curl")}
                cases["empty"].write_text("", encoding="utf-8")
                cases["folder"].mkdir()
                if os.geteuid() != 0:  # root reads any file
                    cases["unreadable"] = Path(home, "unreadable.curl")
                    cases["unreadable"].write_text(header_line(KEY, TOKEN), encoding="utf-8")
                    cases["unreadable"].chmod(0)
                port = server.server_address[1]
                for case, config in cases.items():
                    _Recorder.headers_seen = []
                    result = subprocess.run(
                        [curl, "-q", "-sS", "--max-time", "10", "-K", str(config),
                         f"http://127.0.0.1:{port}/1/{ROUTES['ME']}"],
                        capture_output=True, text=True,
                        env={"HOME": home, "PATH": "/usr/bin:/bin"}, timeout=30, check=False,
                    )
                    if case in ("missing", "unreadable"):
                        self.assertEqual(result.returncode, 26, (case, result.stderr))
                        self.assertEqual(_Recorder.headers_seen, [], case)
                    else:
                        self.assertEqual(set(_Recorder.headers_seen) - {""}, set(), case)
                        if version == (8, 7, 1):
                            self.assertEqual((result.returncode, _Recorder.headers_seen),
                                             (0, [""]), (case, result.stderr))
        finally:
            server.shutdown()
            server.server_close()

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
        self.assertIn(" --proto '=https' --proto-redir '=https' ", CHECK_LINE)
        words = shlex.split(CHECK_LINE)
        self.assertEqual(words[0], "curl")
        self.assertEqual(tuple(words[1:15]), PREFIX[1:-1])
        self.assertEqual(words[15], CONFIG_FILE)
        self.assertEqual(words[16:], [API + ROUTES["ME"]])
        self.assertTrue(CHECK_LINE.endswith(f" '{API}{ROUTES['ME']}'"))
        config = "/Users/alice" + words[15].removeprefix("~")
        self.assertEqual(classify(("/usr/bin/curl", *words[1:15], config, *words[16:])), "ME")
        self.assertEqual(shlex.split(REMOVE_LINE), ["rm", "-f", CONFIG_FILE])
        self.assertEqual(shlex.split(CURL_CHECK_LINE), ["ls", "-lL", "$(command -v curl)"])
        self.assertEqual(shlex.split(FOLDER_CHECK_LINE),
                         ["ls", "-ld", "~/.config", CONFIG_HOME, CONFIG_FILE])


class SetupStepsTests(unittest.TestCase):
    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            ["1. Check curl", "2. Create an API key", "3. Create a token",
             "4. Check the environment", "5. Save the key and the token in a curl configuration "
             "file", "6. Check it", "7. Tell the Agent the paths", "8. First live use"],
        )
        for heading in ("Replacing the token", "Removing access"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        self.assertEqual(len(_setup_message(README_MD)), 1)
        self.assertEqual(_setup_message(README_MD), _setup_message(SETUP_MD))

    def test_both_state_the_same_setup_facts(self) -> None:
        # Short facts, not sentences, so that either page's wording can change.
        for path in (README_MD, SETUP_MD):
            text = normalized(prose(read_text(path)))
            for fact in (
                "7.83.0", "without the key and the token", "7.81.0", "8.4.0",
                "Windows PowerShell", "`ls -lL`", "`root`", "`-rwxr-xr-x`",
                "`https://trello.com/apps/admin`", "Joint Development Agreement",
                "Atlassian's Developer Terms", "Generate a new API Key", "never paste",
                "into a conversation",
                "`scope=read`", "`scope=read,write`", "Never `account`", "`1hour`", "`1day`",
                "`30days`", "`never`", "whole account", "32 hexadecimal", "not verified",
                "`umask 077`", "`read -rs`", "`>|`", "`noclobber`", "`unset`",
                "`(` and `)` make the shell read every line before it runs any", "subshell",
                "Control-C", "`set +x +a`",
                "`set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0`, acts in the block only",
                "keeps the block from writing a core file",
                "allows core files and Control-\\ ends the block",
                "turns off job control in the block", "`POSIX_JOBS`", "`read` fails",
                "can't trap SIGTSTP in interactive shells", "refuse the trap that follows",
                "before its first prompt", "Had the block ended at once under `POSIX_JOBS`",
                "makes Control-Z do nothing while the block waits", "resumed with `fg`",
                "drops a DEBUG trap that the block inherited",
                "in bash 5.1 and 5.2 with the `set -T` or `extdebug` option",
                "hand the terminal back to", "after the block's `mkdir` and `chmod`",
                "show its first prompt and stop there", "on the screen and into its history",
                "at least 20 characters", "asks for the key again", "asks for that one again",
                "holds a character the block does not list", "one value per pass",
                "keeping a key it has taken", "`TRELLO_KEY= TRELLO_TOKEN=` before the loop",
                "`nounset`",
                "for stopped after Control-Z", "pasted a second time", "read hidden and never run",
                "as after Control-D", "the loop ends without a token", "`TMOUT`",
                "shell's command line", "ended the wait after", "pressed Return, it is now on",
                "Control-C, not Return, to drop it", "kill ring",
                "Control-Y brings it back",
                "`command rm -f`", "an `rm` alias or function", "bash or zsh", "ksh93",
                "ends by naming the file it wrote, or by saying that nothing was saved",
                "keep a value pasted without Return before Control-D",
                "`trap - TSTP` lets Control-Z stop the block again once it has both values",
                "lets `rm` and `chmod` stop at Control-Z while the block ignores it",
                "spinning until Control-C", "finishes after `fg`",
                "in zsh 5.9", "prompt does not come back after that `fg`",
                "a race in zsh itself, with or without the block's traps",
                "without writing the new one",
                "running the block again saves the key and the token",
                "bash with its `nocasematch` option set",
                "whose lowercase form is listed, such as the Kelvin sign",
                "one at a time", "bash 3.2", "spelled out one by one", "accented letters",
                "history reference", "`drwx------`", "`-rw-------`", "without `~`",
                "`invalid token`", "Revoke", "Applications",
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
        phrases = ("open boards", "the lists of one board and the cards of one list",
                   "one new card, one comment on it, one change of its name or due date, and "
                   "archiving it, each approved on its own")
        for item, phrase in zip(items, phrases, strict=True):
            self.assertIn(phrase, item)
        self.assertIn("with a read and write token, on a test board of", items[2])
        readme = normalized(section(read_text(README_MD), "### 8. First live use"))
        for phrase in (*phrases, "on a test board of your own without other members"):
            self.assertIn(phrase, readme)

    def test_setup_message_names_only_the_two_paths(self) -> None:
        (message,) = _setup_message(SETUP_MD)
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["curl", "config"])
        self.assertTrue(fields["config"].endswith("/.config/brane-trello/trello.curl"))
        request = (fields["curl"], *PREFIX[1:-1], fields["config"], API + ROUTES["ME"])
        self.assertEqual(classify(request), "ME")
        for word in ("key", "token", "OAuth"):
            self.assertNotIn(word, message)


if __name__ == "__main__":
    unittest.main()
