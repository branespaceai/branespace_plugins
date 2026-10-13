"""The Puller and the receive loop over a fake Google API: acknowledgement order, drops,
duplicates, idle rounds, offer failures, bounded repeats and removal."""

from __future__ import annotations

import base64
import functools
import json
import threading
import time
import unittest
from types import SimpleNamespace
from unittest import mock

from googlechat_channel import google_api, provider, pubsub, service_account
from googlechat_channel.google_api import GoogleApiError, GoogleIdle, GoogleUnavailable
from googlechat_channel.pubsub import Puller, PullingUnavailable, Received
from googlechat_channel.routing import InvalidEvidence
from tests.doubles import (
    EMAIL,
    PROJECT,
    SPACE,
    SUBSCRIPTION,
    TOPIC,
    USER,
    Context,
    Google,
    event,
    later,
    pubsub_message,
    received,
    route,
    stamp,
    subscription,
)


def wait_until(predicate, seconds=3.0):
    deadline = time.monotonic() + seconds
    while not predicate():
        if time.monotonic() > deadline:
            raise AssertionError("condition not reached")
        time.sleep(0.005)


class Script:
    """Scripted pull and ack results; an exhausted pull script answers like an idle pull."""

    def __init__(self, pulls=(), acks=()):
        self.pulls, self.acks = list(pulls), list(acks)
        self.log = []
        self._guard = threading.Lock()

    def pull(self, timeout):
        with self._guard:
            self.log.append("pull")
            result = self.pulls.pop(0) if self.pulls else "IDLE"
        if result == "IDLE":
            time.sleep(0.005)
            raise GoogleIdle("google_idle")
        if isinstance(result, Exception):
            raise result
        return result

    def ack(self, ack_ids):
        with self._guard:
            self.log.append(("ack", tuple(ack_ids)))
            result = self.acks.pop(0) if self.acks else None
        if isinstance(result, Exception):
            raise result

    def entries(self):
        with self._guard:
            return list(self.log)


def batch(*ack_ids):
    return tuple(Received(ack_id, {}) for ack_id in ack_ids)


