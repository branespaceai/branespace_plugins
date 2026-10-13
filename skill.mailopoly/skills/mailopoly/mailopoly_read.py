"""Reads and the shared runtime of the Branespace mailopoly skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B mailopoly_read.py COMMAND --name=value ... (commands.md). It
contacts only https://fastapi.prod.aws.mailopoly.com on fixed routes, opens one MCP session per
command, calls at most one tool the user activated as read, keeps no Mailopoly content and never
retries. sign-in, activate and deactivate run only in the user's own terminal.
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

VERSION, SCHEMA, NAME = "0.1.0", "branespace.skill.mailopoly.result.v1", "mailopoly_read.py"
WORKSPACES = "agent-session-workspaces"
SCRIPT_FILES = tuple("mailopoly_" + n + ".py" for n in "admit draft model read review".split())
SCRIPT_FILES += tuple("mailopoly_" + n + ".py" for n in "schema signin store wire".split())
STDOUT_BUDGET, BUDGET_MARGIN, COMMAND_DEADLINE, MIN_REFRESH, USE_MARGIN = 65536, 32, 90, 20, 60
MIN_CALL, MAX_REASONS, TITLE_CAP, PREVIEW_CAP, SERVER_CAP = 30, 20, 80, 240, 64
DESCRIPTION_CAP, SCHEMA_CAP = 6000, 300
MAX_REQUESTS = {"sign-in": 12, "reconcile": 8}
# OpenSSL and the dynamic loader read these despite -I; a run refuses when any is set.
REFUSED_NAMES = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
REFUSED_NAMES += ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR")
REFUSED_PREFIXES = ("LD_", "DYLD_")

# Each error code has one exit code and one fixed message (commands.md, Exit codes).
_EXIT_TABLE = """
1 bad_reply request_refused protocol_error protocol_unsupported catalog_invalid output_too_large
1 token_too_short internal_error
2 bad_prefix unexpected_environment unsupported_platform bad_arguments bad_cwd terminal_required
2 input_invalid stale confirm_mismatch catalog_changed
3 credential_missing credential_unsafe credential_invalid registration_missing signin_required
3 refresh_interrupted credential_not_saved port_busy key_missing key_unsafe state_unsafe busy
3 not_activated wrong_category descriptor_changed tool_refused receipt_unreadable
3 receipt_not_writable review_missing review_expired review_same_turn duplicate repeat_mismatch
3 unknown_receipt
4 unauthorized token_rejected refresh_refused signin_refused registration_refused
4 metadata_changed scope_excess scope_missing forbidden credential_reflected
5 outcome_unknown accepted_unverified receipt_not_finalized
6 tool_missing tool_unknown
7 rate_limited cooldown_active daily_cap_reached
8 network_error address_refused tls_failed deadline_exceeded mailopoly_unavailable
8 session_expired reply_lost registration_interrupted
9 rpc_error result_invalid
10 not_sent
11 calls_blocked
"""
EXITS = {c: int(r.split()[0]) for r in _EXIT_TABLE.strip().split("\n") for c in r.split()[1:]}
MESSAGES = {
    "bad_reply": "Mailopoly sent a reply this script does not accept; nothing of it was kept.",
    "request_refused": "Mailopoly refused the request as malformed, or it is outside the fixed set.",
    "protocol_error": "The MCP exchange broke a protocol rule; no tool was called.",
    "protocol_unsupported": "Mailopoly answered with an MCP version this script does not support.",
    "catalog_invalid": "Mailopoly's tool list breaks a bound or rule; no tool was called.",
    "output_too_large": "The result does not fit the output limit.",
    "token_too_short": "Mailopoly's access token lives too short for one command; it was not used.",
    "internal_error": "Unexpected internal error.",
    "bad_prefix": "Run only as /usr/bin/python3 -I -S -B SCRIPT, Python 3.9 or later.",
    "unexpected_environment": "A refused variable is set, or HOME is not the account home.",
    "unsupported_platform": "This script runs only on POSIX systems, such as macOS or Linux.",
    "bad_arguments": "Not a documented form or value; give each option once as --name=value.",
    "bad_cwd": "Run only from this turn's work folder with this turn's own script copy.",
    "terminal_required": "This runs only in the user's own terminal, never in a turn folder.",
    "input_invalid": "The answer typed in the terminal was not accepted; nothing was saved.",
    "stale": "The tool or the sign-in changed since the review; review the draft again.",
    "confirm_mismatch": "The confirmation code does not fit this exact draft.",
    "catalog_changed": "Mailopoly announced a changed tool list; no tool was called.",
    "credential_missing": "The sign-in folder or file is missing; see setup.md.",
    "credential_unsafe": "A sign-in file or folder is a link, not private or unusable.",
    "credential_invalid": "The sign-in file does not hold one accepted sign-in.",
    "registration_missing": "No client registration is saved; the user signs in first.",
    "signin_required": "An earlier refresh may have reached Mailopoly; the user signs in again.",
    "refresh_interrupted": "The refresh may have reached Mailopoly; a new sign-in is needed.",
    "credential_not_saved": "The new token was not saved; the user signs in again.",
    "port_busy": "The sign-in port 41735 is in use on this computer; nothing was sent.",
    "key_missing": "local.key does not exist yet; review the draft first.",
    "key_unsafe": "local.key is a link, not private or not 64 hex digits.",
    "state_unsafe": "The state folder or a file in it is a link, not private or unreadable.",
    "busy": "Another command of this skill holds the lock; try again later.",
    "not_activated": "This tool is not activated; only the user activates tools, in a terminal.",
    "wrong_category": "This tool is activated for another kind of command.",
    "descriptor_changed": "Mailopoly changed this tool since it was activated; the user activates it again.",
    "tool_refused": "This tool now meets the refusal list; it was not called.",
    "receipt_unreadable": "A receipt or review record cannot be read.",
    "receipt_not_writable": "The draft receipt could not be saved; nothing was sent.",
    "review_missing": "No review fits this exact draft under the current key and sign-in.",
    "review_expired": "The review has expired; review the draft again.",
    "review_same_turn": "The review is not from an earlier turn; save the draft in a later turn.",
    "duplicate": "This exact draft exists already; tell the user, never repeat it.",
    "repeat_mismatch": "--repeat-of must name the newest attempt of this draft, as its review did.",
    "unknown_receipt": "No receipt with this ID here, or it needs no resolution.",
    "unauthorized": "Mailopoly refused a freshly refreshed token.",
    "token_rejected": "Mailopoly refused the saved access token; the next command refreshes it.",
    "refresh_refused": "Mailopoly refused the refresh token; the user signs in again.",
    "signin_refused": "The sign-in was refused or did not complete; no token was saved.",
    "registration_refused": "Mailopoly refused the client registration; nothing was saved.",
    "metadata_changed": "Mailopoly's sign-in metadata differs from the pinned values; nothing was sent.",
    "scope_excess": "The token holds scopes beyond read and write; it is not used.",
    "scope_missing": "The token lacks a scope this command needs.",
    "forbidden": "Mailopoly denied this request.",
    "credential_reflected": (
        "A Mailopoly reply held this sign-in's token or session ID; nothing of it was printed."
        " Revoke the connection in Mailopoly and sign in again."
    ),
    "outcome_unknown": "The draft may have been saved; never repeat it; every tool call is now blocked.",
    "accepted_unverified": "Mailopoly answered without a checkable result; every tool call is now blocked.",
    "receipt_not_finalized": "Mailopoly answered; the receipt was not finalized; every tool call is now blocked.",
    "tool_missing": "The activated tool is no longer in Mailopoly's tool list.",
    "tool_unknown": "Mailopoly has no tool with this name.",
    "rate_limited": "Mailopoly's rate limit was reached; no retry was made.",
    "cooldown_active": "Drafts pause after a rate limit.",
    "daily_cap_reached": "The skill's daily draft cap was reached.",
    "network_error": "The network request failed; no retry was made.",
    "address_refused": "Mailopoly's name resolved to an address that is not public; nothing was sent.",
    "tls_failed": "The certificate check of the connection failed; no retry was made.",
    "deadline_exceeded": "The command ran out of time; no retry was made.",
    "mailopoly_unavailable": "Mailopoly sent a redirect or a server error; no retry was made.",
    "session_expired": "Mailopoly ended the MCP session; no retry was made.",
    "reply_lost": "The reply ended before its answer; the call may have run; no retry was made.",
    "registration_interrupted": "The registration may have reached Mailopoly; nothing was saved.",
    "rpc_error": "Mailopoly answered the read with a protocol error; its text is not kept.",
    "result_invalid": "The read's result is not a tool result this script accepts.",
    "not_sent": "The draft never left this computer; nothing changed in Mailopoly.",
    "calls_blocked": "An unresolved draft blocks every tool call.",
}
ERRORS = {code: (EXITS[code], message) for code, message in MESSAGES.items()}

# Command word: its documented option sequences, in order. The tests import this table.
FORMS = {"check": ((),), "tools": ((),), "describe": (("tool",),), "read": (("tool", "args"),)}
FORMS.update({"sign-in": ((),), "activate": (("tool", "category"),), "deactivate": (("tool",),)})
USER_ONLY = ("sign-in", "activate", "deactivate")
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


def ok(ctx, data, coverage=None, untrusted=True):
    envelope = dict(schema=SCHEMA, command=ctx.command, status="ok", exit=0, calls=ctx.calls)
    return dict(envelope, untrusted=untrusted, data=data, coverage=coverage, truncated=False)


def _misplaced(shape, forms):
    """The first option that departs from every documented form, or the first one missing."""
    for index, name in enumerate(shape + (None,)):
        if all(form[index : index + 1] != (name,) for form in forms):
            return name or next((form[index] for form in forms if len(form) > index), None)


def parse(argv, program):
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
    for name, value in options.items():
        try:
            values[name] = MODEL.option_value(command, name, value)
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
    if name is not None:
        return Failure(
            "unexpected_environment", variable=name if _VARIABLE.fullmatch(name) else None
        )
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
        self.connection, self.listener = hooks.get("connection"), hooks.get("listener")
        self.terminal = hooks.get("terminal") or terminal_ok
        self.say = hooks.get("say") or (lambda text: print(text, file=sys.stderr, flush=True))
        self.ask = hooks.get("ask") or terminal_ask
        self.cwd, self.stop = hooks.get("cwd") or current_folder(), hooks.get("stop") or bool
        self.named = hooks["pwd"] if "pwd" in hooks else hooks.get("cwd") or os.environ.get("PWD")
        self.script = hooks.get("script") or os.path.join(FOLDER, program.name)
        self.calls, self.closers, self.state, self.secrets = [], [], None, []
        self.session = self.on_failure = None
        self.model, self.max_requests = MODEL, MAX_REQUESTS.get(command, 10)
        self.deadline = self.clock() + COMMAND_DEADLINE

    def end_session(self):
        """DELETE this command's session once; its result never changes the command's."""
        if self.session is not None:
            with contextlib.suppress(Exception):
                self.session.delete()
        return self.session.closed if self.session is not None else "skipped"

    def close(self):
        if self.state is not None:
            self.state.close()
        STORE.close(*self.closers)


def convert(exc):
    """The Failure of any exception: a known code keeps its extras; anything else is
    internal_error with its class name."""
    if isinstance(exc, Failure):
        return exc
    if STORE is not None and isinstance(exc, STORE.Refused) and exc.code in ERRORS:
        return Failure(exc.code, **exc.extra)
    if WIRE is not None and isinstance(exc, WIRE.Fault) and exc.code in ERRORS:
        return Failure(exc.code, sent=exc.sent, **exc.extra)
    return Failure("internal_error", type=type(exc).__name__[:64])


def withheld(ctx, failure):
    """7.12 on a failure path too: a reply body this command read that holds one of its
    credentials makes the error credential_reflected, keeping a draft's receipt and a read's note."""
    raws = ctx.session.raw if ctx.session is not None else []
    if failure.code == "credential_reflected" or not raws:
        return failure
    try:
        reflect(ctx, raws)
    except Failure as found:
        keep = {k: v for k, v in failure.extra.items() if k in ("receipt", "receipt_state", "note")}
        if "receipt" in keep and "receipt_state" not in keep:
            final = failure.code in ("not_sent", "outcome_unknown", "accepted_unverified")
            keep["receipt_state"] = failure.code if final else "dispatching"
        return Failure(found.code, **dict(found.extra, **keep))
    return failure


def run(argv, out=None, program=None, refusal=None, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    program = READ_PROGRAM if program is None else program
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
        command, options, values = parse(argv, program)
        claimed = 64 if command == "draft" else 0
        ctx = _Context(program, command, out, STDOUT_BUDGET - len(event) - 2 - claimed, hooks)
        code, text = 0, dump(program.handlers[command](ctx, options, values))
        if len(text) > ctx.budget:
            raise Failure("output_too_large")
        reflect(ctx, [event, text], lines=True)
    except Exception as exc:
        failure = convert(exc)
        if ctx is not None:
            ctx.end_session()
            if ctx.on_failure is not None:
                failure = ctx.on_failure(failure)
            failure = withheld(ctx, failure)
        code, envelope = _error_envelope(command, ctx.calls if ctx else [], failure)
        text = dump(envelope)
    finally:
        if ctx is not None:
            ctx.close()
    print(text, file=out, flush=True)
    return code


# A real run refuses here, before any import below can load OpenSSL; mailopoly_review.py and
# mailopoly_draft.py set PROGRAM on this module before they load it, to pass the same check first.
PROGRAM = globals().get("PROGRAM")
if __name__ == "__main__" or PROGRAM is not None:
    _PLACE = PROGRAM if PROGRAM is not None else (NAME, tuple(FORMS), (), USER_ONLY)
    _SCRIPT = os.path.abspath(sys.argv[0])
    _CWD, _NAMED = current_folder(), os.environ.get("PWD")
    _REFUSAL = self_check(sys.argv[1:], _PLACE, _CWD, _SCRIPT, terminal_ok, _NAMED)
    if _REFUSAL is not None:
        sys.exit(refuse(sys.argv[1:], _PLACE[1], _REFUSAL))

import hashlib  # noqa: E402
import importlib.util  # noqa: E402
import ssl  # noqa: E402

FOLDER = os.path.dirname(os.path.abspath(__file__))


def module(spec):
    """Run one module of this skill from its explicit path, never through the import path."""
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def _load(folder):
    """The model, admit, schema, store and wire modules, the sign-in spec, and all nine SHA-256."""
    locate = importlib.util.spec_from_file_location
    specs = {name: locate(name[:-3], os.path.join(folder, name)) for name in SCRIPT_FILES}
    read = specs["mailopoly_model.py"].loader.get_data
    digests = {name: hashlib.sha256(read(specs[name].origin)).hexdigest() for name in specs}
    names = ["mailopoly_" + name + ".py" for name in "model admit schema store wire".split()]
    loaded = [module(specs[name]) for name in names]
    return (*loaded, specs["mailopoly_signin.py"], digests)


try:
    MODEL, ADMIT, SCHEMAS, STORE, WIRE, SIGNIN_SPEC, DIGESTS = _load(FOLDER)
    LOAD_ERROR = None
except Exception as _error:
    MODEL = ADMIT = SCHEMAS = STORE = WIRE = SIGNIN_SPEC = DIGESTS = None
    LOAD_ERROR = type(_error).__name__

READ_ROUTES = WIRE.table("M1", "M2", "T1", calls=("read",)) if WIRE is not None else None
Token = collections.namedtuple("Token", "access record cached refreshed rotated expires_at")
Tool = collections.namedtuple("Tool", "descriptor schema output output_schema")


def reflect(ctx, blobs, lines=False):
    """credential_reflected when a reply or an output line holds this command's access token,
    refresh token or session ID, or an output line any 16-character piece of one; the marker then
    makes the next command need a sign-in (7.12)."""
    name = MODEL.reflected(blobs, ctx.secrets)
    name = MODEL.windowed(blobs, ctx.secrets) if name is None and lines else name
    if name is not None:
        written = STORE.reflected_marker(ctx.home, MODEL.utc_text(ctx.wall()))
        raise Failure("credential_reflected", credential=name, marker_written=written)


def deadline_check(ctx):
    def check():
        if ctx.clock() > ctx.deadline:
            raise Failure("deadline_exceeded")

    return check


def sign_in_files(ctx):
    """client.json and token.json, checked, without the lock."""
    folder = STORE.config_folder(ctx.home)
    try:
        client = STORE.load_client(folder, WIRE.ISSUER, WIRE.REDIRECT)
        return client, STORE.load_token(folder, client["client_id"])
    finally:
        STORE.close(folder)


def need_scope(record, scope):
    if scope not in record["scopes"]:
        raise Failure("scope_missing", scope=scope)


def usable(ctx, expires_at):
    """The use rule: a token outlives the command's deadline by at least 60 seconds."""
    deadline = ctx.wall() + (ctx.deadline - ctx.clock())
    return expires_at is not None and expires_at >= deadline + USE_MARGIN


