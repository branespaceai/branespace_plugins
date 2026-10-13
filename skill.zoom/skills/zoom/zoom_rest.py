"""Read commands and the shared runtime of the Branespace zoom skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B zoom_rest.py COMMAND --name=value ... (commands.md). It
contacts only zoom.us and api.zoom.us on fixed routes and, for transcript, the download hosts of
zoom_fetch.py; it changes nothing in Zoom, keeps no Zoom content and never retries.
"""

import collections
import contextlib
import json
import os
import re
import sys
import time

try:
    import pwd
except ImportError:  # not POSIX: the self-check refuses with unsupported_platform
    pwd = None

VERSION, SCHEMA, NAME = "0.1.0", "branespace.skill.zoom.result.v1", "zoom_rest.py"
USER_AGENT, TOKEN_HOST, API_HOST = "branespace-skill-zoom/" + VERSION, "zoom.us", "api.zoom.us"
FORM_TYPE, JSON_TYPE = "application/x-www-form-urlencoded", "application/json"
WORKSPACES = "agent-session-workspaces"
SCRIPT_FILES = ("zoom_fetch.py", "zoom_model.py", "zoom_rest.py", "zoom_review.py")
SCRIPT_FILES += ("zoom_signin.py", "zoom_store.py", "zoom_write.py")
MAX_RESPONSE, MAX_TOKEN_REPLY, MAX_ERROR_BODY, MAX_BODY = 4 * 1024 * 1024, 32768, 16384, 32768
READ_CHUNK, SOCKET_TIMEOUT, COMMAND_DEADLINE, MIN_SECONDS, MAX_REQUESTS = 65536, 25, 80, 20, 9
STDOUT_BUDGET, BUDGET_MARGIN, NEXT_LIFETIME, NEXT_SKEW = 65536, 16, 720, 60
MIN_TOKEN_SECONDS, MAX_TOKEN_SECONDS, MAX_TOKEN = 60, 7200, 16384
MAX_SCOPE_TEXT, MAX_API_URL, MAX_TRANSCRIPT = 8192, 200, 5 * 1024 * 1024
# OpenSSL and the dynamic loader read these despite -I; a run refuses when any is set.
REFUSED_NAMES = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
REFUSED_NAMES += ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR")
REFUSED_PREFIXES = ("LD_", "DYLD_")

# Each error code has one exit code and one fixed message (commands.md, Exit codes).
ERRORS = {
    "bad_response": (1, "Zoom returned a reply this script does not accept; nothing was kept."),
    "request_refused": (1, "The request is outside the fixed set, or Zoom refused it."),
    "output_too_large": (1, "The result does not fit the output limit."),
    "internal_error": (1, "Unexpected internal error."),
    "bad_prefix": (2, "Run only as /usr/bin/python3 -I -S -B SCRIPT, Python 3.9 or later."),
    "unexpected_environment": (2, "A refused variable is set, or HOME is not the account home."),
    "unsupported_platform": (2, "This script runs only on POSIX systems, such as macOS or Linux."),
    "bad_arguments": (2, "Not a documented form or value; give each option once as --name=value."),
    "bad_cwd": (2, "Run only from this turn's work folder with this turn's own script copy."),
    "terminal_required": (2, "This runs only in the user's own terminal, never in a turn folder."),
    "input_invalid": (2, "The answer typed in the terminal was not accepted; nothing was saved."),
    "next_invalid": (2, "The --next value does not fit this command, account or host."),
    "next_expired": (2, "The --next value has expired; start again from the first page."),
    "source_changed": (2, "The recording or file changed while it was read; start again."),
    "not_writable": (2, "This skill may not change this meeting; see reasons."),
    "no_change": (2, "Every given field already has its new value."),
    "stale": (2, "The meeting changed since the review; review the change again."),
    "confirm_mismatch": (2, "The confirmation code does not fit this exact change."),
    "credential_missing": (3, "The credential folder or file is missing; see setup.md."),
    "credential_unsafe": (3, "A credential file or folder is a link, not private or unusable."),
    "credential_invalid": (3, "The credential file does not hold one accepted credential."),
    "credential_route": (3, "The write app must be a user sign-in, never Server-to-Server."),
    "signin_required": (3, "An earlier refresh may have reached Zoom; the user signs in again."),
    "refresh_interrupted": (3, "The refresh may have reached Zoom; a new sign-in is needed."),
    "credential_not_saved": (3, "The new refresh token was not saved; the user signs in again."),
    "key_missing": (3, "local.key does not exist yet; review the change first."),
    "key_unsafe": (3, "local.key is a link, not private or not 64 hex digits."),
    "state_unsafe": (3, "The state folder or a file in it is a link, not private or unreadable."),
    "busy": (3, "Another command of this skill holds the lock; try again later."),
    "receipt_unreadable": (3, "A receipt or review record cannot be read."),
    "receipt_not_writable": (3, "The write receipt could not be saved; nothing was sent."),
    "review_missing": (3, "No review fits this exact change under the current key."),
    "review_expired": (3, "The review has expired; review the change again."),
    "review_same_turn": (3, "The review is not from an earlier turn; write in a later turn."),
    "duplicate": (3, "This exact write exists already; tell the user, never repeat it."),
    "repeat_mismatch": (3, "--repeat-of must name the newest write of this exact change."),
    "unknown_receipt": (3, "No receipt with this ID here, or it needs no resolution."),
    "credentials_refused": (4, "Zoom refused the Server-to-Server credentials."),
    "refresh_refused": (4, "Zoom refused the refresh token; the user signs in again."),
    "signin_refused": (4, "The sign-in was refused or did not complete; nothing was saved."),
    "unauthorized": (4, "Zoom refused the token: invalid, expired, or missing a scope."),
    "scope_missing": (4, "The app lacks a scope this command needs."),
    "scope_excess": (4, "The app holds scopes beyond its allow-list; remove them first."),
    "forbidden": (4, "Zoom denied access to this object."),
    "host_mismatch": (4, "Zoom answered for another user than the pinned host."),
    "account_mismatch": (4, "Zoom answered for another account than the pinned one."),
    "hosting_not_allowed": (4, "Zoom does not let this user host or schedule this meeting."),
    "outcome_unknown": (5, "The write may have happened; never repeat it; offer reconcile."),
    "accepted_unverified": (5, "Zoom accepted the write without a checkable reply; never repeat."),
    "receipt_not_finalized": (5, "Zoom accepted the write; its receipt was not finalized."),
    "user_not_found": (6, "Zoom has no such user in this account."),
    "meeting_not_found": (6, "Zoom has no meeting with this ID."),
    "recording_not_found": (6, "Zoom has no recording for this session."),
    "transcript_not_found": (6, "Zoom has no transcript for this session."),
    "not_found": (6, "Zoom found no such object."),
    "file_not_found": (6, "This session has no file with this ID."),
    "outside_host": (6, "The object belongs to another host; nothing of it was printed."),
    "rate_limited": (7, "Zoom's rate limit was reached; no retry was made."),
    "cooldown_active": (7, "Writes for this host pause after a rate limit."),
    "daily_cap_reached": (7, "This host reached the daily write cap of the skill."),
    "network_error": (8, "The network request failed; no retry was made."),
    "tls_failed": (8, "The certificate check of the connection failed; no retry was made."),
    "deadline_exceeded": (8, "The command ran out of time; no retry was made."),
    "zoom_unavailable": (8, "Zoom sent a redirect or server error; no retry was made."),
    "file_not_transcript": (9, "This file is not a VTT transcript; only those are read."),
    "file_not_ready": (9, "This transcript is not completed yet."),
    "file_too_large": (9, "This transcript is larger than 5 MiB; it is not read."),
    "file_unavailable": (9, "Zoom gave no download address for this file."),
    "download_refused": (9, "A download host is outside the allowed set; it was not contacted."),
    "download_failed": (9, "The download failed or ended early; nothing was kept."),
    "download_html": (9, "The download returned a web page, not the transcript."),
    "vtt_invalid": (9, "The download is not a WebVTT transcript; nothing was kept."),
    "not_sent": (10, "The write never left this computer; nothing changed in Zoom."),
    "writes_blocked": (11, "An unresolved write blocks writes for this host."),
}

