"""Shared facts and parsers for the local PDF skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands
has to change this file, the documents and AGENTS.md together.

Non-ASCII characters are built with chr(), so that this file stays printable ASCII.
"""

from __future__ import annotations

import json
import posixpath
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "pdf-local"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.pdf_local"
SKILL_NAME = "pdf-local"
DISPLAY_NAME = "Local PDF tools (Poppler, qpdf, Ghostscript)"
VERSION = "0.1.0"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# Core's computer execution limits under ADR-122 (resource_primitives.py).
MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192

LS = "/bin/ls"
CHECK_OPTION = "-ld"
MAX_CHECK_PATHS = 3
HEAD = "/usr/bin/head"
HEADER_BYTES = "5"
ID = "/usr/bin/id"
ACCOUNT_OPTION = "-un"
# Placeholder -> the program's file name, as Poppler, qpdf and Ghostscript install it.
PROGRAMS = {
    "PDFINFO": "pdfinfo",
    "PDFFONTS": "pdffonts",
    "PDFIMAGES": "pdfimages",
    "PDFTOTEXT": "pdftotext",
    "QPDF": "qpdf",
    "GS": "gs",
}
SHOW_PAGES = 3
LIST_PAGES = 20
GS_MINIMUM = "10.08.0"
PRESETS = ("prepress", "printer", "ebook", "screen")
DEFAULT_PRESET = "prepress"
TEXT_OPTIONS = ("-enc", "UTF-8")
LAYOUT = "-layout"
QPDF_COMPRESS = ("--object-streams=generate", "--recompress-flate", "--compression-level=9")
GS_BEFORE = ("-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE=pdfwrite")
GS_ROTATE = "-dAutoRotatePages=/None"
GS_OUTPUT = "-sOutputFile="
LOSSLESS_SUFFIX = ".lossless.pdf"
TEXT_SUFFIX = ".txt"

# The forms of SKILL.md's Allowed commands, as arguments after /usr/bin/env.
FORMS = {
    "properties": ("PDFINFO", "-isodates", "INPUT"),
    "page sizes": ("PDFINFO", "-f", "FIRST", "-l", "LAST", "INPUT"),
    "fonts": ("PDFFONTS", "-f", "FIRST", "-l", "LAST", "INPUT"),
    "images": ("PDFIMAGES", "-list", "-f", "FIRST", "-l", "LAST", "INPUT"),
    "structure": ("QPDF", "--check", "INPUT"),
    "show text": ("PDFTOTEXT", *TEXT_OPTIONS, "-f", "FIRST", "-l", "LAST", "INPUT", "-"),
    "check account": (ID, ACCOUNT_OPTION),
    "check paths": (LS, CHECK_OPTION, "INPUT", "OUT_DIR", "NEWFILE"),
    "extract text": ("PDFTOTEXT", *TEXT_OPTIONS, "-f", "FIRST", "-l", "LAST", "INPUT", "TEXTFILE"),
    "compress losslessly": ("QPDF", *QPDF_COMPRESS, "INPUT", "LOSSLESS"),
    "check Ghostscript": ("GS", "--version"),
    "check header": (HEAD, "-c", HEADER_BYTES, "INPUT"),
    "compress with Ghostscript": (
        "GS", *GS_BEFORE, f"-dPDFSETTINGS=/{DEFAULT_PRESET}", GS_ROTATE, GS_OUTPUT + "GSFILE",
        "INPUT",
    ),
}
WRITES = ("extract text", "compress losslessly", "compress with Ghostscript")
_NEW_FILE_SUFFIXES = (TEXT_SUFFIX, LOSSLESS_SUFFIX, *(f".{preset}.pdf" for preset in PRESETS))
CHECK_AFTER = (LS, CHECK_OPTION, "NEWFILE")
PATH_PLACEHOLDERS = ("INPUT", "OUT_DIR", "NEWFILE", "TEXTFILE", "LOSSLESS", "GSFILE")
NEW_FILE_PLACEHOLDERS = frozenset({"NEWFILE", "TEXTFILE", "LOSSLESS", "GSFILE"})

# Poppler's other programs (Debian sid's poppler-utils file list), Ghostscript's scripts,
# qpdf's helpers and OCR programs: none of them may be suggested outside the places that forbid
# or explain them.
FORBIDDEN_PROGRAMS = frozenset(
    {
        "pdfattach", "pdfdetach", "pdfseparate", "pdfsig", "pdftocairo", "pdftohtml",
        "pdftoppm", "pdftops", "pdfunite", "ps2pdf", "pdf2ps", "ps2ps", "eps2eps", "gsx",
        "gsnd", "fix-qdf", "zlib-flate", "tesseract", "ocrmypdf",
    }
)

