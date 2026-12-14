"""Himalaya's path never lies in a folder that other accounts or removable disks can fill: the
command policy refuses such a path in any letter case, and the documents say so in the curl
skills' words."""

from __future__ import annotations

import re
import unittest

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    JSON_PREFIX,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    classify,
    normalized,
    read_text,
)

REQUEST, LABEL = JSON_PREFIX + TAILS["list folders"], "list folders"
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
    f"HIMALAYA is never under {FOLDERS}{REASON}: if the user gives such a path, tell them that"
    " this skill cannot use it and stop."
)
ROW_SENTENCE = f"Never under {FOLDERS}{REASON}."
SETUP_SENTENCE = f"The skill refuses a Himalaya under {FOLDERS}{REASON}."
# Advice only (owner, 2026-10-22): Himalaya's own config names Ortie, and the skill never sees
# that path, so no rule refuses it.
ORTIE_SETUP = (
    "Himalaya runs Ortie with the user's Microsoft tokens, so the user never keeps Ortie under"
    f" {FOLDERS}{REASON}."
)
ORTIE_README = (
    f"Himalaya runs Ortie with your Microsoft tokens, so never keep Ortie under {FOLDERS}{REASON}."
)
ACCEPTED = (
    "/opt/homebrew/bin/himalaya",
    "/usr/local/bin/himalaya",
    "/usr/bin/himalaya",
    "/home/linuxbrew/.linuxbrew/bin/himalaya",
    "/Users/alice/.cargo/bin/himalaya",
    "/home/alice/.local/bin/himalaya",
    "/nix/var/nix/profiles/default/bin/himalaya",
    "/run/current-system/sw/bin/himalaya",
    # Folders whose names only start like a refused one are other folders.
    "/devtools/bin/himalaya",
    "/Users/SharedTools/bin/himalaya",
    "/mediatools/bin/himalaya",
    "/Library/Cachesx/himalaya",
    "/tmpfiles/himalaya",
    "/variable/himalaya",
)
REFUSED = (
    "/Users/Shared/himalaya",
    "/users/shared/bin/himalaya",
    "/tmp/himalaya",
    "/TMP/himalaya",
    "/private/tmp/himalaya",
    "/var/tmp/himalaya",
    "/dev/shm/himalaya",
    "/Volumes/Installer/himalaya",
    "/System/Volumes/Data/private/tmp/himalaya",
    "/System/Volumes/Data/Users/Shared/himalaya",
    "/media/alice/usb/himalaya",
    "/run/media/alice/usb/himalaya",
    "/Library/Caches/himalaya",
    "/library/appstore/himalaya",
    "/.vol/16777229/116681245/himalaya",
    "/.nofollow/private/tmp/himalaya",
    "/.resolve/1/2/himalaya",
    "/run/lock/himalaya",
    "/run/shm/himalaya",
)
# A "." or ".." part can lead anywhere, and the rest are not Himalaya's absolute path.
NOT_HIMALAYA = (
    "/usr/local/../tmp/himalaya",
    "/tmp/../opt/homebrew/bin/himalaya",
    "/opt/homebrew/bin/./himalaya",
    "/opt/homebrew//bin/himalaya",
    "/opt/homebrew/bin/himalaya/",
    "himalaya",
    "~/bin/himalaya",
    "bin/himalaya",
    "/opt/homebrew/bin/himalaya2",
    "/opt/homebrew/bin/ortie",
    "/usr/bin/env",
    "/bin/sh",
)


def himalaya_path_item() -> str:
    """Return SKILL.md's Himalaya path item, up to the next item."""
    text = read_text(SKILL_MD)
    start = text.index("5. **Himalaya's path.**")
    return normalized(text[start : text.index("\n6. ", start)])


def agents_bullet(version: str) -> str:
    return (
        "2026-10-16: the owner had the curl skills' refusal of folders that other accounts or"
        f" removable disks can fill ported to HIMALAYA, in R&D, keeping the version at {version}:"
        f" HIMALAYA is never under {FOLDERS}, in any letter case, and the tests also refuse a path"
        " with a `.` or `..` part."
    )


class HimalayaPathTests(unittest.TestCase):
    def test_himalaya_elsewhere_is_accepted(self) -> None:
        for program in ACCEPTED:
            self.assertEqual(classify((program, "--version")), "version", program)
            self.assertEqual(classify((program, *REQUEST[1:])), LABEL, program)

    def test_himalaya_in_a_folder_that_others_can_fill_is_refused(self) -> None:
        for program in REFUSED:
            for arguments in ((program, "--version"), (program, *REQUEST[1:])):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify(arguments)

    def test_other_first_arguments_never_stand_for_himalaya(self) -> None:
        for program in NOT_HIMALAYA:
            for arguments in ((program, "--version"), (program, *REQUEST[1:])):
                with self.assertRaises(AssertionError, msg=arguments):
                    classify(arguments)

    def test_every_documented_folder_is_refused_in_any_letter_case(self) -> None:
        folders = re.findall(r"`(/[^`]*)`", FOLDERS + REASON)
        self.assertEqual(len(folders), 14)
        for folder in folders:
            for spelling in (folder, folder.lower(), folder.upper()):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify((spelling + "/bin/himalaya", "--version"))

    def test_documents_state_the_refusal_once(self) -> None:
        self.assertIn(SKILL_SENTENCE, himalaya_path_item())
        self.assertEqual(normalized(read_text(SKILL_MD)).count(SKILL_SENTENCE), 1)
        (row,) = (
            line
            for line in read_text(COMMANDS_MD).splitlines()
            if line.startswith("| `HIMALAYA` |")
        )
        self.assertTrue(row.endswith(f" {ROW_SENTENCE} |"), row)
        for path in (SETUP_MD, README_MD):
            self.assertEqual(normalized(read_text(path)).count(SETUP_SENTENCE), 1, path.name)
        # The version that dated record kept then; it never follows a later bump.
        version = "0.1.0"
        self.assertIn(agents_bullet(version), normalized(read_text(AGENTS_MD)))

    def test_setup_and_readme_give_the_same_ortie_advice_in_the_same_step(self) -> None:
        for path, sentence, heading in (
            (SETUP_MD, ORTIE_SETUP, "## 6. Configure Himalaya"),
            (README_MD, ORTIE_README, "### 6. Configure Himalaya"),
        ):
            text = read_text(path)
            self.assertEqual(normalized(text).count(sentence), 1, path.name)
            step = text[text.index(heading) :]
            step = step[: step.index("\n" + heading.split(" ")[0] + " ", len(heading))]
            self.assertIn(sentence, normalized(step), path.name)
        self.assertIn(
            "2026-10-22: the owner had setup.md and README.md also advise keeping Ortie, which"
            " Himalaya runs with the user's Microsoft tokens, out of the same folders; this is"
            " advice only, since the skill never sees Ortie's path.",
            normalized(read_text(AGENTS_MD)),
        )


if __name__ == "__main__":
    unittest.main()
