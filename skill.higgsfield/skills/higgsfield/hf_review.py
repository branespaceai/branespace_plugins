"""The estimate of the Branespace higgsfield skill, 0.1.0. Stdlib only.

Run only as /usr/bin/python3 -I -S -B hf_review.py estimate ... (commands.md), from a turn's
work folder with that turn's own script copy. It asks Higgsfield to price the exact settings
with a fixed neutral placeholder prompt in place of the user's prompt, which is used only here,
for its digest, its checks and its fence; records a review of the real request and the most the
user accepts; and prints the agreement's facts, the stamp and the confirmation code. It never
generates; hf_write.py generate runs in a later turn, after the user's reply with the confirmation
code. It loads hf_rest.py by explicit path, which loads the other modules.
"""

import importlib.util
import json
import os
import sys

NAME, VERSION = "hf_review.py", "0.1.0"
WORDS, TURN_WORDS = ("estimate",), ("estimate",)
REVIEW_SECONDS, DUPLICATE_WINDOW, LAST_CHECK_WINDOW = 900, 3600, 3600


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
MODEL, PROFILES, STORE, Failure = REST.MODEL, REST.PROFILES, REST.STORE, REST.Failure

# Command word: its documented option sequences, in order. The tests import this table.
_ALL = PROFILES.PROFILES.values() if PROFILES is not None else ()
FORMS = {
    "estimate": tuple(
        sorted(
            {
                maxi + repeat + ("profile",) + profile["options"] + ("prompt",)
                for profile in _ALL
                for maxi in ((), ("max-usd",))
                for repeat in ((), ("repeat-of",))
            }
        )
    )
}


def shape(command, given, profile):
    """The one option sequence estimate accepts for this profile: the optional amount and repeat
    as given, the profile's own options, the prompt last."""
    head = tuple(name for name in ("max-usd", "repeat-of") if name in given)
    return head + ("profile",) + profile["options"] + ("prompt",)


def last_check(rows, fingerprint, now):
    """The newest final price check of this exact request that was above its agreed most in the
    last hour, which the placeholder cannot reveal (7.1 step 6)."""
    found = [
        row for row in rows if row["fingerprint"] == fingerprint and row["state"] == "not_sent"
    ]
    found = [row for row in found if row["reason"] == "price_above_max" and row["fresh_usd"]]
    found = [row for row in found if now - STORE.epoch(row["created"]) <= LAST_CHECK_WINDOW]
    if not found:
        return None
    return {
        "receipt": found[-1]["receipt"],
        "usd": found[-1]["fresh_usd"],
        "created": found[-1]["created"],
    }


