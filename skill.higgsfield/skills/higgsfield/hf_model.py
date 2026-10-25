"""Pure rules of the Branespace higgsfield skill, 0.1.0: option values, prompt rules, money,
canonical JSON, keyed digests, stamps and codes, the scrub, the reflection checks, the status
projection, media magic and dimensions, the key format and the stored value, and fixed texts.

hf_rest.py loads this module by its explicit path after its self-check; the other entry scripts
reach it through hf_rest.py. It is never run on its own and never imported through the import
path. It opens no file or socket, reads no clock and imports nothing of the skill: callers pass
every input. A function raises ValueError on a value it does not accept; Broken names the rule a
command-line value broke. Standard library only, Python 3.9 or later.
"""

import base64
import decimal
import hashlib
import hmac
import json
import math
import re
import unicodedata

VERSION = "0.1.0"
CENT, MAX_USD_CEILING = decimal.Decimal("0.01"), decimal.Decimal("5.00")
USD_LIMIT, CREDITS_LIMIT = decimal.Decimal("1000"), decimal.Decimal("1000000")
PROMPT_MIN, PROMPT_MAX, PROMPT_MAX_BYTES, PROMPT_MAX_LINES = 3, 2000, 7000, 20
ERROR_TEXT_CAP, MAX_DIMENSION, JPEG_SCAN = 300, 16384, 1048576
KEY_ID_MIN, KEY_ID_MAX, SECRET_MIN, SECRET_MAX, VALUE_MAX = 8, 256, 16, 1024, 1713
# Command-line values (commands.md, Values): shapes, counts with their bounds, and the amount.
SHAPES = {"receipt": "[0-9a-f]{16}", "repeat-of": "[0-9a-f]{16}", "image": "[1-4]"}
SHAPES.update({"expect": "g-[0-9a-f]{32}", "confirm": "[A-Z2-7]{10}"})
_SHAPES = {name: re.compile(pattern) for name, pattern in SHAPES.items()}
BOUNDS = {"wait": 60, "images": 50, "videos": 10}
FREE = ("spend", "send-prompt-to", "send-image-to")  # the command compares them exactly
_COUNT, _AMOUNT = re.compile("0|[1-9][0-9]{0,2}"), re.compile("(?:0|[1-9])[.][0-9]{2}")
_ESTIMATE = re.compile("[0-9]{1,6}(?:[.][0-9]{1,6})?")
_UUID = re.compile("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_CORRELATION = re.compile("[A-Za-z0-9._:-]{1,128}")
_VALUE = re.compile("hf1[.]([A-Za-z0-9_-]{11,342})[.]([A-Za-z0-9_-]{22,1366})")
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
    """A command-line value that breaks its rule: shape, range, choice, length, characters,
    lines, mixed_scripts, key_id or key_secret."""

    def __init__(self, rule):
        super().__init__(rule)
        self.rule = rule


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
        raise ValueError("too deep") from None


def canonical(value):
    """Sorted keys, compact separators and ASCII escapes: every digest input."""
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"))


def sha256(data):
    return hashlib.sha256(data.encode("ascii") if isinstance(data, str) else data).hexdigest()


# Command-line values. Each returns the parsed value or raises Broken with the rule.
def option_value(name, text, choices=None):
    """One option's value; choices is the closed set of a profile or an option, when it has one."""
    if choices is not None:
        if text not in choices:
            raise Broken("choice")
        return text
    if name in _SHAPES:
        if _SHAPES[name].fullmatch(text) is None:
            raise Broken("shape")
        return int(text) if name == "image" else text
    if name in BOUNDS:
        if _COUNT.fullmatch(text) is None:
            raise Broken("shape")
        if int(text) > BOUNDS[name]:
            raise Broken("range")
        return int(text)
    if name == "max-usd":
        return amount(text)
    if name == "prompt":
        return prompt_text(text)
    if name in FREE:
        return text
    raise Broken("shape")


def amount(text):
    """AMOUNT: one digit without a leading zero, a point and two digits, at least 0.01."""
    if _AMOUNT.fullmatch(text) is None:
        raise Broken("shape")
    value = decimal.Decimal(text)
    if value < CENT:
        raise Broken("range")
    return value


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


def _alphabets(word):
    """The look-alike alphabets among the letters of one word."""
    names = (unicodedata.name(c, "") for c in word if unicodedata.category(c) in _LETTERS)
    return {name.split(" ", 1)[0] for name in names} & LOOK_ALIKE


def mixed(value):
    """Whether a word (a run of letters, digits and _) mixes two look-alike alphabets."""
    if value.isascii():
        return False
    return any(len(_alphabets(word)) > 1 for word in _WORD.split(value) if not word.isascii())


def prompt_text(value):
    """10.1: 3 to 2,000 characters and at most 7,000 UTF-8 bytes; LF only, at most 20; no
    refused or invisible character; no space or line break at either end; NFC; no word mixing
    look-alike alphabets. Never stripped or rewritten."""
    if not PROMPT_MIN <= len(value) <= PROMPT_MAX:
        raise Broken("length")
    if len(value.encode("utf-8", "surrogatepass")) > PROMPT_MAX_BYTES:
        raise Broken("length")
    if "\r" in value or value.count("\n") > PROMPT_MAX_LINES:
        raise Broken("lines")
    if any(bad_character(character, "\n") for character in value):
        raise Broken("characters")
    if value != value.strip(" \n") or unicodedata.normalize("NFC", value) != value:
        raise Broken("characters")
    if mixed(value):
        raise Broken("mixed_scripts")
    return value


def text_checks(value):
    """The count of characters outside ASCII and the sorted first words of the Unicode names of
    the letters, for the agreement."""
    scripts = set()
    for character in value:
        if unicodedata.category(character).startswith("L"):
            name = unicodedata.name(character, "")
            scripts.add(name.split(" ", 1)[0] if name else "OTHER")
    return {"non_ascii": sum(1 for c in value if ord(c) > 127), "scripts": sorted(scripts)}


def fence(text):
    """Backticks, at least three and one more than the longest backtick run in the text."""
    longest = run = 0
    for character in text:
        run = run + 1 if character == "`" else 0
        longest = max(longest, run)
    return "`" * max(3, longest + 1)


# Money: estimates as Higgsfield sent them, the suggested amount and the ceiling.
def estimate_number(value, limit):
    """(Decimal, text) of one estimate field: a string of digits with at most six decimals, or a
    finite non-negative JSON number, within limit; ValueError otherwise."""
    if isinstance(value, str):
        if _ESTIMATE.fullmatch(value) is None:
            raise ValueError("estimate text")
        number, text = decimal.Decimal(value), value
    elif type(value) in (int, float) and math.isfinite(value):
        number = decimal.Decimal(repr(value))
        number = number.copy_abs() if number == 0 else number
        text = format(number, "f")
    else:
        raise ValueError("estimate value")
    if number < 0 or number > limit:
        raise ValueError("estimate range")
    return number, text


def estimate(value):
    """((usd, text), (credits, text)) of a valid estimate object; other keys are ignored."""
    if not isinstance(value, dict) or "usd" not in value or "credits" not in value:
        raise ValueError("estimate")
    return estimate_number(value["usd"], USD_LIMIT), estimate_number(
        value["credits"], CREDITS_LIMIT
    )


def suggested(price):
    """The price rounded up to cents, at least 0.01, as text with two decimals."""
    return format(max(price.quantize(CENT, rounding=decimal.ROUND_CEILING), CENT), ".2f")


def spend_text(text):
    return "up to " + text + " USD of my Higgsfield balance"


# The key, its stored value and the item the shared vault keeps (5.1, 5.2).
def key_part(value, low, high):
    good = isinstance(value, str) and low <= len(value) <= high
    return good and all(33 <= ord(character) <= 126 and character != ":" for character in value)


def check_key(key_id, secret):
    if not key_part(key_id, KEY_ID_MIN, KEY_ID_MAX):
        raise Broken("key_id")
    if not key_part(secret, SECRET_MIN, SECRET_MAX):
        raise Broken("key_secret")


def _b64(text):
    return base64.urlsafe_b64encode(text.encode("ascii")).decode("ascii").rstrip("=")


def encode(key_id, secret):
    """hf1. and the URL-safe base64 of the key ID and of the secret, without padding."""
    check_key(key_id, secret)
    return "hf1." + _b64(key_id) + "." + _b64(secret)


def decode(value):
    """(key ID, secret) of a stored value this skill wrote; ValueError for anything else."""
    match = _VALUE.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        raise ValueError("stored value")
    parts = [base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)) for part in match.groups()]
    key_id, secret = (part.decode("ascii") for part in parts)
    if encode(key_id, secret) != value:
        raise ValueError("stored value")
    return key_id, secret


