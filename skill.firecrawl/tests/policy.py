"""The command policy as one executable check: classify() accepts exactly the documented forms.

It mirrors SKILL.md: curl's absolute path outside folders that others can fill, the fixed prefix
with the user's key file in their home folder, one URL on a documented route, and for a POST one
body with the documented keys, fixed values, ranges, target URL rules and schema subset, its free
text without the ASCII double quote (the Firecrawl workbench kick-start's model.py, simplified to
what a reviewer can read). The documents' placeholders are accepted only together, never mixed
with real values.
"""

from __future__ import annotations

import ipaddress
import json
import re
from urllib.parse import parse_qsl, unquote, urlsplit

from tests.support import (
    API,
    BODY_FORMS,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_BODY_BYTES,
    PREFIX,
    compact,
    hidden_characters,
)

UUID = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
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
# key file of setup step 4; never /Users/Shared, which every account can write to.
_CONFIG = re.compile(
    r"/(?:Users/(?!(?i:shared)/)|home/)[A-Za-z0-9._-]+/\.config/brane-firecrawl/firecrawl\.curl"
)
_JOB_ROUTE = re.compile(
    rf"(crawl|batch/scrape)/(?P<id>{UUID}|JOB_ID)"
    rf"(/errors|\?skip=(?P<skip>0|[1-9][0-9]{{0,7}}|N)&limit=[15])?"
)
_READS = {
    "team/credit-usage": "check credits",
    "team/activity?endpoint=crawl&limit=20": "crawl activity",
    "team/activity?endpoint=batch_scrape&limit=20": "batch activity",
}
_POSTS = {
    "map": "map", "search": "search", "scrape": "scrape", "crawl": "start crawl",
    "batch/scrape": "start batch",
}
_SCRAPE_KEYS = (
    "formats", "onlyMainContent", "maxAge", "storeInCache", "timeout", "proxy",
    "skipTlsVerification", "parsers",
)
_FIXED_SCRAPE = {
    "maxAge": 0, "storeInCache": False, "timeout": 45000, "proxy": "basic",
    "skipTlsVerification": False, "parsers": [],
}
_FORMATS = ("markdown", "links", "html")
_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
# The URL Standard's "ends in a number" test: a host whose last label is all digits, or 0x or 0X
# followed only by hex digits (none at all included), is an IPv4 address in another notation,
# such as 127.1, 0x7f000001 or 08.08.08.08. It deliberately replaces the kick-start's broader
# rule, which refused every host made only of digits, dots, x and a-f, such as cafe.de.
_NUMERIC_LABEL = re.compile(r"[0-9]+|0x[0-9a-f]*", re.IGNORECASE)
_LOCAL_SUFFIXES = (".localhost", ".local", ".internal", ".lan")
# Firecrawl's billing page and source (tag v2.11.444): X profile and post URLs on these hosts
# and their www. forms go to xAI's Grok for 30 credits a page. Every subdomain and path is
# refused as a margin, so the rule does not copy Firecrawl's handle and reserved-path lists.
_X_HOSTS = ("x.com", "twitter.com", "mobile.twitter.com")
_X_SUFFIXES = (".x.com", ".twitter.com")
# Firecrawl's billing page and scrape documentation (read on 2026-12-04): Firecrawl does not
# fetch LinkedIn. Third-party data providers answer profile and company pages, also on country
# and mobile subdomains such as uk.linkedin.com and m.linkedin.com, for 5 to 40 credits a page
# plus format surcharges, in place of the 1-credit scrape. Every subdomain and path is refused
# as a margin, as for X. Short links such as lnkd.in stay allowed, as t.co does for X: those
# pages name only linkedin.com URLs, and a textual check cannot see where a link redirects.
_LINKEDIN_HOSTS = ("linkedin.com",)
_LINKEDIN_SUFFIXES = (".linkedin.com",)
_CREDENTIAL_QUERY = re.compile(
    r"token|secret|password|passwd|api.?key|authorization|credential|signature"
    r"|^code$|^sig$|^auth$|^key$|^session(?:id|_id)?$",
    re.IGNORECASE,
)
_BAD_PERCENT = re.compile(r"%[0-9a-fA-F]{0,1}(?:[^0-9a-fA-F]|$)")
_PROPERTY = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
_SCHEMA_KEYWORDS = frozenset(
    {"type", "properties", "required", "additionalProperties", "items", "description", "enum"}
)
_TYPES = frozenset({"object", "array", "string", "number", "integer", "boolean", "null"})


