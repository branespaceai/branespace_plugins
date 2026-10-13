"""Draft reviews, receipts and reconcile of the Branespace mailopoly skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B mailopoly_review.py COMMAND --name=value ... (commands.md).
review lists the catalog in its own session, checks one draft against the tool the user activated
as draft, prints the exact request, a stamp and a confirmation code, and records the review; it
never calls a tool. mailopoly_draft.py saves the draft in a later turn. receipts lists the draft
receipts and the notes of uncertain reads without the network; reconcile shows one of them with a
catalog-only session on the cached token, and writes nothing. It loads mailopoly_read.py by
explicit path, which loads the other modules.
"""

import importlib.util
import json
import os
import sys

NAME, VERSION = "mailopoly_review.py", "0.1.0"
WORDS, TURN_WORDS = ("review", "receipts", "reconcile"), ("review",)
REVIEW_SECONDS, DAILY_CAP, MAX_RECEIPTS, MAX_NOTES = 900, 20, 50, 20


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


READ = _read((NAME, WORDS, TURN_WORDS, ()) if __name__ == "__main__" else None)
MODEL, STORE, WIRE, Failure = READ.MODEL, READ.STORE, READ.WIRE, READ.Failure

# Command word: its documented option sequences, in order. The tests import this table.
FORMS = {"review": (("tool", "args"),), "receipts": ((),), "reconcile": (("receipt",),)}
# review and reconcile never call a tool: their M1 carries no call category.
ROUTES = WIRE.table("M1", "M2", "T1") if WIRE is not None else None
RECEIPT_ROW = ("receipt", "tool", "state", "resolution", "created", "updated", "http_status")
RECEIPT_ROW += ("rpc_code", "tool_error", "output_check")
NOTE_ROW = ("note", "created", "tool", "code", "http_status")


def _early(ctx):
    """The refusals a draft would meet, read without the lock, so that the user never agrees to
    a draft that cannot run; a missing state folder refuses nothing."""
    try:
        state = STORE.open_state(ctx.home, False)
    except STORE.Refused as refused:
        if refused.code == "state_missing":
            return
        raise
    try:
        STORE.guard(state, ctx.wall(), DAILY_CAP)
    finally:
        state.close()


def _text_checks(value, path=()):
    """Per string pointer with characters outside ASCII: their count and the scripts."""
    found = {}
    if isinstance(value, dict):
        for key in sorted(value):
            found.update(_text_checks(value[key], path + (key,)))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.update(_text_checks(item, path + (index,)))
    elif isinstance(value, str) and not value.isascii():
        found[MODEL.pointer(path)] = MODEL.text_checks(value)
    return found


