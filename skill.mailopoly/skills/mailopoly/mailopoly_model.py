"""Pure rules of the Branespace mailopoly skill: values, text, the scrub, the reflection check,
result projection, stamps, codes, digests and status mapping.

mailopoly_read.py loads this module by its explicit path after its self-check; the other entry
scripts reach it through mailopoly_read.py. It is never run on its own and never imported through
the import path. It opens no file or socket and reads no clock: callers pass every input, the time
included. A function raises ValueError or TypeError on a value it does not accept; Broken names
the rule a command-line value broke. Standard library only, Python 3.9 or later.
"""

import base64
import email.utils
import hashlib
import hmac
import json
import math
import re
import unicodedata
from datetime import datetime, timedelta, timezone

VERSION, EPOCH = "0.2.0", datetime(1970, 1, 1)
# Command-line values (commands.md, Values): the shapes, and per command the bytes, depth and
# array items of --args.
SHAPES = {"tool": "[A-Za-z0-9_.-]{1,128}", "category": "read|draft", "receipt": "[0-9a-f]{16}"}
SHAPES.update({"repeat-of": "[0-9a-f]{16}", "expect": "d-[0-9a-f]{32}", "confirm": "[A-Z2-7]{10}"})
_SHAPES = {name: re.compile(pattern) for name, pattern in SHAPES.items()}
ARGS_LIMITS = {"read": (4096, 8, 64), "review": (6144, 4, 20), "draft": (6144, 4, 20)}
MAX_READ_STRING, MAX_DRAFT_TEXT, MAX_INTEGER = 1000, 3000, 2**53 - 1
# A draft's arguments as the tools/call body carries them (ASCII escapes) must fit its 16 KiB.
MAX_DRAFT_ESCAPED = 16000
_REFUSED = frozenset(("Cc", "Cf", "Co", "Cs", "Cn", "Zl", "Zp"))
# Alphabets whose letters look alike; one word may use only one of them.
LOOK_ALIKE = frozenset(("LATIN", "CYRILLIC", "GREEK", "ARMENIAN", "CHEROKEE", "COPTIC"))
LOOK_ALIKE |= frozenset(("FULLWIDTH", "HALFWIDTH", "MATHEMATICAL"))
_LETTERS, _WORD = frozenset(("Lu", "Ll", "Lt", "Lo")), re.compile(r"[^\w]+")
# Unicode 16 Default_Ignorable_Code_Point, as fixed ranges.
DEFAULT_IGNORABLE = ((0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x115F, 0x1160))
DEFAULT_IGNORABLE += ((0x17B4, 0x17B5), (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E))
DEFAULT_IGNORABLE += ((0x2060, 0x206F), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF))
DEFAULT_IGNORABLE += ((0xFFA0, 0xFFA0), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3))
DEFAULT_IGNORABLE += ((0x1D173, 0x1D17A), (0xE0000, 0xE0FFF))


class Broken(ValueError):
    """A command-line value that breaks its rule: shape, range, length, json, depth, characters,
    mixed_scripts, key_not_allowed or schema."""

    def __init__(self, rule, **extra):
        super().__init__(rule)
        self.rule, self.extra = rule, extra


class TooDeep(ValueError):
    """A JSON value nested past the interpreter's recursion limit."""


def _refuse(value):
    raise ValueError("refused JSON value")


def _unique(pairs):
    keys = [key for key, _ in pairs]
    return dict(pairs) if len(keys) == len(set(keys)) else _refuse(pairs)


def _finite(digits):
    value = float(digits)
    return value if math.isfinite(value) else _refuse(digits)


def strict_json(raw):
    """UTF-8 JSON without duplicate keys, NaN, Infinity or integers of over 40 digits."""
    hooks = {"object_pairs_hook": _unique, "parse_constant": _refuse, "parse_float": _finite}
    hooks["parse_int"] = lambda digits: int(digits) if len(digits) <= 40 else _refuse(digits)
    try:
        return json.loads(raw.decode("utf-8") if isinstance(raw, bytes) else raw, **hooks)
    except RecursionError:
        raise TooDeep("too deep") from None


def canonical(value):
    """Sorted keys, compact separators and ASCII escapes: every body, hash and digest input."""
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def dump(value):
    """One output line: ASCII escapes, compact, no NaN."""
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def sha256(text):
    return hashlib.sha256(text.encode("ascii") if isinstance(text, str) else text).hexdigest()