# The only lines the user runs during setup, in README.md and setup.md.
USER_TERMINAL_LINES = frozenset(
    {
        "brew install poppler qpdf",
        "sudo apt install poppler-utils qpdf",
        "sudo dnf install poppler-utils qpdf",
        "brew install ghostscript",
        "sudo apt install ghostscript",
        "sudo dnf install ghostscript",
        "pdfinfo -v",
        "qpdf --version",
        "gs --version",
        "pdfinfo DOCUMENT.pdf",
        "command -v pdfinfo",
        "command -v qpdf",
        "command -v gs",
    }
)
PACKAGE_LINES = frozenset(line for line in USER_TERMINAL_LINES if line.startswith("sudo "))
# README.md only: the plugin lifecycle of Core's development guide.
_ROOTS = '--plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"'
LIFECYCLE_LINES = frozenset(
    {
        f'branespace plugins install {PLUGIN_ID} --home "$BRANESPACE_DEV_HOME" {_ROOTS}',
        f'branespace plugins enable {PLUGIN_ID} --home "$BRANESPACE_DEV_HOME"',
        f'branespace plugins activate {PLUGIN_ID} --home "$BRANESPACE_DEV_HOME" {_ROOTS}',
    }
)

FOLDERS = (
    "`/tmp`, `/private`, `/var`, `/dev`, `/proc`, `/mnt`, `/Volumes`, `/System/Volumes`,"
    " `/Network`, `/net`, `/media`, `/run/media`, `/run/lock`, `/run/shm`, `/Users/Shared`,"
    " `/Library/Caches`, `/Library/AppStore` or a top-level folder whose name starts with a dot"
)
SHARED = "other accounts or removable disks"
CORE_WORKSPACES = "agent-session-workspaces"

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_PAGE = re.compile(r"[1-9][0-9]{0,5}")
_PRESET_SETTING = re.compile(r"-dPDFSETTINGS=/(" + "|".join(PRESETS) + r")")
# Folders that other accounts, other computers or removable disks can fill, in any case, since
# macOS file systems usually ignore it: macOS's /System/Volumes also reaches /private and
# /Users/Shared through its Data volume, every account can write to its /Library/Caches and
# /Library/AppStore, its automounter puts network shares under /Network and /net, and its top-level
# dot folders such as /.vol, /.nofollow and /.resolve lead into any folder; Linux mounts removable
# disks under /media and /run/media and other disks under /mnt (WSL mounts Windows drives there),
# may share /run/lock and /run/shm, and its /proc leads into any folder through links such as
# /proc/self/root and /proc/self/cwd. An output folder can be such a folder itself, so the folder
# name may end the path.
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|tmp|private|var|dev|proc|mnt|volumes|system/volumes|network|net|media"
    r"|run/media|run/lock|run/shm|users/shared|library/caches|library/appstore)(?:/|\Z)",
    re.IGNORECASE,
)
# Core's per-turn operation workspaces (sessions/context/operation_workspace.py): Branespace's
# own folders, whose contents Core checks, in any letter case.
_CORE_WORKSPACE = re.compile(r"(?:\A|/)agent-session-workspaces(?:/|\Z)", re.IGNORECASE)
# Control (line breaks and tabs included), format, private-use, surrogate, unassigned and line or
# paragraph separator characters: the approval dialog does not reveal them.
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp"})
# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes. The approval dialog shows each argument in double
# quotes, one space apart, so two of them with only spaces between them can look like the end of
# one argument and the start of another.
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
_GAP_SPACES = frozenset({"Zs", "Zl", "Zp"})

# Options the documented commands and the user's version checks use. A mention with a value is
# allowed only as one of the exact tokens; a bare name only as one of the names.
_ALLOWED_TOKENS = frozenset(
    {
        "-sDEVICE=pdfwrite", GS_ROTATE, "--object-streams=generate", "--compression-level=9",
        GS_OUTPUT + "GSFILE", *(f"-dPDFSETTINGS=/{preset}" for preset in PRESETS),
    }
)
_ALLOWED_NAMES = frozenset(
    {
        "-isodates", "-f", "-l", "-list", "--check", "-enc", LAYOUT, CHECK_OPTION, "-c", ACCOUNT_OPTION,
        "--version", "-v", "-dSAFER", "-dBATCH", "-dNOPAUSE", "-sDEVICE", "-dPDFSETTINGS",
        "-dAutoRotatePages", "-sOutputFile", "--object-streams", "--recompress-flate",
        "--compression-level",
    }
)
_PROGRAM_WORDS = frozenset({*PROGRAMS, *PROGRAMS.values(), LS, HEAD, ID, "ls", "head", "id"})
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