def token_step(ctx, routes, on_limit=None):
    """4.9: the cached token while the use rule holds, else one refresh after a durable marker;
    the lock is released before the session starts."""
    folder = STORE.config_folder(ctx.home)
    ctx.closers.append(folder)
    held = STORE.lock(folder, "token.lock", "credential_unsafe")
    try:
        client = STORE.load_client(folder, WIRE.ISSUER, WIRE.REDIRECT)
        record = STORE.load_token(folder, client["client_id"])
        ctx.secrets.append(("refresh_token", record["refresh_token"]))
        old, marker = STORE.digest(record["refresh_token"]), STORE.pending(folder)
        if marker is not None and marker[0] in ("", old):
            raise Failure("signin_required")
        if marker is not None:
            STORE.clear_pending(folder)
        if record["access_token"] is not None and usable(ctx, record["expires_at"]):
            ctx.secrets.append(("access_token", record["access_token"]))
            return Token(record["access_token"], record, True, False, None, record["expires_at"])
        return _refresh(ctx, routes, folder, client, record, old, on_limit)
    finally:
        STORE.close(held)


def cached_token(ctx):
    """reconcile's token: the cached access token only, while the use rule holds and no marker
    stands; never refreshed, never cleared, no lock taken and nothing written (ND32)."""
    try:
        record = sign_in_files(ctx)[1]
        folder = STORE.config_folder(ctx.home)
        try:
            marker = STORE.pending(folder)
        finally:
            STORE.close(folder)
    except STORE.Refused:
        return None
    access = record["access_token"]
    if marker is not None or access is None or not usable(ctx, record["expires_at"]):
        return None
    ctx.secrets += [("refresh_token", record["refresh_token"]), ("access_token", access)]
    return Token(record["access_token"], record, True, False, None, record["expires_at"])