def secrets(key_id, secret):
    return [("key_id", key_id), ("key_secret", secret), ("pair", key_id + ":" + secret)]


def header(key_id, secret):
    return "Key " + key_id + ":" + secret


SERVICE = "ai.branespace.skill.higgsfield"
VAULT_ITEM = {"service": SERVICE, "account": "api-key", "label": "Branespace Higgsfield API key"}
VAULT_ITEM["attributes"] = {"service": SERVICE, "account": "api-key"}
VAULT_ITEM["attributes"]["xdg:schema"] = SERVICE + ".v1"
VAULT_ITEM.update(target=SERVICE + "/api-key", value_max=VALUE_MAX)
VAULT_ITEM["value_pattern"] = r"hf1\.[A-Za-z0-9_-]{11,342}\.[A-Za-z0-9_-]{22,1366}"
STORE_NAMES = {"keychain": "the login Keychain", "secret_service": "the Secret Service"}
STORE_NAMES["credential_manager"] = "Windows Credential Manager"


# Keyed digests (6.5): every purpose derived from state.key.
def derive(state_key, purpose):
    return hmac.new(
        state_key, b"branespace-higgsfield-" + purpose + b"-v1\0", hashlib.sha256
    ).digest()


def _mac(state_key, purpose, data):
    return hmac.new(derive(state_key, purpose), data, hashlib.sha256)


