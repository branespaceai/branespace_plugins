"""The user's own terminal steps of the Branespace higgsfield skill, 0.1.0. Stdlib only.

Run only in the user's own terminal (setup.md): signin saves the user's Higgsfield key in the
operating system's credential store after one status read of a request that does not exist;
signout deletes it; caps shows or sets the 24-hour caps; resolve settles an unclear generation by a
priced replay with the stored Idempotency-Key, a status check, or the user's verdict. Each word
refuses without a terminal on input and output, in a turn workspace, or (POSIX) when PWD names
another folder. The dialog goes to stderr, the JSON lines to stdout. It runs on POSIX and on
Windows (py -3 -I -S -B). It loads hf_rest.py by explicit path.
"""

import getpass
import importlib.util
import os
import select
import sys
import warnings

NAME, VERSION = "hf_terminal.py", "0.1.0"
WORDS = USER_WORDS = ("signin", "signout", "caps", "resolve")
REPLAY_WINDOW, MAX_REPLAYS, RESOLVE_ANSWER_SECONDS = 3600, 3, 120


def _rest(program):
    """Load hf_rest.py from this script's own folder by explicit path. In a real run, PROGRAM
    makes it run its self-check for this script before anything loads OpenSSL."""
    folder = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location("hf_rest", os.path.join(folder, "hf_rest.py"))
    module = importlib.util.module_from_spec(spec)
    if program is not None:
        module.PROGRAM = program
    spec.loader.exec_module(module)
    return module


REST = _rest((NAME, WORDS, (), USER_WORDS, ("posix", "nt")) if __name__ == "__main__" else None)
MODEL, PROFILES, STORE, WIRE = REST.MODEL, REST.PROFILES, REST.STORE, REST.WIRE
OS_VAULT, Failure = REST.OS_VAULT, REST.Failure

# Command word: its documented option sequences, in order. The tests import this table.
FORMS = {
    "signin": ((),),
    "signout": ((),),
    "caps": ((), ("images", "videos")),
    "resolve": (("receipt",),),
}
VERIFIED = "404 for a request that does not exist"
INTRO = (
    "Higgsfield API key sign-in for the Branespace Higgsfield skill.",
    "The key is saved in {STORE} on this computer, never in a file.",
    "Create a key in the Higgsfield API console (https://open.higgsfield.ai, API keys).",
)
LINUX_LINE = (
    "On Linux the key is encrypted on disk only when the collection has a password; see setup.md."
)
CONSOLE = (
    "This generation may have reached Higgsfield. Look for a request made at that time in the"
    " Requests list of the Higgsfield API console (https://open.higgsfield.ai)."
)
CHOICES = {
    "replay": "  replay       price the same request again, then send it with the same idempotency key (until {UNTIL})",
    "check": "  check        read the status of the recorded request ID",
    "created": "  created      you saw that it was created: record that and unblock",
    "not_created": "  not_created  you saw that it was not created: record that and unblock",
}
NOT_OFFERED = {
    "window": "  (replay is not offered: more than 1 hour has passed since the request.)",
    "tries": "  (replay is not offered: it was already tried 3 times.)",
    "key": "  (replay is not offered: the saved key is not the one this request was sent with;"
    " look in the console and record created or not_created.)",
}
CONSENT = (
    "A replay sends exactly the same request with the same Idempotency-Key. Higgsfield documents"
    " that a repeat returns the original request without a second charge, but it does not say how"
    " long it remembers a key. If the first request never reached Higgsfield, or Higgsfield has"
    " forgotten the key, this starts a generation now at Higgsfield's current price. The replay"
    " counts toward the 24-hour cap ({USED} of {CAP} {KIND}s used in the last 24 hours)."
)
REPLAY_CODES = {400: "submit_refused", 422: "submit_refused", 401: "key_rejected"}
REPLAY_CODES.update(
    {403: "insufficient_credits", 404: "model_unavailable", 423: "model_unavailable"}
)


def terminal_ask(prompt, timeout=None):
    """One answer typed in the terminal, or None when none came within timeout (POSIX)."""
    print(prompt, end="", file=sys.stderr, flush=True)
    if (
        timeout is not None
        and os.name == "posix"
        and not select.select([sys.stdin], [], [], timeout)[0]
    ):
        return None
    line = sys.stdin.readline(4096)
    return line[:-1] if line.endswith("\n") else line


def terminal_secret(prompt):
    """A hidden answer; a fallback that would echo it refuses instead."""
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        return getpass.getpass(prompt, stream=sys.stderr)


def answer(ctx, prompt, timed=False):
    """One typed answer; in resolve every answer must come within RESOLVE_ANSWER_SECONDS of its
    prompt, else input_invalid and nothing is sent or changed."""
    start = ctx.clock()
    try:
        found = ctx.ask(prompt, RESOLVE_ANSWER_SECONDS if timed else None)
    except (EOFError, OSError, ValueError):
        raise Failure("input_invalid") from None
    if found is None or (timed and ctx.clock() - start > RESOLVE_ANSWER_SECONDS):
        raise Failure("input_invalid")
    return found