class PullerTests(unittest.TestCase):
    def puller(self, script, **options):
        options.setdefault("idle", 0)
        puller = Puller(script.pull, script.ack, **options)
        self.addCleanup(puller.stop)
        return puller

    def take(self, puller, seconds=2.0):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            got = puller.take(0.05)
            if got is not None:
                return got
        raise AssertionError("no batch")

    def test_shipped_policy(self):
        self.assertEqual(pubsub.RETRY_DELAYS, ())
        self.assertEqual(pubsub.MAX_MESSAGES, 1)
        self.assertLess(pubsub.PULL_SECONDS, 60)

    def test_a_batch_is_acknowledged_only_after_it_was_handed_back(self):
        script = Script(pulls=[batch("a"), batch("b")])
        puller = self.puller(script)
        puller.start()
        self.assertEqual(self.take(puller), batch("a"))
        time.sleep(0.05)
        self.assertEqual(script.entries(), ["pull"])  # No ack and no next pull meanwhile.
        with self.assertRaises(PullingUnavailable):
            puller.take(0)  # The owner must hand the batch back first.
        puller.handled(["a"])
        self.assertEqual(self.take(puller), batch("b"))
        self.assertEqual(script.entries()[:3], ["pull", ("ack", ("a",)), "pull"])
        puller.handled([])  # Nothing to acknowledge: no ack call.
        wait_until(lambda: script.entries().count("pull") >= 3)
        self.assertEqual([e for e in script.entries() if e != "pull"], [("ack", ("a",))])
        with self.assertRaises(PullingUnavailable):
            puller.handled(["x"])  # Nothing is held.

    def test_idle_pulls_are_normal_rounds(self):
        script = Script()
        puller = self.puller(script)
        puller.start()
        wait_until(lambda: len(script.entries()) >= 5)
        self.assertIsNone(puller.take(0.01))

    def test_an_empty_answer_waits_before_the_next_pull(self):
        script = Script(pulls=[(), (), ()])
        puller = self.puller(script, idle=0.2)
        started = time.monotonic()
        puller.start()
        wait_until(lambda: len(script.entries()) >= 3)
        self.assertGreaterEqual(time.monotonic() - started, 0.35)

    def test_without_retry_delays_one_failure_ends_intake(self):
        for pulls, acks in (
            ([GoogleUnavailable("x")], []),
            ([batch("a")], [GoogleUnavailable("x")]),
            ([GoogleApiError(403)], []),
            ([PullingUnavailable("googlechat_batch_invalid")], []),
        ):
            with self.subTest(pulls=pulls, acks=acks):
                script = Script(pulls, acks)
                puller = self.puller(script)
                puller.start()
                if acks:
                    self.take(puller)
                    puller.handled(["a"])
                wait_until(lambda: self.ended(puller))
                self.assertEqual(len([e for e in script.entries() if e == "pull"]), 1)

    def ended(self, puller):
        try:
            puller.take(0)
            return False
        except PullingUnavailable:
            return True

    def test_the_approved_delays_would_repeat_three_times_then_end(self):
        pauses = []
        failure = GoogleUnavailable("x")
        script = Script(
            pulls=[failure, failure, failure, batch("a"), failure, failure, failure, failure],
            acks=[failure, failure, None],
        )
        puller = self.puller(script, delays=(1.0, 2.0, 4.0), pause=pauses.append)
        puller.start()
        self.assertEqual(self.take(puller), batch("a"))
        self.assertEqual(pauses, [1.0, 2.0, 4.0])
        puller.handled(["a"])
        wait_until(lambda: self.ended(puller))
        # The ack repeats with the same id, then the counter starts again for pulls.
        self.assertEqual(pauses, [1.0, 2.0, 4.0, 1.0, 2.0, 1.0, 2.0, 4.0])
        acks = [e for e in script.entries() if e != "pull"]
        self.assertEqual(acks, [("ack", ("a",))] * 3)
        self.assertEqual(script.entries().count("pull"), 8)

    def test_a_definite_refusal_is_never_repeated(self):
        pauses = []
        script = Script(pulls=[GoogleApiError(404)])
        puller = self.puller(script, delays=(1.0, 2.0, 4.0), pause=pauses.append)
        puller.start()
        wait_until(lambda: self.ended(puller))
        self.assertEqual((pauses, script.entries()), ([], ["pull"]))

    def test_stop_never_acknowledges_and_is_final(self):
        started, gate = threading.Event(), threading.Event()
        script = Script(pulls=[batch("a")])
        original = script.pull

        def slow(timeout):
            started.set()
            gate.wait(2)
            return original(timeout)

        script.pull = slow
        puller = self.puller(script)
        puller.start()
        self.assertTrue(started.wait(2))
        puller.stop()  # While the pull is in flight.
        gate.set()
        time.sleep(0.05)
        self.assertEqual(script.entries(), ["pull"])
        with self.assertRaises(PullingUnavailable):
            puller.take(0)
        with self.assertRaises(PullingUnavailable):
            puller.start()

    def test_a_handed_back_batch_can_end_intake_after_its_acknowledgement(self):
        script = Script(pulls=[batch("a"), batch("b")])
        puller = self.puller(script)
        puller.start()
        self.take(puller)
        puller.handled(["a"], end=True)
        wait_until(lambda: self.ended(puller))
        self.assertEqual(script.entries(), ["pull", ("ack", ("a",))])

    def test_a_new_token_needs_a_recent_active_answer(self):
        puller = self.puller(Script(), confirm=0.1)
        with self.assertRaises(PullingUnavailable):
            puller.require_live()
        puller.confirm_active()
        puller.require_live()
        time.sleep(0.15)
        with self.assertRaises(PullingUnavailable):
            puller.require_live()
        puller.confirm_active()
        puller.stop()
        with self.assertRaises(PullingUnavailable):
            puller.require_live()


