"""Shared facts and parsers for the Runway skill tests.

The constants here are the single test-side statement of the command policy and the cost
table. Every document is checked against them, so a change to the allowed requests, a model,
a ratio, a duration or a price has to change this file, policy.py, the documents and AGENTS.md
together.
"""

from __future__ import annotations

import functools
import json
import re
import shutil
import subprocess
import unicodedata
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "skills" / "runway"
SKILL_MD = SKILL_DIR / "SKILL.md"
COMMANDS_MD = SKILL_DIR / "commands.md"
SAFETY_MD = SKILL_DIR / "safety.md"
SETUP_MD = SKILL_DIR / "setup.md"
README_MD = ROOT / "README.md"
AGENTS_MD = ROOT / "AGENTS.md"
CATALOG_JSON = ROOT / "catalog.json"
PLUGIN_JSON = ROOT / "plugin.json"

# Every document the tests read for command forms, fences and terminal lines.
DOCUMENTS = (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON)

PLUGIN_ID = "ai.branespace.skill.runway"
SKILL_NAME = "runway"
IGNORED_NAMES = frozenset({"__pycache__", ".ruff_cache", ".venv", ".git", ".DS_Store"})

# The byte-exact prefix: CURL, fourteen fixed arguments, CONFIG, then the one version header
# that Runway requires on every request (2024-11-06 is the only version its reference lists).
VERSION_HEADER = "X-Runway-Version: 2024-11-06"
PREFIX = (
    "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
    "--fail-with-body", "--max-time", "90", "--max-filesize", "700000", "-K", "CONFIG",
    "-H", VERSION_HEADER,
)
CONFIG_INDEX = PREFIX.index("CONFIG")
API = "https://api.dev.runwayml.com/v1/"

# Each form's route after API, in the documented order. ORG and TASK are GETs of the URL
# alone; USAGE posts `{}`; the three generations post one body; CANCEL is `-X DELETE` on the
# task's URL, which TASK shares.
ROUTES = {
    "ORG": "organization",
    "USAGE": "organization/usage",
    "TASK": "tasks/TASK_ID",
    "IMAGE": "text_to_image",
    "TEXT_VIDEO": "text_to_video",
    "IMAGE_VIDEO": "image_to_video",
    "CANCEL": "tasks/TASK_ID",
}
FORMS = tuple(ROUTES)
READS = ("ORG", "USAGE", "TASK")
# The forms that spend credits: an unclear outcome is never repeated.
CREATES = ("IMAGE", "TEXT_VIDEO", "IMAGE_VIDEO")
WRITES = (*CREATES, "CANCEL")
BODY_NAMES = {"IMAGE": "IMAGE_BODY", "TEXT_VIDEO": "TEXT_VIDEO_BODY",
              "IMAGE_VIDEO": "IMAGE_VIDEO_BODY"}
USAGE_BODY = "{}"
TAILS = {
    "ORG": (API + ROUTES["ORG"],),
    "USAGE": ("--json", USAGE_BODY, API + ROUTES["USAGE"]),
    "TASK": (API + ROUTES["TASK"],),
    **{form: ("--json", BODY_NAMES[form], API + ROUTES[form]) for form in CREATES},
    "CANCEL": ("-X", "DELETE", API + ROUTES["CANCEL"]),
}

# A task's ID as Runway's examples show it: a lower-case UUID.
TASK_ID_PATTERN = "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
URL_VALUES = {"TASK_ID": TASK_ID_PATTERN}

