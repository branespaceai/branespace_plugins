"""classify() accepts the documented requests with real values and refuses every change to them.

These are the mutations the approval checklist asks the user to catch: a changed prefix, program,
token file, URL, option, JSON key or value, path, name or text.
"""

from __future__ import annotations

import json
import re
import unittest

from tests.policy import PolicyError, check_text, classify, quote_pair
from tests.support import (
    AGENTS_MD,
    ARG_HEADER,
    COMMANDS_MD,
    CONFIG_INDEX,
    CURL_REFUSED_FOLDERS,
    FORMS,
    MAX_ARGUMENT_BYTES,
    MAX_NAME,
    MAX_TEXT_BYTES,
    MAX_WORDS,
    PREFIX,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    UPLOAD_FORMS,
    canonical,
    hidden_characters,
    normalized,
    prefix,
    read_text,
    request,
)

CURL = "/usr/bin/curl"
READ = "/Users/alice/.config/brane-dropbox/read.curl"
UPLOAD = "/Users/alice/.config/brane-dropbox/upload.curl"
NOTE = "Agenda\n\n- Budget review\n- Hiring plan\n"
VALUES = {
    "LIST_FOLDER": {"FOLDER": "/Projects/2026"},
    "LIST_MORE": {"CURSOR": "AAGvR5xPq3uT0w-_Lm9KZ8yLwQ"},
    "SEARCH": {"WORDS": "budget review"},
    "DETAILS": {"ITEM": "/Notes/todo.md"},
    "READ_FILE": {"FILE": "/Notes/todo.md"},
    "CHECK_NAME": {"NEW_FILE": "/Notes/meeting notes.txt"},
    "SAVE_FILE": {"NEW_FILE": "/Notes/meeting notes.txt"},
}
E_ACUTE = "\N{LATIN SMALL LETTER E WITH ACUTE}"
ZWSP = "\N{ZERO WIDTH SPACE}"
NBSP = "\N{NO-BREAK SPACE}"
RLO = "\N{RIGHT-TO-LEFT OVERRIDE}"


def real(form: str, *, text: str = NOTE, **values: str) -> list[str]:
    """One form with real values: curl's path, the right token file, values and text."""
    config = UPLOAD if form in UPLOAD_FORMS else READ
    filled = {**VALUES[form], **values}
    return list(request(form, curl=CURL, config=config, text=text, **filled))


def replaced(arguments: list[str], index: int, value: str) -> list[str]:
    changed = list(arguments)
    changed[index] = value
    return changed


def with_argument(form: str, key: str, value: object) -> list[str]:
    """One form with its JSON argument changed, written canonically unless told otherwise."""
    arguments = real(form)
    index, header = _json_index(form)
    body = json.loads(arguments[index][len(header):])
    body[key] = value
    return replaced(arguments, index, header + canonical(body))


def _json_index(form: str) -> tuple[int, str]:
    if form == "READ_FILE":
        return len(PREFIX) + 3, ARG_HEADER
    if form == "SAVE_FILE":
        return len(PREFIX) + 1, ARG_HEADER
    return len(PREFIX) + 3, ""


