"""Registered handlers over Core's public contracts with in-process mail servers."""

from __future__ import annotations

import email
import email.policy
import email.utils
import json
import threading
import time
import unittest
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from branespace.plugin_api.contracts.channels.setup_v1 import (
    CHANNEL_SETUP_CONTRACT_DIGESTS,
    CHANNEL_SETUP_RISKS,
)
from branespace.plugin_api.contracts.channels.text_v1 import (
    CHANNEL_CONTRACT_DIGESTS,
    CHANNEL_INSPECT_CAPABILITY,
    CHANNEL_SEND_CAPABILITY,
    validate_channel_payload,
)
from branespace.plugin_api.runtime.provider_failure_v1 import CapabilityProviderFailure

from email_channel import mail_api, polling, provider
from email_channel.native_setup import SETTINGS_JSON
from email_channel.routing import Parent, Route
from tests.doubles import (
    ACCOUNT,
    AUTHSERV,
    PASSWORD,
    SENDER,
    SETTINGS,
    TYPED,
    Context,
    Receiver,
    canonical,
    message,
    route,
    route_settings,
    soon,
)
from tests.servers import FakeIMAP, FakeSMTP, wired

ROOT = Path(__file__).parents[1]
INSPECT = {"schema_version": 1, "settings_json": SETTINGS_JSON, "direction": "incoming"}


def request(payload):
    return SimpleNamespace(payload=payload)



class RegistrationTests(unittest.TestCase):
    def test_registration_is_inert_and_matches_the_manifest(self):
        context = Mock()
        with patch.object(mail_api, "tcp_connect", side_effect=AssertionError("network")):
            provider.register(context)
        self.assertEqual(context.provide_capability.call_count, 5)
        manifest = json.loads((ROOT / "plugin.json").read_text())
        self.assertEqual(manifest["id"], provider.PLUGIN_ID)
        self.assertEqual(
            {
                item["name"]: item["contract_references"][0]["contract_digest"]
                for item in manifest["capabilities"]["provides"]
            },
            {**CHANNEL_CONTRACT_DIGESTS, **CHANNEL_SETUP_CONTRACT_DIGESTS},
        )
        for call in context.provide_capability.call_args_list:
            self.assertEqual(
                call.kwargs["risk_class"],
                CHANNEL_SETUP_RISKS.get(call.kwargs["capability_name"], "high"),
            )
        [connection] = manifest["connection_types"]
        self.assertEqual(connection["id"], provider.CONNECTION_TYPE)
        self.assertEqual(
            {name: item["required"] for name, item in connection["secret_requirements"].items()},
            {"app_password": True},
        )
        schema = connection["settings_schema"]
        self.assertEqual(sorted(schema["properties"]), sorted(SETTINGS))
        self.assertEqual(schema["properties"]["smtp_security"]["enum"],
                         ["implicit_tls", "starttls"])


class InspectionTests(unittest.TestCase):
    def inspect(self, imap, payload=INSPECT, context=None):
        with wired(imap):
            return provider.inspect_destinations(request(payload), context or Context())

    def test_inspection_lists_authenticated_direct_senders_without_reading_bodies(self):
        imap = FakeIMAP()
        now = datetime.now(UTC)
        imap.deliver(message(sender="Old <old@example.org>"), now - timedelta(days=2))
        imap.deliver(message(sender="Zed <zed@example.org>"), now)
        imap.deliver(message(sender="Eve <eve@example.org>", auth=()), now)
        imap.deliver(message(sender="Bob <bob@example.org>", extra=["Cc: x@example.org"]), now)
        imap.deliver(message(sender="Ivan <ivan@example.org>"), now)
        imap.deliver(message(sender="Ivan Renamed <ivan@example.org>"), now)
        imap.deliver(message(sender=ACCOUNT), now)
        context = Context()
        result = self.inspect(imap, context=context)
        validate_channel_payload(CHANNEL_INSPECT_CAPABILITY, result, response=True)
        common = {
            "account_id": ACCOUNT,
            "direction": "incoming",
            "settings_json": canonical(route_settings()),
        }
        self.assertEqual(
            result["destinations"],
            [
                {**common, "chat_id": SENDER, "participant_id": SENDER,
                 "label": f"{SENDER} | Ivan Renamed | Email"},
                {**common, "chat_id": "zed@example.org", "participant_id": "zed@example.org",
                 "label": "zed@example.org | Zed | Email"},
            ],
        )
        self.assertEqual(context.requested, [provider.CONNECTION_TYPE])
        self.assertNotIn("UID FETCH", imap.verbs())
        self.assertEqual(imap.verbs()[-1], "LOGOUT")

    def test_self_direction_and_failures_never_produce_destinations(self):
        imap = FakeIMAP()
        imap.deliver(message(), datetime.now(UTC))
        empty = self.inspect(imap, {**INSPECT, "direction": "self"})
        self.assertEqual(empty, {"schema_version": 1, "destinations": []})
        for context in (
            Context(secrets={}),
            Context(secrets={"app_password": "a\nb"}),
            Context(connection_type="ai.example.other"),
            Context(settings={**TYPED, "smtp_security": "none"}),
            Context(settings={**TYPED, "imap_port": 143}),
            Context(settings={**TYPED, "password": PASSWORD}),
        ):
            with self.subTest(context=context._settings):
                self.assertIs(type(self.inspect(imap, context=context)), CapabilityProviderFailure)
        changed = self.inspect(imap, {**INSPECT, "settings_json": '{"transport":"pop3"}'})
        self.assertIs(type(changed), CapabilityProviderFailure)
        refusing = FakeIMAP()
        refusing.deliver(message(), datetime.now(UTC))
        refusing.fail["FETCH"] = "no"
        self.assertIs(type(self.inspect(refusing)), CapabilityProviderFailure)


