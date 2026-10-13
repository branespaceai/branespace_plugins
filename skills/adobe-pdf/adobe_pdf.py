"""Adobe PDF Services client for the adobe-pdf Branespace skill (stdlib only, Python 3.9+, POSIX).

Run it only as /usr/bin/python3 -I -B adobe_pdf.py <command> --option=value (see commands.md).
It never retries a request, never follows a redirect and never prints a secret.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import signal
import socket
import ssl
import stat
import sys
import uuid
from collections import namedtuple
from contextlib import suppress
from datetime import datetime, timezone
from functools import partial
from http.client import HTTPException
from operator import itemgetter
from time import monotonic as _monotonic
from time import sleep as _sleep
from time import time as _time
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, ProxyHandler, Request, build_opener

try:
    import fcntl
    import pwd
except ImportError:  # not POSIX: main() refuses with unsupported_platform
    fcntl = pwd = None

VERSION = "0.1.0"
USER_AGENT = "branespace-skill-adobe-pdf/" + VERSION
API_HOSTS = {"us": "pdf-services-ue1.adobe.io", "eu": "pdf-services-ew1.adobe.io"}
LOCATION_HOSTS = {"us": (API_HOSTS["us"], "pdf-services.adobe.io"), "eu": (API_HOSTS["eu"],)}
STORAGE_HOSTS = {
    "us": "dcplatformstorageservice-prod-us-east-1.s3-accelerate.amazonaws.com",
    "eu": "dcplatformstorageservice-prod-eu-west-1.s3.amazonaws.com",
}
OPERATIONS = {"submit-properties": "pdfproperties", "submit-extract": "extractpdf"}
OPERATIONS["submit-compress"] = "compresspdf"
RESULT_FILES = {"pdfproperties": "properties.json", "extractpdf": "extracted.json"}
RESULT_FILES["compresspdf"] = "compressed.pdf"
STATE_FOLDERS = {"darwin": ("Library", "Application Support", "Branespace", "AdobePDF")}
LINUX_STATE_FOLDER = (".local", "share", "branespace", "adobepdf")
EXPECTED = {"extractpdf": ("content", "application/json")}
EXPECTED["compresspdf"] = ("asset", "application/pdf")
MAX_INPUT, MAX_OUTPUT, MAX_JSON, MAX_SMALL = 5 * 1024 * 1024, 10 * 1024 * 1024, 4 << 20, 1 << 16
STDOUT_CAP, POLL_MAX_READS = 131072, 8
PREVIEW_ELEMENTS, PREVIEW_CHARS, PREVIEW_BYTES = 100, 8000, 98304
REFUSED_ENVIRONMENT = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_ENGINES")
REFUSED_ENVIRONMENT += ("DEVELOPER_DIR", "LD_PRELOAD", "DYLD_INSERT_LIBRARIES")
_SUBMIT = ("--credentials=CREDENTIALS", "--region=REGION", "--input=PDF", "--sha256=SHA256")
_SUBMIT += ("--bytes=BYTES",)
_EGRESS = "--send-whole-pdf-to-adobe"
COMMANDS = {
    "check": ("--credentials=CREDENTIALS", "--region=REGION"),
    "inspect": ("--input=PDF",),
    "submit-properties": _SUBMIT + ("--page-level=PAGE_LEVEL", _EGRESS),
    "submit-extract": _SUBMIT + ("--elements=ELEMENTS", _EGRESS),
    "submit-compress": _SUBMIT + ("--level=LEVEL", _EGRESS),
    "status": ("--credentials=CREDENTIALS", "--job=JOB_ID"),
    "fetch": ("--credentials=CREDENTIALS", "--job=JOB_ID"),
    "show": ("--job=JOB_ID", "--from=INDEX"),
    "cleanup": ("--credentials=CREDENTIALS", "--job=JOB_ID", "--assets=COUNT"),
    "jobs": (),
}
REPEAT_OF = "--repeat-of=JOB_ID"
VALUE_PATTERNS = {"REGION": "us|eu", "SHA256": "[0-9a-f]{64}", "BYTES": "[1-9][0-9]{0,6}"}
VALUE_PATTERNS.update(PAGE_LEVEL="true|false", ELEMENTS="text|tables|text,tables")
VALUE_PATTERNS.update(LEVEL="LOW|MEDIUM|HIGH", JOB_ID="[0-9a-f]{16}", COUNT="[1-3]")
VALUE_PATTERNS.update(INDEX="0|[1-9][0-9]{0,6}", CREDENTIALS="(/|~/).*[.]json")
VALUE_PATTERNS["PDF"] = "(/|~/).*[.](?i:pdf)"
TRANSITIONS = {"dispatching": ("not_submitted", "outcome_unknown", "submitted")}
TRANSITIONS.update(submitted=("running", "succeeded", "failed"), running=("succeeded", "failed"))
TERMINAL = ("succeeded", "failed", "not_submitted", "outcome_unknown")
STATES = TERMINAL + ("dispatching", "submitted", "running")
BLOCKING = ("dispatching", "outcome_unknown", "submitted", "running", "succeeded")
CLEANABLE = ("succeeded", "failed", "not_submitted")
QUOTA_CODES = ("INSUFFICIENT_QUOTA", "429002")
DOCUMENTED_REFUSALS = {400: ("BAD_REQUEST",), 401: ("UNAUTHORIZED",), 404: ("NOT_FOUND",)}
DOCUMENTED_REFUSALS[429] = ("TOO_MANY_REQUESTS", "INSUFFICIENT_QUOTA")
RECEIPT_SCHEMA = "adobe_pdf.receipt.v1"
RECEIPT_KEYS = ("schema", "job", "created", "updated", "operation", "options", "region")
RECEIPT_KEYS += ("credential_key", "input_sha256", "input_bytes", "key", "repeat_of", "state")
RECEIPT_KEYS += ("stage", "request_id", "input_asset", "status_path", "retry_at", "adobe_error")
RECEIPT_KEYS += ("output_assets", "results", "cleanup")
_FROZEN = RECEIPT_KEYS[:3] + RECEIPT_KEYS[4:12]
_FIXED_WHEN_DONE = tuple(k for k in RECEIPT_KEYS if k not in ("results", "cleanup", "retry_at"))
_SUMMARY = ("page_count", "pdf_version", "file_size", "is_XFA", "has_acroform", "is_encrypted")
_SUMMARY += ("is_tagged", "is_signed")
_OP = "(pdfproperties|extractpdf|compresspdf)"
_FLAGS = {"stop": False, "in_request": False}
_UNKNOWN = "The outcome is unknown. Never repeat it by yourself; run jobs."
_NOT_ERASURE = "Deletion is not erasure, job cancellation or a billing reversal."
_order = itemgetter("created", "job")
_canonical = partial(json.dumps, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
_line = partial(json.dumps, ensure_ascii=True, sort_keys=True)
# sent is "yes" (a complete response), "no" (provably never sent) or "maybe" (possibly sent).
Reply = namedtuple("Reply", "sent status headers body error", defaults=(0, {}, b"", ""))
_Credential = namedtuple("_Credential", "client_id secret key identity")


class Fail(Exception):
    """A refusal or failure: exit code, short error code, fixed message and extra fields."""

    def __init__(self, code, error, message, **fields):
        super().__init__(error)
        self.code, self.error, self.message, self.fields = code, error, message, fields


class Stopped(Exception):
    """Raised by the signal handler, and only while a request is in flight."""


def _on_signal(signum, frame):
    _FLAGS["stop"] = True
    if _FLAGS["in_request"]:
        raise Stopped()


def _need(condition, code, error, message, **fields):
    if not condition:
        raise Fail(code, error, message, **fields)


def _digest(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def _code(value):
    return value if isinstance(value, str) and re.fullmatch("[A-Za-z0-9_.-]{1,64}", value) else None


def _reject(item):
    raise ValueError("refused JSON value")


def _no_duplicates(items):
    keys = [key for key, _ in items]
    return dict(items) if len(keys) == len(set(keys)) else _reject(items)


_HOOKS = {"object_pairs_hook": _no_duplicates, "parse_constant": _reject}
_HOOKS["parse_int"] = lambda text: int(text) if len(text) <= 40 else _reject(text)
_HOOKS["parse_float"] = lambda text: float(text) if math.isfinite(float(text)) else _reject(text)


def _strict_json(raw, limit):
    try:
        ok = isinstance(raw, bytes) and len(raw) <= limit
        return json.loads(raw.decode("utf-8-sig"), **_HOOKS) if ok else None
    except (ValueError, RecursionError):
        return None


def _parse(argv):
    _need(argv and argv[0] in COMMANDS, 2, "usage", "The first argument must be a command word.")
    command, rest, templates = argv[0], argv[1:], COMMANDS[argv[0]]
    if command in OPERATIONS and len(rest) == len(templates) + 1:
        templates = templates + (REPEAT_OF,)
    _need(len(rest) == len(templates), 2, "usage", "Wrong number of arguments; see commands.md.")
    args = {}
    for position, (template, value) in enumerate(zip(templates, rest), 2):
        name, _, placeholder = template.partition("=")
        ok = value.startswith(name + "=") if placeholder else value == template
        _need(ok, 2, "usage", "Unexpected argument; see commands.md.", argument=position)
        if placeholder:
            text = value[len(name) + 1 :]
            ok = re.fullmatch(VALUE_PATTERNS[placeholder], text, re.DOTALL)
            if placeholder in ("CREDENTIALS", "PDF"):
                ok = ok and all(c.isprintable() for c in text) and len(text.encode()) <= 1024
                ok = ok and all(part not in ("", ".", "..") for part in text.split("/")[1:])
            ok = ok and (placeholder != "BYTES" or int(text) <= MAX_INPUT)
            _need(ok, 2, "invalid_value", "A value breaks its rule.", argument=position)
            args[name[2:].replace("-", "_")] = text
    return command, args


def _invocation_home():
    ok = sys.flags.isolated and sys.dont_write_bytecode
    _need(ok, 2, "invocation", "Run it only as /usr/bin/python3 -I -B adobe_pdf.py.")
    for name in REFUSED_ENVIRONMENT:
        _need(name not in os.environ, 2, "unexpected_environment", "Unset it.", variable=name)
    home = pwd.getpwuid(os.getuid()).pw_dir
    ok = home.startswith("/") and os.environ.get("HOME") == home
    _need(ok, 2, "unexpected_environment", "HOME is not the account home.", variable="HOME")
    return home


def _flush(fd_or_folder):
    fd = os.open(fd_or_folder, os.O_RDONLY) if isinstance(fd_or_folder, str) else fd_or_folder
    try:
        if hasattr(fcntl, "F_FULLFSYNC"):
            fcntl.fcntl(fd, fcntl.F_FULLFSYNC)
        else:
            os.fsync(fd)
    finally:
        if fd is not fd_or_folder:
            os.close(fd)


def _private_dir(path):
    if not os.path.lexists(path):
        os.mkdir(path, 0o700)
    info = os.lstat(path)
    ok = stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not info.st_mode & 0o077
    _need(ok, 3, "state_folder", "The AdobePDF state folder is not a private folder of yours.")
    return path


def _read_file(path, limit):
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with open(path, "rb", opener=lambda name, _: os.open(name, flags)) as stream:
        opened = os.fstat(stream.fileno())
        if not stat.S_ISREG(opened.st_mode):
            raise ValueError("not a regular file")
        return opened, stream.read(limit + 1), os.fstat(stream.fileno()).st_size


def _write_new(path, data):
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    with os.fdopen(os.open(path, flags, 0o600), "wb") as stream:
        stream.write(data)
        stream.flush()
        _flush(stream.fileno())


def _check_transition(old, new):
    allowed = sorted(new) == sorted(RECEIPT_KEYS) and new["state"] in STATES
    if old is None:
        allowed = allowed and new["state"] == "dispatching" and new["stage"] == "token"
    else:
        allowed = allowed and all(old[key] == new[key] for key in _FROZEN)
        if new["state"] != old["state"]:
            allowed = allowed and new["state"] in TRANSITIONS.get(old["state"], ())
        elif old["state"] in TERMINAL:
            allowed = allowed and all(old[key] == new[key] for key in _FIXED_WHEN_DONE)
    if not allowed:
        raise ValueError("illegal receipt transition")


def _cleanup_targets(receipt):
    assets = [receipt["input_asset"]] + [entry["asset"] for entry in receipt["output_assets"]]
    states = [receipt["cleanup"].get(asset, "not_attempted") for asset in assets]
    pending = [a for a, s in zip(assets, states) if a and s in ("not_attempted", "refused")]
    return list(dict.fromkeys(pending)) if receipt["state"] in CLEANABLE else []


def _brief(receipt):
    keys = ("job", "created", "operation", "options", "region", "state", "stage", "input_bytes")
    brief, states = {key: receipt[key] for key in keys}, list(receipt["cleanup"].values())
    brief.update(input=receipt["input_sha256"][:12], cleanup={s: states.count(s) for s in states})
    brief["fetched"] = [entry["file"] for entry in receipt["results"]]
    return dict(brief, cleanup_targets=len(_cleanup_targets(receipt)))


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def build_real_opener():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return build_opener(ProxyHandler({}), _NoRedirect(), HTTPSHandler(context=context))


def _asset_id(value):
    try:
        ok = re.fullmatch("urn:aaid:AS:[A-Z0-9]{2,6}:[0-9a-fA-F-]{36}", value)
        return value if ok and uuid.UUID(value.rsplit(":", 1)[1]) else None
    except (TypeError, ValueError):
        return None


def _storage_url(url, region):
    try:
        parts = urlsplit(url)
        ok = 1 <= len(url) <= 16000 and all(33 <= ord(c) <= 126 for c in url)
        ok = ok and parts.scheme == "https" and parts.hostname == STORAGE_HOSTS[region]
        ok = ok and parts.port in (None, 443) and not (parts.username or parts.password)
        ok = ok and not parts.fragment and bool(parts.query) and bool(parts.path.strip("/"))
        return url if ok and not {".", ".."} & set(unquote(parts.path).split("/")) else None
    except (ValueError, TypeError, AttributeError):
        return None


def _location(value, region, operation):
    try:
        parts = urlsplit(value)
        ok = parts.scheme == "https" and parts.hostname in LOCATION_HOSTS[region]
        ok = ok and parts.port in (None, 443) and not (parts.username or parts.password)
        ok = ok and not parts.query and not parts.fragment
        pattern = "/operation/" + operation + "/[A-Za-z0-9_-]{1,200}/status"
        return parts.path if ok and re.fullmatch(pattern, parts.path) else None
    except (ValueError, TypeError, AttributeError):
        return None


def _check_path(method, path):
    status = "/operation/" + _OP + "/[A-Za-z0-9_-]{1,200}/status"
    ok = method == "POST" and (path == "/assets" or re.fullmatch("/operation/" + _OP, path))
    ok = ok or method == "GET" and re.fullmatch(status, path)
    quoted = path[len("/assets/") :]
    asset = path.startswith("/assets/") and _asset_id(unquote(quoted))
    if not ok and not (method in ("GET", "DELETE") and asset and quote(asset, safe="") == quoted):
        raise ValueError("request outside the allowed Adobe paths")


def _retry_after(headers, fallback):
    try:
        value = float(headers.get("retry-after", fallback))
        ok = math.isfinite(value) and value >= 0
        return min(3600, max(1, int(math.ceil(value)))) if ok else fallback
    except (ValueError, TypeError, OverflowError):
        return fallback


def _adobe_code(reply, nested_only=False):
    value = _strict_json(reply.body, MAX_JSON)
    value = value if isinstance(value, dict) else {}
    nested = value.get("error") if isinstance(value.get("error"), dict) else {}
    return _code(nested.get("code") if nested or nested_only else value.get("error_code"))


def _read_failure(reply):
    if reply.sent == "yes" and 400 <= reply.status < 500:
        error = {"status": reply.status, "code": _adobe_code(reply)}
        name = {400: "bad_request", 401: "unauthorized", 404: "not_found"}.get(reply.status)
        if reply.status == 429:
            name = "quota_or_entitlement" if error["code"] in QUOTA_CODES else "rate_limited"
        return Fail(4, name or "refused", "Adobe refused it definitively.", adobe_error=error)
    error = reply.error or "network"
    if reply.sent == "yes":
        error = "server_error" if reply.status >= 500 else "bad_response"
    return Fail(6, error, "The request failed; it changed nothing at Adobe.")


def _properties(metadata, options):
    document = metadata.get("document") if isinstance(metadata, dict) else None
    if not isinstance(document, dict):
        return None
    summary = {}
    for name, value in [(name, document.get(name)) for name in _SUMMARY]:
        if isinstance(value, bool) or type(value) is int or isinstance(value, str):
            summary[name] = value[:500] if isinstance(value, str) else value
    pages = metadata.get("pages")
    if options.get("pageLevel") and isinstance(pages, list):
        scanned = [p for p in pages if isinstance(p, dict) and p.get("is_scanned") is True]
        summary.update(scanned_pages=len(scanned), pages_reported=len(pages))
    return summary


def _done_assets(operation, body):
    assets, supported = [], True
    for role in [r for r in ("asset", "content", "resource") if body.get(r) is not None]:
        item = body[role] if isinstance(body[role], dict) else {}
        meta = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        asset, kind, size = _asset_id(item.get("assetID")), meta.get("type"), meta.get("size")
        kind = kind if isinstance(kind, str) and re.fullmatch("[!-~]{1,100}", kind) else None
        supported = supported and bool(asset)
        if asset:
            size = size if type(size) is int and size >= 0 else None
            assets.append({"role": role, "asset": asset, "type": kind, "size": size})
    if operation == "pdfproperties":
        return assets, supported and _properties(body.get("metadata"), {}) is not None
    found = [a for a in assets if (a["role"], a["type"]) == EXPECTED[operation]]
    return assets, supported and bool(found) and (found[0]["size"] or 0) <= MAX_OUTPUT


def _preview(items, start, kind):
    shown, used, size, index = [], 0, 0, start
    while index < len(items) and len(shown) < PREVIEW_ELEMENTS and used < PREVIEW_CHARS:
        item, entry = items[index] if isinstance(items[index], dict) else {}, {"index": index}
        if kind == "pages":
            number = item.get("page_number")
            entry["page"] = number + 1 if type(number) is int else None
            scanned = item.get("is_scanned")
            entry["is_scanned"] = scanned if isinstance(scanned, bool) else None
        else:
            page, path, text = item.get("Page"), item.get("Path"), item.get("Text")
            entry["page"] = page + 1 if type(page) is int and 0 <= page < 99999 else None
            entry["path"] = path[:200] if isinstance(path, str) else ""
            entry["text"] = text if isinstance(text, str) else ""
        text = entry.get("text", "")
        if used + len(text) > PREVIEW_CHARS and not shown:
            entry.update(text=text[:PREVIEW_CHARS], truncated=True)
        if shown and (used + len(text) > PREVIEW_CHARS or size + len(_line(entry)) > PREVIEW_BYTES):
            break
        shown.append(entry)
        used, size, index = used + len(entry.get("text", "")), size + len(_line(entry)), index + 1
    return {"entries": shown, "next_from": index if index < len(items) else None}


def _result_view(receipt, path, data):
    result = {"path": path, "bytes": len(data), "sha256": _digest(data)}
    result["input_bytes"] = receipt["input_bytes"]
    value = _strict_json(data, MAX_OUTPUT) if receipt["operation"] != "compresspdf" else None
    if receipt["operation"] == "compresspdf":
        result["size_ratio"] = round(len(data) / receipt["input_bytes"], 3)
    elif receipt["operation"] == "pdfproperties":
        result["properties"] = _properties(value, receipt["options"])
    else:
        extended = value.get("extended_metadata")
        if isinstance(extended, dict) and type(extended.get("page_count")) is int:
            result["page_count"] = extended["page_count"]
        result.update(_preview(value["elements"], 0, "elements"))
        result["element_count"] = len(value["elements"])
    return result


class _Run:  # one command: home, state folder, clock, transport and the current receipt
    def __init__(self, home, opener, now, monotonic, sleep, out, deadline):
        self.home, self.opener, self.now, self.monotonic = home, opener, now, monotonic
        self.sleep, self.out, self.deadline = sleep, out, deadline
        tail = STATE_FOLDERS.get(sys.platform, LINUX_STATE_FOLDER)
        self.root = os.path.join(home, *tail)
        self.jobs_dir, self.results_dir = [os.path.join(self.root, n) for n in ("jobs", "results")]
        self.lock_fd, self.current, self.effect = None, None, False
        self.remaining = lambda: deadline - monotonic()

    def lock(self):
        os.makedirs(os.path.dirname(self.root), mode=0o700, exist_ok=True)
        for path in (self.root, self.jobs_dir, self.results_dir):
            _private_dir(path)
        flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW
        self.lock_fd = os.open(os.path.join(self.root, "state.lock"), flags, 0o600)
        try:
            fcntl.flock(self.lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Fail(3, "busy", "Another adobe_pdf.py process is still running.") from None
        names = [n for n in os.listdir(self.jobs_dir) if re.fullmatch("[.][0-9a-f]{16}[.]tmp", n)]
        stale = [os.path.join(self.jobs_dir, n) for n in names]  # only names this script writes
        for job in [j for j in os.listdir(self.results_dir) if re.fullmatch("[0-9a-f]{16}", j)]:
            folder = os.path.join(self.results_dir, job)
            names = set(os.listdir(folder)) if stat.S_ISDIR(os.lstat(folder).st_mode) else set()
            parts = names & {name + ".part" for name in RESULT_FILES.values()}
            stale += [os.path.join(folder, name) for name in sorted(parts)]
        for path in [p for p in stale if stat.S_ISREG(os.lstat(p).st_mode)]:
            os.unlink(path)
        for old in self.receipts():
            self.settle(old, "not_submitted")

    def settle(self, old, at_token):
        new = dict(old, cleanup=dict(old["cleanup"]))
        for asset in [a for a, s in old["cleanup"].items() if s == "dispatching"]:
            new["cleanup"][asset] = "outcome_unknown"
        if old["state"] == "dispatching":
            new["state"] = at_token if old["stage"] == "token" else "outcome_unknown"
        return self.save(new, old) if new != old else old

    def save(self, new, old=None):
        _check_transition(old, new)
        new["updated"] = datetime.fromtimestamp(self.now(), timezone.utc).isoformat()
        temporary = os.path.join(self.jobs_dir, "." + new["job"] + ".tmp")
        _write_new(temporary, (json.dumps(new, sort_keys=True, indent=1) + "\n").encode())
        os.replace(temporary, os.path.join(self.jobs_dir, new["job"] + ".json"))
        _flush(self.jobs_dir)
        return new

    def set(self, **changes):
        self.current = self.save(dict(self.current, **changes), self.current)
        return self.current

    def receipt(self, job):
        try:
            data = _read_file(os.path.join(self.jobs_dir, job + ".json"), MAX_SMALL)[1]
            value = _strict_json(data, MAX_SMALL)
            ok = isinstance(value, dict) and sorted(value) == sorted(RECEIPT_KEYS)
            if not ok or (value["schema"], value["job"]) != (RECEIPT_SCHEMA, job):
                raise ValueError("receipt shape")
        except FileNotFoundError:
            raise Fail(3, "unknown_job", "No receipt with this job ID exists here.") from None
        except (OSError, ValueError):
            raise Fail(3, "receipt_unreadable", "A receipt cannot be read.", job=job) from None
        return value

    def receipts(self):
        names = sorted(os.listdir(self.jobs_dir))
        return [self.receipt(n[:16]) for n in names if re.fullmatch("[0-9a-f]{16}[.]json", n)]

    def bound(self, args, credential):
        self.lock()
        self.current = self.receipt(args["job"])
        ok = credential is None or self.current["credential_key"] == credential.key
        _need(ok, 3, "wrong_credential", "This job belongs to another credential file.")
        return self.current

    def read_checked(self, text, kind, low, limit):
        path = self.home.rstrip("/") + text[1:] if text.startswith("~/") else text
        try:
            info = os.lstat(path)
        except OSError as error:
            missing = isinstance(error, FileNotFoundError)
            raise Fail(3, kind + ("_missing" if missing else "_unreadable"), "No file.") from None
        regular = stat.S_ISREG(info.st_mode)
        _need(regular, 3, kind + "_not_regular", "The path is not a regular file (or is a link).")
        _need(low <= info.st_size <= limit, 3, kind + "_size", "The file is empty or too large.")
        try:
            opened, data, after = _read_file(path, limit)
        except (OSError, ValueError):
            raise Fail(3, kind + "_unreadable", "The file cannot be opened.") from None
        ok = (opened.st_dev, opened.st_ino) == (info.st_dev, info.st_ino)
        ok = ok and len(data) == opened.st_size == after == info.st_size
        _need(ok, 3, kind + "_changed", "The file changed while it was being read.")
        return path, info, data

    def credential(self, text):
        path, info, data = self.read_checked(text, "credential", 0, MAX_SMALL)
        inside = "agent-session-workspaces" in (path + "/" + os.path.realpath(path)).split("/")
        message = "Its secret reached the model provider; rotate it in the Adobe Developer Console."
        _need(not inside, 3, "credential_in_conversation", message)
        mode, parent = stat.S_IMODE(info.st_mode), os.stat(os.path.dirname(path))
        ok = info.st_uid == os.getuid() and not mode & 0o077 and not mode & 0o7100
        _need(ok, 3, "credential_file_mode", "The file must be yours, mode 0600 or 0400.")
        ok = parent.st_uid == os.getuid() and not parent.st_mode & 0o022
        _need(ok, 3, "credential_folder", "The credential file's folder must be yours alone.")
        value, shape = _strict_json(data, MAX_SMALL), "This is not a PDF Services credential file."
        ok = isinstance(value, dict) and isinstance(value.get("client_credentials"), dict)
        _need(ok, 3, "credential_shape", shape)
        inner, jwt = value["client_credentials"], ("private_key", "private_key_file")
        ok = not any(key in value or key in inner for key in jwt + ("jwt_credentials",))
        _need(ok, 3, "credential_jwt", "JWT or private-key credentials are not accepted.")
        client_id, secret = inner.get("client_id"), inner.get("client_secret")
        ok = isinstance(client_id, str) and re.fullmatch("[A-Za-z0-9._-]{6,256}", client_id)
        ok = ok and isinstance(secret, str) and 8 <= len(secret) <= 4096
        _need(ok and all(33 <= ord(c) <= 126 for c in secret), 3, "credential_shape", shape)
        key = _digest("adobe-pdf-services\0" + client_id)
        return _Credential(client_id, secret, key, (info.st_dev, info.st_ino))

    def source(self, text, credential=None):
        path, info, data = self.read_checked(text, "input", 1, MAX_INPUT)
        same = credential is not None and (info.st_dev, info.st_ino) == credential.identity
        _need(not same, 3, "input_is_credential", "The input is the credential file.")
        header = re.match(rb"%PDF-([12][.][0-9])", data)
        _need(header, 3, "input_not_pdf", "The file does not start with a PDF header.")
        source = {"realpath": os.path.realpath(path), "bytes": len(data), "sha256": _digest(data)}
        return dict(source, pdf_header=header.group(1).decode(), data=data)

    def http(self, method, url, headers, body=None, limit=MAX_JSON):
        """Send one request once and say whether it was surely, never or maybe sent."""
        headers = dict(headers, **{"User-Agent": USER_AGENT})
        if not all(re.fullmatch("[ -~]+", value) for value in headers.values()):
            raise ValueError("header value is not printable ASCII")
        timeout = min(30.0, self.remaining() - 5)
        if timeout < 1:
            return Reply("no", error="time_budget")
        request = Request(url, data=body, headers=headers, method=method)
        self.opener = self.opener or build_real_opener()
        try:
            _FLAGS["in_request"] = True
            try:
                try:
                    response = self.opener.open(request, timeout=timeout)
                except HTTPError as error:
                    response = error
                with response:
                    status, raw = response.status, response.read(limit + 1)
                    head = {str(k).lower(): str(v) for k, v in response.headers.items()}
            finally:
                _FLAGS["in_request"] = False
        except Stopped:
            return Reply("maybe", error="stopped")
        except URLError as error:
            if isinstance(error.reason, ssl.SSLCertVerificationError):
                return Reply("no", error="tls_verification_failed")
            if isinstance(error.reason, (socket.gaierror, ConnectionRefusedError)):
                return Reply("no", error="not_sent")
            return Reply("maybe", error="network")
        except (OSError, HTTPException, ValueError):
            return Reply("maybe", error="network")
        if len(raw) > limit:
            return Reply("maybe", status, head, b"", "response_too_large")
        return Reply("yes", status, head, raw)

    def api(self, method, path, token, credential, region, payload=None, request_id=None):
        _check_path(method, path)
        headers = {"Authorization": "Bearer " + token, "x-api-key": credential.client_id}
        headers["Accept"], body = "application/json", None
        if payload is not None:
            body = json.dumps(payload, separators=(",", ":"), allow_nan=False).encode()
            headers["Content-Type"] = "application/json"
        if request_id:
            headers["x-request-id"] = request_id
        limit = MAX_SMALL if path.startswith("/assets") else MAX_JSON
        return self.http(method, "https://" + API_HOSTS[region] + path, headers, body, limit)

    def token(self, credential, region):
        fields = (("client_id", credential.client_id), ("client_secret", credential.secret))
        headers = {"Content-Type": "application/x-www-form-urlencoded"}
        headers["Accept"], url = "application/json", "https://" + API_HOSTS[region] + "/token"
        reply = self.http("POST", url, headers, urlencode(fields).encode(), MAX_SMALL)
        if reply.sent != "yes" or reply.status != 200:
            raise _read_failure(reply)
        value = _strict_json(reply.body, MAX_SMALL)
        value = value if isinstance(value, dict) else {}
        token, kind, lifetime = [value.get(k) for k in ("access_token", "token_type", "expires_in")]
        ok = isinstance(token, str) and 1 <= len(token) <= 20000 and isinstance(kind, str)
        ok = ok and all(33 <= ord(c) <= 126 for c in token) and kind.casefold() == "bearer"
        number = isinstance(lifetime, (int, float, str)) and not isinstance(lifetime, bool)
        ok = ok and number and re.fullmatch("[0-9]{1,9}([.][0-9]{1,6})?", str(lifetime))
        _need(ok and float(lifetime) > 0, 6, "bad_response", "Adobe sent an invalid token reply.")
        return token, int(float(lifetime)), kind

    def poll(self, receipt, token, credential):
        reply = self.api("GET", receipt["status_path"], token, credential, receipt["region"])
        value = _strict_json(reply.body, MAX_JSON) if reply.sent == "yes" else None
        ok = reply.status in (200, 202) and isinstance(value, dict)
        ok = ok and value.get("status") in ("in progress", "done", "failed")
        return reply, value if ok else None

    def check(self, command, args):
        credential = self.credential(args["credentials"])
        _, seconds, kind = self.token(credential, args["region"])
        result = {"region": args["region"], "credential_key": credential.key[:12]}
        return dict(result, token_type=kind, expires_in_seconds=seconds)

    def inspect(self, command, args):
        source = self.source(args["input"])
        self.lock()
        result = {key: source[key] for key in ("realpath", "bytes", "sha256", "pdf_header")}
        previous = [r for r in self.receipts() if r["input_sha256"] == source["sha256"]]
        result["previous_jobs"] = [_brief(r) for r in sorted(previous, key=_order)]
        return dict(result, limits={"max_input_bytes": MAX_INPUT, "regions": ["us", "eu"]})

    def submit(self, command, args):
        operation, region = OPERATIONS[command], args["region"]
        options = {"compressionLevel": args.get("level")}
        if command == "submit-properties":
            options = {"pageLevel": args["page_level"] == "true"}
        elif command == "submit-extract":
            options = {"elementsToExtract": sorted(args["elements"].split(","))}
        credential = self.credential(args["credentials"])
        source = self.source(args["input"], credential)
        ok = source["sha256"] == args["sha256"] and source["bytes"] == int(args["bytes"])
        _need(ok, 3, "input_changed", "The PDF differs from what inspect reported.")
        self.lock()
        key = _digest(_canonical([source["sha256"], operation, options, region, credential.key]))
        receipts = self.receipts()
        blocking = [r for r in receipts if r["key"] == key and r["state"] in BLOCKING]
        blocking.sort(key=_order)
        repeat = args.get("repeat_of")
        ok = repeat is None or (blocking and blocking[-1]["job"] == repeat)
        _need(ok, 3, "repeat_mismatch", "--repeat-of must name the newest job for this request.")
        message = "A job for this file, operation, options, region and credential may exist."
        jobs = [_brief(r) for r in blocking]
        _need(repeat is not None or not blocking, 3, "duplicate_job", message, jobs=jobs)
        job = os.urandom(8).hex()
        while any(r["job"] == job for r in receipts):
            job = os.urandom(8).hex()
        receipt = dict.fromkeys(RECEIPT_KEYS)
        created = datetime.fromtimestamp(self.now(), timezone.utc).isoformat()
        receipt.update(schema=RECEIPT_SCHEMA, job=job, created=created, operation=operation)
        receipt.update(options=options, region=region, credential_key=credential.key, key=key)
        receipt.update(input_sha256=source["sha256"], input_bytes=source["bytes"], repeat_of=repeat)
        receipt.update(state="dispatching", stage="token", retry_at=0, output_assets=[], results=[])
        try:
            self.current = self.save(dict(receipt, cleanup={}))
        except OSError:
            raise Fail(3, "receipt_not_writable", "No receipt was written; nothing sent.") from None
        self.effect = True
        print(_line({"event": "claimed", "job": job}), file=self.out, flush=True)
        result = self.dispatch(credential, source["data"])
        self.effect = False
        return result

    def advance(self, stage, boundary, minimum, **fields):
        if stage:
            self.set(stage=stage, **fields)
        if _FLAGS["stop"] or self.remaining() < minimum:
            self.set(state="not_submitted", stage=boundary)
            error = "stopped" if _FLAGS["stop"] else "time_budget"
            raise Fail(6, error, "Stopped before the next request; it was never sent.")

    def effect_failure(self, reply, stage, boundary, documented=None):
        if reply.sent == "no":
            self.set(state="not_submitted", stage=boundary)
            raise Fail(6, reply.error or "not_sent", "The request was never sent.")
        refused = reply.sent == "yes" and 400 <= reply.status < 500
        if refused if documented is None else documented:
            failure = _read_failure(reply)
            error = failure.fields["adobe_error"]
            self.set(state="not_submitted", stage=boundary, adobe_error=error)
            raise failure
        self.set(state="outcome_unknown", stage=stage)
        raise Fail(5, "outcome_unknown", _UNKNOWN)

    def dispatch(self, credential, data):
        """Per stage: (a) durable stage receipt, (b) stop/budget check, (c) one request, (d)."""
        region, operation = self.current["region"], self.current["operation"]
        self.advance(None, "token", 10)
        try:
            token = self.token(credential, region)[0]
        except Fail:
            self.set(state="not_submitted", stage="token")
            raise
        self.advance("allocate", "allocate", 30)
        payload = {"mediaType": "application/pdf"}
        reply = self.api("POST", "/assets", token, credential, region, payload)
        body = _strict_json(reply.body, MAX_SMALL) if reply.sent == "yes" else None
        body = body if reply.status in (200, 201) and isinstance(body, dict) else {}
        asset, upload = _asset_id(body.get("assetID")), _storage_url(body.get("uploadUri"), region)
        if not (asset and upload):
            self.effect_failure(reply, "allocate", "allocate")
        self.advance("upload", "allocated_without_upload", 30, input_asset=asset)
        reply = self.http("PUT", upload, {"Content-Type": "application/pdf"}, data, MAX_SMALL)
        if not (reply.sent == "yes" and reply.status in (200, 201, 204)):
            self.effect_failure(reply, "upload", "allocated_without_upload")
        request_id = str(uuid.uuid4())
        self.advance("submit", "uploaded_without_job", 20, request_id=request_id)
        payload, path = dict(self.current["options"], assetID=asset), "/operation/" + operation
        reply = self.api("POST", path, token, credential, region, payload, request_id)
        location = None
        if reply.sent == "yes" and reply.status == 201:
            location = _location(reply.headers.get("location", ""), region, operation)
        if not location:
            codes = DOCUMENTED_REFUSALS.get(reply.status, ()) if reply.sent == "yes" else ()
            documented = _adobe_code(reply, True) in codes
            self.effect_failure(reply, "submit", "uploaded_without_job", documented)
        try:
            self.set(state="submitted", stage="awaiting_status", status_path=location)
        except Exception:
            raise Fail(5, "receipt_not_finalized", "Adobe created the job; " + _UNKNOWN) from None
        result = {"operation": operation, "options": self.current["options"], "region": region}
        return dict(result, next="status")

    def status(self, command, args):
        credential = self.credential(args["credentials"])
        receipt, reads = self.bound(args, credential), 0
        ok = receipt["state"] in ("submitted", "running", "succeeded", "failed")
        _need(ok, 3, "no_job_location", "This job has no trustworthy status location.")
        if receipt["state"] in ("succeeded", "failed"):
            following = "fetch" if receipt["state"] == "succeeded" else "cleanup"
            return {"reads": 0, "adobe_error": receipt["adobe_error"], "next": following}
        wait = receipt["retry_at"] - self.now()
        too_long = wait > 0 and wait + 15 > self.remaining()
        _need(not too_long, 3, "wait", "Adobe asked for a longer wait.", seconds=math.ceil(wait))
        if wait > 0:
            self.sleep(wait)
        token = self.token(credential, receipt["region"])[0]
        while not _FLAGS["stop"]:
            (reply, body), reads = self.poll(receipt, token, credential), reads + 1
            if body is None:
                self.set(retry_at=int(self.now()) + _retry_after(reply.headers, 5))
                raise _read_failure(reply)
            if body["status"] == "in progress":
                delay = max(3, _retry_after(reply.headers, 3))
                last = reads >= POLL_MAX_READS or self.remaining() < delay + 10
                retry_at = int(self.now()) + delay if last else 0
                self.set(state="running", stage="observed_in_progress", retry_at=retry_at)
                if last:
                    return {"reads": reads, "retry_after_seconds": delay, "next": "status"}
                self.sleep(delay)
                continue
            if body["status"] == "failed":
                error = body.get("error") if isinstance(body.get("error"), dict) else {}
                status = error.get("status") if type(error.get("status")) is int else None
                error = {"status": status, "code": _code(error.get("code"))}
                self.set(state="failed", stage="observed_failed", retry_at=0, adobe_error=error)
                return {"reads": reads, "adobe_error": error, "next": "cleanup"}
            assets, supported = _done_assets(receipt["operation"], body)
            self.set(state="succeeded", stage="observed_done", retry_at=0, output_assets=assets)
            result = {"reads": reads, "result_supported": supported, "next": "fetch"}
            if receipt["operation"] == "pdfproperties" and supported:
                result["properties"] = _properties(body["metadata"], receipt["options"])
            return result
        raise Fail(6, "stopped", "Stopped between status reads; nothing changed at Adobe.")

    def saved(self, receipt):
        name = RESULT_FILES[receipt["operation"]]
        path = os.path.join(self.results_dir, receipt["job"], name)
        if not os.path.lexists(path):
            return path, None
        recorded = [entry["sha256"] for entry in receipt["results"] if entry["file"] == name]
        data = None
        with suppress(OSError, ValueError):
            data = _read_file(path, MAX_OUTPUT)[1]
        ok = data is not None and recorded == [_digest(data)]
        _need(ok, 3, "result_conflict", "The result file is not the one this script saved.")
        return path, data

    def download(self, receipt, target, token, credential):
        region, operation, kind = receipt["region"], receipt["operation"], target[0]["type"]
        path = "/assets/" + quote(target[0]["asset"], safe="")
        reply = self.api("GET", path, token, credential, region)
        if reply.sent != "yes" or reply.status != 200:
            raise _read_failure(reply)
        info = _strict_json(reply.body, MAX_SMALL)
        info = info if isinstance(info, dict) else {}
        url, size = _storage_url(info.get("downloadUri"), region), info.get("size")
        ok = bool(url) and info.get("type") == kind and type(size) is int
        ok = ok and 0 <= size <= MAX_OUTPUT and target[0]["size"] in (None, size)
        _need(ok, 6, "asset_mismatch", "Adobe's asset reply does not match the recorded result.")
        reply = self.http("GET", url, {"Accept": "*/*"}, None, MAX_OUTPUT)
        if reply.sent != "yes" or reply.status != 200:
            raise _read_failure(reply)
        value = _strict_json(reply.body, MAX_OUTPUT) if operation == "extractpdf" else None
        valid = isinstance(value, dict) and isinstance(value.get("elements"), list)
        if operation == "compresspdf":
            valid = reply.body.startswith(b"%PDF-")
        ok = len(reply.body) == size and valid
        _need(ok, 6, "bad_result", "The download is not the expected result; it was discarded.")
        return reply.body

    def fetch(self, command, args):
        credential = self.credential(args["credentials"])
        receipt = self.bound(args, credential)
        _need(receipt["state"] == "succeeded", 3, "wrong_state", "Only a succeeded job is fetched.")
        ok = all(state == "not_attempted" for state in receipt["cleanup"].values())
        _need(ok, 3, "already_cleaned", "Cleanup was attempted for this job; it is not fetched.")
        path, data = self.saved(receipt)
        if data is not None:
            return _result_view(receipt, path, data)
        expected = EXPECTED.get(receipt["operation"])
        target = [a for a in receipt["output_assets"] if (a["role"], a["type"]) == expected]
        message = "Adobe reported no supported result for this job."
        _need(target or not expected, 3, "result_unsupported", message)
        folder = _private_dir(os.path.dirname(path))
        token = self.token(credential, receipt["region"])[0]
        if expected:
            data = self.download(receipt, target, token, credential)
        else:
            reply, body = self.poll(receipt, token, credential)
            if body is None:
                raise _read_failure(reply)
            ok = body["status"] == "done" and _properties(body.get("metadata"), {}) is not None
            _need(ok, 6, "bad_response", "Adobe's status reply has no properties.")
            data = (_canonical(body["metadata"]) + "\n").encode()
        name, part = os.path.basename(path), path + ".part"
        _write_new(part, data)  # recorded before it is linked, so a kill leaves no unrecorded file
        entry = {"file": name, "bytes": len(data), "sha256": _digest(data)}
        self.set(results=[e for e in receipt["results"] if e["file"] != name] + [entry])
        os.link(part, path)  # never overwrites: link fails if the name exists
        os.unlink(part)
        _flush(folder)
        return _result_view(self.current, path, data)

    def show(self, command, args):
        receipt = self.bound(args, None)
        ok = receipt["operation"] != "compresspdf"
        _need(ok, 3, "wrong_state", "show pages only extraction and properties results.")
        path, data = self.saved(receipt)
        _need(data is not None, 3, "not_fetched", "Run fetch first.")
        value = _strict_json(data, MAX_OUTPUT)
        kind = "elements" if receipt["operation"] == "extractpdf" else "pages"
        items = value.get(kind) if isinstance(value, dict) else None
        items, start = items if isinstance(items, list) else [], int(args["from"])
        result = {"path": path, "from": start, "count": len(items)}
        return dict(result, **_preview(items, start, kind))

    def cleanup(self, command, args):
        credential = self.credential(args["credentials"])
        receipt = self.bound(args, credential)
        message = "Cleanup needs a succeeded, failed or not_submitted job."
        _need(receipt["state"] in CLEANABLE, 3, "wrong_state", message)
        targets = _cleanup_targets(receipt)
        ok = len(targets) == int(args["assets"])
        _need(ok, 3, "targets_changed", "The number of assets differs.", targets=len(targets))
        token, outcomes, failure = self.token(credential, receipt["region"])[0], [], None
        self.effect = True
        for asset in targets:
            if _FLAGS["stop"] or self.remaining() < 20:
                error = "stopped" if _FLAGS["stop"] else "time_budget"
                failure = Fail(6, error, "Stopped before the next deletion; it was never sent.")
                break
            self.set(cleanup=dict(self.current["cleanup"], **{asset: "dispatching"}))
            path = "/assets/" + quote(asset, safe="")
            reply = self.api("DELETE", path, token, credential, receipt["region"])
            complete = reply.status if reply.sent == "yes" else 0
            state = {200: "deleted", 204: "deleted", 404: "absent"}.get(complete, "outcome_unknown")
            if state == "outcome_unknown" and 400 <= complete < 500:
                state, failure = "refused", _read_failure(reply)
            elif reply.sent == "no":
                state, failure = "not_attempted", Fail(6, reply.error or "not_sent", "Never sent.")
            elif state == "outcome_unknown":
                failure = Fail(5, "outcome_unknown", "The deletion's outcome is unknown.")
            self.set(cleanup=dict(self.current["cleanup"], **{asset: state}))
            outcomes.append({"asset": asset, "result": state})
            if failure:
                break
        self.effect = False
        done = len([o for o in outcomes if o["result"] in ("deleted", "absent")])
        fields = {"assets": outcomes, "done": f"{done} of {len(targets)}", "note": _NOT_ERASURE}
        if failure:
            failure.fields.update(fields)
            raise failure
        return fields

    def jobs(self, command, args):
        self.lock()
        receipts = sorted(self.receipts(), key=_order, reverse=True)
        return {"jobs": [_brief(r) for r in receipts[:20]], "total": len(receipts)}


HANDLERS = dict.fromkeys(OPERATIONS, _Run.submit)  # every other command word is a _Run method
HANDLERS.update((name, getattr(_Run, name)) for name in COMMANDS if name not in OPERATIONS)


def main(argv, *, opener=None, home=None, now=_time, monotonic=_monotonic, sleep=_sleep, out=None):
    """Run one command. home=None means the password-database home and the invocation checks."""
    started, out, command, run = monotonic(), out if out is not None else sys.stdout, None, None
    digest = "unreadable"
    with suppress(OSError), open(__file__, "rb") as stream:
        digest = _digest(stream.read())
    print(_line({"event": "script", "version": VERSION, "sha256": digest}), file=out, flush=True)
    try:
        command = argv[0] if argv and argv[0] in COMMANDS else None
        ok = os.name == "posix" and fcntl is not None
        _need(ok, 2, "unsupported_platform", "This script runs only on macOS or Linux.")
        home = _invocation_home() if home is None else home
        command, args = _parse(list(argv))
        deadline = started + (75 if command == "status" else 90)
        run = _Run(home, opener, now, monotonic, sleep, out, deadline)
        code, result = 0, HANDLERS[command](run, command, args)
    except Fail as failure:
        code, result = failure.code, dict(failure.fields, error=failure.error)
        result["message"] = failure.message
    except Exception:
        sys.stderr.write("adobe_pdf.py: internal error\n")
        code, result = 1, {"error": "internal_error", "message": "Internal error; nothing started."}
        if run is not None and run.effect and run.current is not None:
            code, result = 5, {"error": "outcome_unknown", "message": _UNKNOWN}
            with suppress(Exception):  # the receipt then stays dispatching for recovery
                run.current = run.settle(run.current, "outcome_unknown")
    finally:
        if run is not None and run.lock_fd is not None:
            os.close(run.lock_fd)
    if run is not None and run.current is not None:
        current = {k: run.current[k] for k in ("job", "state", "stage")}
        result = {**current, "cleanup_targets": len(_cleanup_targets(run.current)), **result}
    result = dict(result, command=command, ok=code == 0, exit=code)
    if len(_line(result)) > STDOUT_CAP - 1024:  # the script and claimed lines are far below 1 KiB
        keep = ("command", "ok", "exit", "error", "job", "state", "stage")
        result = dict({k: result[k] for k in keep if k in result}, output_capped=True)
    print(_line(result), file=out, flush=True)
    return code


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)
    sys.exit(main(sys.argv[1:]))
