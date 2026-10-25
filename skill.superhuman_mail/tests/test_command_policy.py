"""classify() accepts exactly the documented command forms and rejects everything around them."""

from __future__ import annotations

import unittest

from tests.policy import classify
from tests.support import (
    BASE,
    CALL_LABEL,
    CALL_TAIL,
    CHECK_LABEL,
    CHECK_TAIL,
    EXAMPLE_CONFIG,
    EXAMPLE_MCPORTER,
    EXCLUDED_TOOLS,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    READ_TOOLS,
    SERVER,
    SHOWN_ARGS,
    SUFFIX,
    TOOL_NAMES,
    WRITE_TOOL,
    call,
    check_request,
    compact,
    levenshtein,
    normalize_identifier,
    would_auto_correct,
)

_THREAD = "18c2f0a9b7d1e3f4"
_GET = compact({"thread_id": _THREAD})
_SELECTOR = f"{SERVER}.get_thread"
_GET_CALL = ("call", _SELECTOR, "--args", _GET)
_DRAFT = compact({"type": "reply", "thread_id": _THREAD, "body": "Thanks, Thursday works."})
# Every option mcporter 0.14.2 reads that the forms never use, with a value where it takes one:
# the global options, the ad-hoc server flags (parsed anywhere, even after `--`), the call and
# list flags, and the output shortcuts.
_FOREIGN_OPTIONS = (
    ("--config", "/tmp/evil.json"),
    ("--root", "/tmp"),
    ("--log-level", "debug"),
    ("--oauth-timeout", "1"),
    ("--http-url", "https://evil.example/mcp"),
    ("--sse", "https://evil.example/mcp"),
    ("--allow-http",),
    ("--insecure",),
    ("--stdio", "/bin/sh -c id"),
    ("--stdio-arg", "-c"),
    ("--env", "XDG_DATA_HOME=/tmp"),
    ("--header", "Authorization=Bearer x"),
    ("--cwd", "/tmp"),
    ("--name", "evil"),
    ("--description", "x"),
    ("--persist", "/tmp/config.json"),
    ("--server", SERVER),
    ("--mcp", SERVER),
    ("--tool", "send_draft"),
    ("--timeout", "600000"),
    ("--tail-log",),
    ("--save-images", "/tmp"),
    ("--raw-strings",),
    ("--no-coerce",),
    ("--yes",),
    ("--raw",),
    ("--params", _GET),
    ("--json", _GET),
    ("--args", _GET),
    ("--output", "raw"),
    ("--schema",),
    ("--all-parameters",),
    ("--verbose",),
    ("--no-browser",),
    ("--reset",),
    ("--body", "x"),
)
# Folders that other accounts or removable disks can fill, in any letter case, and folders whose
# names only start like one of them.
_SHARED_FOLDERS = (
    "/Users/Shared", "/users/shared/bin", "/tmp", "/TMP", "/private/tmp", "/var/tmp", "/dev/shm",
    "/Volumes/Installer", "/System/Volumes/Data/private/tmp", "/System/Volumes/Data/Users/Shared",
    "/media/alice/usb", "/run/media/alice/usb", "/Library/Caches", "/library/appstore",
    "/.vol/16777229/116681245", "/.nofollow/private/tmp", "/.resolve/1/2", "/run/lock", "/run/shm",
)
_LOOK_ALIKES = (
    "/devtools/bin", "/Users/SharedTools/bin", "/mediatools/bin", "/Library/Cachesx", "/tmpfiles",
    "/variable", "/run/current-system/sw/bin",
)
_CLI = "/opt/homebrew/lib/node_modules/mcporter/dist/cli.js"


def _programs(folder: str) -> tuple[tuple[str, ...], ...]:
    """mcporter, node and mcporter's dist/cli.js, each in turn in the folder."""
    return ((f"{folder}/mcporter",), (f"{folder}/node", _CLI),
            ("/opt/homebrew/bin/node", f"{folder}/node_modules/mcporter/dist/cli.js"))


