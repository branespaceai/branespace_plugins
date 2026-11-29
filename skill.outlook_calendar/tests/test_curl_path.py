"""curl's path never lies in a folder that other accounts or removable disks can fill: the command
policy refuses such a path in any letter case, and the documents say so in the curl skills'
words."""

from __future__ import annotations

import re
import unittest

from tests.policy import classify
from tests.support import (
    AGENTS_MD,
    CALENDARS_SELECT,
    CALENDARS_URL,
    COMMANDS_MD,
    CONFIG_INDEX,
    FOLDERS,
    PREFIX,
    README_MD,
    REASON,
    SETUP_MD,
    SKILL_MD,
    normalized,
    read_text,
)

REQUEST = (
    *PREFIX[1:CONFIG_INDEX], "/Users/alice/.config/brane-outlook-calendar/read.curl", "-H",
    'Prefer: outlook.timezone="Europe/Prague"', "--url-query", CALENDARS_SELECT, "--url-query",
    "$top=100", CALENDARS_URL,
)
LABEL = "list calendars"
SKILL_SENTENCE = (
    f"CURL is never under {FOLDERS}{REASON}: if the user gives such a path, tell them that this"
    " skill cannot use it and stop."
)
ROW_SENTENCE = f"Never under {FOLDERS}{REASON}."
SETUP_SENTENCE = f"The skill refuses a curl under {FOLDERS}{REASON}."
# Advice only, as in the mail template (owner, 2026-10-22): the skill never sees Ortie's path.
ORTIE_SETUP = (
    "Ortie handles the user's Microsoft tokens, so the user never keeps Ortie under"
    f" {FOLDERS}{REASON}."
)
ORTIE_README = f"Ortie handles your Microsoft tokens, so never keep Ortie under {FOLDERS}{REASON}."
ACCEPTED = (
    "/usr/bin/curl",
    "/opt/homebrew/bin/curl",
    "/opt/homebrew/opt/curl/bin/curl",
    "/usr/local/bin/curl",
    "/home/linuxbrew/.linuxbrew/bin/curl",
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


def setup_message_item() -> str:
    """Return SKILL.md's setup message item, up to the next item."""
    text = read_text(SKILL_MD)
    start = text.index("3. **Setup message.**")
    return normalized(text[start : text.index("\n4. ", start)])


def step(text: str, heading: str) -> str:
    """Return one numbered setup step of README.md or setup.md, normalized."""
    start = text.index(heading)
    level = heading.split(" ")[0]
    end = text.index("\n" + level + " ", start + len(heading))
    return normalized(text[start:end])


class CurlPathTests(unittest.TestCase):
    def test_curl_elsewhere_is_accepted(self) -> None:
        for program in ACCEPTED:
            self.assertEqual(classify((program, *REQUEST)), LABEL, program)

    def test_curl_in_a_folder_that_others_can_fill_is_refused(self) -> None:
        for program in REFUSED:
            with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                classify((program, *REQUEST))

    def test_other_first_arguments_never_stand_for_curl(self) -> None:
        for program in NOT_CURL:
            with self.assertRaises(AssertionError, msg=program):
                classify((program, *REQUEST))

    def test_every_documented_folder_is_refused_in_any_letter_case(self) -> None:
        folders = re.findall(r"`(/[^`]*)`", FOLDERS + REASON)
        self.assertEqual(len(folders), 14)
        for folder in folders:
            for spelling in (folder, folder.lower(), folder.upper()):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify((spelling + "/bin/curl", *REQUEST))

    def test_documents_state_the_refusal_once(self) -> None:
        self.assertIn(SKILL_SENTENCE, setup_message_item())
        self.assertEqual(normalized(read_text(SKILL_MD)).count(SKILL_SENTENCE), 1)
        (row,) = (
            line for line in read_text(COMMANDS_MD).splitlines() if line.startswith("| `CURL` |")
        )
        self.assertTrue(row.endswith(f" {ROW_SENTENCE} |"), row)
        for path in (SETUP_MD, README_MD):
            self.assertEqual(normalized(read_text(path)).count(SETUP_SENTENCE), 1, path.name)
        self.assertIn(
            "applied to CURL: CURL is never under " + FOLDERS + ", in any letter case, and the"
            " tests also refuse a path with a `.` or `..` part.",
            normalized(read_text(AGENTS_MD)),
        )

    def test_setup_and_readme_give_the_same_ortie_advice_in_the_install_step(self) -> None:
        for path, sentence, heading in (
            (SETUP_MD, ORTIE_SETUP, "## 2. Install Ortie"),
            (README_MD, ORTIE_README, "### 2. Install Ortie"),
        ):
            text = read_text(path)
            self.assertEqual(normalized(text).count(sentence), 1, path.name)
            self.assertIn(sentence, step(text, heading), path.name)
        self.assertIn(
            "From `skill.outlook_mail` (2026-10-22): setup.md and README.md also advise keeping"
            " Ortie, which handles the user's Microsoft tokens, out of the same folders; this is"
            " advice only, since the skill never sees Ortie's path.",
            normalized(read_text(AGENTS_MD)),
        )


if __name__ == "__main__":
    unittest.main()