def ascii_lower(value):
    return "".join(chr(ord(c) + 32) if "A" <= c <= "Z" else c for c in value)


def printable(value, maximum):
    """1 to maximum printable ASCII characters without a space: tokens and IDs."""
    good = isinstance(value, str) and 1 <= len(value) <= maximum
    return good and all(33 <= ord(character) <= 126 for character in value)


def utc_text(epoch):
    return (EPOCH + timedelta(seconds=int(epoch))).strftime("%Y-%m-%dT%H:%M:%SZ")


def compact_utc(epoch):
    return (EPOCH + timedelta(seconds=int(epoch))).strftime("%Y%m%dT%H%M%SZ")


def epoch(text):
    moment = datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")
    return int((moment - EPOCH).total_seconds())


# Command-line values. Each returns the parsed value or raises Broken with the rule.
def option_value(command, name, text):
    if name in _SHAPES:
        if _SHAPES[name].fullmatch(text) is None:
            raise Broken("shape")
        return text
    if name == "args":
        return arguments(text, command)
    raise Broken("shape")


def arguments(text, command):
    """--args: one strict JSON object within the command's bytes, depth and items, then the
    character rules of reads (10.2) or of drafts (11.2)."""
    limit, depth, items = ARGS_LIMITS[command]
    try:
        raw = text.encode("utf-8")
    except UnicodeError:
        raise Broken("json") from None
    if len(raw) > limit:
        raise Broken("length")
    try:
        value = strict_json(raw)
    except TooDeep:
        raise Broken("depth") from None
    except ValueError:
        raise Broken("json") from None
    if not isinstance(value, dict):
        raise Broken("shape")
    keys, strings = _members(value, depth, items)
    if command == "read":
        for item in keys + strings:
            if len(item) > MAX_READ_STRING:
                raise Broken("length")
            if any(bad_character(character) for character in item):
                raise Broken("characters")
        return value
    for item in keys + strings:
        draft_text(item)
    if sum(len(item) for item in strings) > MAX_DRAFT_TEXT:
        raise Broken("length")
    if len(canonical(value)) > MAX_DRAFT_ESCAPED:
        raise Broken("length")
    return value


def _members(value, max_depth, max_items):
    """Every key and every string of an argument object, after the depth, item and integer
    bounds; a lone surrogate anywhere is not JSON this skill accepts."""
    keys, strings, stack = [], [], [(value, 1)]
    while stack:
        item, depth = stack.pop()
        if isinstance(item, (dict, list)) and depth > max_depth:
            raise Broken("depth")
        if isinstance(item, dict):
            keys.extend(item)
            stack.extend((inner, depth + 1) for inner in item.values())
        elif isinstance(item, list):
            if len(item) > max_items:
                raise Broken("length")
            stack.extend((inner, depth + 1) for inner in item)
        elif isinstance(item, str):
            strings.append(item)
        elif type(item) is int and abs(item) > MAX_INTEGER:
            raise Broken("range")
    if any("\ud800" <= c <= "\udfff" for item in keys + strings for c in item):
        raise Broken("json")
    return keys, strings


def _ignorable(character):
    code = ord(character)
    return any(low <= code <= high for low, high in DEFAULT_IGNORABLE)


def bad_character(character, allowed=""):
    """A control character outside allowed, a format, private-use, surrogate, unassigned, line or
    paragraph separator, a space other than U+0020, or a default-ignorable code point."""
    if character in allowed:
        return False
    category = unicodedata.category(character)
    if category in _REFUSED or (category == "Zs" and character != " "):
        return True
    return _ignorable(character)


def draft_text(value):
    """A draft string: NFC, LF as the only control, U+0020 as the only space, no space or LF at
    either end, no line ending in a space, no three spaces or three LF in a row, no word mixing
    look-alike alphabets."""
    if any(bad_character(character, "\n") for character in value):
        raise Broken("characters")
    if unicodedata.normalize("NFC", value) != value or value != value.strip(" \n"):
        raise Broken("characters")
    if any(line.endswith(" ") for line in value.split("\n")):
        raise Broken("characters")
    # The review's fenced blocks do not wrap, so a run of spaces or of blank lines could push the
    # rest of the text out of view.
    if "   " in value or "\n\n\n" in value:
        raise Broken("characters")
    if mixed(value):
        raise Broken("mixed_scripts")


