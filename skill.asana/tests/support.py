"""Shared facts, the script loader and document parsers for the Asana skill tests.

This module runs on Python 3.9 and imports nothing from Branespace Core, so the script tests can
use it under the macOS system interpreter too.
"""

from __future__ import annotations

import functools
import json
import re
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "asana"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
SCRIPT = SKILL_DIR / "asana_rest.py"
MODEL = SKILL_DIR / "asana_model.py"
FETCH = SKILL_DIR / "asana_fetch.py"
SIGNIN = SKILL_DIR / "asana_signin.py"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.asana"
SKILL_NAME = "asana"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})
SCRIPT_FILES = ("asana_rest.py", "asana_model.py", "asana_fetch.py", "asana_signin.py")
SKILL_FILES = ("SKILL.md", "commands.md", "safety.md", "setup.md") + SCRIPT_FILES
# The README labels of the four pinned digests, with the file each one pins.
DIGEST_LINES = (
    ("Script SHA-256: ", SCRIPT),
    ("Model SHA-256: ", MODEL),
    ("Fetch SHA-256: ", FETCH),
    ("Sign-in SHA-256: ", SIGNIN),
)

# The command prefix every request uses, with its one placeholder.
PREFIX = ("/usr/bin/python3", "-I", "-S", "-B", "SCRIPT")
EXECUTABLE = "/usr/bin/env"
WORK_DIR = "WORK_DIR"
# The tails SKILL.md lists, by name. commands.md shows each one as a full request. sign-in is not
# among them: it is the user's, in their own terminal.
TAILS = {
    "check setup": ("check",),
    "who am I": ("whoami",),
    "workspaces": ("workspaces",),
    "more workspaces": ("workspaces", "--next=NEXT"),
    "projects in a workspace": ("projects", "--workspace=WORKSPACE_GID"),
    "more projects": ("projects", "--next=NEXT"),
    "one project": ("project", "--project=PROJECT_GID"),
    "sections of a project": ("sections", "--project=PROJECT_GID"),
    "more sections": ("sections", "--next=NEXT"),
    "tasks of a project": ("tasks", "--project=PROJECT_GID"),
    "open tasks of a project": ("tasks", "--project=PROJECT_GID", "--filter=incomplete"),
    "more tasks": ("tasks", "--next=NEXT"),
    "one task": ("task", "--task=TASK_GID"),
    "subtasks of a task": ("subtasks", "--task=TASK_GID"),
    "more subtasks": ("subtasks", "--next=NEXT"),
    "comments and activity": ("stories", "--task=TASK_GID"),
    "newest comments and activity": ("stories", "--task=TASK_GID", "--order=newest"),
    "comments only": ("stories", "--task=TASK_GID", "--kind=comments"),
    "newest comments only": ("stories", "--task=TASK_GID", "--kind=comments", "--order=newest"),
    "more stories": ("stories", "--next=NEXT"),
    "attachments of a task": ("attachments", "--task=TASK_GID"),
    "more attachments": ("attachments", "--next=NEXT"),
    "text of a native attachment": (
        "attachment-text",
        "--task=TASK_GID",
        "--attachment=ATTACHMENT_GID",
    ),
}
# Values the tests put in place of the placeholders before parsing a request.
SAMPLES = {
    "WORKSPACE_GID": "1100000000000001",
    "PROJECT_GID": "1200000000000002",
    "TASK_GID": "1300000000000003",
    "ATTACHMENT_GID": "1400000000000004",
    "N": "3",
}

# The README's one install sentence and the only place that names the Registry: since the
# owner's catalog rewrite of 2026-11-30 catalog.json carries no release status and names no
# Registry.
RELEASE_STATUS = (
    "Install a signed release through the [Branespace Registry]"
    "(https://registry.branespace.ai/plugins), or use a local source folder for development."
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

_FENCE = re.compile(r"^```([a-z ]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`\n]+)`")


@functools.cache
def load_script():
    """Load asana_rest.py as a module without importing it, so no bytecode is ever written; the
    script itself loads asana_model.py by its path, as MODEL."""
    module = types.ModuleType("asana_rest")
    module.__file__ = str(SCRIPT)
    exec(compile(SCRIPT.read_text(encoding="ascii"), str(SCRIPT), "exec"), module.__dict__)
    return module


def load_module(path):
    """Load one of the command modules the way the script does, fresh each time."""
    module = types.ModuleType(path.stem)
    module.__file__ = str(path)
    exec(compile(path.read_text(encoding="ascii"), str(path), "exec"), module.__dict__)
    return module


def read_text(path):
    return Path(path).read_text(encoding="utf-8")


def load_manifest():
    return json.loads(read_text(PLUGIN_JSON))


def fenced_blocks(text, language):
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_tags(text):
    """Return the info string of every opening fence, indented or not, read line by line; a fence
    that is not closed by a bare fence line of the same length raises ValueError."""
    tags, fence = [], None
    for line in text.splitlines():
        stripped = line.lstrip()
        if not stripped.startswith("```"):
            continue
        ticks = len(stripped) - len(stripped.lstrip("`"))
        if fence is not None:
            if stripped != "`" * fence:
                raise ValueError("a fence closes with something other than its bare fence line")
            fence = None
            continue
        tags.append(stripped[ticks:])
        fence = ticks
    if fence is not None:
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
    level = heading.split(" ", 1)[0]
    end = text.find("\n" + level + " ", start + len(heading))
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


def sample_next(command):
    """A --next value of the right shape for the command; only its signature is wrong."""
    return command + "-2." + "e30" + "A" * 40 + "." + "B" * 22


def substituted(arguments):
    """Replace documented placeholders with sample values the script's parser accepts."""
    command, result = arguments[0] if arguments else "", []
    for argument in arguments:
        name, separator, value = argument.partition("=")
        if separator and value == "NEXT":
            value = sample_next(command)
        result.append(name + separator + SAMPLES.get(value, value) if separator else argument)
    return result
