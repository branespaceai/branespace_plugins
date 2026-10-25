"""Shared facts and parsers for the Canva skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands,
tools or argument keys has to change this file, the documents and AGENTS.md
together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "canva"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

# Every document the tests read for command forms, fences and wording.
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.canva"
SKILL_NAME = "canva"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The server's name in the user's config file. mcporter keeps one stored sign-in per server name
# and address, so the name must be one no general mcporter setup uses (never plain "canva").
SERVER = "brane-canva-read"
# The Canva tools the skill may call, in the order every document lists them.
TOOL_NAMES = (
    "search-designs",
    "get-design",
    "get-design-pages",
    "get-design-content",
    "get-presenter-notes",
    "get-export-formats",
    "search-folders",
    "list-folder-items",
    "list-comments",
    "list-replies",
    "get-assets",
    "export-design",
)
EXPORT_TOOL = "export-design"

# The argument object SKILL.md's map shows for each tool.
SHOWN_ARGS = {
    "search-designs": {"user_intent": "INTENT", "query": "QUERY", "limit": 10},
    "get-design": {"user_intent": "INTENT", "design_id": "DESIGN_ID"},
    "get-design-pages": {"user_intent": "INTENT", "design_id": "DESIGN_ID", "limit": 25},
    "get-design-content": {
        "user_intent": "INTENT",
        "design_id": "DESIGN_ID",
        "content_types": ["richtexts"],
    },
    "get-presenter-notes": {"user_intent": "INTENT", "design_id": "DESIGN_ID"},
    "get-export-formats": {"user_intent": "INTENT", "design_id": "DESIGN_ID"},
    "search-folders": {"user_intent": "INTENT", "query": "QUERY", "limit": 10},
    "list-folder-items": {"user_intent": "INTENT", "folder_id": "FOLDER_ID"},
    "list-comments": {"user_intent": "INTENT", "design_id": "DESIGN_ID", "limit": 10},
    "list-replies": {
        "user_intent": "INTENT",
        "design_id": "DESIGN_ID",
        "comment_id": "COMMENT_ID",
        "limit": 10,
    },
    "get-assets": {"user_intent": "INTENT", "asset_ids": ["ASSET_ID"]},
    "export-design": {"user_intent": "INTENT", "design_id": "DESIGN_ID", "format": {"type": "FORMAT"}},
}
REQUIRED_KEYS = {
    "search-designs": frozenset({"user_intent"}),
    "get-design": frozenset({"user_intent", "design_id"}),
    "get-design-pages": frozenset({"user_intent", "design_id"}),
    "get-design-content": frozenset({"user_intent", "design_id", "content_types"}),
    "get-presenter-notes": frozenset({"user_intent", "design_id"}),
    "get-export-formats": frozenset({"user_intent", "design_id"}),
    "search-folders": frozenset({"user_intent"}),
    "list-folder-items": frozenset({"user_intent", "folder_id"}),
    "list-comments": frozenset({"user_intent", "design_id"}),
    "list-replies": frozenset({"user_intent", "design_id", "comment_id"}),
    "get-assets": frozenset({"user_intent", "asset_ids"}),
    "export-design": frozenset({"user_intent", "design_id", "format"}),
}
OPTIONAL_KEYS = {
    "search-designs": frozenset({"query", "sort_by", "ownership", "limit", "continuation"}),
    "get-design": frozenset(),
    "get-design-pages": frozenset({"limit", "offset"}),
    "get-design-content": frozenset({"pages"}),
    "get-presenter-notes": frozenset({"pages"}),
    "get-export-formats": frozenset(),
    "search-folders": frozenset({"query", "ownership", "limit", "continuation"}),
    "list-folder-items": frozenset({"continuation"}),
    "list-comments": frozenset({"limit", "continuation"}),
    "list-replies": frozenset({"limit", "continuation"}),
    "get-assets": frozenset(),
    "export-design": frozenset(),
}
FORMAT_REQUIRED = frozenset({"type"})
FORMAT_OPTIONAL = frozenset({"pages"})

CHECK_TAIL = ("list", SERVER, "--json", "--no-oauth")
CALL_TAIL = ("call", f"{SERVER}.TOOL", "--args", "ARGS", "--output", "json", "--no-oauth")
TAILS = {"check": CHECK_TAIL, "call": CALL_TAIL}
CHECK_LABEL = "check"
CALL_LABEL = "call"

SORT_BY = frozenset(
    {"relevance", "modified_descending", "modified_ascending", "title_descending", "title_ascending"}
)
OWNERSHIP = frozenset({"any", "owned", "shared"})
MAX_LIMIT = 25
MAX_PAGES = 100
MAX_ASSETS = 10
MAX_TEXT = 255
MAX_ARGUMENT_BYTES = 8192

# The config file the user writes, stated identically in README.md and setup.md.
REQUESTED_SCOPE = (
    "profile:read design:meta:read design:content:read folder:read comment:read asset:read"
)
REDIRECT_URL = "http://127.0.0.1:41733/callback"
CONFIG_FILE = {
    "mcpServers": {
        SERVER: {
            "baseUrl": "https://mcp.canva.com/mcp",
            "auth": "oauth",
            "oauthRequestedScope": REQUESTED_SCOPE,
            "oauthRedirectUrl": REDIRECT_URL,
            "allowedTools": list(TOOL_NAMES),
        }
    },
    "imports": [],
}
# The write scopes Canva's protected-resource metadata advertised on 2026-10-01.
WRITE_SCOPES = frozenset(
    {
        "design:content:write",
        "folder:write",
        "brandtemplate:content:write",
        "comment:write",
        "asset:write",
        "help:answers:write",
    }
)

# The one concrete config path the documents show; any other path is not this skill's config.
EXAMPLE_CONFIG = "/Users/you/.config/brane-canva/mcporter.json"
# The only mcporter lines the user runs, in README.md and setup.md.
USER_CONFIG = "~/.config/brane-canva/mcporter.json"
USER_TERMINAL_COMMANDS = frozenset(
    {
        "mcporter --version",
        f"mcporter --config {USER_CONFIG} auth {SERVER}",
        f"mcporter --config {USER_CONFIG} list {SERVER}",
        f"mcporter --config {USER_CONFIG} auth {SERVER} --reset",
        f"mcporter --config {USER_CONFIG} vault clear {SERVER}",
    }
)
ENV_CHECK = "env | grep -oE '^(MCPORTER_[A-Z_]*|XDG_DATA_HOME)='"
# mcporter keeps one stored sign-in per server name and address; stated in safety.md, setup.md and
# README.md.
SHARED_SIGN_IN = (
    "mcporter keeps one stored sign-in per server name and address, not per config file, and "
    "reuses it whatever scopes it holds."
)
# mcporter's standalone build reads .env and bunfig.toml from its folder, so the user's mcporter
# lines run from the config folder, which holds only mcporter.json.
CONFIG_HOME = "~/.config/brane-canva"
# mcporter's own folder: its vault file keeps the mode of an existing file, so setup step 3 makes
# the folder private before the sign-in writes the token.
VAULT_HOME = "~/.mcporter"
CONFIG_DIR_CD = f"cd {CONFIG_HOME}"
# The other lines the user runs in README.md and setup.md: install checks and the config folder.
OTHER_TERMINAL_LINES = frozenset(
    {
        ENV_CHECK,
        CONFIG_DIR_CD,
        "shasum -a 256 mcporter_0.14.1_darwin_arm64.tar.gz",
        "grep darwin_arm64 checksums.txt",
        "tar -xzf mcporter_0.14.1_darwin_arm64.tar.gz",
        f"mkdir -p -m 700 {CONFIG_HOME} {VAULT_HOME}",
        f"chmod 700 {CONFIG_HOME} {VAULT_HOME}",
        f"chmod 600 {USER_CONFIG}",
        f"ls -A {CONFIG_HOME}",
        f"ls -ld {CONFIG_HOME} {USER_CONFIG} {VAULT_HOME}",
    }
)
# Core's plugin lifecycle, shown in README.md only.
CORE_LIFECYCLE_LINES = frozenset(
    {
        "export BRANESPACE_CORE=/absolute/path/to/branespace",
        "export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins",
        "export BRANESPACE_HOME=/absolute/path/to/existing-home",
        '"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.skill.canva'
        ' --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"',
        '"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.skill.canva'
        ' --home "$BRANESPACE_HOME"',
        '"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.skill.canva'
        ' --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_PLUGINS"',
    }
)
# AGENTS.md's verification commands, its only fenced lines.
VERIFICATION_LINES = (
    'PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover'
    " -s tests -t .",
    '"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .',
)

# Canva tools outside the skill: the writes, and the reads it leaves out. `help` is also a
# live tool, but as an English word it cannot be scanned for, so only the Forbidden section
# names it.
CANVA_WRITE_TOOLS = (
    "comment-on-design",
    "reply-to-comment",
    "generate-design",
    "create-design",
    "create-design-from-candidate",
    "create-design-from-brand-template",
    "copy-design",
    "import-design-from-url",
    "upload-asset-from-url",
    "create-upload-url",
    "create-folder",
    "move-item-to-folder",
    "resize-design",
    "autofill-design",
    "merge-designs",
    "update-design-title",
    "generate-image",
    "publish-brand-template",
    "create-brand-template-draft",
    "start-editing-transaction",
    "perform-editing-operations",
    "commit-editing-transaction",
    "cancel-editing-transaction",
)
CANVA_OTHER_TOOLS = (
    "resolve-shortlink",
    "get-design-thumbnail",
    "search-brand-templates",
    "list-brand-templates",
    "get-brand-template-dataset",
    "list-brand-kits",
    "list-designs",
    "list-folders",
    "list-export-formats",
    "get-create-design-async-job",
    "get-generate-image-job",
    "get-resizing-recommendations",
)
FORBIDDEN_TOOLS = CANVA_WRITE_TOOLS + CANVA_OTHER_TOOLS

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_MCPORTER_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*mcporter")
_NODE_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*node")
# npm, pnpm and Homebrew installs resolve to .../mcporter/dist/cli.js; another package's CLI or
# a dist/cli.js anywhere else is not mcporter.
_CLI_JS = re.compile(r"/(?:[A-Za-z0-9._@+-]+/)*mcporter/dist/cli\.js")
# Folders that other accounts or removable disks can fill, in any case, since macOS file systems
# usually ignore it: macOS's /System/Volumes also reaches /private and /Users/Shared through its
# Data volume, every account can write to its /Library/Caches and /Library/AppStore, and its
# top-level dot folders such as /.vol, /.nofollow and /.resolve lead into any folder; Linux
# mounts removable disks under /media and /run/media and may share /run/lock and /run/shm.
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|tmp|private|var|dev|volumes|system/volumes|media|run/media|run/lock|run/shm"
    r"|users/shared|library/caches|library/appstore)/",
    re.IGNORECASE,
)
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by the
# skill's config file; never /Users/Shared, which every account can write to (in any case,
# since macOS file systems usually ignore it).
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-canva/mcporter\.json"
)
_DESIGN_ID = re.compile(r"D[A-Za-z0-9_-]{1,63}")
_OBJECT_ID = re.compile(r"[A-Za-z0-9_-]{1,128}")
_TOKEN = re.compile(r"[A-Za-z0-9._~+/=-]{1,2048}")
_FORMAT = re.compile(r"[a-z0-9]{2,10}")
# Control, format, private-use and surrogate characters.
_HIDDEN_CATEGORIES = frozenset({"Cc", "Cf", "Co", "Cs"})

# mcporter 0.14.1's commands and the subcommands a mention may name. A word after `mcporter`
# that is not listed here ends the mention, so prose such as "mcporter run by Branespace"
# names no command.
_MCPORTER_COMMANDS = {
    "auth": (),
    "call": (),
    "config": ("add", "auth", "doctor", "get", "import", "list", "remove"),
    "daemon": (),
    "emit-ts": (),
    "generate-cli": (),
    "inspect-cli": (),
    "list": (),
    "record": (),
    "replay": (),
    "resource": (),
    "resources": (),
    "serve": (),
    "vault": ("clear", "set"),
}
_ALLOWED_PATHS = frozenset({"list", "call"})
# Global options mcporter reads with a value, skipped when a mention names a command after them.
_GLOBAL_OPTIONS = frozenset({"--config", "--root", "--log-level", "--oauth-timeout"})
# A lone backticked `auth` is the issue kind of a failed sign-in, not the command.
_VALUE_WORDS = frozenset({"auth"})
# Options the documented requests and the user's setup lines use; any other option counts.
_ALLOWED_OPTIONS = frozenset(
    {"--config", "--args", "--output", "--no-oauth", "--json", "--version"}
)
# How the documents describe mcporter's argument forms, not options.
_FORM_WORDS = frozenset({"--name", "--key"})
_FILE_MODE = re.compile(r"[d-][r-][w-][x-][r-][w-][x-][r-][w-][x-]")
_SPAN = re.compile(r"`([^`]+)`")
_PROSE_MENTION = re.compile(r"\bmcporter(?:\s+[a-z][a-z-]*)+")
_OPTION_MENTION = re.compile(r"(?<![\w-])(--?[A-Za-z][A-Za-z-]*)")
_STDIN_ARGS = re.compile(r"--args -(?![\w-])")
_TOOL_MENTIONS = {
    name: re.compile(rf"(?<![\w-]){re.escape(name)}(?![\w-])") for name in FORBIDDEN_TOOLS
}


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_tags(text: str) -> list[str]:
    return [lang for lang, _ in _FENCE.findall(text)]


def blocks_are_checked(text: str, allowed_tags: frozenset[str], counts: dict[str, int]) -> bool:
    """True when every fence opens a block with an allowed language, with exact counts per tag.

    A block tagged anything else (```bash, ```console), untagged, unclosed or opened by an
    indented stray fence would escape both the line checks and forbidden_mentions(), which
    drops every fenced block before scanning.
    """
    tags = fence_tags(text)
    fence_lines = sum(line.lstrip().startswith("```") for line in text.splitlines())
    return (
        fence_lines == 2 * len(tags)
        and set(tags) <= allowed_tags
        and all(tags.count(tag) == count for tag, count in counts.items())
    )


def sh_lines(path: Path) -> list[str]:
    return [
        line.strip()
        for block in fenced_blocks(read_text(path), "sh")
        for line in block.splitlines()
    ]


def is_documented_terminal_line(line: str, path: Path) -> bool:
    """A user-terminal line is a documented mcporter step, install line, check or the config
    folder; README.md also shows Core's plugin lifecycle."""
    if line in USER_TERMINAL_COMMANDS or line in OTHER_TERMINAL_LINES:
        return True
    return path == README_MD and line in CORE_LIFECYCLE_LINES


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"))