def _refresh(ctx, routes, folder, client, record, old, on_limit):
    if ctx.deadline - ctx.clock() < MIN_REFRESH:
        raise Failure("deadline_exceeded", sent=False)
    STORE.mark_pending(folder, old, MODEL.utc_text(ctx.wall()))
    form = (("grant_type", "refresh_token"), ("refresh_token", record["refresh_token"]))
    form += (("client_id", client["client_id"]), ("resource", WIRE.RESOURCE))
    try:
        reply = WIRE.token_post(ctx, routes, "T1", form)
    except WIRE.Fault as fault:
        if fault.sent is False:
            STORE.clear_pending(folder)
            raise
        raise Failure("refresh_interrupted") from None
    if reply.status == 429 and on_limit is not None:
        on_limit(reply)
    error = WIRE.oauth_error(ctx, reply) if reply.status in (400, 401) else None
    if error is not None:
        raise Failure("refresh_refused", oauth_error=error, http_status=reply.status)
    if reply.status != 200:
        raise Failure("refresh_interrupted")
    value = WIRE.token_reply(ctx, reply, False)
    fresh, lifetime = value["refresh_token"] or record["refresh_token"], value["expires_in"]
    ctx.secrets += [("access_token", value["access_token"]), ("refresh_token", fresh)]
    expires = int(ctx.wall()) + lifetime if lifetime is not None else None
    saved = dict(record, refresh_token=fresh, expires_at=expires)
    saved["access_token"] = value["access_token"] if lifetime is not None else None
    if value["scopes"] is not None:
        saved.update(scopes=value["scopes"], scope_source="granted", send_unticked=None)
    STORE.save_token(folder, saved)
    if lifetime is not None and not usable(ctx, expires):
        raise Failure("token_too_short")
    rotated = fresh != record["refresh_token"]
    return Token(value["access_token"], saved, False, True, rotated, expires)


