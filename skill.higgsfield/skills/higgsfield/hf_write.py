"""The generation and the cancel of the Branespace higgsfield skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B hf_write.py generate|cancel ... (commands.md), from a turn's
work folder with that turn's own script copy. generate runs in a turn later than its estimate,
after the user's reply with the confirmation code: phase L checks everything locally; phase P
writes a durable pricing receipt and makes the final price check of the exact request, the first
time the prompt is sent to Higgsfield, and stops above the agreed amount; phase W writes the
receipt durably as dispatching with its stored Idempotency-Key, then sends the one generation
request, never retried. cancel sends one cancel for a queued request of a local receipt, never
twice. This is the only script with the generation and cancel routes. It loads hf_rest.py by
explicit path.
"""

import contextlib
import importlib.util
import os
import signal
import sys

NAME, VERSION = "hf_write.py", "0.1.0"
WORDS = TURN_WORDS = ("generate", "cancel")
GENERATE_FLOOR, MIN_DISPATCH, DUPLICATE_WINDOW, FLAGS = 30, 20, 3600, {"stop": False}
TERMS = ("max-usd", "spend", "send-prompt-to", "expect", "confirm")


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


REST = _rest((NAME, WORDS, TURN_WORDS, (), ("posix",)) if __name__ == "__main__" else None)
MODEL, PROFILES, STORE, WIRE = REST.MODEL, REST.PROFILES, REST.STORE, REST.WIRE
Failure = REST.Failure

# Command word: its documented option sequences, in order. The tests import this table.
_ALL = PROFILES.PROFILES.values() if PROFILES is not None else ()
FORMS = {
    "generate": tuple(
        sorted(
            {
                TERMS + repeat + ("profile",) + profile["options"] + ("prompt",)
                for profile in _ALL
                for repeat in ((), ("repeat-of",))
            }
        )
    ),
    "cancel": (("receipt",),),
}
SUBMIT_CODES = {400: "submit_refused", 422: "submit_refused", 401: "key_rejected"}
SUBMIT_CODES.update(
    {403: "insufficient_credits", 404: "model_unavailable", 423: "model_unavailable"}
)
CANCEL_CODES = {400: "cancel_too_late", 401: "key_rejected", 404: "request_not_found"}


def shape(command, given, profile):
    """The one option sequence generate accepts for this profile: the terms first, the optional
    repeat, the profile's own options, the prompt last."""
    repeat = ("repeat-of",) if "repeat-of" in given else ()
    return TERMS + repeat + ("profile",) + profile["options"] + ("prompt",)


def _on_signal(signum, frame):
    """SIGTERM or SIGINT only sets a flag; generate checks it before each request."""
    FLAGS["stop"] = True


def review_lookup(ctx, turn, name, spec, found, key_fp, options):
    """Step 8: the review of this exact request, key and repeat, from an earlier turn."""
    wanted = (
        name,
        spec["route"],
        found.body_sha,
        options["expect"],
        key_fp,
        options.get("repeat-of"),
    )
    keys = ("profile", "route", "body_sha", "expect", "key_fp", "repeat_of")
    rows = [row for row in STORE.reviews(ctx.state) if tuple(row[k] for k in keys) == wanted]
    if not rows:
        raise Failure("review_missing")
    if STORE.epoch(rows[-1]["expires"]) <= ctx.wall():
        raise Failure("review_expired")
    born = STORE.born(os.path.dirname(os.path.realpath(ctx.cwd)))  # whole seconds: one later
    if rows[-1]["turn"] == turn or born is None or born < STORE.epoch(rows[-1]["created"]) + 1:
        raise Failure("review_same_turn")
    return rows[-1]


def finish(ctx, receipt, **changes):
    """Save the receipt's next state; None when it could not be saved."""
    new = dict(receipt, updated=ctx.now(), **changes)
    try:
        return REST.save(ctx, new, receipt, "receipt_not_writable")
    except Failure:
        return None


def not_sent(ctx, receipt, reason, **extra):
    """The receipt ends as not_sent with its reason; the result is not_sent (exit 10)."""
    final = finish(
        ctx, receipt, state="not_sent", stage="final", reason=reason, pending_body=None, **extra
    )
    ctx.receipt = (receipt["receipt"], "not_sent" if final else receipt["state"])
    return final