def command_estimate(ctx, options, values):
    """7.1: the placeholder estimate of one exact request, and its review."""
    turn = REST.turn(ctx)
    agreed, repeat = values.get("max-usd"), options.get("repeat-of")
    if agreed is not None and agreed > MODEL.MAX_USD_CEILING:
        raise Failure("max_above_ceiling", max_usd=options["max-usd"], ceiling="5.00")
    REST.read_key(ctx)
    REST.open_root(ctx, True)
    REST.check_marker(ctx)
    state_key = STORE.state_key(ctx.state)
    name = options["profile"]
    spec = PROFILES.PROFILES[name]
    found = REST.bodies(state_key, name, values)
    rows, now = STORE.receipts(ctx.state), ctx.wall()
    STORE.blocked_guard(rows)
    used = STORE.cap_guard(ctx.state, rows, spec["kind"], now)
    STORE.duplicate_guard(rows, found.fingerprint, repeat, now, DUPLICATE_WINDOW)
    if len(STORE.open_reviews(ctx.state, now, name, found.body_sha)) >= STORE.REVIEWS_KEPT:
        raise Failure("reviews_full")
    last = last_check(rows, found.fingerprint, now)
    usd, credits = REST.price(ctx, spec["route"], found.priced, "placeholder")[:2]
    price = usd
    if last is not None and MODEL.estimate_number(last["usd"], MODEL.USD_LIMIT)[0] > usd[0]:
        price = MODEL.estimate_number(last["usd"], MODEL.USD_LIMIT)
    if price[0] > MODEL.MAX_USD_CEILING:
        raise Failure("estimate_above_ceiling", usd=price[1], ceiling="5.00")
    suggested = MODEL.suggested(price[0])
    if agreed is not None and agreed < MODEL.amount(suggested):
        raise Failure("max_below_estimate", max_usd=options["max-usd"], usd=price[1])
    max_usd = options["max-usd"] if agreed is not None else suggested
    review = STORE.new_id(ctx.state.reviews)
    key_fp = MODEL.key_fp(state_key, ctx.key[0])
    expect = MODEL.expect_stamp(state_key, review, name, spec["route"], found.body_sha)
    parts = (state_key, review, name, spec["route"], found.real, PROFILES.PLACEHOLDER_ID)
    confirm = MODEL.confirm_code(*parts, found.priced_sha, usd[1], max_usd, expect, repeat)
    record = {
        "schema": STORE.SCHEMA + "review.v1",
        "review": review,
        "created": STORE.utc_text(now),
    }
    record.update(expires=STORE.utc_text(now + REVIEW_SECONDS), turn=turn, profile=name)
    record.update(route=spec["route"], kind=spec["kind"], key_fp=key_fp, body_sha=found.body_sha)
    record.update(placeholder=PROFILES.PLACEHOLDER_ID, priced_sha=found.priced_sha)
    record.update(estimate_usd=usd[1], estimate_credits=credits[1], max_usd=max_usd, expect=expect)
    record.update(confirm_sha256=MODEL.sha256(confirm), repeat_of=repeat)
    STORE.put_review(ctx.state, record, now)
    tail = ["generate", "--max-usd=" + max_usd, "--spend=" + MODEL.spend_text(max_usd)]
    tail += ["--send-prompt-to=" + spec["parties"], "--expect=" + expect, "--confirm=" + confirm]
    tail += (["--repeat-of=" + repeat] if repeat else []) + ["--profile=" + name]
    tail += ["--" + option + "=" + options[option] for option in spec["options"]]
    tail.append("--prompt=" + MODEL.PROMPT_MARK)
    prompt = values["prompt"]
    data = {"action": "generate", "profile": name, "title": spec["title"], "vendor": spec["vendor"]}
    data.update(
        kind=spec["kind"], route=spec["route"], settings=PROFILES.settings_text(name, values)
    )
    data.update(prompt=prompt, fence=MODEL.fence(prompt), text_checks=MODEL.text_checks(prompt))
    data["body_to_send"] = dict(json.loads(found.real), prompt=MODEL.PROMPT_MARK)
    data.update(placeholder=PROFILES.PLACEHOLDER_ID, priced_body=json.loads(found.priced))
    data.update(estimate={"usd": usd[1], "credits": credits[1]}, last_check=last)
    data.update(published_price=PROFILES.published_price(name), max_usd=max_usd)
    data.update(parties=spec["parties"], spend=MODEL.spend_text(max_usd))
    data["last_24_hours"] = {"since": STORE.utc_text(now - STORE.CAP_WINDOW), "kind": spec["kind"]}
    data["last_24_hours"].update(used=used["used"], cap=used["cap"])
    data.update(repeat_of=repeat, review=review, expect=expect, confirm=confirm)
    data.update(expires_in_seconds=REVIEW_SECONDS, generate_tail=tail)
    data["disclosure"] = MODEL.disclosure(spec["vendor"], spec["kind"])
    return REST.ok(ctx, data)


HANDLERS = {"estimate": command_estimate}
PROGRAM = REST.Program(NAME, FORMS, HANDLERS, TURN_WORDS, (), ("posix",), shape)


def run(argv, **hooks):
    """Run one command and print its JSON lines; return the exit code."""
    return REST.run(argv, program=PROGRAM, **hooks)


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:], home=os.environ.get("HOME")))