def token_block(ctx, token):
    left = None if token.expires_at is None else max(0, int(token.expires_at - ctx.wall()))
    record = token.record
    block = {"scopes": record["scopes"], "scope_source": record["scope_source"]}
    return dict(block, refreshed=token.refreshed, rotated=token.rotated, expires_in_seconds=left)


def _clear_cache(ctx, token):
    """After a 401 to a cached token (4.9 step 10): cleared only under the lock, after a re-read."""
    try:
        folder = STORE.config_folder(ctx.home)
    except STORE.Refused:
        return False
    try:
        held = STORE.lock(folder, "token.lock", "credential_unsafe")
    except STORE.Refused:
        STORE.close(folder)
        return False
    try:
        client = STORE.load_client(folder, WIRE.ISSUER, WIRE.REDIRECT)
        return STORE.clear_cache(folder, client["client_id"], STORE.digest(token.access))
    except STORE.Refused:
        return False
    finally:
        STORE.close(held, folder)


def open_session(ctx, routes, token):
    """initialize and initialized; a 401 to a cached token clears the cache (token_rejected)."""
    ctx.session = WIRE.Session(ctx, routes, token.access, token.cached)
    try:
        ctx.session.initialize()
    except WIRE.Fault as fault:
        if fault.code != "token_rejected":
            raise
        cleared = _clear_cache(ctx, token)
        raise Failure("token_rejected", http_status=401, cache_cleared=cleared) from None
    return ctx.session


