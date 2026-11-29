"""No program, model, recording or new file lies in a folder that other accounts or removable
disks can fill: the command policy refuses such a path in any letter case, and the documents say
so in the curl skills' words."""

from __future__ import annotations

import re
import unittest

from tests.support import (
    AGENTS_MD,
    CHECK_OPTION,
    COMMANDS_MD,
    CONVERT_AFTER_INPUT,
    CONVERT_BEFORE_INPUT,
    FOLDERS,
    LS,
    README_MD,
    REASON,
    SETUP_MD,
    SHARED,
    SKILL_MD,
    WAV_SUFFIX,
    classify,
    normalized,
    read_text,
)

_MODEL = "/Users/alice/whisper-models/ggml-base.bin"
_FOLDER = "/Users/alice/Recordings"


def _transcribe(program="WHISPER", model=_MODEL, outbase=f"{_FOLDER}/memo",
                audio=f"{_FOLDER}/memo.mp3") -> tuple[str, ...]:
    return (
        program, "--model", model, "--language", "auto", "--duration", "600000", "--output-txt",
        "--output-file", outbase, "--file", audio,
    )


def _convert(program="FFMPEG", source=f"{_FOLDER}/call.m4a",
             wav=f"{_FOLDER}/call{WAV_SUFFIX}") -> tuple[str, ...]:
    return (program, *CONVERT_BEFORE_INPUT, source, *CONVERT_AFTER_INPUT, wav)


SKILL_SENTENCE = (
    f"None of WHISPER, FFMPEG, MODEL, INPUT and OUT_DIR is ever under {FOLDERS}{REASON}: if the"
    " user gives such a path, tell them that this skill cannot use it and stop."
)
ROW_SENTENCE = f"Never under {FOLDERS}{REASON}."
SETUP_SENTENCE = (
    f"The skill refuses a whisper-cli, ffmpeg, model file, recording or output folder under"
    f" {FOLDERS}{REASON}."
)
AGENTS_SENTENCE = (
    "The curl skills' refusal of folders that other accounts or removable disks can fill applies"
    f" to WHISPER, FFMPEG, MODEL, INPUT and OUT_DIR: none is ever under {FOLDERS}, in any letter"
    " case, and the tests also refuse a path with a `.` or `..` part."
)
PROGRAMS_ACCEPTED = (
    "/opt/homebrew/bin/{}",
    "/usr/local/bin/{}",
    "/usr/bin/{}",
    "/home/linuxbrew/.linuxbrew/bin/{}",
    "/home/alice/src/whisper.cpp/build/bin/{}",
    "/Users/alice/.local/bin/{}",
    "/snap/bin/{}",
    "/nix/var/nix/profiles/default/bin/{}",
    "/run/current-system/sw/bin/{}",
    # Folders whose names only start like a refused one are other folders.
    "/devtools/bin/{}",
    "/Users/SharedTools/bin/{}",
    "/mediatools/bin/{}",
    "/Library/Cachesx/{}",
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
    "/System/Volumes/Data/Users/Shared/{}",
    "/media/alice/usb/{}",
    "/run/media/alice/usb/{}",
    "/Library/Caches/{}",
    "/library/appstore/{}",
    "/.vol/16777229/116681245/{}",
    "/.nofollow/private/tmp/{}",
    "/.resolve/1/2/{}",
    "/run/lock/{}",
    "/run/shm/{}",
)
# A "." or ".." part can lead anywhere, and the rest are not the program's absolute path.
NOT_PROGRAMS = (
    "/usr/local/../tmp/{}",
    "/tmp/../opt/homebrew/bin/{}",
    "/opt/homebrew/bin/./{}",
    "/opt/homebrew//bin/{}",
    "/opt/homebrew/bin/{}/",
    "/opt/home brew/bin/{}",
    "{}",
    "~/bin/{}",
    "bin/{}",
    "/opt/homebrew/bin/{}2",
    "/opt/homebrew/bin/x{}",
)
MODELS_ACCEPTED = (
    _MODEL,
    "/Users/alice/whisper-models/ggml-base.en.bin",
    "/home/alice/models/ggml-large-v3-turbo-q5_0.bin",
    "/home/alice/src/whisper.cpp/models/ggml-small.bin",
)
NOT_MODELS = (
    "/Users/alice/whisper-models/base.bin",
    "/Users/alice/whisper-models/ggml-base.gguf",
    "/Users/alice/whisper models/ggml-base.bin",
    "/Users/alice/../bob/ggml-base.bin",
    "ggml-base.bin",
    "~/whisper-models/ggml-base.bin",
)