def _alphabets(word):
    """The look-alike alphabets among the letters of one word."""
    names = (unicodedata.name(c, "") for c in word if unicodedata.category(c) in _LETTERS)
    return {name.split(" ", 1)[0] for name in names} & LOOK_ALIKE


def mixed(value):
    """Whether a word of the text mixes letters of two look-alike alphabets."""
    if value.isascii():
        return False
    return any(len(_alphabets(word)) > 1 for word in _WORD.split(value) if not word.isascii())


def text_checks(value):
    """The count of characters outside ASCII and the sorted first words of the Unicode names of
    the letters, for a draft agreement."""
    scripts = set()
    for character in value:
        if unicodedata.category(character).startswith("L"):
            name = unicodedata.name(character, "")
            scripts.add(name.split(" ", 1)[0] if name else "OTHER")
    return {"non_ascii": sum(1 for c in value if ord(c) > 127), "scripts": sorted(scripts)}


# The scrub (12.3): one forward pass over runs, linear, no pattern search over the text.
_RUN = re.compile(r"(\s+)")
MAX_RUN, PEM_LIMIT, CHECK_RUNS = 2048, 16384, 4096
LINK_LEADS = "([<\"'*"
LINK_PREFIXES = ("www.", "mailto:", "javascript:", "data:", "vbscript:", "file:", "blob:")
LABELS = ("password", "passcode", "passwd", "pin", "otp")
QUALIFIERS = ("one-time", "verification", "security", "login", "access", "auth")
QUALIFIERS += ("authentication", "confirmation", "reset", "2fa", "mfa")
SEPARATORS = (":", "=", "#")
KEY_PREFIXES = (("sk_live_", 10), ("sk_test_", 10), ("pk_live_", 10), ("pk_test_", 10))
KEY_PREFIXES += (("rk_live_", 10), ("rk_test_", 10), ("ghp_", 20), ("gho_", 20), ("ghu_", 20))
KEY_PREFIXES += (("ghs_", 20), ("ghr_", 20), ("github_pat_", 20), ("AIza", 35))
SLACK_KINDS = "abposr"
LINK_MARK, SECRET_MARK, VALUE_MARK = "[link removed]", "[secret removed]", "[removed]"
_DIGITS = "0123456789"
_UPPER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_KEY_CHARACTERS = frozenset(_UPPER + _UPPER.lower() + _DIGITS + "_-")
_UPPER_DIGITS = frozenset(_UPPER + _DIGITS)
_QUIET = frozenset(LABELS + QUALIFIERS + ("code", "is", "was"))


def _tail(run, start, need, allowed=_KEY_CHARACTERS):
    part = run[start : start + need]
    return len(part) == need and all(character in allowed for character in part)


def _jwt(run):
    """A part holding eyJ with 8 characters after it, a dot, a part of 8, a dot and a part of 8,
    parts split at every character outside A-Za-z0-9_-; each part is scanned at most twice."""
    if "eyJ" not in run or run.count(".") < 2:
        return False
    size, index = len(run), run.find("eyJ")
    while index >= 0:
        end = index
        while end < size and run[end] in _KEY_CHARACTERS:
            end += 1
        if end - index >= 11 and end < size and run[end] == ".":
            stop = end + 1
            while stop < size and run[stop] in _KEY_CHARACTERS:
                stop += 1
            if stop - end - 1 >= 8 and stop < size and run[stop] == "." and _tail(run, stop + 1, 8):
                return True
        index = run.find("eyJ", max(end, index + 1))
    return False


def _found(run, prefix, check):
    index = run.find(prefix)
    while index >= 0:
        if check(index + len(prefix)):
            return True
        index = run.find(prefix, index + 1)
    return False


def secret_shape(run):
    """A known secret shape: a JSON Web Token, sk-, Stripe-like, GitHub, Slack, AWS or Google."""
    if _jwt(run) or _found(run, "sk-", lambda at: _tail(run, at, 20)):
        return True
    if "_" in run or "AIza" in run:
        for prefix, need in KEY_PREFIXES:
            if _found(run, prefix, lambda at, need=need: _tail(run, at, need)):
                return True
    slack = _found(
        run, "xox", lambda at: run[at : at + 1] in SLACK_KINDS and run[at + 1 : at + 2] == "-"
    )
    return slack or _found(run, "AKIA", lambda at: _tail(run, at, 16, _UPPER_DIGITS))


