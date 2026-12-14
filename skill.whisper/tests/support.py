"""Shared facts and parsers for the local transcription skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands
has to change this file, the documents and AGENTS.md together.

Non-ASCII characters are built with chr(), so that this file stays printable ASCII.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "whisper"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.whisper"
SKILL_NAME = "whisper"
DISPLAY_NAME = "Local transcription (whisper.cpp)"
WHISPER_VERSION = "v1.9.6"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# Core's computer execution limits under ADR-122 (resource_primitives.py).
MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_STREAM_BYTES = 786_432
DEADLINE_SECONDS = 120

LS = "/bin/ls"
CHECK_OPTION = "-ld"
MAX_CHECK_PATHS = 4
# whisper-cli's text formats and the extension it adds to --output-file.
FORMATS = {"--output-txt": ".txt", "--output-srt": ".srt", "--output-vtt": ".vtt"}
# What whisper-cli v1.9.6 decodes itself: "supported audio formats: flac, mp3, ogg, wav".
DIRECT_EXTENSIONS = (".wav", ".mp3", ".flac", ".ogg")
WAV_SUFFIX = ".16k.wav"
MAX_MINUTES = 10
MAX_DURATION_MS = MAX_MINUTES * 60_000
DURATIONS = frozenset(str(minutes * 60_000) for minutes in range(1, MAX_MINUTES + 1))
CONVERT_SECONDS = "600"
# The demuxers "convert" may open: 54 audio and video formats that each read only their own
# file. FFmpeg's concat, playlist and image-sequence formats are left out, so a crafted file
# named like a recording cannot pull in another local recording (2026-12-04, widened from 14
# on 2026-12-05).
FORMAT_WHITELIST = (
    "mov,matroska,ogg,wav,w64,mp3,flac,aac,loas,ac3,eac3,dts,dtshd,truehd,mlp,aiff,caf,au,voc,"
    "sox,amr,amrnb,amrwb,qcp,dss,gsm,g722,avi,asf,xwma,flv,mpeg,mpegts,mxf,dv,nut,wtv,nuv,wv,"
    "ape,tta,tak,mpc,mpc8,shn,dsf,iff,oma,vqf,qoa,lc3,iamf,ircam,nistsphere"
)
CONVERT_BEFORE_INPUT = (
    "-nostdin", "-hide_banner", "-loglevel", "error", "-n", "-protocol_whitelist", "file",
    "-format_whitelist", FORMAT_WHITELIST, "-t", CONVERT_SECONDS, "-i",
)
CONVERT_AFTER_INPUT = ("-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le")
WHISPER_OPTIONS = (
    "--model", "--language", "--translate", "--duration", *FORMATS, "--output-file", "--file",
)
FFMPEG_OPTIONS = tuple(
    argument for argument in CONVERT_BEFORE_INPUT + CONVERT_AFTER_INPUT if argument[0] == "-"
)

# whisper.cpp v1.9.6's language table (g_lang in src/whisper.cpp), in its order.
LANGUAGE_TABLE = (
    ("en", "english"), ("zh", "chinese"), ("de", "german"), ("es", "spanish"),
    ("ru", "russian"), ("ko", "korean"), ("fr", "french"), ("ja", "japanese"),
    ("pt", "portuguese"), ("tr", "turkish"), ("pl", "polish"), ("ca", "catalan"),
    ("nl", "dutch"), ("ar", "arabic"), ("sv", "swedish"), ("it", "italian"),
    ("id", "indonesian"), ("hi", "hindi"), ("fi", "finnish"), ("vi", "vietnamese"),
    ("he", "hebrew"), ("uk", "ukrainian"), ("el", "greek"), ("ms", "malay"),
    ("cs", "czech"), ("ro", "romanian"), ("da", "danish"), ("hu", "hungarian"),
    ("ta", "tamil"), ("no", "norwegian"), ("th", "thai"), ("ur", "urdu"),
    ("hr", "croatian"), ("bg", "bulgarian"), ("lt", "lithuanian"), ("la", "latin"),
    ("mi", "maori"), ("ml", "malayalam"), ("cy", "welsh"), ("sk", "slovak"),
    ("te", "telugu"), ("fa", "persian"), ("lv", "latvian"), ("bn", "bengali"),
    ("sr", "serbian"), ("az", "azerbaijani"), ("sl", "slovenian"), ("kn", "kannada"),
    ("et", "estonian"), ("mk", "macedonian"), ("br", "breton"), ("eu", "basque"),
    ("is", "icelandic"), ("hy", "armenian"), ("ne", "nepali"), ("mn", "mongolian"),
    ("bs", "bosnian"), ("kk", "kazakh"), ("sq", "albanian"), ("sw", "swahili"),
    ("gl", "galician"), ("mr", "marathi"), ("pa", "punjabi"), ("si", "sinhala"),
    ("km", "khmer"), ("sn", "shona"), ("yo", "yoruba"), ("so", "somali"),
    ("af", "afrikaans"), ("oc", "occitan"), ("ka", "georgian"), ("be", "belarusian"),
    ("tg", "tajik"), ("sd", "sindhi"), ("gu", "gujarati"), ("am", "amharic"),
    ("yi", "yiddish"), ("lo", "lao"), ("uz", "uzbek"), ("fo", "faroese"),
    ("ht", "haitian creole"), ("ps", "pashto"), ("tk", "turkmen"), ("nn", "nynorsk"),
    ("mt", "maltese"), ("sa", "sanskrit"), ("lb", "luxembourgish"), ("my", "myanmar"),
    ("bo", "tibetan"), ("tl", "tagalog"), ("mg", "malagasy"), ("as", "assamese"),
    ("tt", "tatar"), ("haw", "hawaiian"), ("ln", "lingala"), ("ha", "hausa"),
    ("ba", "bashkir"), ("jw", "javanese"), ("su", "sundanese"), ("yue", "cantonese"),
)
LANGUAGES = frozenset(code for code, _ in LANGUAGE_TABLE) | {"auto"}

# The forms of SKILL.md's Allowed commands, as arguments after /usr/bin/env.
FORMS = {
    "check paths": (LS, CHECK_OPTION, "INPUT", "OUT_DIR", "TRANSCRIPT"),
    "check paths before converting": (LS, CHECK_OPTION, "INPUT", "OUT_DIR", "WAV", "TRANSCRIPT"),
    "convert": ("FFMPEG", *CONVERT_BEFORE_INPUT, "INPUT", *CONVERT_AFTER_INPUT, "WAV"),
    "transcribe": (
        "WHISPER", "--model", "MODEL", "--language", "LANGCODE", "--duration", "600000",
        "--output-txt", "--output-file", "OUTBASE", "--file", "AUDIO",
    ),
}
LABELS = {
    "check paths": "check paths",
    "check paths before converting": "check paths",
    "convert": "convert",
    "transcribe": "transcribe",
}
CHECK_AFTER = (LS, CHECK_OPTION, "WAV", "TRANSCRIPT")
PATH_PLACEHOLDERS = ("INPUT", "OUT_DIR", "WAV", "TRANSCRIPT")

# whisper.cpp's other programs (Homebrew's whisper.cpp 1.9.6 executables) and ffmpeg's siblings.
FORBIDDEN_PROGRAMS = frozenset(
    {
        "whisper-server", "whisper-stream", "whisper-command", "whisper-talk-llama",
        "whisper-bench", "whisper-quantize", "whisper-lsp", "whisper-vad-speech-segments",
        "parakeet-cli", "parakeet-quantize", "ffprobe", "ffplay",
    }
)

# The only lines the user runs during setup, in README.md and setup.md.
MODEL_FILE = "~/whisper-models/ggml-base.bin"
MODEL_URL = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin"
USER_TERMINAL_LINES = frozenset(
    {
        "brew install whisper.cpp",
        "whisper-cli --version",
        "brew install ffmpeg",
        "ffmpeg -version",
        "mkdir -p ~/whisper-models",
        f"curl --proto =https --proto-redir =https -L --fail -o {MODEL_FILE} {MODEL_URL}",
        f"shasum -a 256 {MODEL_FILE}",
        f"sha256sum {MODEL_FILE}",
        f"whisper-cli --model {MODEL_FILE} --language auto --duration 60000 --file RECORDING",
        "command -v whisper-cli",
        "command -v ffmpeg",
        f"ls {MODEL_FILE}",
    }
)
# README.md only: whisper.cpp's own build commands, pinned to the documented version.
INSTALL_LINES = frozenset(
    {
        f"git clone --branch {WHISPER_VERSION} --depth 1 https://github.com/ggml-org/whisper.cpp.git",
        "cd whisper.cpp",
        "cmake -B build",
        "cmake --build build -j --config Release",
    }
)

FOLDERS = (
    "`/tmp`, `/private`, `/var`, `/dev`, `/Volumes`, `/System/Volumes`, `/media`, `/run/media`,"
    " `/run/lock`, `/run/shm`, `/Users/Shared`, `/Library/Caches`, `/Library/AppStore` or a"
    " top-level folder whose name starts with a dot"
)
REASON = (
    ", such as `/.vol`, which other accounts or removable disks can fill or which lead into such"
    " folders"
)
SHARED = "other accounts or removable disks"

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_PROGRAMS = {
    "WHISPER": re.compile(r"/(?:[A-Za-z0-9._-]+/)*whisper-cli"),
    "FFMPEG": re.compile(r"/(?:[A-Za-z0-9._-]+/)*ffmpeg"),
}
_MODEL = re.compile(r"/(?:[A-Za-z0-9._-]+/)*ggml-[A-Za-z0-9._-]+\.bin")
# Folders that other accounts or removable disks can fill, in any case, since macOS file systems
# usually ignore it: macOS's /System/Volumes also reaches /private and /Users/Shared through its
# Data volume, every account can write to its /Library/Caches and /Library/AppStore, and its
# top-level dot folders such as /.vol, /.nofollow and /.resolve lead into any folder; Linux
# mounts removable disks under /media and /run/media and may share /run/lock and /run/shm. Unlike
# a program's path, an output folder can be such a folder itself, so the folder name may end the
# path.
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|tmp|private|var|dev|volumes|system/volumes|media|run/media|run/lock|run/shm"
    r"|users/shared|library/caches|library/appstore)(?:/|\Z)",
    re.IGNORECASE,
)
# Control (line breaks and tabs included), format, private-use, surrogate, unassigned and line or
# paragraph separator characters: the approval dialog does not reveal them.
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp"})
# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes. The approval dialog shows each argument in double
# quotes, one space apart, and shows these marks without a backslash, apart from the ASCII `"`,
# so two of them with only spaces between them can look like the end of one argument and the
# start of another.
QUOTE_MARKS = frozenset(
    chr(code)
    for code in (
        0x22, 0x27, 0xAB, 0xBB, 0x2018, 0x2019, 0x201A, 0x201B, 0x201C, 0x201D, 0x201E, 0x201F,
        0x2039, 0x203A, 0x2E42, 0x300C, 0x300D, 0x300E, 0x300F, 0x301D, 0x301E, 0x301F, 0xFE41,
        0xFE42, 0xFE43, 0xFE44, 0xFF02, 0xFF07, 0xFF62, 0xFF63, 0x02BA, 0x02BC, 0x02DD, 0x02EE,
        0x05F3, 0x05F4, 0x2032, 0x2033, 0x2035, 0x2036, 0x3003, 0x275B, 0x275C, 0x275D, 0x275E,
        0x1F676, 0x1F677, 0x1F678,
    )
)
# Characters that show as a gap between two quotation marks: any space, including a line or
# paragraph separator. An invisible format character neither shows nor ends the gap.
_GAP_SPACES = frozenset({"Zs", "Zl", "Zp"})

# Options the documented commands and the user's version checks use; any other option a document
# names outside fenced blocks is a mention that test_command_policy counts.
_ALLOWED_OPTIONS = frozenset(
    {*WHISPER_OPTIONS, *FFMPEG_OPTIONS, CHECK_OPTION, "--version", "-version"}
)
_PROGRAM_WORDS = frozenset({"whisper-cli", "ffmpeg", LS, "ls", "WHISPER", "FFMPEG"})
_SPAN = re.compile(r"`([^`]+)`")
_OPTION_MENTION = re.compile(r"(?<![\w-])(--?[A-Za-z][A-Za-z0-9_:-]*)(=[^\s`]*)?")
_PROGRAM_MENTION = re.compile(
    r"(?<![\w./-])("
    + "|".join(sorted(map(re.escape, FORBIDDEN_PROGRAMS), key=len, reverse=True))
    + r")(?![\w-])"
)


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_languages(text: str) -> list[str]:
    """The language tag of every opening fence, in order."""
    tags, inside = [], False
    for line in text.split("\n"):
        stripped = line.strip()
        if stripped.startswith("```"):
            if not inside:
                tags.append(stripped[3:])
            inside = not inside
    if inside:
        raise AssertionError("a fenced block is not closed")
    return tags


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def sh_lines(path: Path) -> list[str]:
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    level = heading.split()[0] + " "
    end = text.find("\n" + level, start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def quote_pair(text: str) -> str | None:
    """Return the first two quotation marks with only spaces between them, or None."""
    for start, mark in enumerate(text):
        if mark not in QUOTE_MARKS:
            continue
        end, spaced = start + 1, False
        while end < len(text):
            category = unicodedata.category(text[end])
            if category in _GAP_SPACES:
                spaced = True
            elif category != "Cf":
                break
            end += 1
        if spaced and end < len(text) and text[end] in QUOTE_MARKS:
            return text[start : end + 1]
    return None


def _dot_parts(path: str) -> bool:
    return bool({".", ".."} & set(path.split("/")))


def _check_not_shared(value: str) -> None:
    if _SHARED_FOLDER.match(value):
        raise AssertionError(f"no path lies in a folder that {SHARED} can fill: {value!r}")


def check_program(value: str, placeholder: str) -> None:
    """WHISPER or FFMPEG: the program's absolute path, or the documents' placeholder."""
    if value == placeholder:
        return
    if not _PROGRAMS[placeholder].fullmatch(value) or _dot_parts(value):
        raise AssertionError(f"{placeholder} must be the program's absolute path: {value!r}")
    _check_not_shared(value)


def check_model(value: str) -> None:
    if value == "MODEL":
        return
    if not _MODEL.fullmatch(value) or _dot_parts(value):
        raise AssertionError(f"MODEL must be an absolute path to a ggml-*.bin file: {value!r}")
    _check_not_shared(value)


def check_path(value: str, placeholder: str) -> None:
    """A recording, a folder or a new file: absolute, plain, visible and outside shared folders."""
    if value == placeholder:
        return
    if not value.startswith("/") or value == "/" or value.endswith("/") or "//" in value:
        raise AssertionError(f"{placeholder} must be an absolute path without '//': {value!r}")
    if _dot_parts(value):
        raise AssertionError(f"{placeholder} must not have a '.' or '..' part: {value!r}")
    hidden = [c for c in value if unicodedata.category(c) in _HIDDEN_CATEGORIES]
    if hidden:
        raise AssertionError(f"{placeholder} holds hidden characters {hidden!r}")
    if '"' in value:
        raise AssertionError(f"{placeholder} holds an ASCII double quote: {value!r}")
    pair = quote_pair(value)
    if pair is not None:
        raise AssertionError(f"{placeholder} holds the quote pair {pair!r}")
    _check_not_shared(value)


def check_language(value: str) -> None:
    if value != "LANGCODE" and value not in LANGUAGES:
        raise AssertionError(f"--language takes a code from whisper's table or auto: {value!r}")


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError."""
    arguments = tuple(arguments)
    if not arguments or len(arguments) > MAX_ARGUMENTS:
        raise AssertionError(f"a request has 1 to {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if not isinstance(argument, str):
            raise AssertionError(f"argument is not a string: {argument!r}")
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            raise AssertionError(f"argument over {MAX_ARGUMENT_BYTES} bytes in {arguments!r}")
        if _ENV_ASSIGNMENT.match(argument):
            raise AssertionError(f"environment assignment {argument!r} in {arguments!r}")
    program, rest = arguments[0], arguments[1:]
    if program == LS:
        return _classify_check(rest)
    if program == "FFMPEG" or program.endswith("/ffmpeg"):
        check_program(program, "FFMPEG")
        return _classify_convert(rest)
    if program == "WHISPER" or program.endswith("/whisper-cli"):
        check_program(program, "WHISPER")
        return _classify_transcribe(rest)
    raise AssertionError(f"request does not start with an allowed program: {arguments!r}")


def _classify_check(rest: tuple[str, ...]) -> str:
    if rest[:1] != (CHECK_OPTION,):
        raise AssertionError(f"/bin/ls takes exactly {CHECK_OPTION} first: {rest!r}")
    paths = rest[1:]
    if not 1 <= len(paths) <= MAX_CHECK_PATHS or len(set(paths)) != len(paths):
        raise AssertionError(f"/bin/ls checks 1 to {MAX_CHECK_PATHS} different paths: {rest!r}")
    order = [PATH_PLACEHOLDERS.index(path) for path in paths if path in PATH_PLACEHOLDERS]
    if order != sorted(order):
        raise AssertionError(f"paths come in the order {PATH_PLACEHOLDERS}: {rest!r}")
    for path in paths:
        if path not in PATH_PLACEHOLDERS:
            check_path(path, "PATH")
    return "check paths"


def _classify_convert(rest: tuple[str, ...]) -> str:
    head, tail = len(CONVERT_BEFORE_INPUT), len(CONVERT_AFTER_INPUT)
    if (
        len(rest) != head + tail + 2
        or rest[:head] != CONVERT_BEFORE_INPUT
        or rest[head + 1 : head + 1 + tail] != CONVERT_AFTER_INPUT
    ):
        raise AssertionError(f"ffmpeg takes exactly the documented options: {rest!r}")
    source, wav = rest[head], rest[-1]
    check_path(source, "INPUT")
    check_path(wav, "WAV")
    if wav != "WAV" and not wav.endswith(WAV_SUFFIX):
        raise AssertionError(f"WAV ends in {WAV_SUFFIX}: {wav!r}")
    if source == wav:
        raise AssertionError(f"ffmpeg never writes its input: {rest!r}")
    return "convert"


def _classify_transcribe(rest: tuple[str, ...]) -> str:
    if len(rest) < 4 or rest[0] != "--model" or rest[2] != "--language":
        raise AssertionError(f"whisper-cli starts with --model MODEL --language LANGCODE: {rest!r}")
    check_model(rest[1])
    check_language(rest[3])
    tail = rest[4:]
    if tail[:1] == ("--translate",):
        tail = tail[1:]
    match tail:
        case ("--duration", duration, output_format, "--output-file", outbase, "--file", audio):
            pass
        case _:
            raise AssertionError(f"tail is not the documented whisper-cli form: {rest!r}")
    if duration not in DURATIONS:
        raise AssertionError(f"--duration is 1 to {MAX_MINUTES} whole minutes in ms: {duration!r}")
    if output_format not in FORMATS:
        raise AssertionError(f"exactly one of {sorted(FORMATS)}: {output_format!r}")
    check_path(outbase, "OUTBASE")
    check_path(audio, "AUDIO")
    if audio != "AUDIO" and not audio.lower().endswith(DIRECT_EXTENSIONS):
        raise AssertionError(f"AUDIO is a file whisper-cli reads itself, or WAV: {audio!r}")
    if outbase + FORMATS[output_format] == audio:
        raise AssertionError(f"the transcript never replaces AUDIO: {rest!r}")
    return "transcribe"


def _names_program(span: str) -> bool:
    """A span about the skill's programs: an option, or a line of whisper-cli, ffmpeg or ls."""
    first = span.split()[0]
    return first.startswith("-") or first in _PROGRAM_WORDS


def _forbidden_options(text: str) -> list[str]:
    found = []
    for name, value in _OPTION_MENTION.findall(text):
        if name + value == "--name=value":
            continue  # how the documents name the form whisper-cli does not understand
        if name not in _ALLOWED_OPTIONS:
            found.append(name)
    return found


def forbidden_mentions(text: str) -> Counter:
    """Count the forbidden programs and options a document names outside fenced blocks.

    An option counts in a span about the skill's programs and anywhere in plain text; a forbidden
    program counts wherever it is named.
    """
    prose = _FENCE.sub("", text)
    spans = [normalized(span) for span in _SPAN.findall(prose)]
    plain = _SPAN.sub(" ~ ", prose)
    counted = Counter()
    for span in spans:
        if _names_program(span):
            counted.update(_forbidden_options(span))
        counted.update(_PROGRAM_MENTION.findall(span))
    counted.update(_forbidden_options(plain))
    counted.update(_PROGRAM_MENTION.findall(plain))
    return counted