class AcceptTests(unittest.TestCase):
    def test_each_form_with_real_values(self) -> None:
        for form in FORMS:
            self.assertEqual(classify(real(form)), form, form)
        self.assertEqual(classify(real("LIST_FOLDER", FOLDER="")), "LIST_FOLDER")
        self.assertEqual(classify(real("SAVE_FILE", NEW_FILE="/notes.md")), "SAVE_FILE")
        self.assertEqual(classify(real("READ_FILE", FILE="/Data/Report.JSON")), "READ_FILE")
        self.assertEqual(classify(real("SEARCH", WORDS="caf" + E_ACUTE)), "SEARCH")
        for curl in ("/opt/homebrew/opt/curl/bin/curl", "/usr/local/bin/curl",
                     "/home/alice/.local/bin/curl", "/opt/net/bin/curl", "/usr/local/proc/curl"):
            self.assertEqual(classify(replaced(real("DETAILS"), 0, curl)), "DETAILS")
        linux = replaced(real("DETAILS"), CONFIG_INDEX, "/home/alice/.config/brane-dropbox/read.curl")
        self.assertEqual(classify(linux), "DETAILS")
        self.assertEqual(classify([CURL, "--version"]), "VERSION")
        self.assertEqual(classify(["CURL", "--version"]), "VERSION")

    def test_folders_that_only_start_like_a_refused_one_are_accepted(self) -> None:
        # The policy refuses whole folder names, each followed by `/`: a top-level folder whose
        # name merely starts like `/mnt`, `/net` or `/proc` is another folder, which no other
        # account, computer or disk fills because of its name.
        for curl in ("/mntdata/bin/curl", "/networks/curl", "/Networking/curl", "/netbsd/curl",
                     "/procfs/curl", "/proc2/curl", "/tmpfs/curl", "/media2/curl",
                     "/devices/curl", "/variable/curl", "/privatebin/curl", "/Volumes2/curl"):
            self.assertEqual(classify(replaced(real("DETAILS"), 0, curl)), "DETAILS", curl)

    def test_details_and_check_name_differ_only_in_their_token_file(self) -> None:
        # The same URL and JSON argument: the upload token file makes it a check of a new file,
        # whose path must then be a new file's path.
        check = real("CHECK_NAME")
        self.assertEqual(classify(replaced(check, CONFIG_INDEX, READ)), "DETAILS")
        details = replaced(real("DETAILS", ITEM="/Notes"), CONFIG_INDEX, UPLOAD)
        self.assertRaises(PolicyError, classify, details)
        self.assertEqual(prefix("CHECK_NAME")[CONFIG_INDEX], "UPLOAD_CONFIG")

    def test_non_ascii_values_are_escaped_and_named_by_their_escape(self) -> None:
        arguments = real("LIST_FOLDER", FOLDER="/Caf" + E_ACUTE)
        self.assertEqual(arguments[-2], '{"path": "/Caf\\u00e9", "limit": 25}')
        self.assertTrue(all(argument.isascii() for argument in arguments))
        pictograph = canonical({"path": "/" + chr(0x1F4C4)})
        self.assertEqual(pictograph, '{"path": "/\\ud83d\\udcc4"}')
        self.assertEqual(canonical({"path": "/a\x7fb"}), '{"path": "/a\\u007fb"}')
        self.assertEqual(canonical({"path": '/a"b\\c'}), '{"path": "/a\\"b\\\\c"}')
        # Only TEXT, the new file's content, goes out as it is.
        save = real("SAVE_FILE", text="Caf" + E_ACUTE + "\n")
        self.assertEqual(classify(save), "SAVE_FILE")
        self.assertEqual([argument for argument in save if not argument.isascii()],
                         ["Caf" + E_ACUTE + "\n"])