def state_if_present(ctx):
    """The state root without the lock, or None when it does not exist."""
    try:
        return STORE.open_state(REST.root_path(ctx), False)
    except STORE.Refused as refused:
        if refused.code == "state_missing":
            return None
        raise Failure(refused.code) from None


def command_signin(ctx, options, values):
    """5.6: the key read hidden, checked with one status read, then saved in the store."""
    REST.user_only(ctx)
    vault = REST.open_vault(ctx)
    name = MODEL.STORE_NAMES[vault.kind]
    for line in INTRO:
        ctx.say(line.replace("{STORE}", name))
    if vault.kind == "secret_service":
        ctx.say(LINUX_LINE)
    try:
        key_id, secret = (
            ctx.secret("Key ID (input hidden): "),
            ctx.secret("Key secret (input hidden): "),
        )
    except (getpass.GetPassWarning, EOFError, OSError, ValueError):
        raise Failure("input_invalid") from None
    key_id, secret = key_id.strip(" \t"), secret.strip(" \t")
    try:
        value = MODEL.encode(key_id, secret)
    except MODEL.Broken as broken:
        raise Failure("key_format", rule=broken.rule) from None
    state = state_if_present(ctx)
    try:
        marker = STORE.marker(state) if state is not None else None
        key = STORE.state_key(state, False) if marker is not None else None
    finally:
        if state is not None:
            state.close()
    if key is not None and MODEL.key_fp(key, key_id) == marker["key_fp"]:
        raise Failure("key_not_rotated")
    ctx.key, ctx.secrets = (key_id, secret), MODEL.secrets(key_id, secret)
    ctx.say("Checking the key with one status read of a request that does not exist (no charge)...")
    reply = REST.api(ctx, "S", request_id=STORE.new_uuid())
    if reply.status == 401:
        raise Failure("key_rejected", http_status=401, correlation_id=reply.correlation)
    if reply.status != 404:
        raise Failure("signin_unverified", http_status=reply.status)
    ctx.say("Higgsfield accepted the key.")
    status, reason = vault.probe()
    if status not in ("present", "missing", "unreadable"):
        raise REST.vault_failure(OS_VAULT.Refused(status, reason))
    present = status != "missing"
    prompt = "Save it in " + name + "? Type yes: "
    if present:
        prompt = "A Higgsfield key is already saved in " + name + ". Type yes to replace it: "
    if answer(ctx, prompt) != "yes":
        raise Failure("input_invalid")
    try:
        vault.store(value)
    except OS_VAULT.Refused as refused:
        if refused.reason == "removed":
            ctx.say(
                "The saved item was not the key just written, so it was removed; run signin again."
            )
        raise REST.vault_failure(refused) from None
    if marker is not None and REST.open_root(ctx, False) is not None:
        STORE.remove_marker(ctx.state)
    data = {"saved": True, "store": vault.kind, "replaced": present, "verified": VERIFIED}
    return REST.ok(ctx, data)


def unresolved_count(ctx):
    state = state_if_present(ctx)
    if state is None:
        return 0
    try:
        return sum(1 for row in STORE.receipts(state) if STORE.blocking(row))
    finally:
        state.close()


def command_signout(ctx, options, values):
    """5.6: the saved key deleted from the store after a typed yes."""
    REST.user_only(ctx)
    vault = REST.open_vault(ctx)
    name, deleted = MODEL.STORE_NAMES[vault.kind], False
    status, reason = vault.probe()
    if status in ("present", "unreadable"):
        if answer(ctx, "Type yes to delete the saved Higgsfield key from " + name + ": ") != "yes":
            raise Failure("input_invalid")
        try:
            vault.delete()
        except OS_VAULT.Refused as refused:
            raise REST.vault_failure(refused) from None
        if vault.probe()[0] != "missing":
            raise Failure("store_failed", reason="failed")
        deleted = True
    elif status != "missing":
        raise REST.vault_failure(OS_VAULT.Refused(status, reason))
    unresolved = unresolved_count(ctx)
    if unresolved:
        line = " unresolved generations remain; status, save and resolve need a key."
        ctx.say(str(unresolved) + line)
    return REST.ok(ctx, {"deleted": deleted, "store": vault.kind, "unresolved": unresolved})


