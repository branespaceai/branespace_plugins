"""The two meeting writes of the Branespace zoom skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B zoom_write.py create|update ... (commands.md), from a turn
later than the review's, with the user's write app (write.json, a user sign-in only). This is the
only script with write routes: W1, a POST of one new scheduled meeting, and W2, a PATCH of one
meeting's topic, agenda, start time or duration. Every local and remote check runs before a
durable receipt is written; then exactly one request is sent and never retried. sign-in, whoami
and resolve run only in the user's own terminal. It loads zoom_rest.py by explicit path, which
loads zoom_model.py and zoom_store.py.
"""

import contextlib
import importlib.util
import os
import signal
import sys

NAME, VERSION = "zoom_write.py", "0.1.0"
WORDS = ("create", "update", "sign-in", "whoami", "resolve")
TURN_WORDS, USER_ONLY = ("create", "update"), ("sign-in", "whoami", "resolve")
FIELDS, DAILY_CAP, MIN_LEFT, MIN_DISPATCH = ("topic", "agenda", "start", "duration"), 20, 30, 20
MAX_WRITE_REPLY, FLAGS = 65536, {"stop": False}


def _rest(program):
    """Load zoom_rest.py from this script's own folder by explicit path. In a real run, PROGRAM
    makes it run its self-check for this script before anything loads OpenSSL."""
    folder = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location("zoom_rest", os.path.join(folder, "zoom_rest.py"))
    module = importlib.util.module_from_spec(spec)
    if program is not None:
        module.PROGRAM = program
    spec.loader.exec_module(module)
    return module


REST = _rest((NAME, WORDS, TURN_WORDS, USER_ONLY) if __name__ == "__main__" else None)
MODEL, STORE, Failure = REST.MODEL, REST.STORE, REST.Failure

# Command word: its documented option sequences, in order. The tests import this table.
CREATE_FIELDS = (("topic", "start", "duration"), ("topic", "agenda", "start", "duration"))
# A new meeting also carries the time zone its review chose: the host's profile zone or UTC.
FORMS = {"create": tuple(("expect", "confirm") + f + ("timezone",) for f in CREATE_FIELDS)}
FORMS["update"] = tuple(
    ("meeting", "expect", "confirm") + fields for fields in MODEL.subsets(FIELDS)
)
FORMS.update({"sign-in": ((),), "whoami": ((),), "resolve": (("receipt",),)})
# The only write routes of the skill, beside the read routes a write needs first.
ROUTES = {name: REST.READ_ROUTES[name] for name in ("T1", "A1", "A3")}
ROUTES["W1"] = ("POST", REST.API_HOST, "/v2/users/{user}/meetings", ())
ROUTES["W2"] = ("PATCH", REST.API_HOST, "/v2/meetings/{meetingId}", ())


def _on_signal(signum, frame):
    """SIGTERM or SIGINT only sets a flag; the write checks it once before it connects."""
    FLAGS["stop"] = True


def settings_differ(reply):
    """The fixed settings that the created meeting came back with another value."""
    settings = reply.get("settings") if isinstance(reply.get("settings"), dict) else {}
    fixed = MODEL.FIXED_SETTINGS
    return [key for key in sorted(fixed) if key in settings and settings[key] != fixed[key]]


