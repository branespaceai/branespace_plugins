"""hf_store.py receipts and records (design 6.3-6.8, 8.6): RECEIPT_KEYS, every check_transition
rule allowed and refused, settle, blocking, state.key, review pruning, record IDs, the receipts
listing, and the durable-write and lock primitives (F_FULLFSYNC, O_EXCL, a non-blocking flock and
the Windows msvcrt.locking path) with doubles.

Transition cases are hand-built copies of a receipt that a real run wrote. Since 2026-10-16 the
caps count a rolling 24 hours, so receipts and replay entries carry no "day" (owner decision).
"""

import contextlib
import os
import signal
import time
from unittest import mock

from higgsfield_harness import fakes_net as net, fakes_store as stores, support as S

RID, OTHER = S.REQUEST_ID, S.OTHER_REQUEST
REAL = '{"aspect_ratio":"1:1","output_format":"jpg","prompt":"' + S.PROMPT + '","resolution":"1k"}'
RECEIPT_KEYS = ["schema", "receipt", "created", "updated", "kind", "profile", "route", "key_fp"]
RECEIPT_KEYS += ["review", "review_turn", "generate_turn", "repeat_of", "body_sha", "fingerprint"]
RECEIPT_KEYS += ["placeholder", "priced_sha", "estimate_usd", "max_usd", "fresh_usd"]
RECEIPT_KEYS += ["fresh_credits", "idempotency_key", "pending_body", "state", "stage", "reason"]
RECEIPT_KEYS += ["http_status", "correlation_id", "request_id", "provider_status"]
RECEIPT_KEYS += ["provider_checked", "outputs", "cancellation", "results", "replays", "resolution"]
ROW_KEYS = ["receipt", "profile", "kind", "created", "state", "reason", "provider_status"]
ROW_KEYS += ["request_id", "estimate_usd", "fresh_usd", "max_usd", "cancellation", "saved"]
ROW_KEYS = sorted(ROW_KEYS + ["resolution", "blocking"])
NO_CANCEL = {"state": "none", "at": None, "http_status": None}
EMPTY = {"pending_body": REAL, "fresh_usd": "0.035", "fresh_credits": "0.560"}
EMPTY.update(reason="stopped", request_id=RID, provider_status="queued", outputs=1)
EMPTY.update(provider_checked="2026-10-15T12:01:00Z", http_status=200, correlation_id="c-1")
EMPTY["resolution"] = {"verdict": "created", "at": "2026-10-15T12:02:00Z"}
FROZEN_VALUES = {"receipt": "f" * 16, "created": "2026-10-15T11:00:00Z", "kind": "video"}
FROZEN_VALUES.update(profile="kling", route="kling-video/v3.0-turbo/text-to-video")
FROZEN_VALUES.update(key_fp="e" * 16, review="d" * 16, review_turn=S.TURNS[2])
FROZEN_VALUES.update(generate_turn=S.TURNS[2], repeat_of="c" * 16, body_sha="b" * 64)
FROZEN_VALUES.update(fingerprint="a" * 64, placeholder="neutral-v2", priced_sha="9" * 64)
FROZEN_VALUES.update(estimate_usd="0.036", max_usd="0.05")
FROZEN_VALUES["idempotency_key"] = "6fa459ea-ee8a-4ca4-894e-db77e160355e"
AT = "2026-10-15T12:03:00Z"
ENTRY = {"file": "image-1.png", "bytes": 10, "sha256": "0" * 64, "type": "image/png"}
ENTRY.update(width=64, height=48)


def utc(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(epoch))


def pricing(base):
    new = dict(base, state="pricing", stage="price_check", cancellation=dict(NO_CANCEL))
    new.update({key: None for key in EMPTY}, results=[], replays=[])
    return new


def dispatching(base):
    new = pricing(base)
    new.update(state="dispatching", stage="dispatch", pending_body=REAL)
    return dict(new, fresh_usd="0.035", fresh_credits="0.560")


def outcome(base, state, **changes):
    new = dict(dispatching(base), state=state, stage="final", http_status=503)
    return dict(new, **changes)


def submitted(base, **changes):
    new = dict(dispatching(base), state="submitted", stage="final", request_id=RID)
    new.update(provider_status="queued", provider_checked=AT, pending_body=None, http_status=200)
    return dict(new, **changes)