def parse_tool(raw, position):
    """One descriptor with its input schema admitted (or the reason) and its output schema."""
    found = ADMIT.descriptor(raw, position)
    reasons, schema, output, admitted = list(found.reasons), None, "none", None
    if found.input_schema is not None:
        try:
            schema = SCHEMAS.admit(found.input_schema)
        except SCHEMAS.Unsupported as unsupported:
            reasons.append(unsupported.reason)
    if isinstance(raw, dict) and "outputSchema" in raw:
        try:
            admitted, output = SCHEMAS.admit(raw["outputSchema"]), "supported"
        except SCHEMAS.Unsupported as unsupported:
            output = unsupported.reason
    return Tool(found._replace(reasons=reasons), schema, output, admitted)


def catalog(ctx, session):
    """The full catalog of this command's own session, each tool parsed alone, then the check
    of every reply so far for this command's credentials."""
    tools, pages = session.list_tools()
    reflect(ctx, session.raw)
    return [parse_tool(raw, position) for position, raw in enumerate(tools)], pages


def stored_activations(home):
    """The activation store, read without the lock; {} without a state folder."""
    try:
        state = STORE.open_state(home, False)
    except STORE.Refused as refused:
        if refused.code == "state_missing":
            return {}
        raise
    try:
        return STORE.activations(state)
    finally:
        state.close()


