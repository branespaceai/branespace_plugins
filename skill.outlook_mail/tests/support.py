"""Shared facts and parsers for the Outlook mail skill tests.

The constants here are the single test-side statement of the command policy.
Every document is checked against them, so a change to the allowed commands
has to change this file, the documents and AGENTS.md together.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "outlook-mail"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

PLUGIN_ID = "ai.branespace.skill.outlook_mail"
SKILL_NAME = "outlook-mail"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

READ_ACCOUNT_NAME = "outlook-read"
DRAFTS_ACCOUNT_NAME = "outlook-drafts"
ACCOUNT_NAMES = (READ_ACCOUNT_NAME, DRAFTS_ACCOUNT_NAME)
JSON_PREFIX = ("HIMALAYA", f"--account={READ_ACCOUNT_NAME}", "--json")
TEXT_PREFIX = ("HIMALAYA", f"--account={READ_ACCOUNT_NAME}")
DRAFT_PREFIX = ("HIMALAYA", f"--account={DRAFTS_ACCOUNT_NAME}", "--json")
VERSION_ARGUMENTS = ("HIMALAYA", "--version")

# Himalaya 3 finds a Graph message only in the folder --mailbox= names, so every list also
# selects parentFolderId for "read message" (owner decision, 2026-12-05).
SELECT = (
    "--select=id,parentFolderId,conversationId,internetMessageId,receivedDateTime,from,replyTo,"
    "subject,isRead,hasAttachments"
)
# The only Himalaya release the documents were checked against (src/cli.rs and Cargo.toml at
# tag v3.0.0); the Agent's --version check stops on any other.
HIMALAYA_VERSION = "3.0.0"
# Himalaya always sends `$orderby=receivedDateTime desc` without --search, and Graph refuses a
# filter that does not start with the ordered field (InefficientFilter).
DATE_GUARD = "receivedDateTime ge 1900-01-01T00:00:00Z and "
UNREAD_FILTER = "--filter=" + DATE_GUARD + "isRead eq false"
ATTACHMENTS_FILTER = "--filter=" + DATE_GUARD + "hasAttachments eq true"
CONVERSATION_FILTER = "--filter=" + DATE_GUARD + "conversationId eq 'CONVERSATION_ID'"
WELL_KNOWN_FOLDERS = ("inbox", "drafts", "sentitems", "archive", "deleteditems", "junkemail")

TAILS = {
    "list folders": ("msgraph", "mail-folder", "list", "--top=100"),
    "list messages": ("msgraph", "message", "list", "--folder=FOLDER", "--top=10", SELECT),
    "search messages": (
        "msgraph", "message", "list", "--folder=FOLDER", "--top=10", SELECT, '--search="WORDS"',
    ),
    "read conversation": ("msgraph", "message", "list", "--top=25", SELECT, CONVERSATION_FILTER),
    "read message": ("message", "read", "MESSAGE_ID", "--mailbox=FOLDER_ID", "--backend=msgraph"),
    "list attachments": ("msgraph", "attachment", "list", "MESSAGE_ID"),
    "create draft": ("msgraph", "message", "create", "--folder=drafts", "--", "MIME"),
}
TAIL_PREFIXES = {
    "read message": TEXT_PREFIX,
    "list attachments": TEXT_PREFIX,
    "create draft": DRAFT_PREFIX,
}
# The Himalaya commands the skill may run, in the order README.md and AGENTS.md list them.
ALLOWED_COMMANDS = (
    "msgraph mail-folder list",
    "msgraph message list",
    "message read",
    "msgraph attachment list",
    "msgraph message create",
)
TAIL_COMMANDS = {
    "list folders": "msgraph mail-folder list",
    "list messages": "msgraph message list",
    "search messages": "msgraph message list",
    "read conversation": "msgraph message list",
    "read message": "message read",
    "list attachments": "msgraph attachment list",
    "create draft": "msgraph message create",
}
MAX_TOP = 25
# The review repeats the whole draft, so a draft holds at most 4,000 bytes (8,000 before
# 2026-10-16) to keep the review short.
MAX_MIME_BYTES = 4000
MAX_LINE_BYTES = 900
MAX_ARGUMENT_BYTES = 8192
MAX_WORDS = 120

MIME_TEMPLATE = """\
From: MAILBOX
To: TO
Cc: CC
Bcc: BCC
Subject: SUBJECT
In-Reply-To: PARENT_ID
References: PARENT_ID
MIME-Version: 1.0
Content-Type: text/plain; charset=utf-8
Content-Transfer-Encoding: 8bit
"""
_HEADER_ORDER = (
    "From", "To", "Cc", "Bcc", "Subject", "In-Reply-To", "References",
    "MIME-Version", "Content-Type", "Content-Transfer-Encoding",
)
_FIXED_HEADERS = {
    "MIME-Version": "1.0",
    "Content-Type": "text/plain; charset=utf-8",
    "Content-Transfer-Encoding": "8bit",
}
_OPTIONAL_HEADERS = frozenset({"Cc", "Bcc", "In-Reply-To", "References"})

# The terminal lines the user runs, in this order, in README.md and setup.md alike. Himalaya 3
# and Ortie 3 read no HIMALAYA_CONFIG or ORTIE_CONFIG; on Linux, XDG_CONFIG_HOME still moves
# Himalaya's first configuration file (dirs 7.0.0, src/lin.rs).
ENV_CHECK = "printenv XDG_CONFIG_HOME"
ORTIE_DIR = "~/.config/brane-outlook-mail"
USER_TERMINAL_LINES = (
    "brew install himalaya",
    "brew install pimalaya/tap/ortie",
    "himalaya --version",
    "ortie --version",
    ENV_CHECK,
    f"mkdir -p -m 700 {ORTIE_DIR}",
    f"chmod 700 {ORTIE_DIR}",
    f"ortie -c {ORTIE_DIR}/ortie.toml -a outlook-read auth get",
    f"ortie -c {ORTIE_DIR}/ortie.toml -a outlook-read token inspect",
    f"ortie -c {ORTIE_DIR}/ortie.toml -a outlook-drafts auth get",
    f"ortie -c {ORTIE_DIR}/ortie.toml -a outlook-drafts token inspect",
    "himalaya --account=outlook-read msgraph mail-folder list --top=5",
    "himalaya --account=outlook-drafts msgraph mail-folder list --top=1",
    "security delete-generic-password -s ortie -a outlook-read",
    "security delete-generic-password -s ortie -a outlook-drafts",
    "secret-tool clear service ortie account outlook-read",
    "secret-tool clear service ortie account outlook-drafts",
)
CORE_LIFECYCLE_LINES = (
    re.compile(r"export BRANESPACE_(CORE|PLUGINS|HOME)=/absolute/path/to/[a-z_-]+"),
    re.compile(
        r'"\$BRANESPACE_CORE/\.venv/bin/branespace" plugins (install|enable|activate) '
        + re.escape(PLUGIN_ID)
        + r' --home "\$BRANESPACE_HOME"( --plugin-source-root "\$BRANESPACE_PLUGINS")?'
    ),
)
GRAPH = "https://graph.microsoft.com/"
SCOPES = {
    READ_ACCOUNT_NAME: [GRAPH + "User.Read", GRAPH + "Mail.Read", "offline_access"],
    DRAFTS_ACCOUNT_NAME: [GRAPH + "User.Read", GRAPH + "Mail.ReadWrite", "offline_access"],
}
CLIENT_IDS = {READ_ACCOUNT_NAME: "READ-APP-CLIENT-ID", DRAFTS_ACCOUNT_NAME: "DRAFTS-APP-CLIENT-ID"}
ORTIE_PATH = "/absolute/path/to/ortie"
# Ortie's own file for this skill, which Himalaya passes with -c; no shell expands "~" there.
ORTIE_FILE = "/absolute/path/to/ortie.toml"

_FENCE = re.compile(r"^```([a-z]*)\n(.*?)^```$", re.DOTALL | re.MULTILINE)
_SPAN = re.compile(r"`([^`]+)`")
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_HIMALAYA_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*himalaya")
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
# Graph IDs as Graph prints them. The skill admits nothing else in an ID, so that no ID can end
# the quoted value of the conversation filter or read as a folder name or another option.
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_=-]{0,1023}")
# Himalaya 3 takes a --mailbox= value as a folder ID only from this length on (src/msgraph/
# client.rs, is_folder_id).
_MIN_FOLDER_ID = 32
_ADDRESS = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")
_MESSAGE_ID = re.compile(r"<[!-;=?-~]+@[!-;=?-~]+>")
_SEARCH = re.compile(r'--search="(.*)"')
_WORD_SYMBOLS = frozenset(" @._'+-")
# Unicode major classes C and Z: control (apart from the newline), format, private-use,
# surrogate and unassigned characters, and separators (apart from the ASCII space), as the
# manifest check in test_manifest.py.
_HIDDEN_MAJOR_CATEGORIES = "CZ"
_VISIBLE_SPACING = "\n "
# Quotation marks of any kind: Unicode's Quotation_Mark characters and look-alikes such as primes,
# the ditto mark and the ornamental quotes. The approval dialog shows each argument in double
# quotes, one space apart, and shows these marks without a backslash, apart from the ASCII `"`,
# so two of them with only spaces between them can look like the end of one argument and the
# start of another, such as in a copied reply subject.
QUOTE_MARKS = frozenset(
    "\"'\u00ab\u00bb\u2018\u2019\u201a\u201b\u201c\u201d\u201e\u201f\u2039\u203a\u2e42"
    "\u300c\u300d\u300e\u300f\u301d\u301e\u301f\ufe41\ufe42\ufe43\ufe44\uff02\uff07\uff62\uff63"
    "\u02ba\u02bc\u02dd\u02ee\u05f3\u05f4\u2032\u2033\u2035\u2036\u3003\u275b\u275c\u275d\u275e"
    "\U0001f676\U0001f677\U0001f678"
)
# Characters that show as a gap between two quotation marks: any space, including a line or
# paragraph separator, which the dialog does not escape. A line break shows as `\n` and ends the
# gap; an invisible format character neither shows nor ends it.
_GAP_SPACES = frozenset({"Zs", "Zl", "Zp"})

# Himalaya v3.0.0's command tree (src/cli.rs, src/msgraph/cli.rs, src/msgraph/*/cli.rs,
# src/unified/message/cli.rs, src/account/cli.rs), names and aliases spelled as Himalaya
# accepts them. Under msgraph the plural names are canonical; the singular mail-folder, message
# and attachment the skill uses are hidden aliases of them. None means a group whose
# subcommands this skill never names, so any next word counts as one; () is a command with no
# subcommand.
_MAIL_FOLDER = (
    "list", "child-folders", "children", "child-folder", "child", "get", "create", "rename",
    "copy", "move", "delete", "del", "remove", "rm",
)
_GRAPH_MESSAGE = (
    "list", "get", "create", "update", "send", "send-draft", "copy", "move", "delete", "del",
    "remove", "rm",
)
_GRAPH_ATTACHMENT = ("list", "get", "create", "delete", "del", "remove", "rm")
_MSGRAPH = {
    # Any Microsoft Graph request, method and path given on the command line.
    "request": (),
    "profile": ("get",),
    **dict.fromkeys(("mail-folders", "folders", "mail-folder", "folder"), _MAIL_FOLDER),
    **dict.fromkeys(("messages", "msg", "message"), _GRAPH_MESSAGE),
    **dict.fromkeys(("attachments", "attachment"), _GRAPH_ATTACHMENT),
}
_SHARED_MESSAGE = (
    "read", "parse", "compose", "write", "new", "reply", "forward", "fwd", "send", "add", "save",
    "copy", "cp", "move", "mv", "delete", "rm", "remove",
)
_HIMALAYA = {
    "msgraph": _MSGRAPH,
    **dict.fromkeys(("message", "msg", "messages"), _SHARED_MESSAGE),
    "account": ("list", "ls", "check", "capability", "capabilities", "caps"),
    **dict.fromkeys(
        (
            "mailbox", "mailboxes", "envelope", "envelopes", "flag", "flags", "attachment",
            "attachments", "vacation", "imap", "jmap", "gmail", "maildir", "mbox", "pimdir",
            "smtp", "sieve",
        ),
        None,
    ),
    **dict.fromkeys(
        (
            "repl", "mcp", "completion", "completions", "manual", "manuals", "json-schema",
            "json-schemas",
        ),
        (),
    ),
}
# Ortie v3.1.0's command tree (src/cli.rs, src/auth.rs, src/token.rs, src/account.rs). The
# skill runs none.
_ORTIE = {
    "auth": ("get", "listen", "resume", "continue"),
    "token": ("show", "get", "inspect", "refresh", "revoke"),
    **dict.fromkeys(("account", "accounts"), ("list", "ls", "show", "check")),
    **dict.fromkeys(
        (
            "repl", "mcp", "completion", "completions", "manual", "manuals", "mans",
            "json-schema", "json-schemas",
        ),
        (),
    ),
}
HIMALAYA_ROOT_WORDS = frozenset(_HIMALAYA)
ORTIE_ROOT_WORDS = frozenset(_ORTIE)
# Options that take their value as the next word when written without "=".
_VALUE_OPTIONS = frozenset(
    {
        "-a", "--account", "-c", "--config", "-b", "--backend", "--log-level", "--log",
        "--log-file", "-m", "--mailbox", "-f", "--folder", "--top", "--skip",
    }
)
_COMMAND_WORD = re.compile(r"[a-z][a-z0-9-]*")
_PUNCTUATION = ".,;:!?)"
# Every "himalaya" or "ortie" that stands as a word, examined on its own.
_PROSE_TOOL = re.compile(r"(?<![\w./-])([Hh]imalaya|[Oo]rtie)(?=\s)")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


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


def prose_spans(text: str) -> list[str]:
    """Return the backticked spans outside fenced blocks, normalized."""
    return [normalized(span) for span in _SPAN.findall(_FENCE.sub("", text))]


def sh_lines(path: Path) -> list[str]:
    return [line for block in fenced_blocks(read_text(path), "sh") for line in block.splitlines()]


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


# --- Forbidden-mention inventory -------------------------------------------------------------


def _skip_options(words: list[str]) -> list[str]:
    """Drop the options at the start of words, each with its separate value, if any."""
    index = 0
    while index < len(words) and words[index].startswith("-"):
        option = words[index]
        index += 1
        if "=" not in option and option in _VALUE_OPTIONS and index < len(words):
            index += 1
    return words[index:]


def _command_words(words: list[str]) -> list[str]:
    """The leading lower-case words; a word that ends in punctuation, such as ':', ends them."""
    found = []
    for word in words:
        bare = word.rstrip(_PUNCTUATION)
        if not _COMMAND_WORD.fullmatch(bare):
            break
        found.append(bare)
        if bare != word:
            break
    return found


def _path_in(tree: dict, words: list[str]) -> list[str]:
    """Follow words down a command tree; return the words that name a command or group."""
    if not words or words[0] not in tree:
        return []
    path = [words[0]]
    subs = tree[words[0]]
    rest = words[1:]
    if isinstance(subs, dict):
        return path + _path_in(subs, rest)
    if subs is None:
        return path + rest[:1]
    if rest and rest[0] in subs:
        path.append(rest[0])
    return path


def _is_lone_group(tree: dict, path: list[str]) -> bool:
    """True when the path stops at a group, which runs nothing by itself."""
    node: object = tree
    for word in path:
        node = node[word] if isinstance(node, dict) else None
    return isinstance(node, dict) or (node is None and len(path) == 1) or bool(node)


def command_path(mention: str) -> tuple[str, str]:
    """Return (tool, command) for the Himalaya or Ortie command a mention names, or ("", "").

    After `himalaya` or `ortie`, options and their separate values are skipped. A mention
    without the tool's name must start with a Himalaya root word. The command is spelled as
    written, aliases included.
    """
    words = mention.split()
    tool = "himalaya"
    if words and words[0].lower() in ("himalaya", "ortie"):
        tool = words[0].lower()
        words = _skip_options(words[1:])
    tree = _ORTIE if tool == "ortie" else _HIMALAYA
    path = _path_in(tree, _command_words(words))
    if not path or _is_lone_group(tree, path):
        return "", ""
    return tool, " ".join(path)


def names_forbidden_command(mention: str) -> bool:
    """Allowlist check: only the allowed Himalaya commands pass; every Ortie command counts."""
    tool, command = command_path(mention)
    if not command:
        return False
    return tool == "ortie" or command not in ALLOWED_COMMANDS


def _prose_mentions(plain: str) -> list[str]:
    """Return "himalaya ..." or "ortie ..." for each tool name followed by a command."""
    mentions = []
    for match in _PROSE_TOOL.finditer(plain):
        tool = match.group(1).lower()
        words = _command_words(_skip_options(plain[match.end() :].split()))
        tree = _ORTIE if tool == "ortie" else _HIMALAYA
        path = _path_in(tree, words)
        if path and not _is_lone_group(tree, path):
            mentions.append(f"{tool} " + " ".join(path))
    return mentions


def forbidden_mentions(text: str) -> Counter:
    """Count the mentions outside fenced blocks that name a forbidden Himalaya or Ortie command.

    A mention is a backticked span, or plain text where "himalaya" or "ortie" is followed by
    a command word.
    """
    prose = _FENCE.sub("", text)
    mentions = [normalized(span) for span in _SPAN.findall(prose)]
    mentions += _prose_mentions(_SPAN.sub(" ~ ", prose))
    return Counter(mention for mention in mentions if names_forbidden_command(mention))


# --- Request classification ------------------------------------------------------------------


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError."""
    arguments = himalaya_placeholder(tuple(arguments))
    if arguments == VERSION_ARGUMENTS:
        return "version"
    if arguments and _ENV_ASSIGNMENT.match(arguments[0]):
        raise AssertionError(f"environment assignment {arguments[0]!r} in {arguments!r}")
    if not arguments or arguments[0] != "HIMALAYA":
        raise AssertionError(f"request does not start with Himalaya's path: {arguments!r}")
    for argument in arguments:
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            raise AssertionError(f"argument over {MAX_ARGUMENT_BYTES} bytes in {arguments!r}")
    # Only words before the program are environment assignments for /usr/bin/env, so the first
    # argument must be Himalaya's path; later words go to Himalaya, and Graph IDs may hold "=".
    options = arguments[: arguments.index("--")] if "--" in arguments else arguments
    for argument in options[1:]:
        if re.match(r"-[^-]", argument):
            raise AssertionError(f"short option {argument!r} in {arguments!r}")
    for prefix in (JSON_PREFIX, DRAFT_PREFIX, TEXT_PREFIX):
        if arguments[: len(prefix)] == prefix:
            label = _classify_tail(arguments[len(prefix) :])
            expected = TAIL_PREFIXES.get(label, JSON_PREFIX)
            if prefix != expected:
                raise AssertionError(f"{label} must start with {expected!r}: {arguments!r}")
            return label
    raise AssertionError(f"request does not start with a fixed prefix: {arguments!r}")