def item(number: int) -> str:
    """Return one item of SKILL.md's Before the first command, up to the next item."""
    text = read_text(SKILL_MD)
    start = text.index(f"{number}. **")
    end = text.find(f"\n{number + 1}. ", start)
    return normalized(text[start : end if end >= 0 else text.index("\n## ", start)])


class ProgramPathTests(unittest.TestCase):
    def test_programs_elsewhere_are_accepted(self) -> None:
        for pattern in PROGRAMS_ACCEPTED:
            self.assertEqual(classify(_transcribe(pattern.format("whisper-cli"))), "transcribe")
            self.assertEqual(classify(_convert(pattern.format("ffmpeg"))), "convert")

    def test_programs_in_folders_that_others_can_fill_are_refused(self) -> None:
        for pattern in REFUSED:
            with self.assertRaisesRegex(AssertionError, SHARED, msg=pattern):
                classify(_transcribe(pattern.format("whisper-cli")))
            with self.assertRaisesRegex(AssertionError, SHARED, msg=pattern):
                classify(_convert(pattern.format("ffmpeg")))

    def test_other_first_arguments_never_stand_for_the_programs(self) -> None:
        for pattern in NOT_PROGRAMS:
            with self.assertRaises(AssertionError, msg=pattern):
                classify(_transcribe(pattern.format("whisper-cli")))
            with self.assertRaises(AssertionError, msg=pattern):
                classify(_convert(pattern.format("ffmpeg")))
        for program in ("/usr/bin/env", "/bin/sh", "/opt/homebrew/bin/ffprobe", "/bin/ls"):
            with self.assertRaises(AssertionError, msg=program):
                classify(_transcribe(program))

    def test_model_files(self) -> None:
        for model in MODELS_ACCEPTED:
            self.assertEqual(classify(_transcribe(model=model)), "transcribe", model)
        for pattern in REFUSED:
            with self.assertRaisesRegex(AssertionError, SHARED, msg=pattern):
                classify(_transcribe(model=pattern.format("ggml-base.bin")))
        for model in NOT_MODELS:
            with self.assertRaises(AssertionError, msg=model):
                classify(_transcribe(model=model))


class FilePathTests(unittest.TestCase):
    def test_recordings_and_new_files_at_home_are_accepted(self) -> None:
        for folder in (
            _FOLDER,
            "/home/alice/Videos",
            "/Users/alice/Desktop/Interview 2026-11-27 (final)",
            # A folder named like a refused one, inside the home folder, is the user's own.
            "/Users/alice/tmp",
            "/Users/alice/Volumes",
            "/home/alice/media",
            "/Users/alice/.cache",
        ):
            self.assertEqual(
                classify((LS, CHECK_OPTION, f"{folder}/a.m4a", folder, f"{folder}/a.txt")),
                "check paths",
                folder,
            )
            self.assertEqual(
                classify(_transcribe(outbase=f"{folder}/a", audio=f"{folder}/a.wav")),
                "transcribe",
            )
            self.assertEqual(
                classify(_convert(source=f"{folder}/a.mp4", wav=f"{folder}/a{WAV_SUFFIX}")),
                "convert",
            )

    def test_every_documented_folder_is_refused_in_any_letter_case(self) -> None:
        folders = re.findall(r"`(/[^`]*)`", FOLDERS + REASON)
        self.assertEqual(len(folders), 14)
        for folder in folders:
            for spelling in (folder, folder.lower(), folder.upper()):
                for arguments in (
                    (LS, CHECK_OPTION, spelling),
                    (LS, CHECK_OPTION, f"{spelling}/rec.mp3"),
                    _transcribe(outbase=f"{spelling}/memo"),
                    _transcribe(audio=f"{spelling}/memo.mp3"),
                    _convert(source=f"{spelling}/call.m4a"),
                    _convert(wav=f"{spelling}/call{WAV_SUFFIX}"),
                ):
                    with self.assertRaisesRegex(AssertionError, SHARED, msg=arguments):
                        classify(arguments)