class PolicyError(AssertionError):
    """A request outside the documented forms."""


def _fail(message: str) -> None:
    raise PolicyError(message)


def classify(arguments: list[str] | tuple[str, ...]) -> str:
    """Return the label of one documented request, or raise AssertionError."""
    arguments = tuple(arguments)
    if len(arguments) > MAX_ARGUMENTS:
        _fail(f"more than {MAX_ARGUMENTS} arguments")
    for argument in arguments:
        if len(argument.encode("utf-8")) > MAX_ARGUMENT_BYTES:
            _fail(f"argument over {MAX_ARGUMENT_BYTES} bytes")
    placeholder = _check_program(arguments)
    if arguments[1 : len(PREFIX) - 1] != PREFIX[1:-1] or len(arguments) <= len(PREFIX):
        _fail(f"request does not carry the exact fixed prefix: {arguments!r}")
    _check_config(arguments[len(PREFIX) - 1], placeholder)
    *options, url = arguments[len(PREFIX) :]
    method, name = _route(url, placeholder)
    options = tuple(options)
    if method == "get" and options == ():
        return name
    if method == "job" and options == ("-X", "DELETE"):
        return "cancel " + name
    if method == "post" and len(options) == 2 and options[0] == "--json":
        return check_body(name, options[1], placeholder=placeholder)
    _fail(f"tail is not one of the allowed forms for {url!r}: {options!r}")
    raise AssertionError("unreachable")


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


def _check_config(argument: str, placeholder: bool) -> None:
    if argument == "CONFIG":
        if not placeholder:
            _fail(f"CONFIG is a placeholder; a real curl path needs the real file: {argument!r}")
        return
    if _CONFIG.fullmatch(argument) is None or _dot_parts(argument):
        _fail("-K takes the user's file in their home folder, /Users/NAME or /home/NAME, then "
              f"/.config/brane-firecrawl/firecrawl.curl: {argument!r}")
    if placeholder:
        # On a disk that ignores case, /usr/bin/env runs curl for CURL: the placeholders are the
        # documents' shapes, never a command, so they never mix with real values.
        _fail(f"CURL is a placeholder; it goes only with the placeholder CONFIG: {argument!r}")


def _placeholder_allowed(placeholder: bool, value: object) -> None:
    if not placeholder:
        _fail(f"a real command carries no placeholder in its body: {value!r}")


def _route(url: str, placeholder: bool = True) -> tuple[str, str]:
    if not url.startswith(API):
        _fail(f"the last argument must start with {API}: {url!r}")
    route = url[len(API) :]
    if not re.fullmatch(r"[A-Za-z0-9/?=&_-]+", route):
        _fail(f"route has characters outside the documented forms: {url!r}")
    if route in _READS:
        return "get", _READS[route]
    if route in _POSTS:
        return "post", _POSTS[route]
    job = _JOB_ROUTE.fullmatch(route)
    if job is None:
        _fail(f"route is not one of the allowed routes: {url!r}")
        raise AssertionError("unreachable")
    if not placeholder and (job["id"] == "JOB_ID" or job["skip"] == "N"):
        _fail(f"a real command carries no placeholder in its URL: {url!r}")
    kind = "crawl" if job[1] == "crawl" else "batch"
    if job[3] is None:
        return "job", kind
    return "get", f"{kind} errors" if job[3] == "/errors" else f"{kind} status"


# ---------------------------------------------------------------------------------------------
# Bodies


def check_body(form: str, body: str, *, placeholder: bool = True) -> str:
    """Check one --json value for the route's form and return the form's label; a real command
    (placeholder False) carries no placeholder."""
    if body in BODY_FORMS:
        if not placeholder:
            _fail(f"a placeholder body goes only with the placeholder CONFIG: {body!r}")
        label = BODY_FORMS[body]
        if label != form and not (form == "scrape" and label == "extract"):
            _fail(f"{body} does not belong to {form}")
        return label
    if not body.startswith("{") or len(body.encode("utf-8")) > MAX_BODY_BYTES:
        _fail(f"--json takes one JSON object of at most {MAX_BODY_BYTES} bytes")
    parsed = _strict_json(body)
    if not isinstance(parsed, dict):
        _fail("the body is a JSON object")
    if body not in {compact(parsed), json.dumps(parsed, separators=(",", ":"))}:
        _fail(f"the body is compact JSON: {body!r}")
    checks = {
        "map": _check_map, "search": _check_search, "scrape": _check_page,
        "start crawl": _check_crawl, "start batch": _check_batch,
    }
    return checks[form](parsed, placeholder)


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