def himalaya_placeholder(arguments: tuple[str, ...]) -> tuple[str, ...]:
    """Put the documents' placeholder HIMALAYA in place of Himalaya's absolute path.

    The path never lies in a folder that other accounts or removable disks can fill. A first
    argument that is not Himalaya's absolute path, or that has a "." or ".." part, stays as it
    is, and classify() refuses it.
    """
    program = arguments[0] if arguments else ""
    if not _HIMALAYA_PATH.fullmatch(program) or {".", ".."} & set(program.split("/")):
        return arguments
    if _SHARED_FOLDER.match(program):
        raise AssertionError(
            "Himalaya never runs from a folder that other accounts or removable disks can fill: "
            + repr(program)
        )
    return ("HIMALAYA", *arguments[1:])


def _classify_tail(tail: tuple[str, ...]) -> str:
    match tail:
        case ("msgraph", "mail-folder", "list", "--top=100"):
            return "list folders"
        case ("msgraph", "message", "list", *options):
            return _classify_list(list(options))
        case ("message", "read", identifier, mailbox, "--backend=msgraph") if mailbox.startswith(
            "--mailbox="
        ):
            _check_id(identifier, "MESSAGE_ID")
            _check_folder_id(mailbox.removeprefix("--mailbox="))
            return "read message"
        case ("msgraph", "attachment", "list", identifier):
            _check_id(identifier, "MESSAGE_ID")
            return "list attachments"
        case ("msgraph", "message", "create", "--folder=drafts", "--", mime):
            check_mime(mime)
            return "create draft"
    raise AssertionError(f"tail is not one of the allowed command forms: {tail!r}")


