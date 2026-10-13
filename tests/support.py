"""Shared facts and parsers for the adobe-pdf policy tests (Core venv).

The constants here are the single test-side statement of the command policy.
Every document is checked against them, and TAILS must equal the script's own
parser table, so a change to the allowed commands has to change the script,
this file, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

from tests.script_support import load_script

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "adobe-pdf"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
SCRIPT = SKILL_DIR / "adobe_pdf.py"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.adobe_pdf"
SKILL_NAME = "adobe-pdf"
SKILL_FILES = ("SKILL.md", "adobe_pdf.py", "commands.md", "safety.md", "setup.md")
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

PREFIX = ("/usr/bin/python3", "-I", "-B", "SCRIPT")
COMMAND_WORDS = (
    "check",
    "inspect",
    "submit-properties",
    "submit-extract",
    "submit-compress",
    "status",
    "fetch",
    "show",
    "cleanup",
    "jobs",
)
_SUBMIT = (
    "--credentials=CREDENTIALS",
    "--region=REGION",
    "--input=PDF",
    "--sha256=SHA256",
    "--bytes=BYTES",
)
TAILS = {
    "check": ("check", "--credentials=CREDENTIALS", "--region=REGION"),
    "inspect": ("inspect", "--input=PDF"),
    "submit properties": (
        ("submit-properties",) + _SUBMIT + ("--page-level=PAGE_LEVEL", "--send-whole-pdf-to-adobe")
    ),
    "submit extract": (
        ("submit-extract",) + _SUBMIT + ("--elements=ELEMENTS", "--send-whole-pdf-to-adobe")
    ),
    "submit compress": (
        ("submit-compress",) + _SUBMIT + ("--level=LEVEL", "--send-whole-pdf-to-adobe")
    ),
    "status": ("status", "--credentials=CREDENTIALS", "--job=JOB_ID"),
    "fetch": ("fetch", "--credentials=CREDENTIALS", "--job=JOB_ID"),
    "show": ("show", "--job=JOB_ID", "--from=INDEX"),
    "cleanup": ("cleanup", "--credentials=CREDENTIALS", "--job=JOB_ID", "--assets=COUNT"),
    "jobs": ("jobs",),
}
REPEAT_OF = "--repeat-of=JOB_ID"
REFUSED_ENVIRONMENT = (
    "SSL_CERT_FILE",
    "SSL_CERT_DIR",
    "OPENSSL_CONF",
    "OPENSSL_ENGINES",
    "DEVELOPER_DIR",
    "LD_PRELOAD",
    "DYLD_INSERT_LIBRARIES",
)
CREDENTIAL_PATH = "~/.config/branespace-adobe-pdf/pdfservices-api-credentials.json"
# Every command the user runs in their own terminal, from setup.md and the README.
USER_TERMINAL_COMMANDS = (
    re.compile(re.escape("/usr/bin/python3 --version")),
    re.compile(re.escape("xcode-select --install")),
    re.compile(re.escape("mkdir -p -m 700 ~/.config/branespace-adobe-pdf")),
    re.compile(
        re.escape("mv ~/Downloads/pdfservices-api-credentials.json ~/.config/branespace-adobe-pdf/")
    ),
    re.compile(re.escape("chmod 600 " + CREDENTIAL_PATH)),
    re.compile(r"rm ~/Downloads/[A-Za-z0-9_-]+\.zip"),
    re.compile(
        re.escape(
            "/usr/bin/python3 -I -B skills/adobe-pdf/adobe_pdf.py check --credentials="
            + CREDENTIAL_PATH
            + " --region=us"
        )
    ),
    re.compile(re.escape("open ~/Library/Application\\ Support/Branespace/AdobePDF/results")),
    re.compile(re.escape("xdg-open ~/.local/share/branespace/adobepdf/results")),
)
# The developer verification lines, which only AGENTS.md carries.
AGENTS_COMMANDS = (
    re.compile(
        r'(PYTHONPATH="\$BRANESPACE_CORE" )?PYTHONDONTWRITEBYTECODE=1 '
        r'("\$BRANESPACE_CORE/\.venv/bin/python"|/usr/bin/python3) -B -m unittest discover'
        r" -s tests( -p 'test_script_\*\.py')? -t \."
    ),
    re.compile(r'"\$BRANESPACE_CORE/\.venv/bin/ruff" (check|format --check) --no-cache \.'),
)
# The README's Core lifecycle lines, which only the README carries.
CORE_LIFECYCLE = (
    re.compile(r"export BRANESPACE_(CORE|PLUGINS|HOME)=/absolute/path/to/[a-z_-]+"),
    re.compile(
        r'"\$BRANESPACE_CORE/\.venv/bin/branespace" plugins (install|enable|activate) '
        r'ai\.branespace\.skill\.adobe_pdf --home "\$BRANESPACE_HOME"'
        r'( --plugin-source-root "\$BRANESPACE_PLUGINS")?'
    ),
)
# Commands the Agent must never run. A backticked span outside fenced blocks that
# starts with one of them, or that names --repeat-of=, is a mention the inventory
# counts; SKILL.md's Forbidden section is exempt.
_FORBIDDEN_WORDS = (
    "cat|curl|sh|bash|zsh|/bin/sh|python3|security|ls|find|mdfind|base64|open|xdg-open|head"
    "|tail|less|more|xxd|strings|stat|cp|mv|rm|chmod|ln|wget|nc|ssh|scp|defaults|printenv|env"
)
_FORBIDDEN_SPAN = re.compile(rf"(?:(?:{_FORBIDDEN_WORDS})(?:\s.*)?|--repeat-of=.*)", re.DOTALL)

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`\n]+)`")
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_TURN_SCRIPT = re.compile(r"/inputs/skill-[0-9a-f]{32}/adobe_pdf\.py")
# Sample values for the documented placeholders, so the script's parser can check a tail.
SAMPLES = {
    "CREDENTIALS": "/Users/alex/.config/branespace-adobe-pdf/pdfservices-api-credentials.json",
    "REGION": "us",
    "PDF": "/Users/alex/Documents/report.pdf",
    "SHA256": "0" * 64,
    "BYTES": "2048",
    "PAGE_LEVEL": "false",
    "ELEMENTS": "text,tables",
    "LEVEL": "MEDIUM",
    "JOB_ID": "0123456789abcdef",
    "INDEX": "0",
    "COUNT": "2",
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def sh_lines(path: Path) -> list[str]:
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def prose(text: str) -> str:
    """Return the text with every fenced block removed."""
    return _FENCE.sub("", text)


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def normalized(text: str) -> str:
    return " ".join(text.split())


def forbidden_mentions(text: str) -> Counter:
    """Count backticked spans outside fenced blocks that name a forbidden command."""
    return Counter(span for span in _SPAN.findall(prose(text)) if _FORBIDDEN_SPAN.fullmatch(span))


def names_forbidden_command(line: str) -> bool:
    """True when a line of a fenced block starts with a forbidden command or names --repeat-of=."""
    return bool(_FORBIDDEN_SPAN.fullmatch(line.strip()))


def fence_inventory(text: str) -> Counter | None:
    """Count fenced blocks by tag, or return None when a fence line is not part of a block.

    Each check reads only the blocks it expects (json requests, sh terminal lines, text
    shapes), and prose() drops every block before the mention inventory, so a block with any
    other tag, no tag, or an indented fence would escape all of them.
    """
    tags = [language for language, _ in _FENCE.findall(text)]
    fences = sum(line.lstrip().startswith("```") for line in text.splitlines())
    return Counter(tags) if fences == 2 * len(tags) else None


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def classify(arguments: list[str] | tuple[str, ...], cwd: str = "WORK_DIR") -> str:
    """Return the command word of one documented request, or raise AssertionError.

    The prefix is checked here; the tail goes to the script's own parser, so the
    documents and the script cannot disagree about what is allowed.
    """
    arguments = tuple(arguments)
    if len(arguments) < 5 or arguments[:3] != PREFIX[:3]:
        raise AssertionError(f"request does not start with the fixed prefix: {arguments!r}")
    script = arguments[3]
    if script.startswith("-") or _ENV_ASSIGNMENT.match(script):
        raise AssertionError(f"the fifth item must be the script path: {arguments!r}")
    if cwd == "WORK_DIR":
        if script != "SCRIPT":
            raise AssertionError(f"documented requests use the SCRIPT placeholder: {script!r}")
    elif not cwd.endswith("/work") or not (
        script.startswith(cwd[: -len("/work")]) and _TURN_SCRIPT.fullmatch(script[len(cwd) - 5 :])
    ):
        raise AssertionError(f"script path is not in the Working directory's turn: {script!r}")
    module = load_script()
    tail = [
        name + "=" + SAMPLES[value] if value in SAMPLES and _ else argument
        for argument in arguments[4:]
        for name, _, value in [argument.partition("=")]
    ]
    try:
        command, _ = module._parse(tail)
    except module.Fail as failure:
        message = f"the script refuses the tail ({failure.error}): {arguments!r}"
        raise AssertionError(message) from None
    return command