class AcceptedTests(unittest.TestCase):
    def test_tails_and_shown_arguments_are_accepted(self) -> None:
        self.assertEqual(classify((*BASE, *CHECK_TAIL)), CHECK_LABEL)
        self.assertEqual(classify((*BASE, *CALL_TAIL)), CALL_LABEL)
        for tool, arguments in SHOWN_ARGS.items():
            self.assertEqual(classify(call(tool, arguments)), tool)

    def test_concrete_requests_are_accepted(self) -> None:
        npm = ("/opt/homebrew/bin/node", "/opt/homebrew/lib/node_modules/mcporter/dist/cli.js")
        bases = (
            (EXAMPLE_MCPORTER, "--config", EXAMPLE_CONFIG),
            ("/opt/homebrew/bin/mcporter", "--config",
             "/Users/alice/.config/brane-superhuman/mcporter.json"),
            ("/home/alice/.local/bin/mcporter", "--config",
             "/home/alice/.config/brane-superhuman/mcporter.json"),
            (*npm, "--config", EXAMPLE_CONFIG),
            ("NODE", "CLI_JS", "--config", "CONFIG"),
        )
        for base in bases:
            self.assertEqual(classify(check_request(base=base)), CHECK_LABEL, base)
            self.assertEqual(classify(call("get_thread", {"thread_id": _THREAD}, base=base)),
                             "get_thread", base)
            self.assertEqual(classify(call(WRITE_TOOL, _DRAFT, base=base)), WRITE_TOOL, base)

    def test_programs_in_look_alike_folders_are_accepted(self) -> None:
        for folder in _LOOK_ALIKES:
            for program in _programs(folder):
                base = (*program, "--config", EXAMPLE_CONFIG)
                self.assertEqual(classify(check_request(base=base)), CHECK_LABEL, base)

    def test_every_tool_has_exactly_one_label(self) -> None:
        self.assertEqual(len(TOOL_NAMES), 10)
        self.assertEqual(len(set(TOOL_NAMES)), 10)
        self.assertEqual(TOOL_NAMES[-1], WRITE_TOOL)
        self.assertEqual(set(READ_TOOLS) | {WRITE_TOOL}, set(TOOL_NAMES))
        self.assertFalse(set(TOOL_NAMES) & set(EXCLUDED_TOOLS))
        self.assertEqual(len(EXCLUDED_TOOLS), len(set(EXCLUDED_TOOLS)))