def allowed_keys(arguments, entry):
    if any(key not in entry["keys"] for key in arguments):
        raise Failure("bad_arguments", option="args", rule="key_not_allowed")


def readmit(ctx, session, name, entry, category, requested, arguments):
    """8.7: present, the same hash, admissible now, and the arguments within the schema."""
    tools, _ = catalog(ctx, session)
    found = [tool for tool in tools if tool.descriptor.name == name]
    if not found:
        raise Failure("tool_missing")
    tool = found[0]
    if tool.descriptor.hash != entry["hash"]:
        raise Failure("descriptor_changed")
    state, reasons = ADMIT.admission(tool.descriptor, category, requested, entry["read_only_basis"])
    if state != "ok" or tool.schema is None:
        raise Failure("tool_refused", reasons=(reasons or ["schema_unsupported"])[:MAX_REASONS])
    try:
        SCHEMAS.validate(tool.schema, arguments, deadline_check(ctx))
    except SCHEMAS.Invalid as invalid:
        extra = {"option": "args", "rule": "schema", "keyword": invalid.keyword, "at": invalid.at}
        raise Failure("bad_arguments", **extra) from None
    return tool


def clean(text, cap):
    """Server text for printing: scrubbed, then cut to cap printed characters."""
    scrubbed, changed = MODEL.scrub(text)
    short, cut = MODEL.printed_cut(scrubbed, cap)
    return short, cut, changed


def session_block(ctx, session, full=True):
    block = {"protocol_version": session.version, "closed": ctx.end_session()}
    if not full:
        return block
    name, version = session.server or ("", "")
    block["server"] = {"name": clean(name, SERVER_CAP)[0], "version": clean(version, SERVER_CAP)[0]}
    block["capabilities"] = [clean(key, SERVER_CAP)[0] for key in session.capabilities]
    block["session_id"] = session.session_id is not None
    return dict(block, instructions_chars=session.instructions)


def shown_name(name):
    """A tool name as printed: scrubbed like every server string, and null when the scrub would
    change it (a name like www.example.com is a link)."""
    return name if name is None or not MODEL.scrub(name)[1] else None


def hints(descriptor):
    annotations = descriptor.annotations
    return None if annotations is None else {hint: annotations.get(hint) for hint in ADMIT.HINTS}


def _row(tool, entry, requested):
    found = tool.descriptor
    category = entry["category"] if entry else ADMIT.infer_category(found)
    state, reasons = ADMIT.admission(found, category, requested, entry and entry["read_only_basis"])
    row = {"name": shown_name(found.name), "admission": state}
    row["hash"] = found.hash[:16] if found.hash else None
    row.update(reasons=reasons[:MAX_REASONS], activated=entry["category"] if entry else None)
    row["read_only_basis"] = entry["read_only_basis"] if entry else None
    row["activation_current"] = entry["hash"] == found.hash if entry else None
    row.update(annotations=hints(found), title=None, preview=None, cut=[], redacted=[])
    row["redacted"] += ["name"] if found.name is not None and row["name"] is None else []
    for key, text, cap in (
        ("title", found.title, TITLE_CAP),
        ("preview", found.description, PREVIEW_CAP),
    ):
        if text is not None:
            row[key], cut, changed = clean(text, cap)
            row["cut"] += [key] if cut else []
            row["redacted"] += [key] if changed else []
    return row


def _begin(ctx, routes=None):
    """The token step and the session of a catalog command: (token, session, tools, pages)."""
    token = token_step(ctx, routes or READ_ROUTES)
    session = open_session(ctx, routes or READ_ROUTES, token)
    tools, pages = catalog(ctx, session)
    return token, session, tools, pages