class PrefixTests(unittest.TestCase):
    def test_every_prefix_argument_is_required_once_and_in_order(self) -> None:
        for form in FORMS:
            arguments = real(form)
            for index in range(1, len(PREFIX)):
                removed = arguments[:index] + arguments[index + 1 :]
                self.assertRaises(PolicyError, classify, removed)
            for index in range(1, len(PREFIX) - 1):
                swapped = list(arguments)
                swapped[index], swapped[index + 1] = swapped[index + 1], swapped[index]
                if swapped != arguments:
                    self.assertRaises(PolicyError, classify, swapped)

    def test_prefix_values_cannot_change(self) -> None:
        arguments = real("LIST_FOLDER")
        for index, value in ((2, "=https,file"), (3, "+file"), (4, "-L"), (5, "=http"),
                             (7, "1"), (8, "-s"), (9, "--fail"), (11, "600"), (13, "9000000"),
                             (13, "65536"), (14, "--config")):
            self.assertRaises(PolicyError, classify, replaced(arguments, index, value))
        # Only READ_FILE caps the reply at 65,536 bytes.
        self.assertRaises(PolicyError, classify, replaced(real("READ_FILE"), 13, "700000"))

    def test_repeated_or_added_options_are_refused(self) -> None:
        for form in FORMS:
            arguments = real(form)
            url = arguments[-1]
            for extra in (["--max-redirs", "5"], ["--proto", "+file"], ["-K", READ], ["-L"],
                          ["-v"], ["-o", "/tmp/out"], ["--json", "{}"], ["-d", "@/etc/passwd"],
                          ["-H", "Authorization: Bearer x"], ["--url", url], [url],
                          ["-H", 'Dropbox-API-Path-Root: {".tag": "home"}'], ["-k"],
                          ["-x", "http://127.0.0.1:8080"], ["--next"], ["-X", "POST"]):
                self.assertRaises(PolicyError, classify, arguments[:-1] + extra + [url])
                self.assertRaises(PolicyError, classify, arguments + extra)
            self.assertRaises(PolicyError, classify, ["CURL_HOME=/tmp", *arguments])
            self.assertRaises(PolicyError, classify, ["/usr/bin/env", *arguments])

    def test_no_argument_but_text_holds_a_raw_line_break(self) -> None:
        # curl 8.7.1 sends a header argument's CR LF as the start of a second header, and a bare
        # LF as it is; the approval dialog shows a real line break as `\n` or `\r`. The check
        # comes first, so its message is the one that names the refusal.
        commands = [real(form) for form in FORMS] + [[CURL, "--version"]]
        for arguments in commands:
            text_index = len(arguments) - 2 if arguments[-1].endswith("/upload") else None
            for index, argument in enumerate(arguments):
                for line_break in ("\n", "\r", "\r\n"):
                    if index == text_index and line_break == "\n":
                        continue
                    for changed in (argument + line_break, line_break + argument,
                                    argument[:1] + line_break + argument[1:]):
                        with self.assertRaisesRegex(PolicyError, "raw line break"):
                            classify(replaced(arguments, index, changed))
        read = real("READ_FILE")
        header = read[len(PREFIX) + 3]
        for added in ('\r\nDropbox-API-Path-Root: {".tag": "root", "root": "1"}',
                      '\nDropbox-API-Select-User: dbmid:x'):
            with self.assertRaisesRegex(PolicyError, "raw line break"):
                classify(replaced(read, len(PREFIX) + 3, header + added))
        # TEXT holds line feeds only: the Agent turns a CRLF pair or a lone CR into a line feed
        # and a tab into spaces (SKILL.md, Saving a text file, step 4).
        save = real("SAVE_FILE")
        self.assertEqual(classify(save), "SAVE_FILE")
        self.assertIn("\n", save[-2])
        for text in ("a\r\nb\n", "a\rb\n", "a\r"):
            with self.assertRaisesRegex(PolicyError, "raw line break"):
                classify(replaced(save, len(save) - 2, text))
        with self.assertRaisesRegex(PolicyError, "hidden characters"):
            classify(replaced(save, len(save) - 2, "a\tb\n"))
        for text in ("a\nb\n", "a  b\n"):
            self.assertEqual(classify(replaced(save, len(save) - 2, text)), "SAVE_FILE")

    def test_argument_limits(self) -> None:
        arguments = real("SAVE_FILE")
        self.assertRaises(PolicyError, classify, arguments + ["x"] * 128)
        self.assertRaises(PolicyError, classify,
                          replaced(arguments, len(PREFIX) + 5, "a" * (MAX_ARGUMENT_BYTES + 1)))
        self.assertRaises(PolicyError, classify, replaced(arguments, 1, None))  # type: ignore[arg-type]