def _check_location(value: str) -> None:
    if _SHARED_FOLDER.match(value):
        raise AssertionError(f"no path lies in a folder that {SHARED} can fill: {value!r}")
    if _CORE_WORKSPACE.search(value):
        raise AssertionError(f"no path lies in Branespace's {CORE_WORKSPACES}: {value!r}")


def check_program(value: str, placeholder: str) -> None:
    """A program: its absolute path with ASCII folder names, or the documents' placeholder."""
    if value == placeholder:
        return
    name = re.escape(PROGRAMS[placeholder])
    if not re.fullmatch(r"/(?:[A-Za-z0-9._-]+/)*" + name, value) or _dot_parts(value):
        raise AssertionError(f"{placeholder} must be the program's absolute path: {value!r}")
    _check_location(value)


def check_path(value: str, placeholder: str) -> None:
    """A PDF, a folder or a new file: absolute, plain, visible and outside refused folders."""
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
    if "%" in value:
        raise AssertionError(f"{placeholder} holds '%', a Ghostscript template: {value!r}")
    _check_location(value)


def check_pdf(value: str) -> None:
    check_path(value, "INPUT")
    if value != "INPUT" and not value.lower().endswith(".pdf"):
        raise AssertionError(f"INPUT is a file whose name ends in .pdf: {value!r}")


def _check_new_file(value: str, placeholder: str, suffix: str, source: str) -> None:
    check_path(value, placeholder)
    if value == placeholder:
        return
    if not value.endswith(suffix):
        raise AssertionError(f"{placeholder} ends in {suffix}: {value!r}")
    # macOS file systems usually ignore letter case, so a case variant is the same file.
    if value.lower() == source.lower():
        raise AssertionError(f"{placeholder} never replaces the PDF: {value!r}")


def _check_pages(first: str, last: str, limit: int | None) -> None:
    if (first, last) == ("FIRST", "LAST"):
        return
    if not (_PAGE.fullmatch(first) and _PAGE.fullmatch(last)):
        raise AssertionError(f"pages are decimal numbers from 1: {first!r}, {last!r}")
    if int(first) > int(last):
        raise AssertionError(f"FIRST comes before LAST: {first!r}, {last!r}")
    if limit is not None and int(last) - int(first) + 1 > limit:
        raise AssertionError(f"at most {limit} pages per command: {first!r} to {last!r}")


