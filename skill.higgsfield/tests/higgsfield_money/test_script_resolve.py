"""hf_terminal.py resolve (design 7.9): the lock taken before the receipt is read and held through
the dialog; every answer within 120 s; the exact dialog lines, the choices offered and the three
"not offered" lines; the replay conditions (1 hour, 3 tries, the same key, the cap); the replay's
price check E'' of the stored body; the consent; the durable replay entry and the claimed line
before the one POST with the stored body and Idempotency-Key; every replay row; check; the
verdicts; unknown_receipt.

Since 2026-10-16 the caps count a rolling 24 hours (owner decision), so the consent names the
last 24 hours and replay entries carry no "day".
"""

import contextlib
import json
import signal
import ssl
import time
from unittest import mock

from higgsfield_harness import fakes_net as net, fakes_store as stores, support as S

RID, OTHER, ROUTE = S.REQUEST_ID, S.OTHER_REQUEST, "recraft/v4.1/text-to-image"
REAL = '{"aspect_ratio":"1:1","output_format":"jpg","prompt":"' + S.PROMPT + '","resolution":"1k"}'
CREATED = S.WALL + 60
CONSOLE = (
    "This generation may have reached Higgsfield. Look for a request made at that time in the"
    " Requests list of the Higgsfield API console (https://open.higgsfield.ai)."
)
REPLAY_LINE = (
    "  replay       price the same request again, then send it with the same idempotency key"
    " (until {UNTIL})"
)
CHECK_LINE = "  check        read the status of the recorded request ID"
CREATED_LINE = "  created      you saw that it was created: record that and unblock"
NOT_CREATED_LINE = "  not_created  you saw that it was not created: record that and unblock"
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
HEADERS = {"Accept": "application/json", "Accept-Encoding": "identity"}
HEADERS.update(
    {"Content-Type": "application/json", "User-Agent": "branespace-skill-higgsfield/0.2.0"}
)
HEADERS["Authorization"] = "Key " + S.FAKE_KEY_ID + ":" + S.FAKE_SECRET
DATA_KEYS = sorted(
    ["receipt", "state", "resolution", "replays", "request_id", "http_status", "fresh_usd"]
)


