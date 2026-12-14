"""glab's path never lies in a folder that other accounts or removable disks can fill: the command
policy refuses such a path in any letter case, and the documents say so in the curl skills'
words, as skill.github does."""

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

REQUEST, LABEL = ("GLAB", *TAILS["view project"]), "view project"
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
    f"GLAB is never under {FOLDERS}{REASON}: if the user gives such a path, tell them that this"
    " skill cannot use it and stop."
)
ROW_SENTENCE = f"Never under {FOLDERS}{REASON}."
SETUP_SENTENCE = f"The skill refuses a glab under {FOLDERS}{REASON}."
ACCEPTED = (
    "/opt/homebrew/bin/glab",
    "/usr/bin/glab",
    "/usr/local/bin/glab",
    "/home/linuxbrew/.linuxbrew/bin/glab",
    "/Users/alice/.local/bin/glab",
    "/nix/var/nix/profiles/default/bin/glab",
    "/run/current-system/sw/bin/glab",
    # Folders whose names only start like a refused one are other folders.
    "/devtools/bin/glab",
    "/Users/SharedTools/bin/glab",
    "/mediatools/bin/glab",
    "/Library/Cachesx/glab",
    "/tmpfiles/glab",
    "/variable/glab",
)
REFUSED = (
    "/Users/Shared/glab",
    "/users/shared/bin/glab",
    "/tmp/glab",
    "/TMP/glab",
    "/private/tmp/glab",
    "/var/tmp/glab",
    "/dev/shm/glab",
    "/Volumes/Installer/glab",
    "/System/Volumes/Data/private/tmp/glab",
    "/System/Volumes/Data/Users/Shared/glab",
    "/media/alice/usb/glab",
    "/run/media/alice/usb/glab",
    "/Library/Caches/glab",
    "/library/appstore/glab",
    "/.vol/16777229/116681245/glab",
    "/.nofollow/private/tmp/glab",
    "/.resolve/1/2/glab",
    "/run/lock/glab",
    "/run/shm/glab",
)
# A "." or ".." part can lead anywhere, and the rest are not glab's absolute path.
NOT_GLAB = (
    "/usr/local/../tmp/glab",
    "/tmp/../opt/homebrew/bin/glab",
    "/opt/homebrew/bin/./glab",
    "/opt/homebrew//bin/glab",
    "/opt/homebrew/bin/glab/",
    "glab",
    "~/bin/glab",
    "bin/glab",
    "/opt/homebrew/bin/glab2",
    "/opt/homebrew/bin/glabx",
    "/opt/homebrew/bin/gh",
    "/usr/bin/env",
    "/bin/sh",
)


def glab_path_item() -> str:
    """Return SKILL.md's glab path item, up to the next item."""
    text = read_text(SKILL_MD)
    start = text.index("4. **glab path.**")
    return normalized(text[start : text.index("\n5. ", start)])


def agents_bullet(version: str) -> str:
    return (
        "Ported from skill.github's owner decision of 2026-10-16, keeping the version at"
        f" {version}: GLAB is never under {FOLDERS}, in any letter case, and the tests also"
        " refuse a path with a `.` or `..` part."
    )


class GlabPathTests(unittest.TestCase):
    def test_glab_elsewhere_is_accepted(self) -> None:
        for program in ACCEPTED:
            self.assertEqual(classify((program, *REQUEST[1:])), LABEL, program)

    def test_glab_in_a_folder_that_others_can_fill_is_refused(self) -> None:
        for program in REFUSED:
            with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                classify((program, *REQUEST[1:]))

    def test_other_first_arguments_never_stand_for_glab(self) -> None:
        for program in NOT_GLAB:
            with self.assertRaises(AssertionError, msg=program):
                classify((program, *REQUEST[1:]))

    def test_every_documented_folder_is_refused_in_any_letter_case(self) -> None:
        folders = re.findall(r"`(/[^`]*)`", FOLDERS + REASON)
        self.assertEqual(len(folders), 14)
        for folder in folders:
            for spelling in (folder, folder.lower(), folder.upper()):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify((spelling + "/bin/glab", *REQUEST[1:]))

    def test_documents_state_the_refusal_once(self) -> None:
        self.assertIn(SKILL_SENTENCE, glab_path_item())
        self.assertEqual(normalized(read_text(SKILL_MD)).count(SKILL_SENTENCE), 1)
        (row,) = (
            line for line in read_text(COMMANDS_MD).splitlines() if line.startswith("| `GLAB` |")
        )
        self.assertTrue(row.endswith(f" {ROW_SENTENCE} |"), row)
        for path in (SETUP_MD, README_MD):
            self.assertEqual(normalized(read_text(path)).count(SETUP_SENTENCE), 1, path.name)
        # The version that dated record kept then; it never follows a later bump.
        version = "0.1.0"
        self.assertIn(agents_bullet(version), normalized(read_text(AGENTS_MD)))


if __name__ == "__main__":
    unittest.main()