class ParsingTests(unittest.TestCase):
    def test_batches(self):
        self.assertEqual(pubsub.parse_batch({}), ())
        self.assertEqual(pubsub.parse_batch({"receivedMessages": []}), ())
        [item] = pubsub.parse_batch({"receivedMessages": [{"ackId": "a-1", "message": {"x": 1}}]})
        self.assertEqual((item.ack_id, item.message), ("a-1", {"x": 1}))
        for value in (
            [],
            {"receivedMessages": {}},
            {"receivedMessages": [{"ackId": "a"}, {"ackId": "b"}]},
            {"receivedMessages": [{"message": {}}]},
            {"receivedMessages": [{"ackId": ""}]},
            {"receivedMessages": [{"ackId": "a b"}]},
            {"receivedMessages": [{"ackId": "x" * 8193}]},
            {"receivedMessages": ["a"]},
        ):
            with self.subTest(value=value), self.assertRaises(PullingUnavailable):
                pubsub.parse_batch(value)

    def test_events(self):
        value = event()
        decoded, published = pubsub.decode_event(pubsub_message(value))
        self.assertEqual(decoded, value)
        self.assertIsNotNone(published.utcoffset())
        good = pubsub_message(value)
        cases = {
            "not an object": [],
            "no data": {**good, "data": None},
            "empty data": {**good, "data": ""},
            "unpadded": {**good, "data": good["data"].rstrip("=") + "x"},
            "url-safe alphabet": {**good, "data": "-_" + good["data"][2:]},
            "not json": pubsub_message(None, raw=b"not json", published=later()),
            "not utf-8": pubsub_message(None, raw=b"\xff\xfe", published=later()),
            "duplicate keys": pubsub_message(None, raw=b'{"a":1,"a":2}', published=later()),
            "a list": pubsub_message(None, raw=b"[1]", published=later()),
            "oversized": pubsub_message(
                None, raw=b'{"a":"' + b"x" * 262_144 + b'"}', published=later()
            ),
            "no publish time": {**good, "publishTime": None},
            "naive publish time": {**good, "publishTime": "2026-09-29T12:00:00"},
        }
        for name, message in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence):
                pubsub.decode_event(message)

    def test_subscription_checks(self):
        pubsub.check_subscription(subscription(), PROJECT)
        pubsub.check_subscription(subscription(pushConfig=None), PROJECT)
        pubsub.check_subscription(subscription(enableExactlyOnceDelivery=False), PROJECT)
        absent = {
            k: v for k, v in subscription().items() if k not in ("ackDeadlineSeconds", "state")
        }
        pubsub.check_subscription(absent, PROJECT)  # Pub/Sub's defaults: 10 seconds, active.
        pubsub.check_subscription(subscription(ackDeadlineSeconds=0), PROJECT)
        for changes in (
            {"ackDeadlineSeconds": 11},
            {"ackDeadlineSeconds": 600},
            {"ackDeadlineSeconds": "10"},
            {"ackDeadlineSeconds": True},
            {"enableExactlyOnceDelivery": True},
            {"enableExactlyOnceDelivery": "false"},
            {"state": "RESOURCE_ERROR"},
            {"name": SUBSCRIPTION + "-2"},
            {"topic": TOPIC + "-2"},
            {"topic": "_deleted-topic_"},
            {"pushConfig": {"pushEndpoint": "https://evil.example/"}},
            {"pushConfig": "push"},
            {"bigqueryConfig": {"table": "p.d.t"}},
            {"cloudStorageConfig": {"bucket": "b"}},
            {"bigtableConfig": {"table": "t"}},
            {"filter": 'attributes.x = "y"'},
            {"messageTransforms": [{"javascriptUdf": {}}]},
            {"detached": True},
            {"deadLetterPolicy": {"deadLetterTopic": "projects/evil/topics/t"}},
            {"retainAckedMessages": True},
        ):
            value = {k: v for k, v in subscription(**changes).items() if v is not None}
            with self.subTest(changes=changes), self.assertRaises(PullingUnavailable):
                pubsub.check_subscription(value, PROJECT)
        with self.assertRaises(PullingUnavailable):
            pubsub.check_subscription(subscription(), "other-project-1")

    def test_permissions(self):
        self.assertTrue(pubsub.granted({"permissions": [pubsub.CONSUME]}, pubsub.CONSUME))
        self.assertFalse(pubsub.granted({}, pubsub.PUBLISH))
        for value in ([], {"permissions": "x"}, {"permissions": [1]}):
            with self.subTest(value=value), self.assertRaises(PullingUnavailable):
                pubsub.granted(value, pubsub.CONSUME)

    def test_seen_names_are_bounded_first_in_first_out(self):
        seen = pubsub.Seen(3)
        self.assertEqual([seen.add(n) for n in "abca"], [True, True, True, False])
        self.assertTrue(seen.add("d"))  # Forgets "a".
        # "a" returns and evicts "b"; "b" returns and evicts "c".
        self.assertEqual([seen.add(n) for n in "adbc"], [True, False, True, True])

    def test_one_reader_per_subscription(self):
        with pubsub.claim(SUBSCRIPTION):
            with self.assertRaises(PullingUnavailable):
                with pubsub.claim(SUBSCRIPTION):
                    pass
            with pubsub.claim(SUBSCRIPTION + "-other"):
                pass
        with pubsub.claim(SUBSCRIPTION):
            pass