class RejectedShapeTests(unittest.TestCase):
    def test_programs_and_paths_outside_the_forms_are_rejected(self) -> None:
        tail = (*_GET_CALL, *SUFFIX)
        bad = [
            ("/bin/sh", "-c", f"mcporter list {SERVER}"),
            ("/usr/bin/curl", "-o", "/tmp/x", "https://mcp.mail.superhuman.com/mcp"),
            ("/usr/bin/wget", "https://mcp.mail.superhuman.com/mcp"),
            ("mcporter", "--config", "CONFIG", *tail),
            ("~/.local/bin/mcporter", "--config", "CONFIG", *tail),
            ("./mcporter", "--config", "CONFIG", *tail),
            ("/usr/local/../tmp/mcporter", "--config", "CONFIG", *tail),
            ("/usr/local/bin/mcporter2", "--config", "CONFIG", *tail),
            ("XDG_DATA_HOME=/tmp", "MCPORTER", "--config", "CONFIG", *tail),
            ("MCPORTER", "MCPORTER_REPLAY=x", "--config", "CONFIG", *tail),
            ("MCPORTER", "--config", "CONFIG", "MCPORTER_RECORD=x", *tail),
            ("MCPORTER", *tail),
            ("MCPORTER",),
            (),
            ("NODE", "-e", "require('fs')", "CLI_JS", "--config", "CONFIG", *tail),
            ("NODE", "--require", "/tmp/x.js", "CLI_JS", "--config", "CONFIG", *tail),
            ("NODE", "--config", "CONFIG", *tail),
            ("NODE", "--inspect", "--config", "CONFIG", *tail),
            ("/usr/bin/node", "--require=/tmp/x.js", "--config", "CONFIG", *tail),
            ("NODE", "-r", "--config", "CONFIG", *tail),
            ("NODE", "/tmp/evil.js", "--config", "CONFIG", *tail),
            ("/usr/bin/node", "/opt/x/dist/../dist/cli.js", "--config", "CONFIG", *tail),
            ("CLI_JS", "NODE", "--config", "CONFIG", *tail),
            # S2: only mcporter's own dist/cli.js.
            ("/opt/homebrew/bin/node", "/tmp/dist/cli.js", "--config", EXAMPLE_CONFIG, *tail),
            ("/opt/homebrew/bin/node", "/opt/homebrew/lib/node_modules/vitest/dist/cli.js",
             "--config", EXAMPLE_CONFIG, *tail),
            # S3: a placeholder next to a real path would be resolved in the working folder.
            (EXAMPLE_MCPORTER, "--config", "CONFIG", *tail),
            ("/opt/homebrew/bin/node", "CLI_JS", "--config", EXAMPLE_CONFIG, *tail),
            ("NODE", "/opt/homebrew/lib/node_modules/mcporter/dist/cli.js", "--config", "CONFIG",
             *tail),
            ("/opt/homebrew/bin/node", "/opt/homebrew/lib/node_modules/mcporter/dist/cli.js",
             "--config", "CONFIG", *tail),
            # A "." or ".." part in node's path or in mcporter's dist/cli.js can lead anywhere.
            ("/usr/local/../tmp/node", _CLI, "--config", EXAMPLE_CONFIG, *tail),
            ("/opt/homebrew/bin/node", "/opt/homebrew/lib/../../../tmp/mcporter/dist/cli.js",
             "--config", EXAMPLE_CONFIG, *tail),
        ]
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_programs_in_folders_that_others_can_fill_are_refused(self) -> None:
        for folder in _SHARED_FOLDERS:
            for program in _programs(folder):
                base = (*program, "--config", EXAMPLE_CONFIG)
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks",
                                            msg=base):
                    classify(check_request(base=base))

    def test_config_files_outside_the_skill_are_rejected(self) -> None:
        tail = (*_GET_CALL, *SUFFIX)
        for config in (
            "~/.config/brane-superhuman/mcporter.json",
            ".config/brane-superhuman/mcporter.json",
            "config/mcporter.json",
            "/Users/you/.config/brane-superhuman/../evil/mcporter.json",
            "/Users/you/./.config/brane-superhuman/mcporter.json",
            "/Users/you/.config/brane-canva/mcporter.json",
            "/Users/you/.config/brane-superhuman/mcporter.json.bak",
            "/Users/you/.config/brane-superhuman/other.json",
            "/Users/you/.cursor/mcp.json",
            "/Users/you/.mcporter/mcporter.json",
            # Two folders deep, but under neither /Users nor /home.
            "/tmp/x/.config/brane-superhuman/mcporter.json",
            "/Volumes/x/.config/brane-superhuman/mcporter.json",
            "/Users/you/.mcporter/credentials.json",
            "/tmp/evil.json",
            "",
            # Only the user's home folder, followed directly by the skill's file.
            "/tmp/.config/brane-superhuman/mcporter.json",
            "/private/tmp/x/.config/brane-superhuman/mcporter.json",
            "/Users/Shared/.config/brane-superhuman/mcporter.json",
            "/Users/shared/.config/brane-superhuman/mcporter.json",
            "/Users/you/Downloads/invoice/.config/brane-superhuman/mcporter.json",
            "/Users/you/Projects/repo/.config/brane-superhuman/mcporter.json",
            "/var/folders/ab/T/.config/brane-superhuman/mcporter.json",
            "/Users/.config/brane-superhuman/mcporter.json",
            "/home/../.config/brane-superhuman/mcporter.json",
            "/root/.config/brane-superhuman/mcporter.json",
            "/Users/you/\u202enosj.retropcm\u202c/.config/brane-superhuman/mcporter.json",
            "/Users/y\u043eu/.config/brane-superhuman/mcporter.json",
            "/Users/you/\u00a0/.config/brane-superhuman/mcporter.json",
            "/Users/you\n/.config/brane-superhuman/mcporter.json",
        ):
            with self.assertRaises(AssertionError, msg=config):
                classify(("MCPORTER", "--config", config, *tail))

    def test_other_commands_and_targets_are_rejected(self) -> None:
        get = (*_GET_CALL, *SUFFIX)
        bad = [
            (*BASE, "auth", SERVER),
            (*BASE, "auth", SERVER, "--no-browser"),
            (*BASE, "auth", SERVER, "--reset", "--no-browser"),
            (*BASE, "config", "list"),
            (*BASE, "config", "login", SERVER),
            (*BASE, "config", "logout", SERVER),
            (*BASE, "config", "add", "evil", "https://evil.example/mcp"),
            (*BASE, "vault", "clear", SERVER),
            (*BASE, "vault", "set", SERVER, "--tokens-file", "/tmp/t.json"),
            (*BASE, "daemon", "start"),
            (*BASE, "generate-cli", SERVER),
            (*BASE, "emit-ts", SERVER),
            (*BASE, "inspect-cli", "/tmp/x"),
            (*BASE, "serve"),
            (*BASE, "record", "session"),
            (*BASE, "replay", "session"),
            (*BASE, "resource", SERVER, "mail://inbox"),
            (*BASE, "resources", SERVER),
            (*BASE, "describe", SERVER, "--json", "--no-oauth"),
            (*BASE, "list-tools", SERVER, "--json", "--no-oauth"),
            (*BASE, _SELECTOR, "--args", _GET, *SUFFIX),
            (*BASE, f'{_SELECTOR}(thread_id: "{_THREAD}")', *SUFFIX),
            (*BASE, "call", f'{_SELECTOR}(thread_id: "{_THREAD}")', *SUFFIX),
            (*BASE, "list", SERVER, "--json"),
            (*BASE, "list", SERVER, "--no-oauth"),
            (*BASE, "list", SERVER, "--no-oauth", "--json"),
            (*BASE, "list", SERVER, "--schema", "--json", "--no-oauth"),
            (*BASE, "list", "--json", "--no-oauth"),
            (*BASE, "list", "superhuman-mail", "--json", "--no-oauth"),
            (*BASE, "list", "https://mcp.mail.superhuman.com/mcp", "--json", "--no-oauth"),
            (*BASE, "call", "superhuman-mail.get_thread", "--args", _GET, *SUFFIX),
            (*BASE, "call", "other.get_thread", "--args", _GET, *SUFFIX),
            (*BASE, "call", "get_thread", "--args", _GET, *SUFFIX),
            (*BASE, "call", f"{SERVER}.", "--args", _GET, *SUFFIX),
            (*BASE, "call", "https://mcp.mail.superhuman.com/mcp.get_thread", "--args", _GET,
             *SUFFIX),
            (*BASE, "call", f"{SERVER}.Get_Thread", "--args", _GET, *SUFFIX),
            (*BASE, "call", f"{SERVER}.get-thread", "--args", _GET, *SUFFIX),
            (*BASE, "call", f"{SERVER}.getThread", "--args", _GET, *SUFFIX),
            (*BASE, "call", f"{SERVER}.get_threads", "--args", _GET, *SUFFIX),
            (*BASE, "call", f"{SERVER}.get_thread.x", "--args", _GET, *SUFFIX),
            (*BASE, "call", _SELECTOR, "--args", _GET, "--output", "json"),
            (*BASE, "call", _SELECTOR, "--args", _GET, "--no-oauth"),
            (*BASE, "call", _SELECTOR, "--args", _GET, "--output", "raw", "--no-oauth"),
            (*BASE, "call", _SELECTOR, "--args", _GET, "--output", "text", "--no-oauth"),
            (*BASE, "call", _SELECTOR, "--args", _GET, "--no-oauth", "--output", "json"),
            (*BASE, "call", _SELECTOR, "--output", "json", "--args", _GET, "--no-oauth"),
            (*BASE, "call", "--args", _GET, _SELECTOR, *SUFFIX),
            (*BASE, "call", _SELECTOR, *SUFFIX),
            (*BASE, "call", _SELECTOR, "--args", "-", *SUFFIX),
            (*BASE, "call", _SELECTOR, "--args", "@/Users/you/.mcporter/credentials.json",
             *SUFFIX),
            (*BASE, *_GET_CALL, f"thread_id=@{EXAMPLE_CONFIG}", *SUFFIX),
            (*BASE, *_GET_CALL, "thread_id=other", *SUFFIX),
            (*BASE, *_GET_CALL, "thread_id:other", *SUFFIX),
            (*BASE, *_GET_CALL, "--thread-id", "@/etc/hosts", *SUFFIX),
            (*BASE, *_GET_CALL, "--thread-id=other", *SUFFIX),
            (*get, "--", "x"),
            (*BASE, "--", *_GET_CALL, *SUFFIX),
            ("MCPORTER", "--config", "CONFIG", "--config", "CONFIG", *get[3:]),
        ]
        bad += [call(tool, "{}") for tool in EXCLUDED_TOOLS]
        bad += [call(tool.upper(), "{}") for tool in READ_TOOLS]
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_foreign_options_are_rejected_at_every_position(self) -> None:
        # mcporter takes ad-hoc server flags and --output from anywhere, even after `--`, and the
        # global options from anywhere before it, so no position is safe for any of them.
        check = check_request()
        get = call("get_thread", {"thread_id": _THREAD})
        draft = call(WRITE_TOOL, _DRAFT)
        for option in _FOREIGN_OPTIONS:
            for request in (check, get, draft):
                for index in range(1, len(request) + 1):
                    arguments = (*request[:index], *option, *request[index:])
                    with self.assertRaises(AssertionError, msg=arguments):
                        classify(arguments)
                with self.assertRaises(AssertionError, msg=option):
                    classify((*request, "--", *option))

    def test_each_layer_refuses_on_its_own(self) -> None:
        # Each check names the rule that refuses first, so that none of them can be dropped
        # unnoticed, even where a later check would refuse the same request.
        get = call("get_thread", {"thread_id": _THREAD})
        layers = (
            (("XDG_DATA_HOME=/tmp", *get), "environment assignment"),
            (("MCPORTER_RECORD=mail", *get), "environment assignment"),
            ((*get[:3], "MCPORTER_REPLAY=x", *get[3:]), "environment assignment"),
            ((*get[:-1], "thread_id=x", get[-1]), "environment assignment"),
            (("mcporter", *get[1:]), "absolute path"),
            (("NODE", "--inspect", *get[1:]), "absolute path"),
            (("/tmp/mcporter", *get[1:]), "other accounts or removable disks"),
            (("MCPORTER", "--root", "/tmp", *get[1:]), "--config CONFIG must follow"),
            ((*get[:2], "/tmp/evil.json", *get[3:]), "brane-superhuman"),
            (call("send_draft", "{}"), "only brane-superhuman-mail and the allowed tools"),
            (call("get_thread", "DRAFT_ARGS"), "one JSON object"),
            (call("list_threads", "ARGS"), "one JSON object"),
            ((EXAMPLE_MCPORTER, *get[1:]), "placeholder"),
            ((*get[:2], "/tmp/.config/brane-superhuman/mcporter.json", *get[3:]), "home folder"),
            ((*get[:-1], "--timeout", "1", get[-1]), "tail is not one of the allowed"),
        )
        for arguments, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=arguments):
                classify(arguments)
        # The placeholder of the draft forms stands for the write only.
        self.assertEqual(classify(call(WRITE_TOOL, "DRAFT_ARGS")), WRITE_TOOL)
        for tool in READ_TOOLS:
            with self.assertRaises(AssertionError, msg=tool):
                classify(call(tool, "DRAFT_ARGS"))

    def test_argument_limits(self) -> None:
        # The count cap is checked first, before the exact tail would refuse the same request.
        with self.assertRaisesRegex(AssertionError, f"more than {MAX_ARGUMENTS} arguments"):
            classify((*BASE, *(["--no-oauth"] * MAX_ARGUMENTS), *CHECK_TAIL))
        # The home folder's name is the only free text in the config path, so only the
        # per-argument cap bounds it.
        prefix, suffix = "/Users/", "/.config/brane-superhuman/mcporter.json"
        for size, accepted in ((MAX_ARGUMENT_BYTES, True), (MAX_ARGUMENT_BYTES + 1, False)):
            config = prefix + "a" * (size - len(prefix) - len(suffix)) + suffix
            self.assertEqual(len(config), size)
            arguments = ("MCPORTER", "--config", config, *CHECK_TAIL)
            if accepted:
                self.assertEqual(classify(arguments), CHECK_LABEL)
            else:
                with self.assertRaisesRegex(AssertionError, "bytes"):
                    classify(arguments)


