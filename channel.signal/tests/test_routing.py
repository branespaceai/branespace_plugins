"""Pure admission evidence: only fresh original Note to Self text with the !brane prefix."""

from __future__ import annotations

import time
import unittest
from copy import deepcopy
from datetime import UTC, datetime, timedelta

from signal_channel.routing import (
    InvalidEvidence,
    Route,
    admit_message,
    may_be_note_to_self,
    note_to_self_label,
    signal_aci,
    signal_number,
)
from tests.doubles import ACI, NUMBER, note

ROUTE = Route(ACI)
OTHER = "00000000-0000-4000-8000-000000000000"


def admit(params, *, live_at=None, now=None, number=NUMBER):
    now = now or datetime.now(UTC)
    return admit_message(
        params, route=ROUTE, number=number, live_at=live_at or now - timedelta(seconds=5), now=now
    )


def envelope(params):
    return params["result"]["envelope"]


def sent(params):
    return envelope(params)["syncMessage"]["sentMessage"]


class RouteTests(unittest.TestCase):
    def test_only_the_accounts_own_note_to_self(self):
        self.assertEqual(
            Route.from_route(
                {"account_id": ACI, "chat_id": ACI, "participant_id": ACI, "direction": "self"}
            ),
            ROUTE,
        )
        for changes in (
            {"direction": "incoming"},
            {"chat_id": OTHER},
            {"participant_id": OTHER},
            {"account_id": ACI.upper(), "chat_id": ACI.upper(), "participant_id": ACI.upper()},
            {"account_id": NUMBER, "chat_id": NUMBER, "participant_id": NUMBER},
        ):
            value = {"account_id": ACI, "chat_id": ACI, "participant_id": ACI, "direction": "self"}
            value.update(changes)
            with self.subTest(changes=changes), self.assertRaises(InvalidEvidence):
                Route.from_route(value)

    def test_the_reader_thread_keeps_only_possible_notes_to_self(self):
        self.assertTrue(may_be_note_to_self(note(), ACI))
        receipt = note()
        envelope(receipt)["receiptMessage"] = envelope(receipt).pop("syncMessage")
        to_other, from_other = note(), note()
        sent(to_other)["destinationUuid"] = OTHER
        envelope(from_other)["sourceUuid"] = OTHER
        for params in (receipt, to_other, from_other, None, [], {}, {"result": []}):
            with self.subTest(params=params):
                self.assertFalse(may_be_note_to_self(params, ACI))
        self.assertFalse(may_be_note_to_self(note(), OTHER))

    def test_identities_and_labels(self):
        self.assertEqual(signal_aci(ACI), ACI)
        self.assertIsNone(signal_number(None))
        for bad in ("+1", "420123456789", "+420 123", 420123456789):
            with self.subTest(bad=bad), self.assertRaises(InvalidEvidence):
                signal_number(bad)
        self.assertEqual(note_to_self_label(NUMBER), "Note to Self (+420123456789)")
        self.assertEqual(note_to_self_label(None), "Note to Self (Signal)")


