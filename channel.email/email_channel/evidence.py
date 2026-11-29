"""Sender evidence from the receiving server's Authentication-Results field (RFC 8601).

A receiving server prepends its own field (RFC 8601 sections 2.1 and 4.1) and
must delete any arriving field that claims its authserv-id (section 5). Only the
topmost field carrying the configured authserv-id is read, so a forged field
lower down is ignored; fields with other ids are never trusted. A server that
adds no field at all, or keeps forged ones, defeats this check.

The From domain counts as authenticated when that field shows a DMARC pass for it
(RFC 7489 section 11.1, header.from), or a DKIM pass whose signing domain is
exactly that domain (strict alignment, RFC 7489 section 3.1.1). A DMARC failure
refuses the message even when a DKIM signature passed. This authenticates a
domain, never a person, a device or the message's content.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

MAX_FIELD_CHARS = 8_192
DMARC_FAILURES = frozenset(("fail", "temperror", "permerror"))
_TOKEN = re.compile(r"[A-Za-z0-9!#$%&'*+.^_`{|}~-]+")
_KEYWORD = re.compile(r"[a-z0-9](?:[a-z0-9-]*[a-z0-9])?")
_PAIR = re.compile(
    r"\s*([A-Za-z][A-Za-z0-9_.-]*(?:\s*/\s*[0-9]{1,8})?)\s*=\s*"
    r"(\"(?:\\.|[^\"\\])*\"|[^\s\"]+)\s*"
)
_VERSION = re.compile(r"[0-9]{1,8}")


@dataclass(frozen=True)
class Result:
    method: str
    result: str
    properties: dict


def _without_comments(value: str) -> str | None:
    """The field with RFC 5322 comments replaced by spaces; None when unbalanced."""
    out, depth, quoted, index = [], 0, False, 0
    while index < len(value):
        char = value[index]
        if char == "\\" and (quoted or depth):
            if index + 1 == len(value):
                return None
            if not depth:
                out.append(value[index : index + 2])
            index += 2
            continue
        if depth:
            if char == "(":
                depth += 1
                if depth > 8:
                    return None
            elif char == ")":
                depth -= 1
                if not depth:
                    out.append(" ")
        elif quoted:
            out.append(char)
            quoted = char != '"'
        elif char == '"':
            out.append(char)
            quoted = True
        elif char == "(":
            depth = 1
        elif char == ")":
            return None
        else:
            out.append(char)
        index += 1
    return None if depth or quoted else "".join(out)


def _segments(value: str) -> list[str] | None:
    """The field split at semicolons outside quoted strings."""
    parts, current, quoted, index = [], [], False, 0
    while index < len(value):
        char = value[index]
        if quoted and char == "\\":
            current.append(value[index : index + 2])
            index += 2
            continue
        if char == '"':
            quoted = not quoted
        if char == ";" and not quoted:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
        index += 1
    if quoted:
        return None
    parts.append("".join(current))
    return parts


def _unquote(value: str) -> str:
    if len(value) >= 2 and value[0] == value[-1] == '"':
        return re.sub(r"\\(.)", r"\1", value[1:-1])
    return value


def _printable(text: str) -> bool:
    return text.isascii() and not any(ord(c) < 32 and c != "\t" or c == "\x7f" for c in text)


def _prepared(field: object) -> list[str] | None:
    """Comment-free semicolon segments of one bounded printable ASCII field, or None."""
    if type(field) is not str or not 0 < len(field) <= MAX_FIELD_CHARS:
        return None
    unfolded = re.sub(r"\r?\n(?=[ \t])", "", field)
    if not _printable(unfolded):
        return None
    text = _without_comments(unfolded)
    return None if text is None else _segments(text)


def _opening(field: str) -> str | None:
    """The authserv-id from the opening segment alone, which only the server writes.

    The rest of a genuine field echoes sender-chosen data, so its size or bytes
    must never decide which field is the server's.
    """
    head = re.sub(r"\r?\n(?=[ \t])", "", field[:1_024]).partition(";")[0]
    if len(head) > 512 or not _printable(head):
        return None
    text = _without_comments(head)
    words = text.split() if text is not None else []
    if not 1 <= len(words) <= 2 or (len(words) == 2 and not _VERSION.fullmatch(words[1])):
        return None
    if _TOKEN.fullmatch(words[0]):
        return words[0].lower()
    identity = _unquote(words[0])
    if identity == words[0] or _TOKEN.fullmatch(identity) is None:
        return None
    return identity.lower()


def authserv_id(field: object) -> str | None:
    """The lowercase authserv-id that opens a field, or None when there is none."""
    return _opening(field) if type(field) is str and field else None


def _result(segment: str) -> Result | None:
    pairs, position = [], 0
    while position < len(segment):
        match = _PAIR.match(segment, position)
        if match is None:
            return None
        pairs.append((re.sub(r"\s+", "", match[1]).lower(), _unquote(match[2])))
        position = match.end()
    if not pairs:
        return None
    (method, result), properties = pairs[0], {}
    method = method.partition("/")[0]
    result = result.lower()
    if not _KEYWORD.fullmatch(method) or not _KEYWORD.fullmatch(result):
        return None
    for key, value in pairs[1:]:
        if "/" in key or key in properties:
            return None  # A repeated property is ambiguous.
        properties[key] = value
    return Result(method, result, properties)


def parse(field: object) -> tuple[str, tuple[Result, ...]] | None:
    """(authserv-id, results) of one well-formed field, or None."""
    identity = authserv_id(field)
    segments = _prepared(field)
    if identity is None or segments is None:
        return None
    rest = [segment.strip() for segment in segments[1:]]
    if len(rest) > 1 and not rest[-1]:
        rest.pop()  # Tolerate one trailing semicolon.
    if rest == ["none"]:
        return identity, ()
    results = []
    for segment in rest:
        if not segment:
            return None
        parsed = _result(segment)
        if parsed is None:
            return None
        results.append(parsed)
    return identity, tuple(results)


def _dkim_aligned(result: Result, domain: str) -> bool:
    signer = result.properties.get("header.d")
    if signer is not None:
        return signer.lower() == domain
    agent = result.properties.get("header.i")
    return agent is not None and "@" in agent and agent.rpartition("@")[2].lower() == domain


def domain_authenticated(results: tuple[Result, ...], domain: str) -> bool:
    dmarc = [item for item in results if item.method == "dmarc"]
    for item in dmarc:
        if item.result in DMARC_FAILURES:
            return False
        if item.result == "pass" and item.properties.get("header.from", "").lower() != domain:
            return False
    if any(item.result == "pass" for item in dmarc):
        return True
    return any(
        item.method == "dkim" and item.result == "pass" and _dkim_aligned(item, domain)
        for item in results
    )


def sender_authenticated(fields, trusted_id: str, domain: str) -> bool:
    """Whether the topmost field of the trusted server authenticates the From domain.

    ``fields`` are the raw Authentication-Results values in header order, topmost
    first. An unreadable field that opens with the trusted id refuses the message.
    """
    for field in fields:
        if authserv_id(field) != trusted_id:
            continue
        parsed = parse(field)
        return parsed is not None and domain_authenticated(parsed[1], domain)
    return False
