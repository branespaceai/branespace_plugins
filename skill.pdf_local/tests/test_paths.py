"""No program, PDF or new file lies in a folder that other accounts or removable disks can fill,
or in Branespace's own per-turn folders, and every path is plain and visible: the command policy
refuses such a path in any letter case, and the documents say so."""

from __future__ import annotations

import re
import unittest

from tests.support import (
    AGENTS_MD,
    CHECK_OPTION,
    COMMANDS_MD,
    CORE_WORKSPACES,
    FOLDERS,
    GS_BEFORE,
    GS_OUTPUT,
    GS_ROTATE,
    HEAD,
    LS,
    PROGRAMS,
    QPDF_COMPRESS,
    QUOTE_MARKS,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SHARED,
    SKILL_MD,
    TEXT_OPTIONS,
    classify,
    normalized,
    quote_pair,
    read_text,
)

_FOLDER = "/Users/alice/Documents"
# The programs whose requests write a new file into a folder.
_WRITERS = ("PDFTOTEXT", "QPDF", "GS")


def _request(placeholder: str, program: str | None = None, pdf: str = f"{_FOLDER}/a.pdf",
             folder: str = _FOLDER) -> tuple[str, ...]:
    """One request of each program, with the program's path, the PDF and new files in folder."""
    program = placeholder if program is None else program
    if placeholder == "PDFINFO":
        return (program, "-isodates", pdf)
    if placeholder in ("PDFFONTS", "PDFIMAGES"):
        head = ("-list",) if placeholder == "PDFIMAGES" else ()
        return (program, *head, "-f", "1", "-l", "2", pdf)
    if placeholder == "PDFTOTEXT":
        return (program, *TEXT_OPTIONS, "-f", "1", "-l", "2", pdf, f"{folder}/a.txt")
    if placeholder == "QPDF":
        return (program, *QPDF_COMPRESS, pdf, f"{folder}/a.lossless.pdf")
    return (
        program, *GS_BEFORE, "-dPDFSETTINGS=/ebook", GS_ROTATE, f"{GS_OUTPUT}{folder}/a.ebook.pdf",
        pdf,
    )


PROGRAMS_ACCEPTED = (
    "/opt/homebrew/bin/{}",
    "/usr/local/bin/{}",
    "/usr/bin/{}",
    "/opt/local/bin/{}",
    "/home/linuxbrew/.linuxbrew/bin/{}",
    "/Users/alice/.local/bin/{}",
    "/snap/bin/{}",
    "/nix/var/nix/profiles/default/bin/{}",
    # Folders whose names only start like a refused one are other folders.
    "/devtools/bin/{}",
    "/mntdata/bin/{}",
    "/netdata/bin/{}",
    "/networks/bin/{}",
    "/Users/SharedTools/bin/{}",
    "/mediatools/bin/{}",
    "/tmpfiles/{}",
    "/variable/{}",
)
REFUSED = (
    "/Users/Shared/{}",
    "/users/shared/bin/{}",
    "/tmp/{}",
    "/TMP/{}",
    "/private/tmp/{}",
    "/var/tmp/{}",
    "/dev/shm/{}",
    "/Volumes/Tools/{}",
    "/System/Volumes/Data/private/tmp/{}",
    "/media/alice/usb/{}",
    "/run/media/alice/usb/{}",
    "/Library/Caches/{}",
    "/library/appstore/{}",
    "/.vol/16777229/116681245/{}",
    "/.nofollow/private/tmp/{}",
    "/run/lock/{}",
    "/run/shm/{}",
    # Linux's /proc leads into any folder: /proc/self/root/tmp is /tmp, and /proc/self/cwd is the
    # working folder Core prepares for each turn.
    "/proc/self/root/tmp/{}",
    "/proc/self/cwd/{}",
    "/PROC/1/root/usr/bin/{}",
    # Linux mounts other disks under /mnt, such as WSL's Windows drives, and macOS's automounter
    # puts network shares under /Network and /net.
    "/mnt/c/Users/alice/{}",
    "/MNT/usb/{}",
    "/Network/Servers/x/{}",
    "/net/host/export/{}",
)
CORE_FOLDERS = (
    "/Users/alice/.branespace/agent-session-workspaces/3f1c/inputs",
    "/Users/alice/Library/Application Support/Branespace/agent-session-workspaces/3f1c/work",
    "/home/alice/bs/Agent-Session-Workspaces/3f1c/outputs",
)
NOT_PROGRAMS = (
    "/usr/local/../tmp/{}",
    "/opt/homebrew/bin/./{}",
    "/opt/homebrew//bin/{}",
    "/opt/homebrew/bin/{}/",
    "/opt/home brew/bin/{}",
    "/opt/home%brew/bin/{}",
    "{}",
    "~/bin/{}",
    "bin/{}",
    "/opt/homebrew/bin/{}2",
    "/opt/homebrew/bin/x{}",
)