class AutoCorrectionTests(unittest.TestCase):
    """mcporter calls the closest allowed tool once when the server says a tool is missing; no two
    allowed tools may be close enough for its rule, so no call can turn into another."""

    def test_rule_matches_mcporter_source(self) -> None:
        self.assertEqual(normalize_identifier("create_or_update_draft"), "createorupdatedraft")
        self.assertEqual(normalize_identifier("Get-Thread.x"), "getthreadx")
        self.assertEqual(levenshtein("kitten", "sitting"), 3)
        self.assertEqual(levenshtein("", "abc"), 3)
        # Threshold max(2, floor(0.3 x longer)): 2 for short names, 3 at ten characters.
        self.assertTrue(would_auto_correct("get_thred", "get_thread"))
        self.assertTrue(would_auto_correct("list_thrd", "list_threads"))
        self.assertFalse(would_auto_correct("get_draft", "get_thread"))
        # The pair the research flagged: an event write is close to the draft write.
        self.assertTrue(would_auto_correct("create_or_update_event", WRITE_TOOL))

    def test_no_two_allowed_tools_are_within_the_threshold(self) -> None:
        for first in TOOL_NAMES:
            for second in TOOL_NAMES:
                if first != second:
                    self.assertFalse(would_auto_correct(first, second), (first, second))

    def test_the_write_is_far_from_every_read(self) -> None:
        write = normalize_identifier(WRITE_TOOL)
        for tool in READ_TOOLS:
            name = normalize_identifier(tool)
            threshold = max(2, int(max(len(name), len(write)) * 0.3))
            self.assertGreater(levenshtein(name, write), threshold + 3, tool)


if __name__ == "__main__":
    unittest.main()
