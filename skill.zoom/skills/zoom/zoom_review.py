"""Write preparation, receipts and reconcile of the Branespace zoom skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B zoom_review.py COMMAND --name=value ... (commands.md). It uses
the read app only and changes nothing in Zoom. review-create and review-update print the exact
change, its stamp and a confirmation code, and record a review in the state folder; zoom_write.py
makes the write in a later turn. receipts lists the write receipts without a network request, and
reconcile compares one receipt with Zoom now, writing nothing. It loads zoom_rest.py by explicit
path, which loads zoom_model.py and zoom_store.py.
"""

import importlib.util
import os
import sys
import unicodedata

NAME, VERSION = "zoom_review.py", "0.1.0"
WORDS = ("review-create", "review-update", "receipts", "reconcile")
TURN_WORDS, FIELDS = ("review-create", "review-update"), ("topic", "agenda", "start", "duration")
REVIEW_SECONDS, DAILY_CAP, MAX_RECEIPTS, RECONCILE_SLACK = 900, 20, 50, 120
# The bounded old values of a review, in printed characters, so that the agreement stays short.
BEFORE_TOPIC, BEFORE_AGENDA = 200, 120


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


REST = _rest((NAME, WORDS, TURN_WORDS, ()) if __name__ == "__main__" else None)
MODEL, STORE, Failure = REST.MODEL, REST.STORE, REST.Failure

# Command word: its documented option sequences, in order. The tests import this table.
FORMS = {
    "review-create": (("topic", "start", "duration"), ("topic", "agenda", "start", "duration"))
}
FORMS["review-update"] = tuple(("meeting",) + fields for fields in MODEL.subsets(FIELDS))
FORMS.update(receipts=((),), reconcile=(("receipt",),))
RECEIPT_ROW = ("receipt", "kind", "meeting_id", "state", "resolution", "created", "updated")
RECEIPT_ROW += ("http_status", "zoom_code")
DISCLOSURE = (
    "This creates or changes a real scheduled Zoom meeting. Calendar integrations and account"
    " rules may react, and locked account settings may override the requested ones. This skill"
    " sends no invitation, starts no recording and joins no meeting, but Zoom may still email"
    " users with scheduling privileges about it. A new meeting is shown in your Zoom profile's"
    " time zone, or in UTC when the profile names none; a changed start keeps the meeting's own"
    " time zone. The check before the write is not a lock: a change made in Zoom in between can"
    " be overwritten."
)
RECONCILE_NOTE = (
    "A match shows the value is there now, not who wrote it. A difference or an absence does not"
    " prove that the attempt failed."
)


def text_checks(value):
    """Non-ASCII count and the scripts of the letters of a new text, for the agreement; a word
    that mixes look-alike alphabets never gets this far, the parser refuses it."""
    scripts = set()
    for character in value:
        if unicodedata.category(character).startswith("L"):
            name = unicodedata.name(character, "")
            scripts.add(name.split(" ", 1)[0] if name else "OTHER")
    non_ascii = sum(1 for character in value if ord(character) > 127)
    return {"non_ascii": non_ascii, "scripts": sorted(scripts), "mixed_scripts": len(scripts) > 1}


def write_tail(kind, options, expect, confirm):
    """The exact zoom_write.py argument tail of this change, fields as the user typed them."""
    head = [kind] + (["--meeting=" + options["meeting"]] if kind == "update" else [])
    head += ["--expect=" + expect, "--confirm=" + confirm]
    names = FIELDS + (("timezone",) if kind == "create" else ())
    return head + ["--" + name + "=" + options[name] for name in names if name in options]


def review(ctx, kind, body, expect, session, key, extra):
    """Record the review under the state lock, after the early refusals a write would meet,
    and return the output; shared by both review commands."""
    target, options, marks = extra.pop("target_id"), extra.pop("options"), extra.pop("marks")
    now = ctx.wall()
    confirm = MODEL.confirm_code(key, kind, session.account, session.host, target, body, expect)
    ctx.state = STORE.open_state(ctx.home, True)
    STORE.lock_state(ctx.state)
    today = STORE.guard(ctx.state, session.account, session.host, now, DAILY_CAP)[1]
    state_key = STORE.state_key(ctx.state)
    fields = [name for name in ("topic", "agenda", "start_time", "duration") if name in body]
    record = {"schema": STORE.REVIEW_SCHEMA, "review": STORE.new_id(ctx.state.reviews)}
    record.update(created=MODEL.utc_text(now), expires=MODEL.utc_text(now + REVIEW_SECONDS))
    record.update(turn=extra.pop("turn"), kind=kind, route=session.route, account=session.account)
    record.update(host=session.host, key_id=MODEL.key_id(key), target=target, fields=fields)
    record.update(payload_sha256=MODEL.payload_digest(state_key, body), expect=expect)
    record["confirm_sha256"] = MODEL.sha256(confirm)
    STORE.put_review(ctx.state, record, now)
    data = {"action": kind, "target": extra.pop("target"), "fields": fields}
    data.update(before=extra.pop("before"), after={name: body[name] for name in fields})
    data["text_checks"] = {
        name: text_checks(body[name]) for name in ("topic", "agenda") if name in body
    }
    data.update(start_input=options.get("start"), start_utc=body.get("start_time"), payload=body)
    data.update(extra, expect=expect, confirm=confirm, review=record["review"])
    data.update(
        expires_in_seconds=REVIEW_SECONDS, write_tail=write_tail(kind, options, expect, confirm)
    )
    data.update(writes_today=today, daily_cap=DAILY_CAP, cut=marks.cut, redacted=marks.redacted)
    return REST.ok(ctx, dict(data, disclosure=DISCLOSURE), untrusted=kind == "update")