def command_caps(ctx, options, values):
    """7.8: the counts of the last 24 hours and the caps; new caps saved durably under the lock
    after a typed yes."""
    REST.user_only(ctx)
    ctx.state = STORE.open_state(REST.root_path(ctx), True)
    found = REST.window(ctx, STORE.receipts(ctx.state))
    images, videos = found["images"], found["videos"]
    line = "Caps for the last 24 hours (since {}): images {} of {}, videos {} of {}."
    ctx.say(
        line.format(found["since"], images["used"], images["cap"], videos["used"], videos["cap"])
    )
    if "images" not in values:
        return REST.ok(ctx, found)
    prompt = "New caps: images {}, videos {}. Type yes to save: "
    prompt = prompt.format(values["images"], values["videos"])
    if answer(ctx, prompt) != "yes":
        raise Failure("input_invalid")
    STORE.lock_state(ctx.state, ctx.now())
    STORE.save_caps(ctx.state, values["images"], values["videos"], ctx.now())
    found = REST.window(ctx, STORE.receipts(ctx.state))
    return REST.ok(ctx, dict(found, saved=True))


def age(seconds):
    seconds = max(0, int(seconds))
    for size, unit in ((86400 * 2, "days"), (7200, "hours"), (120, "minutes")):
        if seconds >= size:
            return str(seconds // (size // 2)) + " " + unit
    return str(seconds) + " seconds"


def replay_closed(ctx, receipt, key):
    """Why a replay is not allowed now, or None: the 1 hour window, 3 tries, the same key."""
    if ctx.wall() - STORE.epoch(receipt["created"]) > REPLAY_WINDOW:
        return "window"
    if len(receipt["replays"]) >= MAX_REPLAYS:
        return "tries"
    if key is None or MODEL.key_fp(STORE.state_key(ctx.state), key[0]) != receipt["key_fp"]:
        return "key"
    return None


def stored_key(ctx):
    try:
        return REST.read_key(ctx)
    except Failure:
        return None


def command_resolve(ctx, options, values):
    """7.9: the lock held through the whole dialog; replay, check or a verdict."""
    REST.user_only(ctx)
    REST.open_root(ctx, True)
    rows = [row for row in STORE.receipts(ctx.state) if row["receipt"] == options["receipt"]]
    if not rows or not STORE.blocking(rows[0]):
        raise Failure("unknown_receipt")
    receipt = rows[0]
    ctx.receipt = (receipt["receipt"], receipt["state"])
    spec = PROFILES.PROFILES[receipt["profile"]]
    candidate = receipt["request_id"] is None and receipt["pending_body"] is not None
    closed = replay_closed(ctx, receipt, stored_key(ctx)) if candidate else None
    line = "Receipt %s: %s %s, created %s (%s ago), state %s."
    elapsed = age(ctx.wall() - STORE.epoch(receipt["created"]))
    ctx.say(
        line
        % (
            receipt["receipt"],
            spec["title"],
            receipt["kind"],
            receipt["created"],
            elapsed,
            receipt["state"],
        )
    )
    ctx.say(CONSOLE)
    ctx.say("Choose one:")
    offered = ["created", "not_created"]
    if candidate and closed is None:
        until = STORE.utc_text(STORE.epoch(receipt["created"]) + REPLAY_WINDOW)
        ctx.say(CHOICES["replay"].replace("{UNTIL}", until))
        offered.append("replay")
    elif candidate:
        ctx.say(NOT_OFFERED[closed])
    if receipt["state"] == "accepted_unverified" and receipt["request_id"] is not None:
        ctx.say(CHOICES["check"])
        offered.append("check")
    ctx.say(CHOICES["created"])
    ctx.say(CHOICES["not_created"])
    choice = answer(ctx, "Type your choice: ", True)
    if choice not in offered:
        raise Failure("input_invalid")
    if choice == "replay":
        return replay(ctx, receipt, spec)
    if choice == "check":
        return confirm(ctx, receipt)
    if answer(ctx, "Type the receipt ID to record " + choice + ": ", True) != receipt["receipt"]:
        raise Failure("input_invalid")
    resolution = {"verdict": choice, "at": ctx.now()}
    final = REST.save(
        ctx, dict(receipt, resolution=resolution, pending_body=None, updated=ctx.now()), receipt
    )
    return result(ctx, final, None, None)


def result(ctx, receipt, status, fresh):
    data = {
        "receipt": receipt["receipt"],
        "state": receipt["state"],
        "resolution": receipt["resolution"],
    }
    data.update(replays=receipt["replays"], request_id=receipt["request_id"], http_status=status)
    return REST.ok(ctx, dict(data, fresh_usd=fresh))


def confirm(ctx, receipt):
    """check: one status read; a reply naming the recorded request confirms it."""
    REST.read_key(ctx)
    ctx.restart()
    status = REST.read_status(ctx, receipt)[0]
    changes = {"state": "submitted", "stage": "confirmed", "provider_status": status}
    changes.update(provider_checked=ctx.now(), pending_body=None, updated=ctx.now())
    changes["resolution"] = {"verdict": "confirmed", "at": ctx.now()}
    return result(ctx, REST.save(ctx, dict(receipt, **changes), receipt), 200, None)


def replay(ctx, receipt, spec):
    """The replay: allowed again now, the cap, a fresh vault read, one price check of the stored
    body, the typed consent, a durable replay entry, the claim, then one request G."""
    key = REST.read_key(ctx)
    closed = replay_closed(ctx, receipt, key)
    if closed is not None:
        raise Failure("replay_closed")
    kind = receipt["kind"]
    used = STORE.cap_guard(ctx.state, STORE.receipts(ctx.state), kind, ctx.wall())
    ctx.restart()
    usd = REST.price(ctx, receipt["route"], receipt["pending_body"], "exact")[0]
    limit = MODEL.amount(receipt["max_usd"])
    if usd[0] > limit or usd[0] > MODEL.MAX_USD_CEILING:
        raise Failure("replay_price_changed", usd=usd[1], max_usd=receipt["max_usd"])
    line = "Higgsfield's current price for this exact request is %s USD (agreed at most %s USD)."
    ctx.say(line % (usd[1], receipt["max_usd"]))
    ctx.say(
        CONSENT.replace("{USED}", str(used["used"]))
        .replace("{CAP}", str(used["cap"]))
        .replace("{KIND}", kind)
    )
    if answer(ctx, "Type the receipt ID to replay it: ", True) != receipt["receipt"]:
        raise Failure("input_invalid")
    if answer(ctx, "Type replay to send it: ", True) != "replay":
        raise Failure("input_invalid")
    ctx.restart()
    entry = {"at": ctx.now(), "fresh_usd": usd[1], "state": "dispatching"}
    old, receipt = receipt, dict(receipt, replays=receipt["replays"] + [entry], updated=ctx.now())
    receipt = REST.save(ctx, receipt, old, "receipt_not_writable")
    REST.claim(ctx, receipt["receipt"])
    return send_replay(ctx, receipt, usd[1])


def send_replay(ctx, receipt, fresh):
    """One request G with the stored body and Idempotency-Key, and its classification (7.9)."""
    rid, body = receipt["receipt"], receipt["pending_body"].encode("ascii")
    keywords = {"route": receipt["route"], "body": body, "idempotency": receipt["idempotency_key"]}
    changes, failure = {}, None
    try:
        reply = WIRE.exchange(
            ctx, ctx.key, "G", prompt="exact", success=(200, 201, 202), **keywords
        )
    except WIRE.Fault as fault:
        state = "not_sent" if fault.sent is False else "unknown"
        reply = WIRE.Reply(fault.status or 0, {}, None, None, fault.reflected)
        reason = "tls_failed" if fault.tls else "connect_failed"
        reason = "deadline" if fault.code == "deadline_exceeded" else reason
        failure = Failure("not_sent", reason=reason, receipt=rid)
        if state != "not_sent":
            failure = Failure(
                "outcome_unknown", receipt=rid, http_status=fault.status, correlation_id=None
            )
    else:
        extra = {"http_status": reply.status, "correlation_id": reply.correlation}
        state, request_id = "unknown", None
        if reply.status in (200, 201, 202):
            try:
                value = MODEL.strict_json(reply.body)
            except (ValueError, UnicodeError):
                value = None
            request_id, provider = MODEL.submission(value, WIRE.API_ORIGIN)
            state = "returned" if provider is not None else "unknown"
            failure = None if provider is not None else Failure("accepted_unverified", receipt=rid)
        elif reply.status in REPLAY_CODES:
            state, failure = "refused", Failure(REPLAY_CODES[reply.status], **extra)
        else:
            failure = Failure("outcome_unknown", receipt=rid, **extra)
        if state == "returned":
            changes = {"state": "submitted", "stage": "replayed", "request_id": request_id}
            changes.update(provider_status=None, pending_body=None)
            changes["resolution"] = {"verdict": "replayed", "at": ctx.now()}
    replays = receipt["replays"][:-1] + [dict(receipt["replays"][-1], state=state)]
    try:
        final = REST.save(
            ctx, dict(receipt, replays=replays, updated=ctx.now(), **changes), receipt
        )
    except Failure:
        raise Failure("receipt_not_finalized", receipt=rid) from None
    if reply.reflected:
        raise REST.reflected_hit(ctx, reply.reflected)
    if failure is not None:
        raise failure
    return result(ctx, final, reply.status, fresh)


HANDLERS = {"signin": command_signin, "signout": command_signout, "caps": command_caps}
HANDLERS["resolve"] = command_resolve
PROGRAM = REST.Program(NAME, FORMS, HANDLERS, (), USER_WORDS, ("posix", "nt"), None)


def run(argv, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    hooks.setdefault("ask", terminal_ask)
    hooks.setdefault("secret", terminal_secret)
    return REST.run(argv, program=PROGRAM, **hooks)


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME")))
