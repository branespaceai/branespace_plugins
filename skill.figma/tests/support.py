"""Shared facts, the script loader and document parsers for the Figma skill tests.

This module runs on Python 3.9 and imports nothing from Branespace Core, so the
script tests can use it under the macOS system interpreter too.
"""

from __future__ import annotations

import functools
import json
import re
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "figma"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
SCRIPT = SKILL_DIR / "figma_rest.py"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.figma"
SKILL_NAME = "figma"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})
SKILL_FILES = ("SKILL.md", "commands.md", "figma_rest.py", "safety.md", "setup.md")
SCRIPT_FILES = ("figma_rest.py",)

# The command prefix every request uses, with its placeholders.
PREFIX = ("PYTHON", "-I", "-S", "-B", "SCRIPT")
EXECUTABLE = "/usr/bin/env"
WORK_DIR = "WORK_DIR"
# The tails SKILL.md lists, by name. commands.md shows each one as a full request.
TAILS = {
    "check setup": ("check",),
    "who am I": ("whoami",),
    "file details from a link": ("meta", "--file=FIGMA_LINK"),
    "file details from a key": ("meta", "--file=KEY"),
    "pages and top-level frames": ("tree", "--file=KEY", "--version=VERSION"),
    "one frame or layer": ("node", "--file=KEY", "--version=VERSION", "--node=NODE_ID"),
    "version history": ("versions", "--file=KEY"),
    "older versions": ("versions", "--file=KEY", "--before=VERSION_ID"),
    "current comments": ("comments", "--file=KEY"),
    "render a frame": (
        "render",
        "--file=KEY",
        "--version=VERSION",
        "--node=NODE_ID",
        "--scale=1",
    ),
}
# Values the tests put in place of the placeholders before parsing a request.
SAMPLES = {
    "FIGMA_LINK": "https://www.figma.com/design/AbCdEf123456/Orbit?node-id=1-2",
    "NODE_ID": "1:2",
    "VERSION_ID": "2345678900",
    "N": "20",
}

# The README's one install sentence and the only place that names the Registry: since the
# owner's catalog rewrite of 2026-11-30 catalog.json carries no release status and names no
# Registry.
RELEASE_STATUS = (
    "Install a signed release through the [Branespace Registry]"
    "(https://registry.branespace.ai/plugins), or use a local source folder for development."
)
# What the user-facing documents say about platforms (owner update of 2026-10-01;
# Windows corrected 2026-12-05).
PLATFORM_PHRASES = (
    "Core's computer resource runs on macOS, Linux and Windows",
    "on Windows a conversation may run only Windows PowerShell commands",
    "in a test container",
)

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`\n]+)`")


@functools.cache
def load_script():
    """Load figma_rest.py as a module without importing it, so no bytecode is ever written."""
    module = types.ModuleType("figma_rest")
    module.__file__ = str(SCRIPT)
    exec(compile(SCRIPT.read_text(encoding="ascii"), str(SCRIPT), "exec"), module.__dict__)
    return module


def read_text(path):
    return Path(path).read_text(encoding="utf-8")


def load_manifest():
    return json.loads(read_text(PLUGIN_JSON))


def fenced_blocks(text, language):
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_tags(text):
    """Return the info string of every opening fence, indented or not, read line by line; a
    fence that is not closed by a bare ``` line raises ValueError."""
    tags, inside = [], False
    for line in text.splitlines():
        if not line.lstrip().startswith("```"):
            continue
        if inside and line.strip() != "```":
            raise ValueError("a fence closes with something other than a bare ``` line")
        if not inside:
            tags.append(line.lstrip()[3:])
        inside = not inside
    if inside:
        raise ValueError("a fence is never closed")
    return tags


def json_blocks(path):
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path):
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def sh_lines(path):
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def prose(text):
    """Return the text with every fenced block removed."""
    return _FENCE.sub("", text)


def spans(text):
    return _SPAN.findall(prose(text))


def section(text, heading):
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def normalized(text):
    return " ".join(text.split())


def bullet_items(text):
    """Return the top-level "- " items of the first Markdown list, in second person."""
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


def substituted(arguments):
    """Replace documented placeholders with sample values the script's parser accepts."""
    result = []
    for argument in arguments:
        name, separator, value = argument.partition("=")
        result.append(name + separator + SAMPLES.get(value, value) if separator else argument)
    return result