def utc(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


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


class ResolveCase(S.ScriptTestCase):
    def blocked(self, *steps, prompt=S.PROMPT):
        """A blocking receipt of one request: outcome_unknown unless steps say otherwise."""
        data, tail = self.estimated(prompt=prompt)
        steps = steps or (net.estimate_reply("0.035"), net.error_reply(503))
        result = self.run_generate(tail, *steps)
        claims = [json.loads(line) for line in result[3].splitlines() if '"claimed"' in line]
        rid = claims[0]["receipt"]
        self.assertTrue(self.store.blocking(self.receipt(rid)))
        return rid

    def unverified(self, request_id=RID):
        step = net.submit_reply(RID, "weird") if request_id else net.json_reply(b"not json")
        rid = self.blocked(net.estimate_reply("0.035"), step)
        self.assertEqual(self.receipt(rid)["state"], "accepted_unverified")
        return rid

    def resolve(self, rid, *steps, answers=(), wall=S.WALL + 120, **hooks):
        self.answers[:] = list(answers)
        self.said[:] = []
        hooks = dict({"cwd": str(self.temp), "pwd": str(self.temp), "wall": lambda: wall}, **hooks)
        return self.run_script("terminal", ["resolve", "--receipt=" + rid], *steps, **hooks)

    def edit(self, rid, **changes):
        record = dict(self.receipt(rid), **changes)
        self.write_record("receipts", record, "receipt")
        return record

    def unchanged(self, rid, before, result, code, exit_code, requests=0):
        self.assertError(result, code, exit_code)
        self.assertEqual(len(result[2].requests), requests)
        self.assertEqual(self.receipt(rid), before, "the receipt is unchanged")
        self.assertTrue(self.store.blocking(self.receipt(rid)), "still blocking")

    def header(self, rid, state="outcome_unknown", ago="60 seconds"):
        line = "Receipt {}: Recraft V4.1 image, created {} ({} ago), state {}."
        return line.format(rid, utc(CREATED), ago, state)

    def replay(self, rid, *steps, **hooks):
        """resolve with the three typed answers of a replay."""
        return self.resolve(rid, *steps, answers=["replay", rid, "replay"], **hooks)


class LockTests(ResolveCase):
    def test_the_lock_is_taken_before_the_receipt_is_read(self):
        rid, seen = self.blocked(), []
        original = self.terminal.STORE.receipts

        def receipts(state):
            seen.append(state.lock is not None)
            return original(state)

        with mock.patch.object(self.terminal.STORE, "receipts", receipts):
            self.assertOk(self.resolve(rid, answers=["not_created", rid]))
        self.assertTrue(seen and all(seen), seen)

    def test_the_lock_is_held_through_the_dialog(self):
        rid, found = self.blocked(), []

        def try_lock():
            state = self.store.open_state(str(self.root), False)
            try:
                with no_wait():
                    self.store.lock(state.folder, "state.lock", "state_unsafe")
            except self.store.Refused as refused:
                found.append(refused.code)
            finally:
                state.close()
            return "not_created"

        self.assertOk(self.resolve(rid, answers=[try_lock, rid]))
        self.assertEqual(found, ["busy"])

    def test_an_agent_command_meanwhile_gets_busy(self):
        rid, found = self.blocked(), []

        def estimate():
            vault = stores.FakeVault(self.vaults.Refused, self.value)
            with no_wait():
                shape = {"prompt": "A tram in the rain"}
                result = self.run_estimate(wall=S.WALL + 100, shape=shape, vault=vault)
            found.append((result[1]["error"]["code"], len(result[2].requests)))
            return rid

        self.assertOk(self.resolve(rid, answers=["not_created", estimate]))
        self.assertEqual(found, [("busy", 0)])


class AnswerTests(ResolveCase):
    def test_every_answer_is_asked_with_a_120_second_timeout(self):
        rid, asked, typed = self.blocked(), [], ["replay", None, "replay"]
        typed[1] = rid

        def ask(prompt, timeout=None):
            asked.append((prompt, timeout))
            return typed.pop(0)

        steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
        self.assertOk(self.resolve(rid, *steps, ask=ask))
        prompts = [
            "Type your choice: ",
            "Type the receipt ID to replay it: ",
            "Type replay to send it: ",
        ]
        self.assertEqual(asked, [(prompt, 120) for prompt in prompts])

    def late(self, answer, seconds):
        def typed():
            self.clock.now += seconds
            return answer

        return typed

    def test_a_late_answer_is_input_invalid_and_changes_nothing(self):
        rid = self.blocked()
        before = self.receipt(rid)
        result = self.resolve(rid, answers=[self.late("not_created", 121), rid])
        self.unchanged(rid, before, result, "input_invalid", 2)
        result = self.resolve(rid, answers=["not_created", self.late(rid, 121)])
        self.unchanged(rid, before, result, "input_invalid", 2)
        self.assertOk(
            self.resolve(rid, answers=[self.late("not_created", 120), self.late(rid, 120)])
        )

    def test_a_late_consent_sends_no_generation(self):
        rid = self.blocked()
        before = self.receipt(rid)
        steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
        result = self.resolve(rid, *steps, answers=["replay", rid, self.late("replay", 121)])
        self.unchanged(rid, before, result, "input_invalid", 2, requests=1)

    def test_the_network_time_counts_from_the_last_answer(self):
        rid = self.blocked()
        steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
        answers = [self.late("replay", 110), self.late(rid, 110), self.late("replay", 110)]
        self.assertOk(self.resolve(rid, *steps, answers=answers))


class DialogTests(ResolveCase):
    def test_the_dialog_of_a_replayable_receipt(self):
        rid = self.blocked()
        data = self.assertOk(self.resolve(rid, answers=["not_created", rid]))
        lines = [
            self.header(rid),
            CONSOLE,
            "Choose one:",
            REPLAY_LINE.replace("{UNTIL}", utc(CREATED + 3600)),
        ]
        lines += [CREATED_LINE, NOT_CREATED_LINE, "Type your choice: "]
        lines += ["Type the receipt ID to record not_created: "]
        self.assertEqual(self.said, lines)
        self.assertEqual(sorted(data), DATA_KEYS)

    def test_an_accepted_unverified_receipt_without_a_request_id_offers_replay(self):
        rid = self.unverified(None)
        self.assertOk(self.resolve(rid, answers=["created", rid]))
        until = REPLAY_LINE.replace("{UNTIL}", utc(CREATED + 3600))
        self.assertEqual(
            self.said[:4], [self.header(rid, "accepted_unverified"), CONSOLE, "Choose one:", until]
        )
        self.assertNotIn(CHECK_LINE, self.said)

    def test_a_request_id_offers_check_and_never_replay(self):
        rid = self.unverified()
        before = self.receipt(rid)
        result = self.resolve(rid, net.estimate_reply(), answers=["replay"])
        self.unchanged(rid, before, result, "input_invalid", 2)
        lines = [self.header(rid, "accepted_unverified"), CONSOLE, "Choose one:", CHECK_LINE]
        self.assertEqual(self.said, lines + [CREATED_LINE, NOT_CREATED_LINE, "Type your choice: "])

    def test_replay_is_not_offered_after_one_hour(self):
        rid = self.blocked()
        before = self.receipt(rid)
        result = self.resolve(rid, net.estimate_reply(), answers=["replay"], wall=CREATED + 3601)
        self.unchanged(rid, before, result, "input_invalid", 2)
        self.assertEqual(self.said[3], NOT_OFFERED["window"])
        self.assertEqual(self.said[0], self.header(rid, ago="60 minutes"))
        steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
        self.assertOk(self.replay(rid, *steps, wall=CREATED + 3600))

    def test_replay_is_not_offered_after_three_tries(self):
        rid = self.blocked()
        tries = [
            {"at": utc(CREATED + 10 * n), "fresh_usd": "0.035", "state": "unknown"}
            for n in (1, 2, 3)
        ]
        before = self.edit(rid, replays=tries)
        result = self.resolve(rid, net.estimate_reply(), answers=["replay"])
        self.unchanged(rid, before, result, "input_invalid", 2)
        self.assertEqual(self.said[3], NOT_OFFERED["tries"])
        self.edit(rid, replays=tries[:2])
        steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
        self.assertOk(self.replay(rid, *steps))
        self.assertEqual(len(self.receipt(rid)["replays"]), 3)

    def test_replay_is_not_offered_with_another_saved_key(self):
        rid = self.blocked()
        before = self.receipt(rid)
        refused = self.terminal.REST.OS_VAULT.Refused
        other = stores.FakeVault(refused, self.model.encode(S.OTHER_KEY_ID, S.OTHER_SECRET))
        for vault in (other, stores.FakeVault(refused, None)):
            with self.subTest(key=vault.value is not None):
                result = self.resolve(rid, net.estimate_reply(), answers=["replay"], vault=vault)
                self.unchanged(rid, before, result, "input_invalid", 2)
                self.assertEqual(self.said[3], NOT_OFFERED["key"])

    def test_a_key_changed_after_the_dialog_closes_the_replay(self):
        rid = self.blocked()
        before = self.receipt(rid)
        other = self.model.encode(S.OTHER_KEY_ID, S.OTHER_SECRET)
        vault = stores.FakeVault(
            self.terminal.REST.OS_VAULT.Refused, self.value, read=[self.value, other]
        )
        result = self.resolve(rid, net.estimate_reply(), answers=["replay"], vault=vault)
        self.unchanged(rid, before, result, "replay_closed", 3)

    def test_any_other_answer_is_input_invalid(self):
        rid = self.blocked()
        before = self.receipt(rid)
        for typed in ("Replay", "", "check", "yes", "not created", rid):
            with self.subTest(typed=typed):
                result = self.resolve(rid, net.estimate_reply(), answers=[typed])
                self.unchanged(rid, before, result, "input_invalid", 2)

    def test_unknown_receipt_for_a_missing_or_settled_receipt(self):
        self.assertError(self.resolve("0123456789abcdef"), "unknown_receipt", 3)
        data, tail = self.estimated()
        done = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        rid = self.assertOk(done)["receipt"]
        self.assertError(self.resolve(rid), "unknown_receipt", 3)
        self.assertEqual(self.said, [], "no dialog")

    def test_a_dispatching_replay_blocks_on_its_own(self):
        rid = self.blocked()
        row = dict(
            self.receipt(rid),
            state="submitted",
            resolution={"verdict": "replayed", "at": utc(S.WALL)},
        )
        row["replays"] = [{"at": utc(S.WALL + 100), "fresh_usd": "0.035", "state": "dispatching"}]
        self.assertTrue(self.terminal.STORE.blocking(row))
        row["replays"][0]["state"] = "unknown"
        self.assertFalse(self.terminal.STORE.blocking(row))


class PriceCheckTests(ResolveCase):
    def test_the_replay_is_priced_first_with_the_stored_body(self):
        rid = self.blocked()
        steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
        result = self.replay(rid, *steps)
        self.assertOk(result)
        check, post = result[2].requests
        self.assertEqual(
            (check["target"], check["body"]), ("/estimate/" + ROUTE, REAL.encode("ascii"))
        )
        self.assertEqual(check["headers"], HEADERS, "no Idempotency-Key on an estimate")
        prompts = [call["prompt"] for call in result[1]["calls"]]
        self.assertEqual(prompts, ["exact", "exact"])

    def test_a_price_above_the_agreed_amount_sends_nothing(self):
        rid = self.blocked()
        before = self.receipt(rid)
        result = self.replay(rid, net.estimate_reply("0.05"), net.submit_reply(OTHER))
        self.unchanged(rid, before, result, "replay_price_changed", 7, requests=1)
        self.assertEqual(
            (result[1]["error"]["usd"], result[1]["error"]["max_usd"]), ("0.05", "0.04")
        )
        steps = (net.estimate_reply("0.04"), net.submit_reply(OTHER))
        self.assertOk(self.replay(rid, *steps))

    def test_a_price_above_the_ceiling_sends_nothing(self):
        rid = self.blocked()
        before = self.edit(rid, max_usd="9.99")
        result = self.replay(rid, net.estimate_reply("6.00"))
        self.unchanged(rid, before, result, "replay_price_changed", 7, requests=1)
        self.assertEqual(
            (result[1]["error"]["usd"], result[1]["error"]["max_usd"]), ("6.00", "9.99")
        )

    def test_a_failed_price_check_sends_nothing(self):
        rid = self.blocked()
        before = self.receipt(rid)
        cases = [
            (net.error_reply(401), "key_rejected", 4),
            (net.error_reply(500), "higgsfield_unavailable", 8),
        ]
        cases += [
            (net.error_reply(400), "estimate_refused", 1),
            (net.json_reply(b"[]"), "bad_response", 1),
        ]
        cases += [(net.Phase("connect", ConnectionRefusedError()), "network_error", 8)]
        for step, code, exit_code in cases:
            with self.subTest(code=code):
                result = self.replay(rid, step, net.submit_reply(OTHER))
                self.unchanged(rid, before, result, code, exit_code, requests=1)


class ConsentTests(ResolveCase):
    def test_the_consent_names_the_current_price_and_the_count(self):
        rid = self.blocked()
        steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
        self.assertOk(self.replay(rid, *steps))
        price = "Higgsfield's current price for this exact request is 0.035 USD (agreed at most 0.04 USD)."
        consent = CONSENT.replace("{USED}", "1").replace("{CAP}", "10").replace("{KIND}", "image")
        index = self.said.index("Type your choice: ")
        tail = [price, consent, "Type the receipt ID to replay it: ", "Type replay to send it: "]
        self.assertEqual(self.said[index + 1 :], tail)

    def test_the_typed_receipt_id_is_required(self):
        rid = self.blocked()
        before = self.receipt(rid)
        # A random ID may be all digits, so its upper case can equal it: skip that case.
        for typed in [t for t in ("0123456789abcdef", rid.upper(), "replay", "") if t != rid]:
            with self.subTest(typed=typed):
                steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
                result = self.resolve(rid, *steps, answers=["replay", typed, "replay"])
                self.unchanged(rid, before, result, "input_invalid", 2, requests=1)

    def test_the_typed_word_replay_is_required(self):
        rid = self.blocked()
        before = self.receipt(rid)
        for typed in ("Replay", "yes", rid, ""):
            with self.subTest(typed=typed):
                steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
                result = self.resolve(rid, *steps, answers=["replay", rid, typed])
                self.unchanged(rid, before, result, "input_invalid", 2, requests=1)


class SendTests(ResolveCase):
    def test_the_replay_entry_is_durable_before_the_post(self):
        rid, seen = self.blocked(), []

        def post(entry):
            seen.append(self.receipt(rid)["replays"])
            return net.submit_reply(OTHER)

        self.assertOk(self.replay(rid, net.estimate_reply("0.035"), post, wall=S.WALL + 130))
        self.assertEqual(
            seen, [[{"at": utc(S.WALL + 130), "fresh_usd": "0.035", "state": "dispatching"}]]
        )

    def test_the_claimed_line_comes_before_the_post(self):
        rid, order = self.blocked(), []
        original = self.terminal.REST.claim

        def claim(ctx, receipt):
            order.append(("claim", self.receipt(receipt)["replays"][-1]["state"]))
            return original(ctx, receipt)

        def post(entry):
            order.append(("post", None))
            return net.submit_reply(OTHER)

        with mock.patch.object(self.terminal.REST, "claim", claim):
            result = self.replay(rid, net.estimate_reply("0.035"), post, claimed=True)
        self.assertEqual(order, [("claim", "dispatching"), ("post", None)])
        self.assertEqual(
            json.loads(result[3].splitlines()[1]), {"event": "claimed", "receipt": rid}
        )

    def test_the_post_sends_the_stored_body_and_idempotency_key(self):
        rid = self.blocked()
        receipt = self.receipt(rid)
        self.uuids[:] = ["1b4e28ba-2fa1-41d2-883f-0016d3cca427"]
        result = self.replay(rid, net.estimate_reply("0.035"), net.submit_reply(OTHER))
        post = result[2].requests[1]
        self.assertEqual((post["method"], post["target"]), ("POST", "/" + ROUTE))
        self.assertEqual(post["body"], receipt["pending_body"].encode("ascii"), "byte for byte")
        self.assertEqual(
            post["headers"], dict(HEADERS, **{"Idempotency-Key": receipt["idempotency_key"]})
        )
        self.assertEqual(receipt["idempotency_key"], S.IDEMPOTENCY, "the key made with the receipt")


class ReplayRowTests(ResolveCase):
    def replayed(self, rid, step, **hooks):
        self.edit(rid, replays=[])
        steps = (net.estimate_reply("0.035"), step)
        result = self.replay(rid, *steps, **hooks)
        self.assertEqual(len(result[2].requests), 2, "E'' and G, once each")
        return result, self.receipt(rid)

    def assertStill(self, receipt, entry):
        self.assertEqual(receipt["replays"][-1]["state"], entry)
        found = (receipt["state"], receipt["pending_body"], receipt["resolution"])
        self.assertEqual(found, ("outcome_unknown", REAL, None))
        self.assertTrue(self.store.blocking(receipt), "still blocking")

    def test_a_valid_2xx_is_returned_and_lifts_the_block(self):
        rid = self.blocked()
        result, receipt = self.replayed(rid, net.submit_reply(OTHER, "queued", http=201))
        data = self.assertOk(result)
        verdict = {"verdict": "replayed", "at": utc(S.WALL + 120)}
        expected = {
            "receipt": rid,
            "state": "submitted",
            "resolution": verdict,
            "request_id": OTHER,
        }
        expected.update(replays=receipt["replays"], http_status=201, fresh_usd="0.035")
        self.assertEqual(data, expected)
        found = (
            receipt["state"],
            receipt["stage"],
            receipt["request_id"],
            receipt["provider_status"],
        )
        self.assertEqual(
            found, ("submitted", "replayed", OTHER, None), "a replay never sets the status"
        )
        self.assertEqual(
            (receipt["pending_body"], receipt["replays"][-1]["state"]), (None, "returned")
        )
        self.assertFalse(self.store.blocking(receipt))

    def test_a_2xx_that_cannot_be_checked_is_unknown(self):
        rid = self.blocked()
        for step in (net.json_reply(b"not json"), net.submit_reply(OTHER, "weird")):
            with self.subTest(body=step.body[:40]):
                result, receipt = self.replayed(rid, step)
                self.assertError(result, "accepted_unverified", 5)
                self.assertStill(receipt, "unknown")

    def test_refusals_are_refused_and_still_block(self):
        rid = self.blocked()
        cases = [(400, "submit_refused", 7), (422, "submit_refused", 7), (401, "key_rejected", 4)]
        cases += [
            (403, "insufficient_credits", 4),
            (404, "model_unavailable", 4),
            (423, "model_unavailable", 4),
        ]
        for status, code, exit_code in cases:
            with self.subTest(status=status):
                result, receipt = self.replayed(rid, net.error_reply(status))
                self.assertError(result, code, exit_code)
                self.assertEqual(result[1]["error"]["http_status"], status)
                self.assertStill(receipt, "refused")

    def test_redirects_429_5xx_and_failures_after_connect_are_unknown(self):
        rid = self.blocked()
        steps = [net.error_reply(status) for status in (302, 429, 500, 503, 409)]
        steps += [
            net.Phase("request", BrokenPipeError()),
            net.Phase("getresponse", ConnectionResetError()),
        ]
        for step in steps:
            with self.subTest(step=getattr(step, "status", getattr(step, "phase", None))):
                result, receipt = self.replayed(rid, step)
                self.assertError(result, "outcome_unknown", 5)
                self.assertStill(receipt, "unknown")

    def test_a_failed_connect_is_not_sent(self):
        rid = self.blocked()
        cases = [
            (ConnectionRefusedError(), "connect_failed"),
            (ssl.SSLError("certificate"), "tls_failed"),
        ]
        for failure, reason in cases:
            with self.subTest(reason=reason):
                result, receipt = self.replayed(rid, net.Phase("connect", failure))
                self.assertError(result, "not_sent", 10)
                self.assertEqual(
                    (result[1]["error"]["reason"], result[1]["error"]["receipt"]), (reason, rid)
                )
                self.assertStill(receipt, "not_sent")


class CheckAndVerdictTests(ResolveCase):
    def test_check_confirms_the_recorded_request(self):
        rid = self.unverified()
        result = self.resolve(rid, net.status_reply(RID, "in_progress"), answers=["check"])
        data = self.assertOk(result)
        self.assertEqual(
            (data["state"], data["http_status"], data["request_id"]), ("submitted", 200, RID)
        )
        receipt = self.receipt(rid)
        found = (receipt["stage"], receipt["provider_status"], receipt["pending_body"])
        self.assertEqual(found, ("confirmed", "in_progress", None))
        self.assertEqual(receipt["resolution"], {"verdict": "confirmed", "at": utc(S.WALL + 120)})
        self.assertEqual(
            [r["target"] for r in result[2].requests], ["/requests/" + RID + "/status"]
        )
        self.assertFalse(self.store.blocking(receipt))

    def test_check_with_any_other_reply_changes_nothing(self):
        rid = self.unverified()
        before = self.receipt(rid)
        cases = [
            (net.status_reply(OTHER, "queued"), "bad_response", 1),
            (net.error_reply(404), "request_not_found", 6),
        ]
        weird = net.json_reply({"request_id": RID, "status": "weird"})
        cases += [(net.error_reply(500), "higgsfield_unavailable", 8), (weird, "bad_response", 1)]
        for step, code, exit_code in cases:
            with self.subTest(code=code):
                result = self.resolve(rid, step, answers=["check"])
                self.unchanged(rid, before, result, code, exit_code, requests=1)

    def test_the_verdicts_lift_the_block_and_drop_the_body(self):
        for verdict, prompt in (("created", S.PROMPT), ("not_created", "A tram in the rain")):
            with self.subTest(verdict=verdict):
                rid = self.blocked(prompt=prompt)
                result = self.resolve(rid, answers=[verdict, rid])
                data = self.assertOk(result)
                receipt = self.receipt(rid)
                expected = {"verdict": verdict, "at": utc(S.WALL + 120)}
                self.assertEqual((receipt["resolution"], data["resolution"]), (expected, expected))
                found = (receipt["state"], receipt["pending_body"], receipt["request_id"])
                self.assertEqual(found, ("outcome_unknown", None, None), "the state is unchanged")
                self.assertEqual(
                    (result[2].requests, data["http_status"], data["fresh_usd"]), ([], None, None)
                )
                self.assertFalse(self.store.blocking(receipt))

    def test_a_verdict_needs_the_typed_receipt_id(self):
        rid = self.blocked()
        before = self.receipt(rid)
        for typed in ("0123456789abcdef", "yes", rid[:-1]):
            with self.subTest(typed=typed):
                self.unchanged(
                    rid, before, self.resolve(rid, answers=["created", typed]), "input_invalid", 2
                )

    def test_a_verdict_lets_the_next_estimate_run(self):
        rid = self.blocked()
        shape = {"prompt": "A tram in the rain"}
        self.assertError(
            self.run_estimate(wall=S.WALL + 100, shape=shape), "generation_blocked", 11
        )
        self.assertOk(self.resolve(rid, answers=["not_created", rid]))
        self.assertOk(self.run_estimate(net.estimate_reply(), wall=S.WALL + 130, shape=shape))


class EdgeTests(ResolveCase):
    def test_a_replay_counts_toward_the_cap(self):
        rid = self.blocked()
        before = self.receipt(rid)
        state = self.store.open_state(str(self.root), True)
        try:
            self.store.lock_state(state, utc(S.WALL))
            self.store.save_caps(state, 1, 2, utc(S.WALL))
        finally:
            state.close()
        result = self.replay(rid, net.estimate_reply("0.035"))
        self.unchanged(rid, before, result, "daily_cap_reached", 7)
        error = result[1]["error"]
        found = (error["kind"], error["used"], error["cap"], error["frees_at"])
        self.assertEqual(found, ("image", 1, 1, utc(CREATED + 86400)))

    def test_a_replay_of_an_accepted_unverified_receipt_without_a_request_id(self):
        rid = self.unverified(None)
        steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
        data = self.assertOk(self.replay(rid, *steps))
        self.assertEqual((data["state"], data["request_id"]), ("submitted", OTHER))
        self.assertEqual(self.receipt(rid)["stage"], "replayed")

    def test_a_reply_holding_the_key_keeps_the_replay_outcome(self):
        rid = self.blocked()
        reply = net.submit_reply(OTHER, echo=S.FAKE_SECRET)
        result = self.replay(rid, net.estimate_reply("0.035"), reply)
        self.assertError(result, "credential_reflected", 4)
        self.assertEqual(
            (result[1]["error"]["receipt"], result[1]["error"]["receipt_state"]), (rid, "submitted")
        )
        self.assertEqual(self.receipt(rid)["replays"][-1]["state"], "returned")
        self.assertTrue((self.root / "reflected.json").exists())

    def test_a_replay_whose_outcome_cannot_be_saved_stays_in_flight(self):
        rid, calls = self.blocked(), []
        original = self.terminal.STORE.save_receipt

        def save(state, receipt, old=None):
            calls.append(receipt["receipt"])
            if len(calls) == 2:
                raise OSError("disk full")
            return original(state, receipt, old)

        steps = (net.estimate_reply("0.035"), net.submit_reply(OTHER))
        with mock.patch.object(self.terminal.STORE, "save_receipt", save):
            result = self.replay(rid, *steps)
        self.assertError(result, "receipt_not_finalized", 5)
        self.assertEqual(self.receipt(rid)["replays"][-1]["state"], "dispatching")
        self.assertTrue(self.store.blocking(self.receipt(rid)))

    def test_a_replay_left_in_flight_is_settled_unknown_by_the_next_lock(self):
        rid = self.blocked()
        flying = [{"at": utc(S.WALL + 100), "fresh_usd": "0.035", "state": "dispatching"}]
        self.edit(rid, replays=flying)
        self.assertOk(self.resolve(rid, answers=["not_created", rid]))
        receipt = self.receipt(rid)
        self.assertEqual(receipt["replays"], [dict(flying[0], state="unknown")])
        self.assertEqual(receipt["resolution"]["verdict"], "not_created")

    def test_resolve_runs_only_in_the_users_terminal(self):
        rid = self.blocked()
        result = self.resolve(rid, answers=["not_created", rid], terminal=lambda: False)
        self.assertError(result, "terminal_required", 2)
        self.assertTrue(self.store.blocking(self.receipt(rid)))
