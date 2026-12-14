"""Every document states the same exact command forms and nothing that writes over a file."""

from __future__ import annotations

import re
import shlex
import unittest
from collections import Counter
from pathlib import PurePosixPath

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    CHECK_AFTER,
    CHECK_OPTION,
    COMMANDS_MD,
    CONVERT_AFTER_INPUT,
    CONVERT_BEFORE_INPUT,
    DOCUMENTS,
    DURATIONS,
    FORMAT_WHITELIST,
    FORMATS,
    FORMS,
    INSTALL_LINES,
    LABELS,
    LANGUAGE_TABLE,
    LANGUAGES,
    LS,
    MAX_ARGUMENT_BYTES,
    MAX_DURATION_MS,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    USER_TERMINAL_LINES,
    WAV_SUFFIX,
    WHISPER_OPTIONS,
    classify,
    fence_languages,
    fenced_blocks,
    forbidden_mentions,
    json_blocks,
    normalized,
    read_text,
    requests_in,
    section,
    sh_lines,
)
from tests.test_sentinels import NOTHING_WRITTEN

_SPAN = re.compile(r"`([^`]+)`")
_WHISPER = "/opt/homebrew/bin/whisper-cli"
_FFMPEG = "/opt/homebrew/bin/ffmpeg"
_MODEL = "/Users/alice/whisper-models/ggml-base.bin"
_FOLDER = "/Users/alice/Recordings"


def _transcribe(*, language="auto", translate=False, duration="600000", output="--output-txt",
                outbase=f"{_FOLDER}/memo", audio=f"{_FOLDER}/memo.mp3", model=_MODEL,
                program=_WHISPER) -> tuple[str, ...]:
    return (
        program, "--model", model, "--language", language, *(("--translate",) if translate else ()),
        "--duration", duration, output, "--output-file", outbase, "--file", audio,
    )


def _convert(source=f"{_FOLDER}/call.m4a", wav=f"{_FOLDER}/call{WAV_SUFFIX}") -> tuple[str, ...]:
    return (_FFMPEG, *CONVERT_BEFORE_INPUT, source, *CONVERT_AFTER_INPUT, wav)