class ProgramAndTokenFileTests(unittest.TestCase):
    def test_curl_path_is_absolute_and_outside_shared_folders(self) -> None:
        arguments = real("DETAILS")
        for curl in ("curl", "./curl", "bin/curl", "/usr/bin/wget", "/usr/bin/curl2",
                     "/usr/bin//curl", "/usr/bin/./curl", "/usr/local/../../tmp/curl",
                     "/tmp/curl", "/TMP/curl", "/private/tmp/curl", "/var/folders/x/curl",
                     "/dev/fd/curl", "/Volumes/USB/curl", "/System/Volumes/Data/usr/bin/curl",
                     "/media/disk/curl", "/run/media/alice/curl", "/run/lock/curl",
                     "/run/shm/curl", "/proc/self/root/tmp/curl", "/proc/1/cwd/curl",
                     "/mnt/usb/curl", "/mnt/c/curl", "/Network/Servers/x/curl", "/net/host/curl",
                     "/Users/Shared/curl", "/users/shared/bin/curl",
                     "/Library/Caches/curl", "/library/appstore/curl", "/.vol/1/2/curl",
                     "/.nofollow/usr/bin/curl", "/usr/bin/curl ", "/usr/b" + chr(0x0456) + "n/curl",
                     "~/bin/curl", "/opt/x y/curl", "/usr/bin/CURL"):
            self.assertRaises(PolicyError, classify, replaced(arguments, 0, curl))

    def test_every_document_names_the_refused_folders(self) -> None:
        # SKILL.md, commands.md, setup.md, README.md and AGENTS.md list the folders that CURL is
        # never under, in the same order, and say that their letters' case does not matter; the
        # policy refuses each of them in any case.
        ending = "`/Library/AppStore`, in any letter case, or a"
        pattern = re.compile(r"under (`/tmp`.*?), in any letter case, or a top-level folder whose "
                             r"name starts with a dot")
        for path in (SKILL_MD, COMMANDS_MD, SETUP_MD, README_MD, AGENTS_MD):
            text = normalized(read_text(path))
            self.assertEqual(text.count(ending + " top-level folder whose name starts with a dot"),
                             1, path.name)
            (listed,) = pattern.findall(text)
            self.assertEqual(tuple(re.findall(r"`([^`]+)`", listed)), CURL_REFUSED_FOLDERS,
                             path.name)
        arguments = real("DETAILS")
        for folder in (*CURL_REFUSED_FOLDERS, "/.vol", "/.nofollow"):
            for spelled in (folder, folder.lower(), folder.upper()):
                self.assertRaises(PolicyError, classify,
                                  replaced(arguments, 0, spelled + "/bin/curl"))

    def test_token_file_is_the_users_own_in_its_place(self) -> None:
        arguments = real("DETAILS")
        for config in ("~/.config/brane-dropbox/read.curl", "read.curl",
                       "/Users/Shared/.config/brane-dropbox/read.curl",
                       "/users/SHARED/.config/brane-dropbox/read.curl",
                       "/Users/alice/../bob/.config/brane-dropbox/read.curl",
                       "/Users/../.config/brane-dropbox/read.curl",
                       "/Users/./.config/brane-dropbox/read.curl",
                       "/Users/alice/x/.config/brane-dropbox/read.curl",
                       "/Users/alice/.config/brane-dropbox/other.curl",
                       "/Users/alice/.config/brane-trello/trello.curl",
                       "/Users/alice/.config/brane-dropbox/read.curl ",
                       "/root/.config/brane-dropbox/read.curl",
                       "/tmp/.config/brane-dropbox/read.curl",
                       "/home/alice/.config/brane-dropbox/read.curl/x",
                       "/Users/al ice/.config/brane-dropbox/read.curl"):
            self.assertRaises(PolicyError, classify, replaced(arguments, CONFIG_INDEX, config))
        # A save never reads the read token file, and a read never the upload one.
        self.assertRaises(PolicyError, classify, replaced(real("SAVE_FILE"), CONFIG_INDEX, READ))
        for form in ("LIST_FOLDER", "LIST_MORE", "SEARCH", "READ_FILE"):
            self.assertRaises(PolicyError, classify, replaced(real(form), CONFIG_INDEX, UPLOAD))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        for form in FORMS:
            placeholder = request(form)
            self.assertEqual(classify(placeholder), form)
            self.assertRaises(PolicyError, classify, replaced(list(placeholder), 0, CURL))
            config = UPLOAD if form in UPLOAD_FORMS else READ
            self.assertRaises(PolicyError, classify,
                              replaced(list(placeholder), CONFIG_INDEX, config))
        self.assertRaises(PolicyError, classify, real("SAVE_FILE", text="TEXT"))
        self.assertRaises(PolicyError, classify, real("LIST_FOLDER", FOLDER="FOLDER"))
        self.assertRaises(PolicyError, classify, real("DETAILS", ITEM="FILE"))
        self.assertRaises(PolicyError, classify, list(request("DETAILS", ITEM="READ_CONFIG")))


