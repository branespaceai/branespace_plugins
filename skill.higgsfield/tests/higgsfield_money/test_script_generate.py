"""hf_write.py generate (design 7.3, 7.6, 7.7): every check of phase L with no request at all when
one fails; the durable pricing receipt before the final price check E'; E' and G with the same
real body; each row of the price check table; the stop and time checks; the durable dispatching
write, the consumed review and the claimed line before G; the stored Idempotency-Key on G only;
each row of the classification table, sent once and never retried.
"""

import base64
import contextlib
import hashlib
import hmac
import json
import signal
import ssl
import time
from unittest import mock

from higgsfield_harness import fakes_net as net, fakes_store as stores, support as S

ROUTE, PROMPT, PLACEHOLDER, RID = (
    "recraft/v4.1/text-to-image",
    S.PROMPT,
    S.PLACEHOLDER,
    S.REQUEST_ID,
)
REAL = '{"aspect_ratio":"1:1","output_format":"jpg","prompt":"' + PROMPT + '","resolution":"1k"}'
PRICED = REAL.replace(PROMPT, PLACEHOLDER)
HEADERS = {"Accept": "application/json", "Accept-Encoding": "identity"}
HEADERS.update(
    {"Content-Type": "application/json", "User-Agent": "branespace-skill-higgsfield/0.1.0"}
)
HEADERS["Authorization"] = "Key " + S.FAKE_KEY_ID + ":" + S.FAKE_SECRET
NOT_SENT = (
    "The generation request was not sent, so no generation was charged; the prompt had already"
    " gone to Higgsfield for the final price check."
)
SUCCESS_KEYS = ["receipt", "state", "request_id", "provider_status", "profile", "kind"]
SUCCESS_KEYS = sorted(SUCCESS_KEYS + ["estimate_usd", "fresh_usd", "max_usd", "http_status"])
SUCCESS_KEYS = sorted(SUCCESS_KEYS + ["correlation_id", "next"])
UUID4 = "^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
KEYS = ("1b4e28ba-2fa1-41d2-883f-0016d3cca427", "6fa459ea-ee8a-4ca4-894e-db77e160355e")
PROMPTS = ("A quiet harbor at dusk", "A lighthouse in a storm", "A field of sunflowers")
PROMPTS += ("An old map on a desk", "A paper boat on a pond", "A snowy mountain cabin")
PROMPTS += ("A bowl of ripe pears", "A kite over green hills", "A tram in the rain")
SPEND = "--spend=up to 0.04 USD of my Higgsfield balance"