class AdmissionTests(unittest.TestCase):
    def test_a_fresh_prefixed_note_to_self_text_is_admitted(self):
        params = note("  !brane  Plan my afternoon  ")
        admitted = admit(params)
        self.assertEqual(admitted.text, "Plan my afternoon")
        self.assertEqual(admitted.message_id, str(sent(params)["timestamp"]))
        self.assertIsNotNone(admitted.created_at.utcoffset())
        self.assertEqual(admit(note("!brane /approve ABCD2345")).text, "/approve ABCD2345")

    def test_previews_styles_and_numberless_accounts_are_fine(self):
        styled = note(previews=[{"url": "https://example.com"}], textStyles=[{"style": "BOLD"}])
        self.assertEqual(admit(styled).text, "Plan my afternoon")
        bare = note(destination=None, destinationNumber=None, hasProfileKey=None)
        bare["result"]["account"] = ACI
        self.assertEqual(admit(bare, number=None).text, "Plan my afternoon")

    def test_only_commands_and_never_own_replies(self):
        for text in (
            "Plan my afternoon",
            "!branePlan",
            "!brane",
            "!brane   ",
            "[Branespace] !brane x",
            "a\0b",
            "é" * 8_193,
        ):
            with self.subTest(text=text[:20]), self.assertRaises(InvalidEvidence):
                admit(note(text))
        with self.assertRaises(InvalidEvidence):
            admit(note("!brane \ud800"))

    def test_everything_but_an_original_note_to_self_text_is_rejected(self):
        def changed(mutate):
            params = note()
            mutate(params)
            return params

        cases = {
            "other destination": changed(lambda p: sent(p).update(destinationUuid=OTHER)),
            "other destination number": changed(
                lambda p: sent(p).update(destinationNumber="+420999999999")
            ),
            "legacy destination": changed(lambda p: sent(p).update(destination="+420999999999")),
            "other source": changed(lambda p: envelope(p).update(sourceUuid=OTHER)),
            "other account": changed(lambda p: p["result"].update(account="+420999999999")),
            "listed account": changed(lambda p: p["result"].update(account=[NUMBER])),
            "exception": changed(lambda p: p["result"].update(exception={"type": "Untrusted"})),
            "incoming message": changed(
                lambda p: envelope(p).update(dataMessage={"message": "!brane x"})
            ),
            "edit envelope": changed(lambda p: envelope(p).update(editMessage={})),
            "typing": changed(lambda p: envelope(p).update(typingMessage={})),
            "read sync": changed(lambda p: envelope(p)["syncMessage"].update(readMessages=[])),
            "no sync": changed(lambda p: envelope(p).pop("syncMessage")),
            "group": changed(
                lambda p: sent(p).update(groupInfo={"groupId": "x", "type": "DELIVER"})
            ),
            "edit": changed(lambda p: sent(p).update(editMessage={"targetSentTimestamp": 1})),
            "reaction": changed(lambda p: sent(p).update(reaction={"emoji": "👍"})),
            "quote": changed(lambda p: sent(p).update(quote={"id": 1})),
            "attachment": changed(lambda p: sent(p).update(attachments=[{"id": "a"}])),
            "mention": changed(lambda p: sent(p).update(mentions=[{"start": 0}])),
            "sticker": changed(lambda p: sent(p).update(sticker={"packId": "p"})),
            "deletion": changed(lambda p: sent(p).update(remoteDelete={"timestamp": 1})),
            "poll": changed(lambda p: sent(p).update(pollCreate={"question": "?"})),
            "story reply": changed(lambda p: sent(p).update(storyContext={"authorNumber": NUMBER})),
            "future field": changed(lambda p: sent(p).update(somethingNew={"x": 1})),
            "view once": changed(lambda p: sent(p).update(viewOnce=True)),
            "expiry update": changed(lambda p: sent(p).update(isExpirationUpdate=True)),
            "disappearing": changed(lambda p: sent(p).update(expiresInSeconds=3600)),
            "profile flag": changed(lambda p: sent(p).update(hasProfileKey="yes")),
            "null text": changed(lambda p: sent(p).update(message=None)),
            "manual mode keys": changed(lambda p: p.pop("subscription")),
            "not a dict": [note()],
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence):
                admit(value)

    def test_only_messages_after_listening_went_live_and_inside_the_window(self):
        now = datetime.now(UTC)
        live = now - timedelta(seconds=5)
        stamp = int(live.timestamp() * 1000)
        with self.assertRaises(InvalidEvidence):
            admit(note(at_ms=stamp - 1), live_at=live, now=now)
        self.assertEqual(
            admit(note(at_ms=stamp + 1), live_at=live, now=now).text, "Plan my afternoon"
        )
        early = now - timedelta(seconds=300)
        current = int(now.timestamp() * 1000)
        for offset in (-99_000, 29_000):
            with self.subTest(offset=offset):
                self.assertTrue(admit(note(at_ms=current + offset), live_at=early, now=now).text)
        for offset in (-101_000, 31_000):
            with self.subTest(offset=offset), self.assertRaises(InvalidEvidence):
                admit(note(at_ms=current + offset), live_at=early, now=now)
        for bad in (True, 1.5, "1", 0):
            with self.subTest(bad=bad), self.assertRaises(InvalidEvidence):
                admit(note(timestamp=bad), live_at=early, now=now)
        with self.assertRaises(InvalidEvidence):
            admit(note(), live_at=datetime(2026, 9, 28), now=now)

    def test_admission_never_mutates_the_notification(self):
        params = note()
        snapshot = deepcopy(params)
        admit(params)
        self.assertEqual(params, snapshot)
        self.assertLess(abs(sent(params)["timestamp"] / 1000 - time.time()), 30)


if __name__ == "__main__":
    unittest.main()