# Models and their values, from Runway's OpenAPI document and the SDKs (API version
# 2024-11-06, runwayml 5.22.0 and @runwayml/sdk 4.22.0), read on 2026-10-15.
MODELS = {
    "IMAGE": ("gen4_image", "gen4_image_turbo"),
    "TEXT_VIDEO": ("gen4.5", "veo3.1", "veo3.1_fast"),
    "IMAGE_VIDEO": ("gen4.5", "gen4_turbo", "veo3.1", "veo3.1_fast"),
}
ALL_MODELS = ("gen4_image", "gen4_image_turbo", "gen4.5", "gen4_turbo", "veo3.1", "veo3.1_fast")
VEO = ("veo3.1", "veo3.1_fast")
IMAGE_RATIOS = (
    "1024:1024", "1080:1080", "1168:880", "1360:768", "1440:1080", "1080:1440", "1808:768",
    "1920:1080", "1080:1920", "2112:912", "1280:720", "720:1280", "720:720", "960:720",
    "720:960", "1680:720",
)
GEN45_TEXT_RATIOS = ("1280:720", "720:1280")
GEN4_VIDEO_RATIOS = ("1280:720", "720:1280", "1104:832", "960:960", "832:1104", "1584:672")
VEO_RATIOS = ("1280:720", "720:1280", "1080:1920", "1920:1080")
RATIOS = {
    ("IMAGE", "gen4_image"): IMAGE_RATIOS,
    ("IMAGE", "gen4_image_turbo"): IMAGE_RATIOS,
    ("TEXT_VIDEO", "gen4.5"): GEN45_TEXT_RATIOS,
    ("TEXT_VIDEO", "veo3.1"): VEO_RATIOS,
    ("TEXT_VIDEO", "veo3.1_fast"): VEO_RATIOS,
    ("IMAGE_VIDEO", "gen4.5"): GEN4_VIDEO_RATIOS,
    ("IMAGE_VIDEO", "gen4_turbo"): GEN4_VIDEO_RATIOS,
    ("IMAGE_VIDEO", "veo3.1"): VEO_RATIOS,
    ("IMAGE_VIDEO", "veo3.1_fast"): VEO_RATIOS,
}
GEN4_SECONDS = tuple(range(2, 11))
VEO_SECONDS = (4, 6, 8)
SECONDS = {"gen4.5": GEN4_SECONDS, "gen4_turbo": GEN4_SECONDS, "veo3.1": VEO_SECONDS,
           "veo3.1_fast": VEO_SECONDS}
# Reference images of a text-to-image body: gen4_image takes 0 to 3 (none means no key),
# gen4_image_turbo 1 to 3.
REFERENCES = {"gen4_image": (0, 3), "gen4_image_turbo": (1, 3)}
# Frames of an image-to-video body: the gen4 models take a first frame; Veo a first frame and
# optionally a last one (never a last frame alone).
FRAMES = {"gen4.5": (("first",),), "gen4_turbo": (("first",),),
          "veo3.1": (("first",), ("first", "last")),
          "veo3.1_fast": (("first",), ("first", "last"))}
MAX_SEED = 4294967295
MAX_PROMPT_UNITS = 1000
MIN_URL = 13
MAX_URL = 2048
TAG_PATTERN = "[a-z][a-z0-9_]{2,15}"


def _image_line(model: str, count: int) -> str:
    references = ",".join('{"uri":"URL","tag":"TAG"}' for _ in range(count))
    tail = f',"referenceImages":[{references}]' if count else ""
    return f'{{"model":"{model}","promptText":"PROMPT","ratio":"RATIO"{tail}}}'


def _video_line(model: str, frames: tuple[str, ...]) -> str:
    image = ""
    if frames:
        image = ',"promptImage":[' + ",".join(
            f'{{"uri":"URL","position":"{position}"}}' for position in frames) + "]"
    audio = ',"audio":AUDIO' if model in VEO else ""
    return (f'{{"model":"{model}","promptText":"PROMPT"{image},"ratio":"RATIO",'
            f'"duration":SECONDS{audio}}}')