def glyphs(value):
    """Compact JSON with sorted keys that keeps every glyph, as the approval dialog shows it."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def command_review(ctx, options, values):
    """11.3: steps 1 to 8; no tools/call is ever sent."""
    turn, name, arguments = READ.turn(ctx), options["tool"], values["args"]
    READ.need_scope(READ.sign_in_files(ctx)[1], "write")
    key = STORE.local_key(ctx.home, True)
    _early(ctx)
    entry = READ.stored_activations(ctx.home).get(name)
    if entry is None:
        raise Failure("not_activated")
    if entry["category"] != "draft":
        raise Failure("wrong_category")
    READ.allowed_keys(arguments, entry)
    token = READ.token_step(ctx, ROUTES)
    READ.need_scope(token.record, "write")
    session = READ.open_session(ctx, ROUTES, token)
    requested = token.record["scope_source"] == "requested"
    tool = READ.readmit(ctx, session, name, entry, "draft", requested, arguments)
    generation, digest, repeat = (
        token.record["generation"],
        tool.descriptor.hash,
        options.get("repeat-of"),
    )
    expect = MODEL.stamp(key, generation, name, digest)
    confirm = MODEL.confirm_code(key, generation, name, digest, arguments, expect, repeat)
    now = ctx.wall()
    ctx.state = STORE.open_state(ctx.home, True)
    STORE.lock_state(ctx.state)
    STORE.settle(ctx.state, MODEL.utc_text(now))
    rows, today = STORE.guard(ctx.state, now, DAILY_CAP)
    state_key = STORE.state_key(ctx.state)
    STORE.repeat_guard(rows, MODEL.fingerprint(state_key, name, arguments), repeat)
    record = {"schema": STORE.SCHEMA + "review.v1", "review": STORE.new_id(ctx.state.reviews)}
    record.update(
        created=MODEL.utc_text(now), expires=MODEL.utc_text(now + REVIEW_SECONDS), turn=turn
    )
    record.update(tool=name, hash=digest, generation=generation, key_id=MODEL.key_id(key))
    record.update(payload_sha256=MODEL.payload_digest(state_key, name, arguments), expect=expect)
    record.update(
        confirm_sha256=MODEL.sha256(confirm), arg_keys=sorted(arguments), repeat_of=repeat
    )
    STORE.put_review(ctx.state, record, now, MODEL.epoch)
    STORE.close(ctx.state.lock)
    ctx.state.lock = None
    display = [
        {"key": k, "kind": "text", "value": v}
        if isinstance(v, str)
        else {"key": k, "kind": "json", "value": glyphs(v)}
        for k, v in sorted(arguments.items())
    ]
    tail = [
        "draft",
        "--tool=" + name,
        "--expect=" + expect,
        "--confirm=" + confirm,
        "--args=" + glyphs(arguments),
    ] + (["--repeat-of=" + repeat] if repeat is not None else [])
    data = {
        "tool": name,
        "hash": digest,
        "request": {"name": name, "arguments": arguments},
        "display": display,
    }
    data.update(
        text_checks=_text_checks(arguments), expect=expect, confirm=confirm, review=record["review"]
    )
    data["repeat_of"] = repeat
    data.update(
        expires_in_seconds=REVIEW_SECONDS, draft_tail=tail, drafts_today=today, daily_cap=DAILY_CAP
    )
    data.update(disclosure=MODEL.DISCLOSURE, token=READ.token_block(ctx, token))
    ctx.end_session()
    return READ.ok(ctx, data, untrusted=False)


def _open(ctx):
    try:
        ctx.state = STORE.open_state(ctx.home, False)
    except STORE.Refused as refused:
        if refused.code == "state_missing":
            return None
        raise
    return ctx.state


def command_receipts(ctx, options, values):
    """The newest 50 receipts and 20 notes, without the network or a credential; the state
    folder is never created here."""
    data = {"rows": [], "unresolved": 0, "blocked": False, "uncertain_reads": []}
    data.update(uncertain_reads_total=0, state_folder="missing")
    state = _open(ctx)
    if state is None:
        return READ.ok(ctx, data, untrusted=False)
    rows = STORE.receipts(state)
    data["rows"] = [
        {key: row[key] for key in RECEIPT_ROW} for row in reversed(rows[-MAX_RECEIPTS:])
    ]
    data["unresolved"] = sum(1 for row in rows if STORE.blocking(row))
    data["blocked"] = data["unresolved"] > 0
    notes = STORE.notes(state, MAX_NOTES)
    data["uncertain_reads"] = [{key: note[key] for key in NOTE_ROW} for note in notes]
    data.update(uncertain_reads_total=len(STORE.note_names(state)), state_folder="ok")
    return READ.ok(ctx, data, untrusted=False)


def _catalog(ctx, tool, digest):
    """reconcile's catalog part: the cached token only, never refreshed and never cleared; no
    tool call. (catalog, reason, tool present, hash unchanged)."""
    token = READ.cached_token(ctx)
    if token is None:
        return "skipped", "no_cached_token", None, None
    ctx.session = WIRE.Session(ctx, ROUTES, token.access, True)
    try:
        ctx.session.initialize()
    except WIRE.Fault as fault:
        if fault.code != "token_rejected":
            raise
        return "token_rejected", None, None, None
    tools, _ = READ.catalog(ctx, ctx.session)
    found = [item for item in tools if item.descriptor.name == tool]
    ctx.end_session()
    return "checked", None, bool(found), (found[0].descriptor.hash == digest) if found else None


def command_reconcile(ctx, options, values):
    """One receipt or note against Mailopoly's catalog now; never a tool call, nothing written."""
    state, ident = _open(ctx), options["receipt"]
    if state is None:
        raise Failure("unknown_receipt")
    receipts = [row for row in STORE.receipts(state) if row["receipt"] == ident]
    notes = (
        []
        if receipts
        else [n for n in STORE.notes(state, len(STORE.note_names(state))) if n["note"] == ident]
    )
    if not receipts and not notes:
        raise Failure("unknown_receipt")
    record = receipts[0] if receipts else notes[0]
    catalog, reason, present, unchanged = _catalog(ctx, record["tool"], record["hash"])
    if receipts:
        data = {"receipt": {key: record[key] for key in RECEIPT_ROW}, "verdict": "cannot_tell"}
        if record["resolution"] is not None:
            data["reason"] = "resolved"
        else:
            data["reason"] = (
                "no_lookup_while_blocked" if STORE.blocking(record) else "not_uncertain"
            )
        text = MODEL.HOW_TO_CHECK
    else:
        data = {
            "note": {key: record[key] for key in NOTE_ROW},
            "verdict": "cannot_tell",
            "reason": "read_not_tracked",
        }
        text = MODEL.READ_NOTE
    data.update(
        catalog=catalog, catalog_reason=reason, tool_present=present, hash_unchanged=unchanged
    )
    return READ.ok(ctx, dict(data, how_to_check=text), untrusted=False)


HANDLERS = {"review": command_review, "receipts": command_receipts, "reconcile": command_reconcile}
PROGRAM = READ.Program(NAME, FORMS, HANDLERS, TURN_WORDS, (), {"repeat-of": TURN_WORDS})


def run(argv, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    return READ.run(argv, program=PROGRAM, **hooks)


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME")))