def _classify_list(options: list[str]) -> str:
    folder = None
    if options and options[0].startswith("--folder="):
        folder = options.pop(0).removeprefix("--folder=")
        if folder not in WELL_KNOWN_FOLDERS:
            _check_id(folder, "FOLDER")
    if len(options) < 2:
        raise AssertionError(f"a list needs --top= and --select=: {options!r}")
    top, select, *rest = options
    match = re.fullmatch(r"--top=([0-9]+)", top)
    if match is None or not 1 <= int(match.group(1)) <= MAX_TOP:
        raise AssertionError(f"--top must be attached and between 1 and {MAX_TOP}: {top!r}")
    if select != SELECT:
        raise AssertionError(f"--select= must be exactly the documented list: {select!r}")
    if rest and re.fullmatch(r"--skip=(N|[1-9][0-9]{0,5})", rest[-1]):
        rest.pop()
    if len(rest) > 1:
        raise AssertionError(f"at most one filter or search: {rest!r}")
    if not rest or rest[0] in (UNREAD_FILTER, ATTACHMENTS_FILTER):
        return "list messages"
    option = rest[0]
    if option.startswith("--search="):
        _check_search(option)
        return "search messages"
    if option.startswith("--filter="):
        conversation = re.fullmatch(
            re.escape("--filter=" + DATE_GUARD) + r"conversationId eq '([^']*)'", option
        )
        if conversation is None:
            raise AssertionError(f"--filter= must be one of the documented templates: {option!r}")
        if folder is not None:
            raise AssertionError(f"a conversation is read across folders: {option!r}")
        _check_id(conversation.group(1), "CONVERSATION_ID")
        return "read conversation"
    raise AssertionError(f"unexpected list option: {option!r}")