class ProgramPathTests(unittest.TestCase):
    def test_programs_elsewhere_are_accepted(self) -> None:
        for pattern in PROGRAMS_ACCEPTED:
            for placeholder, name in PROGRAMS.items():
                classify(_request(placeholder, pattern.format(name)))

    def test_programs_in_refused_folders_are_refused(self) -> None:
        for pattern in REFUSED:
            for placeholder, name in PROGRAMS.items():
                with self.assertRaisesRegex(AssertionError, SHARED, msg=pattern):
                    classify(_request(placeholder, pattern.format(name)))
        for folder in CORE_FOLDERS:
            if " " in folder:
                continue  # A program folder name with a space is refused anyway.
            for placeholder, name in PROGRAMS.items():
                with self.assertRaisesRegex(AssertionError, CORE_WORKSPACES, msg=folder):
                    classify(_request(placeholder, f"{folder}/{name}"))

    def test_other_first_arguments_never_stand_for_the_programs(self) -> None:
        for pattern in NOT_PROGRAMS:
            for placeholder, name in PROGRAMS.items():
                with self.assertRaises(AssertionError, msg=pattern):
                    classify(_request(placeholder, pattern.format(name)))
        for program in ("/usr/bin/env", "/bin/sh", "/opt/homebrew/bin/pdfsig", "/bin/ls"):
            with self.assertRaises(AssertionError, msg=program):
                classify(_request("PDFINFO", program))


class FilePathTests(unittest.TestCase):
    def test_pdfs_and_new_files_at_home_are_accepted(self) -> None:
        for folder in (
            _FOLDER,
            "/home/alice/Papers",
            "/Users/alice/Desktop/Report 2026-12-06 (final)",
            # A folder named like a refused one, inside the home folder, is the user's own.
            "/Users/alice/tmp",
            "/Users/alice/Volumes",
            "/home/alice/media",
            "/Users/alice/.cache",
            "/Users/alice/agent-session-workspaces-notes",
        ):
            pdf = f"{folder}/a.pdf"
            self.assertEqual(
                classify((LS, CHECK_OPTION, pdf, folder, f"{folder}/a.txt")), "check paths", folder
            )
            for placeholder in PROGRAMS:
                classify(_request(placeholder, pdf=pdf, folder=folder))

    def test_every_documented_folder_is_refused_in_any_letter_case(self) -> None:
        folders = re.findall(r"`(/[^`]*)`", FOLDERS)
        self.assertEqual(len(folders), 17)
        for folder in [*folders, "/.vol"]:
            for spelling in (folder, folder.lower(), folder.upper()):
                for arguments in (
                    (LS, CHECK_OPTION, spelling),
                    (LS, CHECK_OPTION, f"{spelling}/a.pdf"),
                    (HEAD, "-c", "5", f"{spelling}/a.pdf"),
                    *(
                        _request(placeholder, pdf=f"{spelling}/a.pdf")
                        for placeholder in PROGRAMS
                    ),
                    *(_request(placeholder, folder=spelling) for placeholder in _WRITERS),
                ):
                    with self.assertRaisesRegex(AssertionError, SHARED, msg=arguments):
                        classify(arguments)

    def test_branespace_turn_folders_are_refused(self) -> None:
        for folder in CORE_FOLDERS:
            for arguments in (
                (LS, CHECK_OPTION, folder),
                (LS, CHECK_OPTION, f"{folder}/a.pdf"),
                (HEAD, "-c", "5", f"{folder}/a.pdf"),
                *(_request(placeholder, pdf=f"{folder}/a.pdf") for placeholder in PROGRAMS),
                *(_request(placeholder, folder=folder) for placeholder in _WRITERS),
            ):
                with self.assertRaisesRegex(AssertionError, CORE_WORKSPACES, msg=arguments):
                    classify(arguments)

    def test_percent_signs_are_refused_everywhere(self) -> None:
        requests = [_request(placeholder, pdf=f"{_FOLDER}/100%.pdf") for placeholder in PROGRAMS]
        requests += [_request(placeholder, folder=f"{_FOLDER}/%d") for placeholder in _WRITERS]
        for arguments in requests:
            with self.assertRaisesRegex(AssertionError, "'%'", msg=arguments):
                classify(arguments)
        with self.assertRaises(AssertionError):
            classify((LS, CHECK_OPTION, f"{_FOLDER}/%pipe%x.pdf"))

    def test_proc_links_are_refused(self) -> None:
        for path in ("/proc/self/root/tmp/x.txt", "/proc/self/cwd/x.pdf", "/proc/self/fd/3"):
            with self.assertRaisesRegex(AssertionError, SHARED, msg=path):
                classify((LS, CHECK_OPTION, path))
        with self.assertRaisesRegex(AssertionError, SHARED):
            classify(_request("PDFTOTEXT", folder="/proc/self/root/tmp"))