def body_digest(state_key, body):
    return _mac(state_key, b"body", body.encode("ascii")).hexdigest()


def fingerprint(state_key, profile, route, body):
    return _mac(state_key, b"print", canonical([profile, route, body]).encode("ascii")).hexdigest()


def key_fp(state_key, key_id):
    return _mac(state_key, b"keyfp", key_id.encode("ascii")).hexdigest()[:16]


def digests(state_key, profile, route, real, priced):
    """body_sha of the real body, priced_sha of the placeholder body, and the fingerprint."""
    body_sha, priced_sha = body_digest(state_key, real), body_digest(state_key, priced)
    return body_sha, priced_sha, fingerprint(state_key, profile, route, real)


def expect_stamp(state_key, review, profile, route, body_sha):
    data = canonical([review, profile, route, body_sha]).encode("ascii")
    return "g-" + _mac(state_key, b"stamp", data).hexdigest()[:32]


def confirm_code(state_key, review, profile, route, body, placeholder, priced_sha, usd, max_usd,
                 expect, repeat_of):  # fmt: skip
    """The confirmation code: the real body, the placeholder's ID and digest, its estimate and
    the agreed most-you-accept amount (6.5, S2, O5)."""
    value = ["higgsfield-confirm-v2", review, profile, route, body, placeholder, priced_sha, usd]
    value += [max_usd, expect, repeat_of]
    digest = _mac(state_key, b"confirm", canonical(value).encode("ascii")).digest()
    return base64.b32encode(digest).decode("ascii")[:10]


# The scrub (10.2): one forward pass over runs, linear, no pattern search over the text.
_RUN = re.compile(r"(\s+)")
MAX_RUN, PEM_LIMIT = 2048, 16384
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
_DIGITS, _UPPER = "0123456789", "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
_KEY_CHARACTERS = frozenset(_UPPER + _UPPER.lower() + _DIGITS + "_-")
_UPPER_DIGITS = frozenset(_UPPER + _DIGITS)
_QUIET = frozenset(LABELS + QUALIFIERS + ("code", "is", "was"))


def _tail(run, start, need, allowed=_KEY_CHARACTERS):
    part = run[start : start + need]
    return len(part) == need and all(character in allowed for character in part)