def cooldown_until(now, seconds, kind):
    """When writes for a host may start again after a 429: the next 00:00 UTC for a
    Daily-limit, else the wait or 60 s; at most a day ahead."""
    if kind == "Daily-limit":
        return min((int(now) // 86400 + 1) * 86400, int(now) + 86400)
    return int(now) + min(86400, 60 if seconds is None else seconds)


def _cooldown(ctx, state, account, host, seconds, kind):
    until = cooldown_until(ctx.wall(), seconds, kind)
    STORE.set_cooldown(state, account + "/" + host, until, ctx.wall())


def _review(ctx, state, wanted, key, turn):
    """Step 9: the review of this exact change under the current key, from an earlier turn."""
    rows = [row for row in STORE.reviews(state) if row["key_id"] == MODEL.key_id(key)]
    names = ("kind", "target", "account", "host", "payload_sha256", "expect")
    rows = [row for row in rows if tuple(row[name] for name in names) == wanted]
    if not rows:
        raise Failure("review_missing")
    if STORE.epoch(rows[-1]["expires"]) <= ctx.wall():
        raise Failure("review_expired")
    born = STORE.born(os.path.dirname(os.path.realpath(ctx.cwd)))  # whole seconds: one later
    if rows[-1]["turn"] == turn or born is None or born < STORE.epoch(rows[-1]["created"]) + 1:
        raise Failure("review_same_turn")  # this turn's folder must be newer than the review
    return rows[-1]


def local_checks(ctx, options, values):
    """Phase L: no network; nothing written but the lock and the settling of dead attempts."""
    kind, turn = ctx.command, REST.turn(ctx)
    folder = STORE.config_folder(ctx.home)
    ctx.closers.append(folder)
    credential = STORE.load_credential(folder, "write")
    key = STORE.local_key(ctx.home, False)
    account, host, now = credential.account_id, credential.user_id, ctx.wall()
    ctx.state = state = STORE.open_state(ctx.home, True)
    STORE.lock_state(state)
    STORE.settle(state, MODEL.utc_text(now))
    rows = STORE.guard(state, account, host, now, DAILY_CAP)[0]
    body, target, state_key = (
        MODEL.payload(kind, values),
        options.get("meeting"),
        STORE.state_key(state),
    )
    digest = MODEL.payload_digest(state_key, body)
    record = _review(
        ctx, state, (kind, target, account, host, digest, options["expect"]), key, turn
    )
    plan = {"key": key, "body": body, "target": target, "record": record, "turn": turn}
    plan.update(state_key=state_key, digest=digest)
    plan["fingerprint"] = MODEL.fingerprint(state_key, account, host, kind, target, body)
    same = [row for row in rows if row["fingerprint"] == plan["fingerprint"]]
    copies = [row["receipt"] for row in same if row["state"] != "not_sent"]
    repeat = options.get("repeat-of")
    if copies and repeat is None:
        raise Failure("duplicate", receipts=copies[-10:])
    if repeat is not None and (not copies or copies[-1] != repeat):
        raise Failure("repeat_mismatch")
    if ctx.deadline - ctx.clock() < MIN_LEFT:
        raise Failure("deadline_exceeded")
    return plan


def remote_checks(ctx, options, state, plan):
    """Phase R: read-only toward Zoom, still before the receipt. A 429 sets the cooldown."""
    kind, record, key, body = ctx.command, plan["record"], plan["key"], plan["body"]
    account, host = record["account"], record["host"]

    def limited(reply):
        _cooldown(ctx, state, account, host, *MODEL.rate_limit(reply.headers, ctx.wall()))

    try:
        session = REST.authorize(ctx, "write", ROUTES, MODEL.needed_scopes(kind), limited)
        if session.account != account:
            raise Failure("account_mismatch")
        if session.host != host:
            raise Failure("host_mismatch")
        plan["raw"] = None
        if kind == "update":
            raw = REST.api(ctx, "A3", {"meetingId": plan["target"]}, routes=ROUTES)
            plan["raw"] = REST.hosted(raw, session)
            reasons = REST.projected(MODEL.not_writable, raw, session.pmi, ctx.wall())
            if reasons:
                raise Failure("not_writable", reasons=reasons)
            if MODEL.meeting_stamp(key, raw) != options["expect"]:
                raise Failure("stale")
            if MODEL.unchanged(raw, body):
                raise Failure("no_change")
    except Failure as failure:
        if failure.code == "rate_limited":
            limit = (failure.extra.get("retry_after_seconds"), failure.extra.get("limit_type"))
            _cooldown(ctx, state, account, host, *limit)
        raise
    target, expect = plan["target"], options["expect"]
    code = MODEL.confirm_code(key, kind, session.account, session.host, target, body, expect)
    if (
        MODEL.payload_digest(plan["state_key"], body) != record["payload_sha256"]
        or code != options["confirm"]
    ):
        raise Failure("confirm_mismatch")
    if ctx.deadline - ctx.clock() < MIN_DISPATCH:
        raise Failure("deadline_exceeded")
    return session


def new_receipt(ctx, state, plan, repeat):
    """The receipt of this attempt: IDs in clear, content only as keyed digests, no body."""
    kind, now, key, body = ctx.command, MODEL.utc_text(ctx.wall()), plan["key"], plan["body"]
    record, raw = plan["record"], plan["raw"]
    fields = [name for name in ("topic", "agenda", "start_time", "duration") if name in body]
    receipt = {
        "schema": STORE.RECEIPT_SCHEMA,
        "receipt": STORE.new_id(state.receipts),
        "created": now,
    }
    receipt.update(
        updated=now, kind=kind, route="user", account=record["account"], host=record["host"]
    )
    receipt.update(
        key_id=MODEL.key_id(key), meeting_id=plan["target"], fingerprint=plan["fingerprint"]
    )
    receipt.update(payload_sha256=plan["digest"], fields=fields)
    receipt["before"] = (
        {name: MODEL.value_digest(key, name, raw.get(name)) for name in fields} if raw else {}
    )
    receipt["after"] = {name: MODEL.value_digest(key, name, body[name]) for name in fields}
    receipt["match"] = None
    if kind == "create":  # for reconcile: keyed digests, as every field value
        names = ("topic", "start_time", "duration")
        receipt["match"] = {name: MODEL.value_digest(key, name, body[name]) for name in names}
    receipt.update(review=record["review"], review_turn=record["turn"], write_turn=plan["turn"])
    receipt.update(repeat_of=repeat, state="dispatching", stage="dispatch", http_status=None)
    return dict(receipt, zoom_code=None, settings_differ=[], resolution=None)


def finalize(ctx, folder, receipt, **changes):
    """Save the final state; None when it could not be saved (it then stays dispatching)."""
    final = dict(receipt, stage="final", updated=MODEL.utc_text(ctx.wall()), **changes)
    try:
        STORE.save_receipt(folder, final, receipt)
    except Exception:
        return None
    return final


def classify(ctx, reply, session):
    """The receipt changes of a complete reply: 201 created, 204 updated, any other status
    leaves the outcome unknown."""
    status, changes = reply.status, {"http_status": reply.status}
    if ctx.command == "update":
        return dict(changes, state="accepted" if status == 204 else "outcome_unknown")
    if status != 201:
        return dict(changes, state="outcome_unknown")
    try:
        value = REST.reply_object(reply.body)
        number = MODEL.zoom_meeting_id(value.get("id"))
        good = value.get("host_id") == session.host and type(value.get("type")) is int
        good = good and value["type"] == 2
    except (Failure, ValueError, TypeError, AttributeError):
        good = False
    if not good:
        return dict(changes, state="accepted_unverified")
    return dict(
        changes, state="accepted", meeting_id=number, settings_differ=settings_differ(value)
    )


def dispatch(ctx, state, receipt, plan, session):
    """Phase W after the claim: the stop check, one request, its classification."""
    rid, name = receipt["receipt"], "W1" if ctx.command == "create" else "W2"
    if ctx.stop() or ctx.deadline - ctx.clock() < MIN_DISPATCH:
        finalize(ctx, state, receipt, state="not_sent")
        raise Failure("not_sent", receipt=rid)
    values = {"user": "me"} if name == "W1" else {"meetingId": plan["target"]}
    data, success = (
        MODEL.canonical(plan["body"]).encode("ascii"),
        (201,) if name == "W1" else (204,),
    )
    headers = REST.api_headers(ctx, True)
    try:
        reply = REST.exchange(
            ctx, ROUTES, name, values, (), data, headers, success, MAX_WRITE_REPLY, False
        )
    except Failure as failure:
        if failure.sent is False:
            finalize(ctx, state, receipt, state="not_sent")
            raise Failure("not_sent", receipt=rid) from None
        finalize(ctx, state, receipt, state="outcome_unknown")
        raise Failure("outcome_unknown", receipt=rid, http_status=None, zoom_code=None) from None
    changes = classify(ctx, reply, session)
    changes["zoom_code"] = (
        None if reply.status in success else MODEL.error_body(reply.body, False)[0]
    )
    if reply.status == 429:
        with contextlib.suppress(Exception):
            limit = MODEL.rate_limit(reply.headers, ctx.wall())
            _cooldown(ctx, state, receipt["account"], receipt["host"], *limit)
    final = finalize(ctx, state, receipt, **changes)
    if final is None and changes["state"] in ("accepted", "accepted_unverified"):
        raise Failure("receipt_not_finalized", receipt=rid)
    if final is None or final["state"] == "outcome_unknown":
        raise Failure(
            "outcome_unknown", receipt=rid, http_status=reply.status, zoom_code=changes["zoom_code"]
        )
    if final["state"] == "accepted_unverified":
        raise Failure("accepted_unverified", receipt=rid)
    data = {"receipt": rid, "state": final["state"], "meeting_id": final["meeting_id"]}
    data.update({"settings_differ": final["settings_differ"]} if ctx.command == "create" else {})
    return REST.ok(ctx, dict(data, http_status=reply.status), untrusted=False)


def command_write(ctx, options, values):
    """create and update: phases L, R and W of commands.md, in that order."""
    plan = local_checks(ctx, options, values)
    session = remote_checks(ctx, options, ctx.state, plan)
    receipt = new_receipt(ctx, ctx.state, plan, options.get("repeat-of"))
    try:
        STORE.save_receipt(ctx.state, receipt)
    except (OSError, ValueError):
        raise Failure("receipt_not_writable") from None
    try:
        STORE.take_review(ctx.state, plan["record"]["review"])
    except OSError:
        finalize(ctx, ctx.state, receipt, state="not_sent")
        raise Failure("not_sent", receipt=receipt["receipt"]) from None
    ctx.out.write(REST.dump({"event": "claimed", "receipt": receipt["receipt"]}) + "\n")
    ctx.out.flush()
    try:
        return dispatch(ctx, ctx.state, receipt, plan, session)
    except Failure:
        raise
    except Exception:
        final = finalize(ctx, ctx.state, receipt, state="outcome_unknown")
        code = "outcome_unknown" if final is not None else "receipt_not_finalized"
        raise Failure(code, receipt=receipt["receipt"]) from None


def command_whoami(ctx, options, values):
    """The write app's identity and scopes, only in the user's terminal."""
    REST.user_only(ctx)
    session = REST.authorize(ctx, "write", ROUTES, MODEL.needed_scopes("whoami"))
    return REST.ok(ctx, REST.whoami_data(session, "write", ("create", "update")))


def command_resolve(ctx, options, values):
    """Record the user's verdict on one unresolved write; its state never changes."""
    REST.user_only(ctx)
    try:
        ctx.state = state = STORE.open_state(ctx.home, False)
    except STORE.Refused as refused:
        raise Failure(
            "unknown_receipt" if refused.code == "state_missing" else refused.code
        ) from None
    STORE.lock_state(state)
    now = MODEL.utc_text(ctx.wall())
    STORE.settle(state, now)
    rows = [row for row in STORE.receipts(state) if row["receipt"] == options["receipt"]]
    if not rows or not STORE.blocking(rows[0]):
        raise Failure("unknown_receipt")
    receipt = rows[0]
    shown = {key: receipt[key] for key in ("receipt", "kind", "meeting_id", "state", "created")}
    ctx.say("Unresolved write: " + REST.dump(shown))
    ctx.say("Compare it with Zoom first: zoom_review.py reconcile --receipt=" + receipt["receipt"])
    if ctx.ask("Type the receipt ID to resolve it: ") != receipt["receipt"]:
        raise Failure("input_invalid")
    verdict = ctx.ask("Type applied or not_applied: ")
    if verdict not in ("applied", "not_applied"):
        raise Failure("input_invalid")
    final = dict(receipt, updated=now, resolution={"verdict": verdict, "at": now})
    STORE.save_receipt(state, final, receipt)
    data = {
        "receipt": receipt["receipt"],
        "state": final["state"],
        "resolution": final["resolution"],
    }
    return REST.ok(ctx, data, untrusted=False)


HANDLERS = {"create": command_write, "update": command_write, "whoami": command_whoami}
HANDLERS.update({"sign-in": lambda ctx, options, values: REST.sign_in(ctx, "write")})
HANDLERS["resolve"] = command_resolve
PROGRAM = REST.Program(NAME, FORMS, HANDLERS, TURN_WORDS, USER_ONLY, {"repeat-of": TURN_WORDS})


def run(argv, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    return REST.run(argv, program=PROGRAM, **hooks)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME"), stop=lambda: FLAGS["stop"]))
