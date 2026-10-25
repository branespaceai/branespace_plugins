"""Status, save, attach, receipts and check, and the shared runtime of the Branespace higgsfield
skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B hf_rest.py COMMAND --name=value ... (commands.md). It reads
the status of a recorded request, lists receipts and the setup without a network request, and
runs save and attach, which hf_results.py carries out. It never generates, never retries and
never prints a link. hf_review.py, hf_write.py and hf_terminal.py set PROGRAM on this module and
run it by explicit path, so that the same self-check runs first.
"""

import collections
import json
import os
import re
import sys
import time

try:
    import pwd
except ImportError:  # not POSIX: only hf_terminal.py runs there, without pwd
    pwd = None

VERSION, SCHEMA, NAME = "0.1.0", "branespace.skill.higgsfield.result.v1", "hf_rest.py"
WORKSPACES, PLATFORMS = "agent-session-workspaces", ("posix",)
SCRIPT_FILES = ("hf_model.py", "hf_profiles.py", "hf_rest.py", "hf_results.py", "hf_review.py")
SCRIPT_FILES += ("hf_store.py", "hf_terminal.py", "hf_wire.py", "hf_write.py", "os_vault.py")
STDOUT_BUDGET, RECEIPT_ROWS, COMMAND_DEADLINE, MIN_SECONDS = 65536, 50, 90, 15
STATUS_WAIT_MAX, STATUS_READS_MAX, FIRST_DELAY, MAX_DELAY, JITTER = 60, 12, 2.0, 10.0, 0.5
SEND_IMAGE = "my model provider on later turns"
# OpenSSL and the dynamic loader read these despite -I; a run refuses when any is set.
REFUSED_NAMES = ("SSL_CERT_FILE", "SSL_CERT_DIR", "OPENSSL_CONF", "OPENSSL_CONF_INCLUDE")
REFUSED_NAMES += ("OPENSSL_MODULES", "OPENSSL_ENGINES", "DEVELOPER_DIR")
REFUSED_PREFIXES = ("LD_", "DYLD_")
# Each error code: its exit code and its one fixed message (commands.md, Errors). A line that
# starts with a space continues the message above it.
_ERRORS = """
1 bad_response Higgsfield returned a reply this script does not accept; nothing was kept.
1 status_conflict Higgsfield reported a status that contradicts the recorded one; nothing was
  changed.
1 estimate_refused Higgsfield refused to price this request (HTTP 400 or 422); nothing was
  generated.
1 output_too_large The result does not fit the output limit; nothing else was printed.
1 internal_error Unexpected internal error.
2 bad_prefix Run only as /usr/bin/python3 -I -S -B SCRIPT, or py -3 -I -S -B in a Windows
  terminal, with Python 3.9 or later and without -O.
2 unexpected_environment A refused variable is set, or HOME is not the account home.
2 unsupported_platform This command runs only on POSIX systems such as macOS or Linux; on
  Windows only hf_terminal.py runs.
2 bad_arguments Not a documented form or value; give each option once as --name=value, in the
  documented order.
2 bad_cwd Run only from this turn's work folder with this turn's own script copy.
2 terminal_required This runs only in the user's own terminal, never in a turn folder.
2 input_invalid The answer typed in the terminal was not accepted, or came too late; nothing
  was changed.
2 key_format The key ID or secret is not in the accepted format; nothing was saved.
2 key_not_rotated This is the key that a Higgsfield reply held; create a new key in the
  console, revoke this one, then run signin.
2 confirm_mismatch The confirmation code does not fit this exact request and amount; estimate
  again.
2 acknowledgement_mismatch --spend, --send-prompt-to or --send-image-to is not the exact text
  required.
2 max_below_estimate --max-usd is below Higgsfield's estimate for this request; nothing was
  recorded.
2 max_above_ceiling --max-usd is above this skill's ceiling of 5.00 USD per generation.
2 max_not_agreed --max-usd is not the amount in the agreement; to allow another amount,
  estimate again with it.
2 no_request_id This receipt has no confirmed Higgsfield request ID: it was never submitted, or
  the user resolves it in their own terminal.
2 not_queued The request is no longer queued, so it can no longer be canceled.
2 cancel_done A cancel was already sent for this request; it is never sent twice.
2 cancel_too_late Higgsfield says the request has already started (HTTP 400); it cannot be
  canceled.
2 not_completed The request has not completed; there is nothing to save yet.
2 wrong_kind Only a saved image can be attached; videos never are.
3 key_missing No Higgsfield key is saved; the user runs signin in their own terminal.
3 store_unavailable The operating system's credential store cannot be reached; see setup.md.
3 store_locked The credential store or its collection is locked; the user unlocks it.
3 store_ambiguous More than one saved item matches; the user removes the extra one.
3 store_unreadable The saved item is not one this skill wrote; the user runs signin again.
3 store_failed The credential store did not save or read back the key; nothing was used.
3 state_unsafe The state folder or a file in it is a link, not private or unreadable.
3 busy Another command of this skill, or the user's terminal dialog, holds the lock; try again
  later.
3 receipt_unreadable A receipt or review record cannot be read.
3 receipt_not_writable The receipt could not be saved; the generation request was not sent.
3 review_missing No review fits this exact request, key and repeat; estimate again.
3 review_expired The review has expired; estimate again.
3 review_same_turn The review is from this same turn; the user answers first, and generate runs
  in a later turn.
3 reviews_full Too many open estimates; they expire 15 minutes after they were made.
3 duplicate An identical generation exists from the last hour; tell the user, never repeat it.
3 repeat_mismatch --repeat-of must name the newest identical generation of the last hour.
3 unknown_receipt No receipt with this ID here, or it needs no resolution.
3 results_unsafe The results folder or a file in it is a link, not private or not the recorded
  one.
3 result_missing The saved file is missing or changed; run save again.
3 not_saved This image has not been saved yet; run save first.
3 not_attachable This image does not fit the conversation's limits; it stays in the results
  folder.
3 outputs_unavailable The turn's outputs folder is full, unsafe or over its limits.
3 output_exists This image is already in the turn's outputs folder.
3 replay_closed A replay is no longer allowed for this receipt; record a verdict instead.
4 key_rejected Higgsfield refused the saved key (HTTP 401); the user checks it and runs signin.
4 insufficient_credits Higgsfield reported insufficient credits (HTTP 403); nothing was
  charged.
4 model_unavailable This model is not available to this account now (HTTP 404, 423 or 503).
4 credential_reflected A Higgsfield reply held this key; nothing of it was printed. The user
  rotates the key and runs signin.
5 outcome_unknown The generation may have started; never repeat it; every generation is now
  blocked.
5 accepted_unverified Higgsfield accepted without a checkable reply; every generation is now
  blocked.
5 receipt_not_finalized Higgsfield answered; the receipt was not finalized; every generation is
  now blocked.
6 request_not_found Higgsfield has no such request for this key's account (HTTP 404).
7 daily_cap_reached The cap for this kind of output in the last 24 hours is reached; another is
  allowed from frees_at unless the cap is 0; only the user can change the cap.
7 estimate_above_ceiling Higgsfield's price is above this skill's ceiling of 5.00 USD per
  generation.
7 submit_refused Higgsfield refused the request before accepting it (HTTP 400 or 422): invalid
  settings, a refused prompt, or too many requests already running for this account; nothing
  was charged.
7 replay_price_changed Higgsfield's price for this request is now above the agreed most;
  nothing was sent.
8 network_error The network request failed; no retry was made.
8 tls_failed The certificate check of the connection failed; no retry was made.
8 deadline_exceeded The command ran out of time; no retry was made.
8 higgsfield_unavailable Higgsfield sent a redirect or a server error; no retry was made.
8 signin_unverified The key could not be checked with Higgsfield; nothing was saved.
8 cancel_unknown The cancel may or may not have reached Higgsfield; it is never repeated; run
  status.
9 download_refused The output address or its host is not allowed; it was not contacted.
9 download_failed The download failed or ended early; nothing was kept.
9 download_too_large The output is larger than this skill keeps; nothing was kept.
9 unexpected_content The download is not the expected image or video; nothing was kept.
9 no_outputs The completed request lists no output of this profile's kind.
10 not_sent The generation request was not sent, so no generation was charged; the prompt had
  already gone to Higgsfield for the final price check.
11 generation_blocked An unresolved generation blocks every generation; the user runs resolve
  in their own terminal.
"""