def _same(value: object, expected: object) -> bool:
    # JSON equality that keeps true apart from 1 and false apart from 0.
    return json.dumps(value) == json.dumps(expected)


def _keys(body: dict, expected: tuple[str, ...]) -> None:
    if tuple(body) != expected:
        _fail(f"the body has exactly the keys {expected}, in that order: {list(body)}")


def _integer(value: object, low: int, high: int, name: str) -> None:
    if type(value) is not int or not low <= value <= high:
        _fail(f"{name} is a whole number from {low} to {high}: {value!r}")


def _text(value: object, limit: int, name: str) -> None:
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        _fail(f"{name} is text of 1 to {limit} characters: {value!r}")
    if hidden_characters(value):
        _fail(f"{name} contains control or invisible characters: {value!r}")
    _no_quote(value, name)


def _no_quote(value: str, name: str) -> None:
    """Text after a quote could look like the body's own keys and values in the approval
    dialog, such as a second limit or skipTlsVerification."""
    if '"' in value:
        _fail(f"{name} holds no ASCII double quote: {value!r}")


def _fixed(body: dict, values: dict) -> None:
    for key, expected in values.items():
        if not _same(body[key], expected):
            _fail(f"{key} must be {json.dumps(expected)}: {json.dumps(body[key])}")


def _check_map(body: dict, placeholder: bool) -> str:
    keys = ("url", "limit", "includeSubdomains", "ignoreQueryParameters", "sitemap", "timeout")
    _keys(body, (*keys, "search") if "search" in body else keys)
    check_target(body["url"], placeholder)
    _integer(body["limit"], 1, 100, "the map limit")
    _fixed(body, {"includeSubdomains": False, "ignoreQueryParameters": True, "sitemap": "include",
                  "timeout": 45000})
    if "search" in body:
        _text(body["search"], 200, "the map search term")
        if body["search"] == "TERM":
            _placeholder_allowed(placeholder, body["search"])
    return "map"


def _check_search(body: dict, placeholder: bool) -> str:
    _keys(body, ("query", "limit", "sources", "safe", "timeout"))
    _text(body["query"], 500, "the query")
    if body["query"] == "QUERY":
        _placeholder_allowed(placeholder, body["query"])
    _integer(body["limit"], 1, 10, "the search limit")
    _fixed(body, {"sources": ["web"], "safe": True, "timeout": 45000})
    return "search"


def _check_scrape_options(options: dict, *, extract_allowed: bool) -> bool:
    """Check the shared scrape keys after url; return whether this is an extraction."""
    formats = options["formats"]
    extract = isinstance(formats, list) and any(isinstance(item, dict) for item in formats)
    if extract:
        if not extract_allowed:
            _fail(f"a JSON format only in an extract body: {formats!r}")
        _check_extract_format(formats)
        if options["onlyMainContent"] is not True:
            _fail("an extraction keeps onlyMainContent true")
    else:
        if (
            not isinstance(formats, list)
            or not formats
            or any(not isinstance(name, str) for name in formats)
            or len(formats) != len(set(formats))
        ):
            _fail(f"formats is a non-empty list of distinct names: {formats!r}")
        if [name for name in _FORMATS if name in formats] != formats:
            _fail(f"formats are markdown, links and html, in that order: {formats!r}")
        if type(options["onlyMainContent"]) is not bool:
            _fail("onlyMainContent is true or false")
    _fixed(options, _FIXED_SCRAPE)
    return extract


def _check_page(body: dict, placeholder: bool) -> str:
    _keys(body, ("url", *_SCRAPE_KEYS))
    check_target(body["url"], placeholder)
    return "extract" if _check_scrape_options(body, extract_allowed=True) else "scrape"