def command_review_create(ctx, options, values):
    turn, key = REST.turn(ctx), STORE.local_key(ctx.home, True, "read")
    session = REST.authorize(ctx, "read", REST.READ_ROUTES, MODEL.needed_scopes("review-create"))
    try:  # the host's profile time zone from the identity read, else UTC
        zone, source = (
            MODEL.option_value("create", "timezone", session.shown["timezone"], 0),
            "profile",
        )
    except (MODEL.Broken, TypeError):
        zone, source = "UTC", "default"
    options, values = dict(options, timezone=zone), dict(values, timezone=zone)
    body, expect = (
        MODEL.payload("create", values),
        MODEL.host_stamp(key, session.account, session.host),
    )
    extra = {"target_id": None, "turn": turn, "target": {"host": session.host}, "before": {}}
    extra.update(marks=MODEL.Shown(), options=options, settings=dict(MODEL.FIXED_SETTINGS))
    extra.update(timezone=zone, timezone_source=source)
    return review(ctx, "create", body, expect, session, key, extra)


def old_values(raw, body, marks):
    """The old value of each given field, bounded so that the agreement stays short: the topic
    scrubbed and cut to 200 printed characters, the agenda only as its length and first 120."""
    before = {}
    if "topic" in body:
        before["topic"] = marks.content(raw, "topic", BEFORE_TOPIC, "before.topic", True)
    if "agenda" in body:
        begins = marks.content(raw, "agenda", BEFORE_AGENDA, "before.agenda", True)
        agenda = raw.get("agenda") if isinstance(raw.get("agenda"), str) else ""
        before["agenda"] = {"chars": len(agenda), "begins": begins or ""}
    if "start_time" in body:
        before["start_time"] = MODEL.bounded(raw.get("start_time"), MODEL.MAX_TIME)
    if "duration" in body:
        before["duration"] = MODEL.number(raw.get("duration"))
    return before


def command_review_update(ctx, options, values):
    turn, key, meeting = REST.turn(ctx), STORE.local_key(ctx.home, True, "read"), options["meeting"]
    session = REST.authorize(ctx, "read", REST.READ_ROUTES, MODEL.needed_scopes("review-update"))
    raw = REST.hosted(REST.api(ctx, "A3", {"meetingId": meeting}), session)
    if REST.projected(MODEL.zoom_meeting_id, raw.get("id")) != meeting:
        raise Failure("bad_response", sent=True)
    reasons = REST.projected(MODEL.not_writable, raw, session.pmi, ctx.wall())
    if reasons:
        raise Failure("not_writable", reasons=reasons)
    body, marks = MODEL.payload("update", values), MODEL.Shown()
    if MODEL.unchanged(raw, body):
        raise Failure("no_change")
    target = {
        "id": meeting,
        "topic": marks.content(raw, "topic", BEFORE_TOPIC, "target.topic", True),
    }
    target.update(start_time=REST.projected(MODEL.bounded, raw.get("start_time"), MODEL.MAX_TIME))
    target["status"] = REST.projected(MODEL.bounded, raw.get("status"), MODEL.MAX_STATUS)
    settings = raw.get("settings") if isinstance(raw.get("settings"), dict) else {}
    stored = settings.get("email_notification")
    extra = {"target_id": meeting, "turn": turn, "target": target, "marks": marks}
    extra.update(options=options, before=REST.projected(old_values, raw, body, marks))
    zone = REST.projected(MODEL.bounded, raw.get("timezone"), MODEL.MAX_ZONE)
    extra.update(timezone=zone, timezone_source="meeting")  # an update keeps the meeting's zone
    extra["notifications"] = stored if type(stored) is bool else None
    return review(ctx, "update", body, MODEL.meeting_stamp(key, raw), session, key, extra)