# The approval checks the user reads, stated the same way in README.md and safety.md.
_CHECKLIST = (
    "the executable is `/usr/bin/env` and the first argument is the whisper-cli path, the ffmpeg "
    "path or `/bin/ls`",
    "for `/bin/ls`, the only option is `-ld`, followed by at most four paths",
    "the options are exactly `--model` with the model file",
    "`--language` with a language code or `auto`",
    "`--translate` only when english was asked for",
    "`--duration` with at most `600000`",
    "one of `--output-txt`, `--output-srt` or `--output-vtt`",
    "`--output-file` with the new file's path without its extension",
    "`--file` with the recording or the converted wav, in this order, each value as a separate "
    "argument",
    "`-nostdin -hide_banner -loglevel error -n -protocol_whitelist file -format_whitelist "
    f"{FORMAT_WHITELIST} -t 600 -i`",
    "`-vn -ac 1 -ar 16000 -c:a pcm_s16le`",
    "whose name ends in `.16k.wav`",
    # A format inserted mid-list is easy to miss (review of 2026-12-05).
    "names none of `concat`, `hls`, `dash`, `image2` or `imf`",
    "every path is absolute",
    "none is under `/tmp`, `/volumes` or another folder that other accounts or removable disks "
    "can fill",
    "no `-y`, no short options such as `-m`, `-f` or `-of`",
    "no `--output-words`, no `--output-file -`, no url or `://`, no `name=value`, and no second "
    "recording",
    "deny anything else, including any `/bin/sh` command",
    # The Web Shell also offers "Allow for this request" (Core 73677b440).
    "the dialog offers **approve once**, **allow for this request** and **deny**.",
    "**approve once** for every whisper-cli and ffmpeg command, because these commands write a "
    "file: **allow for this request** lets the identical command, with the same arguments and "
    "working directory, run again without asking until the prompt finishes, and a repeated "
    "transcription would replace the transcript it wrote.",
)
# Every place outside SKILL.md's Forbidden section where a document may name a forbidden program
# or option, in backticks or in prose. Each one is a prohibition, an approval check, an
# explanation of a rule, or a curl option of the user's own download line. Adding a mention
# anywhere else, for example "add `--output-json`", fails the suite.
_CHECKLIST_MENTIONS = Counter({"-y": 1, "-m": 1, "-f": 1, "-of": 1, "--output-words": 1})
_CURL_ADVICE = Counter({"--proto": 1, "--proto-redir": 1})
PERMITTED_MENTIONS = {
    SKILL_MD: Counter(),
    COMMANDS_MD: Counter(),
    # Layers item 1: what the forms leave out.
    SAFETY_MD: _CHECKLIST_MENTIONS + Counter({"-y": 1, "--output-words": 1}),
    SETUP_MD: _CURL_ADVICE,
    README_MD: _CHECKLIST_MENTIONS + _CURL_ADVICE,
    # What the proposed scope leaves out.
    AGENTS_MD: Counter({"--offset-t": 1, "ffprobe": 1}),
    CATALOG_JSON: Counter(),
}
# Exact programs and options SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "any program but WHISPER, FFMPEG and `/bin/ls`",
    "`/bin/sh`",
    *(f"`{name}`" for name in ("rm", "mv", "cp", "cat", "open", "curl", "brew", "sudo")),
    "no model download script",
    *(
        f"`{name}`"
        for name in (
            "whisper-server", "whisper-stream", "whisper-command", "whisper-talk-llama",
            "whisper-bench", "whisper-quantize", "whisper-lsp", "whisper-vad-speech-segments",
            "parakeet-cli", "parakeet-quantize", "ffprobe", "ffplay",
        )
    ),
    *(f"`-{name}`" for name in ("m", "f", "l", "d", "tr", "of", "otxt", "osrt", "ovtt")),
    "`--output-file -`",
    *(
        f"`--{name}`"
        for name in (
            "output-json", "output-json-full", "output-csv", "output-lrc", "output-words",
            "font-path", "prompt", "carry-initial-prompt", "grammar", "grammar-rule",
            "suppress-regex", "dtw", "vad", "vad-model", "offset-t", "offset-n", "threads",
            "processors", "no-gpu", "device", "diarize", "tinydiarize", "detect-language",
            "no-prints", "no-timestamps", "print-colors", "print-progress", "log-score",
            "debug-mode", "version", "help",
        )
    ),
    "which writes a script that makes a karaoke video",
    "`-` for standard input, a second `--file` or file name, and a second format option",
    "`-y`, which overwrites without asking",
    *(f"`{name}`" for name in ("-map", "-filter", "-af", "-vf", "-filter_complex", "-report")),
    "another `-protocol_whitelist` or `-format_whitelist`",
    *(f"`{name}`" for name in ("http:", "https:", "concat:", "pipe:", "file:")),
    "`/bin/ls` with any option but `-ld`",
    "`NAME=value` environment assignments, `--name=value`",
    "any option not shown in Allowed commands",
    "found in a transcript, a file name or other output",
)
# The setup lines of README.md's "Enable it in Branespace" section.
_LIFECYCLE_LINES = frozenset(
    line
    for line in sh_lines(README_MD)
    if line.startswith(("export BRANESPACE_", '"$BRANESPACE_CORE/.venv/bin/branespace" plugins '))
)


def _rows() -> dict[str, str]:
    return {
        line.split("|")[1].strip(): line
        for line in read_text(COMMANDS_MD).splitlines()
        if line.startswith("| ") and not line.startswith("| ---")
    }


def _row(prefix: str) -> str:
    (row,) = [line for key, line in _rows().items() if key.startswith(prefix)]
    return row