def _check_id(value: str, placeholder: str) -> None:
    if value != placeholder and not _ID.fullmatch(value):
        raise AssertionError(f"{placeholder} must be a Graph ID from earlier output: {value!r}")


def _check_folder_id(value: str) -> None:
    """The read's --mailbox= is the message's parentFolderId, never a folder name.

    Himalaya 3 finds a Graph message only in the folder --mailbox= names (src/msgraph/
    backend.rs, get_message). It takes a value of 32 or more letters, digits, "-", "_" and "="
    as a folder ID (src/msgraph/client.rs, is_folder_id); a shorter one, such as "inbox", is
    looked up as a folder name or a well-known folder, which finds no message listed elsewhere.
    """
    _check_id(value, "FOLDER_ID")
    if value != "FOLDER_ID" and len(value) < _MIN_FOLDER_ID:
        raise AssertionError(f"--mailbox= takes the message's parentFolderId: {value!r}")


def _check_search(option: str) -> None:
    match = _SEARCH.fullmatch(option)
    if match is None:
        raise AssertionError(f"--search= takes words inside double quotes: {option!r}")
    words = match.group(1)
    if words == "WORDS":
        return
    if not 1 <= len(words) <= MAX_WORDS or words.startswith("-") or not words.strip():
        raise AssertionError(f"WORDS must be 1 to {MAX_WORDS} characters: {option!r}")
    if any(not (char.isalnum() or char in _WORD_SYMBOLS) for char in words):
        raise AssertionError(f"WORDS may hold only letters, digits and @._'+- : {option!r}")