# The body lines SKILL.md shows, by form, in the documented order; a seed adds `,"seed":SEED`
# right before the final `}`.
BODY_LINES = {
    "IMAGE": tuple(
        _image_line(model, count)
        for model in MODELS["IMAGE"]
        for count in range(REFERENCES[model][0], REFERENCES[model][1] + 1)
    ),
    "TEXT_VIDEO": tuple(_video_line(model, ()) for model in MODELS["TEXT_VIDEO"]),
    "IMAGE_VIDEO": tuple(
        _video_line(model, frames) for model in MODELS["IMAGE_VIDEO"] for frames in FRAMES[model]
    ),
}
SEED_SUFFIX = ',"seed":SEED}'
PLACEHOLDER_BODIES = {
    form: (*lines, *(line[:-1] + SEED_SUFFIX for line in lines))
    for form, lines in BODY_LINES.items()
}

MAX_ARGUMENTS = 128
MAX_ARGUMENT_BYTES = 8192
MAX_BODY_BYTES = 8192
MAX_FILESIZE = 700000

# The prices from Runway's pricing page, read on PRICE_DATE, in credits of $0.01: per image,
# or per second of video, with and without audio for Veo. Runway charges gen4_image 5 credits
# for a 720p image and 8 for a 1080p image without saying which ratios count as 720p, so the
# skill states the higher figure for every ratio.
PRICE_DATE = "2026-10-15"
IMAGE_PRICES = {"gen4_image": 8, "gen4_image_turbo": 2}
SECOND_PRICES = {"gen4.5": 12, "gen4_turbo": 5}
VEO_PRICES = {"veo3.1": (40, 20), "veo3.1_fast": (15, 10)}
GEN4_IMAGE_720P = 5


def cost(model: str, seconds: int | None = None, audio: bool | None = None) -> int:
    """The credits the skill states for one generation."""
    if model in IMAGE_PRICES:
        return IMAGE_PRICES[model]
    if model in SECOND_PRICES:
        return SECOND_PRICES[model] * seconds
    with_audio, without = VEO_PRICES[model]
    return (with_audio if audio else without) * seconds


def usd(credits: int) -> str:
    return f"${credits // 100}.{credits % 100:02d}"


def _alternatives(values: list[str]) -> str:
    return ", ".join(values[:-1]) + " or " + values[-1]


def _cost_rows() -> tuple[str, ...]:
    rows = ["| Model | Requests | Credits | US dollars |", "| --- | --- | --- | --- |"]
    for model, price in IMAGE_PRICES.items():
        rows.append(f"| `{model}` | IMAGE | {price} per image | {usd(price)} |")
    for model, price in SECOND_PRICES.items():
        forms = ", ".join(form for form in CREATES if model in MODELS[form])
        low, high = cost(model, 2), cost(model, 10)
        rows.append(f"| `{model}` | {forms} | {price} per second: {low} to {high} for 2 to 10 "
                    f"seconds | {usd(low)} to {usd(high)} |")
    for model, (with_audio, without) in VEO_PRICES.items():
        loud = [str(cost(model, s, True)) for s in VEO_SECONDS]
        quiet = [str(cost(model, s, False)) for s in VEO_SECONDS]
        loud_usd = [usd(cost(model, s, True)) for s in VEO_SECONDS]
        quiet_usd = [usd(cost(model, s, False)) for s in VEO_SECONDS]
        rows.append(
            f"| `{model}` | TEXT_VIDEO, IMAGE_VIDEO | {with_audio} per second with audio: "
            f"{_alternatives(loud)} for 4, 6 or 8 seconds; {without} per second without: "
            f"{_alternatives(quiet)} | {_alternatives(loud_usd)} with audio; "
            f"{_alternatives(quiet_usd)} without |"
        )
    return tuple(rows)


# The cost table that SKILL.md, README.md and safety.md each show, row for row.
COST_ROWS = _cost_rows()

