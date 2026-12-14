"""gog's path never lies in a folder that other accounts or removable disks can fill: the command
policy refuses such a path in any letter case, and the documents say so in the curl skills'
words."""

from __future__ import annotations

import re
import unittest

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    READ_PREFIX,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    classify,
    normalized,
    read_text,
)

# This skill's request for the checks; everything else here is worded the same in every gog
# skill (Gmail, Google Contacts, Google Calendar and Google Drive).
REQUEST, LABEL = READ_PREFIX + TAILS["list shared drives"], "drive.drives"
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
    f"GOG is never under {FOLDERS}{REASON}: if the user gives such a path, tell them that this"
    " skill cannot use it and stop."
)
ROW_SENTENCE = f"Never under {FOLDERS}{REASON}."
SETUP_SENTENCE = f"The skill refuses a gog under {FOLDERS}{REASON}."
ACCEPTED = (
    "/opt/homebrew/bin/gog",
    "/usr/local/bin/gog",
    "/home/linuxbrew/.linuxbrew/bin/gog",
    "/Users/alice/go/bin/gog",
    "/home/alice/.local/bin/gog",
    "/snap/bin/gog",
    "/nix/var/nix/profiles/default/bin/gog",
    "/run/current-system/sw/bin/gog",
    # Folders whose names only start like a refused one are other folders.
    "/devtools/bin/gog",
    "/Users/SharedTools/bin/gog",
    "/mediatools/bin/gog",
    "/Library/Cachesx/gog",
    "/tmpfiles/gog",
    "/variable/gog",
)
REFUSED = (
    "/Users/Shared/gog",
    "/users/shared/bin/gog",
    "/tmp/gog",
    "/TMP/gog",
    "/private/tmp/gog",
    "/var/tmp/gog",
    "/dev/shm/gog",
    "/Volumes/Installer/gog",
    "/System/Volumes/Data/private/tmp/gog",
    "/System/Volumes/Data/Users/Shared/gog",
    "/media/alice/usb/gog",
    "/run/media/alice/usb/gog",
    "/Library/Caches/gog",
    "/library/appstore/gog",
    "/.vol/16777229/116681245/gog",
    "/.nofollow/private/tmp/gog",
    "/.resolve/1/2/gog",
    "/run/lock/gog",
    "/run/shm/gog",
)
# A "." or ".." part can lead anywhere, and the rest are not gog's absolute path.
NOT_GOG = (
    "/usr/local/../tmp/gog",
    "/tmp/../opt/homebrew/bin/gog",
    "/opt/homebrew/bin/./gog",
    "/opt/homebrew//bin/gog",
    "/opt/homebrew/bin/gog/",
    "gog",
    "~/bin/gog",
    "bin/gog",
    "/opt/homebrew/bin/gog2",
    "/opt/homebrew/bin/gogcli",
    "/usr/bin/env",
    "/bin/sh",
)


def gog_path_item() -> str:
    """Return SKILL.md's gog path item, up to the next item."""
    text = read_text(SKILL_MD)
    start = text.index("4. **gog path.**")
    return normalized(text[start : text.index("\n5. ", start)])


def agents_bullet(version: str) -> str:
    return (
        "2026-10-16: the owner had the curl skills' refusal of folders that other accounts or"
        f" removable disks can fill ported to GOG, in R&D, keeping the version at {version}"
        f" although the runtime artifacts changed (see Versioning): GOG is never under {FOLDERS},"
        " in any letter case, and the tests also refuse a path with a `.` or `..` part. These"
        " sentences are worded the same in every gog skill."
    )


class GogPathTests(unittest.TestCase):
    def test_gog_elsewhere_is_accepted(self) -> None:
        for program in ACCEPTED:
            self.assertEqual(classify((program, "--version")), "version", program)
            self.assertEqual(classify((program, *REQUEST[1:])), LABEL, program)

    def test_gog_in_a_folder_that_others_can_fill_is_refused(self) -> None:
        for program in REFUSED:
            for arguments in ((program, "--version"), (program, *REQUEST[1:])):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify(arguments)

    def test_other_first_arguments_never_stand_for_gog(self) -> None:
        for program in NOT_GOG:
            for arguments in ((program, "--version"), (program, *REQUEST[1:])):
                with self.assertRaises(AssertionError, msg=arguments):
                    classify(arguments)

    def test_every_documented_folder_is_refused_in_any_letter_case(self) -> None:
        folders = re.findall(r"`(/[^`]*)`", FOLDERS + REASON)
        self.assertEqual(len(folders), 14)
        for folder in folders:
            for spelling in (folder, folder.lower(), folder.upper()):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify((spelling + "/bin/gog", "--version"))

    def test_documents_state_the_refusal_once(self) -> None:
        self.assertIn(SKILL_SENTENCE, gog_path_item())
        self.assertEqual(normalized(read_text(SKILL_MD)).count(SKILL_SENTENCE), 1)
        (row,) = (
            line for line in read_text(COMMANDS_MD).splitlines() if line.startswith("| `GOG` |")
        )
        self.assertTrue(row.endswith(f" {ROW_SENTENCE} |"), row)
        for path in (SETUP_MD, README_MD):
            self.assertEqual(normalized(read_text(path)).count(SETUP_SENTENCE), 1, path.name)
        # The version that dated record kept then; it never follows a later bump.
        version = "0.1.1"
        self.assertIn(agents_bullet(version), normalized(read_text(AGENTS_MD)))


if __name__ == "__main__":
    unittest.main()