def _labelled(word, previous):
    return word in LABELS or (word == "code" and previous in QUALIFIERS)


def _label(run, low, previous, before):
    """(whether the next run is a code, the replacement of this run or None)."""
    word = low.rstrip(":=#")
    if word != low and _labelled(word, previous):
        return True, None
    if low in SEPARATORS + ("is", "was") and _labelled(previous, before):
        return True, None
    for label in LABELS + (("code",) if previous in QUALIFIERS else ()):
        for separator in SEPARATORS:
            head = label + separator
            if low.startswith(head) and len(low) > len(head):
                return False, run[: len(head)] + VALUE_MARK
    return False, None


def _private_key(parts, index):
    """A run KEY----- after a run PRIVATE within the next four runs."""
    following = [parts[i].lower() for i in range(index + 2, min(len(parts), index + 10), 2)]
    return any(
        run == "key-----" and position and following[position - 1] == "private"
        for position, run in enumerate(following)
    )


def _wrapped_link(low):
    """A Markdown target or an attribute value that starts with a link prefix: after "](" or "=",
    with an optional quote, so that neither form keeps a target without a scheme."""
    for mark in ("](", "="):
        at = low.find(mark)
        while at >= 0:
            start = at + len(mark)
            start += low[start : start + 1] in ("'", '"')
            if low.startswith(LINK_PREFIXES, start):
                return True
            at = low.find(mark, at + 1)
    return False


def scrub(text, check=None):
    """(text, changed): every whitespace run kept exactly; a run longer than 2,048 characters,
    a link, a known secret shape, a private-key block or a labelled code is replaced. check, when
    given, is called every 4,096 runs and may raise to stop at the command's deadline."""
    if not text:
        return text, False
    parts, previous, before = _RUN.split(text), "", ""
    pending, pem, ending, changed = False, 0, False, False
    for index in range(0, len(parts), 2):
        if check is not None and index and not index % (2 * CHECK_RUNS):
            check()
        run = parts[index]
        if not run:
            continue
        size = len(run)
        if not (pem or pending) and size < 20 and run.isalnum():
            low = run.lower()
            if low not in _QUIET:
                before, previous = previous, low
                continue
        low = run.lower() if size <= MAX_RUN else ""
        if pem:
            parts[index], changed, pem = SECRET_MARK, True, pem - size
            if low == "-----end":
                ending = True
            elif (ending and low.endswith("key-----")) or pem <= 0:
                pem, ending = 0, False
        elif size > MAX_RUN:
            parts[index], changed, pending, low = VALUE_MARK, True, False, ""
        elif pending:
            parts[index], changed, pending = VALUE_MARK, True, False
        elif "://" in run or low.lstrip(LINK_LEADS).startswith(LINK_PREFIXES) or _wrapped_link(low):
            parts[index], changed = LINK_MARK, True
        elif low == "-----begin" and _private_key(parts, index):
            parts[index], changed, pem = SECRET_MARK, True, PEM_LIMIT - size
        elif secret_shape(run):
            parts[index], changed = SECRET_MARK, True
        else:
            pending, replaced = _label(run, low, previous, before)
            if replaced is not None:
                parts[index], changed = replaced, True
        before, previous = previous, low
    return ("".join(parts), True) if changed else (text, False)


# Reflected credentials (7.12): four views of each reply, each one pass over the original.
_JSON_ESCAPE = re.compile(rb'\\(u[0-9A-Fa-f]{4}|["\\/bfnrt])')
_PERCENT = re.compile(rb"%([0-9A-Fa-f]{2})")
_ENTITY = re.compile(rb"&#(?:[xX]([0-9A-Fa-f]{1,6})|([0-9]{1,7}));")
_SIMPLE = {b'"': b'"', b"\\": b"\\", b"/": b"/", b"b": b"\b", b"f": b"\f", b"n": b"\n"}
_SIMPLE.update({b"r": b"\r", b"t": b"\t"})
MIN_SECRET, WINDOW = 8, 16


def _json_escape(match):
    group = match.group(1)
    if group[:1] == b"u":
        return chr(int(group[1:], 16)).encode("utf-8", "surrogatepass")
    return _SIMPLE[group]


def _entity(match):
    code = int(match.group(1), 16) if match.group(1) else int(match.group(2))
    if code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
        return match.group(0)
    return chr(code).encode("utf-8")