class ReceiveTests(unittest.TestCase):
    def setUp(self):
        interval = patch.object(polling, "POLL_SECONDS", 0.05)
        interval.start()
        self.addCleanup(interval.stop)
        provider._threads.clear()

    def receive(self, imap, receiver, *, deliveries=(), context=None, value=None):
        """Run receive_text, delivering each message once the session is live."""
        results = []
        context = context or Context(receiver=receiver)

        def run():
            results.append(
                provider.receive_text(
                    request({"schema_version": 1, "route": value or route()}), context
                )
            )

        with wired(imap):
            thread = threading.Thread(target=run, daemon=True)
            thread.start()
            deadline = time.monotonic() + 3
            while "EXAMINE" not in imap.verbs() and thread.is_alive():
                if time.monotonic() > deadline:
                    break
                time.sleep(0.01)
            for raw in deliveries:
                imap.deliver(raw, soon())
            thread.join(6)
        self.assertFalse(thread.is_alive())
        return results[0]

    def test_receive_offers_only_the_paired_senders_fresh_authenticated_text(self):
        imap = FakeIMAP()
        imap.deliver(message("Sent before listening"), datetime.now(UTC))
        receiver = Receiver(stop_after=2)
        result = self.receive(
            imap,
            receiver,
            deliveries=(
                message("From someone else", sender="eve@example.org"),
                message("Forged", auth=(f"{AUTHSERV}; dmarc=fail header.from=example.org",)),
                message("Plan my afternoon\n\nOn Fri, Branespace wrote:\n> [Branespace] old"),
                message("/Approve abcd2345\nSent from my phone", message_id="<m2@x.example>"),
            ),
        )
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertEqual([item.text for item in receiver.offered],
                         ["Plan my afternoon", "/approve ABCD2345"])
        first = receiver.offered[0]
        self.assertEqual(
            (first.account_id, first.chat_id, first.participant_id, first.direction),
            (ACCOUNT, SENDER, SENDER, "incoming"),
        )
        self.assertRegex(first.external_id, r"\Amid-[0-9a-f]{64}\Z")
        self.assertNotEqual(first.external_id, receiver.offered[1].external_id)
        self.assertTrue(set(imap.verbs()) <= {"CAPABILITY", "LOGIN", "EXAMINE", "NOOP",
                                              "UID SEARCH", "UID FETCH", "LOGOUT"})
        with polling.claim(Route.from_route(route(), route_settings()).key):
            pass  # Released for the next listener.
        parent = provider._parent(Route.from_route(route(), route_settings()))
        self.assertEqual(parent.message_id, "<m2@x.example>")

    def test_receive_fails_closed_before_reading_on_drift(self):
        for settings in (
            {**TYPED, "authserv_id": "mx2.example.net"},
            {**TYPED, "mailbox": "Other"},
            {**TYPED, "address": "other@example.net"},
        ):
            with self.subTest(settings=settings):
                imap = FakeIMAP()
                with wired(imap):
                    result = provider.receive_text(
                        request({"schema_version": 1, "route": route()}),
                        Context(settings=settings, receiver=Receiver()),
                    )
                self.assertIs(type(result), CapabilityProviderFailure)
                self.assertEqual(imap.verbs(), [])
        for context in (
            Context(),
            Context(receiver=Receiver(stop_after=0)),
            Context(receiver=Receiver(), secrets={}),
        ):
            with wired() as (network, _):
                result = provider.receive_text(
                    request({"schema_version": 1, "route": route()}), context
                )
            self.assertIs(type(result), CapabilityProviderFailure)
            self.assertEqual(network.connections, [])

    def test_a_second_listener_for_the_route_is_refused(self):
        imap = FakeIMAP()
        with polling.claim(Route.from_route(route(), route_settings()).key), wired(imap):
            result = provider.receive_text(
                request({"schema_version": 1, "route": route()}), Context(receiver=Receiver())
            )
        self.assertIs(type(result), CapabilityProviderFailure)
        self.assertEqual(imap.verbs(), [])

    def test_a_lost_session_ends_intake_without_restart(self):
        imap = FakeIMAP()
        imap.fail["NOOP"] = "bye"
        result = self.receive(imap, Receiver(stop_after=5))
        self.assertIs(type(result), CapabilityProviderFailure)
        time.sleep(0.1)
        self.assertEqual(imap.verbs().count("LOGIN"), 1)

    def test_revocation_stops_listening_promptly(self):
        started = time.monotonic()
        result = self.receive(FakeIMAP(), Receiver(stop_after=100, deadline=0.3))
        self.assertEqual(result, {"schema_version": 1, "state": "stopped"})
        self.assertLess(time.monotonic() - started, 2.0)