def check_mime(mime: str) -> None:
    """Check one draft text against the documented header-first plain-text form."""
    if mime == "MIME":
        return
    if len(mime.encode("utf-8")) > MAX_MIME_BYTES:
        raise AssertionError(f"MIME over {MAX_MIME_BYTES} bytes")
    if not mime.startswith("From: "):
        raise AssertionError(f"MIME must start with 'From: ', so it can never be a path: {mime!r}")
    if "\r" in mime or "\\n" in mime or "\\r" in mime:
        raise AssertionError(f"MIME must use real newlines only: {mime!r}")
    pair = quote_pair(mime)
    if pair is not None:
        raise AssertionError(f"MIME holds the quote pair {pair!r}")
    head, separator, body = mime.partition("\n\n")
    if not separator or not body.strip():
        raise AssertionError(f"MIME needs headers, a blank line and a body: {mime!r}")
    for line in mime.split("\n"):
        if len(line.encode("utf-8")) > MAX_LINE_BYTES:
            raise AssertionError(f"MIME line over {MAX_LINE_BYTES} bytes: {line!r}")
    hidden = [
        char
        for char in mime
        if char not in _VISIBLE_SPACING
        and unicodedata.category(char)[0] in _HIDDEN_MAJOR_CATEGORIES
    ]
    if hidden:
        raise AssertionError(f"MIME contains hidden characters {hidden!r}")
    headers = {}
    for line in head.split("\n"):
        name, colon, value = line.partition(": ")
        if not colon or name not in _HEADER_ORDER or name in headers or not value.strip():
            raise AssertionError(f"unexpected header line {line!r}")
        headers[name] = value
    order = [name for name in _HEADER_ORDER if name in headers]
    if list(headers) != order or set(_HEADER_ORDER) - set(headers) - _OPTIONAL_HEADERS:
        raise AssertionError(f"headers must be the documented lines, in order: {list(headers)}")
    # Outlook decodes RFC 2047 encoded words, which would hide the real subject behind ASCII.
    # Only the Subject: a Message-ID may hold "=" and "?".
    if "=?" in headers["Subject"]:
        raise AssertionError(
            f"Subject must be plain text, never an RFC 2047 encoded-word: {headers['Subject']!r}"
        )
    # The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    # rest of the text out of view.
    if "   " in headers["Subject"] or "   " in body or "\n\n\n" in body:
        raise AssertionError(f"three spaces or three line breaks in a row: {mime!r}")
    for name, value in _FIXED_HEADERS.items():
        if headers[name] != value:
            raise AssertionError(f"{name} must be {value!r}: {headers[name]!r}")
    _check_addresses(headers["From"], "MAILBOX", single=True)
    for name in ("To", "Cc", "Bcc"):
        if name in headers:
            _check_addresses(headers[name], name.upper(), single=False)
    if ("In-Reply-To" in headers) != ("References" in headers):
        raise AssertionError("a reply carries both In-Reply-To and References")
    if "In-Reply-To" in headers:
        parent = headers["In-Reply-To"]
        if headers["References"] != parent:
            raise AssertionError("References must repeat the In-Reply-To value")
        if parent != "PARENT_ID" and not _MESSAGE_ID.fullmatch(parent):
            raise AssertionError(f"PARENT_ID must be an internetMessageId: {parent!r}")


def quote_pair(text: str) -> str | None:
    """Return the first two quotation marks with only spaces between them, or None.

    `" "`, `' '` or a typographic pair such as U+201D, a space and U+201C all count; quotes
    around words, an empty `""` and quotes on either side of a line break do not.
    """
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


def _check_addresses(value: str, placeholder: str, *, single: bool) -> None:
    if value == placeholder:
        return
    addresses = value.split(", ")
    if single and len(addresses) != 1:
        raise AssertionError(f"From is the one mailbox address: {value!r}")
    for address in addresses:
        if not _ADDRESS.fullmatch(address):
            raise AssertionError(f"addresses are plain ASCII, separated by ', ': {value!r}")