class UntilAcked:
    """A receiver that stays active until Google saw ``acks`` acknowledgements."""

    context_id = "channel.receive.context.v1"

    def __init__(self, google, acks, *, errors=(), deadline=5.0):
        self.google, self.acks, self.errors = google, acks, list(errors)
        self.offered = []
        self._deadline = time.monotonic() + deadline

    @property
    def active(self):
        return (
            self.google.kinds().count("acknowledge") < self.acks
            and time.monotonic() < self._deadline
        )

    def offer(self, message):
        self.google.events.append("offer")
        if self.errors:
            raise self.errors.pop(0)
        self.offered.append(message)


def pulled(*items):
    return {"receivedMessages": list(items)}


class ReceiveLoopTests(unittest.TestCase):
    def setUp(self):
        service_account._tokens.clear()
        self.addCleanup(service_account._tokens.clear)

    def listen(self, google, receiver, *, context=None):
        with mock.patch.object(google_api, "https_transport", google):
            context = context or Context(receiver=receiver)
            result = provider.receive_text(
                SimpleNamespace(payload={"schema_version": 1, "route": route()}), context
            )
        return result, context

    def test_offer_then_acknowledge_then_the_next_pull(self):
        google = Google(pull=[pulled(received(event("/status"), ack="a1"))])
        receiver = UntilAcked(google, 1)
        result, context = self.listen(google, receiver)
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        [message] = receiver.offered
        self.assertEqual(
            (message.external_id, message.account_id, message.chat_id, message.participant_id),
            (SPACE + "/messages/m1.m1", EMAIL, SPACE, USER),
        )
        self.assertEqual((message.direction, message.text), ("incoming", "/status"))
        flow = [kind for kind in google.events if kind != "token"]
        self.assertEqual(
            flow[:6], ["subscription", "consume", "publish", "pull", "offer"] + ["acknowledge"]
        )
        self.assertEqual(google.bodies("acknowledge"), [{"ackIds": ["a1"]}])
        self.assertEqual(google.bodies("pull")[0], {"maxMessages": 1})
        self.assertEqual(context.log, ["reveal"])  # Revealed once, for the listener's life.
        for headers in google.headers("pull") + google.headers("acknowledge"):
            self.assertTrue(headers["Authorization"].startswith("Bearer fixture-pubsub-"))

    def test_everything_not_admitted_is_acknowledged_and_dropped(self):
        stale_time = later(-3600)
        poison = [
            {"data": "!!!", "publishTime": stamp(later())},
            pubsub_message(None, raw=b"not json", published=later()),
            pubsub_message(None, raw=b'{"a":"' + b"x" * 300_000 + b'"}', published=later()),
            pubsub_message({"type": "MESSAGE"}, published=later()),
            pubsub_message({"chat": {"messagePayload": {}}}, published=later()),
            pubsub_message(event(space={"name": "spaces/BBBBother", "type": "DM"})),
            pubsub_message(event(user={"name": "users/999", "type": "HUMAN"})),
            pubsub_message(event(when=stale_time), published=stale_time),
            pubsub_message(event(type="ADDED_TO_SPACE")),
            pubsub_message(event("[Branespace] echo")),
            "not a message",
        ]
        items = [{"ackId": f"p{index}", "message": item} for index, item in enumerate(poison)]
        items.append(received(event("real", name=SPACE + "/messages/ok"), ack="good"))
        google = Google(pull=[pulled(item) for item in items])
        receiver = UntilAcked(google, len(items))
        result, _ = self.listen(google, receiver)
        self.assertEqual(result["state"], "stopped")
        self.assertEqual([m.text for m in receiver.offered], ["real"])
        self.assertEqual(
            [body["ackIds"][0] for body in google.bodies("acknowledge")],
            [item["ackId"] for item in items],
        )

    def test_duplicates_are_offered_once_and_acknowledged_each_time(self):
        same = event("once", name=SPACE + "/messages/dup")
        google = Google(
            pull=[
                pulled(received(same, ack="d1")),
                pulled(received(same, ack="d2")),
                pulled(received(event("next", name=SPACE + "/messages/n"), ack="d3")),
            ]
        )
        receiver = UntilAcked(google, 3)
        self.listen(google, receiver)
        self.assertEqual([m.text for m in receiver.offered], ["once", "next"])
        self.assertEqual(
            [b["ackIds"] for b in google.bodies("acknowledge")], [["d1"], ["d2"], ["d3"]]
        )

    def test_idle_timeouts_are_not_failures(self):
        google = Google(pull=["IDLE", "IDLE", "IDLE", pulled(received(event(), ack="a"))])
        receiver = UntilAcked(google, 1)
        result, _ = self.listen(google, receiver)
        self.assertEqual(result["state"], "stopped")
        self.assertEqual(len(receiver.offered), 1)
        self.assertGreaterEqual(google.kinds().count("pull"), 4)

    def test_a_stale_offer_is_dropped_but_other_offer_failures_stop_unacknowledged(self):
        not_fresh = RuntimeError("channel_message_not_fresh")
        google = Google(
            pull=[
                pulled(received(event("a", name=SPACE + "/messages/a"), ack="a")),
                pulled(received(event("b", name=SPACE + "/messages/b"), ack="b")),
            ]
        )
        receiver = UntilAcked(google, 2, errors=[not_fresh])
        self.listen(google, receiver)
        self.assertEqual([m.text for m in receiver.offered], ["b"])
        self.assertEqual([b["ackIds"] for b in google.bodies("acknowledge")], [["a"], ["b"]])
        for code in ("channel_receiver_overflow", "channel_receiver_revoked"):
            with self.subTest(code=code):
                google = Google(pull=[pulled(received(event("c"), ack="c"))])
                receiver = UntilAcked(google, 1, errors=[RuntimeError(code)], deadline=2)
                result, _ = self.listen(google, receiver)
                self.assertEqual(type(result).__name__, "CapabilityProviderFailure")
                time.sleep(0.05)
                self.assertNotIn("acknowledge", google.kinds())

    def test_removal_from_the_direct_message_is_acknowledged_then_ends_intake(self):
        removal = {
            "type": "REMOVED_FROM_SPACE",
            "eventTime": stamp(later(0.5)),
            "space": {"name": SPACE, "type": "DM"},
            "user": {"name": USER, "type": "HUMAN"},
        }
        google = Google(pull=[pulled(received(removal, ack="r"))])
        receiver = UntilAcked(google, 5)
        result, _ = self.listen(google, receiver)
        self.assertEqual(type(result).__name__, "CapabilityProviderFailure")
        self.assertEqual(google.bodies("acknowledge"), [{"ackIds": ["r"]}])
        self.assertEqual(receiver.offered, [])

    def test_a_failed_pull_or_acknowledgement_ends_intake(self):
        for responses in (
            {"pull": [(503, b"")]},
            {"pull": [(403, b"")]},
            {"pull": [(200, b"not json")]},
            {"pull": [{"receivedMessages": [{"message": {}}]}]},
            {"pull": [pulled(received(event(), ack="a"))], "acknowledge": [(500, b"")]},
        ):
            with self.subTest(responses=responses):
                service_account._tokens.clear()
                google = Google(**responses)
                receiver = UntilAcked(google, 9, deadline=3)
                result, _ = self.listen(google, receiver)
                self.assertEqual(type(result).__name__, "CapabilityProviderFailure")
                self.assertEqual(google.kinds().count("pull"), 1)

    def listen_with_token_stalls(self, *, delays=None):
        """A re-mint after the start whose grant times out, with every token expiring at once."""
        pauses = []
        google = Google(token=[None] + [GoogleIdle("google_idle")] * 4)
        receiver = UntilAcked(google, 1, deadline=3)
        options = {} if delays is None else {"delays": delays, "pause": pauses.append}
        with (
            mock.patch.object(service_account, "REFRESH_MARGIN_SECONDS", 3600),
            mock.patch.object(provider, "Puller", functools.partial(Puller, **options)),
        ):
            result, _ = self.listen(google, receiver)
        return result, google, pauses

    def test_a_stalled_token_grant_is_a_failed_pull_not_an_idle_round(self):
        result, google, _ = self.listen_with_token_stalls()
        self.assertEqual(type(result).__name__, "CapabilityProviderFailure")
        self.assertEqual(google.kinds().count("token"), 2)  # The start, then one failed grant.
        self.assertNotIn("pull", google.kinds())

    def test_a_stalled_token_grant_repeats_only_per_the_approved_delays(self):
        result, google, pauses = self.listen_with_token_stalls(delays=(1.0, 2.0, 4.0))
        self.assertEqual(type(result).__name__, "CapabilityProviderFailure")
        self.assertEqual(pauses, [1.0, 2.0, 4.0])
        self.assertEqual(google.kinds().count("token"), 5)
        self.assertNotIn("pull", google.kinds())

    def test_subscription_and_account_checks_before_listening(self):
        cases = (
            {"subscription": subscription(filter="x")},
            {"consume": {}},
            {"publish": {"permissions": ["pubsub.topics.publish"]}},
            {"subscription": (404, b"")},
        )
        for responses in cases:
            with self.subTest(responses=responses):
                google = Google(**responses)
                result, _ = self.listen(google, UntilAcked(google, 1, deadline=2))
                self.assertEqual(type(result).__name__, "CapabilityProviderFailure")
                self.assertNotIn("pull", google.kinds())
        other = route(account_id=EMAIL.replace("branespace", "another"))
        google = Google()
        with mock.patch.object(google_api, "https_transport", google):
            result = provider.receive_text(
                SimpleNamespace(payload={"schema_version": 1, "route": other}),
                Context(receiver=UntilAcked(google, 1)),
            )
        self.assertEqual(type(result).__name__, "CapabilityProviderFailure")
        self.assertEqual(google.calls, [])

    def test_a_second_listener_on_the_same_subscription_is_refused(self):
        google = Google()
        receiver = UntilAcked(google, 1, deadline=1.0)
        with pubsub.claim(SUBSCRIPTION):
            result, _ = self.listen(google, receiver)
        self.assertEqual(type(result).__name__, "CapabilityProviderFailure")
        self.assertEqual(google.calls, [])

    def test_key_material_is_dropped_and_re_mints_are_gated(self):
        closed, gates = [], []
        real_close = service_account.Credentials.close
        real_token = service_account.access_token

        def close(self):
            closed.append(True)
            real_close(self)

        def token(account, scope, *, before_mint=None):
            gates.append(before_mint is not None)
            return real_token(account, scope, before_mint=before_mint)

        google = Google(pull=[pulled(received(event(), ack="a"))])
        with (
            mock.patch.object(service_account.Credentials, "close", close),
            mock.patch.object(service_account, "access_token", token),
        ):
            result, _ = self.listen(google, UntilAcked(google, 1))
        self.assertEqual(result["state"], "stopped")
        self.assertEqual(closed, [True])
        self.assertEqual(gates[0], False)  # The start check, polled by the owner itself.
        self.assertTrue(all(gates[1:]) and len(gates) >= 3)  # Every pull and acknowledgement.

    def test_the_pubsub_message_is_base64_json(self):
        message = pubsub_message(event("x"))
        self.assertEqual(json.loads(base64.b64decode(message["data"]))["message"]["text"], "x")


if __name__ == "__main__":
    unittest.main()
