"""The one draft command of the Branespace mailopoly skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B mailopoly_draft.py draft ... (commands.md), from a turn
later than the review's. This is the only script whose route table lets an M1 carry a tools/call
for a tool the user activated as draft. Every local and remote check runs before a durable
receipt is written; then exactly one tools/call is sent and never retried, and every doubt
becomes outcome_unknown, which blocks every tool call until the user runs resolve in their own
terminal. It loads mailopoly_read.py by explicit path, which loads the other modules.
"""

import contextlib
import importlib.util
import os
import signal
import sys

NAME, VERSION = "mailopoly_draft.py", "0.1.0"
WORDS, TURN_WORDS, USER_ONLY = ("draft", "resolve"), ("draft",), ("resolve",)
DAILY_CAP, MIN_LOCAL, MIN_DISPATCH, DEFAULT_PAUSE, MAX_PAUSE = 20, 45, 30, 60, 86400
FLAGS = {"stop": False}


def _read(program):
    """Load mailopoly_read.py from this script's own folder by explicit path. In a real run,
    PROGRAM makes it run its self-check for this script before anything loads OpenSSL."""
    folder = os.path.dirname(os.path.abspath(__file__))
    spec = importlib.util.spec_from_file_location(
        "mailopoly_read", os.path.join(folder, "mailopoly_read.py")
    )
    module = importlib.util.module_from_spec(spec)
    if program is not None:
        module.PROGRAM = program
    spec.loader.exec_module(module)
    return module


READ = _read((NAME, WORDS, TURN_WORDS, USER_ONLY) if __name__ == "__main__" else None)
MODEL, STORE, WIRE, Failure = READ.MODEL, READ.STORE, READ.WIRE, READ.Failure

# Command word: its documented option sequences, in order. The tests import this table.
FORMS = {"draft": (("tool", "expect", "confirm", "args"),), "resolve": (("receipt",),)}
# The only route table whose M1 may carry a tools/call for a draft tool.
ROUTES = WIRE.table("M1", "M2", "T1", calls=("draft",)) if WIRE is not None else None


def _on_signal(signum, frame):
    """SIGTERM or SIGINT only sets a flag; the draft checks it once before it connects."""
    FLAGS["stop"] = True


def pause(ctx, state, seconds):
    """The cooldown after a 429: Mailopoly's wait, or 60 seconds, at most a day ahead."""
    now = ctx.wall()
    until = int(now) + min(MAX_PAUSE, DEFAULT_PAUSE if seconds is None else seconds)
    with contextlib.suppress(Exception):
        STORE.set_cooldown(state, until, now)


def _review(ctx, state, wanted, key, turn, repeat):
    """Step 10: the review of this exact draft under the current key and sign-in, unexpired,
    from an earlier turn whose folder was made at least one second after it, for the same repeat
    (S6: a repeat needs a review of its own)."""
    rows = [row for row in STORE.reviews(state) if row["key_id"] == MODEL.key_id(key)]
    rows = [
        row
        for row in rows
        if (row["tool"], row["payload_sha256"], row["expect"], row["generation"]) == wanted
    ]
    if not rows:
        raise Failure("review_missing")
    if rows[-1]["repeat_of"] != repeat:
        raise Failure("repeat_mismatch")
    if MODEL.epoch(rows[-1]["expires"]) <= ctx.wall():
        raise Failure("review_expired")
    born = STORE.born(os.path.dirname(os.path.realpath(ctx.cwd)))
    if rows[-1]["turn"] == turn or born is None or born < MODEL.epoch(rows[-1]["created"]) + 1:
        raise Failure("review_same_turn")
    return rows[-1]


def local_checks(ctx, options, values):
    """Phase L, steps 1 to 12: no network; nothing written but the lock and the settling of dead
    attempts."""
    turn, name, arguments = READ.turn(ctx), options["tool"], values["args"]
    record = READ.sign_in_files(ctx)[1]
    READ.need_scope(record, "write")
    key = STORE.local_key(ctx.home, False)
    ctx.state = state = STORE.open_state(ctx.home, True)
    STORE.lock_state(state)
    now = ctx.wall()
    STORE.settle(state, MODEL.utc_text(now))
    rows = STORE.guard(state, now, DAILY_CAP)[0]
    entry = STORE.activations(state).get(name)
    if entry is None:
        raise Failure("not_activated")
    if entry["category"] != "draft":
        raise Failure("wrong_category")
    READ.allowed_keys(arguments, entry)
    state_key = STORE.state_key(state)
    digest = MODEL.payload_digest(state_key, name, arguments)
    wanted = (name, digest, options["expect"], record["generation"])
    review = _review(ctx, state, wanted, key, turn, options.get("repeat-of"))
    plan = {"key": key, "entry": entry, "review": review, "turn": turn, "digest": digest}
    plan["fingerprint"] = MODEL.fingerprint(state_key, name, arguments)
    STORE.repeat_guard(rows, plan["fingerprint"], options.get("repeat-of"))
    if ctx.deadline - ctx.clock() < MIN_LOCAL:
        raise Failure("deadline_exceeded")
    return plan