def replay(state="dispatching", at=AT, usd="0.035"):
    return {"at": at, "fresh_usd": usd, "state": state}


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


class ReceiptCase(S.ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.base = self.real_receipt()

    def real_receipt(self):
        data, tail = self.estimated()
        result = self.run_generate(tail, net.estimate_reply("0.035"), net.submit_reply(RID))
        return self.receipt(self.assertOk(result)["receipt"])

    def allowed(self, old, new):
        self.store.check_transition(old, new)

    def refused(self, old, new, why=""):
        with self.assertRaises(ValueError, msg=why):
            self.store.check_transition(old, new)

    def state(self, create=True):
        state = self.store.open_state(str(self.root), create)
        self.addCleanup(state.close)
        return state


class KeyTests(ReceiptCase):
    def test_receipt_keys_exactly(self):
        self.assertEqual(sorted(self.store.RECEIPT_KEYS), sorted(RECEIPT_KEYS))
        self.assertEqual(len(self.store.RECEIPT_KEYS), 35)
        self.assertEqual(sorted(self.base), sorted(RECEIPT_KEYS))
        self.assertEqual(self.base["schema"], "branespace.skill.higgsfield.receipt.v1")

    def test_a_receipt_with_a_missing_or_extra_key_is_refused(self):
        new = pricing(self.base)
        self.allowed(None, new)
        for key in ("day", "prompt", "body"):
            self.refused(None, dict(new, **{key: "x"}), key)
        for key in ("pending_body", "replays", "cancellation"):
            self.refused(None, {k: v for k, v in new.items() if k != key}, key)
        self.refused(None, dict(new, schema="branespace.skill.higgsfield.receipt.v2"))


class NewReceiptTests(ReceiptCase):
    def test_a_new_receipt_is_pricing_with_empty_outcome_fields(self):
        self.allowed(None, pricing(self.base))
        for key, value in EMPTY.items():
            self.refused(None, dict(pricing(self.base), **{key: value}), key)

    def test_a_new_receipt_has_no_cancellation_result_or_replay(self):
        new = pricing(self.base)
        self.refused(None, dict(new, state="dispatching", stage="dispatch"))
        self.refused(None, dict(new, stage="dispatch"))
        self.refused(
            None, dict(new, cancellation={"state": "dispatching", "at": AT, "http_status": None})
        )
        self.refused(None, dict(new, results=[ENTRY]))
        self.refused(None, dict(new, replays=[replay()]))

    def test_the_idempotency_key_is_a_lowercase_uuid4(self):
        new = pricing(self.base)
        for key in ("1b4e28ba-2fa1-11d2-883f-0016d3cca427", "1B4E28BA-2FA1-41D2-883F-0016D3CCA427"):
            self.refused(None, dict(new, idempotency_key=key), key)
        self.refused(None, dict(new, idempotency_key="1b4e28ba-2fa1-41d2-c83f-0016d3cca427"))
        self.allowed(None, dict(new, idempotency_key="1b4e28ba-2fa1-41d2-883f-0016d3cca427"))


class FrozenTests(ReceiptCase):
    def test_frozen_keys_never_change(self):
        frozen = set(self.store.FROZEN)
        self.assertEqual(frozen, set(FROZEN_VALUES) | {"schema"})
        old, new = pricing(self.base), dispatching(self.base)
        self.allowed(old, new)
        for key, value in FROZEN_VALUES.items():
            self.refused(old, dict(new, **{key: value}), key)

    def test_the_agreed_amount_is_frozen_in_every_state(self):
        sub = submitted(self.base)
        self.refused(sub, dict(sub, max_usd="0.05", provider_status="in_progress"))
        unknown = outcome(self.base, "outcome_unknown")
        self.refused(unknown, dict(unknown, max_usd="5.00", replays=[replay()]))


class PricingTests(ReceiptCase):
    def test_pricing_moves_to_dispatching_with_body_and_fresh_price(self):
        old = pricing(self.base)
        self.allowed(old, dispatching(self.base))
        new = dispatching(self.base)
        for key in ("pending_body", "fresh_usd", "fresh_credits"):
            self.refused(old, dict(new, **{key: None}), key)
        self.refused(old, dict(new, reason="stopped"))
        self.refused(old, dict(new, stage="final"))
        self.refused(old, dict(new, request_id=RID))

    def test_pricing_moves_to_not_sent_with_a_pricing_reason(self):
        old = pricing(self.base)
        for reason in ("estimate_refused", "price_check_failed", "stopped", "deadline"):
            self.allowed(old, dict(old, state="not_sent", stage="final", reason=reason))
        above = dict(old, state="not_sent", stage="final", reason="price_above_max")
        self.allowed(old, dict(above, fresh_usd="0.09", fresh_credits="1.44", http_status=200))
        self.refused(old, above, "price_above_max records the fresh price")
        self.allowed(old, dict(old, state="not_sent", stage="settled", reason="stopped"))
        for reason in ("connect_failed", "tls_failed", "review_not_consumed", None):
            self.refused(old, dict(old, state="not_sent", stage="final", reason=reason), reason)
        self.refused(
            old, dict(old, state="not_sent", stage="final", reason="stopped", pending_body=REAL)
        )
        self.refused(old, dict(old, state="not_sent", stage="dispatch", reason="stopped"))

    def test_pricing_never_goes_anywhere_else(self):
        old = pricing(self.base)
        for state in ("submitted", "refused", "outcome_unknown", "accepted_unverified", "pricing"):
            self.refused(old, dict(dispatching(self.base), state=state, stage="final"), state)
        self.refused(old, submitted(self.base))
        self.refused(old, dict(old, http_status=200))


class DispatchingTests(ReceiptCase):
    def test_dispatching_to_submitted(self):
        old = dispatching(self.base)
        self.allowed(old, submitted(self.base))
        self.refused(old, submitted(self.base, pending_body=REAL), "the body is dropped")
        self.refused(old, submitted(self.base, request_id=None))
        self.refused(old, submitted(self.base, provider_status=None))
        self.refused(old, submitted(self.base, stage="dispatch"))

    def test_dispatching_to_refused(self):
        old = dispatching(self.base)
        new = outcome(self.base, "refused", http_status=400, pending_body=None)
        self.allowed(old, new)
        self.refused(old, dict(new, pending_body=REAL))
        self.refused(old, dict(new, request_id=RID))

    def test_dispatching_to_not_sent_with_a_dispatch_reason(self):
        old = dispatching(self.base)
        for reason in (
            "review_not_consumed",
            "stopped",
            "deadline",
            "connect_failed",
            "tls_failed",
        ):
            new = outcome(self.base, "not_sent", http_status=None, pending_body=None, reason=reason)
            self.allowed(old, new)
        for reason in ("price_above_max", "price_check_failed", "estimate_refused", None):
            new = outcome(self.base, "not_sent", http_status=None, pending_body=None, reason=reason)
            self.refused(old, new, reason)
        kept = outcome(self.base, "not_sent", http_status=None, reason="connect_failed")
        self.refused(old, kept, "the body is dropped")

    def test_dispatching_to_an_uncertain_outcome_keeps_the_body(self):
        old = dispatching(self.base)
        self.allowed(old, outcome(self.base, "outcome_unknown"))
        self.allowed(old, outcome(self.base, "outcome_unknown", stage="settled", http_status=None))
        self.refused(old, outcome(self.base, "outcome_unknown", pending_body=None))
        self.refused(old, outcome(self.base, "outcome_unknown", request_id=RID))
        for request_id in (None, RID):
            self.allowed(old, outcome(self.base, "accepted_unverified", request_id=request_id))
        self.refused(old, outcome(self.base, "accepted_unverified", pending_body=None))

    def test_dispatching_never_stays_or_goes_back(self):
        old = dispatching(self.base)
        self.refused(old, dict(old, http_status=200), "dispatching to dispatching")
        self.refused(old, dict(old, stage="final"))
        self.refused(old, dict(old, replays=[replay()]), "no replay of a dispatching receipt")
        verdict = {"verdict": "created", "at": AT}
        self.refused(old, dict(old, pending_body=None, resolution=verdict), "no verdict either")
        self.refused(old, dict(old, pending_body=REAL.replace("fox", "cat")))
        self.refused(old, pricing(self.base))


class UncertainTests(ReceiptCase):
    def test_a_replay_is_appended_and_finished_once(self):
        old = outcome(self.base, "outcome_unknown")
        flying = dict(old, replays=[replay()])
        self.allowed(old, flying)
        self.refused(old, dict(old, replays=[replay("returned")]), "appended as dispatching")
        self.refused(flying, dict(old, replays=[replay(), replay()]), "one flying at a time")
        for state in ("returned", "refused", "unknown", "not_sent"):
            self.allowed(flying, dict(old, replays=[replay(state)]))
        self.refused(flying, dict(old, replays=[replay("dispatching", at="2026-10-15T12:04:00Z")]))
        self.refused(flying, dict(old, replays=[replay("unknown", usd="0.04")]), "fresh_usd kept")
        done = dict(old, replays=[replay("unknown")])
        self.refused(done, dict(old, replays=[replay("refused")]), "finished once")
        second = dict(old, replays=[replay("unknown"), replay()])
        self.allowed(done, second)

    def test_at_most_three_replays(self):
        old = outcome(self.base, "outcome_unknown", replays=[replay("unknown")] * 3)
        self.refused(old, dict(old, replays=[replay("unknown")] * 3 + [replay()]))

    def test_the_replayed_verdict(self):
        old = outcome(self.base, "outcome_unknown", replays=[replay()])
        new = dict(old, state="submitted", stage="replayed", request_id=RID, provider_status=None)
        new.update(pending_body=None, replays=[replay("returned")])
        new["resolution"] = {"verdict": "replayed", "at": AT}
        self.allowed(old, new)
        self.refused(old, dict(new, provider_status="queued"), "a replay never sets the status")
        self.refused(old, dict(new, pending_body=REAL))
        self.refused(old, dict(new, replays=[replay("unknown")]))
        self.refused(old, dict(new, request_id=None))
        self.refused(old, dict(new, stage="final"))

    def test_the_confirmed_verdict(self):
        old = outcome(self.base, "accepted_unverified", request_id=RID, http_status=200)
        new = dict(old, state="submitted", stage="confirmed", provider_status="in_progress")
        new.update(provider_checked=AT, pending_body=None)
        new["resolution"] = {"verdict": "confirmed", "at": AT}
        self.allowed(old, new)
        unknown = outcome(self.base, "outcome_unknown", http_status=200)
        self.refused(unknown, dict(new, request_id=None), "only accepted_unverified")
        bare = outcome(self.base, "accepted_unverified", request_id=None, http_status=200)
        self.refused(bare, dict(new, request_id=None), "only with a request ID")
        flying = dict(old, replays=[replay()])
        self.refused(flying, dict(new, replays=[replay()]), "not while a replay flies")
        self.refused(old, dict(new, pending_body=REAL))

    def test_the_created_and_not_created_verdicts(self):
        for state in ("outcome_unknown", "accepted_unverified"):
            old = outcome(self.base, state)
            for verdict in ("created", "not_created"):
                new = dict(old, pending_body=None, resolution={"verdict": verdict, "at": AT})
                self.allowed(old, new)
                self.refused(old, dict(new, pending_body=REAL), "the body is dropped")
                self.refused(old, dict(new, state="submitted"))
                self.refused(old, dict(new, request_id=OTHER))

    def test_nothing_changes_once_resolved(self):
        old = outcome(self.base, "outcome_unknown", pending_body=None)
        old["resolution"] = {"verdict": "not_created", "at": AT}
        self.refused(old, dict(old, replays=[replay()]))
        self.refused(old, dict(old, resolution={"verdict": "created", "at": AT}))

    def test_an_uncertain_receipt_is_never_simply_submitted(self):
        old = outcome(self.base, "outcome_unknown")
        self.refused(old, dict(submitted(self.base), http_status=503))
        self.refused(old, dict(old, http_status=200))


class SubmittedTests(ReceiptCase):
    def test_the_provider_status_moves_forward_only(self):
        queued = submitted(self.base)
        running = dict(queued, provider_status="in_progress")
        done = dict(running, provider_status="completed", outputs=2)
        self.allowed(queued, running)
        self.allowed(running, done)
        self.allowed(done, dict(done))
        self.allowed(queued, dict(queued, provider_status="canceled"))
        self.refused(running, queued, "in_progress never goes back")
        self.refused(done, dict(done, provider_status="failed"))
        self.refused(queued, dict(queued, provider_status="unknown"))
        self.refused(running, dict(running, outputs=1), "outputs only with completed")

    def test_the_cancellation_moves_forward_only(self):
        old = submitted(self.base)
        flying = dict(old, cancellation={"state": "dispatching", "at": AT, "http_status": None})
        self.allowed(old, flying)
        for state in ("accepted", "too_late", "refused", "unknown", "not_sent"):
            self.allowed(
                flying, dict(flying, cancellation={"state": state, "at": AT, "http_status": 202})
            )
        again = dict(old, cancellation={"state": "not_sent", "at": AT, "http_status": None})
        self.allowed(again, dict(flying))
        accepted = dict(old, cancellation={"state": "accepted", "at": AT, "http_status": 202})
        self.refused(accepted, flying, "never sent twice")
        self.refused(old, accepted, "never without dispatching first")
        unknown = dict(old, cancellation={"state": "unknown", "at": AT, "http_status": None})
        self.refused(unknown, flying)

    def test_results_only_grow(self):
        old = submitted(self.base, provider_status="completed", outputs=2)
        one = dict(old, results=[ENTRY])
        self.allowed(old, one)
        two = dict(old, results=[ENTRY, dict(ENTRY, file="image-2.png")])
        self.allowed(one, two)
        self.refused(two, one, "never shrinks")
        self.refused(one, dict(old, results=[ENTRY, dict(ENTRY, file="image-1.jpg")]), "unique")

    def test_a_submitted_receipt_never_becomes_uncertain_or_changes_its_facts(self):
        old = submitted(self.base)
        self.refused(old, dict(old, state="outcome_unknown"))
        self.refused(old, dict(old, state="outcome_unknown", pending_body=REAL))
        self.refused(old, dict(old, state="refused"))
        self.refused(old, dict(old, request_id=OTHER))
        self.refused(old, dict(old, http_status=201))
        self.refused(old, dict(old, pending_body=REAL))


class FinalTests(ReceiptCase):
    def test_refused_and_not_sent_never_change(self):
        refused = outcome(self.base, "refused", pending_body=None, http_status=400)
        not_sent = outcome(self.base, "not_sent", pending_body=None, reason="stopped")
        for old in (refused, not_sent):
            self.refused(old, dict(old, updated="2026-10-15T13:00:00Z"), old["state"])
            self.refused(
                old, dict(old, cancellation={"state": "dispatching", "at": AT, "http_status": None})
            )
            self.refused(old, dict(old, resolution={"verdict": "created", "at": AT}))


class SettleTests(ReceiptCase):
    def put(self, record, rid):
        return self.write_record("receipts", dict(record, receipt=rid), "receipt")

    def test_settle_finishes_every_record_left_in_flight(self):
        base = dict(self.base, fingerprint="1" * 64)
        self.put(pricing(base), "1" * 16)
        self.put(dispatching(base), "2" * 16)
        self.put(outcome(base, "outcome_unknown", replays=[replay()]), "3" * 16)
        cancel = {"state": "dispatching", "at": AT, "http_status": None}
        self.put(submitted(base, cancellation=cancel), "4" * 16)
        state = self.state()
        self.store.lock_state(state, "2026-10-15T13:00:00Z")
        rows = {row["receipt"]: row for row in self.store.receipts(state)}
        priced = rows["1" * 16]
        found = (priced["state"], priced["stage"], priced["reason"], priced["pending_body"])
        self.assertEqual(found, ("not_sent", "settled", "stopped", None))
        dispatched = rows["2" * 16]
        found = (dispatched["state"], dispatched["stage"], dispatched["pending_body"])
        self.assertEqual(found, ("outcome_unknown", "settled", REAL))
        self.assertEqual(rows["3" * 16]["replays"], [replay("unknown")])
        self.assertEqual(rows["3" * 16]["state"], "outcome_unknown")
        self.assertEqual(
            rows["4" * 16]["cancellation"], {"state": "unknown", "at": AT, "http_status": None}
        )
        for rid in ("1", "2", "3", "4"):
            self.assertEqual(rows[rid * 16]["updated"], "2026-10-15T13:00:00Z")
        self.assertEqual(rows[self.base["receipt"]], self.base, "a settled receipt is untouched")

    def test_every_locking_command_settles_first(self):
        self.put(pricing(dict(self.base, fingerprint="1" * 64)), "1" * 16)
        result = self.run_script(
            "rest", ["status", "--receipt=" + self.base["receipt"]], net.status_reply(RID)
        )
        self.assertOk(result)
        self.assertEqual(self.receipt("1" * 16)["state"], "not_sent")

    def test_listing_never_settles(self):
        self.put(dispatching(dict(self.base, fingerprint="1" * 64)), "2" * 16)
        data = self.assertOk(self.run_script("rest", ["receipts"]))
        self.assertEqual(self.receipt("2" * 16)["state"], "dispatching", "read without the lock")
        self.assertEqual(data["unresolved"], 1)


class BlockingTests(ReceiptCase):
    def test_uncertain_receipts_without_a_verdict_block(self):
        blocking = self.store.blocking
        for state in ("outcome_unknown", "accepted_unverified"):
            row = outcome(self.base, state)
            self.assertTrue(blocking(row), state)
            self.assertFalse(blocking(dict(row, resolution={"verdict": "created", "at": AT})))
        self.assertTrue(blocking(dispatching(self.base)))

    def test_pricing_and_final_receipts_never_block(self):
        blocking = self.store.blocking
        self.assertFalse(blocking(pricing(self.base)), "a pricing receipt never blocks")
        self.assertFalse(
            blocking(outcome(self.base, "not_sent", reason="stopped", pending_body=None))
        )
        self.assertFalse(blocking(outcome(self.base, "refused", pending_body=None)))
        self.assertFalse(blocking(submitted(self.base)))

    def test_a_replay_in_flight_blocks(self):
        row = outcome(self.base, "outcome_unknown", replays=[replay()])
        resolved = dict(submitted(self.base), replays=[replay()])
        self.assertTrue(self.store.blocking(row))
        self.assertTrue(self.store.blocking(resolved), "a dispatching replay blocks on its own")


class StateKeyTests(ReceiptCase):
    def clear(self):
        """No record and no state.key: the state of a first estimate."""
        for name in ("receipts", "reviews"):
            for item in (self.root / name).glob("*.json"):
                item.unlink()
        (self.root / "state.key").unlink()

    def estimate(self):
        shape = {"prompt": "A tram in the rain"}
        return self.run_estimate(net.estimate_reply(), wall=S.WALL + 120, shape=shape)

    def test_state_key_is_made_once_under_the_lock_before_the_first_record(self):
        self.clear()
        seen, original = [], self.review.STORE.state_key

        def spy(state, create=True):
            seen.append((state.lock is not None, os.listdir(str(self.root / "reviews"))))
            return original(state, create)

        with mock.patch.object(self.review.STORE, "state_key", spy):
            self.assertOk(self.estimate())
        self.assertEqual(seen, [(True, [])], "under the lock, before the first record")
        text = (self.root / "state.key").read_text(encoding="ascii")
        self.assertRegex(text, "^[0-9a-f]{64}\n$")
        self.assertEqual(os.stat(str(self.root / "state.key")).st_mode & 0o777, 0o600)
        self.assertOk(self.run_estimate(net.estimate_reply(), wall=S.WALL + 180))
        self.assertEqual(
            (self.root / "state.key").read_text(encoding="ascii"), text, "never remade"
        )

    def test_a_lost_key_is_never_remade_while_records_exist(self):
        (self.root / "state.key").unlink()
        result = self.estimate()
        self.assertError(result, "state_unsafe", 3)
        self.assertEqual(result[2].requests, [])
        self.assertFalse((self.root / "state.key").exists())
        state = self.state()
        with self.assertRaises(self.store.Refused) as raised:
            self.store.state_key(state)
        self.assertEqual(raised.exception.code, "state_unsafe")

    def test_a_damaged_key_is_state_unsafe(self):
        path = self.root / "state.key"
        for text in ("0" * 63 + "\n", "0" * 64, "0" * 64 + "\n\n", "G" * 64 + "\n"):
            path.write_text(text, encoding="ascii")
            os.chmod(str(path), 0o600)
            result = self.estimate()
            self.assertError(result, "state_unsafe", 3)
            self.assertEqual(result[2].requests, [])

    def test_no_key_and_no_record_is_made_only_on_request(self):
        self.clear()
        state = self.state()
        self.assertIsNone(self.store.state_key(state, False))
        self.assertFalse((self.root / "state.key").exists())
        self.assertEqual(len(self.store.state_key(state)), 32)


class ReviewTests(ReceiptCase):
    def record(self, index, created=S.WALL, body_sha=None):
        record = {
            "schema": "branespace.skill.higgsfield.review.v1",
            "review": format(index, "016x"),
        }
        record.update(created=utc(created), expires=utc(created + 900), turn=S.TURNS[0])
        record.update(profile="ideogram", route="ideogram/v4.0", kind="image", key_fp="0" * 16)
        record.update(body_sha=body_sha or format(index, "064x"), placeholder="neutral-v1")
        record.update(priced_sha="1" * 64, estimate_usd="0.03", estimate_credits="0.48")
        record.update(max_usd="0.03", expect="g-" + "2" * 32, confirm_sha256="3" * 64)
        return dict(record, repeat_of=None)

    def test_a_21st_open_review_is_refused(self):
        state = self.state()
        for index in range(1, 21):
            self.store.put_review(state, self.record(index), S.WALL)
        with self.assertRaises(self.store.Refused) as raised:
            self.store.put_review(state, self.record(21), S.WALL)
        self.assertEqual(raised.exception.code, "reviews_full")
        self.assertEqual(len(self.store.reviews(state)), 20, "no review is evicted")

    def test_expired_and_same_request_reviews_are_pruned_first(self):
        state = self.state()
        for index in range(1, 20):
            self.store.put_review(state, self.record(index), S.WALL)
        self.store.put_review(state, self.record(50, created=S.WALL - 900), S.WALL - 900)
        self.store.put_review(state, self.record(51), S.WALL)
        names = [row["review"] for row in self.store.reviews(state)]
        self.assertNotIn(format(50, "016x"), names, "an expired review goes first")
        self.assertEqual(len(names), 20)
        self.store.put_review(state, self.record(52, body_sha=format(3, "064x")), S.WALL)
        names = [row["review"] for row in self.store.reviews(state)]
        self.assertNotIn(format(3, "016x"), names, "the same request keeps only its newest review")
        self.assertIn(format(52, "016x"), names)

    def test_taking_a_review_removes_it_once(self):
        state = self.state()
        self.store.put_review(state, self.record(7), S.WALL)
        self.store.take_review(state, format(7, "016x"))
        self.store.take_review(state, format(7, "016x"))
        self.assertEqual([r["review"] for r in self.store.reviews(state)], [])


class IdTests(ReceiptCase):
    def test_ids_are_eight_random_bytes_in_hex_and_an_existing_name_is_refused(self):
        state = self.state()
        with mock.patch.object(self.store.os, "urandom", lambda size: bytes(range(size))):
            self.assertEqual(self.store.new_id(state.receipts), "0001020304050607")
            path = self.root / "receipts" / "0001020304050607.json"
            path.write_text("{}", encoding="ascii")
            with self.assertRaises(self.store.Refused) as raised:
                self.store.new_id(state.receipts)
            self.assertEqual(raised.exception.code, "receipt_not_writable")
            path.unlink()
            (self.root / "receipts" / ".0001020304050607.tmp").write_text("", encoding="ascii")
            with self.assertRaises(self.store.Refused):
                self.store.new_id(state.receipts)
        self.assertRegex(self.base["receipt"], "^[0-9a-f]{16}$")

    def test_a_new_receipt_never_replaces_an_existing_one(self):
        state = self.state()
        record = pricing(self.base)
        with self.assertRaises(self.store.Refused) as raised:
            self.store.save_receipt(state, record, None)
        self.assertEqual(raised.exception.code, "receipt_not_writable")
        self.assertEqual(self.receipt(self.base["receipt"]), self.base)


class ListingTests(ReceiptCase):
    def fill(self, count):
        for index in range(count):
            row = outcome(self.base, "not_sent", pending_body=None, reason="price_check_failed")
            row.update(receipt=format(index + 1, "016x"), created=utc(S.WALL - 3600 + index))
            self.write_record("receipts", row, "receipt")

    def test_rows_newest_first_with_their_keys(self):
        self.fill(2)
        data = self.assertOk(self.run_script("rest", ["receipts"]))
        self.assertEqual([sorted(row) for row in data["rows"]], [ROW_KEYS] * 3)
        created = [row["created"] for row in data["rows"]]
        self.assertEqual(created, sorted(created, reverse=True))
        last = data["rows"][-1]
        self.assertEqual(
            (last["state"], last["reason"], last["blocking"]),
            ("not_sent", "price_check_failed", False),
        )
        first = data["rows"][0]
        found = (first["receipt"], first["cancellation"], first["saved"], first["resolution"])
        self.assertEqual(found, (self.base["receipt"], "none", 0, None))

    def test_at_most_50_rows_then_truncated(self):
        self.fill(49)
        result = self.run_script("rest", ["receipts"])
        self.assertEqual((len(result[1]["data"]["rows"]), result[1]["truncated"]), (50, False))
        self.fill(50)
        result = self.run_script("rest", ["receipts"])
        self.assertEqual((len(result[1]["data"]["rows"]), result[1]["truncated"]), (50, True))
        self.assertEqual(
            result[1]["data"]["rows"][0]["receipt"], self.base["receipt"], "newest first"
        )


class FakeFcntl:
    LOCK_EX, LOCK_NB, F_FULLFSYNC = 2, 4, 51

    def __init__(self):
        self.calls = []

    def fcntl(self, descriptor, command):
        self.calls.append(("fcntl", command))

    def flock(self, descriptor, operation):
        self.calls.append(("flock", operation))
        if not operation & self.LOCK_NB:
            raise AssertionError("a blocking flock would wait for the lock")
        raise BlockingIOError(35, "held")


class PrimitiveTests(ReceiptCase):
    def folder(self):
        descriptor = os.open(str(self.root), os.O_RDONLY | os.O_DIRECTORY)
        self.addCleanup(os.close, descriptor)
        return descriptor

    def test_flush_uses_f_fullfsync_where_it_exists(self):
        fake, synced = FakeFcntl(), []
        fsync = mock.patch.object(self.store.os, "fsync", synced.append)
        with mock.patch.object(self.store, "fcntl", fake), fsync:
            self.store.flush(7)
        self.assertEqual((fake.calls, synced), ([("fcntl", 51)], []))
        bare = type("Bare", (), {"fcntl": lambda self, d, c: None})()
        fsync = mock.patch.object(self.store.os, "fsync", synced.append)
        with mock.patch.object(self.store, "fcntl", bare), fsync:
            self.store.flush(7)
        self.assertEqual(synced, [7], "fsync where F_FULLFSYNC does not exist")

    def test_create_never_replaces_an_existing_file(self):
        folder = self.folder()
        (self.root / "existing").write_bytes(b"original-content")
        with self.assertRaises(FileExistsError):
            self.store.create(folder, "existing", b"new")
        self.assertEqual((self.root / "existing").read_bytes(), b"original-content")
        self.store.create(folder, "fresh", b"data")
        self.assertEqual(os.stat(str(self.root / "fresh")).st_mode & 0o777, 0o600)

    def test_the_lock_never_waits(self):
        fake, folder = FakeFcntl(), self.folder()
        patched, refusal = (
            mock.patch.object(self.store, "fcntl", fake),
            self.assertRaises(Exception),
        )
        with patched, refusal as raised:
            self.store.lock(folder, "state.lock", "state_unsafe")
        self.assertIsInstance(raised.exception, self.store.Refused, "never a blocking wait")
        self.assertEqual(raised.exception.code, "busy")
        self.assertEqual(fake.calls, [("flock", 6)])

    def test_a_lock_held_elsewhere_is_busy(self):
        held = self.store.lock(self.folder(), "state.lock", "state_unsafe")
        self.addCleanup(self.store.unlock, held)
        with self.assertRaises(self.store.Refused) as raised, no_wait():
            self.store.lock(self.folder(), "state.lock", "state_unsafe")
        self.assertEqual(raised.exception.code, "busy")

    def test_the_windows_lock_locks_one_byte_from_the_start(self):
        fake = stores.FakeLocking()
        windows = mock.patch.object(self.store, "NT", True)
        with windows, mock.patch.object(self.store, "msvcrt", fake):
            descriptor = self.store.lock(str(self.root), "state.lock", "state_unsafe")
            os.write(descriptor, b"x")
            self.store.unlock(descriptor)
        self.assertEqual(fake.calls, [(fake.LK_NBLCK, 1, 0), (fake.LK_UNLCK, 1, 0)])
        busy = stores.FakeLocking(busy=True)
        windows, locking = (
            mock.patch.object(self.store, "NT", True),
            mock.patch.object(self.store, "msvcrt", busy),
        )
        with windows, locking, self.assertRaises(self.store.Refused) as raised:
            self.store.lock(str(self.root), "state.lock", "state_unsafe")
        self.assertEqual(raised.exception.code, "busy")
        self.assertEqual(busy.calls, [(busy.LK_NBLCK, 1, 0)])