# The lines the user runs in their own terminal, in README.md and setup.md. zsh, the default
# shell on macOS, reads an unquoted word that starts with `=` as a command lookup, and the
# header's space needs quotes.
CONFIG_HOME = "~/.config/brane-runway"
CONFIG_FILE = CONFIG_HOME + "/runway.curl"
CHECK_LINE = (
    "curl -q --proto '=https' --proto-redir '=https' --max-redirs 0 -sS --fail-with-body "
    f"--max-time 90 --max-filesize 700000 -K {CONFIG_FILE} -H '{VERSION_HEADER}' "
    f"{API}organization"
)
ENV_LINE = (
    "env | grep -oiE "
    "'^(https?_proxy|all_proxy|no_proxy|ssl_cert_file|ssl_cert_dir|curl_ca_bundle)='"
)
# The key's check, in the loop: it keeps the key only if it is 132 characters, `key_` and then only
# the lower-case hexadecimal digits, listed one by one so that no locale's collation widens a range
# (Runway's troubleshooting page: `key_` followed by 128 hexadecimal characters).
KEY_ALPHABET = "0123456789abcdef"
KEY_LENGTH = 132
# What the key lines show when they wait for the key.
KEY_PROMPT = "Runway API key (hidden), then Return: "
KEY_CHECK_LINE = (
    f'RW_KEY=; while [ -z "$RW_KEY" ]; do printf \'{KEY_PROMPT}\'; '
    "read -rs RW_KEY || { RW_KEY=; break; }; printf '\\n'; "
    f'case "${{#RW_KEY}} $RW_KEY" in "{KEY_LENGTH} key_"*[^{KEY_ALPHABET}]*) RW_KEY= ;; '
    f'"{KEY_LENGTH} key_"*) ;; *) RW_KEY= ;; esac; done'
)
# Written in one block, in this order. The parentheses make the shell read the whole pasted block
# before it runs any line, so `read -rs` waits for the key even in a shell that runs pasted lines
# one at a time (macOS's bash 3.2), and make the block a subshell, so the key and the umask end with
# it however it ends. Its first line turns off tracing and exporting and drops the name, for the
# block only. Its second turns off job control in the block and makes it ignore Control-Z: stopped
# at the prompt and resumed with `fg`, it would show the key as it is pasted, and with job control
# on, as zsh with POSIX_JOBS leaves it, zsh would refuse the trap. It also drops a DEBUG trap
# inherited from a bash with functrace or extdebug, which in bash 5.1 and 5.2 gives the terminal
# back to the user's shell after `mkdir` and `chmod`, so the block still asks but stops in
# `read -rs`, and a key pasted then goes to the user's shell. Its `ulimit -c 0` keeps the block and
# its commands from leaving a core file, which would hold the key. The key is read in a loop that
# shows its prompt and asks again after an empty line, so the Return that the user presses after
# pasting the block is harmless whether or not the shell is already running it, and after anything
# that cannot be the key, such as `fg` typed after Control-Z or a line of the block pasted a second
# time, after which the key pasted next would run as a command. `trap - TSTP` after the loop lets
# Control-Z stop the block again (under the trap, zsh hung after Control-Z during `rm`), the next
# line says that nothing was saved if the loop ended without a key, and the last line writes the
# file only when a key was entered and otherwise ends with status 0, which keeps a shell with
# errexit open; `command` skips an alias or a function named rm. The key is read without echo and
# written by the shell's own printf, so it is in no command line, no history and no other process's
# argv.
KEY_LINES = (
    "(",
    "set +x +a; unset RW_KEY",
    "set +m; trap '' TSTP; trap - DEBUG; ulimit -c 0",
    f"mkdir -p -m 700 {CONFIG_HOME}",
    f"chmod 700 {CONFIG_HOME}",
    "umask 077",
    KEY_CHECK_LINE,
    "trap - TSTP",
    "[ -n \"$RW_KEY\" ] || printf '\\nNothing was saved.\\n'",
    f'[ -z "$RW_KEY" ] || {{ command rm -f {CONFIG_FILE} && '
    f'printf \'header = "Authorization: Bearer %s"\\n\' "$RW_KEY" >| {CONFIG_FILE} && '
    f"chmod 600 {CONFIG_FILE}; }}",
    ")",
)
USER_TERMINAL_LINES = frozenset(
    {
        "curl --version",
        "command -v curl",
        ENV_LINE,
        *KEY_LINES,
        f"ls -ld {CONFIG_HOME} {CONFIG_FILE}",
        CHECK_LINE,
        f"rm {CONFIG_FILE}",
    }
)
# README.md's local install lines, which are not part of the skill's setup.
INSTALL_LINES = frozenset(
    {
        "export BRANESPACE_CORE=/absolute/path/to/branespace",
        "export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins",
        "export BRANESPACE_HOME=/absolute/path/to/existing-home",
        *(
            f'"$BRANESPACE_CORE/.venv/bin/branespace" plugins {verb} {PLUGIN_ID} '
            f'--home "$BRANESPACE_HOME"{roots}'
            for verb, roots in (
                ("install", ' --plugin-source-root "$BRANESPACE_PLUGINS"'),
                ("enable", ""),
                ("activate", ' --plugin-source-root "$BRANESPACE_PLUGINS"'),
            )
        ),
    }
)
# AGENTS.md's verification commands, its only fenced lines.
VERIFICATION_LINES = (
    'PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover'
    " -s tests -t .",
    '"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .',
)

