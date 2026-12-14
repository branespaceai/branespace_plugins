"""Shared facts, the script loader and document parsers for the Shopify skill tests.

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
SKILL_DIR = ROOT / "skills" / "shopify"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
SCRIPT = SKILL_DIR / "shopify_admin.py"
MODEL = SKILL_DIR / "shopify_model.py"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.shopify"
SKILL_NAME = "shopify"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})
SCRIPT_FILES = ("shopify_admin.py", "shopify_model.py")
SKILL_FILES = ("SKILL.md", "commands.md", "safety.md", "setup.md") + SCRIPT_FILES

# The command prefix every request uses, with its one placeholder.
PREFIX = ("/usr/bin/python3", "-I", "-S", "-B", "SCRIPT")
EXECUTABLE = "/usr/bin/env"
WORK_DIR = "WORK_DIR"
# The tails SKILL.md lists, by name. commands.md shows each one as a full request.
TAILS = {
    "check setup": ("check", "--shop=SHOP"),
    "shop and access": ("whoami", "--shop=SHOP"),
    "products": ("products", "--shop=SHOP"),
    "products by title": ("products", "--shop=SHOP", "--search=TEXT"),
    "more products": ("products", "--shop=SHOP", "--next=NEXT"),
    "one product": ("product", "--shop=SHOP", "--product=PRODUCT_ID"),
    "more variants": ("product", "--shop=SHOP", "--next=NEXT"),
    "collections": ("collections", "--shop=SHOP"),
    "more collections": ("collections", "--shop=SHOP", "--next=NEXT"),
    "one collection": ("collection", "--shop=SHOP", "--collection=COLLECTION_ID"),
    "more collection products": ("collection", "--shop=SHOP", "--next=NEXT"),
    "inventory of a variant": ("inventory", "--shop=SHOP", "--variant=VARIANT_ID"),
    "more inventory levels": ("inventory", "--shop=SHOP", "--next=NEXT"),
    "recent orders": ("orders", "--shop=SHOP"),
    "more orders": ("orders", "--shop=SHOP", "--next=NEXT"),
    "one order": ("order", "--shop=SHOP", "--order=ORDER_ID"),
    "more line items": ("order", "--shop=SHOP", "--next=NEXT"),
}
# Values the tests put in place of the placeholders before parsing a request.
SAMPLES = {
    "SHOP": "acme-store.myshopify.com",
    "TEXT": 'Linen "summer" shirt',
    "PRODUCT_ID": "gid://shopify/Product/1001",
    "COLLECTION_ID": "gid://shopify/Collection/2002",
    "VARIANT_ID": "gid://shopify/ProductVariant/3003",
    "ORDER_ID": "gid://shopify/Order/4004",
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

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`\n]+)`")


@functools.cache
def load_script():
    """Load shopify_admin.py as a module without importing it, so no bytecode is ever written;
    the script itself loads shopify_model.py by its path, as MODEL."""
    module = types.ModuleType("shopify_admin")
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
    """Return the info string of every opening fence, indented or not, read line by line; a fence
    that is not closed by a bare ``` line raises ValueError."""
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