def utc(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def mac(key, purpose, data):
    derived = hmac.new(key, b"branespace-higgsfield-" + purpose + b"-v1\0", hashlib.sha256)
    return hmac.new(derived.digest(), data, hashlib.sha256)


def canonical(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode()


def receipt_of(result):
    """The receipt of a generate: from its data, its error, or else its claimed line."""
    found = (result[1].get("data") or result[1].get("error") or {}).get("receipt")
    return found or claims(result)[0]


def claims(result):
    return [json.loads(line)["receipt"] for line in result[3].splitlines() if '"claimed"' in line]


def replaced(tail, prefix, value):
    """The tail with the argument starting with prefix replaced by prefix + value."""
    return [prefix + value if item.startswith(prefix) else item for item in tail]


def amounted(tail, amount):
    """The tail with another --max-usd= and the --spend= text that restates it."""
    spend = "up to " + amount + " USD of my Higgsfield balance"
    return replaced(replaced(tail, "--max-usd=", amount), "--spend=", spend)


@contextlib.contextmanager
def no_wait(seconds=5):
    """Fail fast instead of hanging when a lock call waits (a POSIX alarm; no-op elsewhere)."""

    def expired(signum, frame):
        raise AssertionError("a lock call waited instead of answering busy")

    previous = signal.signal(signal.SIGALRM, expired) if hasattr(signal, "alarm") else None
    if previous is not None:
        signal.alarm(seconds)
    try:
        yield
    finally:
        if previous is not None:
            signal.alarm(0)
            signal.signal(signal.SIGALRM, previous)


class Clock:
    """A clock that answers first once (the command deadline) and then always later."""

    def __init__(self, first, later):
        self.values = [first]
        self.later = later

    def __call__(self):
        return self.values.pop(0) if self.values else self.later


class GenerateCase(S.ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.prompts = list(PROMPTS)

    def reviewed(self, prompt=PROMPT, profile="recraft", usd="0.035", **shape):
        return self.estimated(profile, prompt, usd, **shape)

    def local(self, result, code, exit_code, receipts=0):
        """A phase L refusal: no request, no new receipt, no claimed line."""
        self.assertError(result, code, exit_code)
        self.assertEqual(result[2].requests, [], "nothing is sent")
        self.assertEqual(len(self.records()), receipts, "no receipt")
        self.assertEqual(claims(result), [])
        return result[1]["error"]

    def flow(self, *steps, prompt=None, **hooks):
        """A new request: its estimate and its generate with the given replies."""
        self.prompt = prompt or self.prompts.pop(0)
        data, tail = self.reviewed(self.prompt)
        return self.run_generate(tail, *steps, **hooks)

    def real(self):
        """The real body of the last flow's request."""
        return REAL.replace(PROMPT, self.prompt)

    def dispatched(self, step, prompt=None, **hooks):
        """A generate whose final price check passes and whose G is answered by step."""
        result = self.flow(net.estimate_reply("0.035"), step, prompt=prompt, **hooks)
        self.assertEqual(len(result[2].requests), 2, "E' and G, each once, never retried")
        return result, self.receipt(receipt_of(result))

    def unblock(self, rid):
        """A not_created verdict, as resolve records it, so that the next estimate may run."""
        state = self.store.open_state(str(self.root), True)
        try:
            self.store.lock_state(state, utc(S.WALL))
            old = [row for row in self.store.receipts(state) if row["receipt"] == rid][0]
            verdict = {"verdict": "not_created", "at": utc(S.WALL + 70)}
            self.store.save_receipt(state, dict(old, resolution=verdict, pending_body=None), old)
        finally:
            state.close()

    def edit_review(self, **changes):
        (record,) = self.records("reviews")
        self.write_record("reviews", dict(record, **changes), "review")
        return record

    def spy(self, name, before=None, fail=None):
        """Wrap a function of hf_write's own hf_store or hf_rest until the test ends; fail(count)
        may raise. Returns the list of calls (or of what before returned for each)."""
        owner = self.write.REST if name == "claim" else self.write.STORE
        original, calls = getattr(owner, name), []

        def wrapper(*arguments):
            calls.append(before(*arguments) if before else arguments)
            if fail is not None:
                fail(len(calls))
            return original(*arguments)

        patcher = mock.patch.object(owner, name, wrapper)
        patcher.start()
        self.addCleanup(patcher.stop)
        return calls

    def failing(self, original, fail):
        calls = []

        def wrapper(*arguments):
            calls.append(arguments)
            fail(len(calls))
            return original(*arguments)

        return wrapper

    def at_request(self, reply):
        """A step that records the receipts and reviews on disk when its request arrives."""
        seen = []

        def step(entry):
            seen.append((self.records(), self.records("reviews")))
            return reply

        return step, seen


class AcknowledgementTests(GenerateCase):
    def test_spend_must_be_the_exact_text(self):
        data, tail = self.reviewed()
        reads = len(self.vault.calls)
        texts = ("up to 0.04 USD of my balance", "up to 0.04 USD")
        for text in texts + ("Up to 0.04 USD of my Higgsfield balance",):
            with self.subTest(text=text):
                result = self.run_generate(replaced(tail, "--spend=", text), net.estimate_reply())
                self.assertEqual(
                    self.local(result, "acknowledgement_mismatch", 2)["option"], "spend"
                )
        other = replaced(tail, "--spend=", "up to 0.05 USD of my Higgsfield balance")
        self.local(self.run_generate(other), "acknowledgement_mismatch", 2)
        self.assertEqual(len(self.vault.calls), reads, "before the vault read")

    def test_the_designed_spend_text_is_accepted(self):
        data, tail = self.reviewed()
        self.assertEqual(tail[2], SPEND, "the design's words, restating --max-usd")
        literal = [tail[0], "--max-usd=0.04", SPEND] + tail[3:]
        steps = (net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertOk(self.run_generate(literal, *steps))

    def test_send_prompt_to_must_name_higgsfield_and_the_vendor(self):
        data, tail = self.reviewed()
        for text in ("Higgsfield", "Higgsfield and Ideogram", "higgsfield and recraft", "Recraft"):
            with self.subTest(text=text):
                result = self.run_generate(
                    replaced(tail, "--send-prompt-to=", text), net.estimate_reply()
                )
                error = self.local(result, "acknowledgement_mismatch", 2)
                self.assertEqual(error["option"], "send-prompt-to")
        self.assertEqual(tail[3], "--send-prompt-to=Higgsfield and Recraft")

    def test_max_usd_above_the_ceiling(self):
        data, tail = self.reviewed()
        reads = len(self.vault.calls)
        for amount in ("5.01", "9.99"):
            with self.subTest(amount=amount):
                over = amounted(tail, amount)
                error = self.local(
                    self.run_generate(over, net.estimate_reply()), "max_above_ceiling", 2
                )
                self.assertEqual((error["max_usd"], error["ceiling"]), (amount, "5.00"))
        self.assertEqual(len(self.vault.calls), reads)
        edge = amounted(tail, "5.00")
        self.local(self.run_generate(edge, net.estimate_reply()), "max_not_agreed", 2)


class LocalStateTests(GenerateCase):
    def test_the_vault_is_read_first(self):
        data, tail = self.reviewed()
        refused = self.write.REST.OS_VAULT.Refused
        self.local(self.run_generate(tail, vault=stores.FakeVault(refused, None)), "key_missing", 3)
        locked = stores.FakeVault(refused, self.value, read=refused("locked", "item"))
        error = self.local(self.run_generate(tail, vault=locked), "store_locked", 3)
        self.assertEqual(error["reason"], "item")

    def test_busy_while_the_lock_is_held(self):
        data, tail = self.reviewed()
        state = self.store.open_state(str(self.root), True)
        state.lock = self.store.lock(state.folder, "state.lock", "state_unsafe")
        self.addCleanup(state.close)
        with no_wait():
            self.local(self.run_generate(tail, net.estimate_reply()), "busy", 3)

    def test_a_reflected_key_marker(self):
        data, tail = self.reviewed()
        state = self.store.open_state(str(self.root), True)
        try:
            self.store.lock_state(state, utc(S.WALL))
            key_fp = self.model.key_fp(self.store.state_key(state), S.FAKE_KEY_ID)
            self.store.write_marker(state, utc(S.WALL), "key_secret", key_fp)
        finally:
            state.close()
        error = self.local(self.run_generate(tail, net.estimate_reply()), "credential_reflected", 4)
        self.assertEqual(error["credential"], "key_secret")

    def test_an_unresolved_generation_blocks_every_generation(self):
        data, tail = self.reviewed()
        blocked = self.flow(net.estimate_reply("0.035"), net.error_reply(503))
        rid = receipt_of(blocked)
        result = self.run_generate(tail, net.estimate_reply(), wall=S.WALL + 120)
        self.assertError(result, "generation_blocked")
        self.assertEqual(result[0], 11, "exit 11")
        self.assertEqual(result[1]["error"]["receipts"], [rid])
        self.assertEqual(result[2].requests, [])
        self.assertEqual(len(self.records()), 1)

    def test_the_cap_of_the_last_24_hours(self):
        data, tail = self.reviewed()
        state = self.store.open_state(str(self.root), True)
        try:
            self.store.lock_state(state, utc(S.WALL))
            self.store.save_caps(state, 0, 2, utc(S.WALL))
        finally:
            state.close()
        error = self.local(self.run_generate(tail, net.estimate_reply()), "daily_cap_reached", 7)
        found = (error["kind"], error["used"], error["cap"], error["frees_at"])
        self.assertEqual(found, ("image", 0, 0, None))

    def test_a_cap_reached_by_an_earlier_generation(self):
        data, tail = self.reviewed()
        other = self.flow(net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertOk(other)
        state = self.store.open_state(str(self.root), True)
        try:
            self.store.lock_state(state, utc(S.WALL))
            self.store.save_caps(state, 1, 2, utc(S.WALL))
        finally:
            state.close()
        result = self.run_generate(tail, net.estimate_reply(), wall=S.WALL + 120)
        error = self.local(result, "daily_cap_reached", 7, receipts=1)
        found = (error["used"], error["cap"], error["frees_at"])
        self.assertEqual(found, (1, 1, utc(S.WALL + 60 + 86400)))


class ReviewTests(GenerateCase):
    def test_another_prompt_with_the_reviewed_code_has_no_review(self):
        data, tail = self.reviewed()
        other = tail[:-1] + ["--prompt=A red fox in the snow at dusk"]
        self.local(self.run_generate(other, net.estimate_reply()), "review_missing", 3)

    def test_other_settings_with_the_reviewed_code_have_no_review(self):
        data, tail = self.reviewed()
        for prefix, value in (("--aspect=", "16:9"), ("--format=", "png")):
            with self.subTest(option=prefix):
                result = self.run_generate(replaced(tail, prefix, value), net.estimate_reply())
                self.local(result, "review_missing", 3)

    def test_another_saved_key_has_no_review(self):
        data, tail = self.reviewed()
        refused = self.write.REST.OS_VAULT.Refused
        other = stores.FakeVault(refused, self.model.encode(S.OTHER_KEY_ID, S.OTHER_SECRET))
        self.local(self.run_generate(tail, net.estimate_reply(), vault=other), "review_missing", 3)

    def test_another_repeat_has_no_review(self):
        data, tail = self.reviewed()
        repeat = tail[:6] + ["--repeat-of=" + "a" * 16] + tail[6:]
        self.local(self.run_generate(repeat, net.estimate_reply()), "review_missing", 3)

    def test_a_review_of_a_repeat_needs_its_repeat(self):
        first = self.flow(net.estimate_reply("0.035"), net.submit_reply(RID), prompt=PROMPT)
        rid = self.assertOk(first)["receipt"]
        data, tail = self.reviewed(repeat=rid)
        self.assertEqual(tail[6], "--repeat-of=" + rid)
        alone = tail[:6] + tail[7:]
        self.local(self.run_generate(alone, wall=S.WALL + 120), "review_missing", 3, receipts=1)

    def test_a_review_expires_after_900_seconds(self):
        data, tail = self.reviewed()
        result = self.run_generate(tail, net.estimate_reply(), wall=S.WALL + 900)
        self.local(result, "review_expired", 3)
        steps = (net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertOk(self.run_generate(tail, *steps, wall=S.WALL + 899))

    def test_a_review_of_the_same_turn(self):
        data, tail = self.reviewed()
        self.local(self.run_generate(tail, net.estimate_reply(), turn=0), "review_same_turn", 3)

    def test_a_turn_folder_born_before_the_reviews_second_plus_one(self):
        born = self.write.STORE.born(str(self.turns[1].root))
        created = int(born)
        result = self.run_estimate(net.estimate_reply("0.035"), wall=created)
        tail = list(self.assertOk(result)["generate_tail"])
        tail[-1] = "--prompt=" + PROMPT
        refused = self.run_generate(tail, net.estimate_reply(), wall=created + 60)
        self.local(refused, "review_same_turn", 3)
        result = self.run_estimate(net.estimate_reply("0.035"), wall=created - 1)
        tail = list(self.assertOk(result)["generate_tail"])
        tail[-1] = "--prompt=" + PROMPT
        steps = (net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertOk(self.run_generate(tail, *steps, wall=created + 59))

    def test_a_review_recorded_for_this_turn(self):
        data, tail = self.reviewed()
        self.assertEqual(len(self.records("reviews")), 1)
        self.edit_review(turn=S.TURNS[1])
        self.local(self.run_generate(tail, net.estimate_reply()), "review_same_turn", 3)


class DuplicateTests(GenerateCase):
    def first(self):
        data, tail = self.reviewed()
        (review,) = self.records("reviews")
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        return review, tail, self.assertOk(result)["receipt"]

    def test_an_identical_generation_of_the_last_hour_is_a_duplicate(self):
        review, tail, rid = self.first()
        self.write_record("reviews", review, "review")
        result = self.run_generate(
            tail, net.estimate_reply(), net.submit_reply(RID), wall=S.WALL + 120
        )
        error = self.local(result, "duplicate", 3, receipts=1)
        self.assertEqual(error["receipts"], [rid])

    def test_the_duplicate_window_is_one_hour(self):
        review, tail, rid = self.first()
        created = S.WALL + 60
        for wall in (created + 3600, created + 3601):
            stamp = dict(review, created=utc(wall - 60), expires=utc(wall + 840))
            self.write_record("reviews", stamp, "review")
            steps = (net.estimate_reply("0.035"), net.submit_reply(S.OTHER_REQUEST))
            result = self.run_generate(tail, *steps, wall=wall)
            if wall == created + 3600:
                self.local(result, "duplicate", 3, receipts=1)
            else:
                self.assertOk(result)

    def test_a_repeat_that_is_no_longer_the_newest_of_the_hour_is_refused(self):
        review, tail, rid = self.first()
        result = self.run_estimate(net.estimate_reply(), wall=S.WALL + 3000, shape={"repeat": rid})
        repeat = list(self.assertOk(result)["generate_tail"])
        repeat[-1] = "--prompt=" + PROMPT
        late = self.run_generate(repeat, net.estimate_reply(), wall=S.WALL + 60 + 3601)
        self.local(late, "repeat_mismatch", 3, receipts=1)
        steps = (net.estimate_reply("0.035"), net.submit_reply(S.OTHER_REQUEST))
        self.assertOk(self.run_generate(repeat, *steps, wall=S.WALL + 3300))


class AgreementTests(GenerateCase):
    def test_another_amount_is_max_not_agreed(self):
        data, tail = self.reviewed()
        for amount in ("0.05", "0.03", "5.00"):
            with self.subTest(amount=amount):
                other = amounted(tail, amount)
                error = self.local(
                    self.run_generate(other, net.estimate_reply()), "max_not_agreed", 2
                )
                self.assertEqual(error["max_usd"], "0.04", "the agreed amount")

    def test_a_wrong_code_is_confirm_mismatch(self):
        data, tail = self.reviewed()
        for code in ("AAAAAAAAAA", data["confirm"][::-1]):
            with self.subTest(code=code):
                result = self.run_generate(replaced(tail, "--confirm=", code), net.estimate_reply())
                self.local(result, "confirm_mismatch", 2)

    def test_a_review_whose_max_usd_was_edited(self):
        data, tail = self.reviewed()
        self.edit_review(max_usd="0.05")
        other = amounted(tail, "0.05")
        self.local(self.run_generate(other, net.estimate_reply()), "confirm_mismatch", 2)

    def test_a_review_whose_estimate_was_edited(self):
        data, tail = self.reviewed()
        self.edit_review(estimate_usd="0.030")
        self.local(self.run_generate(tail, net.estimate_reply()), "confirm_mismatch", 2)

    def test_a_review_whose_code_digest_was_edited(self):
        data, tail = self.reviewed()
        self.edit_review(confirm_sha256=hashlib.sha256(b"AAAAAAAAAA").hexdigest())
        self.local(self.run_generate(tail, net.estimate_reply()), "confirm_mismatch", 2)

    def test_a_review_made_with_another_placeholder(self):
        data, tail = self.reviewed()
        with mock.patch.object(self.write.PROFILES, "PLACEHOLDER_ID", "neutral-v2"):
            self.local(self.run_generate(tail, net.estimate_reply()), "confirm_mismatch", 2)

    def test_the_code_covers_the_real_body_placeholder_estimate_and_amount(self):
        data, tail = self.reviewed()
        key, (review,) = self.state_key(), self.records("reviews")
        body_sha = mac(key, b"body", REAL.encode()).hexdigest()
        priced_sha = mac(key, b"body", PRICED.encode()).hexdigest()
        self.assertEqual((review["body_sha"], review["priced_sha"]), (body_sha, priced_sha))
        value = ["higgsfield-confirm-v2", data["review"], "recraft", ROUTE, REAL, "neutral-v1"]
        value += [priced_sha, "0.035", "0.04", data["expect"], None]
        code = base64.b32encode(mac(key, b"confirm", canonical(value)).digest()).decode()[:10]
        self.assertEqual(data["confirm"], code)
        steps = (net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertOk(self.run_generate(tail, *steps))

    def test_too_little_time_for_the_final_price_check(self):
        data, tail = self.reviewed()
        result = self.run_generate(tail, net.estimate_reply(), clock=Clock(0.0, 61.0))
        self.local(result, "deadline_exceeded", 8)
        steps = (net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertOk(self.run_generate(tail, *steps, clock=Clock(0.0, 60.0)))


class PriceCheckTests(GenerateCase):
    def test_the_pricing_receipt_is_durable_before_the_final_price_check(self):
        data, tail = self.reviewed()
        step, seen = self.at_request(net.estimate_reply("0.035"))
        self.uuids[:] = [KEYS[0]]
        self.assertOk(self.run_generate(tail, step, net.submit_reply(RID)))
        ((receipts, reviews),) = seen
        (receipt,) = receipts
        (review,) = reviews
        expected = {"state": "pricing", "stage": "price_check", "review": data["review"]}
        expected.update(profile="recraft", route=ROUTE, kind="image", repeat_of=None)
        expected.update(review_turn=S.TURNS[0], generate_turn=S.TURNS[1], max_usd="0.04")
        expected.update(estimate_usd="0.035", placeholder="neutral-v1")
        expected.update(body_sha=review["body_sha"], priced_sha=review["priced_sha"])
        expected.update(fresh_usd=None, fresh_credits=None, pending_body=None, reason=None)
        expected.update(http_status=None, correlation_id=None, request_id=None)
        expected.update(provider_status=None, provider_checked=None, outputs=None)
        expected.update(idempotency_key=KEYS[0], created=utc(S.WALL + 60), updated=utc(S.WALL + 60))
        expected.update(results=[], replays=[], resolution=None, key_fp=review["key_fp"])
        expected["cancellation"] = {"state": "none", "at": None, "http_status": None}
        expected["fingerprint"] = mac(
            self.state_key(), b"print", canonical(["recraft", ROUTE, REAL])
        ).hexdigest()
        self.assertEqual({key: receipt[key] for key in expected}, expected)

    def test_E_prime_and_G_carry_the_real_body_byte_for_byte(self):
        data, tail = self.reviewed()
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertOk(result)
        check, post = result[2].requests
        self.assertEqual((check["method"], check["target"]), ("POST", "/estimate/" + ROUTE))
        self.assertEqual((post["method"], post["target"]), ("POST", "/" + ROUTE))
        self.assertEqual(check["body"], REAL.encode("ascii"))
        self.assertEqual(post["body"], check["body"])
        self.assertNotIn(PLACEHOLDER.encode(), post["body"])
        prompts = [(call["endpoint"], call["prompt"]) for call in result[1]["calls"]]
        self.assertEqual(
            prompts, [("POST /estimate/" + ROUTE, "exact"), ("POST /" + ROUTE, "exact")]
        )

    def test_only_G_carries_the_stored_idempotency_key(self):
        data, tail = self.reviewed()
        self.uuids[:] = [KEYS[0]]
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        check, post = result[2].requests
        self.assertEqual(check["headers"], HEADERS)
        self.assertEqual(post["headers"], dict(HEADERS, **{"Idempotency-Key": KEYS[0]}))
        self.assertEqual(self.receipt()["idempotency_key"], KEYS[0])

    def test_every_receipt_gets_a_fresh_uuid4_key(self):
        self.uuids[:] = list(KEYS)
        for index in range(2):
            result, receipt = self.dispatched(net.submit_reply(RID))
            self.assertEqual(receipt["idempotency_key"], KEYS[index])
            self.assertEqual(result[2].requests[1]["headers"]["Idempotency-Key"], KEYS[index])
        self.uuids[:] = []
        found = [self.dispatched(net.submit_reply(RID))[1]["idempotency_key"] for _ in range(2)]
        self.assertNotEqual(found[0], found[1])
        for key in found + [self.write.STORE.new_uuid()]:
            self.assertRegex(key, UUID4)

    def test_a_fresh_price_within_the_agreed_amount_continues(self):
        for fresh in ("0.04", "0.010", "0"):
            with self.subTest(fresh=fresh):
                data, tail = self.reviewed(self.prompts.pop(0))
                result = self.run_generate(
                    tail, net.estimate_reply(fresh, "0.640"), net.submit_reply(RID)
                )
                found = self.assertOk(result)
                money = (found["fresh_usd"], found["estimate_usd"], found["max_usd"])
                self.assertEqual(money, (fresh, "0.035", "0.04"))
                receipt = self.receipt(found["receipt"])
                self.assertEqual((receipt["fresh_usd"], receipt["fresh_credits"]), (fresh, "0.640"))

    def test_a_fresh_price_above_the_agreed_amount_is_not_sent(self):
        data, tail = self.reviewed()
        result = self.run_generate(tail, net.estimate_reply("0.05", "0.800"), net.submit_reply(RID))
        self.assertError(result, "not_sent", 10)
        error = result[1]["error"]
        rid = error["receipt"]
        self.assertEqual(
            (error["reason"], error["usd"], error["max_usd"]), ("price_above_max", "0.05", "0.04")
        )
        self.assertEqual(len(result[2].requests), 1, "no generation request")
        receipt = self.receipt(rid)
        found = (receipt["state"], receipt["stage"], receipt["reason"], receipt["pending_body"])
        self.assertEqual(found, ("not_sent", "final", "price_above_max", None))
        found = (receipt["fresh_usd"], receipt["fresh_credits"], receipt["http_status"])
        self.assertEqual(found, ("0.05", "0.800", 200))
        self.assertEqual(self.records("reviews"), [], "the review is voided")
        self.assertEqual(claims(result), [])
        self.local(self.run_generate(tail, net.estimate_reply()), "review_missing", 3, receipts=1)

    def test_a_refused_final_price_check_is_not_sent_and_voids_the_review(self):
        for status in (400, 422):
            with self.subTest(status=status):
                data, tail = self.reviewed(self.prompts.pop(0))
                result = self.run_generate(tail, net.error_reply(status, correlation="corr-p"))
                self.assertError(result, "not_sent", 10)
                error = result[1]["error"]
                found = (error["reason"], error["http_status"], error["correlation_id"])
                self.assertEqual(found, ("estimate_refused", status, "corr-p"))
                receipt = self.receipt(error["receipt"])
                found = (
                    receipt["state"],
                    receipt["reason"],
                    receipt["http_status"],
                    receipt["correlation_id"],
                )
                self.assertEqual(found, ("not_sent", "estimate_refused", status, "corr-p"))
                self.assertEqual(self.records("reviews"), [])
                self.assertTrue(result[1]["untrusted"])

    def test_other_final_price_check_failures_keep_the_review(self):
        cases = [
            (401, "key_rejected", 4),
            (403, "insufficient_credits", 4),
            (404, "model_unavailable", 4),
        ]
        cases += [
            (423, "model_unavailable", 4),
            (503, "model_unavailable", 4),
            (302, "higgsfield_unavailable", 8),
        ]
        cases += [
            (429, "higgsfield_unavailable", 8),
            (500, "higgsfield_unavailable", 8),
            (418, "bad_response", 1),
        ]
        data, tail = self.reviewed()
        for status, code, exit_code in cases:
            with self.subTest(status=status):
                result = self.run_generate(tail, net.error_reply(status))
                self.assertError(result, code, exit_code)
                self.assertEqual(len(result[2].requests), 1)
                receipt = self.receipt(result[1]["error"]["receipt"])
                found = (receipt["state"], receipt["reason"], receipt["http_status"])
                self.assertEqual(found, ("not_sent", "price_check_failed", status))
                self.assertEqual(len(self.records("reviews")), 1, "the review is kept")
        result = self.run_generate(tail, net.json_reply({"usd": "abc", "credits": "1"}))
        self.assertError(result, "bad_response", 1)
        self.assertEqual(
            self.receipt(result[1]["error"]["receipt"])["reason"], "price_check_failed"
        )
        steps = (net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertOk(self.run_generate(tail, *steps))

    def test_transport_failures_of_the_final_price_check_keep_the_review(self):
        cases = [(net.Phase("connect", ConnectionRefusedError()), "network_error")]
        cases += [(net.Phase("connect", ssl.SSLError("certificate")), "tls_failed")]
        cases += [(net.Phase("getresponse", ConnectionResetError()), "network_error")]
        data, tail = self.reviewed()
        for step, code in cases:
            with self.subTest(code=code, phase=step.phase):
                result = self.run_generate(tail, step)
                self.assertError(result, code, 8)
                receipt = self.receipt(result[1]["error"]["receipt"])
                found = (receipt["state"], receipt["reason"], receipt["http_status"])
                self.assertEqual(found, ("not_sent", "price_check_failed", None))
                self.assertEqual(len(self.records("reviews")), 1)

    def test_a_reflected_key_at_the_final_price_check(self):
        data, tail = self.reviewed()
        reply = net.json_reply({"usd": "0.035", "credits": "1", "echo": S.FAKE_SECRET})
        result = self.run_generate(tail, reply)
        self.assertError(result, "credential_reflected", 4)
        error = result[1]["error"]
        self.assertEqual((error["credential"], error["receipt_state"]), ("key_secret", "not_sent"))
        self.assertEqual(self.receipt(error["receipt"])["reason"], "price_check_failed")
        self.assertEqual(len(self.records("reviews")), 1)
        self.assertTrue((self.root / "reflected.json").exists())


class DispatchTests(GenerateCase):
    def test_a_stop_before_the_dispatching_write(self):
        data, tail = self.reviewed()
        result = self.run_generate(
            tail, net.estimate_reply("0.035"), net.submit_reply(RID), stop=lambda: True
        )
        self.assertError(result, "not_sent", 10)
        self.assertEqual(result[1]["error"]["reason"], "stopped")
        self.assertEqual(len(result[2].requests), 1)
        receipt = self.receipt(result[1]["error"]["receipt"])
        found = (receipt["state"], receipt["reason"], receipt["fresh_usd"], receipt["pending_body"])
        self.assertEqual(found, ("not_sent", "stopped", "0.035", None))
        self.assertEqual(claims(result), [], "never claimed")
        self.assertEqual(len(self.records("reviews")), 1, "the review is not consumed")

    def test_a_stop_after_the_claim(self):
        data, tail = self.reviewed()
        asked = []

        def stop():
            asked.append(1)
            return len(asked) > 1

        result = self.run_generate(
            tail, net.estimate_reply("0.035"), net.submit_reply(RID), stop=stop
        )
        self.assertError(result, "not_sent", 10)
        self.assertEqual(result[1]["error"]["reason"], "stopped")
        self.assertEqual((len(result[2].requests), len(asked)), (1, 2))
        receipt = self.receipt(result[1]["error"]["receipt"])
        self.assertEqual(
            (receipt["state"], receipt["reason"], receipt["pending_body"]),
            ("not_sent", "stopped", None),
        )
        self.assertEqual(claims(result), [receipt["receipt"]])

    def test_too_little_time_before_the_dispatching_write(self):
        data, tail = self.reviewed()
        deadline = self.clock.now + 90

        def check(entry):
            self.clock.now = deadline - 19
            return net.estimate_reply("0.035")

        result = self.run_generate(tail, check, net.submit_reply(RID))
        self.assertError(result, "not_sent", 10)
        self.assertEqual(result[1]["error"]["reason"], "deadline")
        self.assertEqual((len(result[2].requests), claims(result)), (1, []))
        self.assertEqual(self.receipt()["reason"], "deadline")

    def test_too_little_time_before_G(self):
        data, tail = self.reviewed()
        deadline = self.clock.now + 90
        self.spy("claim", before=lambda ctx, rid: setattr(self.clock, "now", deadline - 19))
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertError(result, "not_sent", 10)
        self.assertEqual(result[1]["error"]["reason"], "deadline")
        self.assertEqual(len(result[2].requests), 1, "G is never sent")
        receipt = self.receipt()
        self.assertEqual(
            (receipt["state"], receipt["reason"], receipt["pending_body"]),
            ("not_sent", "deadline", None),
        )

    def test_exactly_twenty_seconds_left_is_enough(self):
        data, tail = self.reviewed()
        deadline = self.clock.now + 90

        def check(entry):
            self.clock.now = deadline - 20
            return net.estimate_reply("0.035")

        self.assertOk(self.run_generate(tail, check, net.submit_reply(RID)))

    def test_the_dispatching_write_and_the_consumed_review_come_before_G(self):
        data, tail = self.reviewed()
        step, seen = self.at_request(net.submit_reply(RID))
        self.assertOk(self.run_generate(tail, net.estimate_reply("0.035", "0.560"), step))
        ((receipts, reviews),) = seen
        (receipt,) = receipts
        found = (receipt["state"], receipt["stage"], receipt["pending_body"], receipt["reason"])
        self.assertEqual(found, ("dispatching", "dispatch", REAL, None))
        self.assertEqual((receipt["fresh_usd"], receipt["fresh_credits"]), ("0.035", "0.560"))
        self.assertEqual(reviews, [], "the review is consumed before G")
        self.assertEqual(self.records("reviews"), [])

    def test_the_claimed_line_follows_the_durable_receipt_and_precedes_G(self):
        data, tail = self.reviewed()
        claimed = self.spy("claim", before=lambda ctx, rid: self.receipt(rid)["state"])
        order = []

        def post(entry):
            order.append(len(claimed))
            return net.submit_reply(RID)

        result = self.run_generate(tail, net.estimate_reply("0.035"), post, claimed=True)
        self.assertEqual((claimed, order), (["dispatching"], [1]))
        lines = result[3].splitlines()
        self.assertEqual(
            json.loads(lines[1]), {"event": "claimed", "receipt": self.receipt()["receipt"]}
        )
        self.assertEqual(json.loads(lines[2])["status"], "ok")

    def test_a_receipt_that_cannot_be_written_sends_nothing(self):
        def fail(count):
            if count == 1:
                raise OSError("disk full")

        data, tail = self.reviewed()
        self.spy("save_receipt", fail=fail)
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        self.local(result, "receipt_not_writable", 3)

    def test_a_dispatching_write_that_fails_sends_no_generation(self):
        def fail(count):
            if count == 2:
                raise OSError("disk full")

        data, tail = self.reviewed()
        self.spy("save_receipt", fail=fail)
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertError(result, "receipt_not_writable", 3)
        self.assertEqual((len(result[2].requests), claims(result)), (1, []))
        self.assertEqual(self.receipt()["state"], "pricing", "settled by the next lock")

    def test_a_review_that_cannot_be_consumed_is_not_sent(self):
        data, tail = self.reviewed()
        with mock.patch.object(self.write.STORE, "take_review", side_effect=OSError("busy disk")):
            result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertError(result, "not_sent", 10)
        self.assertEqual(result[1]["error"]["reason"], "review_not_consumed")
        self.assertEqual((len(result[2].requests), claims(result)), (1, []))
        receipt = self.receipt()
        found = (receipt["state"], receipt["reason"], receipt["pending_body"])
        self.assertEqual(found, ("not_sent", "review_not_consumed", None))


class ClassificationTests(GenerateCase):
    def test_a_valid_2xx_reply_is_submitted(self):
        for http in (200, 201, 202):
            with self.subTest(http=http):
                result, receipt = self.dispatched(
                    net.submit_reply(RID, "queued", http=http), wall=S.WALL + 75
                )
                data = self.assertOk(result)
                self.assertEqual(sorted(data), SUCCESS_KEYS)
                expected = {"receipt": receipt["receipt"], "state": "submitted", "request_id": RID}
                expected.update(provider_status="queued", profile="recraft", kind="image")
                expected.update(estimate_usd="0.035", fresh_usd="0.035", max_usd="0.04")
                expected.update(http_status=http, correlation_id=None, next="status")
                self.assertEqual(data, expected)
                self.assertFalse(result[1]["untrusted"])
                found = (
                    receipt["state"],
                    receipt["stage"],
                    receipt["request_id"],
                    receipt["pending_body"],
                )
                self.assertEqual(found, ("submitted", "final", RID, None))
                self.assertEqual(
                    (receipt["http_status"], receipt["provider_checked"]), (http, utc(S.WALL + 75))
                )

    def test_a_correlation_id_makes_the_result_untrusted(self):
        value = json.loads(net.submit_reply(RID).body)
        result, receipt = self.dispatched(net.json_reply(value, correlation="corr-g-1"))
        data = self.assertOk(result)
        self.assertEqual(
            (data["correlation_id"], receipt["correlation_id"]), ("corr-g-1", "corr-g-1")
        )
        self.assertTrue(result[1]["untrusted"])

    def test_a_2xx_reply_that_cannot_be_checked_is_accepted_unverified(self):
        base = net.API + "/requests/" + RID
        cases = [(net.json_reply(b"not json"), None), (net.submit_reply(RID, "weird"), RID)]
        cases += [(net.submit_reply(RID, status_url="https://evil.example/s"), RID)]
        cases += [(net.submit_reply(RID, cancel_url=base + "/status"), RID)]
        cases += [(net.json_reply({"request_id": "abc", "status": "queued"}, 202), None)]
        cases += [(net.json_reply({"request_id": RID.upper(), "status": "queued"}, 201), None)]
        cases += [(net.json_reply({"request_id": RID}), RID), (net.json_reply([RID]), None)]
        for step, request_id in cases:
            with self.subTest(body=step.body[:60]):
                result, receipt = self.dispatched(step)
                self.assertError(result, "accepted_unverified", 5)
                self.assertEqual(result[1]["error"]["receipt"], receipt["receipt"])
                found = (receipt["state"], receipt["request_id"], receipt["pending_body"])
                self.assertEqual(
                    found, ("accepted_unverified", request_id, self.real()), "the UUID is kept"
                )
                self.assertTrue(self.store.blocking(receipt))
                self.unblock(receipt["receipt"])

    def test_400_and_422_are_refused(self):
        for status in (400, 422):
            with self.subTest(status=status):
                result, receipt = self.dispatched(net.error_reply(status, correlation="corr-r"))
                self.assertError(result, "submit_refused", 7)
                error = result[1]["error"]
                self.assertEqual(
                    (error["http_status"], error["correlation_id"]), (status, "corr-r")
                )
                found = (
                    receipt["state"],
                    receipt["pending_body"],
                    receipt["request_id"],
                    receipt["http_status"],
                )
                self.assertEqual(found, ("refused", None, None, status))
                self.assertFalse(self.store.blocking(receipt))

    def test_401_403_404_and_423_are_refused(self):
        cases = [(401, "key_rejected"), (403, "insufficient_credits"), (404, "model_unavailable")]
        for status, code in cases + [(423, "model_unavailable")]:
            with self.subTest(status=status):
                result, receipt = self.dispatched(net.error_reply(status))
                self.assertError(result, code, 4)
                self.assertEqual(result[1]["error"]["http_status"], status)
                self.assertEqual((receipt["state"], receipt["pending_body"]), ("refused", None))

    def assertUnknown(self, result, receipt, status):
        self.assertError(result, "outcome_unknown")
        self.assertEqual(result[0], 5, "exit 5")
        error = result[1]["error"]
        self.assertEqual((error["receipt"], error["http_status"]), (receipt["receipt"], status))
        found = (receipt["state"], receipt["stage"], receipt["pending_body"], receipt["request_id"])
        self.assertEqual(found, ("outcome_unknown", "final", self.real(), None))
        self.assertTrue(self.store.blocking(receipt))
        self.unblock(receipt["receipt"])

    def test_redirects_and_429_are_outcome_unknown(self):
        for status in (301, 302, 307, 429):
            with self.subTest(status=status):
                result, receipt = self.dispatched(net.error_reply(status))
                self.assertUnknown(result, receipt, status)

    def test_server_errors_and_other_statuses_are_outcome_unknown(self):
        for status in (500, 502, 503, 504, 204, 409, 418):
            with self.subTest(status=status):
                result, receipt = self.dispatched(net.error_reply(status))
                self.assertUnknown(result, receipt, status)

    def test_a_failure_after_connect_is_outcome_unknown(self):
        for phase in ("request", "getresponse", "read"):
            with self.subTest(phase=phase):
                result, receipt = self.dispatched(net.Phase(phase, ConnectionResetError()))
                self.assertUnknown(result, receipt, 200 if phase == "read" else None)

    def test_a_tcp_connect_failure_is_not_sent(self):
        result, receipt = self.dispatched(net.Phase("connect", ConnectionRefusedError()))
        self.assertError(result, "not_sent", 10)
        error = result[1]["error"]
        self.assertEqual(
            (error["reason"], error["receipt"]), ("connect_failed", receipt["receipt"])
        )
        self.assertEqual(error["message"], NOT_SENT)
        found = (receipt["state"], receipt["reason"], receipt["pending_body"])
        self.assertEqual(found, ("not_sent", "connect_failed", None))
        self.assertFalse(self.store.blocking(receipt))

    def test_a_tls_failure_at_connect_is_not_sent_tls_failed(self):
        result, receipt = self.dispatched(
            net.Phase("connect", ssl.SSLError("certificate verify failed"))
        )
        self.assertError(result, "not_sent", 10)
        self.assertEqual(result[1]["error"]["reason"], "tls_failed")
        self.assertEqual((receipt["state"], receipt["reason"]), ("not_sent", "tls_failed"))

    def test_the_not_sent_message(self):
        self.assertEqual(self.rest.ERRORS["not_sent"], (10, NOT_SENT))

    def test_a_reply_holding_the_key_keeps_the_classification(self):
        reply = net.submit_reply(RID, echo=S.FAKE_KEY_ID + ":" + S.FAKE_SECRET)
        result, receipt = self.dispatched(reply)
        self.assertError(result, "credential_reflected", 4)
        error = result[1]["error"]
        self.assertEqual((error["receipt_state"], receipt["state"]), ("submitted", "submitted"))
        self.assertTrue((self.root / "reflected.json").exists())

    def test_receipt_not_finalized_when_the_final_save_fails(self):
        def fail(count):
            if count == 3:
                raise OSError("disk full")

        data, tail = self.reviewed()
        original = self.write.STORE.save_receipt
        with mock.patch.object(self.write.STORE, "save_receipt", self.failing(original, fail)):
            result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        self.assertError(result, "receipt_not_finalized", 5)
        rid = result[1]["error"]["receipt"]
        self.assertEqual(self.receipt(rid)["state"], "dispatching")
        later = self.run_estimate(
            net.estimate_reply(), wall=S.WALL + 120, shape={"prompt": PROMPTS[0]}
        )
        self.assertError(later, "generation_blocked", 11)
        self.assertEqual(self.receipt(rid)["state"], "outcome_unknown", "settled by the next lock")

    def test_one_request_each_never_retried(self):
        for step in (
            net.error_reply(500),
            net.error_reply(503),
            net.Phase("getresponse", OSError()),
        ):
            with self.subTest(step=type(step).__name__):
                result = self.flow(
                    net.estimate_reply("0.035"), step, net.submit_reply(RID), net.submit_reply(RID)
                )
                self.assertEqual(len(result[2].requests), 2, "E' and G once each")
                self.unblock(receipt_of(result))

    def test_no_webhook_anywhere(self):
        result, receipt = self.dispatched(net.submit_reply(RID))
        for entry in result[2].requests:
            self.assertNotIn("?", entry["target"])
            self.assertNotIn(b"hf_webhook", entry["body"])
            self.assertNotIn("hf_webhook", entry["target"] + json.dumps(entry["headers"]))
        self.assertEqual(
            [r["target"] for r in result[2].requests], ["/estimate/" + ROUTE, "/" + ROUTE]
        )