_FENCE = re.compile(r"^ *```([a-z]*)\n(.*?)^ *```$", re.DOTALL | re.MULTILINE)
# Letters that Unicode classes as Lo but that show nothing: the Hangul fillers.
_INVISIBLE_LETTERS = frozenset({"\u115f", "\u1160", "\u3164", "\uffa0"})
# Marks that show nothing (the combining grapheme joiner, the Khmer inherent vowels, the
# Mongolian free variation selectors, the variation selectors VS1 to VS256 and the Khitan small
# script filler U+16FE4), and two symbols of category So that show nothing: the blank Braille
# pattern and the musical null notehead U+1D159. The list is best-effort: the Agent's rule to
# point out every character that is not plain ASCII stays the backstop.
_INVISIBLE_MARKS = frozenset(
    {
        "\u034f", "\u17b4", "\u17b5", "\u2800", "\U00016fe4", "\U0001d159",
        *map(chr, range(0x180B, 0x1810)),
        *map(chr, range(0xFE00, 0xFE10)),
        *map(chr, range(0xE0100, 0xE01F0)),
    }
)
# VS16 asks for the emoji form of the character before it, so it shows only right after an
# emoji or symbol that has one, as in U+2764 U+FE0F. Anywhere else it shows nothing.
_EMOJI_SELECTOR = "\ufe0f"


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def load_manifest() -> dict:
    return json.loads(read_text(PLUGIN_JSON))


def normalized(text: str) -> str:
    return " ".join(text.split())


def fenced_blocks(text: str, language: str) -> list[str]:
    return [body for lang, body in _FENCE.findall(text) if lang == language]


def fence_languages(text: str) -> list[str]:
    """The language of every fenced block the fence parser recognises, "" when untagged."""
    return [lang for lang, _ in _FENCE.findall(text)]


def fence_markers(text: str) -> int:
    """Every line that opens or closes a fence, whether or not the parser recognises it."""
    return len(re.findall(r"^ *```", text, re.MULTILINE))


def without_fences(text: str) -> str:
    return _FENCE.sub("", text)


def json_blocks(path: Path) -> list[object]:
    return [json.loads(block) for block in fenced_blocks(read_text(path), "json")]


def requests_in(path: Path) -> list[dict]:
    return [
        block for block in json_blocks(path) if isinstance(block, dict) and "executable" in block
    ]


def sh_lines(path: Path) -> list[str]:
    """Every non-empty line of the sh blocks, without the indentation of a list item."""
    return [
        line.strip()
        for block in fenced_blocks(read_text(path), "sh")
        for line in block.splitlines()
        if line.strip()
    ]


def section(text: str, heading: str) -> str:
    start = text.index(heading + "\n")
    end = text.find("\n## ", start + len(heading))
    return text[start : end if end >= 0 else len(text)]