def local_checks(ctx, options, values):
    """Phase L: no request; nothing written but the lock and the settling of dead attempts."""
    turn, name = REST.turn(ctx), options["profile"]
    spec, amount = PROFILES.PROFILES[name], options["max-usd"]
    if options["spend"] != MODEL.spend_text(amount):
        raise Failure("acknowledgement_mismatch", option="spend")
    if options["send-prompt-to"] != spec["parties"]:
        raise Failure("acknowledgement_mismatch", option="send-prompt-to")
    if values["max-usd"] > MODEL.MAX_USD_CEILING:
        raise Failure("max_above_ceiling", max_usd=amount, ceiling="5.00")
    REST.read_key(ctx)
    REST.open_root(ctx, True)
    REST.check_marker(ctx)
    state_key = STORE.state_key(ctx.state)
    rows = STORE.receipts(ctx.state)
    STORE.blocked_guard(rows)
    STORE.cap_guard(ctx.state, rows, spec["kind"], ctx.wall())
    found = REST.bodies(state_key, name, values)
    key_fp = MODEL.key_fp(state_key, ctx.key[0])
    record = review_lookup(ctx, turn, name, spec, found, key_fp, options)
    STORE.duplicate_guard(
        rows, found.fingerprint, options.get("repeat-of"), ctx.wall(), DUPLICATE_WINDOW
    )
    if amount != record["max_usd"]:
        raise Failure("max_not_agreed", max_usd=record["max_usd"])
    parts = (state_key, record["review"], name, spec["route"], found.real, PROFILES.PLACEHOLDER_ID)
    parts += (found.priced_sha, record["estimate_usd"], record["max_usd"], options["expect"])
    code = MODEL.confirm_code(*parts, options.get("repeat-of"))
    if code != options["confirm"] or MODEL.sha256(code) != record["confirm_sha256"]:
        raise Failure("confirm_mismatch")
    if ctx.deadline - ctx.clock() < GENERATE_FLOOR:
        raise Failure("deadline_exceeded")
    return {
        "turn": turn,
        "name": name,
        "spec": spec,
        "found": found,
        "key_fp": key_fp,
        "record": record,
    }


def new_receipt(ctx, plan, options):
    """Step 13: the pricing receipt, with a fresh Idempotency-Key, durable before anything is
    sent."""
    record, found, spec, now = plan["record"], plan["found"], plan["spec"], ctx.now()
    receipt = {"schema": STORE.SCHEMA + "receipt.v1", "receipt": STORE.new_id(ctx.state.receipts)}
    receipt.update(created=now, updated=now)
    receipt.update(
        kind=spec["kind"], profile=plan["name"], route=spec["route"], key_fp=plan["key_fp"]
    )
    receipt.update(review=record["review"], review_turn=record["turn"], generate_turn=plan["turn"])
    receipt.update(repeat_of=options.get("repeat-of"), body_sha=found.body_sha)
    receipt.update(fingerprint=found.fingerprint, placeholder=record["placeholder"])
    receipt.update(priced_sha=record["priced_sha"], estimate_usd=record["estimate_usd"])
    receipt.update(max_usd=record["max_usd"], fresh_usd=None, fresh_credits=None)
    receipt["idempotency_key"] = ctx.uuid() if ctx.uuid else STORE.new_uuid()
    receipt.update(pending_body=None, state="pricing", stage="price_check", reason=None)
    receipt.update(http_status=None, correlation_id=None, request_id=None, provider_status=None)
    receipt.update(provider_checked=None, outputs=None, cancellation=dict(STORE.NO_CANCEL))
    receipt.update(results=[], replays=[], resolution=None)
    return REST.save(ctx, receipt, None, "receipt_not_writable")


def price_check(ctx, plan, receipt, values):
    """Phase P, steps 14 and 15: the exact request priced; stops above the agreed amount."""
    rid, record = receipt["receipt"], plan["record"]
    try:
        usd, credits, reply = REST.price(ctx, plan["spec"]["route"], plan["found"].real, "exact")
    except Failure as failure:
        status, correlation = failure.extra.get("http_status"), failure.extra.get("correlation_id")
        if failure.code == "estimate_refused":
            not_sent(
                ctx, receipt, "estimate_refused", http_status=status, correlation_id=correlation
            )
            void(ctx, record)
            extra = {"http_status": status, "correlation_id": correlation}
            raise Failure("not_sent", reason="estimate_refused", receipt=rid, **extra) from None
        code = failure.http if type(failure.http) is int else None
        final = not_sent(
            ctx, receipt, "price_check_failed", http_status=code, correlation_id=correlation
        )
        extra = dict(failure.extra, receipt=rid)
        if failure.code == "credential_reflected":
            extra["receipt_state"] = "not_sent" if final else "pricing"
        raise Failure(failure.code, **extra) from None
    if usd[0] > values["max-usd"]:
        changes = {"fresh_usd": usd[1], "fresh_credits": credits[1], "http_status": reply.status}
        not_sent(ctx, receipt, "price_above_max", correlation_id=reply.correlation, **changes)
        void(ctx, record)
        raise Failure(
            "not_sent", reason="price_above_max", usd=usd[1], max_usd=record["max_usd"], receipt=rid
        )
    return usd, credits


