"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's key file in their home folder, one URL at the host that the key file's name pairs
with it, on one documented route, and for a translation one compact body with the documented keys,
1 to 10 texts of at most 2,000 characters together, without the ASCII double quote or hidden
characters. The documents' placeholders are accepted only together, never mixed with real values.
"""

from __future__ import annotations

import json
import re

from tests.support import (
    BODY_KEYS,
    FORMALITY,
    HOSTS,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_CHARACTERS,
    MAX_TEXTS,
    PREFIX,
    ROUTES,
    compact,
    hidden_characters,
)

_CURL_PATH = re.compile(r"/(?:[A-Za-z0-9._-]+/)*curl")
# Folders that other accounts, other computers or removable disks can fill, in any case, since
# macOS file systems usually ignore it: macOS's /System/Volumes also reaches /private and
# /Users/Shared through its Data volume, every account can write to its /Library/Caches and
# /Library/AppStore, its automounter puts network shares under /Network and /net, and its top-level
# dot folders such as /.vol, /.nofollow and /.resolve lead into any folder; Linux mounts removable
# disks under /media and /run/media and other disks under /mnt (WSL mounts Windows drives there),
# may share /run/lock and /run/shm, and its /proc leads into any folder (/proc/self/root/tmp is
# /tmp).
_SHARED_FOLDER = re.compile(
    r"/(?:\.[^/]*|tmp|private|var|dev|proc|mnt|volumes|system/volumes|network|net|media"
    r"|run/media|run/lock|run/shm|users/shared|library/caches|library/appstore)/",
    re.IGNORECASE,
)
# The user's home folder, /Users/NAME on macOS or /home/NAME on Linux, followed directly by one
# of the two key files of setup step 4; never /Users/Shared, which every account can write to.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-deepl/(?P<file>free|pro)"
    r"\.curl"
)
_OPTIONAL_KEYS = frozenset({"source_lang", "formality"})
# DeepL's language list writes codes such as de, en-US, es-419 and zh-Hans: two or three
# letters, then optionally a region of two letters or three digits or a script of four letters.
_LANGUAGE = re.compile(r"[A-Za-z]{2,3}(?:-(?:[A-Za-z]{2}|[0-9]{3}|[A-Za-z]{4}))?")
_LANGUAGE_PLACEHOLDERS = {"source_lang": "SOURCE", "target_lang": "TARGET"}
# Anything shaped like a DeepL key, a UUID with or without a suffix such as ":fx", and the start
# of the header that the key file holds; built from fragments.
_KEY = re.compile(
    "[0-9A-Fa-f]{8}" + "-[0-9A-Fa-f]{4}" * 3 + "-[0-9A-Fa-f]{12}" + "|DeepL" + "-Auth-Key",
    re.IGNORECASE,
)
_JOINERS = frozenset({"\u200c", "\u200d"})


class PolicyError(AssertionError):
    """A request outside the documented forms."""


def _fail(message: str) -> None:
    raise PolicyError(message)


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the name of one documented form, or raise AssertionError."""
    arguments = tuple(arguments)
    if len(arguments) > MAX_ARGUMENTS:
        _fail(f"more than {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            _fail(f"argument over {MAX_ARGUMENT_BYTES} bytes")
    placeholder = _check_program(arguments)
    if arguments[1 : len(PREFIX) - 1] != PREFIX[1:-1] or len(arguments) <= len(PREFIX):
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    key_file = _check_config(arguments[len(PREFIX) - 1], placeholder)
    *options, url = arguments[len(PREFIX) :]
    form = _route(url, key_file)
    expected = ROUTES[form][:-1]
    if form == "translate":
        if len(options) != 2 or options[0] != expected[0]:
            _fail(f"a translation carries exactly one --json body: {options!r}")
        check_body(options[1], placeholder=placeholder)
    elif options:
        _fail(f"{form} takes no options between the prefix and the URL: {options!r}")
    return form


def key_file_of(arguments: list[str] | tuple[str, ...]) -> str | None:
    """The key file a classified request names, or None for the placeholder CONFIG."""
    match = _CONFIG.fullmatch(arguments[len(PREFIX) - 1])
    return None if match is None else match["file"] + ".curl"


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


def _check_config(argument: str, placeholder: bool) -> str | None:
    """Return the key file's name, or None for the placeholder CONFIG."""
    if argument == "CONFIG":
        if not placeholder:
            _fail(f"CONFIG is a placeholder; a real curl path needs the real file: {argument!r}")
        return None
    match = _CONFIG.fullmatch(argument)
    if match is None or _dot_parts(argument):
        _fail("-K takes the user's file in their home folder, /Users/NAME or /home/NAME, then "
              f"/.config/brane-deepl/free.curl or pro.curl: {argument!r}")
        raise AssertionError("unreachable")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {argument!r}")
    return match["file"] + ".curl"


def _route(url: str, key_file: str | None) -> str:
    """The form for a URL at the key file's host; the placeholder CONFIG stands for either."""
    hosts = tuple(HOSTS.values()) if key_file is None else (HOSTS[key_file],)
    for host in hosts:
        if url.startswith(host):
            for form, parts in ROUTES.items():
                if url == host + parts[-1]:
                    return form
            _fail(f"route is not one of the allowed routes: {url!r}")
    _fail(f"the last argument must start with the host for {key_file or 'CONFIG'}: {url!r}")
    raise AssertionError("unreachable")


# ---------------------------------------------------------------------------------------------
# The translation body


def check_body(body: str, *, placeholder: bool = True) -> int:
    """Check one --json value and return its number of texts; a real command (placeholder
    False) carries no placeholder."""
    if body == "TRANSLATE_BODY":
        if not placeholder:
            _fail("TRANSLATE_BODY is a placeholder; it goes only with the placeholder CONFIG")
        return 0
    if not body.startswith("{") or len(body.encode("utf-8")) > MAX_ARGUMENT_BYTES:
        _fail(f"--json takes one JSON object of at most {MAX_ARGUMENT_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict):
        _fail("the body is a JSON object")
        raise AssertionError("unreachable")
    if body != compact(parsed):
        _fail(f"the body is compact JSON with every character as it is, no \\u escapes: {body!r}")
    expected = tuple(key for key in BODY_KEYS if key in parsed or key not in _OPTIONAL_KEYS)
    if tuple(parsed) != expected:
        _fail(f"the body has the keys {expected}, in that order, and no other: {list(parsed)}")
    texts = parsed["text"]
    if not isinstance(texts, list) or not 1 <= len(texts) <= MAX_TEXTS:
        _fail(f"text is a list of 1 to {MAX_TEXTS} texts: {texts!r}")
        raise AssertionError("unreachable")
    for text in texts:
        _check_text(text, placeholder)
    if sum(len(text) for text in texts) > MAX_CHARACTERS:
        _fail(f"the texts hold at most {MAX_CHARACTERS} characters together")
    for key in _LANGUAGE_PLACEHOLDERS:
        if key in parsed:
            _check_language(parsed[key], key, placeholder)
    if "formality" in parsed and (
        type(parsed["formality"]) is not str or parsed["formality"] not in FORMALITY
    ):
        _fail(f"formality is prefer_more or prefer_less: {parsed['formality']!r}")
    if parsed["show_billed_characters"] is not True:
        _fail("show_billed_characters is true")
    return len(texts)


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


def _check_text(text: object, placeholder: bool) -> None:
    if type(text) is not str or not any(
        not character.isspace() and character not in _JOINERS for character in text
    ):
        _fail(f"each text is a string with at least one visible character: {text!r}")
        raise AssertionError("unreachable")
    if text == "TEXT" and not placeholder:
        _fail("TEXT is a placeholder; a real command carries the user's text")
    if '"' in text:
        # Text after a quote could look like the body's own keys and values in the approval
        # dialog, such as a second target_lang.
        _fail(f"a text holds no ASCII double quote: {text!r}")
    if hidden_characters(text):
        _fail(f"a text holds no control or invisible characters but line breaks: {text!r}")
    if _KEY.search(text):
        _fail("a text never holds anything shaped like a DeepL key, or the key file's header")


def _check_language(value: object, key: str, placeholder: bool) -> None:
    if value == _LANGUAGE_PLACEHOLDERS[key]:
        if not placeholder:
            _fail(f"{value} is a placeholder; a real command carries a language code")
        return
    if type(value) is not str or not _LANGUAGE.fullmatch(value):
        _fail(f"{key} is a language code in the form of DeepL's language list: {value!r}")