class SendTests(unittest.TestCase):
    def setUp(self):
        provider._threads.clear()

    def send(self, smtp, text="[Branespace] Done: https://example.com /approve", context=None):
        with wired(smtp):
            return provider.send_text(
                request({"schema_version": 1, "route": route(), "text": text}),
                context or Context(),
            )

    def test_send_submits_once_as_plain_text_in_the_thread(self):
        provider._remember(
            Route.from_route(route(), route_settings()),
            Parent("<p@mail.example.org>", ("<a@x.example>",), "Plan"),
        )
        smtp = FakeSMTP()
        result = self.send(smtp)
        validate_channel_payload(CHANNEL_SEND_CAPABILITY, result, response=True)
        self.assertEqual(result, {"schema_version": 1, "state": "accepted"})
        [session] = smtp.sessions
        self.assertEqual((session["mail"], session["rcpt"]),
                         (["mail from:<brane@example.net>"], ["rcpt to:<ivan@example.org>"]))
        sent = email.message_from_bytes(session["data"], policy=email.policy.default)
        self.assertEqual(
            (sent["From"], sent["To"], sent["Subject"], sent["In-Reply-To"], sent["References"]),
            (ACCOUNT, SENDER, "Re: Plan", "<p@mail.example.org>",
             "<a@x.example> <p@mail.example.org>"),
        )
        self.assertEqual(sent.get_content().replace("\r\n", "\n").rstrip("\n"),
                         "[Branespace] Done: https://example.com /approve")
        self.assertNotIn(PASSWORD.encode(), session["data"])

    def test_send_outcomes_are_never_retried(self):
        cases = (
            ({"RCPT": "550 No such user"}, "failure"),
            ({"END": "554 Rejected"}, "failure"),
            ({"END": "close"}, "outcome_unknown"),
            ({"END": "999 What"}, "outcome_unknown"),
        )
        for replies, expected in cases:
            with self.subTest(replies=replies):
                smtp = FakeSMTP(replies=replies)
                result = self.send(smtp)
                self.assertEqual(len(smtp.sessions), 1)
                if expected == "failure":
                    self.assertIs(type(result), CapabilityProviderFailure)
                else:
                    self.assertEqual(result, {"schema_version": 1, "state": expected})

    def test_invalid_sends_dispatch_nothing(self):
        smtp = FakeSMTP()
        for text in ("No prefix", "[Branespace] " + "x" * 16_372):
            with self.subTest(size=len(text)):
                self.assertIs(type(self.send(smtp, text)), CapabilityProviderFailure)
        for context in (
            Context(secrets={}),
            Context(settings={**TYPED, "smtp_host": "smtp2.example.net"}),
            Context(connection_type="ai.example.other"),
        ):
            self.assertIs(type(self.send(smtp, context=context)), CapabilityProviderFailure)
        self.assertEqual(smtp.sessions, [])
        self.assertEqual(self.send(smtp, "[Branespace] " + "x" * 16_371)["state"], "accepted")

    def test_a_send_without_a_known_thread_starts_one(self):
        smtp = FakeSMTP()
        self.assertEqual(self.send(smtp)["state"], "accepted")
        sent = email.message_from_bytes(smtp.sessions[0]["data"], policy=email.policy.default)
        self.assertEqual((sent["Subject"], sent["In-Reply-To"]), ("Branespace", None))
        self.assertLessEqual(
            abs((datetime.now(UTC) - email.utils.parsedate_to_datetime(sent["Date"]))
                .total_seconds()),
            60,
        )


if __name__ == "__main__":
    unittest.main()