def views(blob):
    """The blob as received and with JSON escapes, percent escapes and numeric HTML entities
    decoded, each in one independent pass over the original, never chained."""
    found = [blob]
    if b"\\" in blob:
        found.append(_JSON_ESCAPE.sub(_json_escape, blob))
    if b"%" in blob:
        found.append(_PERCENT.sub(lambda match: bytes([int(match.group(1), 16)]), blob))
    if b"&#" in blob:
        found.append(_ENTITY.sub(_entity, blob))
    return found


def reflected(blobs, secrets):
    """The name of the first of this command's secrets found in any view of any blob, or None.
    A secret shorter than 8 characters is not searched: it would match ordinary text."""
    wanted = [(name, value.encode("ascii")) for name, value in secrets if value]
    wanted = [(name, value) for name, value in wanted if len(value) >= MIN_SECRET]
    for blob in blobs if wanted else ():
        blob = blob.encode("ascii", "backslashreplace") if isinstance(blob, str) else bytes(blob)
        for view in views(blob):
            for name, value in wanted:
                if value in view:
                    return name
    return None


def windowed(lines, secrets):
    """The first secret of which an output line holds any 16-character window (7.12): a cut can
    leave a piece of a secret that the whole-secret search cannot see. Linear: one set of the
    lines' windows; a secret shorter than 16 characters is searched whole."""
    seen = {line[at : at + WINDOW] for line in lines for at in range(len(line) - WINDOW + 1)}
    for name, value in secrets:
        if not value or len(value) < MIN_SECRET:
            continue
        if len(value) < WINDOW:
            if any(value in line for line in lines):
                return name
        elif any(value[at : at + WINDOW] in seen for at in range(len(value) - WINDOW + 1)):
            return name
    return None


# Projection (10.3) and fitting (10.4): scrub first, then cut; IDs are never cut.
CAPS, MAX_KEY, MAX_ID, BLOCK_CAP = (None, 2000, 1000, 500, 200), 200, 512, 200
FIRST_CAP, MAX_MARKS, MAX_MIXED, MAX_LISTS = 4000, 50, 20, 20
_ID_CHARACTERS = frozenset(_UPPER + _UPPER.lower() + _DIGITS + "._~:@+=/-")
ID_ENDS = ("page_token", "uuids", "uuid", "ids", "id", "cursor")


def id_key(key):
    """A key of the shape ([a-z0-9]+_)*(id|ids|uuid|uuids|cursor|page_token), ASCII case
    ignored; next_cursor and next_page_token are such keys."""
    low = ascii_lower(key) if isinstance(key, str) else ""
    for end in ID_ENDS:
        if low == end:
            return True
        if low.endswith("_" + end):
            parts = low[: -len(end) - 1].split("_")
            return all(part and part.isascii() and part.isalnum() for part in parts)
    return False


def id_value(value):
    """1 to 512 characters of A-Za-z0-9._~:@+=/-, without :// and not starting with www."""
    good = isinstance(value, str) and 1 <= len(value) <= MAX_ID and "://" not in value
    good = good and all(character in _ID_CHARACTERS for character in value)
    return good and not ascii_lower(value).startswith("www.")


def pointer(parts):
    escaped = (str(part).replace("~", "~0").replace("/", "~1") for part in parts)
    return "".join("/" + part for part in escaped)


def printed_length(character):
    code = ord(character)
    if 0x20 <= code < 0x7F:
        return 2 if character in '"\\' else 1
    if character in "\b\f\n\r\t":
        return 2
    return 12 if code > 0xFFFF else 6


def printed_cut(value, limit):
    """At most limit characters of ASCII output, never splitting an escape: (text, was cut)."""
    plain = value.isascii() and value.isprintable() and '"' not in value and "\\" not in value
    if len(value) <= limit and plain:
        return value, False
    total = 0
    for index, character in enumerate(value):
        total += printed_length(character)
        if total > limit:
            return value[:index], True
    return value, False