def bullets(text: str) -> list[str]:
    """The top-level bullets of a list, each joined into one normalized line."""
    items: list[str] = []
    for line in text.splitlines():
        if line.startswith("- "):
            items.append(line[2:])
        elif line.startswith("  ") and items:
            items[-1] += " " + line.strip()
    return [normalized(item) for item in items]


def table_rows(text: str) -> list[str]:
    """Every line of a Markdown table."""
    return [line for line in text.splitlines() if line.startswith("|")]


def skill_files() -> list[str]:
    return sorted(
        path.relative_to(ROOT).as_posix()
        for path in (ROOT / "skills").rglob("*")
        if path.is_file() and path.name not in IGNORED_NAMES
    )


def _hidden(character: str) -> bool:
    return (
        (character != " " and unicodedata.category(character)[0] in {"C", "Z"})
        or character in _INVISIBLE_LETTERS
        or character in _INVISIBLE_MARKS
    )


def hidden_characters(text: str) -> list[str]:
    """Control, format, private-use, surrogate, unassigned and separator characters, apart from
    the ASCII space, the invisible Hangul fillers and marks, the blank Braille pattern, the
    musical null notehead, and the emoji selector U+FE0F unless it follows a visible emoji or
    symbol (So)."""
    found = []
    previous = ""
    for character in text:
        if character == _EMOJI_SELECTOR:
            if not previous or unicodedata.category(previous) != "So" or _hidden(previous):
                found.append(character)
        elif _hidden(character):
            found.append(character)
        previous = character
    return found


def utf16_units(text: str) -> int:
    """Runway counts a prompt in UTF-16 code units: a character outside the BMP counts twice."""
    return sum(2 if ord(character) > 0xFFFF else 1 for character in text)


def compact(value: object) -> str:
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False)


def image_body(model: str = "gen4_image", prompt: str = "A red lamp on a desk",
               ratio: str = "1280:720", references: list[tuple[str, str]] | None = None,
               seed: int | None = None, **changes: object) -> str:
    """An IMAGE body in the documented key order."""
    body: dict[str, object] = {"model": model, "promptText": prompt, "ratio": ratio}
    if references is not None:
        body["referenceImages"] = [{"uri": uri, "tag": tag} for uri, tag in references]
    if seed is not None:
        body["seed"] = seed
    body.update(changes)
    return compact(body)


def video_body(model: str = "gen4.5", prompt: str = "Waves at dusk", ratio: str = "1280:720",
               seconds: object = 5, audio: object = None,
               frames: list[tuple[str, str]] | None = None, seed: int | None = None,
               **changes: object) -> str:
    """A TEXT_VIDEO body, or with frames an IMAGE_VIDEO body, in the documented key order."""
    body: dict[str, object] = {"model": model, "promptText": prompt}
    if frames is not None:
        body["promptImage"] = [{"uri": uri, "position": position} for uri, position in frames]
    body.update(ratio=ratio, duration=seconds)
    if audio is not None:
        body["audio"] = audio
    if seed is not None:
        body["seed"] = seed
    body.update(changes)
    return compact(body)


def url(form: str, **values: str) -> str:
    """The URL of one form, with the given values replacing its placeholders."""
    route = ROUTES[form]
    for name, value in values.items():
        if name not in URL_VALUES or name not in route:
            raise KeyError(name)
        route = route.replace(name, value)
    return API + route


def request(
    form: str, *, config: str = "CONFIG", curl: str = "CURL", body: str | None = None,
    **values: str,
) -> tuple[str, ...]:
    """A whole argument list for one form; a generation takes its placeholder name by
    default."""
    head = (curl, *PREFIX[1:CONFIG_INDEX], config, *PREFIX[CONFIG_INDEX + 1 :])
    if form in BODY_NAMES:
        return (*head, "--json", BODY_NAMES[form] if body is None else body, url(form, **values))
    if body is not None:
        raise ValueError(f"{form} takes no body")
    return (*head, *TAILS[form][:-1], url(form, **values))


# ---------------------------------------------------------------------------------------------
# Mentions of forbidden curl options, routes, hosts, schemes, models and body keys outside
# fences

