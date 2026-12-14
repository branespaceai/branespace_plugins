"""Shared facts, the script loaders and document parsers for the Zoom skill tests.

This module runs on Python 3.9 and imports nothing from Branespace Core, so the script tests can
use it under the macOS system interpreter too.
"""

from __future__ import annotations

import functools
import json
import re
import time
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "zoom"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"
SCRIPTS = {name: SKILL_DIR / ("zoom_" + name + ".py") for name in ("rest", "review", "write")}
MODULES = {
    name: SKILL_DIR / ("zoom_" + name + ".py") for name in ("model", "store", "fetch", "signin")
}

PLUGIN_ID, SKILL_NAME = "ai.branespace.skill.zoom", "zoom"
DISPLAY_NAME = "Meetings and recordings for Zoom"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})
SCRIPT_FILES = ("zoom_fetch.py", "zoom_model.py", "zoom_rest.py", "zoom_review.py")
SCRIPT_FILES += ("zoom_signin.py", "zoom_store.py", "zoom_write.py")
SKILL_FILES = ("SKILL.md", "commands.md", "safety.md", "setup.md") + SCRIPT_FILES
ENTRY_FILES = ("zoom_rest.py", "zoom_review.py", "zoom_write.py")
# README.md labels of the seven pinned digests.
DIGEST_LABELS = {"Rest": "zoom_rest.py", "Review": "zoom_review.py", "Write": "zoom_write.py"}
DIGEST_LABELS.update(Model="zoom_model.py", Store="zoom_store.py", Fetch="zoom_fetch.py")
DIGEST_LABELS["Sign-in"] = "zoom_signin.py"

# The command prefix every request uses, with its placeholder script.
PREFIX = ("/usr/bin/python3", "-I", "-S", "-B")
EXECUTABLE, WORK_DIR = "/usr/bin/env", "WORK_DIR"
# The tails SKILL.md lists per script, by name. commands.md shows each one as a full request.
REST_TAILS = {
    "check setup": ("check",),
    "host and access": ("whoami",),
    "hosted meetings": ("meetings",),
    "upcoming hosted meetings": ("meetings", "--type=upcoming"),
    "more meetings": ("meetings", "--next=NEXT"),
    "one meeting": ("meeting", "--meeting=MEETING_ID"),
    "past sessions of a meeting": ("sessions", "--meeting=MEETING_ID"),
    "recorded sessions in a window": ("recordings", "--from=YYYY-MM-DD", "--to=YYYY-MM-DD"),
    "more recorded sessions": ("recordings", "--next=NEXT"),
    "files of one session": ("files", "--session=SESSION_UUID"),
    "transcript of one session": ("transcript", "--session=SESSION_UUID", "--file=FILE_ID"),
    "transcript cue range": (
        "transcript",
        "--session=SESSION_UUID",
        "--file=FILE_ID",
        "--cues=N-M",
    ),
    "more transcript cues": ("transcript", "--next=NEXT"),
}
REVIEW_TAILS = {
    "review a new meeting": ("review-create", "--topic=TEXT", "--start=TIME", "--duration=MINUTES"),
    "review a new meeting with an agenda": (
        "review-create",
        "--topic=TEXT",
        "--agenda=TEXT",
        "--start=TIME",
        "--duration=MINUTES",
    ),
    "review a change": (
        "review-update",
        "--meeting=MEETING_ID",
        "--topic=TEXT",
        "--agenda=TEXT",
        "--start=TIME",
        "--duration=MINUTES",
    ),
    "write receipts": ("receipts",),
    "check one write": ("reconcile", "--receipt=RECEIPT_ID"),
}
WRITE_TAILS = {
    "create the agreed meeting": (
        "create",
        "--expect=STAMP",
        "--confirm=CODE",
        "--topic=TEXT",
        "--start=TIME",
        "--duration=MINUTES",
        "--timezone=ZONE",
    ),
    "create the agreed meeting with its agenda": (
        "create",
        "--expect=STAMP",
        "--confirm=CODE",
        "--topic=TEXT",
        "--agenda=TEXT",
        "--start=TIME",
        "--duration=MINUTES",
        "--timezone=ZONE",
    ),
    "apply the agreed change": (
        "update",
        "--meeting=MEETING_ID",
        "--expect=STAMP",
        "--confirm=CODE",
        "--topic=TEXT",
        "--agenda=TEXT",
        "--start=TIME",
        "--duration=MINUTES",
    ),
}
TAILS = {"zoom_rest.py": REST_TAILS, "zoom_review.py": REVIEW_TAILS, "zoom_write.py": WRITE_TAILS}
USER_WORDS = {"zoom_rest.py": ("sign-in",), "zoom_write.py": ("sign-in", "whoami", "resolve")}
# Values the tests put in place of the placeholders before parsing a request.
SAMPLES = {
    "MEETING_ID": "81234567890",
    "SESSION_UUID": "/ajXp112QmuoKj4854875==",
    "FILE_ID": "file-0001",
}
SAMPLES.update({"YYYY-MM-DD": None, "N-M": "1-50", "TEXT": "Planning review", "MINUTES": "30"})
SAMPLES.update(
    {"TIME": None, "STAMP": None, "CODE": "ABCDEFGHJK", "RECEIPT_ID": "0123456789abcdef"}
)
SAMPLES.update(N="3", ZONE="Europe/Bratislava")

