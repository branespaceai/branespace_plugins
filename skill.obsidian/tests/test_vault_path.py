"""The vault lies inside the user's home folder, never in a folder that other accounts or
removable disks can fill, and the documents say so in the curl skills' words."""

from __future__ import annotations

import re
import unittest

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    FORMS,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    classify,
    normalized,
    read_text,
)

CHECK = FORMS["check vault"]
FOLDERS = (
    "`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`,"
    " `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a"
    " top-level folder whose name starts with a dot"
)
REASON = (
    ", such as `/.vol`, which other accounts or removable disks can fill or which lead into such"
    " folders"
)
HOME_SENTENCE = (
    "VAULT is `/Users/` on macOS or `/home/` on Linux, then the name of the user's home folder,"
    " made only of ASCII letters, digits, `.`, `_` and `-`, then one or more folders inside it,"
    " such as `/Users/alice/Notes`; never the home folder itself, and never `/Users/Shared`, which"
    " every account can write to."
)
PARTS_SENTENCE = (
    "No part of VAULT is empty, `.` or `..` or starts with a dot, and VAULT does not end with `/`."
)
SKILL_SENTENCE = f"So VAULT is never under {FOLDERS}{REASON}."
ROW_SENTENCE = f"So it is never under {FOLDERS}{REASON}."
SETUP_SENTENCE = f"The skill refuses a vault under {FOLDERS}{REASON}."
ACCEPTED = (
    "/Users/alice/Notes",
    "/Users/alice/Documents/My Vault",
    "/Users/alice/Library/Mobile Documents/iCloud~md~obsidian/Documents/Work",
    "/Users/alice/Library/CloudStorage/Dropbox/Notes",
    "/Users/a.b-c_d/Notes",
    "/home/alice/Notes",
    "/home/alice/sync/Vault (2026)",
    "/Users/alice/Caf\u00e9 notes",
    # Folders whose names only start like a refused one are other folders.
    "/Users/SharedTools/Notes",
    "/Users/alice/tmp",
    "/Users/alice/Volumes/Notes",
)
REFUSED = (
    "/Users/Shared/Notes",
    "/users/shared/Notes",
    "/USERS/SHARED/Notes",
    "/tmp/Notes",
    "/TMP/Notes",
    "/private/tmp/Notes",
    "/private/var/folders/Notes",
    "/var/tmp/Notes",
    "/dev/shm/Notes",
    "/Volumes/USB/Notes",
    "/volumes/usb/Notes",
    "/System/Volumes/Data/Users/Shared/Notes",
    "/media/alice/usb/Notes",
    "/run/media/alice/usb/Notes",
    "/run/lock/Notes",
    "/run/shm/Notes",
    "/Library/Caches/Notes",
    "/library/appstore/Notes",
    "/.vol/16777229/116681245/Notes",
    "/.nofollow/Users/alice/Notes",
    "/.resolve/1/2/Notes",
)
# Not inside a home folder, the home folder itself, a hidden or relative part, or not plain text.
NOT_A_VAULT = (
    "/Users/alice",
    "/home/alice",
    "/Users",
    "/",
    "/opt/Notes",
    "/srv/notes",
    "/root/Notes",
    "/home/shared/Notes",
    "/Users/alice/Notes/",
    "/Users/alice//Notes",
    "/Users/alice/./Notes",
    "/Users/alice/../bob/Notes",
    "/Users/alice/.notes",
    "/Users/alice/Notes/.obsidian",
    "/Users/.alice/Notes",
    "/Users/al ice/Notes",
    "~/Notes",
    "Notes",
    "./Notes",
    "/Users/alice/No\ntes",
    "/Users/alice/No\u200btes",
    "/Users/alice/No\u202etes",
    "VAULTS",
)


def vault_item() -> str:
    """Return SKILL.md's vault item, up to the next item."""
    text = read_text(SKILL_MD)
    start = text.index("3. **Vault.**")
    return normalized(text[start : text.index("\n4. ", start)])


class VaultPathTests(unittest.TestCase):
    def test_vaults_inside_the_home_folder_are_accepted(self) -> None:
        for vault in ACCEPTED:
            self.assertEqual(classify((CHECK[0], vault, *CHECK[2:]), vault=vault), "check vault")

    def test_vault_in_a_folder_that_others_can_fill_is_refused(self) -> None:
        for vault in REFUSED:
            with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                classify((CHECK[0], vault, *CHECK[2:]))

    def test_other_paths_are_never_a_vault(self) -> None:
        for vault in NOT_A_VAULT:
            with self.assertRaises(AssertionError, msg=vault):
                classify((CHECK[0], vault, *CHECK[2:]))

    def test_every_documented_folder_is_refused_in_any_letter_case(self) -> None:
        folders = re.findall(r"`(/[^`]*)`", FOLDERS + REASON)
        self.assertEqual(len(folders), 14)
        for folder in folders:
            for spelling in (folder, folder.lower(), folder.upper()):
                with self.assertRaisesRegex(AssertionError, "other accounts or removable disks"):
                    classify((CHECK[0], spelling + "/Notes", *CHECK[2:]))

    def test_documents_state_the_rule_once(self) -> None:
        item = vault_item()
        for sentence in (HOME_SENTENCE, PARTS_SENTENCE, SKILL_SENTENCE):
            self.assertIn(sentence, item)
            self.assertEqual(normalized(read_text(SKILL_MD)).count(sentence), 1, sentence)
        (row,) = (
            line for line in read_text(COMMANDS_MD).splitlines() if line.startswith("| VAULT |")
        )
        self.assertTrue(row.endswith(f" {ROW_SENTENCE} |"), row)
        for path in (SETUP_MD, README_MD):
            self.assertEqual(normalized(read_text(path)).count(SETUP_SENTENCE), 1, path.name)
        agents = normalized(read_text(AGENTS_MD))
        for phrase in (
            "VAULT is `/Users/ACCOUNT` or `/home/ACCOUNT`",
            "never `Shared` in any letter case",
            "no part that is empty, `.` or `..` or starts with a dot",
            "VAULT is pinned to the user's home folder, like the curl skills' CONFIG, and the curl"
            " skills' refused folders follow from that",
        ):
            self.assertIn(phrase, agents)


if __name__ == "__main__":
    unittest.main()