def command_tools(ctx, options, values):
    token, session, tools, pages = _begin(ctx)
    activations = stored_activations(ctx.home)
    requested = token.record["scope_source"] == "requested"
    rows = [_row(tool, activations.get(tool.descriptor.name), requested) for tool in tools]
    admissible = sum(row["admission"] == "ok" for row in rows)
    count = {"tools": len(rows), "pages": pages, "admissible": admissible}
    unnamed = sum(tool.descriptor.name is None for tool in tools)
    count.update(refused=len(rows) - admissible, unnamed=unnamed)
    data = {"session": session_block(ctx, session), "token": token_block(ctx, token)}
    data.update(catalog=count, rows=rows, blocked=bool(STORE.blocked(ctx.home)))
    envelope, budget = ok(ctx, data), ctx.budget - BUDGET_MARGIN
    for cap in (120, 60, 0):
        if len(dump(envelope)) <= budget:
            return envelope
        for row, tool in zip(rows, tools):
            if row["preview"] is not None:
                shorter = clean(tool.descriptor.description, cap) if cap else (None, True, False)
                row["preview"], cut = shorter[:2]
                row["cut"] += ["preview"] if cut and "preview" not in row["cut"] else []
    whole, low, high = list(rows), 0, len(rows)
    while low < high:
        middle = (low + high + 1) // 2
        data["rows"] = whole[:middle]
        low, high = (middle, high) if len(dump(envelope)) <= budget else (low, middle - 1)
    data["rows"], envelope["truncated"] = whole[:low], low < len(whole)
    return envelope


def command_describe(ctx, options, values):
    token, session, tools, _ = _begin(ctx)
    found = [tool for tool in tools if tool.descriptor.name == options["tool"]]
    if not found:
        raise Failure("tool_unknown")
    tool, entry = found[0], stored_activations(ctx.home).get(options["tool"])
    category = entry["category"] if entry else ADMIT.infer_category(tool.descriptor)
    basis = entry["read_only_basis"] if entry else None
    found, requested = tool.descriptor, token.record["scope_source"] == "requested"
    state, reasons = ADMIT.admission(found, category, requested, basis)
    item = {"name": shown_name(found.name), "title": None, "description": None}
    shown = MODEL.Shown(deadline_check(ctx), ("cut", "redacted"))
    item.update(hash=found.hash, admission=state, reasons=reasons[:MAX_REASONS])
    item.update(activated=entry and entry["category"], keys=entry and entry["keys"])
    item.update(annotations=hints(found), task_support=found.task_support, read_only_basis=basis)
    item.update(input_schema=None, output_schema=tool.output, cut=[], redacted=[])
    if item["name"] is None:
        shown._redact(("tool", "name"))  # the name was withheld (A5)
    for key, cap in (("title", ADMIT.MAX_TITLE), ("description", DESCRIPTION_CAP)):
        if getattr(found, key) is not None:
            shown.leaf(getattr(found, key), item, key, ("tool", key), cap)
    if found.input_schema is not None:
        item["input_schema"] = shown.project(
            found.input_schema, ("tool", "input_schema"), SCHEMA_CAP
        )
    data = {"tool": item, "session": session_block(ctx, session), "token": token_block(ctx, token)}
    data["blocked"] = bool(STORE.blocked(ctx.home))
    envelope = ok(ctx, data)
    try:
        return MODEL.fit(envelope, item, shown, ctx.budget - BUDGET_MARGIN, deadline_check(ctx))
    except ValueError:
        raise Failure("output_too_large") from None


def output_check(tool, structured, check=None):
    """valid or invalid against an admitted output schema; unsupported, none or missing."""
    if tool.output_schema is None:
        return "none" if tool.output == "none" else "unsupported"
    if structured is None:
        return "missing"
    try:
        SCHEMAS.validate(tool.output_schema, structured, check)
    except SCHEMAS.Invalid:
        return "invalid"
    return "valid"


def note_writer(ctx, tool, digest):
    """After the call may have left: a body-free note for every error, which never blocks."""

    def on_failure(failure):
        status, now = failure.extra.get("http_status"), ctx.wall()
        fields = {"tool": tool, "hash": digest, "code": failure.code}
        fields["http_status"] = status if type(status) is int else None
        noted = STORE.write_note(ctx.home, fields, MODEL.utc_text(now), MODEL.compact_utc(now))
        extra = dict(failure.extra, note=noted)
        return Failure(failure.code, data=failure.data, sent=failure.sent, **extra)

    return on_failure