class Shown:
    """One printed value: its scrubbed strings with their pointers and caps, its lists, and the
    marks of what was cut, redacted, mixes alphabets or was truncated."""

    def __init__(self, check=None, keys=None):
        self.check, self.leaves, self.lists, self.key_cut, self.keys = check, [], [], [], keys
        self.cut, self.redacted, self.redacted_count, self.mixed, self.truncated = [], [], 0, [], []

    def _redact(self, where):
        self.redacted_count += 1
        if len(self.redacted) < MAX_MARKS:
            self.redacted.append(pointer(where))

    def _key(self, key, used, where):
        clean, changed = scrub(key, self.check)
        printed, cut = printed_cut(clean, MAX_KEY)
        base = printed
        while printed in used:  # a suffixed name never takes a key already printed
            used[base] += 1
            printed = base + " #" + str(used[base])
        used[printed] = 1
        if changed:
            self._redact(where + (printed,))
        if cut:
            self.key_cut.append(pointer(where + (printed,)))
        return printed

    def leaf(self, value, owner, slot, where, cap, as_id=False):
        """Put one string into owner[slot]: an ID as it is (a secret shape still removed), any
        other string scrubbed, with cap the printed characters it may keep."""
        if as_id and id_value(value):
            text, cap = (SECRET_MARK if secret_shape(value) else value), None
            changed = text != value
        else:
            text, changed = scrub(value, self.check)
        if changed:
            self._redact(where)
        if len(self.mixed) < MAX_MIXED and mixed(text):
            self.mixed.append(pointer(where))
        owner[slot] = text
        self.leaves.append((owner, slot, text, where, cap))

    def project(self, value, where=(), cap=FIRST_CAP):
        """A copy of a JSON value with every string and key scrubbed, walked once, in order."""
        root = [None]
        stack = [(value, root, 0, tuple(where), False)]
        while stack:
            item, owner, slot, path, as_id = stack.pop()
            if isinstance(item, dict):
                copy, used, children = {}, {}, []
                owner[slot] = copy
                for key, inner in item.items():
                    printed = self._key(key, used, path)
                    copy[printed] = None
                    children.append((inner, copy, printed, path + (printed,), id_key(key)))
                stack.extend(reversed(children))
            elif isinstance(item, list):
                copy = [None] * len(item)
                owner[slot] = copy
                self.lists.append((copy, path))
                kids = [(inner, copy, i, path + (i,), as_id) for i, inner in enumerate(item)]
                stack.extend(reversed(kids))
            elif isinstance(item, str):
                self.leaf(item, owner, slot, path, cap, as_id)
            else:
                owner[slot] = item
        return root[0]

    def apply(self, level):
        """Cut every string that has a cap to the smaller of its cap and level."""
        self.cut = self.key_cut[:MAX_MARKS]
        for owner, slot, text, where, cap in self.leaves:
            if cap is None:
                continue
            short, cut = printed_cut(text, cap if level is None else min(cap, level))
            owner[slot] = short
            if cut and len(self.cut) < MAX_MARKS:
                self.cut.append(pointer(where))

    def marks(self, data):
        found = {"cut": self.cut, "redacted": self.redacted, "redacted_count": self.redacted_count}
        found.update(mixed_script_paths=self.mixed, truncated_lists=self.truncated)
        data.update({key: found[key] for key in (self.keys or found)})


def fit(envelope, data, shown, budget, check=None, levels=CAPS, measure=None):
    """Cut strings at lower caps, then shorten the longest lists from their ends, until the
    envelope fits budget; ValueError when it cannot."""
    measure = measure or (lambda: len(dump(envelope)))
    for level in levels:
        shown.apply(level)
        shown.marks(data)
        if measure() <= budget:
            return envelope
    ordered = sorted(shown.lists, key=lambda entry: -len(entry[0]))
    for items, where in ordered[:MAX_LISTS]:
        if check is not None:
            check()
        whole = list(items)
        mark = {"at": pointer(where), "kept": 0, "total": len(whole)}
        shown.truncated.append(mark)
        envelope["truncated"] = True
        shown.marks(data)
        low, high = 0, len(whole)
        while low < high:
            middle = (low + high + 1) // 2
            items[:], mark["kept"] = whole[:middle], middle
            low, high = (middle, high) if measure() <= budget else (low, middle - 1)
        items[:], mark["kept"] = whole[:low], low
        if measure() <= budget:
            return envelope
    raise ValueError("too large")