ALLOWED_OPTIONS = frozenset(
    {
        "-q", "--proto", "--proto-redir", "--max-redirs", "-sS", "--fail-with-body",
        "--max-time", "--max-filesize", "-K", "-H", "--json", "-X", "--version",
    }
)
# Body keys the skill never sends, counted where a document names them as code.
FORBIDDEN_KEYS = frozenset(
    {"contentModeration", "publicFigureThreshold", "outputFormat", "proresProfile",
     "negativePrompt"}
)
# Models the skill never names as usable, counted where a document names them as code.
FORBIDDEN_MODELS = frozenset(
    {"gen3a_turbo", "gen4_aleph", "aleph2", "aleph2_alpha", "act_two", "veo3", "upscale_v1",
     "gpt_image_2", "seedance2", "kling3.0_pro", "gemini_image3_pro"}
)
_FORBIDDEN_ROUTES = (
    "uploads", "video_to_video", "image_upscale", "video_upscale", "video_to_hdr",
    "character_performance", "sound_effect", "speech_to_speech", "text_to_speech",
    "voice_dubbing", "voice_isolation", "voices", "avatars", "avatar_conversations",
    "avatar_usage", "avatar_videos", "documents", "realtime_sessions", "generate", "routers",
    "recipes", "workflows", "workflow_invocations", "webapp",
)
_OPTION = re.compile(r"(?<![\w./@=-])(--?[A-Za-z][A-Za-z0-9-]*)")
_FILE_MODE = re.compile(r"-[r-][w-][x-][r-][w-][x-][r-][w-][x-]")
# Other API versions and the routes of the developer API that this skill never uses.
_ROUTE = re.compile(
    r"/v(?!1/)[0-9]+/"
    r"|/(?:v1/)?(?:organization/)?(?:" + "|".join(_FORBIDDEN_ROUTES) + r")(?![\w-])"
)
# Runway's other hosts: the API without `dev`, the MCP servers, the developer portal, the
# docs, the sign-in host and the output links' CDN.
_HOST = re.compile(
    r"(?<![\w.-])(?:api\.runwayml\.com|mcp\.runwayml\.com|dev\.runwayml\.com|dev\.runway\.com"
    r"|docs\.dev\.runwayml\.com|auth\.runwayml\.com|runwayml\.com|runway\.com"
    r"|[\w-]+\.cloudfront\.net)\b"
)
_SCHEME = re.compile(
    r"(?<![\w.+-])(?:(?:file|ftp|gopher|dict|ldap|telnet|imaps?|smtps?|pop3s?|runway)://"
    r"|data:image|http://)"
)
_AT_FILE = re.compile(
    r"(?:-H|--header|--json|-d|--data[a-z-]*|-T|-F|-K|--config|--variable|--url-query)"
    r"\s+[A-Za-z_]*@"
)
_CODE_SPAN = re.compile(r'`"?([A-Za-z][A-Za-z0-9_.-]*)"?`')


def forbidden_mentions(text: str) -> Counter:
    """Count forbidden curl options, routes, hosts, schemes, models and body keys outside fences.

    `command -v`, `read -rs`, `rm -f` and `ulimit -c` are shell commands the user runs in their
    own terminal, not curl options.
    """
    prose = without_fences(text)
    for command in ("command -v", "read -rs", "rm -f", "ulimit -c"):
        prose = re.sub(rf"\b{re.escape(command)}\b", command.split()[0], prose)
    counted: Counter = Counter()
    for option in _OPTION.findall(prose):
        if option not in ALLOWED_OPTIONS and not _FILE_MODE.fullmatch(option):
            counted[option] += 1
    for pattern in (_ROUTE, _HOST, _SCHEME):
        for match in pattern.finditer(prose):
            counted[match.group(0)] += 1
    for _ in _AT_FILE.findall(prose):
        counted["@file"] += 1
    for name in _CODE_SPAN.findall(prose):
        if name in FORBIDDEN_KEYS or name in FORBIDDEN_MODELS:
            counted["`" + name + "`"] += 1
    return counted