def _table(text):
    rows = []
    for line in text.strip("\n").split("\n"):
        if line.startswith(" "):
            rows[-1][2] += " " + line.strip()
        else:
            rows.append(line.split(" ", 2))
    return {code: (int(exit_code), message) for exit_code, code, message in rows}


ERRORS = _table(_ERRORS)
VAULT_CODES = {"missing": "key_missing", "locked": "store_locked", "ambiguous": "store_ambiguous"}
VAULT_CODES.update(unreadable="store_unreadable", unavailable="store_unavailable")
VAULT_CODES["failed"] = "store_failed"
# Command word: its documented option sequences, in order. The tests import this table.
FORMS = {"check": ((),), "receipts": ((),), "status": (("receipt",), ("receipt", "wait"))}
FORMS.update(save=(("receipt",),), attach=(("send-image-to", "receipt", "image"),))
TURN_WORDS = ("attach",)
# name, forms, handlers, words with the turn-folder rule, terminal-only words, platforms, and the
# per-profile shape rule of estimate and generate.
_FIELDS = "name forms handlers turn_words user_words platforms shapes"
Program = collections.namedtuple("Program", _FIELDS)
_OPTION = re.compile("--([a-z][a-z-]{0,15})=(.*)", re.DOTALL)
_SPLIT, _VARIABLE = re.compile("--([a-z][a-z-]{0,15})"), re.compile("[A-Za-z0-9_]{1,64}")
_TURN = re.compile("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
_SKILL, _SEPARATORS = re.compile("skill-[0-9a-f]{32}"), re.compile(r"[\\/]")


class Failure(Exception):
    """A fixed error code and its extras; sent is False when the request provably never left,
    tls tells a TLS failure from a TCP one, http is a reply's HTTP status (never printed). An
    extra named status is a provider status, printed."""

    def __init__(self, code, data=None, sent=None, tls=False, http=None, **extra):
        super().__init__(code)
        self.code, self.data, self.sent, self.tls = code, data, sent, tls
        self.http, self.extra = http, extra


def dump(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def _error_envelope(command, calls, failure):
    exit_code, message = ERRORS[failure.code]
    error = dict(code=failure.code, message=message, **failure.extra)
    untrusted = bool(failure.extra.get("correlation_id") or failure.extra.get("host"))
    untrusted = untrusted or any(call.get("host") for call in calls)
    envelope = dict(schema=SCHEMA, command=command, status="error", exit=exit_code, calls=calls)
    envelope.update(untrusted=untrusted, error=error, truncated=False)
    envelope.update({"data": failure.data} if failure.data is not None else {})
    return exit_code, envelope


def ok(ctx, data, untrusted=False, truncated=False):
    envelope = dict(schema=SCHEMA, command=ctx.command, status="ok", exit=0, calls=ctx.calls)
    return dict(envelope, untrusted=untrusted, data=data, truncated=truncated)


def _misplaced(shape, forms):
    """The first option that departs from every documented form, or the first one missing."""
    for index, name in enumerate(shape + (None,)):
        if all(form[index : index + 1] != (name,) for form in forms):
            return name or next((form[index] for form in forms if len(form) > index), None)


def _differs(shape, expected):
    """The first name where the given shape departs from the profile's one."""
    for given, wanted in zip(shape + (None,), expected + (None,)):
        if given != wanted:
            return given or wanted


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
    shape, profile = tuple(names), None
    if shape not in program.forms[command]:
        raise Failure("bad_arguments", option=_misplaced(shape, program.forms[command]))
    if "profile" in options:
        if options["profile"] not in PROFILES.PROFILES:
            raise Failure("bad_arguments", option="profile", rule="choice")
        profile = PROFILES.PROFILES[options["profile"]]
        expected = program.shapes(command, shape, profile)
        if shape != expected:
            option = _differs(shape, expected)
            raise Failure("bad_arguments", option=option, rule="profile_options")
    values = {}
    for name, text in options.items():
        choices = tuple(PROFILES.PROFILES) if name == "profile" else None
        if profile is not None and choices is None:
            choices = profile["choices"].get(name)
        try:
            values[name] = MODEL.option_value(name, text, choices)
        except MODEL.Broken as broken:
            raise Failure("bad_arguments", option=name, rule=broken.rule) from None
    return command, options, values


def prefix_ok(flags, dont_write_bytecode, version_info):
    """Isolated, without site, without -O and without bytecode, Python 3.9 or later."""
    isolated = getattr(flags, "isolated", 0) == 1 and getattr(flags, "no_site", 0) == 1
    good = isolated and getattr(flags, "optimize", 1) == 0 and dont_write_bytecode is True
    return bool(good and tuple(version_info[:2]) >= (3, 9))


def refused_variable(names):
    """The first refused environment variable name, or None; no value is ever read."""
    for name in sorted(names):
        if name in REFUSED_NAMES or name.startswith(REFUSED_PREFIXES):
            return name
    return None


def in_workspace(cwd, script, nt=False):
    """Whether the script or the folder lies in a turn workspace, by given or real path; on
    Windows both separators split a path and the parts compare without case."""
    try:
        paths = [cwd, script, os.path.realpath(cwd), os.path.realpath(script)]
    except (OSError, TypeError, ValueError):
        return True
    for path in paths:
        parts = _SEPARATORS.split(str(path)) if nt else str(path).split("/")
        if any((part.lower() if nt else part) == WORKSPACES for part in parts):
            return True
    return False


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


def account_home():
    try:
        return pwd.getpwuid(os.getuid()).pw_dir
    except (KeyError, AttributeError):
        return None


def self_check(argv, place, cwd, script, terminal, named=None, probe=None):
    """The Failure a real run stops with, or None; place: name, words, turn words, user words
    and platforms. probe (tests only) stands in for sys, os.name, the environment and pwd."""
    probe = probe or {}
    flags, environ = probe.get("flags", sys.flags), probe.get("environ", os.environ)
    version, system = probe.get("version", sys.version_info), probe.get("os_name", os.name)
    if not prefix_ok(flags, probe.get("dont_write_bytecode", sys.dont_write_bytecode), version):
        return Failure("bad_prefix")
    name = refused_variable(environ.keys())
    if name is not None:
        shown = name if _VARIABLE.fullmatch(name) else None
        return Failure("unexpected_environment", variable=shown)
    if system not in place[4] or (system == "posix" and probe.get("pwd", pwd) is None):
        return Failure("unsupported_platform")
    if system == "posix":
        home = probe["home"] if "home" in probe else account_home()
        if not isinstance(home, str) or not home.startswith("/") or environ.get("HOME") != home:
            return Failure("unexpected_environment", variable="HOME")
    word, moved, nt = argv[0] if argv else None, not same_folder(named, cwd), system == "nt"
    if word in place[2] and (moved or turn_of(cwd, script, place[0]) is None):
        return Failure("bad_cwd")
    outside = (moved and not nt) or in_workspace(cwd, script, nt)
    if word in place[3] and (outside or not terminal()):
        return Failure("terminal_required")
    return None


def refuse(argv, words, failure, out=None):
    """Print only the result line of a refusal before the script line; return its exit code."""
    out = sys.stdout if out is None else out
    code, envelope = _error_envelope(argv[0] if argv and argv[0] in words else None, [], failure)
    print(dump(envelope), file=out, flush=True)
    return code


# A real run refuses here, before any import below can load OpenSSL; hf_review.py, hf_write.py
# and hf_terminal.py set PROGRAM on this module before they load it, to pass the same check first.
PROGRAM = globals().get("PROGRAM")
if __name__ == "__main__" or PROGRAM is not None:
    _PLACE = PROGRAM if PROGRAM is not None else (NAME, tuple(FORMS), TURN_WORDS, (), PLATFORMS)
    _WHERE = (current_folder(), os.path.abspath(sys.argv[0]), terminal_ok, os.environ.get("PWD"))
    _REFUSAL = self_check(sys.argv[1:], _PLACE, *_WHERE)
    if _REFUSAL is not None:
        sys.exit(refuse(sys.argv[1:], _PLACE[1], _REFUSAL))

import hashlib  # noqa: E402
import importlib.util  # noqa: E402
import random  # noqa: E402
import types  # noqa: E402

FOLDER = os.path.dirname(os.path.abspath(__file__))


def module(spec, **given):
    """Run one module of this skill from its explicit path, never through the import path."""
    loaded = importlib.util.module_from_spec(spec)
    for name, value in given.items():
        setattr(loaded, name, value)
    spec.loader.exec_module(loaded)
    return loaded


def _load(folder):
    """The six modules, by explicit path, and the SHA-256 of all ten files."""
    locate = importlib.util.spec_from_file_location
    specs = {name: locate(name[:-3], os.path.join(folder, name)) for name in SCRIPT_FILES}
    read = specs["hf_model.py"].loader.get_data
    digests = {name: hashlib.sha256(read(specs[name].origin)).hexdigest() for name in specs}
    names = ("hf_model.py", "hf_profiles.py", "hf_store.py", "hf_wire.py", "os_vault.py")
    loaded = tuple(module(specs[name]) for name in names)
    return loaded + (module(specs["hf_results.py"], STORE=loaded[2]), digests)


try:
    MODEL, PROFILES, STORE, WIRE, OS_VAULT, RESULTS, DIGESTS = _load(FOLDER)
    LOAD_ERROR = None
except Exception as _error:
    MODEL = PROFILES = STORE = WIRE = OS_VAULT = RESULTS = DIGESTS = None
    LOAD_ERROR = type(_error).__name__


class _Context:
    """One command's state. Hooks are the tests' injection points; a real run has none."""

    def __init__(self, program, command, out, event, hooks):
        self.program, self.command, self.out, self.printed = program, command, out, [event]
        self.clock, self.wall = hooks.get("clock") or time.monotonic, hooks.get("wall") or time.time
        self.home, self.platform, self.local = (
            hooks.get("home"),
            hooks.get("platform"),
            hooks.get("local"),
        )
        self.connection = hooks.get("connection") or WIRE.open_connection
        self.resolver, self.download = hooks.get("resolver"), hooks.get("download")
        self.vault = hooks.get("vault") or OS_VAULT.open_vault
        self.terminal, self.nt = (
            hooks.get("terminal") or terminal_ok,
            hooks.get("nt", os.name == "nt"),
        )
        self.say = hooks.get("say") or (lambda text: print(text, file=sys.stderr, flush=True))
        self.ask, self.secret, self.stop = (
            hooks.get("ask"),
            hooks.get("secret"),
            hooks.get("stop") or bool,
        )
        self.cwd, self.uuid = hooks.get("cwd") or current_folder(), hooks.get("uuid")
        self.named = hooks["pwd"] if "pwd" in hooks else hooks.get("cwd") or os.environ.get("PWD")
        self.script = hooks.get("script") or os.path.join(FOLDER, program.name)
        self.sleep, self.jitter = (
            hooks.get("sleep") or time.sleep,
            hooks.get("jitter") or random.uniform,
        )
        self.user, self.uid, self.model = hooks.get("user"), hooks.get("uid"), MODEL
        self.routes = frozenset(spec["route"] for spec in PROFILES.PROFILES.values())
        self.calls, self.secrets, self.key, self.state, self.receipt = [], [], None, None, None
        self.deadline = self.clock() + COMMAND_DEADLINE

    def close(self):
        if self.state is not None:
            self.state.close()

    def now(self):
        return STORE.utc_text(self.wall())

    def restart(self):
        """resolve: the network time limits count from the user's last typed answer."""
        self.deadline = self.clock() + COMMAND_DEADLINE


def receipt_extra(ctx):
    if ctx is None or ctx.receipt is None:
        return {}
    return {"receipt": ctx.receipt[0], "receipt_state": ctx.receipt[1]}


def reflected_hit(ctx, name):
    """A reply or an output line held the key in use: the marker with its key_fp, when the state
    root is locked; the result becomes credential_reflected, keeping the receipt."""
    if ctx is not None and ctx.state is not None and ctx.state.lock is not None and ctx.key:
        try:
            key_fp = MODEL.key_fp(STORE.state_key(ctx.state), ctx.key[0])
            STORE.write_marker(ctx.state, ctx.now(), name, key_fp)
        except (STORE.Refused, OSError):
            pass
    return Failure("credential_reflected", credential=name, **receipt_extra(ctx))


def _hit(ctx, lines):
    if ctx is None or not ctx.secrets:
        return None
    return MODEL.reflected(lines, ctx.secrets) or MODEL.windowed(lines, ctx.secrets)


def emit(ctx, envelope):
    """The result line: the reflection check of every output line, then the output budget."""
    text = dump(envelope)
    found = _hit(ctx, ctx.printed + [text])
    if found is not None:
        raise reflected_hit(ctx, found)
    if sum(len(line) + 1 for line in ctx.printed) + len(text) + 1 > STDOUT_BUDGET:
        raise Failure("output_too_large", **receipt_extra(ctx))
    return text


def convert(exc):
    """The Failure of any exception: a known code keeps its extras; anything else is
    internal_error with its class name."""
    if isinstance(exc, Failure):
        return exc
    if STORE is not None and isinstance(exc, STORE.Refused) and exc.code in ERRORS:
        return Failure(exc.code, **exc.extra)
    if OS_VAULT is not None and isinstance(exc, OS_VAULT.Refused) and exc.code in VAULT_CODES:
        return vault_failure(exc)
    if WIRE is not None and isinstance(exc, WIRE.Fault) and exc.code in ERRORS:
        return Failure(exc.code, sent=exc.sent, tls=exc.tls, http=exc.status)
    if WIRE is not None and isinstance(exc, WIRE.Refused) and exc.code in ERRORS:
        named = exc.code in ("download_refused", "download_failed", "unexpected_content")
        extra = {"host": exc.host} if named or exc.code == "tls_failed" and exc.host else {}
        if exc.code == "download_failed" and exc.status is not None:
            extra["http_status"] = exc.status
        return Failure(exc.code, **extra)
    return Failure("internal_error", type=type(exc).__name__[:64])


def vault_failure(refused):
    code = VAULT_CODES[refused.code]
    keep = code in ("store_unavailable", "store_locked", "store_failed") and refused.reason
    return Failure(code, **({"reason": refused.reason} if keep else {}))


def failed(ctx, command, failure):
    """The error line, itself checked for the key, which replaces it with credential_reflected."""
    code, envelope = _error_envelope(command, ctx.calls if ctx else [], failure)
    found = _hit(ctx, ctx.printed + [dump(envelope)]) if ctx is not None else None
    if found is not None and failure.code != "credential_reflected":
        code, envelope = _error_envelope(command, ctx.calls, reflected_hit(ctx, found))
    return code, dump(envelope)


def run(argv, out=None, program=None, refusal=None, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    program = REST_PROGRAM if program is None else program
    argv, out, ctx = list(argv), sys.stdout if out is None else out, None
    if refusal is not None:
        return refuse(argv, program.forms, refusal, out)
    command = argv[0] if argv and argv[0] in program.forms else None
    event = dump({"event": "script", "name": program.name, "version": VERSION, "sha256": DIGESTS})
    out.write(event + "\n")
    try:
        if MODEL is None:
            raise Failure("internal_error", type=LOAD_ERROR)
        command, options, values = parse(argv, program)
        ctx = _Context(program, command, out, event, hooks)
        code, text = 0, emit(ctx, program.handlers[command](ctx, options, values))
    except Exception as exc:
        code, text = failed(ctx, command, convert(exc))
    finally:
        if ctx is not None:
            ctx.close()
    print(text, file=out, flush=True)
    return code


def claim(ctx, receipt):
    """The claimed line, printed once the receipt is durable, before a generation request."""
    line = dump({"event": "claimed", "receipt": receipt})
    ctx.out.write(line + "\n")
    ctx.out.flush()
    ctx.printed.append(line)


# Shared steps of the commands.
def user_only(ctx):
    """The terminal-only words: terminals, PWD naming the real folder (POSIX), no workspace."""
    moved = not same_folder(ctx.named, ctx.cwd) and not ctx.nt
    if moved or in_workspace(ctx.cwd, ctx.script, ctx.nt) or not ctx.terminal():
        raise Failure("terminal_required")


def turn(ctx):
    """The turn-folder rule of estimate, generate, cancel and attach; returns the turn id."""
    value = turn_of(ctx.cwd, ctx.script, ctx.program.name)
    if value is None or not same_folder(ctx.named, ctx.cwd):
        raise Failure("bad_cwd")
    return value


def open_vault(ctx):
    """The store of this platform for this skill's item; (home, user, uid) from pwd on POSIX."""
    user, uid = ctx.user, ctx.uid
    if user is None and pwd is not None:
        user, uid = pwd.getpwuid(os.getuid()).pw_name, os.getuid()
    try:
        return ctx.vault(OS_VAULT.Item(**MODEL.VAULT_ITEM), ctx.home, user, uid)
    except OS_VAULT.Refused as refused:
        raise vault_failure(refused) from None


def read_key(ctx):
    """The key from the store, read once per network command and kept only in memory."""
    vault = open_vault(ctx)
    try:
        ctx.key = MODEL.decode(vault.read())
    except OS_VAULT.Refused as refused:
        raise vault_failure(refused) from None
    except ValueError:
        raise Failure("store_unreadable") from None
    ctx.secrets = MODEL.secrets(*ctx.key)
    return ctx.key


def root_path(ctx):
    return STORE.root(ctx.home, ctx.platform, ctx.local)


def open_root(ctx, create):
    """The state root, locked, with lock_state and settle done; None when missing and not made."""
    try:
        ctx.state = STORE.open_state(root_path(ctx), create)
    except STORE.Refused as refused:
        if refused.code == "state_missing" and not create:
            return None
        raise Failure("state_unsafe" if refused.code == "state_missing" else refused.code) from None
    STORE.lock_state(ctx.state, ctx.now())
    return ctx.state


def check_marker(ctx):
    found = STORE.marker(ctx.state)
    if found is not None:
        raise Failure("credential_reflected", credential=found["credential"])


def find_receipt(ctx, receipt_id):
    for row in STORE.receipts(ctx.state):
        if row["receipt"] == receipt_id:
            ctx.receipt = (row["receipt"], row["state"])
            return row
    raise Failure("unknown_receipt")


def save(ctx, new, old, code="receipt_unreadable"):
    """Save one receipt change as check_transition allows; code when it cannot be saved."""
    try:
        STORE.save_receipt(ctx.state, new, old)
    except (ValueError, OSError):
        raise Failure(code) from None
    ctx.receipt = (new["receipt"], new["state"])
    return new


def api(ctx, name, **keywords):
    """One request with the key in use; a reply that holds the key is credential_reflected."""
    try:
        reply = WIRE.exchange(ctx, ctx.key, name, **keywords)
    except WIRE.Fault as fault:
        if fault.reflected:
            raise reflected_hit(ctx, fault.reflected) from None
        raise Failure(fault.code, sent=fault.sent, tls=fault.tls, http=fault.status) from None
    if reply.reflected:
        raise reflected_hit(ctx, reply.reflected)
    return reply


def reply_failure(reply, codes):
    """The Failure of a reply other than its success, by the route's table in hf_model.py."""
    code = MODEL.reply_code(reply.status, codes)
    if code == "bad_response":
        return Failure(code, http=reply.status)
    extra = {"http_status": reply.status, "correlation_id": reply.correlation}
    return Failure(code, http=reply.status, **extra)


def price(ctx, route, body, prompt):
    """One estimate request E (7.1 steps 7 to 9): ((usd, text), (credits, text), reply)."""
    reply = api(ctx, "E", route=route, body=body.encode("ascii"), prompt=prompt)
    if reply.status != 200:
        raise reply_failure(reply, MODEL.PRICE_CODES)
    try:
        return MODEL.estimate(MODEL.strict_json(reply.body)) + (reply,)
    except (ValueError, UnicodeError):
        raise Failure("bad_response", http=200) from None


def read_status(ctx, receipt):
    """One status read S (8.1 step 5): (status, error, output URLs) or Failure."""
    reply = api(ctx, "S", request_id=receipt["request_id"])
    if reply.status != 200:
        raise reply_failure(reply, MODEL.STATUS_CODES)
    try:
        value = MODEL.strict_json(reply.body)
        return MODEL.status_object(value, receipt["request_id"], receipt["kind"], WIRE.API_ORIGIN)
    except (ValueError, UnicodeError):
        raise Failure("bad_response", http=200) from None


def update_status(ctx, receipt, status, urls):
    """The read status recorded forward only; a contradiction is status_conflict, unsaved."""
    if not STORE.provider_forward(receipt["provider_status"], status):
        raise Failure("status_conflict")
    new = dict(receipt, provider_status=status, provider_checked=ctx.now(), updated=ctx.now())
    if status == "completed":
        new["outputs"] = len(urls)
    return save(ctx, new, receipt)


def submitted(receipt):
    if receipt["state"] != "submitted" or receipt["request_id"] is None:
        raise Failure("no_request_id")


def window(ctx, rows, kind=None):
    return STORE.window(ctx.state, rows, ctx.wall(), kind)


Bodies = collections.namedtuple("Bodies", "real priced body_sha priced_sha fingerprint")


def bodies(state_key, profile, values):
    """CANONICAL_BODY and PRICED_BODY, with their keyed digests and the fingerprint (4.4, 6.5)."""
    try:
        real, priced = PROFILES.pair(profile, values)
    except (ValueError, KeyError):
        raise Failure("internal_error", type="BodyRefused") from None
    route = PROFILES.PROFILES[profile]["route"]
    return Bodies(real, priced, *MODEL.digests(state_key, profile, route, real, priced))


# The commands of this script.
def command_check(ctx, options, values):
    """8.6: the interpreter, TLS, the store's probe and the state root; no network, no writes."""
    flags = sys.flags
    data = {"python": ".".join(map(str, sys.version_info[:3])), "isolated": flags.isolated == 1}
    data.update(no_site=flags.no_site == 1, optimize=flags.optimize)
    data.update(dont_write_bytecode=sys.dont_write_bytecode is True, **WIRE.tls_report())
    data["platform"] = sys.platform
    try:
        vault = open_vault(ctx)
        status, reason = vault.probe()
        data["store"] = {"kind": vault.kind, "status": status, "reason": reason}
    except Failure as failure:
        reason = failure.extra.get("reason")
        data["store"] = {"kind": None, "status": "unavailable", "reason": reason}
    path, rows = root_path(ctx), []
    data["results_root"] = STORE.shown(os.path.join(path, "results"), ctx.home)
    data.update(state_folder="missing", unresolved=0, reflected=False, last_24_hours=None)
    try:
        ctx.state = STORE.open_state(path, False)
        rows = STORE.receipts(ctx.state)
        data.update(state_folder="ok", reflected=STORE.marker(ctx.state) is not None)
        data["unresolved"] = sum(1 for row in rows if STORE.blocking(row))
        data["last_24_hours"] = window(ctx, rows)
    except STORE.Refused as refused:
        if refused.code == "state_missing":
            data["last_24_hours"] = window(ctx, [])
        else:
            data.update(state_folder="unsafe", unresolved=None, reflected=None)
    status, reason = data["store"]["status"], data["store"]["reason"]
    code = None if status == "present" else VAULT_CODES.get(status, "store_unavailable")
    code = code or ("state_unsafe" if data["state_folder"] == "unsafe" else None)
    if code is not None:
        keep = code in ("store_unavailable", "store_locked") and reason
        raise Failure(code, data=data, **({"reason": reason} if keep else {}))
    return ok(ctx, data)


ROW_KEYS = ("receipt", "profile", "kind", "created", "state", "reason", "provider_status")
ROW_KEYS += ("request_id", "estimate_usd", "fresh_usd", "max_usd")


def row_view(row):
    view = {key: row[key] for key in ROW_KEYS}
    resolution = row["resolution"]["verdict"] if row["resolution"] else None
    view.update(cancellation=row["cancellation"]["state"], saved=len(row["results"]))
    return dict(view, resolution=resolution, blocking=STORE.blocking(row))


def command_receipts(ctx, options, values):
    """8.6: the newest 50 receipts, read without the lock; never creates the state root."""
    try:
        ctx.state = STORE.open_state(root_path(ctx), False)
        rows = STORE.receipts(ctx.state)
    except STORE.Refused as refused:
        if refused.code != "state_missing":
            raise
        data = {"rows": [], "unresolved": 0, "state_folder": "missing"}
        data["last_24_hours"] = window(ctx, [])
        return ok(ctx, data)
    shown = [row_view(row) for row in reversed(rows)]
    data = {"rows": shown[:RECEIPT_ROWS], "unresolved": sum(1 for r in rows if STORE.blocking(r))}
    data.update(state_folder="ok", last_24_hours=window(ctx, rows))
    return ok(ctx, data, truncated=len(shown) > RECEIPT_ROWS)


def command_status(ctx, options, values):
    """8.1: reads of one submitted request, with a bounded wait; never a loop across commands."""
    read_key(ctx)
    if open_root(ctx, False) is None:
        raise Failure("unknown_receipt")
    check_marker(ctx)
    receipt = find_receipt(ctx, options["receipt"])
    submitted(receipt)
    wait, reads, waited, delay = values.get("wait", 0), 0, 0.0, FIRST_DELAY
    while True:
        status, error, urls = read_status(ctx, receipt)
        reads += 1
        receipt = update_status(ctx, receipt, status, urls)
        if status not in ("queued", "in_progress") or reads >= STATUS_READS_MAX:
            break
        pause = delay + ctx.jitter(0, JITTER)
        if waited + pause > wait or ctx.deadline - ctx.clock() < pause + MIN_SECONDS:
            break
        ctx.sleep(pause)
        waited, delay = waited + pause, min(delay * 1.5, MAX_DELAY)
    text, cut, redacted = (None, False, False) if error is None else MODEL.error_text(error)
    following = "status" if status in ("queued", "in_progress") else None
    if status == "completed" and (receipt["outputs"] or 0) > len(receipt["results"]):
        following = "save"
    data = {"receipt": receipt["receipt"], "request_id": receipt["request_id"]}
    data.update(profile=receipt["profile"], kind=receipt["kind"], status=status)
    data.update(outputs=receipt["outputs"], error=text, error_cut=cut, error_redacted=redacted)
    data.update(fence=MODEL.fence(text) if text is not None else None, reads=reads)
    data.update(waited_seconds=round(waited, 2), checked=receipt["provider_checked"])
    data.update(cancellation=receipt["cancellation"]["state"], next=following)
    return ok(ctx, data, untrusted=text is not None)


def command_save(ctx, options, values):
    """8.3, in hf_results.py with this module's namespace."""
    return RESULTS.save(ctx, options, types.SimpleNamespace(**globals()))


def command_attach(ctx, options, values):
    """9.2, in hf_results.py with this module's namespace."""
    return RESULTS.attach(ctx, options, values, types.SimpleNamespace(**globals()))


HANDLERS = {"check": command_check, "receipts": command_receipts, "status": command_status}
HANDLERS.update(save=command_save, attach=command_attach)
REST_PROGRAM = Program(NAME, FORMS, HANDLERS, TURN_WORDS, (), PLATFORMS, None)

if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME")))