def command_read(ctx, options, values):
    name, arguments = options["tool"], values["args"]
    need_scope(sign_in_files(ctx)[1], "read")
    blocked = STORE.blocked(ctx.home)
    if blocked:
        raise Failure("calls_blocked", receipts=blocked[-10:])
    entry = stored_activations(ctx.home).get(name)
    if entry is None:
        raise Failure("not_activated")
    if entry["category"] != "read":
        raise Failure("wrong_category")
    allowed_keys(arguments, entry)
    token = token_step(ctx, READ_ROUTES)
    need_scope(token.record, "read")
    session = open_session(ctx, READ_ROUTES, token)
    requested = token.record["scope_source"] == "requested"
    tool = readmit(ctx, session, name, entry, "read", requested, arguments)
    if ctx.deadline - ctx.clock() < MIN_CALL:
        raise Failure("deadline_exceeded", sent=False)
    try:
        status, head, answer = session.call("read", name, arguments)
    except WIRE.Fault as fault:
        if fault.sent is not False:
            ctx.on_failure = note_writer(ctx, name, entry["hash"])
        raise
    ctx.on_failure = note_writer(ctx, name, entry["hash"])
    if status != 200:
        raise session.failure(status, head)
    reflect(ctx, session.raw)
    if "error" in answer:
        code = answer["error"].get("code") if isinstance(answer["error"], dict) else None
        raise Failure("rpc_error", rpc_code=code if type(code) is int else None)
    try:
        texts, blocks, structured, is_error = MODEL.tool_result(answer)
    except ValueError:
        raise Failure("result_invalid") from None
    shown = MODEL.Shown(deadline_check(ctx))
    data = {"tool": name, "hash": entry["hash"][:16]}
    MODEL.projection(shown, texts, blocks, structured, into=data)
    data.update(is_error=is_error, output_check=output_check(tool, structured))
    data.update(list_changed_after_call=session.changed, token=token_block(ctx, token))
    data["session"] = {"protocol_version": session.version, "closed": "skipped"}
    envelope = ok(ctx, data, MODEL.COVERAGE)
    try:
        MODEL.fit(envelope, data, shown, ctx.budget - BUDGET_MARGIN, deadline_check(ctx))
    except ValueError:
        raise Failure("output_too_large") from None
    data["session"]["closed"] = ctx.end_session()
    return envelope


def user_only(ctx):
    """The terminal-only words: terminals, PWD naming the real folder, no turn workspace."""
    moved = not same_folder(ctx.named, ctx.cwd)
    if moved or in_workspace(ctx.cwd, ctx.script) or not ctx.terminal():
        raise Failure("terminal_required")


def turn(ctx):
    """The turn-folder rule of review and draft; returns the turn id."""
    value = turn_of(ctx.cwd, ctx.script, ctx.program.name)
    if value is None or not same_folder(ctx.named, ctx.cwd):
        raise Failure("bad_cwd")
    return value


_KIT = "model admit schemas store wire failure ok token_step open_session catalog"
_KIT += " stored_activations readmit routes clean dump deadline errors token_block"
Kit = collections.namedtuple("Kit", _KIT)


def terminal_word(ctx, options, values):
    """sign-in, activate and deactivate: the user's own dialogs in mailopoly_signin.py."""
    user_only(ctx)
    signin = module(SIGNIN_SPEC)
    parts = (MODEL, ADMIT, SCHEMAS, STORE, WIRE, Failure, ok, token_step, open_session, catalog)
    extra = (stored_activations, readmit, READ_ROUTES, clean, dump, COMMAND_DEADLINE, ERRORS)
    kit = Kit(*parts, *extra, token_block)
    try:
        return signin.HANDLERS[ctx.command](ctx, kit, options, values)
    except signin.Refused as refused:
        raise Failure(refused.code, **refused.extra) from None


def command_check(ctx, options, values):
    context, data = (
        ssl.create_default_context(),
        {"python": ".".join(map(str, sys.version_info[:3]))},
    )
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    data.update(isolated=sys.flags.isolated == 1, no_site=sys.flags.no_site == 1)
    data.update(dont_write_bytecode=sys.dont_write_bytecode is True)
    data.update(utf8_mode=sys.flags.utf8_mode == 1, ssl_library=ssl.OPENSSL_VERSION[:80])
    data["ca_certificates"] = 0
    with contextlib.suppress(ssl.SSLError, OSError, ValueError):
        data["ca_certificates"] = context.cert_store_stats().get("x509_ca", 0)
    data["tls_minimum"] = context.minimum_version.name
    deadline = ctx.wall() + (ctx.deadline - ctx.clock())
    data.update(STORE.statuses(ctx.home, deadline, WIRE.ISSUER, WIRE.REDIRECT))
    credential, registration = data["credential"], data["registration"]
    if credential != "ok":
        code = credential if credential == "signin_required" else "credential_" + credential
        raise Failure(code, data=data)
    if registration != "ok":
        code = "registration_missing" if registration == "missing" else "credential_" + registration
        raise Failure(code, data=data)
    return ok(ctx, data, untrusted=False)


HANDLERS = {"check": command_check, "tools": command_tools, "describe": command_describe}
HANDLERS.update({"read": command_read, "sign-in": terminal_word, "activate": terminal_word})
HANDLERS["deactivate"] = terminal_word
READ_PROGRAM = Program(NAME, FORMS, HANDLERS, (), USER_ONLY, {})

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME")))