def _jwt(run):
    """A part holding eyJ with 8 characters after it, a dot, a part of 8, a dot and a part of 8."""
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
    kinds = lambda at: run[at : at + 1] in SLACK_KINDS and run[at + 1 : at + 2] == "-"  # noqa: E731
    return _found(run, "xox", kinds) or _found(
        run, "AKIA", lambda at: _tail(run, at, 16, _UPPER_DIGITS)
    )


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
    found = enumerate(following)
    return any(run == "key-----" and at and following[at - 1] == "private" for at, run in found)


def _wrapped_link(low):
    """A Markdown target or an attribute value that starts with a link prefix."""
    for mark in ("](", "="):
        at = low.find(mark)
        while at >= 0:
            start = at + len(mark)
            start += low[start : start + 1] in ("'", '"')
            if low.startswith(LINK_PREFIXES, start):
                return True
            at = low.find(mark, at + 1)
    return False


def scrub(text):
    """(text, changed): every whitespace run kept exactly; a run longer than 2,048 characters,
    a link, a known secret shape, a private-key block or a labelled code is replaced."""
    if not text:
        return text, False
    parts, previous, before = _RUN.split(text), "", ""
    pending, pem, ending, changed = False, 0, False, False
    for index in range(0, len(parts), 2):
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


def printed_length(character):
    code = ord(character)
    if 0x20 <= code < 0x7F:
        return 2 if character in '"\\' else 1
    if character in "\b\f\n\r\t":
        return 2
    return 12 if code > 0xFFFF else 6


def printed_cut(value, limit):
    """At most limit characters of ASCII output, never splitting an escape: (text, was cut)."""
    total = 0
    for index, character in enumerate(value):
        total += printed_length(character)
        if total > limit:
            return value[:index], True
    return value, False


def error_text(value):
    """Higgsfield's error text for printing: scrubbed first, then cut; (text, cut, redacted)."""
    clean, redacted = scrub(value)
    short, cut = printed_cut(clean, ERROR_TEXT_CAP)
    return short, cut, redacted


# Reflected credentials (5.7): four views of each reply, each one pass over the original.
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


def reflected(blobs, secrets_):
    """The name of the first secret found in any view of any blob, or None; a secret shorter
    than 8 characters is not searched."""
    wanted = [(name, value.encode("ascii")) for name, value in secrets_ if value]
    wanted = [(name, value) for name, value in wanted if len(value) >= MIN_SECRET]
    for blob in blobs if wanted else ():
        if blob is None:
            continue
        blob = blob.encode("ascii", "backslashreplace") if isinstance(blob, str) else bytes(blob)
        for view in views(blob):
            for name, value in wanted:
                if value in view:
                    return name
    return None


def windowed(lines, secrets_):
    """The first secret of which a line holds any 16-character window, the JSON-escaped form of
    a secret with a quote or a backslash included (S7); a shorter secret is searched whole."""
    found = list(secrets_)
    found += [
        (name, json.dumps(v)[1:-1]) for name, v in secrets_ if v and any(c in v for c in '"\\')
    ]
    seen = {line[at : at + WINDOW] for line in lines for at in range(len(line) - WINDOW + 1)}
    for name, value in found:
        if not value or len(value) < MIN_SECRET:
            continue
        if len(value) < WINDOW:
            if any(value in line for line in lines):
                return name
        elif any(value[at : at + WINDOW] in seen for at in range(len(value) - WINDOW + 1)):
            return name
    return None


# Replies (7.7, 8.1): request IDs, statuses, the pinned URLs and the outputs of a kind.
STATUSES = ("queued", "in_progress", "completed", "failed", "nsfw", "canceled")
TERMINAL = ("completed", "failed", "nsfw", "canceled")
MAX_IMAGES = 4


def uuid_ok(value):
    return isinstance(value, str) and _UUID.fullmatch(value) is not None


def _pinned(value, request_id, origin):
    """status_url and cancel_url absent (or null) or exactly the pinned URLs of this request."""
    base = origin + "/requests/" + request_id
    good = value.get("status_url") in (None, base + "/status")
    return good and value.get("cancel_url") in (None, base + "/cancel")