class UrlTests(unittest.TestCase):
    def test_the_url_is_exactly_the_forms_own(self) -> None:
        for form in FORMS:
            arguments = real(form)
            url = arguments[-1]
            host = url.split("/")[2]
            for changed in (
                url.replace("https://", "http://"), url + "?arg=x", url + "/", url + "#x",
                url + "?authorization=Bearer%20x", url.replace(host, host + ":443"),
                url.replace(host, "user@" + host), url.replace(host, host + ".example.com"),
                url.replace(host, host.upper()), url.replace("/2/", "/2//"),
                url.replace("/2/", "/3/"), url.replace("https://", "https:/"),
                url.replace("api.", "content.") if "api." in url else url.replace("content.",
                                                                                  "api."),
                "https://api.dropboxapi.com/2/files/delete_v2",
                "https://api.dropboxapi.com/2/files/move_v2",
                "https://api.dropboxapi.com/2/sharing/create_shared_link_with_settings",
                "https://api.dropboxapi.com/2/files/get_temporary_link",
                "https://api.dropboxapi.com/2/users/get_current_account",
                "https://content.dropboxapi.com/2/files/upload_session/start",
                "https://www.dropbox.com/home",
            ):
                self.assertRaises(PolicyError, classify, replaced(arguments, -1, changed))


class TailTests(unittest.TestCase):
    def test_each_tail_has_exactly_its_shape(self) -> None:
        rpc = real("LIST_FOLDER")
        start = len(PREFIX)
        self.assertRaises(PolicyError, classify, rpc[:start] + rpc[start + 2 :])
        self.assertRaises(PolicyError, classify, replaced(rpc, start + 1, "Content-Type: text/plain"))
        self.assertRaises(PolicyError, classify, replaced(rpc, start + 2, "-d"))
        self.assertRaises(PolicyError, classify, replaced(rpc, start + 2, "--data-binary"))
        self.assertRaises(PolicyError, classify, replaced(rpc, start + 2, "--json"))
        self.assertRaises(PolicyError, classify, replaced(rpc, start + 3, "@body.json"))
        read = real("READ_FILE")
        self.assertRaises(PolicyError, classify, replaced(read, start + 1, "GET"))
        self.assertRaises(PolicyError, classify, read[:start] + read[start + 2 :])
        self.assertRaises(PolicyError, classify,
                          replaced(read, start + 3, read[start + 3].replace(ARG_HEADER,
                                                                            "Dropbox-API-Arg:")))
        save = real("SAVE_FILE")
        for index, value in ((start + 3, "Content-Type: text/plain"), (start + 4, "-d"),
                             (start + 4, "--data-binary"), (start + 4, "-T"),
                             (start + 2, "--data-raw")):
            self.assertRaises(PolicyError, classify, replaced(save, index, value))
        self.assertRaises(PolicyError, classify, save[:start + 2] + save[start + 4 :])

    def test_json_arguments_are_exact(self) -> None:
        for form in FORMS:
            index, header = _json_index(form)
            arguments = real(form)
            body = json.loads(arguments[index][len(header):])
            compact = json.dumps(body, separators=(",", ":"))
            reordered = dict(reversed(list(body.items())))
            for changed in (compact, json.dumps(body, indent=1), " " + canonical(body),
                            canonical(body) + " ", canonical([body]), canonical(body)[:-1],
                            canonical({**body, "extra": True})):
                self.assertRaises(PolicyError, classify, replaced(arguments, index,
                                                                  header + changed))
            if len(body) > 1:
                self.assertRaises(PolicyError, classify,
                                  replaced(arguments, index, header + canonical(reordered)))
                (first, value), *_ = body.items()
                duplicated = canonical(body)[:-1] + f", {json.dumps(first)}: {json.dumps(value)}}}"
                self.assertRaises(PolicyError, classify, replaced(arguments, index,
                                                                  header + duplicated))
            missing = dict(list(body.items())[1:])
            self.assertRaises(PolicyError, classify, replaced(arguments, index,
                                                              header + canonical(missing)))
        # A non-ASCII character written as it is, or with upper-case hexadecimal digits.
        folder = real("LIST_FOLDER", FOLDER="/Caf" + E_ACUTE)
        index = len(PREFIX) + 3
        self.assertRaises(PolicyError, classify,
                          replaced(folder, index, '{"path": "/Caf' + E_ACUTE + '", "limit": 25}'))
        self.assertRaises(PolicyError, classify,
                          replaced(folder, index, '{"path": "/Caf\\u00E9", "limit": 25}'))
        self.assertRaises(PolicyError, classify,
                          replaced(folder, index, '{"path": "/Caf\\u00e9", "limit": 25}x'))

    def test_fixed_values_keep_their_value_and_type(self) -> None:
        for form, key, value in (
            ("LIST_FOLDER", "limit", 26), ("LIST_FOLDER", "limit", "25"),
            ("LIST_FOLDER", "limit", 25.0), ("LIST_FOLDER", "limit", None),
            ("LIST_FOLDER", "recursive", True), ("LIST_FOLDER", "include_deleted", True),
            ("SEARCH", "options", {"max_results": 100}), ("SEARCH", "options", {}),
            ("SEARCH", "options", {"max_results": 25, "path": "/Private"}),
            ("SEARCH", "options", {"max_results": 25, "file_status": "deleted"}),
            ("SEARCH", "options", {"max_results": "25"}),
            ("SAVE_FILE", "mode", "overwrite"), ("SAVE_FILE", "mode", "update"),
            ("SAVE_FILE", "mode", {".tag": "add"}), ("SAVE_FILE", "autorename", True),
            ("SAVE_FILE", "autorename", 0), ("SAVE_FILE", "autorename", None),
            ("SAVE_FILE", "strict_conflict", False), ("SAVE_FILE", "strict_conflict", 1),
            ("SAVE_FILE", "mute", True), ("SAVE_FILE", "client_modified", "2026-12-07T10:00:00Z"),
            ("READ_FILE", "rev", "a1c10ce0dd78"), ("DETAILS", "include_media_info", True),
        ):
            self.assertRaises(PolicyError, classify, with_argument(form, key, value))


