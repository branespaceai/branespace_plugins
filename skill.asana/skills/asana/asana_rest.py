"""Read-only Asana REST client of the Branespace asana skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B asana_rest.py COMMAND --name=value ... on Python 3.9 or
later (commands.md). It reads the user's private credential and policy files and contacts only
https://app.asana.com: fixed GET requests on /api/1.0, the token check, and for an OAuth
credential the token exchange. It changes nothing in Asana, prints JSON lines and never
retries. sign-in, which saves the OAuth credential, runs only in the user's own terminal.
"""

import collections
import contextlib
import json
import os
import re
import stat
import sys
import time

try:
    import pwd
except ImportError:  # not POSIX: the self-check refuses with unsupported_platform
    pwd = None

VERSION, SCHEMA = "0.1.0", "branespace.skill.asana.result.v1"
USER_AGENT, API_ROOT = "branespace-skill-asana/" + VERSION, "https://app.asana.com/api/1.0"
TOKEN_INFO_URL = "https://app.asana.com/-/token_info"
OAUTH_TOKEN_URL = "https://app.asana.com/-/oauth_token"
READ_SCOPES = ("attachments:read", "custom_fields:read", "projects:read", "stories:read")
READ_SCOPES += ("tasks:read", "users:read", "workspaces:read")
FORM_TYPE, JSON_TYPE = "application/x-www-form-urlencoded", "application/json"
CONFIG_FOLDER, TOKEN_FILE = (".config", "branespace-asana"), "token.json"
POLICY_FILE, MODEL_FILE = "policy.json", "asana_model.py"
MODULE_FILES = ("asana_fetch.py", "asana_signin.py")
MAX_TOKEN_FILE, MAX_POLICY_FILE, MAX_SECRET, MAX_CLIENT_ID = 32768, 8192, 16384, 256
MAX_RESPONSE_BYTES, READ_CHUNK, MAX_ARGUMENT, MAX_SCOPE_TEXT = 4 * 1024 * 1024, 65536, 8192, 4096
SOCKET_TIMEOUT, COMMAND_DEADLINE, MIN_SECONDS_FOR_REQUEST = 25, 80, 20
MAX_API_REQUESTS, MAX_REQUESTS, STDOUT_BUDGET, BUDGET_MARGIN = 5, 7, 65536, 16
MAX_PAGE, MAX_POLICY_IDS, MAX_EXCESS_SCOPES, MAX_ATTACHMENT = 10, 50, 20, 5 * 1024 * 1024
NEXT_LIFETIME, NEXT_SKEW, MAX_NEXT_ARGUMENT = 900, 60, 7700
MIN_TOKEN_SECONDS, MAX_TOKEN_SECONDS, MAX_EXPIRY = 60, 86400, 253402300800
# OpenSSL and the dynamic loader read these despite -I; a run refuses when any is set.
REFUSED_NAMES = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
REFUSED_NAMES += ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR")
REFUSED_PREFIXES, PLACEHOLDERS = ("LD_", "DYLD_"), ("REPLACE_", "YOUR_")

# Each error code has one exit code and one fixed message.
ERRORS = {
    "bad_prefix": (2, "Run the script only as /usr/bin/python3 -I -S -B SCRIPT, Python 3.9+."),
    "unexpected_environment": (2, "A refused variable is set, or HOME is not the account home."),
    "unsupported_platform": (2, "This script runs only on a POSIX system, such as macOS or Linux."),
    "bad_arguments": (2, "Not a documented command form; give each option once as --name=value."),
    "next_invalid": (2, "The --next value does not fit this command, policy or credential."),
    "next_expired": (2, "The --next value has expired; start the listing again from page 1."),
    "source_changed": (2, "The task or the attachment changed during the download; nothing kept."),
    "terminal_required": (2, "This command runs only in the user's own terminal."),
    "input_invalid": (2, "A typed value was empty or not printable ASCII; nothing was saved."),
    "credential_missing": (3, "No credential file or folder; the user saves it (setup.md)."),
    "credential_unsafe": (3, "The credential folder or file is a link, not private or not a file."),
    "credential_invalid": (3, "The credential file does not hold exactly one accepted credential."),
    "credential_exists": (3, "A credential file already exists; nothing was changed."),
    "policy_missing": (3, "No policy file; the user writes it in their own terminal (setup.md)."),
    "policy_unsafe": (3, "The policy file is a link, not private or not a file."),
    "policy_invalid": (3, "The policy file does not hold exactly the two valid allowlists."),
    "unauthorized": (4, "Asana refused the credential as invalid, expired or revoked."),
    "forbidden": (4, "Asana denied access to this object."),
    "premium_required": (4, "Asana says this needs a paid plan."),
    "legal_blocked": (4, "Asana refused the request for legal reasons."),
    "scope_excess": (4, "The OAuth token holds scopes beyond the read scopes; nothing was read."),
    "refresh_rotated": (4, "Asana returned a new refresh token, which 0.1.0 cannot keep."),
    "sign_in_refused": (4, "Asana refused the code or the app credentials; nothing was saved."),
    "outside_allowlist": (5, "The object is outside the policy's allowlists; nothing is shown."),
    "not_found": (6, "Asana returned no object with this id."),
    "rate_limited": (7, "Asana's rate limit was reached; no retry was made."),
    "network_error": (8, "The network request failed; no retry was made."),
    "tls_failed": (8, "The certificate check of the connection failed; no retry was made."),
    "deadline_exceeded": (8, "The command ran out of time; no retry was made."),
    "asana_unavailable": (8, "Asana sent a redirect, error or other status; no retry was made."),
    "attachment_not_native": (9, "Only a file stored by Asana itself can be read here."),
    "attachment_not_text": (9, "Only a .txt, .md, .csv, .json or .log attachment can be read."),
    "attachment_too_large": (9, "The attachment is larger than 5 MiB; nothing was kept."),
    "attachment_unavailable": (9, "Asana gave no download address for this attachment."),
    "download_refused": (9, "The download host or address is not allowed; nothing was fetched."),
    "download_failed": (9, "The download failed; no retry was made."),
    "bad_response": (1, "Asana returned a response this script does not accept; nothing kept."),
    "request_refused": (1, "The script, or Asana with status 400, refused the request."),
    "output_too_large": (1, "The result does not fit the output limit."),
    "internal_error": (1, "Unexpected internal error."),
}