def remote_checks(ctx, options, values, plan):
    """Phase R, steps 13 to 17: read-only toward Mailopoly, still before the receipt. A 429 on
    any request, the refresh included, sets the cooldown."""
    name, arguments = options["tool"], values["args"]
    try:
        token = READ.token_step(
            ctx,
            ROUTES,
            lambda reply: pause(ctx, ctx.state, MODEL.retry_after(reply.headers, ctx.wall())),
        )
        READ.need_scope(token.record, "write")
        session = READ.open_session(ctx, ROUTES, token)
        requested = token.record["scope_source"] == "requested"
        tool = READ.readmit(ctx, session, name, plan["entry"], "draft", requested, arguments)
    except (Failure, WIRE.Fault) as failure:
        if failure.code == "rate_limited":
            pause(ctx, ctx.state, failure.extra.get("retry_after_seconds"))
        raise
    generation, digest = token.record["generation"], tool.descriptor.hash
    if MODEL.stamp(plan["key"], generation, name, digest) != options["expect"]:
        raise Failure("stale")
    repeat = options.get("repeat-of")
    code = MODEL.confirm_code(
        plan["key"], generation, name, digest, arguments, options["expect"], repeat
    )
    if plan["digest"] != plan["review"]["payload_sha256"] or code != options["confirm"]:
        raise Failure("confirm_mismatch")
    if ctx.deadline - ctx.clock() < MIN_DISPATCH:
        raise Failure("deadline_exceeded")
    return token, session, tool


def new_receipt(ctx, options, values, plan, token):
    """The receipt of this attempt: IDs, times, states and key names in clear, the payload and
    the fingerprint only as digests keyed with state.key; no argument value."""
    now, review = MODEL.utc_text(ctx.wall()), plan["review"]
    receipt = {"schema": STORE.SCHEMA + "receipt.v1", "receipt": STORE.new_id(ctx.state.receipts)}
    receipt.update(created=now, updated=now, tool=options["tool"], hash=plan["entry"]["hash"])
    receipt.update(generation=token.record["generation"], key_id=MODEL.key_id(plan["key"]))
    receipt.update(review=review["review"], review_turn=review["turn"], draft_turn=plan["turn"])
    receipt.update(fingerprint=plan["fingerprint"], payload_sha256=plan["digest"])
    receipt.update(arg_keys=sorted(values["args"]), repeat_of=options.get("repeat-of"))
    receipt.update(state="dispatching", stage="dispatch", http_status=None, rpc_code=None)
    return dict(receipt, tool_error=None, output_check=None, list_changed=False, resolution=None)


def finalize(ctx, receipt, **changes):
    """Save the final state; None when it could not be saved (it then stays dispatching)."""
    final = dict(receipt, stage="final", updated=MODEL.utc_text(ctx.wall()), **changes)
    try:
        STORE.save_receipt(ctx.state, final, receipt)
    except Exception:
        return None
    return final


def classify(tool, status, answer):
    """11.6: the receipt changes of a complete reply."""
    if status != 200:
        return {"state": "outcome_unknown", "http_status": status}
    changes = {"http_status": status}
    if "error" in answer:
        code = answer["error"].get("code") if isinstance(answer["error"], dict) else None
        return dict(changes, state="outcome_unknown", rpc_code=code if type(code) is int else None)
    result = answer.get("result")
    if isinstance(result, dict) and result.get("isError") is True:
        return dict(changes, state="outcome_unknown", tool_error=True)
    try:
        structured = MODEL.tool_result(answer)[2]
    except ValueError:
        return dict(changes, state="accepted_unverified", tool_error=False)
    check = READ.output_check(tool, structured)
    state = "accepted_unverified" if check in ("invalid", "missing") else "accepted"
    return dict(changes, state=state, tool_error=False, output_check=check)


def _reply(ctx, answer, envelope, data):
    """The accepted draft's reply, projected and scrubbed as a read result; null with
    reply_omitted when it does not fit or meets the deadline. The receipt is already final."""
    texts, blocks, structured, _ = MODEL.tool_result(answer)
    shown, reply = MODEL.Shown(READ.deadline_check(ctx)), {}
    try:
        MODEL.projection(shown, texts, blocks, structured, ("reply",), into=reply)
        data["reply"] = reply
        MODEL.fit(envelope, reply, shown, ctx.budget - READ.BUDGET_MARGIN, READ.deadline_check(ctx))
    except Failure:
        data.update(reply=None, reply_omitted="deadline")
    except ValueError:
        data.update(reply=None, reply_omitted="too_large")
    envelope["truncated"] = envelope["truncated"] and data["reply"] is not None