def void(ctx, record):
    """The review of a refused agreement can never be reused."""
    with contextlib.suppress(OSError):
        STORE.take_review(ctx.state, record["review"])


def stopped(ctx, minimum):
    if ctx.stop():
        return "stopped"
    return "deadline" if ctx.deadline - ctx.clock() < minimum else None


def classify(reply):
    """7.7: the receipt changes of a complete generation reply, and the failure, if any."""
    status, changes = (
        reply.status,
        {"http_status": reply.status, "correlation_id": reply.correlation},
    )
    extra = {"http_status": status, "correlation_id": reply.correlation}
    if status in (200, 201, 202):
        try:
            value = MODEL.strict_json(reply.body)
        except (ValueError, UnicodeError):
            value = None
        request_id, provider = MODEL.submission(value, WIRE.API_ORIGIN)
        if provider is not None:
            changes.update(
                state="submitted",
                request_id=request_id,
                provider_status=provider,
                pending_body=None,
            )
            return changes, None
        return dict(
            changes, state="accepted_unverified", request_id=request_id
        ), "accepted_unverified"
    if status in SUBMIT_CODES:
        return dict(changes, state="refused", pending_body=None), Failure(
            SUBMIT_CODES[status], **extra
        )
    return dict(changes, state="outcome_unknown"), "outcome_unknown"


def dispatch(ctx, plan, receipt):
    """Phase W after the claim: the stop and time check, one request G, its classification."""
    rid = receipt["receipt"]
    reason = stopped(ctx, MIN_DISPATCH)
    if reason is not None:
        not_sent(ctx, receipt, reason)
        raise Failure("not_sent", reason=reason, receipt=rid)
    body, route = receipt["pending_body"].encode("ascii"), receipt["route"]
    keywords = {"route": route, "body": body, "idempotency": receipt["idempotency_key"]}
    try:
        reply = WIRE.exchange(
            ctx, ctx.key, "G", prompt="exact", success=(200, 201, 202), **keywords
        )
    except WIRE.Fault as fault:
        if fault.sent is False:
            reason = (
                "deadline"
                if fault.code == "deadline_exceeded"
                else "tls_failed"
                if fault.tls
                else "connect_failed"
            )
            not_sent(ctx, receipt, reason)
            raise Failure("not_sent", reason=reason, receipt=rid) from None
        state = (
            "accepted_unverified"
            if fault.status in (200, 201, 202) and fault.code == "bad_response"
            else "outcome_unknown"
        )
        reply = WIRE.Reply(fault.status or 0, {}, None, None, fault.reflected)
        changes, failure = {"state": state, "http_status": fault.status}, state
    else:
        changes, failure = classify(reply)
    if changes["state"] == "submitted":
        changes["provider_checked"] = ctx.now()
    final = finish(ctx, receipt, stage="final", **changes)
    if final is None:
        ctx.receipt = (rid, receipt["state"])
        raise Failure("receipt_not_finalized", receipt=rid)
    if reply.reflected:
        raise REST.reflected_hit(ctx, reply.reflected)
    if isinstance(failure, Failure):
        raise failure
    if failure == "accepted_unverified":
        raise Failure("accepted_unverified", receipt=rid)
    if failure == "outcome_unknown":
        raise Failure(
            "outcome_unknown",
            receipt=rid,
            http_status=final["http_status"],
            correlation_id=final["correlation_id"],
        )
    data = {"receipt": rid, "state": "submitted", "request_id": final["request_id"]}
    data.update(
        provider_status=final["provider_status"], profile=final["profile"], kind=final["kind"]
    )
    data.update(
        estimate_usd=final["estimate_usd"], fresh_usd=final["fresh_usd"], max_usd=final["max_usd"]
    )
    data.update(
        http_status=final["http_status"], correlation_id=final["correlation_id"], next="status"
    )
    return REST.ok(ctx, data, untrusted=final["correlation_id"] is not None)