def command_path(mention: str) -> str:
    """Return the mcporter command a mention names, such as "vault clear" or "auth", or ''.

    A mention names a command when it starts with `mcporter`, or with an mcporter command
    word. After `mcporter`, global options and their values are skipped.
    """
    words = mention.split()
    if words[:1] == ["mcporter"]:
        words = words[1:]
        while words and words[0].startswith("-"):
            words = words[2:] if words[0] in _GLOBAL_OPTIONS else words[1:]
    elif len(words) == 1 and words[0] in _VALUE_WORDS:
        return ""
    if not words or words[0] not in _MCPORTER_COMMANDS:
        return ""
    if len(words) > 1 and words[1] in _MCPORTER_COMMANDS[words[0]]:
        return " ".join(words[:2])
    return words[0]


def names_forbidden_command(mention: str) -> bool:
    """Allowlist check: any mcporter command except the check (`list`) and `call`."""
    path = command_path(mention)
    return bool(path) and path not in _ALLOWED_PATHS


def _forbidden_options(text: str) -> list[str]:
    if _FILE_MODE.fullmatch(text.strip()):
        return []
    found = [match.group(0) for match in _STDIN_ARGS.finditer(text)]
    for name in _OPTION_MENTION.findall(text):
        if name not in _ALLOWED_OPTIONS and name not in _FORM_WORDS:
            found.append(name)
    return found