# Command word: its documented option sequences, in order. The tests import this table.
FORMS = {"check": ((),), "whoami": ((),), "sign-in": ((),)}
FORMS["meetings"] = ((), ("type",), ("next",))
FORMS.update(meeting=(("meeting",),), sessions=(("meeting",),))
FORMS["recordings"] = (("from", "to"), ("next",))
FORMS["files"] = (("session",),)
FORMS["transcript"] = (("session", "file"), ("session", "file", "cues"), ("next",))
PAGING, USER_ONLY = ("meetings", "recordings"), ("sign-in",)
# name, forms, handlers, words with the turn-folder rule, terminal-only words, trailing options.
Program = collections.namedtuple("Program", "name forms handlers turn_words user_words trailing")
_OPTION = re.compile("--([a-z][a-z-]{0,15})=(.*)", re.DOTALL)
_SPLIT, _VARIABLE = re.compile("--([a-z][a-z-]{0,15})"), re.compile("[A-Za-z0-9_]{1,64}")
_TURN = re.compile("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_SKILL = re.compile("skill-[0-9a-f]{32}")


class Failure(Exception):
    """A fixed error code and its extras; sent is False when the request provably never left."""

    def __init__(self, code, data=None, sent=None, **extra):
        super().__init__(code)
        self.code, self.data, self.sent, self.extra = code, data, sent, extra


def dump(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def _error_envelope(command, calls, failure):
    exit_code, message = ERRORS[failure.code]
    error = dict(code=failure.code, message=message, **failure.extra)
    envelope = dict(schema=SCHEMA, command=command, status="error", exit=exit_code, calls=calls)
    envelope.update(untrusted=False, error=error, truncated=False)
    envelope.update({"data": failure.data} if failure.data is not None else {})
    return exit_code, envelope


def ok(ctx, data, coverage=None, token=None, status="none", untrusted=True):
    envelope = dict(schema=SCHEMA, command=ctx.command, status="ok", exit=0, calls=ctx.calls)
    envelope.update(untrusted=untrusted, data=data, coverage=coverage, next=token)
    return dict(envelope, next_status=status, truncated=False)


def _misplaced(shape, forms):
    """The first option that departs from every documented form, or the first one missing."""
    for index, name in enumerate(shape + (None,)):
        if all(form[index : index + 1] != (name,) for form in forms):
            return name or next((form[index] for form in forms if len(form) > index), None)


def parse(argv, program, now):
    """Return (command, options, values) or raise Failure before any file or network access."""
    if not argv or argv[0] not in program.forms:
        raise Failure("bad_arguments")
    command, names, options = argv[0], [], {}
    for argument in argv[1:]:
        match = _OPTION.fullmatch(argument)
        split = None if match else _SPLIT.fullmatch(argument)
        name = match.group(1) if match else split.group(1) if split else None
        if match is None or name in options:
            raise Failure("bad_arguments", **({"option": name} if name else {}))
        names.append(name)
        options[name] = match.group(2)
    trailing = [option for option, words in program.trailing.items() if command in words]
    shape = tuple(names[:-1] if names[-1:] and names[-1] in trailing else names)
    if shape not in program.forms[command]:
        raise Failure("bad_arguments", option=_misplaced(shape, program.forms[command]))
    values = {}
    try:
        for name, value in options.items():
            values[name] = MODEL.option_value(command, name, value, now)
        name = "to"
        if "from" in values:
            MODEL.window(values["from"], values["to"])
    except MODEL.Broken as broken:
        raise Failure("bad_arguments", option=name, rule=broken.rule) from None
    return command, options, values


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


def in_workspace(cwd, script):
    """Whether the script or the folder lies in a turn workspace, by given or real path."""
    try:
        paths = [cwd, script, os.path.realpath(cwd), os.path.realpath(script)]
    except (OSError, TypeError, ValueError):
        return True
    return any(WORKSPACES in str(path).split("/") for path in paths)


def turn_of(cwd, script, name):
    """The turn id of <A>/agent-session-workspaces/<turn>/work and its inputs/skill-*/<name>."""
    try:
        parts, real = os.path.realpath(cwd).split("/"), os.path.realpath(script)
    except (OSError, TypeError, ValueError):
        return None
    if len(parts) < 4 or parts[-1] != "work" or parts[-3] != WORKSPACES:
        return None
    base = "/".join(parts[:-1]) + "/"
    rest = real[len(base) :].split("/") if real.startswith(base) else []
    if len(rest) != 3 or rest[0] != "inputs" or not _SKILL.fullmatch(rest[1]) or rest[2] != name:
        return None
    return parts[-2] if _TURN.fullmatch(parts[-2]) else None


def terminal_ok():
    """Both stdin and stdout are terminals: never in a command Core starts directly."""
    return os.isatty(0) and os.isatty(1)


def current_folder():
    try:
        return os.getcwd()
    except OSError:
        return ""


def same_folder(named, cwd):
    """PWD names the real folder: /usr/bin/env -C and a wrapper's cd move it without PWD."""
    try:
        return named[:1] == "/" and os.path.realpath(named) == os.path.realpath(cwd)
    except (OSError, TypeError, ValueError):
        return False


def self_check(argv, place, cwd, script, terminal, named=None):
    """The Failure a real run stops with, or None; place: name, words, turn and user words."""
    if not prefix_ok(sys.flags, sys.dont_write_bytecode, sys.version_info):
        return Failure("bad_prefix")
    name = refused_variable(os.environ.keys())
    shown = name if name is not None and _VARIABLE.fullmatch(name) else None
    if name is not None:
        return Failure("unexpected_environment", variable=shown)
    if os.name != "posix" or pwd is None:
        return Failure("unsupported_platform")
    try:
        home = pwd.getpwuid(os.getuid()).pw_dir
    except KeyError:
        home = None
    if not isinstance(home, str) or not home.startswith("/") or os.environ.get("HOME") != home:
        return Failure("unexpected_environment", variable="HOME")
    word, moved = argv[0] if argv else None, not same_folder(named, cwd)
    if word in place[2] and (moved or turn_of(cwd, script, place[0]) is None):
        return Failure("bad_cwd")
    if word in place[3] and (moved or in_workspace(cwd, script) or not terminal()):
        return Failure("terminal_required")
    return None


def refuse(argv, words, failure, out=None):
    """Print only the result line of a refusal before the script line; return its exit code."""
    out = sys.stdout if out is None else out
    code, envelope = _error_envelope(argv[0] if argv and argv[0] in words else None, [], failure)
    print(dump(envelope), file=out, flush=True)
    return code


def terminal_ask(prompt):
    print(prompt, end="", file=sys.stderr, flush=True)
    line = sys.stdin.readline(4096)
    return line[:-1] if line.endswith("\n") else line


class _Context:
    """One command's state. Hooks are the tests' injection points; a real run has none."""

    def __init__(self, program, command, out, budget, hooks):
        self.program, self.command, self.out, self.budget = program, command, out, budget
        self.clock, self.wall = hooks.get("clock") or time.monotonic, hooks.get("wall") or time.time
        self.home, self.resolver = hooks.get("home"), hooks.get("resolver")
        self.injected, self.listener = hooks.get("connection"), hooks.get("listener")
        self.connection = self.injected or open_connection
        self.terminal = hooks.get("terminal") or terminal_ok
        self.say = hooks.get("say") or (lambda text: print(text, file=sys.stderr, flush=True))
        self.ask = hooks.get("ask") or terminal_ask
        self.cwd, self.stop = hooks.get("cwd") or current_folder(), hooks.get("stop") or bool
        self.named = hooks["pwd"] if "pwd" in hooks else hooks.get("cwd") or os.environ.get("PWD")
        self.script = hooks.get("script") or os.path.join(FOLDER, program.name)
        self.calls, self.closers, self.state, self.token = [], [], None, None
        self.deadline = self.clock() + COMMAND_DEADLINE

    def close(self):
        if self.state is not None:
            self.state.close()
        STORE.close(*self.closers)


def run(argv, out=None, program=None, refusal=None, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    program = REST_PROGRAM if program is None else program
    argv, out, ctx = list(argv), sys.stdout if out is None else out, None
    if refusal is not None:
        return refuse(argv, program.forms, refusal, out)
    command = argv[0] if argv and argv[0] in program.forms else None
    try:
        event = {"event": "script", "name": program.name, "version": VERSION}
        event = dump(dict(event, sha256=DIGESTS))
        out.write(event + "\n")
        if MODEL is None:
            raise Failure("internal_error", type=LOAD_ERROR)
        command, options, values = parse(argv, program, (hooks.get("wall") or time.time)())
        claimed = 64 if command in ("create", "update") else 0
        ctx = _Context(program, command, out, STDOUT_BUDGET - len(event) - 2 - claimed, hooks)
        code, text = 0, dump(program.handlers[command](ctx, options, values))
        if len(text) > ctx.budget:
            raise Failure("output_too_large")
    except Exception as exc:
        failure = Failure("internal_error", type=type(exc).__name__)
        failure = exc if isinstance(exc, Failure) else failure
        if STORE is not None and isinstance(exc, STORE.Refused) and exc.code in ERRORS:
            failure = Failure(exc.code, **exc.extra)
        code, envelope = _error_envelope(command, ctx.calls if ctx else [], failure)
        text = dump(envelope)
    finally:
        if ctx is not None:
            ctx.close()
    print(text, file=out, flush=True)
    return code


# A real run refuses here, before any import below can load OpenSSL; zoom_review.py and
# zoom_write.py set PROGRAM on this module before they load it, to pass the same check first.
PROGRAM = globals().get("PROGRAM")
if __name__ == "__main__" or PROGRAM is not None:
    _PLACE = PROGRAM if PROGRAM is not None else (NAME, tuple(FORMS), (), USER_ONLY)
    _SCRIPT = os.path.abspath(sys.argv[0])
    _CWD, _NAMED = current_folder(), os.environ.get("PWD")
    _REFUSAL = self_check(sys.argv[1:], _PLACE, _CWD, _SCRIPT, terminal_ok, _NAMED)
    if _REFUSAL is not None:
        sys.exit(refuse(sys.argv[1:], _PLACE[1], _REFUSAL))

import base64  # noqa: E402
import hashlib  # noqa: E402
import http.client  # noqa: E402
import importlib.util  # noqa: E402
import ssl  # noqa: E402
import urllib.parse  # noqa: E402

FOLDER = os.path.dirname(os.path.abspath(__file__))


def module(spec):
    """Run one module of this skill from its explicit path, never through the import path."""
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def _load(folder):
    """The model and store modules, the two command module specs, and all seven SHA-256."""
    locate = importlib.util.spec_from_file_location
    specs = {name: locate(name[:-3], os.path.join(folder, name)) for name in SCRIPT_FILES}
    read = specs["zoom_model.py"].loader.get_data
    digests = {name: hashlib.sha256(read(specs[name].origin)).hexdigest() for name in specs}
    model, store = (module(specs[name]) for name in ("zoom_model.py", "zoom_store.py"))
    return model, store, specs["zoom_fetch.py"], specs["zoom_signin.py"], digests


try:
    MODEL, STORE, FETCH_SPEC, SIGNIN_SPEC, DIGESTS = _load(FOLDER)
    LOAD_ERROR = None
except Exception as _error:
    MODEL = STORE = FETCH_SPEC = SIGNIN_SPEC = DIGESTS = None
    LOAD_ERROR = type(_error).__name__

# Transport: routes are data; one explicit-phase connection per request, never a redirect.
_A2_KEYS = ("type", "page_size", "next_page_token")
_A5_KEYS = ("from", "to", "recording_source_type", "page_size", "next_page_token")
READ_ROUTES = {"T1": ("POST", TOKEN_HOST, "/oauth/token", ())}
READ_ROUTES["T2"] = ("POST", TOKEN_HOST, "/oauth/token", ())
READ_ROUTES["A1"] = ("GET", API_HOST, "/v2/users/{user}", ())
READ_ROUTES["A2"] = ("GET", API_HOST, "/v2/users/{user}/meetings", _A2_KEYS)
READ_ROUTES["A3"] = ("GET", API_HOST, "/v2/meetings/{meetingId}", ())
READ_ROUTES["A4"] = ("GET", API_HOST, "/v2/past_meetings/{meetingId}/instances", ())
READ_ROUTES["A5"] = ("GET", API_HOST, "/v2/users/{user}/recordings", _A5_KEYS)
READ_ROUTES["A6"] = ("GET", API_HOST, "/v2/meetings/{meetingUUID}/recordings", ())
_SEGMENT, _DIGITS = re.compile("[A-Za-z0-9%._~-]{1,256}"), re.compile("[0-9]{1,16}")
Reply = collections.namedtuple("Reply", "status headers body")


def tls_context():
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    return context


def open_connection(host, timeout):
    """Verified TLS 1.2 or later; http.client reads no proxy, follows no redirect, keeps no cookie."""
    return http.client.HTTPSConnection(host, 443, timeout=timeout, context=tls_context())


def _read_body(ctx, response, head, limit, strict):
    """A body in chunks under the deadline; a bad strict body refuses the reply, others are None."""
    try:
        encodings, lengths = head.get("content-encoding", []), head.get("content-length", [])
        bad = any(value.strip().lower() != "identity" for value in encodings) or len(lengths) > 1
        bad = bad or (lengths and not _DIGITS.fullmatch(lengths[0].strip()))
        if bad or (lengths and int(lengths[0]) > limit):
            raise Failure("bad_response", sent=True)
        chunks = []
        while True:
            if ctx.clock() > ctx.deadline:
                raise Failure("deadline_exceeded", sent=None)
            try:
                chunk = response.read1(READ_CHUNK)
            except (OSError, http.client.HTTPException, ValueError):
                raise Failure("network_error", sent=None) from None
            if not chunk:
                return b"".join(chunks)
            chunks.append(chunk)
            if sum(map(len, chunks)) > limit:
                raise Failure("bad_response", sent=True)
    except Failure:
        if strict:
            raise
        return None


def _target(route, values, query, data, headers):
    """The request target of one route of the table, or None when anything departs from it."""
    method, _, path, keys = route
    for key, segment in (values or {}).items():
        path = path.replace("{" + key + "}", segment) if _SEGMENT.fullmatch(segment) else "{"
    names = [key for key, _ in query]
    bad = "{" in path or names != [key for key in keys if key in names]
    bad = bad or (method == "GET") != (data is None) or len(data or b"") > MAX_BODY
    if bad or not all(all(32 <= ord(c) <= 126 for c in value) for value in headers.values()):
        return None
    quoted = urllib.parse.urlencode(query, quote_via=urllib.parse.quote)
    return path + ("?" + quoted if query else "")


def exchange(ctx, routes, name, values, query, data, headers, success, limit, strict=True):
    """One request of the caller's route table; a connect() failure proves nothing was sent."""
    route = routes.get(name)
    target = None if route is None else _target(route, values, query, data, headers)
    if target is None or len(ctx.calls) >= MAX_REQUESTS:
        raise Failure("request_refused", sent=False)
    remaining = ctx.deadline - ctx.clock()
    if remaining < MIN_SECONDS:
        raise Failure("deadline_exceeded", sent=False)
    method, host, template, _ = route
    call = {"endpoint": method + " " + template.replace("/v2/", "/", 1), "status": None}
    if host == TOKEN_HOST:
        call["grant"] = dict(urllib.parse.parse_qsl(data.decode("ascii")))["grant_type"]
    ctx.calls.append(call)
    link = ctx.connection(host, min(SOCKET_TIMEOUT, remaining))
    try:
        try:
            link.connect()
        except ssl.SSLCertVerificationError:
            raise Failure("tls_failed", sent=False) from None
        except (OSError, http.client.HTTPException, ValueError):
            raise Failure("network_error", sent=False) from None
        try:
            link.request(method, target, body=data, headers=headers)
            response = link.getresponse()
        except (OSError, http.client.HTTPException, ValueError):
            raise Failure("network_error", sent=None) from None
        status, head = response.status if type(response.status) is int else 0, {}
        for key, value in response.headers.items():
            head.setdefault(str(key).lower(), []).append(str(value))
        call["status"], good = status, status in success
        body = _read_body(ctx, response, head, limit if good else MAX_ERROR_BODY, good and strict)
        return Reply(status, head, body)
    finally:
        with contextlib.suppress(Exception):
            link.close()


def reply_object(raw):
    """A strict JSON object without Zoom's error envelope."""
    try:
        value = MODEL.strict_json(raw)
    except (ValueError, UnicodeError, AttributeError):
        raise Failure("bad_response", sent=True) from None
    if not isinstance(value, dict) or "code" in value:
        raise Failure("bad_response", sent=True)
    return value


def reply_failure(ctx, reply, token=False):
    """The Failure of a reply other than its success status (commands.md, Exit codes)."""
    zoom_code, oauth = MODEL.error_body(reply.body, token)
    code, extra = MODEL.api_error(reply.status, zoom_code), {"http_status": reply.status}
    if code == "bad_response":
        return Failure(code, sent=True)
    extra["zoom_code"] = zoom_code
    if code == "rate_limited":
        seconds, kind = MODEL.rate_limit(reply.headers, ctx.wall())
        extra.update({"retry_after_seconds": seconds} if seconds is not None else {})
        extra.update({"limit_type": kind} if kind is not None else {})
    if token and 400 <= reply.status < 500 and reply.status != 429:
        code = "credentials_refused"
        extra.update({"oauth_error": oauth} if oauth else {})
    return Failure(code, sent=True, **extra)


def api_headers(ctx, body=False):
    headers = {"Authorization": "Bearer " + ctx.token, "Accept": JSON_TYPE}
    headers.update({"Accept-Encoding": "identity", "User-Agent": USER_AGENT})
    return dict(headers, **({"Content-Type": JSON_TYPE} if body else {}))


def api(ctx, name, values=None, query=(), routes=None):
    """One GET of the fixed set; the 200 reply's strict JSON object."""
    headers, routes = api_headers(ctx), routes or READ_ROUTES
    reply = exchange(ctx, routes, name, values, query, None, headers, (200,), MAX_RESPONSE)
    if reply.status != 200:
        raise reply_failure(ctx, reply)
    return reply_object(reply.body)


def projected(function, *arguments):
    try:
        return function(*arguments)
    except (ValueError, TypeError, KeyError, AttributeError, IndexError):
        raise Failure("bad_response", sent=True) from None


# Tokens: a fresh token per command, never stored (ND11). Route B mints, route A refreshes.
def token_post(ctx, routes, name, form, basic=None):
    headers = {"Content-Type": FORM_TYPE, "Accept": JSON_TYPE, "Accept-Encoding": "identity"}
    headers["User-Agent"] = USER_AGENT
    headers.update({"Authorization": "Basic " + basic} if basic else {})
    data = urllib.parse.urlencode(form).encode("ascii")
    return exchange(ctx, routes, name, None, (), data, headers, (200,), MAX_TOKEN_REPLY)


def token_checks(raw, needs_refresh):
    """The checked token reply: bearer, 60 to 7,200 s, bounded token, scope and api_url."""
    value = reply_object(raw)
    kind, lifetime, scope = (value.get(key) for key in ("token_type", "expires_in", "scope"))
    url = value.get("api_url")
    good = isinstance(kind, str) and kind.lower() == "bearer" and type(lifetime) is int
    good = good and MIN_TOKEN_SECONDS <= lifetime <= MAX_TOKEN_SECONDS
    good = good and MODEL.printable(value.get("access_token"), MAX_TOKEN)
    good = good and isinstance(scope, str) and len(scope) <= MAX_SCOPE_TEXT
    good = good and (url is None or (isinstance(url, str) and len(url) <= MAX_API_URL))
    present = "refresh_token" in value
    fresh = MODEL.printable(value["refresh_token"], MAX_TOKEN) if present else not needs_refresh
    good = good and fresh
    if not good:
        raise Failure("bad_response", sent=True)
    return value


def mint(ctx, credential, routes):
    """Route B: one account_credentials token; the secret goes only to zoom.us."""
    pair = base64.b64encode((credential.client_id + ":" + credential.secret).encode("ascii"))
    form = (("grant_type", "account_credentials"), ("account_id", credential.account_id))
    reply = token_post(ctx, routes, "T1", form, pair.decode("ascii"))
    if reply.status != 200:
        raise reply_failure(ctx, reply, token=True)
    return token_checks(reply.body, False)


def refresh(ctx, folder, app, routes, on_limit=None):
    """Route A: the rotation of 4.7; any doubt ends in signin_required, never in a retry."""
    ctx.closers.append(STORE.lock(folder, app + ".lock", "credential_unsafe"))
    credential = STORE.load_credential(folder, app)
    old = hashlib.sha256(credential.secret.encode("ascii")).hexdigest()
    marker = STORE.pending(folder, app)
    if marker in ("", old):
        raise Failure("signin_required")
    if marker is not None:
        STORE.clear_pending(folder, app)
    if ctx.deadline - ctx.clock() < MIN_SECONDS:
        raise Failure("deadline_exceeded")
    STORE.mark_pending(folder, app, old, MODEL.utc_text(ctx.wall()))
    form = (("grant_type", "refresh_token"), ("refresh_token", credential.secret))
    try:
        reply = token_post(ctx, routes, "T1", form + (("client_id", credential.client_id),))
    except Failure as failure:
        if failure.sent is False:
            STORE.clear_pending(folder, app)
            raise
        raise Failure("refresh_interrupted") from None
    if reply.status == 429 and on_limit is not None:
        on_limit(reply)
    if 400 <= reply.status < 500 and reply.status != 429:
        raise Failure("refresh_refused", **reply_failure(ctx, reply, token=True).extra)
    try:
        value = token_checks(reply.body, False) if reply.status == 200 else None
    except Failure:
        value = None
    if value is None:
        raise Failure("refresh_interrupted")
    new = value.get("refresh_token", credential.secret)
    if new == credential.secret:
        STORE.clear_pending(folder, app)
        return credential, value, False
    saved = {"account_id": credential.account_id, "client_id": credential.client_id}
    STORE.save_credential(folder, app, dict(saved, refresh_token=new, user_id=credential.user_id))
    return credential, value, True


Session = collections.namedtuple("Session", "route host account pmi shown scopes token rotated")


def identify(ctx, credential, routes):
    """A1 first, as the identity-first rule: the reply must be the pinned account and host."""
    pin = credential.host_user
    pinned = "sign_in" if credential.route == "user" else "email" if "@" in pin else "id"
    user = "me" if credential.route == "user" else urllib.parse.quote(pin, safe="")
    shown, private = projected(MODEL.user, api(ctx, "A1", {"user": user}, routes=routes), pinned)
    if private["account_id"] != credential.account_id:
        raise Failure("account_mismatch")
    if pinned == "email":
        same = MODEL.ascii_lower(private["email"] or "") == MODEL.ascii_lower(pin)
    else:
        same = private["id"] == (credential.user_id if pinned == "sign_in" else pin)
    if not same:
        raise Failure("host_mismatch")
    return shown, private


def authorize(ctx, app, routes, needed, on_limit=None):
    """T1, the scope allow-list on the token reply's scope string, then A1."""
    folder = STORE.config_folder(ctx.home)
    ctx.closers.append(folder)
    credential = STORE.load_credential(folder, app)
    if credential.route == "user":
        credential, value, rotated = refresh(ctx, folder, app, routes, on_limit)
    else:
        value, rotated = mint(ctx, credential, routes), None
    ctx.token, granted = value["access_token"], MODEL.scope_list(value["scope"])
    problem = MODEL.scope_problem(granted, app, credential.route, needed)
    if problem is not None:
        raise Failure(problem[0], **problem[1])
    shown, private = identify(ctx, credential, routes)
    token = {"lifetime": value["expires_in"], "api_url": value.get("api_url")}
    parts = (private["id"], private["account_id"], private["pmi"], shown, granted, token, rotated)
    return Session(credential.route, *parts)


def open_state(ctx, key, command, value):
    """A --next value's signed state and age, before any network use; A1 checks the rest."""
    try:
        state = MODEL.open_next(key, command, value)
    except (ValueError, UnicodeError, KeyError, TypeError, AttributeError):
        raise Failure("next_invalid") from None
    if ctx.wall() - state["t"] > NEXT_LIFETIME or state["t"] - ctx.wall() > NEXT_SKEW:
        raise Failure("next_expired")
    return state


def command_check(ctx, options, values):
    context, data = tls_context(), {"python": ".".join(map(str, sys.version_info[:3]))}
    data.update(isolated=sys.flags.isolated == 1, no_site=sys.flags.no_site == 1)
    data.update(dont_write_bytecode=sys.dont_write_bytecode is True)
    data.update(utf8_mode=sys.flags.utf8_mode == 1, ssl_library=ssl.OPENSSL_VERSION[:80])
    data["ca_certificates"] = 0
    with contextlib.suppress(ssl.SSLError, OSError, ValueError):
        data["ca_certificates"] = context.cert_store_stats().get("x509_ca", 0)
    data["tls_minimum"] = context.minimum_version.name
    data.update(STORE.statuses(ctx.home))
    code = None if data["read_credential"] == "ok" else data["read_credential"]
    code = "credential_" + code if code in ("missing", "unsafe", "invalid") else code
    code = code or ("key_unsafe" if data["local_key"] == "unsafe" else None)
    code = code or ("state_unsafe" if data["state_folder"] == "unsafe" else None)
    if code is not None:
        raise Failure(code, data=data)
    return ok(ctx, data, untrusted=False)


WHOAMI_COMMANDS = ("meetings", "meeting", "sessions", "recordings", "files", "transcript")
WHOAMI_COMMANDS += ("review-create", "review-update", "reconcile")


def whoami_data(session, app, commands):
    data = {"route": session.route, "app": app, "host": session.shown}
    allowed = {word: MODEL.has_scopes(session.scopes, session.route, word) for word in commands}
    data.update(account_id=session.account, scopes=session.scopes, commands=allowed)
    data.update(token_lifetime_seconds=session.token["lifetime"], refresh_rotated=session.rotated)
    return dict(data, api_url_kind=MODEL.api_url_kind(session.token["api_url"]))


def command_whoami(ctx, options, values):
    session = authorize(ctx, "read", READ_ROUTES, MODEL.needed_scopes("whoami"))
    return ok(ctx, whoami_data(session, "read", WHOAMI_COMMANDS))


def fit(envelope, owner, key, budget):
    """Shorten one list or text from its end until it fits; truncated and cut say so."""
    whole, low, high = owner[key], 0, len(owner[key] or "")
    if len(dump(envelope)) <= budget or not whole:
        return envelope
    while low < high:
        middle = (low + high + 1) // 2
        owner[key] = whole[:middle]
        low, high = (middle, high) if len(dump(envelope)) <= budget else (low, middle - 1)
    owner[key], envelope["truncated"] = whole[:low], True
    if isinstance(whole, str) and key not in owner["cut"]:
        owner["cut"].append(key)
    return envelope


def command_listing(ctx, options, values):
    command, key = ctx.command, STORE.local_key(ctx.home, True, "read")
    state = MODEL.fresh_state(command, options, ctx.wall())
    if "next" in options:
        state = open_state(ctx, key, command, options["next"])
    session = authorize(ctx, "read", READ_ROUTES, MODEL.needed_scopes(command))
    marks = [MODEL.value_digest(key, name, getattr(session, name)) for name in ("account", "host")]
    if "next" in options and [state["r"], state["a"], state["h"]] != [session.route] + marks:
        raise Failure("next_invalid")
    state.update(r=session.route, a=marks[0], h=marks[1])
    planned = min(int(options.get("pages", "1")), MODEL.MAX_PAGE + 1 - state["p"])
    pages, envelope, first, route = [], None, state["p"], "A2" if command == "meetings" else "A5"
    coverage = MODEL.COVERAGE[state["q"].get("type", "recordings")]
    user = "me" if session.route == "user" else session.host  # never the pinned email
    for index in range(planned):
        if index and ctx.deadline - ctx.clock() < MIN_SECONDS:
            envelope["next_status"] = "deadline"
            return envelope
        reply = api(ctx, route, {"user": user}, MODEL.list_query(state))
        rows, token = projected(MODEL.page_rows, state, reply, *session[1:4])
        pages.append(rows)
        following, status, used = MODEL.follow(key, state, token, ctx.wall())
        data = MODEL.listing_data(state, pages, first)
        candidate = ok(ctx, data, coverage, following, status)
        if len(dump(candidate)) + BUDGET_MARGIN > ctx.budget:
            if index == 0:
                candidate.update(next=None, next_status="truncated")
                return fit(candidate, data, "rows", ctx.budget - BUDGET_MARGIN)
            envelope["next_status"] = "budget"
            return envelope
        envelope = candidate
        if following is None:
            return envelope
        state.update(p=state["p"] + 1, z=token, u=used)
    return envelope


def hosted(raw, session):
    if not MODEL.hosted(raw, session.host):
        raise Failure("outside_host", sent=True)
    return raw


def command_meeting(ctx, options, values):
    key = STORE.local_key(ctx.home, True, "read")
    session = authorize(ctx, "read", READ_ROUTES, MODEL.needed_scopes("meeting"))
    raw = hosted(api(ctx, "A3", {"meetingId": options["meeting"]}), session)
    stamp, now = MODEL.meeting_stamp(key, raw), ctx.wall()
    row = projected(MODEL.meeting, raw, options["meeting"], session.pmi, now, stamp)
    envelope, budget = ok(ctx, {"meeting": row}), ctx.budget - BUDGET_MARGIN
    return fit(fit(envelope, row, "agenda", budget), row, "topic", budget)


def command_sessions(ctx, options, values):
    session = authorize(ctx, "read", READ_ROUTES, MODEL.needed_scopes("sessions"))
    hosted(api(ctx, "A3", {"meetingId": options["meeting"]}), session)
    rows, more = projected(MODEL.past_sessions, api(ctx, "A4", {"meetingId": options["meeting"]}))
    data = {"meeting_id": options["meeting"], "sessions": rows, "truncated": more}
    return ok(ctx, data, MODEL.COVERAGE["sessions"])


def recorded(ctx, session, uuid):
    """A6, fresh: the session must name this host; its literal UUID is checked by the caller."""
    return hosted(api(ctx, "A6", {"meetingUUID": projected(MODEL.uuid_path, uuid)}), session)


def command_files(ctx, options, values):
    session = authorize(ctx, "read", READ_ROUTES, MODEL.needed_scopes("files"))
    raw = recorded(ctx, session, options["session"])
    head = projected(MODEL.session, raw, options["session"], MODEL.SESSION_KEYS)
    rows, audio, more = projected(MODEL.files, raw, MAX_TRANSCRIPT)
    data = {"session": head, "files": rows, "participant_audio_files": audio, "truncated": more}
    return fit(ok(ctx, data, MODEL.COVERAGE["files"]), head, "topic", ctx.budget - BUDGET_MARGIN)


def command_transcript(ctx, options, values):
    key, state = STORE.local_key(ctx.home, True, "read"), None
    first, last = values.get("cues", (1, None))
    uuid, identifier, fetch = options.get("session"), options.get("file"), module(FETCH_SPEC)
    if "next" in options:
        state = open_state(ctx, key, "transcript", options["next"])
        uuid, identifier, first = state["s"], state["f"], state["c"]
    session = authorize(ctx, "read", READ_ROUTES, MODEL.needed_scopes("transcript"))
    host = MODEL.value_digest(key, "host", session.host)
    if state is not None and state["h"] != host:
        raise Failure("next_invalid")
    raw, hops = recorded(ctx, session, uuid), []
    head = projected(MODEL.session, raw, uuid, ("uuid", "meeting_id", "topic", "cut", "redacted"))
    left = lambda: ctx.deadline - ctx.clock()  # noqa: E731
    try:
        entry, size = fetch.transcript_file(raw, identifier)
        try:
            url, ways = entry["download_url"], (ctx.resolver, ctx.injected, hops)
            body = fetch.fetch(url, ctx.token, USER_AGENT, left, *ways)
        finally:
            ctx.calls.extend({"endpoint": "GET download", "host": h, "status": s} for h, s in hops)
        again = fetch.transcript_file(recorded(ctx, session, uuid), identifier)[0]
    except fetch.Refused as refused:
        raise Failure(refused.code, **refused.extra()) from None
    digest = MODEL.sha256(body)
    fields = ("file_size", "status", "recording_start", "recording_end")
    if any(again.get(f) != entry.get(f) for f in fields) or (state and state["b"] != digest):
        raise Failure("source_changed")
    try:
        parsed = MODEL.parse_vtt(body)
    except (ValueError, UnicodeError):
        raise Failure("vtt_invalid") from None
    cues, hosts = parsed["cues"], [h for h, _ in hops]
    data = {"session": head, "file": {"id": identifier, "bytes": len(body), "sha256": digest}}
    data["file"].update(metadata_size=size, size_matches=size == len(body))
    data.update(download={"hosts": hosts, "redirects": len(hosts) - 1}, cues=[])
    data.update(window={"first": None, "last": None}, total_cues=len(cues))
    data.update(skipped_blocks=parsed["skipped"], parse_truncated=parsed["truncated"])
    envelope = ok(ctx, dict(data, notice=MODEL.NOTICE), MODEL.COVERAGE["transcript"])
    printed, shown = envelope["data"]["cues"], first
    last = min(len(cues), first + MODEL.MAX_WINDOW - 1 if last is None else last)
    for number in range(first, last + 1):
        printed.append(MODEL.cue_row(number, cues[number - 1]))
        if len(dump(envelope)) > ctx.budget - 500 and len(printed) > 1:
            printed.pop()
            break
        shown = number + 1
    if printed:
        envelope["data"]["window"] = {"first": printed[0]["n"], "last": printed[-1]["n"]}
    if shown <= len(cues):
        ahead = {"v": 1, "k": "transcript", "h": host, "s": uuid, "f": identifier, "b": digest}
        value = MODEL.sign_next(key, "transcript-w", dict(ahead, c=shown, t=int(ctx.wall())))
        status = "too_long" if len("--next=" + value) > MODEL.MAX_NEXT_ARGUMENT else "more"
        envelope["next"] = None if status == "too_long" else value
        envelope["next_status"] = "budget" if status == "more" and shown <= last else status
    return envelope


def user_only(ctx):
    """The terminal-only words: terminals, PWD naming the real folder, no turn workspace."""
    moved = not same_folder(ctx.named, ctx.cwd)
    if moved or in_workspace(ctx.cwd, ctx.script) or not ctx.terminal():
        raise Failure("terminal_required")


def turn(ctx):
    """The turn-folder rule of the reviews and writes; returns the turn id."""
    value = turn_of(ctx.cwd, ctx.script, ctx.program.name)
    if value is None or not same_folder(ctx.named, ctx.cwd):
        raise Failure("bad_cwd")
    return value


_KIT = "model store failure routes deadline printable token_post reply_failure token_checks api"
SignIn = collections.namedtuple("SignIn", _KIT + " projected")


def sign_in(ctx, app):
    """The user's own sign-in of one app (4.3), run by zoom_signin.py with this script's kit."""
    user_only(ctx)
    folder = STORE.config_folder(ctx.home)
    ctx.closers += [folder, STORE.lock(folder, app + ".lock", "credential_unsafe")]
    signin = module(SIGNIN_SPEC)
    parts = (MODEL, STORE, Failure, READ_ROUTES, COMMAND_DEADLINE, MODEL.printable, token_post)
    kit = SignIn(*parts, reply_failure, token_checks, api, projected)
    try:
        granted = signin.sign_in(ctx, app, folder, kit)
    except signin.Refused as refused:
        raise Failure(refused.code) from None
    data = {"credential": "saved", "route": "user", "app": app, "scopes": granted}
    return ok(ctx, data, untrusted=False)


HANDLERS = {"check": command_check, "whoami": command_whoami, "meeting": command_meeting}
HANDLERS.update(sessions=command_sessions, files=command_files, transcript=command_transcript)
HANDLERS.update({"sign-in": lambda ctx, options, values: sign_in(ctx, "read")})
HANDLERS.update(meetings=command_listing, recordings=command_listing)
REST_PROGRAM = Program(NAME, FORMS, HANDLERS, (), USER_ONLY, {"pages": PAGING})

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME")))