# The README's one install sentence and the only place that names the Registry: since the
# owner's catalog rewrite of 2026-11-30 catalog.json carries no release status and names no
# Registry.
RELEASE_STATUS = (
    "Install a signed release through the [Branespace Registry]"
    "(https://registry.branespace.ai/plugins), or use a local source folder for development."
)
# Owner decision D4: the Zoom-specific statements, each in README.md and catalog.json.
D4_STATEMENTS = (
    "Each user creates their own internal or unpublished Zoom app in their own Zoom account;"
    " Branespace ships no app, client ID, secret or token.",
    "Zoom recordings and transcripts must never be used to train or test AI models; choose a model"
    " provider whose terms and settings exclude training on your inputs, or a local model.",
    "Nothing in this skill builds copies or databases of Zoom data: the scripts keep no meeting"
    " content, and transcript text goes only to the command's output.",
    "Consent from meeting participants is your responsibility.",
    "This skill works with Zoom. It is not made or endorsed by Zoom.",
    "Not yet run against a live Zoom account.",
)
# What the user-facing documents say about platforms.
PLATFORM_PHRASES = (
    "Core's computer resource runs on macOS, Linux and Windows",
    "on Windows a conversation may run only Windows PowerShell commands",
    "On Linux the skill is untested",
    "Core's Linux computer resource starts only where",
    "starts only where Branespace runs on a Python build it has verified",
)
# Platform claims that Core no longer bears out; no user-facing document may make them.
STALE_PLATFORM_PHRASES = (
    "container runtime",
    "No other Linux system has Core's computer resource",
    "the skill loads",
)

_SPAN = re.compile(r"`([^`\n]+)`")


def _exec(path, name):
    """Run one script's source as a module named name, without writing any bytecode."""
    module = types.ModuleType(name)
    module.__file__ = str(path)
    exec(compile(path.read_text(encoding="ascii"), str(path), "exec"), module.__dict__)
    return module


@functools.cache
def load(name):
    """zoom_rest, zoom_review or zoom_write; the script loads its own modules by path."""
    return _exec(SCRIPTS[name], "zoom_" + name)


def fresh(name):
    """A new, uncached instance of one entry script, for tests that patch module state."""
    return _exec(SCRIPTS[name], "zoom_" + name)


def read_text(path):
    return Path(path).read_text(encoding="utf-8")


def load_manifest():
    return json.loads(read_text(PLUGIN_JSON))


def fences(text):
    """[(info string, body)] of every fenced block, matched by fence length; a fence that is
    not closed raises ValueError."""
    blocks, opening, body = [], None, []
    for line in text.split("\n"):
        stripped = line.lstrip()
        ticks = len(stripped) - len(stripped.lstrip("`"))
        if opening is None and ticks >= 3:
            opening, body = (ticks, stripped[ticks:]), []
        elif opening is not None and ticks >= opening[0] and not stripped[ticks:].strip():
            blocks.append((opening[1], "\n".join(body) + "\n"))
            opening = None
        elif opening is not None:
            body.append(line)
    if opening is not None:
        raise ValueError("a fence is never closed")
    return blocks


def fenced_blocks(text, language):
    return [body for tag, body in fences(text) if tag == language]


def json_blocks(path):
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path):
    blocks = json_blocks(path)
    return [block for block in blocks if isinstance(block, dict) and "executable" in block]


def sh_lines(path):
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def prose(text):
    """The text with every fenced block removed."""
    kept, opening = [], None
    for line in text.split("\n"):
        stripped = line.lstrip()
        ticks = len(stripped) - len(stripped.lstrip("`"))
        if opening is None and ticks >= 3:
            opening = ticks
        elif opening is not None and ticks >= opening and not stripped[ticks:].strip():
            opening = None
        elif opening is None:
            kept.append(line)
    return "\n".join(kept)


def spans(text):
    return _SPAN.findall(prose(text))


def section(text, heading):
    start = text.index(heading + "\n")
    level = heading.split(" ", 1)[0]
    end = text.find("\n" + level + " ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def normalized(text):
    return " ".join(text.split())


def bullet_items(text):
    """The top-level "- " items of the first Markdown list, in second person."""
    items = []
    for line in text.splitlines():
        if line.startswith("- "):
            items.append(line[2:])
        elif items and line.startswith("  ") and line.strip():
            items[-1] += " " + line.strip()
        elif items and not line.strip():
            break
    pronouns = {"they": "you", "them": "you", "their": "your"}
    return [
        re.sub(r"\b(they|them|their)\b", lambda match: pronouns[match.group(1)], normalized(item))
        for item in items
    ]


def skill_files():
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def sample_next(command):
    """A --next value of the right shape for the command; only its signature is wrong."""
    head = "transcript-w" if command == "transcript" else command + "-2"
    return head + "." + "e30" + "A" * 40 + "." + "B" * 22


def substituted(arguments, now):
    """Replace documented placeholders with sample values the scripts' parsers accept."""
    command, result = arguments[0] if arguments else "", []
    day = time.strftime("%Y-%m-%d", time.gmtime(now))
    start = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now + 7 * 86400))
    stamp = ("h-" if command == "create" else "m-") + "0" * 32
    fill = dict(SAMPLES, **{"YYYY-MM-DD": day, "TIME": start, "STAMP": stamp})
    for argument in arguments:
        name, separator, value = argument.partition("=")
        value = sample_next(command) if value == "NEXT" else fill.get(value, value)
        result.append(name + separator + value if separator else argument)
    return result