def _names_mcporter(span: str) -> bool:
    """A span about mcporter: an option, `mcporter ...` or an mcporter command word."""
    first = span.split()[0]
    return first.startswith("-") or first == "mcporter" or (
        first in _MCPORTER_COMMANDS and span.strip() not in _VALUE_WORDS
    )


def forbidden_mentions(text: str) -> Counter:
    """Count the forbidden mcporter commands, options and Canva tools named outside fences.

    A command mention is a backticked span, or plain text where `mcporter` is followed by a
    command word. An option counts in a span about mcporter and anywhere in plain text. A
    Canva tool outside the skill counts wherever its exact name appears.
    """
    prose = _FENCE.sub("", text)
    spans = [normalized(span) for span in _SPAN.findall(prose)]
    plain = _SPAN.sub(" ~ ", prose)
    mentions = spans + [normalized(match) for match in _PROSE_MENTION.findall(plain)]
    counted = Counter(
        command_path(mention) for mention in mentions if names_forbidden_command(mention)
    )
    for span in spans:
        if _names_mcporter(span):
            counted.update(_forbidden_options(span))
    counted.update(_forbidden_options(plain))
    for name, pattern in _TOOL_MENTIONS.items():
        found = len(pattern.findall(prose))
        if found:
            counted[name] += found
    return counted


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError.

    The label is "check", "call" for SKILL.md's generic tail, or the Canva tool's name.
    """
    arguments = tuple(arguments)
    rest, placeholder = _program(arguments)
    for argument in rest:
        if _ENV_ASSIGNMENT.match(argument):
            raise AssertionError(f"environment assignment {argument!r} in {arguments!r}")
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            raise AssertionError(f"argument over {MAX_ARGUMENT_BYTES} bytes in {arguments!r}")
    match rest:
        case ("--config", config, *tail):
            _check_config(config, placeholder)
            return _classify_tail(tuple(tail))
    raise AssertionError(f"--config CONFIG must follow mcporter's path: {arguments!r}")


def _absolute(value: str, pattern: re.Pattern[str]) -> bool:
    return bool(pattern.fullmatch(value)) and not {".", ".."} & set(value.split("/"))


def _program(arguments: tuple[str, ...]) -> tuple[tuple[str, ...], bool]:
    """mcporter's path, or node's path followed by mcporter's dist/cli.js, with nothing between.

    Also return whether the program is the documents' placeholder. Placeholders come together:
    NODE only with CLI_JS, and a real node never with CLI_JS, which node would resolve against
    the working folder.
    """
    if arguments[:1] == ("MCPORTER",):
        return arguments[1:], True
    if arguments and _absolute(arguments[0], _MCPORTER_PATH):
        _check_folders(arguments[:1])
        return arguments[1:], False
    if arguments[:2] == ("NODE", "CLI_JS"):
        return arguments[2:], True
    if (
        len(arguments) >= 2
        and _absolute(arguments[0], _NODE_PATH)
        and _absolute(arguments[1], _CLI_JS)
    ):
        _check_folders(arguments[:2])
        return arguments[2:], False
    raise AssertionError(f"request does not start with mcporter's path: {arguments!r}")


def _check_folders(paths: tuple[str, ...]) -> None:
    for path in paths:
        if _SHARED_FOLDER.match(path):
            raise AssertionError("mcporter, node and mcporter's dist/cli.js never come from a "
                                 f"folder that other accounts or removable disks can fill: {path!r}")


def _check_config(value: str, placeholder: bool) -> None:
    # With an explicit --config, mcporter loads exactly that file, which could define a stdio
    # server or import other programs', so only the placeholder and the user's file for this
    # skill pass. A real program with the placeholder would load a file named CONFIG from the
    # working folder.
    if value == "CONFIG":
        if not placeholder:
            raise AssertionError("CONFIG is a placeholder; a real program path needs the real "
                                 f"file: {value!r}")
        return
    if not _CONFIG.fullmatch(value) or {".", ".."} & set(value.split("/")):
        raise AssertionError("--config takes the user's file in their home folder, /Users/NAME "
                             f"or /home/NAME, then /.config/brane-canva/mcporter.json: {value!r}")


def _classify_tail(tail: tuple[str, ...]) -> str:
    if tail == CHECK_TAIL:
        return CHECK_LABEL
    if tail == CALL_TAIL:
        return CALL_LABEL
    match tail:
        case ("call", selector, "--args", raw, "--output", "json", "--no-oauth"):
            server, separator, tool = selector.partition(".")
            if server != SERVER or not separator or tool not in TOOL_NAMES:
                raise AssertionError(f"only {SERVER} and the allowed tools: {selector!r}")
            check_arguments(tool, raw)
            return tool
    raise AssertionError(f"tail is not one of the allowed command forms: {tail!r}")


def _reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
    keys = [key for key, _ in pairs]
    if len(keys) != len(set(keys)):
        raise AssertionError(f"duplicate JSON keys: {keys!r}")
    return dict(pairs)


def check_arguments(tool: str, raw: str) -> None:
    """Check the --args JSON object of one call against the documented keys and values."""
    try:
        value = json.loads(raw, object_pairs_hook=_reject_duplicates)
    except json.JSONDecodeError as error:
        raise AssertionError(f"--args is not JSON: {raw!r}") from error
    if not isinstance(value, dict):
        raise AssertionError(f"--args must be one JSON object: {raw!r}")
    if raw != compact(value):
        raise AssertionError(f"documented --args are written compactly: {raw!r}")
    keys = set(value)
    required, optional = REQUIRED_KEYS[tool], OPTIONAL_KEYS[tool]
    if not required <= keys or not keys <= required | optional:
        raise AssertionError(f"{tool} takes {sorted(required)} plus {sorted(optional)}: {raw!r}")
    for key, item in value.items():
        _CHECKS[key](item)
    if tool == "search-designs" and "query" in value and value.get("sort_by", "relevance") != (
        "relevance"
    ):
        raise AssertionError(f"a search with query sorts by relevance: {raw!r}")


def _check_text(value: object, placeholder: str) -> None:
    if value == placeholder:
        return
    if not isinstance(value, str) or not 1 <= len(value) <= MAX_TEXT or value != value.strip():
        raise AssertionError(f"{placeholder} is one trimmed line of 1 to {MAX_TEXT}: {value!r}")
    if any(unicodedata.category(character) in _HIDDEN_CATEGORIES for character in value):
        raise AssertionError(f"{placeholder} contains control or hidden characters: {value!r}")
    if value.startswith("@") or "://" in value:
        raise AssertionError(f"{placeholder} holds no file reference or link: {value!r}")


def _check_intent(value: object) -> None:
    """INTENT ends at the first quote after its key: text after a quote inside it could look like
    the call's own design_id or format in the approval dialog."""
    _check_text(value, "INTENT")
    if '"' in value:
        raise AssertionError(f"INTENT holds no ASCII double quote: {value!r}")


