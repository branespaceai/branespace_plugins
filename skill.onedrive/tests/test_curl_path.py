"""curl's path never lies in a folder that other accounts or removable disks can fill, and the
token files have exactly the documented paths: the request policy refuses anything else, and the
documents say so in the curl skills' words."""

from __future__ import annotations

import re
import unittest

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    GRAPH,
    READ_PREFIX,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    UPLOAD_PREFIX,
    classify,
    normalized,
    prefix_for,
    read_text,
)

READ_FILE = "/Users/alice/.config/brane-onedrive/read.curl"
UPLOAD_FILE = "/Users/alice/.config/brane-onedrive/upload.curl"
_FOLDER = "01BYE5RZ6QN3ZWBTUFOFD3GSPGOHDJD36K"
# The upload form with real values in place of FOLDER_ID, NAME and TEXT.
REAL_UPLOAD = TAILS["upload text file"][:7] + (
    "Hello\n",
    GRAPH + f"me/drive/items/{_FOLDER}:/notes.txt:/content",
)
REAL_TAILS = {"my drive": TAILS["my drive"], "upload text file": REAL_UPLOAD}


def _with_config(path: str, prefix: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(path if word in ("READ_CONFIG", "UPLOAD_CONFIG") else word for word in prefix)


def _real(
    path: str, prefix: tuple[str, ...], tail: tuple[str, ...], program: str = "/usr/bin/curl"
) -> tuple[str, ...]:
    """A command as the Agent sends it, with curl's path and a token file's path."""
    return (program, *_with_config(path, prefix)[1:], *tail)


REQUEST, LABEL = _with_config(READ_FILE, READ_PREFIX) + TAILS["my drive"], "my drive"
FOLDERS = (
    "`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`,"
    " `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a"
    " top-level folder whose name starts with a dot"
)
REASON = (
    ", such as `/.vol`, which other accounts or removable disks can fill or which lead into such"
    " folders"
)
SKILL_SENTENCE = f"CURL is never under {FOLDERS}{REASON}."
ROW_SENTENCE = f"Never under {FOLDERS}{REASON}."
SETUP_SENTENCE = f"The skill refuses a curl under {FOLDERS}{REASON}."
ACCEPTED = (
    "/usr/bin/curl",
    "/opt/homebrew/opt/curl/bin/curl",
    "/usr/local/opt/curl/bin/curl",
    "/home/linuxbrew/.linuxbrew/opt/curl/bin/curl",
    "/nix/var/nix/profiles/default/bin/curl",
    "/run/current-system/sw/bin/curl",
    # Folders whose names only start like a refused one are other folders.
    "/devtools/bin/curl",
    "/Users/SharedTools/bin/curl",
    "/mediatools/bin/curl",
    "/Library/Cachesx/curl",
    "/tmpfiles/curl",
    "/variable/curl",
)
REFUSED = (
    "/Users/Shared/curl",
    "/users/shared/bin/curl",
    "/tmp/curl",
    "/TMP/curl",
    "/private/tmp/curl",
    "/var/tmp/curl",
    "/dev/shm/curl",
    "/Volumes/Installer/curl",
    "/System/Volumes/Data/private/tmp/curl",
    "/System/Volumes/Data/Users/Shared/curl",
    "/media/alice/usb/curl",
    "/run/media/alice/usb/curl",
    "/Library/Caches/curl",
    "/library/appstore/curl",
    "/.vol/16777229/116681245/curl",
    "/.nofollow/private/tmp/curl",
    "/.resolve/1/2/curl",
    "/run/lock/curl",
    "/run/shm/curl",
)
# A "." or ".." part can lead anywhere, and the rest are not curl's absolute path.
NOT_CURL = (
    "/usr/local/../tmp/curl",
    "/tmp/../usr/bin/curl",
    "/usr/bin/./curl",
    "/usr//bin/curl",
    "/usr/bin/curl/",
    "curl",
    "~/bin/curl",
    "bin/curl",
    "/usr/bin/curl2",
    "/usr/bin/wget",
    "/usr/bin/env",
    "/bin/sh",
)
CONFIGS_ACCEPTED = (
    ("/Users/alice/.config/brane-onedrive/read.curl", READ_PREFIX, "my drive"),
    ("/home/bob.smith/.config/brane-onedrive/read.curl", READ_PREFIX, "my drive"),
    ("/Users/alice/.config/brane-onedrive/upload.curl", UPLOAD_PREFIX, "upload text file"),
)
CONFIGS_REFUSED = (
    "~/.config/brane-onedrive/read.curl",
    ".config/brane-onedrive/read.curl",
    "/Users/Shared/.config/brane-onedrive/read.curl",
    # macOS file systems usually ignore letter case, so these are /Users/Shared too.
    "/Users/shared/.config/brane-onedrive/read.curl",
    "/Users/SHARED/.config/brane-onedrive/read.curl",
    "/Users/sHaReD/.config/brane-onedrive/read.curl",
    "/Users/../tmp/.config/brane-onedrive/read.curl",
    "/Users/alice/.config/brane-onedrive/../../.ssh/id_rsa",
    "/Users/alice/.config/brane-onedrive/notion.curl",
    "/Users/alice/.config/brane-notion/read.curl",
    "/private/tmp/.config/brane-onedrive/read.curl",
    "/Users/alice/Library/brane-onedrive/read.curl",
    "/etc/passwd",
)


def paths_item() -> str:
    """Return SKILL.md's Paths item, up to the next item."""
    text = read_text(SKILL_MD)
    start = text.index("3. **Paths.**")
    return normalized(text[start : text.index("\n4. ", start)])


def agents_bullet() -> str:
    return (
        "2026-10-16 tool path (the curl skills, as ported to outlook and google_drive): CURL is"
        f" never under {FOLDERS}, in any letter case, and the tests also refuse a path with a `.`"
        " or `..` part."
    )


class CurlPathTests(unittest.TestCase):
    def test_curl_elsewhere_is_accepted(self) -> None:
        for program in ACCEPTED:
            self.assertEqual(classify((program, "--version")), "version", program)
            self.assertEqual(classify((program, *REQUEST[1:])), LABEL, program)

    def test_curl_in_a_folder_that_others_can_fill_is_refused(self) -> None:
        for program in REFUSED:
            for arguments in ((program, "--version"), (program, *REQUEST[1:])):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify(arguments)

    def test_other_first_arguments_never_stand_for_curl(self) -> None:
        for program in NOT_CURL:
            for arguments in ((program, "--version"), (program, *REQUEST[1:])):
                with self.assertRaises(AssertionError, msg=arguments):
                    classify(arguments)

    def test_every_documented_folder_is_refused_in_any_letter_case(self) -> None:
        folders = re.findall(r"`(/[^`]*)`", FOLDERS + REASON)
        self.assertEqual(len(folders), 14)
        for folder in folders:
            for spelling in (folder, folder.lower(), folder.upper()):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify((spelling + "/bin/curl", "--version"))

    def test_documents_state_the_refusal_once(self) -> None:
        self.assertIn(SKILL_SENTENCE, paths_item())
        self.assertEqual(normalized(read_text(SKILL_MD)).count(SKILL_SENTENCE), 1)
        (row,) = (
            line for line in read_text(COMMANDS_MD).splitlines() if line.startswith("| `CURL` |")
        )
        self.assertTrue(row.endswith(f" {ROW_SENTENCE} |"), row)
        for path in (SETUP_MD, README_MD):
            self.assertEqual(normalized(read_text(path)).count(SETUP_SENTENCE), 1, path.name)
        self.assertIn(agents_bullet(), normalized(read_text(AGENTS_MD)))


class TokenFilePathTests(unittest.TestCase):
    def test_documented_token_file_paths_are_accepted(self) -> None:
        for path, prefix, label in CONFIGS_ACCEPTED:
            self.assertEqual(classify(_real(path, prefix, REAL_TAILS[label])), label, path)

    def test_other_token_file_paths_are_refused(self) -> None:
        for path in CONFIGS_REFUSED:
            with self.assertRaises(AssertionError, msg=path):
                classify(_real(path, READ_PREFIX, TAILS["my drive"]))

    def test_the_read_and_upload_files_are_not_interchangeable(self) -> None:
        with self.assertRaisesRegex(AssertionError, "must start with"):
            classify(_real(UPLOAD_FILE, READ_PREFIX, TAILS["my drive"]))
        with self.assertRaisesRegex(AssertionError, "must start with"):
            classify(_real(READ_FILE, UPLOAD_PREFIX, REAL_UPLOAD))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        # On a disk that ignores case, /usr/bin/env would run the system's curl for CURL, and a
        # real curl reads a file named READ_CONFIG in the working folder as its options.
        for arguments in (
            ("/usr/bin/curl", *READ_PREFIX[1:], *TAILS["my drive"]),
            ("/usr/bin/curl", *UPLOAD_PREFIX[1:], *REAL_UPLOAD),
            _with_config(READ_FILE, READ_PREFIX) + TAILS["my drive"],
            _with_config(UPLOAD_FILE, UPLOAD_PREFIX) + REAL_UPLOAD,
        ):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # A real command carries no placeholder in its URL or its body.
        partly = (GRAPH + "drives/0123456789abcdef/items/ITEM_ID/content",)
        upload_text = REAL_UPLOAD[:7] + ("TEXT", REAL_UPLOAD[8])
        for label, tail in (
            *((label, tail) for label, tail in TAILS.items() if label != "my drive"),
            ("read text file", partly),
            ("upload text file", upload_text),
        ):
            prefix = prefix_for(label)
            path = UPLOAD_FILE if prefix == UPLOAD_PREFIX else READ_FILE
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=(label, tail)):
                classify(_real(path, prefix, tail))
        # The documents' shape and a fully real command are both accepted.
        self.assertEqual(classify(UPLOAD_PREFIX + REAL_UPLOAD), "upload text file")
        self.assertEqual(
            classify(_real(UPLOAD_FILE, UPLOAD_PREFIX, REAL_UPLOAD)), "upload text file"
        )

    def test_paths_item_states_the_token_file_form(self) -> None:
        item = paths_item()
        for phrase in (
            "`/.config/brane-onedrive/read.curl`",
            "`/Users/alice/.config/brane-onedrive/read.curl`",
            "ending in `upload.curl` instead",
            "never `/Users/Shared`, in any letter case, which every account can write to.",
            "Ask for UPLOAD_CONFIG only before a save.",
        ):
            self.assertIn(phrase, item)
        (row,) = (
            line
            for line in read_text(COMMANDS_MD).splitlines()
            if line.startswith("| `READ_CONFIG` and `UPLOAD_CONFIG` |")
        )
        self.assertIn("never under `/Users/Shared`, in any letter case.", row)


if __name__ == "__main__":
    unittest.main()
