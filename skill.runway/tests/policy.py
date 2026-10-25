"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's key file in their home folder and the version header, one URL that is one of
the documented URLs character for character with only a task ID filled in, `{}` for the usage
read, `-X DELETE` only on a task URL, and for the three generations one `--json` body that is
one documented line per model, with the prompt, ratio, duration, audio, seed, tag and image-link
rules (the Runway kick-start's models.py and http_client.py, narrowed to what a reviewer can
read in the approval dialog). The documents' placeholders are accepted only together, never
mixed with real values.
"""

from __future__ import annotations

import json
import re

from tests.support import (
    API,
    BODY_NAMES,
    CONFIG_INDEX,
    CREATES,
    FRAMES,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    MAX_PROMPT_UNITS,
    MAX_SEED,
    MAX_URL,
    MIN_URL,
    MODELS,
    PLACEHOLDER_BODIES,
    PREFIX,
    RATIOS,
    REFERENCES,
    ROUTES,
    SECONDS,
    TAG_PATTERN,
    URL_VALUES,
    USAGE_BODY,
    VEO,
    compact,
    hidden_characters,
    utf16_units,
)

_CURL_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*curl")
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
# skill's key file; never /Users/Shared, which every account can write to (in any case, since
# macOS file systems usually ignore it).
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-runway/runway\.curl"
)
# /usr/bin/env would set a leading NAME=value as an environment variable, such as CURL_HOME or
# a proxy, and curl would take one anywhere else as one more URL.
_ENV_ASSIGNMENT = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
# curl expands these into several requests unless -g is given, which the forms never do.
_GLOB = frozenset("[]{}")
_TAG = re.compile(TAG_PATTERN)
# An image link's host: at least two labels of letters, digits and `-`, not starting or ending
# with `-`, the last one starting with a letter, so that no IP address passes.
_LABEL = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
_LAST_LABEL = re.compile(r"[A-Za-z](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?")
# The characters an image link may hold: printable ASCII without space, `"`, `\`, `<`, `>`,
# `^`, a backtick, `{`, `}`, `|`, `[` and `]` (RFC 3986 leaves them out or reserves them for IP
# literals), `@` (a user name) and `#` (a fragment).
_LINK_CHARACTERS = re.compile(r"[A-Za-z0-9._~:/?!$&'()*+,;=%-]+")
_PERCENT = re.compile(r"%(?![0-9A-Fa-f]{2})")
# The keys of each documented body line, by form and model, before an optional seed.
_KEYS = {
    ("IMAGE", "gen4_image"): (("model", "promptText", "ratio"),
                              ("model", "promptText", "ratio", "referenceImages")),
    ("IMAGE", "gen4_image_turbo"): (("model", "promptText", "ratio", "referenceImages"),),
    **{("TEXT_VIDEO", model): (("model", "promptText", "ratio", "duration"),)
       for model in ("gen4.5",)},
    **{("TEXT_VIDEO", model): (("model", "promptText", "ratio", "duration", "audio"),)
       for model in VEO},
    **{("IMAGE_VIDEO", model): (("model", "promptText", "promptImage", "ratio", "duration"),)
       for model in ("gen4.5", "gen4_turbo")},
    **{("IMAGE_VIDEO", model): (("model", "promptText", "promptImage", "ratio", "duration",
                                 "audio"),)
       for model in VEO},
}


def _pattern(route: str) -> re.Pattern[str]:
    """A route as an exact pattern: its text escaped, each placeholder as itself or a value."""
    pattern = re.escape(route)
    for name, value in URL_VALUES.items():
        pattern = pattern.replace(name, f"(?P<{name}>{name}|{value})")
    return re.compile(pattern)


_PATTERNS = {form: _pattern(route) for form, route in ROUTES.items()}
# Which forms each tail may be: a URL alone, `--json` with a body, or `-X DELETE`.
_URL_FORMS = {"read": ("ORG", "TASK"), "body": ("USAGE", *CREATES), "cancel": ("CANCEL",)}


class PolicyError(AssertionError):
    """A request outside the documented forms."""


def _fail(message: str) -> None:
    raise PolicyError(message)


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the form of one documented request, or raise AssertionError."""
    arguments = tuple(arguments)
    if len(arguments) > MAX_ARGUMENTS:
        _fail(f"more than {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if _utf8_size(argument) > MAX_ARGUMENT_BYTES:
            _fail(f"argument over {MAX_ARGUMENT_BYTES} bytes")
        if _ENV_ASSIGNMENT.match(argument):
            _fail(f"environment assignment {argument!r} in {arguments!r}")
    placeholder = _check_program(arguments)
    if (
        len(arguments) <= len(PREFIX)
        or arguments[1:CONFIG_INDEX] != PREFIX[1:CONFIG_INDEX]
        or arguments[CONFIG_INDEX + 1 : len(PREFIX)] != PREFIX[CONFIG_INDEX + 1 :]
    ):
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    _check_config(arguments[CONFIG_INDEX], placeholder)
    tail = arguments[len(PREFIX) :]
    if len(tail) == 1:
        return check_url(tail[0], kind="read", placeholder=placeholder)
    if len(tail) == 3 and tail[0] == "--json":
        form = check_url(tail[2], kind="body", placeholder=placeholder)
        return check_body(form, tail[1], placeholder=placeholder)
    if len(tail) == 3 and tail[:2] == ("-X", "DELETE"):
        return check_url(tail[2], kind="cancel", placeholder=placeholder)
    _fail(f"the tail is one URL, --json with one body and one URL, or -X DELETE and one task "
          f"URL: {tail!r}")
    raise AssertionError("unreachable")


def _utf8_size(text: str) -> int:
    """The size of an argument as UTF-8; a lone surrogate cannot be an argument at all."""
    try:
        return len(text.encode("utf-8"))
    except UnicodeEncodeError as error:
        raise PolicyError(f"an argument is valid UTF-8: {text!r}") from error


def _check_program(arguments: tuple[str, ...]) -> bool:
    """curl's absolute path, or the documents' placeholder; return whether it is the latter."""
    if arguments[:1] == ("CURL",):
        return True
    if arguments and _CURL_PATH.fullmatch(arguments[0]) and not _dot_parts(arguments[0]):
        if _SHARED_FOLDER.match(arguments[0]):
            _fail("curl never runs from a folder that other accounts or removable disks can "
                  f"fill: {arguments[0]!r}")
        return False
    _fail(f"request does not start with curl's absolute path: {arguments!r}")
    raise AssertionError("unreachable")


def _dot_parts(path: str) -> bool:
    return bool({".", ".."} & set(path.split("/")))


def _check_config(value: str, placeholder: bool) -> None:
    # A real curl with the placeholder would read a file named CONFIG in the working folder.
    if value == "CONFIG":
        if not placeholder:
            _fail(f"CONFIG is a placeholder; a real curl path needs the real file: {value!r}")
        return
    if not _CONFIG.fullmatch(value) or _dot_parts(value):
        _fail("-K takes the user's file in their home folder, /Users/NAME or /home/NAME, then "
              f"/.config/brane-runway/runway.curl: {value!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {value!r}")


# ---------------------------------------------------------------------------------------------
# The URL: one documented route, character for character, with only a task ID filled in


def check_url(url: str, *, kind: str, placeholder: bool = True) -> str:
    """Return the form whose URL this is: a read of the URL alone, the usage read or a
    generation with a body, or the cancel; a real command (placeholder False) carries no
    placeholder."""
    if not url.startswith(API):
        _fail(f"the last argument must start with {API}: {url!r}")
    if _GLOB & set(url):
        _fail(f"a URL never holds [, ], {{ or }}, which curl expands: {url!r}")
    route = url[len(API) :]
    for form in _URL_FORMS[kind]:
        match = _PATTERNS[form].fullmatch(route)
        if match:
            if not placeholder and any(value == name for name, value in match.groupdict().items()):
                _fail(f"a real command carries no placeholder in its URL: {url!r}")
            return form
    _fail(f"the URL is not one of the documented {kind} URLs: {url!r}")
    raise AssertionError("unreachable")


# ---------------------------------------------------------------------------------------------
# The bodies of the usage read and the three generations


def check_body(form: str, body: str, *, placeholder: bool = True) -> str:
    """Check one --json value for the route of `form` and return the form; a real command
    (placeholder False) carries no placeholder."""
    if form == "USAGE":
        if body != USAGE_BODY:
            _fail(f"the usage read's body is exactly {USAGE_BODY}: {body!r}")
        return form
    if body == BODY_NAMES[form] or body in PLACEHOLDER_BODIES[form]:
        if not placeholder:
            _fail(f"a placeholder body goes only with the placeholder CONFIG: {body!r}")
        return form
    if body in BODY_NAMES.values() or any(body in lines for lines in PLACEHOLDER_BODIES.values()):
        _fail(f"{body} does not belong to the {form} route")
    if not body.startswith("{") or _utf8_size(body) > MAX_BODY_BYTES:
        _fail(f"--json takes one JSON object of at most {MAX_BODY_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict):
        _fail("the body is a JSON object")
        raise AssertionError("unreachable")
    _compact(body, parsed)
    check_generation(form, parsed)
    return form


def check_generation(form: str, body: dict) -> None:
    """One documented line for this form and model, in order, with an optional last seed."""
    model = body.get("model")
    if not isinstance(model, str) or model not in MODELS[form]:
        _fail(f"{form} takes only the models {', '.join(MODELS[form])}: {model!r}")
        raise AssertionError("unreachable")
    keys = tuple(body)
    base = keys[:-1] if keys[-1:] == ("seed",) else keys
    if base not in _KEYS[(form, model)]:
        _fail(f"a {model} body for {form} has exactly the keys of one documented line, in "
              f"order: {list(body)}")
    check_prompt(body["promptText"])
    check_ratio(form, model, body["ratio"])
    if "referenceImages" in body:
        check_references(model, body["referenceImages"])
    if "promptImage" in body:
        check_frames(model, body["promptImage"])
    if "duration" in body:
        check_duration(model, body["duration"])
    if "audio" in body:
        check_audio(body["audio"])
    if "seed" in body:
        check_seed(body["seed"])


def check_ratio(form: str, model: str, value: object) -> None:
    ratios = RATIOS[(form, model)]
    if not isinstance(value, str) or value not in ratios:
        _fail(f"a {model} ratio for {form} is one of {', '.join(ratios)}: {value!r}")


def check_duration(model: str, value: object) -> None:
    """Whole seconds, a JSON integer: 2 to 10 for the gen4 models, 4, 6 or 8 for Veo."""
    if type(value) is not int or value not in SECONDS[model]:
        _fail(f"a {model} duration is a whole number of seconds in "
              f"{list(SECONDS[model])}: {value!r}")


def check_audio(value: object) -> None:
    if type(value) is not bool:
        _fail(f"audio is true or false: {value!r}")


def check_seed(value: object) -> None:
    if type(value) is not int or not 0 <= value <= MAX_SEED:
        _fail(f"a seed is a whole number from 0 to {MAX_SEED}: {value!r}")


def check_references(model: str, value: object) -> None:
    """1 to 3 reference images (1 to 3 for gen4_image when present), each a link and a tag."""
    low, high = REFERENCES[model]
    if not isinstance(value, list) or not max(low, 1) <= len(value) <= high:
        _fail(f"{model} takes {max(low, 1)} to {high} reference images: {value!r}")
        raise AssertionError("unreachable")
    for item in value:
        if not isinstance(item, dict) or tuple(item) != ("uri", "tag"):
            _fail(f"a reference image has exactly the keys uri and tag, in that order: {item!r}")
            raise AssertionError("unreachable")
        check_image_link(item["uri"])
        check_tag(item["tag"])
    if len({item["tag"] for item in value}) != len(value):
        _fail(f"the reference images repeat a tag: {value!r}")
    if len({item["uri"] for item in value}) != len(value):
        _fail(f"the reference images repeat a link: {value!r}")


def check_frames(model: str, value: object) -> None:
    """A first frame, and for Veo optionally a last frame, each a link and a position."""
    if not isinstance(value, list) or not all(isinstance(item, dict) for item in value):
        _fail(f"promptImage is a list of frames: {value!r}")
        raise AssertionError("unreachable")
    for item in value:
        if tuple(item) != ("uri", "position"):
            _fail(f"a frame has exactly the keys uri and position, in that order: {item!r}")
    positions = tuple(item["position"] for item in value)
    if positions not in FRAMES[model]:
        _fail(f"{model} takes the frames {list(FRAMES[model])}: {positions!r}")
    for item in value:
        check_image_link(item["uri"])


def check_tag(value: object) -> None:
    """3 to 16 lower-case ASCII letters, digits and `_`, starting with a letter."""
    if not isinstance(value, str) or not _TAG.fullmatch(value):
        _fail(f"a tag is 3 to 16 lower-case letters, digits and _, starting with a letter: "
              f"{value!r}")


def check_image_link(value: object) -> None:
    """An https image link of 13 to 2,048 printable ASCII characters on a domain name: no IP
    address, port, user name, fragment or broken percent-encoding."""
    if not isinstance(value, str) or not MIN_URL <= len(value) <= MAX_URL:
        _fail(f"an image link has {MIN_URL} to {MAX_URL} characters: {value!r}")
        raise AssertionError("unreachable")
    if not value.startswith("https://") or not _LINK_CHARACTERS.fullmatch(value):
        _fail(f"an image link is https and printable ASCII without spaces, quotes, @, # or "
              f"brackets: {value!r}")
    if _PERCENT.search(value):
        _fail(f"every % in an image link starts a two-digit hexadecimal escape: {value!r}")
    host = re.split(r"[/?]", value[len("https://") :], maxsplit=1)[0]
    labels = host.split(".")
    if (
        len(host) > 253
        or len(labels) < 2
        or not all(_LABEL.fullmatch(label) for label in labels[:-1])
        or not _LAST_LABEL.fullmatch(labels[-1])
    ):
        _fail(f"an image link's host is a domain name, never an IP address or a port: {value!r}")


def check_prompt(value: object) -> None:
    """The prompt: 1 to 1,000 UTF-16 code units of visible text, line breaks allowed, never
    blank, padded or holding an ASCII double quote or three spaces or three line breaks in a
    row."""
    if not isinstance(value, str) or not value.strip():
        _fail(f"a prompt is text of 1 to {MAX_PROMPT_UNITS} UTF-16 code units: {value!r}")
        raise AssertionError("unreachable")
    if "\r" in value or [c for c in hidden_characters(value) if c != "\n"]:
        _fail(f"a prompt has no control or invisible characters but line breaks: {value!r}")
    # Text after a quote inside the prompt could look like the body's own keys and values in the
    # approval dialog, such as a second "duration", so a prompt holds none.
    if '"' in value:
        _fail(f"a prompt holds no ASCII double quote: {value!r}")
    if utf16_units(value) > MAX_PROMPT_UNITS:
        _fail(f"a prompt has at most {MAX_PROMPT_UNITS} UTF-16 code units: {value!r}")
    if value != value.strip():
        _fail(f"a prompt starts or ends with a space or line break: {value!r}")
    if any(line.endswith(" ") for line in value.split("\n")):
        _fail(f"a prompt has a line that ends in a space: {value!r}")
    # The review's fenced blocks do not wrap, so a run of spaces or of blank lines can push the
    # rest of a prompt out of view.
    if "   " in value or "\n\n\n" in value:
        _fail(f"a prompt holds three spaces or three line breaks in a row: {value!r}")


# ---------------------------------------------------------------------------------------------
# Strict, compact JSON


def _strict_json(text: str) -> object:
    def reject_duplicates(pairs: list[tuple[str, object]]) -> dict:
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            _fail(f"JSON repeats a key: {text!r}")
        return dict(pairs)

    def reject_constant(name: str) -> None:
        _fail(f"JSON holds {name}")

    try:
        return json.loads(text, object_pairs_hook=reject_duplicates, parse_constant=reject_constant)
    except ValueError as error:
        raise PolicyError(f"not JSON: {text!r}") from error


def _compact(text: str, parsed: object) -> None:
    """The text is compact JSON: it re-serializes identically, with or without ASCII escapes."""
    if text not in {compact(parsed), json.dumps(parsed, separators=(",", ":"))}:
        _fail(f"the body is compact JSON: {text!r}")