class LookAlikeTests(unittest.TestCase):
    def test_look_alike_letters_only_in_recording_folder_and_file_names(self) -> None:
        # A Cyrillic small a looks like the Latin one in the approval dialog. The programs' and the
        # model's paths are ASCII, so it is refused there; README.md says that recording, folder
        # and file names may hold it.
        a = chr(0x0430)
        for arguments in (
            _transcribe(f"/opt/homebrew/bin{a}/whisper-cli"),
            _convert(f"/opt/homebrew/bin{a}/ffmpeg"),
            _transcribe(model=f"/Users/{a}lice/whisper-models/ggml-base.bin"),
            _transcribe(model=f"/Users/alice/whisper-models/ggml-b{a}se.bin"),
        ):
            with self.assertRaises(AssertionError, msg=ascii(arguments)):
                classify(arguments)
        folder = f"/Users/{a}lice/Recordings"
        for arguments in (
            (LS, CHECK_OPTION, f"{folder}/m{a}mo.mp3", folder, f"{folder}/m{a}mo.txt"),
            _transcribe(outbase=f"{folder}/m{a}mo", audio=f"{folder}/m{a}mo.mp3"),
            _convert(source=f"{folder}/c{a}ll.m4a", wav=f"{folder}/c{a}ll{WAV_SUFFIX}"),
        ):
            classify(arguments)


class DocumentTests(unittest.TestCase):
    def test_documents_state_the_refusal_once(self) -> None:
        self.assertIn(SKILL_SENTENCE, item(4))
        self.assertEqual(normalized(read_text(SKILL_MD)).count(SKILL_SENTENCE), 1)
        (row,) = (
            line
            for line in read_text(COMMANDS_MD).splitlines()
            if line.startswith("| Every path |")
        )
        self.assertTrue(row.endswith(f" {ROW_SENTENCE} |"), row)
        for path in (SETUP_MD, README_MD):
            self.assertEqual(normalized(read_text(path)).count(SETUP_SENTENCE), 1, path.name)
        self.assertIn(AGENTS_SENTENCE, normalized(read_text(AGENTS_MD)))

    def test_programs_and_model_come_from_the_user_only(self) -> None:
        programs = item(3)
        for phrase in (
            "a bare `whisper-cli` or `ffmpeg` is not found",
            "ask the user to run `command -v whisper-cli` or `command -v ffmpeg` in their own "
            "terminal",
            "Never guess them and never run a shell to look for them.",
            "MODEL's file name starts with `ggml-` and ends in `.bin`",
            "their folder names, and MODEL's file name, hold only ASCII letters, digits, `.`, `_` "
            "and `-`",
        ):
            self.assertIn(phrase, programs)
        files = item(4)
        for phrase in (
            "OUT_DIR is INPUT's folder, unless the user names another existing folder",
            "For a path that starts with `~` or is relative, ask the user for the absolute path",
            "never has a `.` or `..` part, `//` or a trailing `/`",
        ):
            self.assertIn(phrase, files)


if __name__ == "__main__":
    unittest.main()