def _check_crawl(body: dict, placeholder: bool) -> str:
    _keys(
        body,
        ("url", "limit", "maxDiscoveryDepth", "crawlEntireDomain", "allowExternalLinks",
         "allowSubdomains", "ignoreRobotsTxt", "sitemap", "ignoreQueryParameters",
         "maxConcurrency", "delay", "scrapeOptions"),
    )
    check_target(body["url"], placeholder)
    _integer(body["limit"], 1, 25, "the crawl limit")
    _integer(body["maxDiscoveryDepth"], 0, 3, "the crawl depth")
    _fixed(body, {"crawlEntireDomain": False, "allowExternalLinks": False,
                  "allowSubdomains": False, "ignoreRobotsTxt": False, "sitemap": "skip",
                  "ignoreQueryParameters": True, "maxConcurrency": 1, "delay": 1})
    options = body["scrapeOptions"]
    if not isinstance(options, dict):
        _fail("scrapeOptions is an object")
    _keys(options, _SCRAPE_KEYS)
    _check_scrape_options(options, extract_allowed=False)
    return "start crawl"


def _check_batch(body: dict, placeholder: bool) -> str:
    _keys(body, ("urls", "ignoreInvalidURLs", "maxConcurrency", *_SCRAPE_KEYS))
    urls = body["urls"]
    if not isinstance(urls, list) or not 1 <= len(urls) <= 10:
        _fail(f"a batch has 1 to 10 URLs: {urls!r}")
    for url in urls:
        check_target(url, placeholder)
    if len({_normal_url(url) for url in urls}) != len(urls):
        _fail(f"a batch has distinct URLs: {urls!r}")
    _fixed(body, {"ignoreInvalidURLs": False, "maxConcurrency": 1})
    _check_scrape_options(body, extract_allowed=False)
    return "start batch"


def _check_extract_format(formats: list) -> None:
    if len(formats) != 2 or formats[0] != "markdown" or not isinstance(formats[1], dict):
        _fail(f"an extraction's formats are markdown and one JSON format: {formats!r}")
    json_format = formats[1]
    if tuple(json_format) != ("type", "schema", "prompt") or json_format["type"] != "json":
        _fail(f"the JSON format is type, schema and prompt: {json_format!r}")
    check_schema(json_format["schema"])
    _text(json_format["prompt"], 1000, "the extraction prompt")


def check_schema(schema: object) -> None:
    """The kick-start's schema subset: an object at the top, every object closed."""
    if not isinstance(schema, dict) or schema.get("type") != "object":
        _fail(f"the schema's top level is an object: {schema!r}")
    _check_schema_node(schema, 0, [0])


def _check_schema_node(node: object, depth: int, count: list[int]) -> None:
    count[0] += 1
    if not isinstance(node, dict) or depth > 5 or count[0] > 60:
        _fail("the schema is at most 60 nodes, 5 levels below the top")
    if set(node) - _SCHEMA_KEYWORDS:
        _fail(f"unsupported schema keywords: {sorted(set(node) - _SCHEMA_KEYWORDS)}")
    kind = node.get("type")
    if not isinstance(kind, str) or kind not in _TYPES:
        _fail(f"every schema states a supported type: {node!r}")
    if "description" in node:
        if (
            not isinstance(node["description"], str)
            or len(node["description"]) > 500
            or hidden_characters(node["description"])
        ):
            _fail("a description is plain text of at most 500 characters")
        _no_quote(node["description"], "a description")
    if "enum" in node:
        values = node["enum"]
        if not isinstance(values, list) or not 1 <= len(values) <= 20:
            _fail("an enum holds 1 to 20 values")
        for value in values:
            if isinstance(value, dict | list) or (isinstance(value, str) and hidden_characters(value)):
                _fail("enum values are plain scalars")
            if isinstance(value, str):
                _no_quote(value, "an enum value")
    if kind == "object":
        _check_object(node, depth, count)
    elif kind == "array":
        if {"properties", "required", "additionalProperties"} & set(node) or "items" not in node:
            _fail("an array schema has items and no object keywords")
        _check_schema_node(node["items"], depth + 1, count)
    elif {"properties", "required", "additionalProperties", "items"} & set(node):
        _fail(f"keywords do not match the type {kind}")