# Tool results (7.6, 10.3): checked, then projected; nothing is fetched or decoded.
def _summary(block):
    """A content block other than text, summarized; nothing is fetched or decoded (7.6)."""
    kind = block["type"]
    if kind in ("image", "audio"):
        if not isinstance(block.get("mimeType"), str) or not isinstance(block.get("data"), str):
            raise ValueError("block")
        return {"type": kind, "mime_type": block["mimeType"], "bytes": len(block["data"])}
    if kind == "resource_link":
        if not isinstance(block.get("uri"), str) or not isinstance(block.get("name", ""), str):
            raise ValueError("block")
        return {"type": kind, "name": block.get("name"), "mime_type": block.get("mimeType")}
    if kind == "resource":
        inner = block.get("resource")
        if not isinstance(inner, dict) or not isinstance(inner.get("uri"), str):
            raise ValueError("block")
        text = inner.get("text") if isinstance(inner.get("text"), str) else inner.get("blob")
        return {
            "type": kind,
            "mime_type": inner.get("mimeType"),
            "chars": len(text) if isinstance(text, str) else 0,
        }
    return {"type": "other"}


def tool_result(answer):
    """The checked result of a tools/call (7.6): content, texts, block summaries, structured
    content and isError; ValueError when it is not one."""
    result = answer.get("result")
    content = result.get("content") if isinstance(result, dict) else None
    if not isinstance(content, list) or len(content) > 256:
        raise ValueError("content")
    texts, blocks = [], []
    for block in content:
        if not isinstance(block, dict) or not isinstance(block.get("type"), str):
            raise ValueError("block")
        if block["type"] == "text":
            if not isinstance(block.get("text"), str):
                raise ValueError("text")
            texts.append(block["text"])
        else:
            blocks.append(_summary(block))
    structured, is_error = result.get("structuredContent"), result.get("isError", False)
    if (structured is not None and not isinstance(structured, dict)) or not isinstance(
        is_error, bool
    ):
        raise ValueError("result")
    return texts, blocks, structured, is_error


def projection(shown, texts, blocks, structured, where=(), into=None):
    """10.3: the structured result, a lone JSON text, or the joined texts; other blocks
    summarized. The fields go into the printed dict into, so that every later cut lands there."""
    found = {} if into is None else into
    found.update(source="text", blocks=shown.project(blocks, where + ("blocks",), BLOCK_CAP))
    found["text_blocks_ignored"] = 0
    parsed = None
    if structured is None and len(texts) == 1:
        try:
            parsed = strict_json(texts[0])
        except (ValueError, UnicodeError):
            parsed = None
        parsed = parsed if isinstance(parsed, (dict, list)) else None
    if structured is not None:
        found.update(source="structured", text_blocks_ignored=len(texts))
        found["result"] = shown.project(structured, where + ("result",))
    elif parsed is not None:
        found.update(source="text_json", result=shown.project(parsed, where + ("result",)))
    else:
        shown.leaf("\n\n".join(texts), found, "text", where + ("text",), FIRST_CAP)
    return found


# Keys: purposes derived from local.key, or from state.key for payloads and fingerprints.
CONTEXTS = {
    "stamp": b"branespace-mailopoly-stamp-v1\0",
    "key_id": b"branespace-mailopoly-key-id-v1\0",
}
CONTEXTS.update(confirm=b"branespace-mailopoly-confirm-v1\0")
CONTEXTS.update(
    payload=b"branespace-mailopoly-payload-v1\0", print=b"branespace-mailopoly-print-v1\0"
)


def derive(key, purpose):
    return hmac.new(key, CONTEXTS[purpose], hashlib.sha256).digest()


def _mac(key, purpose, value):
    return hmac.new(derive(key, purpose), canonical(value).encode("ascii"), hashlib.sha256)


def key_id(local_key):
    return derive(local_key, "key_id").hex()[:16]


def stamp(local_key, generation, tool, digest):
    """d- and 32 hex digits over the sign-in's generation, the tool and its hash."""
    return (
        "d-"
        + _mac(local_key, "stamp", ["mailopoly-stamp-v1", generation, tool, digest]).hexdigest()[
            :32
        ]
    )


def confirm_code(local_key, generation, tool, digest, arguments_, expect, repeat=None):
    """The confirmation code of one review: a repeat's earlier receipt is bound into it (S6)."""
    value = ["mailopoly-confirm-v1", generation, tool, digest, arguments_, expect]
    value += [repeat] if repeat is not None else []
    return base64.b32encode(_mac(local_key, "confirm", value).digest()).decode("ascii")[:10]


def payload_digest(state_key, tool, arguments_):
    """The digest of the exact request a draft sends, keyed with state.key."""
    return _mac(state_key, "payload", {"arguments": arguments_, "name": tool}).hexdigest()