class ValueTests(unittest.TestCase):
    def test_paths_are_dropbox_paths_never_ids(self) -> None:
        for path in ("id:a4ayc_80_OEAAAAAAAAAYa", "rev:a1c10ce0dd78", "ns:123456/Notes/todo.md",
                     "Notes/todo.md", "/Notes/", "/Notes//todo.md", "/Notes/../todo.md",
                     "/Notes/./todo.md", "/todo.md ", "/todo.md" + NBSP, "/todo.md" + ZWSP,
                     "/to\ndo.md", "/to\x00do.md", "/to\x1bdo.md", "", "/", "//",
                     "/" + chr(0xD800) + ".md", "ITEM", "TEXT", "CURL"):
            for form, name in (("DETAILS", "ITEM"), ("READ_FILE", "FILE")):
                self.assertRaises(PolicyError, classify, real(form, **{name: path}))
        for folder in ("/", "Notes", "/Notes/", "id:a4ayc_80_OEAAAAAAAAAYa", "/a/../b"):
            self.assertRaises(PolicyError, classify, real("LIST_FOLDER", FOLDER=folder))

    def test_only_text_files_are_read(self) -> None:
        for path in ("/Notes/photo.jpg", "/Notes/todo.md.exe", "/Notes/report.pdf",
                     "/Notes/todo", "/Notes/.md", "/Notes/sheet.xlsx", "/Notes/page.paper"):
            if path == "/Notes/.md":
                # A hidden file named `.md` ends in `.md`; it is allowed as a path.
                self.assertEqual(classify(real("READ_FILE", FILE=path)), "READ_FILE")
                continue
            self.assertRaises(PolicyError, classify, real("READ_FILE", FILE=path))
        for path in ("/a.txt", "/a.TXT", "/b.Md", "/c.csv", "/d.json"):
            self.assertEqual(classify(real("READ_FILE", FILE=path)), "READ_FILE")

    def test_new_file_names(self) -> None:
        good = ("/meeting notes.txt", "/Notes/meeting-notes_2.md",
                "/Notes/" + "a" * (MAX_NAME - 4) + ".txt", "/Caf" + E_ACUTE + "/notes.txt")
        for path in good:
            for form in ("CHECK_NAME", "SAVE_FILE"):
                self.assertEqual(classify(real(form, NEW_FILE=path)), form, path)
        bad = ("meeting.txt", "/Notes/caf" + E_ACUTE + ".txt", "/Notes/a  b.txt",
               "/Notes/ a.txt", "/Notes/a .txt", "/Notes/a.csv", "/Notes/a.json",
               "/Notes/a.TXT", "/Notes/a.b.txt", "/Notes/.txt", "/Notes/a.txt ",
               "/Notes/" + "a" * (MAX_NAME - 3) + ".txt", "/Notes/a\tb.txt", "/Notes/",
               "/Notes//a.txt", "/../a.txt", "/Notes/a" + ZWSP + ".txt", "/Notes/a.md/",
               "/Notes/a" + chr(0x0430) + ".txt", "NEW_FILE", "TEXT")
        for path in bad:
            for form in ("CHECK_NAME", "SAVE_FILE"):
                self.assertRaises(PolicyError, classify, real(form, NEW_FILE=path))

    def test_cursor_and_words(self) -> None:
        for cursor in ("", "AAG x", 'AAG"x', "AAG\\x", "AAG" + E_ACUTE, "AAG\n", "CURSOR"):
            self.assertRaises(PolicyError, classify, real("LIST_MORE", CURSOR=cursor))
        for words in ("", " budget", "budget ", "budget  review", "a" * (MAX_WORDS + 1),
                      "budget\treview", "budget\nreview", "budget" + ZWSP + "review",
                      "budget" + NBSP + "review", "budget" + RLO + "review", "WORDS"):
            self.assertRaises(PolicyError, classify, real("SEARCH", WORDS=words))
        for words in ("a" * MAX_WORDS, 'the "Q4" plan', "caf" + E_ACUTE + " menu", "x"):
            self.assertEqual(classify(real("SEARCH", WORDS=words)), "SEARCH")