def submission(value, origin):
    """(request_id or None, status or None) of a generation reply; the status is None unless the
    reply is a JSON object with a UUID, a provider status and the pinned URLs."""
    if not isinstance(value, dict):
        return None, None
    request_id = value.get("request_id") if uuid_ok(value.get("request_id")) else None
    status = value.get("status")
    good = request_id is not None and status in STATUSES and _pinned(value, request_id, origin)
    return request_id, (status if good else None)


def outputs(value, kind):
    """The output URLs of a completed reply for one kind: 1 to 4 images or one video; none when
    the field is missing, null or empty; ValueError when it breaks its shape."""
    if kind == "image":
        items = value.get("images")
        if items is None or items == []:
            return []
        if not isinstance(items, list) or len(items) > MAX_IMAGES:
            raise ValueError("images")
    else:
        items = value.get("video")
        if items is None:
            return []
        items = [items]
    if not all(isinstance(item, dict) and isinstance(item.get("url"), str) for item in items):
        raise ValueError("media output")
    return [item["url"] for item in items]


def status_object(value, request_id, kind, origin):
    """(status, error text or None, output URLs) of a valid status reply naming this request;
    an unknown status is never mapped; ValueError otherwise. URLs are never stored or printed."""
    if not isinstance(value, dict) or value.get("request_id") != request_id:
        raise ValueError("another request answered")
    status, error = value.get("status"), value.get("error")
    if status not in STATUSES or not _pinned(value, request_id, origin):
        raise ValueError("status")
    if error is not None and not isinstance(error, str):
        raise ValueError("error")
    return status, error, (outputs(value, kind) if status == "completed" else [])


# The codes of a reply other than its success (7.1 step 8, 8.1 step 5).
PRICE_CODES = {400: "estimate_refused", 422: "estimate_refused", 401: "key_rejected"}
PRICE_CODES.update({403: "insufficient_credits", 404: "model_unavailable"})
PRICE_CODES.update({423: "model_unavailable", 503: "model_unavailable"})
STATUS_CODES = {401: "key_rejected", 404: "request_not_found"}


def reply_code(status, codes):
    """A reply's code by the route's table; else 3xx, 429 and 5xx are higgsfield_unavailable and
    any other status is bad_response."""
    if status in codes:
        return codes[status]
    if 300 <= status < 400 or status == 429 or 500 <= status < 600:
        return "higgsfield_unavailable"
    return "bad_response"


def correlation(values):
    """One X-Correlation-ID value of 1 to 128 of A-Za-z0-9._:-, or None."""
    if len(values) != 1:
        return None
    return values[0] if _CORRELATION.fullmatch(values[0]) else None


# Media (8.5): magic, dimensions and the declared type; the bytes are kept exactly as received.
IMAGE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
VIDEO_TYPES = {"video/mp4": "mp4", "video/quicktime": "mov"}
MP4_BRANDS = (b"isom", b"iso2", b"iso4", b"iso5", b"iso6", b"mp41", b"mp42", b"avc1", b"M4V ")
MP4_BRANDS += (b"dash", b"msnv")
NEUTRAL_TYPES = ("application/octet-stream", "binary/octet-stream")
_SOF = frozenset((0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF))


def _number(data, start, size, order="big"):
    if len(data) < start + size:
        raise ValueError("short")
    return int.from_bytes(data[start : start + size], order)