# Command word: its documented option sequences, in order. Every listing may also end with
# --pages=N. sign-in is the user's, in their own terminal only. The tests import this table.
FORMS = {"check": ((),), "whoami": ((),), "workspaces": ((), ("next",))}
FORMS.update(projects=(("workspace",), ("next",)), project=(("project",),))
FORMS.update(sections=(("project",), ("next",)))
FORMS.update(tasks=(("project",), ("project", "filter"), ("next",)), task=(("task",),))
FORMS.update(subtasks=(("task",), ("next",)))
FORMS["stories"] = (("task",), ("task", "order"), ("task", "kind"), ("task", "kind", "order"))
FORMS["stories"] += (("next",),)
FORMS.update({"attachments": (("task",), ("next",)), "attachment-text": (("task", "attachment"),)})
FORMS["sign-in"] = ((),)
PAGING = ("workspaces", "projects", "sections", "tasks", "subtasks", "stories", "attachments")
USER_ONLY, FIXED = ("sign-in",), {"filter": "incomplete", "kind": "comments", "order": "newest"}
TARGETS = {"projects": "workspace", "project": "project", "sections": "project"}
TARGETS.update(tasks="project", task="task", subtasks="task", stories="task", attachments="task")

_OPTION, _SPLIT = re.compile(r"--([a-z]{1,16})=(.*)", re.DOTALL), re.compile(r"--([a-z]{1,16})")
_NEXT = re.compile(
    r"(workspaces|projects|sections|tasks|subtasks|stories|attachments)-([2-9]|10)"
    r"\.([A-Za-z0-9_-]{1,7600})\.([A-Za-z0-9_-]{22})"
)
_PAGES, _DIGITS = re.compile("[2-4]"), re.compile("[0-9]{1,16}")
_VARIABLE, _SCOPE = re.compile("[A-Za-z0-9_]{1,64}"), re.compile("[a-z_.]{1,40}(?::[a-z]{1,10})?")


class Failure(Exception):
    """A refusal or error with a fixed code; never carries a secret, URL, path or server text."""

    def __init__(self, code, data=None, **extra):
        super().__init__(code)
        self.code, self.data, self.extra = code, data, extra