class TextTests(unittest.TestCase):
    def test_text_rules(self) -> None:
        for text in ("x", NOTE, "a" * MAX_TEXT_BYTES, E_ACUTE * (MAX_TEXT_BYTES // 2),
                     'He said "yes" and "no".', "Two  spaces and\n\none blank line.",
                     "Heart " + chr(0x2764) + chr(0xFE0F), '""', '"\n"'):
            check_text(text)
            self.assertEqual(classify(real("SAVE_FILE", text=text)), "SAVE_FILE")
        for text in ("", " ", "\n", "a" * (MAX_TEXT_BYTES + 1),
                     E_ACUTE * (MAX_TEXT_BYTES // 2) + "a", "a\r\nb", "a   b", "a\n\n\nb",
                     'x" "-H', "x' 'y", chr(0x201D) + " " + chr(0x201C),
                     chr(0xFF02) + NBSP + chr(0xFF02), '"' + ZWSP + " " + '"',
                     "a" + ZWSP + "b", "a" + RLO + "b", "a" + chr(0xFEFF), "a\tb", "a\x00b",
                     "x" + chr(0xFE0F), "a" + chr(0x3164) + "b", "a" + chr(0x2028) + "b"):
            self.assertRaises(PolicyError, check_text, text, False)
            self.assertRaises(PolicyError, classify, real("SAVE_FILE", text=text))

    def test_quote_pairs(self) -> None:
        self.assertEqual(quote_pair('x" "-H'), '" "')
        self.assertEqual(quote_pair("a " + chr(0x2033) + "  " + chr(0x2032)),
                         chr(0x2033) + "  " + chr(0x2032))
        self.assertIsNone(quote_pair('"word" and "word"'))
        self.assertIsNone(quote_pair('"\n"'))
        self.assertIsNone(quote_pair('""'))

    def test_hidden_characters(self) -> None:
        self.assertEqual(hidden_characters("plain text, " + E_ACUTE), [])
        self.assertEqual(hidden_characters("a" + ZWSP + "b" + NBSP), [ZWSP, NBSP])
        self.assertEqual(hidden_characters(chr(0x2764) + chr(0xFE0F)), [])
        self.assertEqual(hidden_characters("a" + chr(0xFE0F)), [chr(0xFE0F)])

    def test_largest_arguments_fit_cores_limit(self) -> None:
        # Search words of 100 characters beyond U+FFFF, each written as two escapes of six
        # bytes, and a text of 4,000 bytes stay below 8,192 bytes.
        words = real("SEARCH", WORDS=chr(0x1F4C4) * MAX_WORDS)
        self.assertEqual(classify(words), "SEARCH")
        self.assertLess(len(words[-2].encode()), MAX_ARGUMENT_BYTES)
        save = real("SAVE_FILE", text="a" * MAX_TEXT_BYTES)
        self.assertLess(max(len(argument.encode()) for argument in save), MAX_ARGUMENT_BYTES)


if __name__ == "__main__":
    unittest.main()
