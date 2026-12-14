"""gh's path never lies in a folder that other accounts or removable disks can fill: the command
policy refuses such a path in any letter case, and the documents say so in the curl skills'
words."""

from __future__ import annotations

import re
import unittest

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    classify,
    normalized,
    read_text,
)

REQUEST, LABEL = ("GH", *TAILS["view repository"]), "view repository"
FOLDERS = (
    "`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`,"
    " `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a"
    " top-level folder whose name starts with a dot"
)
REASON = (
    ", such as `/.vol`, which other accounts or removable disks can fill or which lead into such"
    " folders"
)
SKILL_SENTENCE = (
    f"GH is never under {FOLDERS}{REASON}: if the user gives such a path, tell them that this"
    " skill cannot use it and stop."
)
ROW_SENTENCE = f"Never under {FOLDERS}{REASON}."
SETUP_SENTENCE = f"The skill refuses a gh under {FOLDERS}{REASON}."
ACCEPTED = (
    "/opt/homebrew/bin/gh",
    "/usr/bin/gh",
    "/usr/local/bin/gh",
    "/home/linuxbrew/.linuxbrew/bin/gh",
    "/Users/alice/.local/bin/gh",
    "/snap/bin/gh",
    "/nix/var/nix/profiles/default/bin/gh",
    "/run/current-system/sw/bin/gh",
    # Folders whose names only start like a refused one are other folders.
    "/devtools/bin/gh",
    "/Users/SharedTools/bin/gh",
    "/mediatools/bin/gh",
    "/Library/Cachesx/gh",
    "/tmpfiles/gh",
    "/variable/gh",
)
REFUSED = (
    "/Users/Shared/gh",
    "/users/shared/bin/gh",
    "/tmp/gh",
    "/TMP/gh",
    "/private/tmp/gh",
    "/var/tmp/gh",
    "/dev/shm/gh",
    "/Volumes/Installer/gh",
    "/System/Volumes/Data/private/tmp/gh",
    "/System/Volumes/Data/Users/Shared/gh",
    "/media/alice/usb/gh",
    "/run/media/alice/usb/gh",
    "/Library/Caches/gh",
    "/library/appstore/gh",
    "/.vol/16777229/116681245/gh",
    "/.nofollow/private/tmp/gh",
    "/.resolve/1/2/gh",
    "/run/lock/gh",
    "/run/shm/gh",
)
# A "." or ".." part can lead anywhere, and the rest are not gh's absolute path.
NOT_GH = (
    "/usr/local/../tmp/gh",
    "/tmp/../opt/homebrew/bin/gh",
    "/opt/homebrew/bin/./gh",
    "/opt/homebrew//bin/gh",
    "/opt/homebrew/bin/gh/",
    "gh",
    "~/bin/gh",
    "bin/gh",
    "/opt/homebrew/bin/gh2",
    "/opt/homebrew/bin/ghx",
    "/usr/bin/env",
    "/bin/sh",
)


def gh_path_item() -> str:
    """Return SKILL.md's gh path item, up to the next item."""
    text = read_text(SKILL_MD)
    start = text.index("4. **gh path.**")
    return normalized(text[start : text.index("\n5. ", start)])


def agents_bullet(version: str) -> str:
    return (
        "2026-10-16: the owner had the curl skills' refusal of folders that other accounts or"
        f" removable disks can fill ported to GH, in R&D, keeping the version at {version}: GH is"
        f" never under {FOLDERS}, in any letter case, and the tests also refuse a path with a `.`"
        " or `..` part."
    )


class GhPathTests(unittest.TestCase):
    def test_gh_elsewhere_is_accepted(self) -> None:
        for program in ACCEPTED:
            self.assertEqual(classify((program, *REQUEST[1:])), LABEL, program)

    def test_gh_in_a_folder_that_others_can_fill_is_refused(self) -> None:
        for program in REFUSED:
            with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                classify((program, *REQUEST[1:]))

    def test_other_first_arguments_never_stand_for_gh(self) -> None:
        for program in NOT_GH:
            with self.assertRaises(AssertionError, msg=program):
                classify((program, *REQUEST[1:]))

    def test_every_documented_folder_is_refused_in_any_letter_case(self) -> None:
        folders = re.findall(r"`(/[^`]*)`", FOLDERS + REASON)
        self.assertEqual(len(folders), 14)
        for folder in folders:
            for spelling in (folder, folder.lower(), folder.upper()):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify((spelling + "/bin/gh", *REQUEST[1:]))

    def test_documents_state_the_refusal_once(self) -> None:
        self.assertIn(SKILL_SENTENCE, gh_path_item())
        self.assertEqual(normalized(read_text(SKILL_MD)).count(SKILL_SENTENCE), 1)
        (row,) = (
            line for line in read_text(COMMANDS_MD).splitlines() if line.startswith("| `GH` |")
        )
        self.assertTrue(row.endswith(f" {ROW_SENTENCE} |"), row)
        for path in (SETUP_MD, README_MD):
            self.assertEqual(normalized(read_text(path)).count(SETUP_SENTENCE), 1, path.name)
        # The version that dated record kept then; it never follows a later bump.
        version = "0.1.0"
        self.assertIn(agents_bullet(version), normalized(read_text(AGENTS_MD)))


if __name__ == "__main__":
    unittest.main()