def fingerprint(state_key, tool, arguments_):
    """The duplicate guard's fingerprint of one exact draft, keyed with state.key."""
    return _mac(state_key, "print", [tool, arguments_]).hexdigest()


# Replies: status mapping (7.10), Retry-After and WWW-Authenticate.
REFUSED_STATUSES = (400, 405, 406, 409, 413, 415, 422)
RETRY_MIN, RETRY_MAX = 1, 86400
_SECONDS = re.compile("[0-9]{1,10}")
_ISO_UTC = re.compile("([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})Z")


def insufficient_scope(values):
    """The scope a 403's WWW-Authenticate names as missing, when its error is
    insufficient_scope and the scope is read, write or send; else None."""
    for value in values:
        fields = {}
        for part in value.split(","):
            name, separator, item = part.strip().partition("=")
            if separator:
                fields[name.split(" ")[-1].lower()] = item.strip().strip('"')
        if fields.get("error") == "insufficient_scope":
            found = [
                word
                for word in fields.get("scope", "").split(" ")
                if word in ("read", "write", "send")
            ]
            return found[0] if found else None
    return None


def status_failure(status, session_sent, cached_initialize, headers):
    """(code, extras) of an M1 reply other than 200 before a draft's tools/call."""
    extra = {"http_status": status}
    if 300 <= status < 400 or 500 <= status < 600:
        return "mailopoly_unavailable", extra
    if status in REFUSED_STATUSES:
        return "request_refused", extra
    if status == 401:
        return ("token_rejected" if cached_initialize else "unauthorized"), extra
    if status == 403:
        scope = insufficient_scope(headers.get("www-authenticate") or [])
        return ("scope_missing", {"scope": scope}) if scope else ("forbidden", extra)
    if status == 404:
        return ("session_expired" if session_sent else "mailopoly_unavailable"), extra
    if status == 429:
        return "rate_limited", extra
    if 200 <= status < 300:
        return "protocol_error", {}
    return "bad_reply", {}


def _retry_value(value, now, parse_date):
    if _SECONDS.fullmatch(value):
        return int(value)
    match = _ISO_UTC.fullmatch(value)
    try:
        moment = datetime(*(int(p) for p in match.groups())) if match else parse_date(value)
    except (TypeError, ValueError, IndexError, OverflowError):
        return None  # Python 3.9 raises TypeError for text it cannot parse, 3.10+ ValueError
    if not isinstance(moment, datetime):
        return None
    moment = moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)
    return int(moment.timestamp() - now)


def retry_after(headers, now, parse_date=None):
    """Seconds from one Retry-After header, as seconds or an HTTP date, from 1 to 86,400; None
    otherwise. headers maps a lowercase name to its values."""
    values = headers.get("retry-after") or []
    if len(values) != 1:
        return None
    parse_date = email.utils.parsedate_to_datetime if parse_date is None else parse_date
    seconds = _retry_value(values[0].strip(), now, parse_date)
    return seconds if seconds is not None and RETRY_MIN <= seconds <= RETRY_MAX else None


# Fixed texts.
COVERAGE = (
    "One tool result as Mailopoly returned it now, scrubbed and cut to fit; not a complete"
    " mailbox, and absence here is not absence in Mailopoly. Summaries, amounts, dates,"
    " priorities and suggested replies are Mailopoly's own AI output, not the mail itself."
)
DISCLOSURE = (
    "This saves one draft through Mailopoly's own tool; this skill never sends it. Mailopoly"
    " stores the draft and processes it with its AI providers. Mailopoly decides where the draft"
    " appears, in Mailopoly or in the mailbox's own Drafts folder, and whether a reply draft gets"
    " recipients or quoted text from the original message. Check the draft in Mailopoly and send"
    " it yourself if you want to. The check before the draft is not a lock: Mailopoly's tool can"
    " change in between."
)
HOW_TO_CHECK = (
    "This skill makes no tool call while a draft is unresolved, so it cannot look for the draft"
    " itself. In Mailopoly, and in the mailbox's own Drafts folder, look for a draft saved around"
    " the receipt's created time (UTC). Then the user runs resolve in their own terminal with"
    " saved or not_saved. A draft that is there does not show who saved it, and one that is"
    " missing may still appear later."
)
READ_NOTE = (
    "A read may have run in Mailopoly without its result reaching the Agent. Reads are never"
    " blocked or resolved; if it matters, look in Mailopoly for an effect the tool may have had."
)