def _dump(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def _size(value):
    return len(_dump(value))


def _envelope(command, calls, status, code, **fields):
    return dict(schema=SCHEMA, command=command, status=status, exit=code, calls=calls, **fields)


def _error_envelope(command, calls, failure):
    (exit_code, message), data = (
        ERRORS[failure.code],
        {"data": failure.data} if failure.data else {},
    )
    error = dict(code=failure.code, message=message, **failure.extra)
    fields = dict(untrusted=False, error=error, truncated=False, **data)
    return exit_code, _envelope(command, calls, "error", exit_code, **fields)


# Strict parser: one command word, then each option once, in its documented order.
def _misplaced(shape, forms):
    """Name the first option that departs from the closest documented form."""
    best = (-1, None)
    for form in forms:
        index = 0
        while index < len(shape) and index < len(form) and shape[index] == form[index]:
            index += 1
        if index > best[0] and (index < len(shape) or index < len(form)):
            best = (index, shape[index] if index < len(shape) else form[index])
    return best[1]


def _check_value(command, name, value):
    if name == "next":
        match = _NEXT.fullmatch(value)
        ok = match is not None and match.group(1) == command
    elif name == "pages":
        ok = _PAGES.fullmatch(value) is not None
    else:
        ok = value == FIXED[name] if name in FIXED else MODEL.is_gid(value)
    if not ok:
        raise Failure("bad_arguments", option=name)


def parse(argv):
    """Return (command, options) or raise Failure before any file or network access."""
    if not argv or argv[0] not in FORMS:
        raise Failure("bad_arguments")
    command, names, options = argv[0], [], {}
    for argument in argv[1:]:
        match = _OPTION.fullmatch(argument)
        split = None if match else _SPLIT.fullmatch(argument)
        name = match.group(1) if match else split.group(1) if split else None
        oversized = len(argument.encode("utf-8", "surrogateescape")) > MAX_ARGUMENT
        if match is None or name in options or oversized:
            raise Failure("bad_arguments", **({"option": name} if name else {}))
        names.append(name)
        options[name] = match.group(2)
    paged = command in PAGING and names[-1:] == ["pages"]
    shape = tuple(names[:-1] if paged else names)
    if shape not in FORMS[command]:
        raise Failure("bad_arguments", option=_misplaced(shape, FORMS[command]))
    for name, value in options.items():
        _check_value(command, name, value)
    return command, options


# The self-check of a real run, before any OpenSSL, file or network use.
def prefix_ok(flags, dont_write_bytecode, version_info):
    """The interpreter must run isolated, without site and without bytecode, 3.9 or later."""
    isolated = getattr(flags, "isolated", 0) == 1 and getattr(flags, "no_site", 0) == 1
    return bool(isolated and dont_write_bytecode is True and tuple(version_info[:2]) >= (3, 9))


def refused_variable(names):
    """The first refused environment variable name, or None; no value is ever read."""
    for name in sorted(names):
        if name in REFUSED_NAMES or name.startswith(REFUSED_PREFIXES):
            return name
    return None


def self_check():
    """Return the Failure a real run must stop with, or None."""
    if not prefix_ok(sys.flags, sys.dont_write_bytecode, sys.version_info):
        return Failure("bad_prefix")
    name = refused_variable(os.environ.keys())
    if name is not None:
        shown = name if _VARIABLE.fullmatch(name) else None
        return Failure("unexpected_environment", variable=shown)
    if os.name != "posix" or pwd is None:
        return Failure("unsupported_platform")
    try:
        account = pwd.getpwuid(os.getuid()).pw_dir
    except KeyError:
        account = None
    known = isinstance(account, str) and account.startswith("/")
    if not known or os.environ.get("HOME") != account:
        return Failure("unexpected_environment", variable="HOME")
    return None


def terminal_ok():
    """Both stdin and stdout are terminals: never in a command Core starts directly, but a pty
    wrapper such as script fakes them; the approval checklist's fixed prefix denies that."""
    return os.isatty(0) and os.isatty(1)


class _Context:
    """One command's state; hooks are the tests' injection points: terminal, ask and download."""

    def __init__(self, opener, clock, wall, home, command, budget, hooks):
        self.opener, self.clock, self.wall, self.home = opener, clock, wall, home
        self.command, self.budget, self.calls, self.token = command, budget, [], None
        self.api_requests = 0
        self.terminal = hooks.get("terminal") or terminal_ok
        self.ask, self.download = hooks.get("ask") or getpass.getpass, hooks.get("download") or {}
        self.deadline = clock() + COMMAND_DEADLINE


def run(argv, out=None, opener=None, clock=None, wall=None, home=None, refusal=None, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    argv, out, ctx, budget = list(argv), sys.stdout if out is None else out, None, STDOUT_BUDGET - 2
    command = argv[0] if argv and argv[0] in FORMS else None
    try:
        if refusal is not None:
            raise refusal
        event = {"event": "script", "version": VERSION, "sha256": SCRIPT_SHA256}
        event.update(model_sha256=MODEL_SHA256, fetch_sha256=FETCH_SHA256)
        event = _dump(dict(event, signin_sha256=SIGNIN_SHA256))
        out.write(event + "\n")
        budget -= len(event) + 1
        if MODEL is None:
            raise Failure("internal_error", type=MODEL_ERROR)
        command, options = parse(argv)
        clock, wall, opener = clock or time.monotonic, wall or time.time, opener or build_opener()
        ctx = _Context(opener, clock, wall, home, command, budget, hooks)
        code, text = 0, _dump(HANDLERS[command](ctx, command, options))
        if len(text) > budget:
            raise Failure("output_too_large")
    except Exception as exc:
        failure = exc if isinstance(exc, Failure) else Failure("internal_error")
        if not isinstance(exc, Failure):
            failure.extra["type"] = type(exc).__name__
        code, envelope = _error_envelope(command, ctx.calls if ctx else [], failure)
        text = _dump(envelope)
    out.write(text + "\n")
    out.flush()
    return code


# A run as a program refuses here, before any import below can load OpenSSL. No import above
# this line loads it.
if __name__ == "__main__":
    _REFUSAL = self_check()
    if _REFUSAL is not None:
        sys.exit(run(sys.argv[1:], refusal=_REFUSAL))

import base64  # noqa: E402
import getpass  # noqa: E402
import hashlib  # noqa: E402
import hmac  # noqa: E402
import http.client  # noqa: E402
import importlib.util  # noqa: E402
import ssl  # noqa: E402
import urllib.error  # noqa: E402
import urllib.parse  # noqa: E402
import urllib.request  # noqa: E402


def _load(folder):
    """Load asana_model.py by explicit path and locate the two command modules; return them
    with the SHA-256 digests of all four files. Nothing comes from the import path."""
    names = (MODEL_FILE,) + MODULE_FILES
    specs = [importlib.util.spec_from_file_location(n[:-3], os.path.join(folder, n)) for n in names]
    paths = [os.path.abspath(__file__)] + [spec.origin for spec in specs]
    digests = [hashlib.sha256(specs[0].loader.get_data(path)).hexdigest() for path in paths]
    model = importlib.util.module_from_spec(specs[0])
    specs[0].loader.exec_module(model)
    return model, specs[1:], digests


try:
    MODEL, (FETCH_SPEC, SIGNIN_SPEC), _DIGESTS = _load(os.path.dirname(os.path.abspath(__file__)))
    (SCRIPT_SHA256, MODEL_SHA256, FETCH_SHA256, SIGNIN_SHA256), MODEL_ERROR = _DIGESTS, None
except Exception as _error:
    MODEL, FETCH_SPEC, SIGNIN_SPEC, MODEL_ERROR = None, None, None, type(_error).__name__
    SCRIPT_SHA256 = MODEL_SHA256 = FETCH_SHA256 = SIGNIN_SHA256 = None


def _module(spec):
    """Run asana_fetch.py or asana_signin.py from its explicit path, for its one command."""
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _printable(value, low=33):
    return all(low <= ord(character) <= 126 for character in value)


def _secret_ok(value, maximum=MAX_SECRET):
    """The kick-start's token rule: printable ASCII, no placeholder; the format stays opaque."""
    ok = isinstance(value, str) and 1 <= len(value) <= maximum and _printable(value)
    return ok and not value.startswith(PLACEHOLDERS) and not value.lower().startswith("bearer")


# The credential and policy files, checked on open descriptors; their values are never printed.
Credential = collections.namedtuple("Credential", "kind secret client_id client_secret")
Policy = collections.namedtuple("Policy", "workspaces projects digest")


def _open_private(path, flags, kind, prefix, folder=None):
    try:
        descriptor = os.open(path, flags, dir_fd=folder)
    except FileNotFoundError:
        raise Failure(prefix + "_missing") from None
    except OSError:
        raise Failure(prefix + "_unsafe") from None
    info = os.fstat(descriptor)
    if not kind(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        os.close(descriptor)
        raise Failure(prefix + "_unsafe")
    return descriptor, info


def _private_folder(home, prefix):
    if not isinstance(home, str) or not home.startswith("/"):
        raise Failure(prefix + "_missing")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    return _open_private(os.path.join(home, *CONFIG_FOLDER), flags, stat.S_ISDIR, prefix)[0]


def _read_private(home, name, limit, prefix):
    """Read one file of ~/.config/branespace-asana as a strict JSON object."""
    folder = _private_folder(home, prefix)
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        handle, info = _open_private(name, flags, stat.S_ISREG, prefix, folder)
    finally:
        os.close(folder)
    try:
        raw = os.read(handle, limit + 1)
    except OSError:
        raise Failure(prefix + "_unsafe") from None
    finally:
        os.close(handle)
    # A file too large for its content, or one that changed while it was read, holds none.
    if info.st_size > limit or len(raw) != info.st_size:
        raise Failure(prefix + "_invalid")
    try:
        value = MODEL.strict_json(raw)
    except ValueError:
        raise Failure(prefix + "_invalid") from None
    if not isinstance(value, dict):
        raise Failure(prefix + "_invalid")
    return value


def load_credential(home):
    """A personal access token, or the user's own OAuth app with its refresh token."""
    value = _read_private(home, TOKEN_FILE, MAX_TOKEN_FILE, "credential")
    if sorted(value) == ["access_token"] and _secret_ok(value["access_token"]):
        return Credential("personal_access_token", value["access_token"], None, None)
    oauth = sorted(value) == ["client_id", "client_secret", "refresh_token"]
    ok = oauth and _secret_ok(value["client_id"], MAX_CLIENT_ID)
    if ok and _secret_ok(value["client_secret"]) and _secret_ok(value["refresh_token"]):
        secrets = value["refresh_token"], value["client_id"], value["client_secret"]
        return Credential("oauth", *secrets)
    raise Failure("credential_invalid")


def load_policy(home):
    """The two allowlists: 1 to 50 workspaces and 0 to 50 projects, unique ids, nothing else."""
    value = _read_private(home, POLICY_FILE, MAX_POLICY_FILE, "policy")
    if sorted(value) != ["project_ids", "workspace_ids"]:
        raise Failure("policy_invalid")
    lists = []
    for key, low in (("workspace_ids", 1), ("project_ids", 0)):
        ids = value[key]
        ok = isinstance(ids, list) and low <= len(ids) <= MAX_POLICY_IDS
        if not ok or not all(MODEL.is_gid(item) for item in ids) or len(set(ids)) != len(ids):
            raise Failure("policy_invalid")
        lists.append(frozenset(ids))
    return Policy(lists[0], lists[1], MODEL.digest(value)[:16])


def _ready(ctx, setup=False):
    """The credential, then the policy; without one only the setup listings run, in a terminal."""
    credential = load_credential(ctx.home)
    try:
        return credential, load_policy(ctx.home)
    except Failure as failure:
        if failure.code == "policy_missing" and setup and ctx.terminal():
            return credential, None
        raise


# Transport: fixed GET routes on /api/1.0 and two fixed POST addresses, no proxy, no redirect.
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def tls_context():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def build_opener():
    https = urllib.request.HTTPSHandler(context=tls_context())
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(), https)


def _header(headers, name):
    """A header's only value; a repeated or missing header counts as absent."""
    values = headers.get_all(name) if headers is not None else None
    value = values[0] if values and len(values) == 1 else None
    return value if isinstance(value, str) else ""


def _read(ctx, response, limit):
    """Read a body in bounded chunks under the command deadline."""
    length = _header(response.headers, "Content-Length")
    if _DIGITS.fullmatch(length) and int(length) > limit:
        raise Failure("bad_response")
    chunks, total = [], 0
    try:
        while True:
            if ctx.clock() > ctx.deadline:
                raise Failure("deadline_exceeded")
            chunk = response.read1(READ_CHUNK)
            if not chunk:
                return b"".join(chunks)
            total += len(chunk)
            if total > limit:
                raise Failure("bad_response")
            chunks.append(chunk)
    except (OSError, http.client.HTTPException, ValueError):
        raise Failure("network_error") from None


_API_STATUS = {400: "request_refused", 401: "unauthorized", 402: "premium_required"}
_API_STATUS.update({403: "forbidden", 404: "not_found", 451: "legal_blocked"})


def _http_failure(error, kind):
    """Map an HTTP error status to its code; the error body is never read."""
    status = error.code if type(error.code) is int else 0
    extra = {"http_status": status}
    try:
        if status == 429:
            extra["retry_after_seconds"] = MODEL.retry_after(_header(error.headers, "Retry-After"))
            return Failure("rate_limited", **extra)
        if kind == "api" and status in _API_STATUS:
            return Failure(_API_STATUS[status], **extra)
        if kind != "api" and status in (400, 401):
            return Failure("sign_in_refused" if kind == "sign_in" else "unauthorized", **extra)
        return Failure("asana_unavailable", **extra)
    finally:
        with contextlib.suppress(Exception):
            error.close()


def _network_failure(error):
    verification = ssl.SSLCertVerificationError
    if isinstance(error, verification) or isinstance(getattr(error, "reason", None), verification):
        return Failure("tls_failed")
    return Failure("network_error")


def _send(ctx, endpoint, url, body, headers, kind):
    """Send one request of the fixed set and return the strict JSON object of its 200 reply."""
    if len(ctx.calls) >= MAX_REQUESTS or not all(_printable(v, 32) for v in headers.values()):
        raise Failure("request_refused")
    remaining = ctx.deadline - ctx.clock()
    if remaining < MIN_SECONDS_FOR_REQUEST:
        raise Failure("deadline_exceeded")
    call = {"endpoint": endpoint, "status": None}
    ctx.calls.append(call)
    method = "GET" if body is None else "POST"
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        response = ctx.opener.open(request, timeout=min(SOCKET_TIMEOUT, remaining))
    except urllib.error.HTTPError as error:
        call["status"] = error.code if type(error.code) is int else None
        raise _http_failure(error, kind) from None
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise _network_failure(error) from None
    try:
        status = getattr(response, "status", None)
        call["status"] = status if type(status) is int else None
        if status != 200:
            raise Failure("asana_unavailable", http_status=call["status"] or 0)
        encodings = response.headers.get_all("Content-Encoding") or []
        if any(not isinstance(v, str) or v.strip().lower() != "identity" for v in encodings):
            raise Failure("bad_response")
        raw = _read(ctx, response, MAX_RESPONSE_BYTES)
    finally:
        with contextlib.suppress(Exception):
            response.close()
    value = _projected(MODEL.strict_json, raw)
    if not isinstance(value, dict):
        raise Failure("bad_response")
    return value


def api_get(ctx, endpoint, path, query):
    """One GET of the fixed set, at most five per command; the reply holds data and no errors."""
    if not MODEL.query_ok(path, query) or ctx.api_requests >= MAX_API_REQUESTS or not ctx.token:
        raise Failure("request_refused")
    ctx.api_requests += 1
    headers = {"Authorization": "Bearer " + ctx.token, "Accept": JSON_TYPE}
    headers.update({"Accept-Encoding": "identity", "User-Agent": USER_AGENT})
    url = API_ROOT + path + "?" + urllib.parse.urlencode(query)
    value = _send(ctx, endpoint, url, None, headers, "api")
    if "data" not in value or "errors" in value:
        raise Failure("bad_response")
    return value


def _form_post(ctx, endpoint, url, form, kind):
    """One form POST to the token check or the token exchange; nothing else is ever posted."""
    if url not in (TOKEN_INFO_URL, OAUTH_TOKEN_URL):
        raise Failure("request_refused")
    body = urllib.parse.urlencode(form).encode("ascii")
    headers = {"Accept": JSON_TYPE, "Accept-Encoding": "identity", "Content-Type": FORM_TYPE}
    headers["User-Agent"] = USER_AGENT
    return _send(ctx, endpoint, url, body, headers, kind)


def _projected(function, *arguments):
    try:
        return function(*arguments)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        raise Failure("bad_response") from None


# Tokens: the PAT as saved, or for OAuth one refresh grant and a scope check per command.
def _access_token(value, refresh=None):
    """The access token of an exchange reply; its data (the user's email) is never read."""
    token, lifetime = value.get("access_token"), value.get("expires_in")
    kind = value.get("token_type")
    ok = _secret_ok(token) and type(lifetime) is int
    ok = ok and MIN_TOKEN_SECONDS <= lifetime <= MAX_TOKEN_SECONDS and isinstance(kind, str)
    if not ok or kind.lower() != "bearer":
        raise Failure("bad_response")
    if refresh is not None and value.get("refresh_token", refresh) != refresh:
        raise Failure("refresh_rotated")
    return token


def token_info(ctx, oauth):
    """Check ctx.token: active and exp, and for OAuth read scopes only; client_id is never kept."""
    value = _form_post(ctx, "POST /-/token_info", TOKEN_INFO_URL, (("token", ctx.token),), "token")
    active, expiry, scope = value.get("active"), value.get("exp"), value.get("scope")
    if type(active) is not bool or type(expiry) is not int or not 0 < expiry < MAX_EXPIRY:
        raise Failure("bad_response")
    if not active:
        raise Failure("unauthorized")
    if not oauth:
        return {"exp": expiry, "scopes": None}
    if not isinstance(scope, str) or len(scope) > MAX_SCOPE_TEXT:
        raise Failure("bad_response")
    scopes = sorted(set(scope.split()))
    excess = [name for name in scopes if name not in READ_SCOPES]
    if excess:
        named = [name for name in excess if _SCOPE.fullmatch(name)][:MAX_EXCESS_SCOPES]
        raise Failure("scope_excess", scopes=named)
    return {"exp": expiry, "scopes": scopes}


def authorize(ctx, credential):
    """Set ctx.token; for OAuth return the checked token_info, for a PAT None."""
    if credential.kind == "personal_access_token":
        ctx.token = credential.secret
        return None
    form = (("grant_type", "refresh_token"), ("refresh_token", credential.secret))
    form += (("client_id", credential.client_id), ("client_secret", credential.client_secret))
    value = _form_post(ctx, "POST /-/oauth_token", OAUTH_TOKEN_URL, form, "oauth")
    ctx.token = _access_token(value, credential.secret)
    return token_info(ctx, True)


# The signed continuation: command, target, options, page, offset, offset digests, policy, time.
NEXT_CONTEXT = b"branespace-asana-next-v1\0"


def next_key(secret):
    """K = HMAC-SHA256(credential secret, context); never printed."""
    return hmac.new(secret.encode("ascii"), NEXT_CONTEXT, "sha256").digest()


def _b64(data):
    return base64.urlsafe_b64encode(data).decode("ascii").rstrip("=")


def _tag(key, head, payload):
    return _b64(hmac.new(key, (head + "." + payload).encode("ascii"), "sha256").digest()[:16])


def issue_next(key, state, now):
    body = json.dumps(dict(state, t=int(now)), sort_keys=True, separators=(",", ":"))
    payload, head = _b64(body.encode("ascii")), state["k"] + "-" + str(state["p"])
    return head + "." + payload + "." + _tag(key, head, payload)


def verify_next(value, command, key, policy, now):
    """Return the signed state of a --next value, or raise before any network use."""
    match = _NEXT.fullmatch(value)
    if match is None or match.group(1) != command:
        raise Failure("next_invalid")
    head, payload = match.group(1) + "-" + match.group(2), match.group(3)
    if not hmac.compare_digest(_tag(key, head, payload), match.group(4)):
        raise Failure("next_invalid")
    try:
        state = MODEL.strict_json(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except ValueError:
        raise Failure("next_invalid") from None
    tag = policy.digest if policy else "none"
    if not MODEL.state_ok(state, command, int(match.group(2))) or state["y"] != tag:
        raise Failure("next_invalid")
    if now - state["t"] > NEXT_LIFETIME or state["t"] - now > NEXT_SKEW:
        raise Failure("next_expired")
    return state


# Reads of single objects, with their identity and allowlist checks.
def _precheck(command, target, policy):
    """Refuse a target outside the allowlists before any request."""
    if policy is None:
        return
    if command == "projects" and target not in policy.workspaces:
        raise Failure("outside_allowlist")
    if TARGETS.get(command) == "project" and policy.projects and target not in policy.projects:
        raise Failure("outside_allowlist")


def read_project(ctx, target, fields, policy, notes=False):
    raw = api_get(ctx, "GET /projects/{project}", "/projects/" + target, [("opt_fields", fields)])
    row = _projected(lambda: MODEL.project(MODEL.single(raw), notes))
    if row["gid"] != target:
        raise Failure("bad_response")
    if row["workspace"]["gid"] not in policy.workspaces:
        raise Failure("outside_allowlist")
    return row


def read_task(ctx, target, fields, policy):
    raw = api_get(ctx, "GET /tasks/{task}", "/tasks/" + target, [("opt_fields", fields)])
    full = fields == MODEL.TASK_FIELDS
    row = _projected(lambda: MODEL.task(MODEL.single(raw), policy.projects, full))
    if row["gid"] != target:
        raise Failure("bad_response")
    if not MODEL.task_allowed(row, policy.workspaces, policy.projects):
        raise Failure("outside_allowlist")
    return row


def read_attachment(ctx, target, task, fields):
    path = "/attachments/" + target
    raw = api_get(ctx, "GET /attachments/{attachment}", path, [("opt_fields", fields)])
    data = _projected(MODEL.single, raw)
    row, stamp = _projected(MODEL.attachment, data, task)
    if row["gid"] != target:
        raise Failure("bad_response")
    return row, stamp, data


def _ok(ctx, command, data, coverage, token, status, untrusted=True):
    envelope = _envelope(command, ctx.calls, "ok", 0, untrusted=untrusted, data=data)
    envelope.update(coverage=coverage, next=token, next_status=status, truncated=False)
    return envelope


def _detail(ctx, command, data, owners):
    envelope = _ok(ctx, command, data, MODEL.COVERAGE[command], None, "none")
    return MODEL.fit(envelope, owners, ctx.budget - BUDGET_MARGIN, _size)


# Commands. Each returns its ok envelope.
def command_check(ctx, command, options):
    context, authorities = tls_context(), 0
    with contextlib.suppress(ssl.SSLError, OSError, ValueError):
        authorities = context.cert_store_stats().get("x509_ca", 0)
    data = {"python": ".".join(str(part) for part in sys.version_info[:3])}
    data.update(isolated=sys.flags.isolated == 1, no_site=sys.flags.no_site == 1)
    data.update(dont_write_bytecode=sys.dont_write_bytecode is True)
    data.update(utf8_mode=sys.flags.utf8_mode == 1, ssl_library=ssl.OPENSSL_VERSION[:80])
    data.update(ca_certificates=authorities, tls_minimum=context.minimum_version.name)
    data.update(credential="ok", credential_kind=None, policy="ok", policy_counts=None)
    data["project_scope"], failure = None, None
    try:
        data["credential_kind"] = load_credential(ctx.home).kind
    except Failure as error:
        data["credential"], failure = error.code[len("credential_") :], error
    try:
        data["policy_counts"], data["project_scope"] = MODEL.counts(*load_policy(ctx.home)[:2])
    except Failure as error:
        data["policy"], failure = error.code[len("policy_") :], failure or error
    if failure is not None:
        raise Failure(failure.code, data=data)
    return _ok(ctx, command, data, None, None, "none", untrusted=False)


def command_whoami(ctx, command, options):
    credential, policy = _ready(ctx)
    info = authorize(ctx, credential)
    raw = api_get(ctx, "GET /users/me", "/users/me", [("opt_fields", MODEL.USER_FIELDS)])
    user = _projected(lambda: MODEL.user(MODEL.single(raw)))
    info = info or token_info(ctx, False)
    data = {"user": user, "credential_kind": credential.kind}
    data["policy_counts"], data["project_scope"] = MODEL.counts(*policy[:2])
    # For OAuth, exp is that of the one-hour access token this command obtained: never shown.
    expires = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(info["exp"]))
    expires = None if credential.kind == "oauth" else expires
    data.update(token_active=True, token_expires_at=expires, scopes=info["scopes"])
    return _ok(ctx, command, data, None, None, "none")


def command_project(ctx, command, options):
    credential, policy = _ready(ctx)
    _precheck(command, options["project"], policy)
    authorize(ctx, credential)
    row = read_project(ctx, options["project"], MODEL.PROJECT_FIELDS, policy, notes=True)
    return _detail(ctx, command, {"project": row}, [(row, "notes")])


def command_task(ctx, command, options):
    credential, policy = _ready(ctx)
    authorize(ctx, credential)
    row = read_task(ctx, options["task"], MODEL.TASK_FIELDS, policy)
    owners = [(row, "notes"), (row, "custom_fields"), (row, "memberships")]
    return _detail(ctx, command, {"task": row}, owners)


def command_attachment_text(ctx, command, options):
    credential, policy = _ready(ctx)
    target, task_id = options["attachment"], options["task"]
    authorize(ctx, credential)
    task = read_task(ctx, task_id, MODEL.TASK_FIELDS, policy)
    row, stamp, raw = read_attachment(ctx, target, task_id, MODEL.DOWNLOAD_FIELDS)
    if row["host"] != "asana" or not row["created_at"]:
        raise Failure("attachment_not_native")
    if not row["text_readable"]:
        raise Failure("attachment_not_text")
    if row["size"] is not None and row["size"] > MAX_ATTACHMENT:
        raise Failure("attachment_too_large")
    url = raw.get("download_url")
    if not isinstance(url, str) or not url:
        raise Failure("attachment_unavailable")
    fetch, call = _module(FETCH_SPEC), {"endpoint": "GET download", "status": None}
    ctx.calls.append(call)
    left = lambda: ctx.deadline - ctx.clock()  # noqa: E731
    try:
        host, body = fetch.fetch(url, USER_AGENT, left, **ctx.download)
    except fetch.Refused as refused:
        call["status"] = refused.status
        raise Failure(refused.code, **refused.extra()) from None
    call["status"] = 200
    after = read_task(ctx, task_id, MODEL.TASK_FIELDS, policy)["stamp"]
    again = read_attachment(ctx, target, task_id, MODEL.ATTACHMENT_FIELDS)[1]
    if (after, again) != (task["stamp"], stamp):
        raise Failure("source_changed")
    keys = ("gid", "name", "created_at") + (("cut",) if "cut" in row else ())
    shown = {key: row[key] for key in keys}
    shown.update(bytes=len(body), sha256=hashlib.sha256(body).hexdigest())
    preview = body[: MODEL.TEXT_PREVIEW_BYTES].decode("utf-8", errors="replace")
    data = {"task": MODEL.head(task), "attachment": shown, "download_host": host, "text": preview}
    data["text_truncated"] = len(body) > MODEL.TEXT_PREVIEW_BYTES
    return _detail(ctx, command, data, [(data, "text")])


def command_sign_in(ctx, command, options):
    """The user's own OAuth sign-in (asana_signin.py), only in their own terminal."""
    if not ctx.terminal():
        raise Failure("terminal_required")
    folder, signin = _private_folder(ctx.home, "credential"), _module(SIGNIN_SPEC)
    exchange = lambda form: _exchange(ctx, form)  # noqa: E731
    try:
        scopes = signin.sign_in(ctx.ask, _secret_ok, exchange, folder, READ_SCOPES)
    except signin.Refused as refused:
        raise Failure(refused.code) from None
    finally:
        os.close(folder)
    data = {"credential": "saved", "credential_kind": "oauth", "scopes": scopes}
    return _ok(ctx, command, data, None, None, "none", untrusted=False)


def _exchange(ctx, form):
    """The code exchange of sign-in, then the scope check; returns (refresh token, scopes)."""
    value = _form_post(ctx, "POST /-/oauth_token", OAUTH_TOKEN_URL, form, "sign_in")
    ctx.token, refresh = _access_token(value), value.get("refresh_token")
    if not _secret_ok(refresh):
        raise Failure("bad_response")
    return refresh, token_info(ctx, True)["scopes"]


def _parent(ctx, command, state, policy):
    """The kick-start's re-read of the listed parent on every page: (header, its workspace)."""
    if command == "workspaces":
        return None, None
    if command == "projects":
        return {"gid": state["g"]}, None
    if command in ("sections", "tasks"):
        row = read_project(ctx, state["g"], MODEL.PROJECT_ACCESS_FIELDS, policy)
        return MODEL.head(row), row["workspace"]["gid"]
    return MODEL.head(read_task(ctx, state["g"], MODEL.TASK_LIST_FIELDS, policy)), None


def command_listing(ctx, command, options):
    credential, policy = _ready(ctx, setup=command in ("workspaces", "projects"))
    key, now = next_key(credential.secret), ctx.wall()
    if "next" in options:
        state = verify_next(options["next"], command, key, policy, now)
    else:
        target = options.get(TARGETS.get(command))
        state = MODEL.fresh_state(command, target, options, policy.digest if policy else "none")
    _precheck(command, state["g"], policy)
    authorize(ctx, credential)
    header, space = _parent(ctx, command, state, policy)
    workspaces, projects = (None, frozenset()) if policy is None else policy[:2]
    template, _, parent = MODEL.LISTINGS[command]
    endpoint = "GET " + template.replace("ID", "{" + str(parent) + "}")
    path, offset, trail = template.replace("ID", state["g"] or ""), state["a"], list(state["d"])
    trail += [MODEL.offset_digest(offset)] if offset else []
    planned = min(int(options.get("pages", "1")), MAX_PAGE + 1 - state["p"])
    pages, envelope = [], None
    for index in range(planned):
        if index and ctx.deadline - ctx.clock() < MIN_SECONDS_FOR_REQUEST:
            envelope["next_status"] = "deadline"
            return envelope
        number = state["p"] + index
        reply = api_get(ctx, endpoint, path, MODEL.listing_query(command, state, offset))
        raw_rows, following = _projected(MODEL.page, reply)
        pages.append(_projected(MODEL.rows, command, state, workspaces, projects, space, raw_rows))
        token, status = None, "none"
        if following is not None and MODEL.offset_digest(following) in trail:
            status = "repeated"
        elif following is not None and number >= MAX_PAGE:
            status = "window_end"
        elif following is not None:
            follow = dict(state, p=number + 1, a=following, d=list(trail))
            token, status = issue_next(key, follow, ctx.wall()), "more"
            if len("--next=" + token) > MAX_NEXT_ARGUMENT or not _NEXT.fullmatch(token):
                token, status = None, "too_long"
        listing = MODEL.listing_data(command, state, header, pages)
        candidate = _ok(ctx, command, *listing, token, status)
        if _size(candidate) + BUDGET_MARGIN > ctx.budget:
            if index == 0:
                candidate = _ok(ctx, command, *listing, None, "truncated")
                rows = [(candidate["data"], "rows")]
                return MODEL.fit(candidate, rows, ctx.budget - BUDGET_MARGIN, _size)
            envelope["next_status"] = "budget"
            return envelope
        envelope = candidate
        if token is None:
            return envelope
        trail.append(MODEL.offset_digest(following))
        offset = following
    return envelope


HANDLERS = {"check": command_check, "whoami": command_whoami, "project": command_project}
HANDLERS.update({"task": command_task, "attachment-text": command_attachment_text})
HANDLERS["sign-in"] = command_sign_in
HANDLERS.update(dict.fromkeys(PAGING, command_listing))

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME")))