def _check_object(node: dict, depth: int, count: list[int]) -> None:
    properties = node.get("properties")
    if "items" in node or not isinstance(properties, dict) or len(properties) > 20:
        _fail("an object schema has at most 20 properties and no items")
    for name in properties:
        if not _PROPERTY.fullmatch(name):
            _fail(f"property names are plain identifiers: {name!r}")
    required = node.get("required", [])
    if (
        not isinstance(required, list)
        or any(not isinstance(name, str) or name not in properties for name in required)
        or len(required) != len(set(required))
    ):
        _fail("required names distinct declared properties")
    if node.get("additionalProperties", True) is not False:
        _fail("every object schema has additionalProperties false")
    for child in properties.values():
        _check_schema_node(child, depth + 1, count)


# ---------------------------------------------------------------------------------------------
# Target URLs


def check_target(url: object, placeholder: bool = True) -> None:
    """The kick-start's textual public-URL rules; "URL" is the documented placeholder, which a
    real command (placeholder False) never carries."""
    if url == "URL":
        _placeholder_allowed(placeholder, url)
        return
    if not isinstance(url, str) or not 1 <= len(url) <= 2048:
        _fail(f"a target URL is text of at most 2,048 characters: {url!r}")
        raise AssertionError("unreachable")
    if any(not 0x21 <= ord(character) <= 0x7E for character in url) or "\\" in url:
        _fail(f"a target URL is printable ASCII without spaces or backslashes: {url!r}")
    # The URL comes first in a body, so text after a quote could look like the fixed values.
    _no_quote(url, "a target URL")
    if not url.startswith(("https://", "http://")) or "#" in url:
        _fail(f"a target URL is http or https without a fragment: {url!r}")
    if any(ord(character) < 0x20 or ord(character) == 0x7F for character in unquote(url)):
        _fail(f"a target URL hides control characters: {url!r}")
    try:
        parts = urlsplit(url)
        port = parts.port
        host = parts.hostname
    except ValueError as error:
        raise PolicyError(f"malformed target URL: {url!r}") from error
    if not host or "@" in parts.netloc:
        _fail(f"a target URL has a host and no user name or password: {url!r}")
    if port is not None and port not in {80, 443}:
        _fail(f"a target URL uses port 80, 443 or none: {url!r}")
    _check_host(host, url)
    for name, _ in parse_qsl(parts.query, keep_blank_values=True):
        if _CREDENTIAL_QUERY.search(name):
            _fail(f"a target URL has no credential-like query names: {url!r}")
    # The host already refuses "%", so the path and the query hold every percent sign.
    if _BAD_PERCENT.search(parts.path) or _BAD_PERCENT.search(parts.query):
        _fail(f"a target URL has valid percent-encoding: {url!r}")


def _check_host(host: str, url: str) -> None:
    if host.endswith(".") or "%" in host or host == "localhost" or host.endswith(_LOCAL_SUFFIXES):
        _fail(f"a target URL names no local or ambiguous host: {url!r}")
    if host in _X_HOSTS or host.endswith(_X_SUFFIXES):
        _fail(f"a target URL is not on X (Twitter), which Firecrawl bills through Grok: {url!r}")
    if host in _LINKEDIN_HOSTS or host.endswith(_LINKEDIN_SUFFIXES):
        _fail("a target URL is not on LinkedIn, which Firecrawl bills through third-party data "
              f"providers: {url!r}")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        labels = host.split(".")
        if (
            len(labels) < 2
            or _NUMERIC_LABEL.fullmatch(labels[-1])
            or not all(_LABEL.fullmatch(label) for label in labels)
        ):
            _fail(f"a target URL names an unambiguous public host: {url!r}")
    else:
        # is_global alone admits reserved IPv6 forms such as ::127.0.0.1 and 64:ff9b::/96,
        # multicast such as 224.0.0.1 and ff02::1, and the deprecated site-local fec0::/10.
        if (
            not address.is_global
            or address.is_reserved
            or address.is_multicast
            or (isinstance(address, ipaddress.IPv6Address) and address.is_site_local)
        ):
            _fail(f"a target IP address is public, not multicast and not reserved: {url!r}")


def _normal_url(url: str) -> str:
    if url == "URL":
        return url
    parts = urlsplit(url)
    default = 443 if parts.scheme == "https" else 80
    port = f":{parts.port}" if parts.port and parts.port != default else ""
    query = "?" + parts.query if parts.query else ""
    host = f"[{parts.hostname}]" if ":" in (parts.hostname or "") else parts.hostname
    return f"{parts.scheme}://{host}{port}{parts.path or '/'}{query}"