def dispatch(ctx, options, values, receipt, session, tool, token):
    """Phase W after the claim: the stop check, connect(), one request, its classification, the
    final receipt, then the reflection check, which never changes the class."""
    rid = receipt["receipt"]
    if ctx.stop() or ctx.deadline - ctx.clock() < MIN_DISPATCH:
        finalize(ctx, receipt, state="not_sent")
        raise Failure("not_sent", receipt=rid)
    try:
        status, head, answer = session.call("draft", options["tool"], values["args"])
    except WIRE.Fault as fault:
        if fault.sent is False:
            finalize(ctx, receipt, state="not_sent")
            raise Failure("not_sent", receipt=rid) from None
        finalize(ctx, receipt, state="outcome_unknown", list_changed=session.changed)
        raise Failure("outcome_unknown", receipt=rid) from None
    changes = dict(classify(tool, status, answer), list_changed=session.changed)
    if status == 429:
        pause(ctx, ctx.state, MODEL.retry_after(head, ctx.wall()))
    final = finalize(ctx, receipt, **changes)
    shown_state = final["state"] if final is not None else "dispatching"
    try:
        READ.reflect(ctx, session.raw)
    except Failure as failure:
        raise Failure(
            failure.code, receipt=rid, receipt_state=shown_state, **failure.extra
        ) from None
    if final is None:
        raise Failure("receipt_not_finalized", receipt=rid)
    if final["state"] == "outcome_unknown":
        extra = {key: final[key] for key in ("http_status", "rpc_code", "tool_error")}
        raise Failure("outcome_unknown", receipt=rid, **extra)
    if final["state"] == "accepted_unverified":
        raise Failure("accepted_unverified", receipt=rid)
    data = {
        "receipt": rid,
        "state": final["state"],
        "http_status": status,
        "output_check": final["output_check"],
    }
    data.update(
        reply=None,
        reply_omitted=None,
        session={"protocol_version": session.version, "closed": "skipped"},
    )
    data["token"] = READ.token_block(ctx, token)
    envelope = READ.ok(ctx, data)
    _reply(ctx, answer, envelope, data)
    data["session"]["closed"] = ctx.end_session()
    return envelope


def command_draft(ctx, options, values):
    """11.5: phases L, R and W, in that order."""
    plan = local_checks(ctx, options, values)
    token, session, tool = remote_checks(ctx, options, values, plan)
    receipt = new_receipt(ctx, options, values, plan, token)
    try:
        STORE.save_receipt(ctx.state, receipt)
    except Exception:
        raise Failure("receipt_not_writable") from None
    try:
        STORE.take_review(ctx.state, plan["review"]["review"])
    except OSError:
        finalize(ctx, receipt, state="not_sent")
        raise Failure("not_sent", receipt=receipt["receipt"]) from None
    ctx.out.write(READ.dump({"event": "claimed", "receipt": receipt["receipt"]}) + "\n")
    ctx.out.flush()
    try:
        return dispatch(ctx, options, values, receipt, session, tool, token)
    except Failure:
        raise
    except Exception:
        final = finalize(ctx, receipt, state="outcome_unknown")
        code = "outcome_unknown" if final is not None else "receipt_not_finalized"
        raise Failure(code, receipt=receipt["receipt"]) from None


def command_resolve(ctx, options, values):
    """Record the user's verdict on one blocking receipt; its state never changes. The block
    lifts once no other receipt blocks."""
    READ.user_only(ctx)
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
    shown = {key: receipt[key] for key in ("receipt", "tool", "state", "created", "http_status")}
    ctx.say("Unresolved draft: " + READ.dump(shown))
    ctx.say(MODEL.HOW_TO_CHECK)
    if ctx.ask("Type the receipt ID to resolve it: ") != receipt["receipt"]:
        raise Failure("input_invalid")
    verdict = ctx.ask("Type saved or not_saved: ")
    if verdict not in STORE.VERDICTS:
        raise Failure("input_invalid")
    final = dict(receipt, updated=now, resolution={"verdict": verdict, "at": now})
    STORE.save_receipt(state, final, receipt)
    others = [row for row in STORE.receipts(state) if STORE.blocking(row)]
    data = {
        "receipt": receipt["receipt"],
        "state": final["state"],
        "resolution": final["resolution"],
    }
    return READ.ok(ctx, dict(data, blocked=bool(others)), untrusted=False)


HANDLERS = {"draft": command_draft, "resolve": command_resolve}
PROGRAM = READ.Program(NAME, FORMS, HANDLERS, TURN_WORDS, USER_ONLY, {"repeat-of": TURN_WORDS})


def run(argv, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    return READ.run(argv, program=PROGRAM, **hooks)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME"), stop=lambda: FLAGS["stop"]))