def _check_whole_number(value: object, low: int, high: int | None, name: str) -> None:
    if isinstance(value, bool) or not isinstance(value, int):
        raise AssertionError(f"{name} is an unquoted whole number: {value!r}")
    if value < low or (high is not None and value > high):
        raise AssertionError(f"{name} is out of range: {value!r}")


def _check_identifier(value: object, placeholder: str, pattern: re.Pattern[str]) -> None:
    if value == placeholder:
        return
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise AssertionError(f"{placeholder} must be a bare ID, never a link: {value!r}")


def _check_pages(value: object) -> None:
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_PAGES:
        raise AssertionError(f"pages is a list of 1 to {MAX_PAGES} page numbers: {value!r}")
    for page in value:
        _check_whole_number(page, 1, None, "a page number")
    if value != sorted(set(value)):
        raise AssertionError(f"pages are ascending without repeats: {value!r}")


def _check_assets(value: object) -> None:
    if not isinstance(value, list) or not 1 <= len(value) <= MAX_ASSETS:
        raise AssertionError(f"asset_ids holds 1 to {MAX_ASSETS} IDs: {value!r}")
    for item in value:
        _check_identifier(item, "ASSET_ID", _OBJECT_ID)
    if len(value) != len(set(value)):
        raise AssertionError(f"asset_ids repeats an ID: {value!r}")