def command_generate(ctx, options, values):
    """generate: phases L, P and W of commands.md, in that order."""
    plan = local_checks(ctx, options, values)
    receipt = new_receipt(ctx, plan, options)
    usd, credits = price_check(ctx, plan, receipt, values)
    reason = stopped(ctx, MIN_DISPATCH)
    if reason is not None:
        not_sent(ctx, receipt, reason, fresh_usd=usd[1], fresh_credits=credits[1])
        raise Failure("not_sent", reason=reason, receipt=receipt["receipt"])
    changes = {"state": "dispatching", "stage": "dispatch", "pending_body": plan["found"].real}
    changes.update(fresh_usd=usd[1], fresh_credits=credits[1], updated=ctx.now())
    receipt = REST.save(ctx, dict(receipt, **changes), receipt, "receipt_not_writable")
    try:
        STORE.take_review(ctx.state, plan["record"]["review"])
    except OSError:
        not_sent(ctx, receipt, "review_not_consumed")
        raise Failure(
            "not_sent", reason="review_not_consumed", receipt=receipt["receipt"]
        ) from None
    REST.claim(ctx, receipt["receipt"])
    try:
        return dispatch(ctx, plan, receipt)
    except Failure:
        raise
    except Exception:
        final = finish(ctx, receipt, state="outcome_unknown", stage="final")
        code = "outcome_unknown" if final is not None else "receipt_not_finalized"
        raise Failure(code, receipt=receipt["receipt"]) from None


def command_cancel(ctx, options, values):
    """8.2: one cancel of a queued request of a local receipt, in one approval, never twice."""
    REST.turn(ctx)
    REST.read_key(ctx)
    REST.open_root(ctx, True)
    REST.check_marker(ctx)
    receipt = REST.find_receipt(ctx, options["receipt"])
    REST.submitted(receipt)
    if receipt["cancellation"]["state"] not in ("none", "not_sent"):
        raise Failure("cancel_done")
    status, _, urls = REST.read_status(ctx, receipt)
    receipt = REST.update_status(ctx, receipt, status, urls)
    if status != "queued":
        raise Failure("not_queued", status=status)
    cancellation = {"state": "dispatching", "at": ctx.now(), "http_status": None}
    receipt = REST.save(ctx, dict(receipt, cancellation=cancellation, updated=ctx.now()), receipt)
    rid, request_id = receipt["receipt"], receipt["request_id"]
    try:
        reply = WIRE.exchange(ctx, ctx.key, "C", request_id=request_id, success=(202,))
    except WIRE.Fault as fault:
        state = "not_sent" if fault.sent is False else "unknown"
        REST.save(
            ctx,
            dict(receipt, cancellation=dict(cancellation, state=state), updated=ctx.now()),
            receipt,
        )
        if fault.reflected:
            raise REST.reflected_hit(ctx, fault.reflected) from None
        code = (
            ("tls_failed" if fault.tls else "network_error")
            if state == "not_sent"
            else "cancel_unknown"
        )
        raise Failure(code) from None
    extra = {"http_status": reply.status, "correlation_id": reply.correlation}
    state = {202: "accepted", 400: "too_late", 401: "refused", 404: "refused"}.get(
        reply.status, "unknown"
    )
    final = dict(cancellation, state=state, http_status=reply.status or None)
    receipt = REST.save(ctx, dict(receipt, cancellation=final, updated=ctx.now()), receipt)
    if reply.reflected:
        raise REST.reflected_hit(ctx, reply.reflected)
    if state == "unknown":
        raise Failure("cancel_unknown")
    if state != "accepted":
        raise Failure(CANCEL_CODES[reply.status], **extra)
    data = {"receipt": rid, "request_id": request_id, "cancellation": final, "next": "status"}
    data.update(extra)
    return REST.ok(ctx, data, untrusted=reply.correlation is not None)


HANDLERS = {"generate": command_generate, "cancel": command_cancel}
PROGRAM = REST.Program(NAME, FORMS, HANDLERS, TURN_WORDS, (), ("posix",), shape)


def run(argv, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    return REST.run(argv, program=PROGRAM, **hooks)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME"), stop=lambda: FLAGS["stop"]))