def _program_placeholder(program: str) -> str:
    if program in PROGRAMS:
        return program
    for placeholder, name in PROGRAMS.items():
        if program.endswith("/" + name):
            check_program(program, placeholder)
            return placeholder
    raise AssertionError(f"request does not start with an allowed program: {program!r}")


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the name of the documented form a request uses, or raise AssertionError."""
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
    if program == ID:
        if rest != (ACCOUNT_OPTION,):
            raise AssertionError(f"/usr/bin/id takes exactly {ACCOUNT_OPTION}: {rest!r}")
        return "check account"
    if program == LS:
        return _classify_check(rest)
    if program == HEAD:
        if len(rest) != 3 or rest[:2] != ("-c", HEADER_BYTES):
            raise AssertionError(f"/usr/bin/head takes exactly -c 5 and the PDF: {rest!r}")
        check_pdf(rest[2])
        return "check header"
    placeholder = _program_placeholder(program)
    if placeholder == "PDFINFO":
        return _classify_pdfinfo(rest)
    if placeholder in ("PDFFONTS", "PDFIMAGES"):
        return _classify_listing(placeholder, rest)
    if placeholder == "PDFTOTEXT":
        return _classify_text(rest)
    if placeholder == "QPDF":
        return _classify_qpdf(rest)
    return _classify_gs(rest)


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
    if len(paths) == MAX_CHECK_PATHS and not set(paths) & set(PATH_PLACEHOLDERS):
        # INPUT, OUT_DIR and NEWFILE: the new file lies directly in the folder that is checked.
        source, folder, target = paths
        check_pdf(source)
        if posixpath.dirname(target) != folder:
            raise AssertionError(f"NEWFILE lies directly in OUT_DIR: {rest!r}")
        if not target.endswith(_NEW_FILE_SUFFIXES) or target.lower() == source.lower():
            raise AssertionError(f"NEWFILE is a new text file or copy: {rest!r}")
    return "check paths"


def _classify_pdfinfo(rest: tuple[str, ...]) -> str:
    match rest:
        case ("-isodates", source):
            check_pdf(source)
            return "properties"
        case ("-f", first, "-l", last, source):
            _check_pages(first, last, LIST_PAGES)
            check_pdf(source)
            return "page sizes"
    raise AssertionError(f"pdfinfo takes -isodates, or -f and -l, and the PDF: {rest!r}")


def _classify_listing(placeholder: str, rest: tuple[str, ...]) -> str:
    head = ("-list",) if placeholder == "PDFIMAGES" else ()
    match rest[len(head) :]:
        case ("-f", first, "-l", last, source) if rest[: len(head)] == head:
            _check_pages(first, last, LIST_PAGES)
            check_pdf(source)
            return "images" if head else "fonts"
    raise AssertionError(f"{placeholder} takes exactly the documented options: {rest!r}")


def _classify_text(rest: tuple[str, ...]) -> str:
    if rest[:2] != TEXT_OPTIONS:
        raise AssertionError(f"pdftotext starts with -enc UTF-8: {rest!r}")
    tail = rest[2:]
    if tail[:1] == (LAYOUT,):
        tail = tail[1:]
    match tail:
        case ("-f", first, "-l", last, source, "-"):
            _check_pages(first, last, SHOW_PAGES)
            check_pdf(source)
            return "show text"
        case ("-f", first, "-l", last, source, target):
            _check_pages(first, last, None)
            check_pdf(source)
            _check_new_file(target, "TEXTFILE", TEXT_SUFFIX, source)
            return "extract text"
    raise AssertionError(f"pdftotext takes exactly the documented options: {rest!r}")


def _classify_qpdf(rest: tuple[str, ...]) -> str:
    if len(rest) == 2 and rest[0] == "--check":
        check_pdf(rest[1])
        return "structure"
    head = len(QPDF_COMPRESS)
    if len(rest) == head + 2 and rest[:head] == QPDF_COMPRESS:
        source, target = rest[head:]
        check_pdf(source)
        _check_new_file(target, "LOSSLESS", LOSSLESS_SUFFIX, source)
        return "compress losslessly"
    raise AssertionError(f"qpdf takes exactly the documented options: {rest!r}")


def _classify_gs(rest: tuple[str, ...]) -> str:
    if rest == ("--version",):
        return "check Ghostscript"
    head = len(GS_BEFORE)
    if len(rest) != head + 4 or rest[:head] != GS_BEFORE or rest[head + 1] != GS_ROTATE:
        raise AssertionError(f"gs takes exactly the documented options: {rest!r}")
    setting = _PRESET_SETTING.fullmatch(rest[head])
    if setting is None:
        raise AssertionError(f"the preset is one of {PRESETS}: {rest[head]!r}")
    output, source = rest[head + 2], rest[head + 3]
    if not output.startswith(GS_OUTPUT):
        raise AssertionError(f"gs names its output with {GS_OUTPUT}: {rest!r}")
    check_pdf(source)
    _check_new_file(output[len(GS_OUTPUT) :], "GSFILE", f".{setting.group(1)}.pdf", source)
    return "compress with Ghostscript"


def out_dir_allows_writes(line: str, account: str) -> bool:
    """Whether a `/bin/ls -ld` line shows a folder that the account owns and nobody else can write.

    The fields are the mode, the number of links, the owner, the group, the size, the date and the
    path. The mode's 6th and 9th characters are `w` when the group or other accounts may write; a
    `+`, `@` or `.` after the mode marks an access control list, extended attributes or a security
    context, which this check does not read.
    """
    fields = line.split()
    if len(fields) < 9 or len(fields[0]) < 10:
        return False
    mode, owner = fields[0], fields[2]
    return mode[0] == "d" and mode[5] != "w" and mode[8] != "w" and owner == account


def version_allowed(printed: str) -> bool:
    """Whether a `gs --version` line names Ghostscript 10.08.0 or later, as SKILL.md compares."""
    match = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)\n?", printed)
    if match is None:
        return False
    minimum = tuple(int(part) for part in GS_MINIMUM.split("."))
    return tuple(int(part) for part in match.groups()) >= minimum


def _names_program(span: str) -> bool:
    """A span about the skill's programs: an option, or a line of one of its programs."""
    first = span.split()[0]
    return first.startswith("-") or first in _PROGRAM_WORDS


def _forbidden_options(text: str) -> list[str]:
    found = []
    for name, value in _OPTION_MENTION.findall(text):
        if value in ("", "="):
            if name not in _ALLOWED_NAMES:
                found.append(name)
        elif name + value not in _ALLOWED_TOKENS:
            found.append(name + value)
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