def _check_format(value: object) -> None:
    if not isinstance(value, dict):
        raise AssertionError(f"format is an object: {value!r}")
    keys = set(value)
    if not keys >= FORMAT_REQUIRED or not keys <= FORMAT_REQUIRED | FORMAT_OPTIONAL:
        raise AssertionError(f"format takes type and optional pages only: {value!r}")
    _check_identifier(value["type"], "FORMAT", _FORMAT)
    if "pages" in value:
        _check_pages(value["pages"])


def _check_enum(value: object, allowed: frozenset[str], name: str) -> None:
    if value not in allowed:
        raise AssertionError(f"{name} must be one of {sorted(allowed)}: {value!r}")


def _check_folder(value: object) -> None:
    if value != "root":
        _check_identifier(value, "FOLDER_ID", _OBJECT_ID)


def _check_content_types(value: object) -> None:
    if value != ["richtexts"]:
        raise AssertionError(f"content_types is always [\"richtexts\"]: {value!r}")


_CHECKS = {
    "user_intent": _check_intent,
    "query": lambda value: _check_text(value, "QUERY"),
    "sort_by": lambda value: _check_enum(value, SORT_BY, "sort_by"),
    "ownership": lambda value: _check_enum(value, OWNERSHIP, "ownership"),
    "limit": lambda value: _check_whole_number(value, 1, MAX_LIMIT, "limit"),
    "offset": lambda value: _check_whole_number(value, 1, None, "offset"),
    "continuation": lambda value: _check_identifier(value, "TOKEN", _TOKEN),
    "design_id": lambda value: _check_identifier(value, "DESIGN_ID", _DESIGN_ID),
    "folder_id": _check_folder,
    "comment_id": lambda value: _check_identifier(value, "COMMENT_ID", _OBJECT_ID),
    "asset_ids": _check_assets,
    "content_types": _check_content_types,
    "pages": _check_pages,
    "format": _check_format,
}