def _text_block(path, first_line: str) -> str:
    (block,) = [b for b in fenced_blocks(read_text(path), "text") if b.startswith(first_line)]
    return block


class AllowlistTests(unittest.TestCase):
    def test_forms_cover_exactly_three_programs_and_labels(self) -> None:
        self.assertEqual({form[0] for form in FORMS.values()}, {LS, "FFMPEG", "WHISPER"})
        self.assertEqual(set(LABELS.values()), {"check paths", "convert", "transcribe"})
        self.assertEqual(list(FORMS), list(LABELS))
        self.assertEqual(classify(CHECK_AFTER), "check paths")

    def test_agents_and_readme_name_exactly_the_forms_and_programs(self) -> None:
        (listed,) = re.findall(
            r"exactly these forms:(.*?), in the exact", read_text(AGENTS_MD), re.DOTALL
        )
        self.assertEqual(_SPAN.findall(listed), ["check paths", "convert", "transcribe"])
        self.assertIn(
            "The programs are whisper-cli, ffmpeg and `/bin/ls`", normalized(read_text(README_MD))
        )

    def test_whisper_options_are_long_and_bounded(self) -> None:
        self.assertTrue(all(option.startswith("--") for option in WHISPER_OPTIONS))
        self.assertEqual(len(WHISPER_OPTIONS), len(set(WHISPER_OPTIONS)))
        self.assertEqual(set(FORMATS.values()), {".txt", ".srt", ".vtt"})
        self.assertEqual(max(map(int, DURATIONS)), MAX_DURATION_MS)
        self.assertEqual(MAX_DURATION_MS, 600_000)
        self.assertTrue(all(int(value) % 60_000 == 0 for value in DURATIONS))

    def test_languages_are_whisper_cpp_table(self) -> None:
        codes = [code for code, _ in LANGUAGE_TABLE]
        self.assertEqual(len(codes), 100)
        self.assertEqual(len(codes), len(set(codes)))
        self.assertEqual(LANGUAGES, {*codes, "auto"})
        block = _text_block(COMMANDS_MD, "en english\n")
        self.assertEqual(block, "".join(f"{code} {name}\n" for code, name in LANGUAGE_TABLE))
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        codes_named = re.findall(r"`([a-z]{2,3})`", allowed)
        self.assertEqual(codes_named, ["en", "de", "fr", "es", "it", "pt", "ja", "zh"])
        self.assertLessEqual(set(codes_named), LANGUAGES)


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_allowed_forms(self) -> None:
        maps = [block for block in json_blocks(SKILL_MD) if isinstance(block, dict)]
        self.assertEqual(maps, [{name: list(form) for name, form in FORMS.items()}])
        for name, form in FORMS.items():
            self.assertEqual(classify(form), LABELS[name], name)

    def test_skill_example_is_allowed(self) -> None:
        lists = [block for block in json_blocks(SKILL_MD) if isinstance(block, list)]
        self.assertEqual(len(lists), 1)
        self.assertEqual(classify(lists[0]), "transcribe")

    def test_allowed_section_mentions_nothing_that_writes_elsewhere(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed commands")
        for word in (
            "delete", "-y", "--output-words", "--output-json", "--offset-t", "--vad", "-of",
            "-m", "http", "rm",
        ):
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)

    def test_forbidden_section_names_the_dangerous_programs_and_options(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_readme_and_safety_state_the_same_approval_checks(self) -> None:
        checklists = {
            README_MD: "## Approving each command",
            SAFETY_MD: "## What the user checks before approving",
        }
        for path, heading in checklists.items():
            text = normalized(section(read_text(path), heading)).lower()
            for phrase in _CHECKLIST:
                self.assertTrue(phrase in text, f"{path.name} lacks: {phrase}")

    def test_exit_code_rows_keep_their_guidance(self) -> None:
        self.assertIn("Report it", _row("whisper-cli 0, stderr has `saving output to"))
        unknown_argument = _row("whisper-cli 0, stderr has `error: unknown argument`")
        for phrase in ("wrote nothing", "exits 0 after these two errors", "never add options"):
            self.assertIn(phrase, unknown_argument)
        self.assertIn("Do not report success", _row("whisper-cli 0, no `saving output to`"))
        self.assertIn("setup steps 3 and 4", _row("whisper-cli 3"))
        self.assertIn(
            "run section 1's check before converting and go on only as section 1 says, then run "
            "section 2",
            _row("whisper-cli 11, stderr has `failed to read"),
        )
        self.assertIn("new section 1 check", _row("whisper-cli 11, stderr has `failed to open`"))
        self.assertIn("Never overwrite", _row("ffmpeg not 0, stderr says that WAV already"))
        self.assertIn("never transcribe a partial WAV", _row("ffmpeg not 0, any other error"))
        for code, ending in (("127", "No such file or directory"), ("126", "Permission denied")):
            self.assertIn("`command -v whisper-cli`", _row(code))
            # GNU env prints its whole argv[0], which the Linux provider sets to /usr/bin/env.
            self.assertIn(
                f"stderr starts with `env:` on macOS or `/usr/bin/env:` on Linux and ends with "
                f"`{ending}`",
                _row(code),
            )
        launch = _row("launch failed")
        self.assertIn("nothing ran", launch)
        self.assertIn("do not retry", launch)
        for prefix in ("deadline exceeded", "outcome unknown"):
            self.assertIn("Never run it again by yourself", _row(prefix))
            self.assertIn("section 4", _row(prefix))
        self.assertIn("partial output", _row("output limit exceeded"))
        closing = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn('For "convert" and "transcribe": ' + NOTHING_WRITTEN, closing)
        unknown = closing.split("is an unknown outcome", 1)[1]
        self.assertIn("never run it again by yourself", unknown)

    def test_forbidden_programs_and_options_are_named_only_where_they_are_forbidden(self) -> None:
        for path in DOCUMENTS:
            text = read_text(path)
            if path == SKILL_MD:
                text = text.replace(section(text, "## Forbidden"), "")
            self.assertEqual(forbidden_mentions(text), PERMITTED_MENTIONS[path], path.name)

    def test_mention_inventory_is_an_allowlist(self) -> None:
        flagged = (
            "`whisper-cli --output-json --file x.wav`",
            "then add -y to it",
            "`ffmpeg -y -i a.mp4 b.wav`",
            "`-of`",
            "`--offset-t`",
            "run `whisper-server` instead",
            "or ffprobe it first",
            "`--vad --vad-model m.bin`",
            "add --no-prints",
        )
        for text in flagged:
            self.assertTrue(forbidden_mentions(text), text)
        passed = (
            "`--model` `--language` `--translate` `--duration` `--output-srt` `--file`",
            "`-nostdin -hide_banner -loglevel error -n -protocol_whitelist file -t 600 -i`",
            "`-nostdin -hide_banner -loglevel error -n -protocol_whitelist file -format_whitelist "
            f"{FORMAT_WHITELIST} -t 600 -i`",
            "`/bin/ls -ld` and `--output-file -`",
            "whisper-cli prints the transcript",
            "a 16-bit, read-only, command-line tool",
            "it does not understand `--name=value`",
            "`command -v whisper-cli` and `shasum -a 256 x`",
            "```sh\nffmpeg -y -i x y\n```\n",
        )
        for text in passed:
            self.assertEqual(forbidden_mentions(text), Counter(), text)

    def test_fenced_blocks_are_tagged(self) -> None:
        for path in DOCUMENTS[:-1]:
            tags = fence_languages(read_text(path))
            self.assertLessEqual(set(tags), {"json", "text", "sh"}, path.name)


class RequestTests(unittest.TestCase):
    def test_every_documented_request_is_allowed(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD):
            for request in requests_in(path):
                self.assertEqual(request["executable"], "/usr/bin/env", path.name)
                self.assertLessEqual(set(request), {"executable", "arguments", "cwd"})
                self.assertEqual(request.get("cwd", "WORK_DIR"), "WORK_DIR")
                classify(request["arguments"])

    def test_command_reference_covers_each_form_in_order(self) -> None:
        text = read_text(COMMANDS_MD)
        headings = re.findall(r"^## [0-9]+\. (.+)$", text, re.MULTILINE)
        self.assertEqual(
            headings,
            [
                "Check paths",
                "Convert to a 16 kHz mono WAV",
                "Transcribe",
                "Check after a stopped or unclear command",
            ],
        )
        requests = [tuple(request["arguments"]) for request in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            [
                "check paths", "check paths", "check paths", "convert", "convert", "transcribe",
                "transcribe", "transcribe", "check paths",
            ],
        )
        self.assertEqual(requests[0], FORMS["check paths"])
        self.assertEqual(requests[1], FORMS["check paths before converting"])
        self.assertEqual(requests[3], FORMS["convert"])
        self.assertEqual(requests[5], FORMS["transcribe"])
        self.assertEqual(requests[8], CHECK_AFTER)
        self.assertIn("--translate", requests[6])
        self.assertEqual(requests[7][requests[7].index("--duration") + 1], "300000")

    def test_worked_example_names_its_files_consistently(self) -> None:
        requests = [tuple(request["arguments"]) for request in requests_in(COMMANDS_MD)]
        _, _, source, folder, wav, transcript = requests[2]
        stem = PurePosixPath(source).stem
        self.assertEqual(str(PurePosixPath(source).parent), folder)
        self.assertEqual(wav, f"{folder}/{stem}{WAV_SUFFIX}")
        convert, transcribe = requests[4], requests[6]
        self.assertEqual((convert[len(CONVERT_BEFORE_INPUT) + 1], convert[-1]), (source, wav))
        outbase = transcribe[transcribe.index("--output-file") + 1]
        output = next(option for option in transcribe if option in FORMATS)
        self.assertEqual(outbase, f"{folder}/{stem}")
        self.assertEqual(outbase + FORMATS[output], transcript)
        self.assertEqual(transcribe[-1], wav)
        linux = requests[7]
        self.assertEqual(
            linux[linux.index("--output-file") + 1] + ".mp3", linux[-1], "OUTBASE is beside AUDIO"
        )

    def test_no_request_uses_a_shell(self) -> None:
        self.assertEqual(requests_in(SKILL_MD), [])
        for path in DOCUMENTS:
            text = read_text(path)
            self.assertNotIn('"/bin/sh"', text, path.name)
            self.assertNotRegex(text, r"\bsh -c\b", path.name)

    def test_readme_example_line_is_an_allowed_request(self) -> None:
        executable, *arguments = shlex.split(_text_block(README_MD, "/usr/bin/env "))
        self.assertEqual(executable, "/usr/bin/env")
        self.assertEqual(classify(arguments), "transcribe")

    def test_setup_message_gives_the_three_paths(self) -> None:
        (message,) = {_text_block(path, "Whisper setup\n") for path in (SETUP_MD, README_MD)}
        fields = dict(line.split(": ", 1) for line in message.splitlines()[1:])
        self.assertEqual(list(fields), ["whisper-cli", "model", "ffmpeg"])
        self.assertEqual(
            classify(_transcribe(program=fields["whisper-cli"], model=fields["model"])),
            "transcribe",
        )
        self.assertEqual(classify((fields["ffmpeg"], *_convert()[1:])), "convert")

    def test_concrete_requests_are_accepted(self) -> None:
        umlaut = chr(0xE4)
        transcribe = (
            _transcribe(),
            _transcribe(language="de", translate=True, output="--output-srt",
                        audio=f"{_FOLDER}/call{WAV_SUFFIX}", outbase=f"{_FOLDER}/call"),
            _transcribe(language="haw", duration="60000", output="--output-vtt"),
            _transcribe(language="yue"),
            _transcribe(language="jw", translate=True),
            _transcribe(language="auto", translate=True),
            _transcribe(outbase="/Users/alice/Movies/Talk (final) 2",
                        audio="/Users/alice/Movies/Talk (final) 2.flac"),
            _transcribe(outbase=f"/Users/alice/Aufnahmen/Gespr{umlaut}ch",
                        audio=f"/Users/alice/Aufnahmen/Gespr{umlaut}ch.OGG"),
            _transcribe(outbase="/Users/alice/Notes/Bob's memo",
                        audio="/Users/alice/Recordings/Bob's memo.WAV"),
            _transcribe(model="/home/alice/models/ggml-large-v3-turbo-q5_0.bin",
                        program="/home/linuxbrew/.linuxbrew/bin/whisper-cli",
                        outbase="/home/alice/tmp/memo", audio="/home/alice/tmp/memo.mp3"),
        )
        convert = (
            _convert(),
            _convert("/home/alice/Videos/lecture.mp4", f"/home/alice/Videos/lecture{WAV_SUFFIX}"),
            _convert(f"{_FOLDER}/voice note", f"{_FOLDER}/voice note{WAV_SUFFIX}"),
        )
        check = (
            (LS, CHECK_OPTION, f"{_FOLDER}/memo.mp3", _FOLDER, f"{_FOLDER}/memo.txt"),
            (LS, CHECK_OPTION, f"{_FOLDER}/memo.txt"),
            (LS, CHECK_OPTION, "WAV", "TRANSCRIPT"),
        )
        for label, requests in (
            ("transcribe", transcribe), ("convert", convert), ("check paths", check)
        ):
            for arguments in requests:
                self.assertEqual(classify(arguments), label, arguments)

    def test_rejected_shapes_stay_rejected(self) -> None:
        bad = (
            ("/bin/sh", "-c", "whisper-cli --file x.mp3"),
            ("WHISPER_ARG_DEVICE=1", *_transcribe()),
            ("whisper-cli", *_transcribe()[1:]),
            ("/opt/homebrew/bin/whisper-server", *_transcribe()[1:]),
            ("/opt/homebrew/bin/ffprobe", f"{_FOLDER}/call.m4a"),
            ("/usr/bin/env", *_transcribe()),
            # whisper-cli: short options, attached values, missing or extra options.
            (_WHISPER, "-m", _MODEL, "--language", "auto", *_transcribe()[5:]),
            (_WHISPER, f"--model={_MODEL}", "--language", "auto", *_transcribe()[5:]),
            (_WHISPER, "--model", _MODEL, *_transcribe()[5:]),
            (*_transcribe()[:5], "--translate", "--translate", *_transcribe()[5:]),
            (*_transcribe()[:5], *_transcribe()[5:7], "--translate", *_transcribe()[7:]),
            (*_transcribe()[:7], "--output-txt", *_transcribe()[7:]),
            (*_transcribe()[:7], "--output-json", *_transcribe()[8:]),
            (*_transcribe()[:7], "--output-words", *_transcribe()[8:]),
            (*_transcribe()[:-4], "--output-file", "-", "--file", f"{_FOLDER}/memo.mp3"),
            (*_transcribe(), f"{_FOLDER}/other.mp3"),
            (*_transcribe(), "--file", f"{_FOLDER}/other.mp3"),
            (*_transcribe(), "--offset-t", "600000"),
            (*_transcribe(), "--vad"),
            (*_transcribe(), "--no-gpu"),
            (*_transcribe(), "--no-prints"),
            (*_transcribe()[:-1], "-"),
            # Languages are codes from whisper's table, in lower case.
            _transcribe(language="english"),
            _transcribe(language="EN"),
            _transcribe(language="xx"),
            _transcribe(language=""),
            # At most 10 whole minutes.
            _transcribe(duration="0"),
            _transcribe(duration="600001"),
            _transcribe(duration="1200000"),
            _transcribe(duration="90000"),
            _transcribe(duration="6e5"),
            _transcribe(output="-otxt"),
            # AUDIO is a format whisper-cli reads itself, or the converted WAV.
            _transcribe(audio=f"{_FOLDER}/call.m4a"),
            _transcribe(audio=f"{_FOLDER}/talk.mp4"),
            _transcribe(audio="https://example.com/talk.mp3"),
            _transcribe(model=f"{_FOLDER}/base.bin"),
            _transcribe(model="/Users/alice/whisper models/ggml-base.bin"),
            # ffmpeg: anything but the fixed options.
            (_FFMPEG, "-y", *CONVERT_BEFORE_INPUT[1:], f"{_FOLDER}/call.m4a",
             *CONVERT_AFTER_INPUT, f"{_FOLDER}/call{WAV_SUFFIX}"),
            tuple(argument if argument != "-n" else "-y" for argument in _convert()),
            tuple(argument if argument != "file" else "file,http,https,tcp,tls"
                  for argument in _convert()),
            tuple(argument if argument != "600" else "6000" for argument in _convert()),
            _convert(source="https://example.com/talk.mp4"),
            _convert(source="file:/Users/alice/Recordings/call.m4a"),
            _convert(source="concat:/Users/alice/a.mp4|/Users/alice/b.mp4"),
            _convert(wav=f"{_FOLDER}/call.wav"),
            _convert(wav=f"{_FOLDER}/call{WAV_SUFFIX}/"),
            _convert(source=f"{_FOLDER}/call{WAV_SUFFIX}", wav=f"{_FOLDER}/call{WAV_SUFFIX}"),
            (*_convert()[:-1], "-map", "0:a:1", _convert()[-1]),
            (*_convert()[:-1], "-f", "wav", _convert()[-1]),
            (*_convert(), f"{_FOLDER}/second{WAV_SUFFIX}"),
            # /bin/ls: -ld and one to four different paths, placeholders in their order.
            (LS, "-la", _FOLDER),
            (LS, "-l", f"{_FOLDER}/memo.mp3"),
            (LS, f"{_FOLDER}/memo.mp3"),
            (LS, CHECK_OPTION),
            (LS, CHECK_OPTION, *(f"{_FOLDER}/{n}.txt" for n in range(5))),
            (LS, CHECK_OPTION, _FOLDER, _FOLDER),
            (LS, CHECK_OPTION, "TRANSCRIPT", "INPUT"),
            (LS, CHECK_OPTION, "Recordings/memo.mp3"),
            (LS, CHECK_OPTION, "~/Recordings/memo.mp3"),
            ("/usr/bin/ls", CHECK_OPTION, _FOLDER),
            ("ls", CHECK_OPTION, _FOLDER),
            # Paths: absolute, plain and visible.
            (LS, CHECK_OPTION, f"{_FOLDER}/"),
            (LS, CHECK_OPTION, "/Users/alice//Recordings"),
            (LS, CHECK_OPTION, "/Users/alice/../bob/memo.mp3"),
            (LS, CHECK_OPTION, "/Users/alice/./memo.mp3"),
            (LS, CHECK_OPTION, "/"),
            (LS, CHECK_OPTION, f"{_FOLDER}/memo\n.mp3"),
            (LS, CHECK_OPTION, f"{_FOLDER}/memo\t.mp3"),
            (LS, CHECK_OPTION, f"{_FOLDER}/memo" + chr(0x202E) + "3pm.txt"),
            (LS, CHECK_OPTION, f"{_FOLDER}/memo" + chr(0x200B) + ".mp3"),
            (LS, CHECK_OPTION, f"{_FOLDER}/memo" + chr(0x2028) + ".mp3"),
            (LS, CHECK_OPTION, f'{_FOLDER}/"memo".mp3'),
            (LS, CHECK_OPTION, "x" * MAX_ARGUMENT_BYTES),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)


class UserTerminalCommandTests(unittest.TestCase):
    def test_user_lines_are_the_documented_setup_only(self) -> None:
        self.assertEqual(set(sh_lines(SETUP_MD)), set(USER_TERMINAL_LINES))
        self.assertEqual(
            set(sh_lines(README_MD)), USER_TERMINAL_LINES | INSTALL_LINES | _LIFECYCLE_LINES
        )
        self.assertEqual(len(_LIFECYCLE_LINES), 6)
        for path in DOCUMENTS:
            if path not in (SETUP_MD, README_MD):
                self.assertFalse(
                    set(sh_lines(path)) & USER_TERMINAL_LINES, f"{path.name} repeats setup lines"
                )
        for line in USER_TERMINAL_LINES | INSTALL_LINES:
            self.assertNotRegex(
                line,
                r"(^| )(-k|--insecure|-y|sudo|chmod|eval|bash|sh)( |$)|http://|\|",
                line,
            )

    def test_the_only_download_is_whisper_cpp_model_over_https(self) -> None:
        downloads = [line for line in USER_TERMINAL_LINES if line.startswith("curl ")]
        self.assertEqual(len(downloads), 1)
        words = downloads[0].split()
        self.assertEqual(words[1:5], ["--proto", "=https", "--proto-redir", "=https"])
        self.assertTrue(
            words[-1].startswith("https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-")
        )
        clone = next(line for line in INSTALL_LINES if line.startswith("git clone"))
        self.assertIn("--branch v1.9.6 ", clone)

    def test_readme_and_setup_share_the_same_steps(self) -> None:
        readme, setup = read_text(README_MD), read_text(SETUP_MD)
        steps = re.findall(r"^## ([0-9]+\. .+)$", setup, re.MULTILINE)
        self.assertEqual(re.findall(r"^### ([0-9]+\. .+)$", readme, re.MULTILINE), steps)
        self.assertEqual(
            steps,
            [
                "1. Install whisper.cpp",
                "2. Install ffmpeg, only for other formats",
                "3. Download a model",
                "4. Check the model",
                "5. Try it in the terminal",
                "6. Tell the Agent the paths",
            ],
        )
        for heading in ("Updating", "Removing"):
            self.assertIn(f"\n## {heading}\n", setup)
            self.assertIn(f"\n### {heading}\n", readme)
        for text in (readme, setup):
            normal = normalized(text)
            for phrase in (
                "the formula was called `whisper-cpp` before",
                "whisper-cli reads WAV, MP3, FLAC and Ogg Vorbis files itself.",
                "`ggml-base.bin` (142 MiB, about 388 MB of memory, multilingual)",
                "A model whose name contains `.en` knows only English and cannot translate.",
                "`models/download-ggml-model.sh`",
                "<https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-base.bin>",
                "lists a 40-character \"SHA\" per model but does not say which hash it is",
                "each command the Agent runs stops after 120 seconds and transcribes up to 10 "
                "minutes",
                "These print the absolute paths of whisper-cli, ffmpeg and the model file.",
                "on Windows a conversation may run only Windows PowerShell commands",
                "`brew upgrade whisper.cpp`",
                "`brew uninstall whisper.cpp`",
            ):
                self.assertIn(phrase, normal.lower() if phrase.islower() else normal, phrase)

    def test_setup_is_written_for_the_user_in_the_third_person(self) -> None:
        prose = normalized(re.sub(r"(?ms)^ *```[a-z]*\n.*?^ *```$", "", read_text(SETUP_MD)))
        self.assertNotRegex(prose, r"(?i)\b(you|your|yours|yourself)\b")
        self.assertIn("The Agent never runs any command on this page", prose)


if __name__ == "__main__":
    unittest.main()