def sniff(head):
    """(type, width, height) of the first bytes, dimensions None where not parsed here."""
    if head[:8] == b"\x89PNG\r\n\x1a\n":
        if head[8:16] != b"\x00\x00\x00\x0dIHDR":
            raise ValueError("png header")
        width, height = _number(head, 16, 4), _number(head, 20, 4)
        if not (1 <= width <= MAX_DIMENSION and 1 <= height <= MAX_DIMENSION):
            raise ValueError("png size")
        return "image/png", width, height
    if head[:3] == b"\xff\xd8\xff":
        return "image/jpeg", None, None
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        chunk = head[12:16]
        if chunk == b"VP8 ":
            return (
                "image/webp",
                _number(head, 26, 2, "little") & 0x3FFF,
                _number(head, 28, 2, "little") & 0x3FFF,
            )
        if chunk == b"VP8L":
            bits = _number(head, 21, 4, "little")
            return "image/webp", (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
        if chunk == b"VP8X":
            return (
                "image/webp",
                _number(head, 24, 3, "little") + 1,
                _number(head, 27, 3, "little") + 1,
            )
        raise ValueError("webp chunk")
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in MP4_BRANDS:
            return "video/mp4", None, None
        if brand == b"qt  ":
            return "video/quicktime", None, None
    raise ValueError("not an accepted image or video")


def media(head, declared, kind):
    """(type, extension, width, height) of an output's first bytes: the type must fit the kind,
    and a declared type other than the two octet-stream types must be the same one."""
    if declared == "text/html":
        raise ValueError("html")
    found, width, height = sniff(head)
    types = IMAGE_TYPES if kind == "image" else VIDEO_TYPES
    if found not in types or (declared is not None and declared not in NEUTRAL_TYPES + (found,)):
        raise ValueError("type")
    return found, types[found], width, height


def jpeg_size(data):
    """(width, height) from the first SOF marker within the first 1 MiB, or (None, None)."""
    data, at = data[:JPEG_SCAN], 2
    while at + 4 <= len(data):
        if data[at] != 0xFF:
            return None, None
        marker = data[at + 1]
        if marker == 0xFF:
            at += 1
            continue
        if marker in (0x01, 0xD0, 0xD1, 0xD2, 0xD3, 0xD4, 0xD5, 0xD6, 0xD7):
            at += 2
            continue
        if marker in (0xD9, 0xDA):
            return None, None
        length = int.from_bytes(data[at + 2 : at + 4], "big")
        if marker in _SOF and at + 9 <= len(data):
            return int.from_bytes(data[at + 7 : at + 9], "big"), int.from_bytes(
                data[at + 5 : at + 7], "big"
            )
        if length < 2:
            return None, None
        at += 2 + length
    return None, None


# attach (9.2 step 3): only an image that can never fail a later model request.
ATTACH_MAX_BYTES, ATTACH_MAX_SIDE, ATTACH_MAX_PIXELS = 786432, 8000, 40000000


def attachable(entry):
    """(fits, reason): a JPEG, PNG or WebP of at most 786,432 bytes, at most 8,000 pixels a side
    and 40 million in all."""
    if entry["type"] not in IMAGE_TYPES:
        return False, "type"
    if entry["bytes"] > ATTACH_MAX_BYTES:
        return False, "too_large"
    width, height = entry["width"], entry["height"]
    if width is None or height is None or max(width, height) > ATTACH_MAX_SIDE:
        return False, "dimensions"
    return (True, None) if width * height <= ATTACH_MAX_PIXELS else (False, "dimensions")


# Fixed texts.
DISCLOSURE = (
    "This estimate sent Higgsfield only these settings, with a fixed placeholder in place of your"
    " prompt; your prompt has not been sent to Higgsfield. If you reply with the code, the generate"
    " command sends your prompt and these settings to Higgsfield, which uses {VENDOR}'s model to"
    " make the {KIND}: first for a final price check of the exact request, then for the generation,"
    " and it stops before generating if that price is above the most you accept. The charge comes"
    " from your prepaid Higgsfield API balance. Higgsfield documents that failed and moderated"
    " requests are not charged and that a canceled queued request is refunded. Higgsfield may use"
    " prompts and outputs to train its models unless you have an Enterprise agreement, and keeps"
    " outputs for at least seven days. Never put a real person's full name, contact details or"
    " other sensitive personal data in a prompt, never ask for a real, identifiable person without"
    " their permission, and never ask for anything sexual or harmful about minors."
)
SAVE_NOTICE = (
    "Saved files stay until you delete them. Higgsfield keeps outputs for at least seven days."
)
ATTACH_NOTICE = (
    "The image appears in the conversation after this turn, only if the turn completes. From the"
    " next turn on, Branespace sends it to the model provider as an image on every turn until"
    " eight newer attachments, or 16 MiB of them, displace it; Don't use excludes it for one turn"
    " only."
)
PROMPT_MARK = "(the prompt above)"


def disclosure(vendor, kind):
    return DISCLOSURE.replace("{VENDOR}", vendor).replace("{KIND}", kind)


if __name__ == "__main__":
    raise SystemExit(2)