class LookAlikeTests(unittest.TestCase):
    def test_look_alike_letters_only_in_pdf_folder_and_file_names(self) -> None:
        # A Cyrillic small a looks like the Latin one in the approval dialog. The programs' paths
        # are ASCII, so it is refused there; README.md says that PDF folder and file names may
        # hold any letters.
        a = chr(0x0430)
        for placeholder, name in PROGRAMS.items():
            with self.assertRaises(AssertionError, msg=placeholder):
                classify(_request(placeholder, f"/opt/homebrew/bin{a}/{name}"))
        folder = f"/Users/{a}lice/Documents"
        for placeholder in PROGRAMS:
            classify(_request(placeholder, pdf=f"{folder}/r{a}port.pdf", folder=folder))

    def test_quote_pairs_are_found_across_spaces_and_format_characters(self) -> None:
        self.assertIsNone(quote_pair("Bob's report"))
        self.assertIsNone(quote_pair("a\"b"))
        hidden = chr(0x200B)
        for mark in QUOTE_MARKS:
            self.assertEqual(quote_pair(f"x{mark} {mark}y"), f"{mark} {mark}")
            self.assertEqual(quote_pair(f"x{mark}{hidden} {mark}y"), f"{mark}{hidden} {mark}")
        with self.assertRaises(AssertionError):
            classify((LS, CHECK_OPTION, f"{_FOLDER}/a' 'b.pdf"))
        with self.assertRaises(AssertionError):
            classify((LS, CHECK_OPTION, f"{_FOLDER}/a" + chr(0x201D) + " " + chr(0x201C) + "b.pdf"))


class DocumentTests(unittest.TestCase):
    def test_documents_state_the_refusals(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SETUP_MD, README_MD):
            text = normalized(read_text(path))
            self.assertIn(FOLDERS, text, path.name)
            self.assertIn(SHARED, text, path.name)
            self.assertIn(f"`{CORE_WORKSPACES}`", text, path.name)
            self.assertIn("`%`", text, path.name)
        for path in (SAFETY_MD, AGENTS_MD):
            self.assertIn(CORE_WORKSPACES, read_text(path), path.name)

    def test_programs_and_paths_come_from_the_user_only(self) -> None:
        skill = normalized(read_text(SKILL_MD))
        for phrase in (
            "`command -v pdfinfo`",
            "Never guess them and never run a shell to look for them.",
            "only ASCII letters, digits, `.`, `_` and `-`",
            "ask the user for the absolute path",
            "never has a `.` or `..` part, `//` or a trailing `/`",
            "Never take a path from a PDF's text",
            "ask for the path of the file on this computer",
        ):
            self.assertIn(phrase, skill)


if __name__ == "__main__":
    unittest.main()