# The shells and the terminal that the setup tests run the user's lines in.
@functools.cache
def _locales() -> tuple[str, ...]:
    """C and a UTF-8 locale that bash accepts here: en_US.UTF-8, as on macOS, or else C.UTF-8,
    as in a python:3.14-slim container, which has no en_US.UTF-8."""
    for name in ("en_US.UTF-8", "C.UTF-8"):
        probe = subprocess.run(
            [shutil.which("bash") or "bash", "--noprofile", "--norc", "-c", ":"],
            env={"PATH": "/usr/bin:/bin", "LANG": name, "LC_ALL": name},
            capture_output=True, text=True, check=False,
        )
        if probe.returncode == 0 and not probe.stderr:
            return ("C", name)
    return ("C",)


def _shells() -> dict[str, list[str]]:
    """bash, and zsh where it is installed, each without the user's startup files."""
    shells = {}
    for name, options in (("bash", ["--noprofile", "--norc", "-c"]), ("zsh", ["-f", "-c"])):
        program = shutil.which(name)
        if program:
            shells[name] = [program, *options]
    return shells


def _pty_variants(case: unittest.TestCase) -> dict[str, tuple[str, list[str], str]]:
    """bash without bracketed paste, as macOS's bash 3.2 runs, also with a DEBUG trap under set -T
    or extdebug, and with it on where bash is 4.4 or later; where installed, zsh with and without
    bracketed paste and zsh with POSIX_JOBS, which leaves job control on in the block; each starting
    from umask 022 so that CHECK shows whether the block's umask 077 stayed behind."""
    history_on = "SAVEHIST=100 HISTSIZE=100; setopt INC_APPEND_HISTORY; umask 022"
    shells = _shells()
    case.assertIn("bash", shells)
    # bash 5 turns bracketed paste on; off, it runs pasted lines one at a time as macOS's bash
    # 3.2 does, which ignores the setting.
    bash_prelude = "umask 022; bind 'set enable-bracketed-paste off' 2>/dev/null"
    variants = {"bash": ("bash", ["--noprofile", "--norc", "-i"], bash_prelude)}
    # functrace or extdebug with a DEBUG trap, as bash-preexec can set them: the block inherits the
    # trap (not with extdebug alone in bash 3.2), which in bash 5.1 and 5.2 gives the terminal back
    # to the shell after `mkdir` and `chmod`, and in any bash sees the key in $_ once saved.
    for name, option in (("functrace", "set -T"), ("extdebug", "shopt -s extdebug")):
        debug = f"{bash_prelude}; {option}; trap 'echo \"$_\" >>~/dbg' DEBUG"
        variants[f"bash, {name} and a DEBUG trap"] = ("bash", variants["bash"][1], debug)
    # One variant keeps bracketed paste on where bash has it (4.4 and later; default from 5.1).
    version = subprocess.run([shells["bash"][0], "--noprofile", "--norc", "-c",
                              'echo "${BASH_VERSINFO[@]:0:2}"'], capture_output=True, text=True,
                             check=False).stdout.split()
    if tuple(int(part) for part in version if part.isdigit()) >= (4, 4):
        variants["bash, bracketed paste"] = ("bash", ["--noprofile", "--norc", "-i"],
                                             "umask 022; bind 'set enable-bracketed-paste on'")
    if "zsh" in shells:
        variants["zsh, bracketed paste"] = ("zsh", ["-f", "-i"], history_on)
        variants["zsh, no bracketed paste"] = ("zsh", ["-f", "-i"],
                                               history_on + "; unset zle_bracketed_paste")
        variants["zsh, POSIX_JOBS"] = ("zsh", ["-f", "-i"], history_on + "; setopt POSIX_JOBS")
    return variants


def _terminal(home: str) -> dict[str, str]:
    return {
        "HOME": home, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color", "LANG": "C",
        "PS1": "$ ", "HISTFILE": str(Path(home, "history")),
    }