def command_receipts(ctx, options, values):
    """The newest 50 receipts, without a network request or a credential; never creates the
    state folder."""
    try:
        ctx.state = STORE.open_state(ctx.home, False)
    except STORE.Refused as refused:
        if refused.code != "state_missing":
            raise
        return REST.ok(
            ctx, {"rows": [], "unresolved": 0, "state_folder": "missing"}, untrusted=False
        )
    rows = STORE.receipts(ctx.state)
    shown = [{key: row[key] for key in RECEIPT_ROW} for row in reversed(rows[-MAX_RECEIPTS:])]
    unresolved = sum(1 for row in rows if STORE.blocking(row))
    return REST.ok(
        ctx, {"rows": shown, "unresolved": unresolved, "state_folder": "ok"}, untrusted=False
    )


def _reconcile_update(ctx, key, receipt):
    """matches_after, matches_before or cannot_tell, by the digests of the fields now."""
    session = REST.authorize(ctx, "read", REST.READ_ROUTES, MODEL.needed_scopes("reconcile-update"))
    try:
        raw = REST.hosted(REST.api(ctx, "A3", {"meetingId": receipt["meeting_id"]}), session)
    except Failure as failure:
        if failure.code not in ("meeting_not_found", "outside_host"):
            raise
        return (
            "cannot_tell",
            "meeting_gone" if failure.code == "meeting_not_found" else "other_host",
            [],
        )
    current = {name: MODEL.value_digest(key, name, raw.get(name)) for name in receipt["fields"]}
    if current == receipt["after"]:
        return "matches_after", None, [receipt["meeting_id"]]
    if receipt["before"] and current == receipt["before"]:
        return "matches_before", None, [receipt["meeting_id"]]
    return "cannot_tell", "mixed", [receipt["meeting_id"]]


def _reconcile_create(ctx, key, receipt):
    """Look for the created meeting in at most 5 pages of the host's scheduled meetings."""
    session = REST.authorize(ctx, "read", REST.READ_ROUTES, MODEL.needed_scopes("reconcile-create"))
    match, since = receipt["match"], STORE.epoch(receipt["created"]) - RECONCILE_SLACK
    user, found, token = "me" if session.route == "user" else session.host, [], ""
    for _ in range(MODEL.MAX_PAGE):
        query = [("type", "scheduled"), ("page_size", str(MODEL.PAGE_SIZE))]
        query += [("next_page_token", token)] if token else []
        reply = REST.api(ctx, "A2", {"user": user}, query)
        rows, token = REST.projected(MODEL.listing, reply, "meetings", MODEL.PAGE_SIZE)
        for row in rows:
            if not isinstance(row, dict) or (MODEL.zoom_epoch(row.get("created_at")) or 0) < since:
                continue
            names = ("topic", "start_time", "duration")
            same = all(MODEL.value_digest(key, n, row.get(n)) == match[n] for n in names)
            found += [REST.projected(MODEL.zoom_meeting_id, row.get("id"))] if same else []
        if not token:
            break
    if found:
        return ("found" if len(found) == 1 else "found_several"), None, found
    return ("not_seen", None, []) if not token else ("cannot_tell", "listing_incomplete", [])


def command_reconcile(ctx, options, values):
    """One receipt against Zoom now; changes nothing in Zoom or in the state folder."""
    try:
        ctx.state = STORE.open_state(ctx.home, False)
    except STORE.Refused as refused:
        raise Failure(
            "unknown_receipt" if refused.code == "state_missing" else refused.code
        ) from None
    found = [row for row in STORE.receipts(ctx.state) if row["receipt"] == options["receipt"]]
    if not found:
        raise Failure("unknown_receipt")
    receipt = found[0]
    try:
        key = STORE.local_key(ctx.home, False)
    except STORE.Refused:
        key = None
    if key is None or MODEL.key_id(key) != receipt["key_id"]:
        verdict, reason, ids = "cannot_tell", "key_changed", []
    elif receipt["kind"] == "update":
        verdict, reason, ids = _reconcile_update(ctx, key, receipt)
    else:
        verdict, reason, ids = _reconcile_create(ctx, key, receipt)
    data = {"receipt": {name: receipt[name] for name in RECEIPT_ROW}, "verdict": verdict}
    data.update(reason=reason, meeting_ids=ids, note=RECONCILE_NOTE)
    return REST.ok(ctx, data, untrusted=False)


HANDLERS = {"review-create": command_review_create, "review-update": command_review_update}
HANDLERS.update(receipts=command_receipts, reconcile=command_reconcile)
PROGRAM = REST.Program(NAME, FORMS, HANDLERS, TURN_WORDS, (), {})


def run(argv, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    return REST.run(argv, program=PROGRAM, **hooks)


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME")))
