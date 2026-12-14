"""Pure admission evidence: only the paired person's fresh original direct-message text."""

from __future__ import annotations

import random
import re
import unittest
from datetime import UTC, datetime, timedelta

from tests.doubles import (
    API_KEY,
    BOT_USER,
    EMAIL,
    OTHER,
    SERVER,
    SETTINGS,
    USER,
    event,
    message,
    route,
    user,
)
from zulip_channel.routing import (
    MAX_MESSAGE_CHARACTERS,
    InvalidEvidence,
    Route,
    admit_event,
    id_text,
    message_time,
    outgoing_message,
    owner_label,
    require_api_key,
    require_email,
    server_url,
    zulip_id,
)

ROUTE = Route(SERVER, BOT_USER, USER)
EMOJI = chr(0x1F600)


def zulip_lines(message: str) -> list[str]:
    """A message's lines as Zulip's fence pass sees them.

    Zulip registers Python-Markdown's NormalizeWhitespace (priority 30) before its
    fenced_code_block preprocessor (25); that step drops U+0002 and U+0003, turns CR
    and CR LF into LF, appends two blank lines, expands tabs and empties lines of
    spaces. The earlier hanging_lists step only inserts blank lines.
    """
    source = message.replace(chr(2), "").replace(chr(3), "")
    source = source.replace("\r\n", "\n").replace("\r", "\n") + "\n\n"
    source = re.sub(r"(?<=\n) +\n", "\n", source.expandtabs(4))
    return source.split("\n")


def closes_only_at_its_last_line(message: str) -> bool:
    """Whether the block opened on the first line ends only at the message's last line.

    Zulip's code block handler ends at the first line whose rstrip() equals the fence.
    """
    lines = zulip_lines(message)
    fence = lines[0].removesuffix("text")
    if not re.fullmatch(r"`{3,}", fence):
        return False
    ends = [index for index, line in enumerate(lines[1:], 1) if line.rstrip() == fence]
    return ends[:1] == [len(lines) - 3]


class ServerUrlTests(unittest.TestCase):
    def test_canonical_https_origins(self):
        for given, expected in (
            (SERVER, SERVER),
            ("https://Zulip.Example.Test/", SERVER),
            ("https://zulip.example.test:443", SERVER),
            ("https://zulip.example.test:8443/", "https://zulip.example.test:8443"),
            ("https://example.zulipchat.com", "https://example.zulipchat.com"),
            ("https://[2001:DB8::1]:8443/", "https://[2001:db8::1]:8443"),
            ("https://192.0.2.10", "https://192.0.2.10"),
            ("https://localhost:9991", "https://localhost:9991"),
        ):
            with self.subTest(given=given):
                self.assertEqual(server_url(given), expected)
                self.assertEqual(server_url(expected), expected)

    def test_everything_else_is_refused(self):
        for value in (
            "http://zulip.example.test",
            "http://127.0.0.1:9991",
            "wss://zulip.example.test",
            "zulip.example.test",
            "https://",
            "https://user:pw@zulip.example.test",
            "https://bot%40x:key@zulip.example.test",
            "https://zulip.example.test/zulip",
            "https://zulip.example.test/api/v1",
            "https://zulip.example.test//",
            "https://zulip.example.test/?realm=x",
            "https://zulip.example.test/#narrow",
            "https://zulip.example.test?",
            "https://[fe80::1%25en0]/",
            "https://zulip.example.test\\x",
            "https://-bad.example.test",
            "https://bad_.example.test",
            "https://zulip.example.test:0",
            "https://zulip.example.test:99999",
            "https://[v1.chat.example]",
            "https://[v1.zulip.example.test]:8443/",
            "https://[zulip.example.test]",
            "https://[192.0.2.10]",
            "https://[2001:db8::1",
            "https://zulip.example.test/\n",
            " https://zulip.example.test",
            "https://zul" + chr(0xEF) + "p.example.test",
            "https://" + "a" * 64 + ".test",
            "https://" + "a." * 1100 + "test",
            "",
            None,
            7,
        ):
            with self.subTest(value=ascii(value)[:60]), self.assertRaises(InvalidEvidence):
                server_url(value)


class IdentityTests(unittest.TestCase):
    def test_ids_are_positive_integers_and_route_ids_their_plain_decimal_text(self):
        self.assertEqual(zulip_id(USER), USER)
        self.assertEqual(id_text("8"), 8)
        for value in (0, -1, 2**53, True, False, 1.0, "8", None):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                zulip_id(value)
        for value in ("08", "+8", " 8", "8 ", "-8", "0", "8.0", "", "1" * 17, chr(0x0668), 8, None):
            with self.subTest(value=ascii(value)), self.assertRaises(InvalidEvidence):
                id_text(value)

    def test_api_keys_are_32_ascii_letters_or_digits(self):
        self.assertEqual(require_api_key(API_KEY), API_KEY)
        for value in (
            API_KEY[:-1],
            API_KEY + "a",
            API_KEY[:-1] + "-",
            API_KEY[:-1] + chr(0x0663),
            API_KEY[:-1] + "\n",
            "",
            None,
        ):
            with self.subTest(value=ascii(value)), self.assertRaises(ValueError):
                require_api_key(value)

    def test_bot_emails_are_plain_ascii_addresses_without_colons(self):
        for value in (EMAIL, "a.b+c@example.zulipchat.com", "x-bot@localhost"):
            with self.subTest(value=value):
                self.assertEqual(require_email(value), value)
        for value in (
            "bot:x@zulip.example.test",
            "bot@zulip.example.test:443",
            "bot",
            "@zulip.example.test",
            "bot@",
            "bot@@zulip.example.test",
            "bot@zulip..test",
            ".bot@zulip.example.test",
            "bot.@zulip.example.test",
            "bo t@zulip.example.test",
            "bot@zulip.example.test\n",
            "b" + chr(0xF6) + "t@zulip.example.test",
            "b" * 65 + "@zulip.example.test",
            "b@" + "z" * 250 + ".test",
            "",
            None,
        ):
            with self.subTest(value=ascii(value)[:40]), self.assertRaises(ValueError):
                require_email(value)

    def test_message_times_are_whole_utc_seconds(self):
        moment = message_time(1_790_000_000)
        self.assertEqual((moment.second, moment.utcoffset()), (20, timedelta(0)))
        for value in (0, -1, 10**11, True, 1.5, "1790000000", None):
            with self.subTest(value=value), self.assertRaises(InvalidEvidence):
                message_time(value)


class RouteTests(unittest.TestCase):
    def test_route_is_one_bot_and_one_person_on_one_server(self):
        self.assertEqual(Route.from_route(route(), SETTINGS), ROUTE)
        self.assertEqual((ROUTE.account, ROUTE.chat), ("42", "8"))
        for changes in (
            {"direction": "self"},
            {"chat_id": "9"},
            {"chat_id": "stream:general"},
            {"participant_id": str(BOT_USER), "chat_id": str(BOT_USER)},
            {"participant_id": "Ivan"},
            {"participant_id": "08", "chat_id": "08"},
            {"account_id": "9"},
            {"account_id": SERVER + ":42"},
        ):
            with self.subTest(changes=changes), self.assertRaises(InvalidEvidence):
                Route.from_route(route(**changes), SETTINGS)
        for settings in (
            {**SETTINGS, "transport": "websocket"},
            {**SETTINGS, "extra": "x"},
            {key: value for key, value in SETTINGS.items() if key != "server_url"},
            {**SETTINGS, "server_url": SERVER + "/"},
            {**SETTINGS, "server_url": "http://zulip.example.test"},
            {**SETTINGS, "bot_user_id": "42"},
            {**SETTINGS, "bot_user_id": True},
        ):
            with self.subTest(settings=settings), self.assertRaises(InvalidEvidence):
                Route.from_route(route(), settings)


class AdmissionTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(UTC)
        self.live_at = self.now - timedelta(seconds=5)
        self.stamp = int(self.now.timestamp())

    def admit(self, value, *, live_at=None, now=None):
        return admit_event(value, route=ROUTE, live_at=live_at or self.live_at, now=now or self.now)

    def test_a_fresh_original_direct_message_is_admitted(self):
        admitted = self.admit(event(5, "  Plan my afternoon  ", timestamp=self.stamp))
        self.assertEqual(admitted.text, "Plan my afternoon")
        self.assertEqual(admitted.message_id, "101")
        self.assertEqual(admitted.created_at, message_time(self.stamp))

    def test_controls_and_ordinary_markdown_reach_core_as_typed(self):
        for typed in ("/status", "/approve ABCD2345", "**bold** @**Ana** #**general** ```py"):
            with self.subTest(typed=typed):
                self.assertEqual(self.admit(event(5, typed, timestamp=self.stamp)).text, typed)
        for fence in ("```quotes\nx\n```", "```python\nx\n```", "~~~\nquote\n~~~", "> quoted"):
            with self.subTest(fence=fence):
                self.assertEqual(self.admit(event(5, fence, timestamp=self.stamp)).text, fence)
        # Checked as Zulip shows it, passed on as typed.
        typed = "a" + chr(2) + "b\r\nc\td" + chr(3)
        self.assertEqual(self.admit(event(5, typed, timestamp=self.stamp)).text, typed)

    def test_everything_but_the_paired_persons_original_text_is_rejected(self):
        stamp = self.stamp
        pair = message()["display_recipient"]
        others = pair + [{"id": OTHER, "email": "o@x.test"}]
        cases = {
            "other sender": event(5, timestamp=stamp, sender_id=OTHER),
            "bot's own reply": event(5, timestamp=stamp, sender_id=BOT_USER),
            "sender as text": event(5, timestamp=stamp, sender_id=str(USER)),
            "channel message": event(5, timestamp=stamp, type="stream", subject="topic"),
            "group direct message": event(5, timestamp=stamp, display_recipient=others),
            "other conversation": event(
                5, timestamp=stamp, display_recipient=[{"id": OTHER}, {"id": BOT_USER}]
            ),
            "message to self": event(5, timestamp=stamp, display_recipient=[{"id": USER}]),
            "person listed twice": event(5, timestamp=stamp, display_recipient=pair + pair[1:]),
            "bot listed twice": event(5, timestamp=stamp, display_recipient=pair + pair[:1]),
            "bot alone twice": event(
                5, timestamp=stamp, display_recipient=[{"id": BOT_USER}, {"id": BOT_USER}]
            ),
            "recipient as text": event(5, timestamp=stamp, display_recipient=[{"id": "8"}, {"id": 42}]),
            "recipients as text": event(5, timestamp=stamp, display_recipient="general"),
            "topic": event(5, timestamp=stamp, subject="general chat"),
            "me message": event(5, "/me waves", timestamp=stamp, is_me_message=True),
            "no me flag": {**event(5), "message": {k: v for k, v in message().items() if k != "is_me_message"}},
            "widget": event(5, "/poll Lunch?", timestamp=stamp, submessages=[{"id": 1}]),
            "rendered content": event(5, "<p>x</p>", timestamp=stamp, content_type="text/html"),
            "edited": event(5, timestamp=stamp, last_edit_timestamp=stamp),
            "edit history": event(5, timestamp=stamp, edit_history=[]),
            "moved": event(5, timestamp=stamp, last_moved_timestamp=stamp),
            "update event": {**event(5, timestamp=stamp), "type": "update_message"},
            "heartbeat": {"type": "heartbeat", "id": 5},
            "no message": {"type": "message", "id": 5, "flags": []},
            "not a dict": [event(5, timestamp=stamp)],
            "bad id": event(5, timestamp=stamp, message_id="101"),
            "uploaded file": event(5, "[a.pdf](/user_uploads/2/ab/a.pdf)", timestamp=stamp),
            "quote and reply": event(
                5, '@_**Ana|9** [said](https://x.test):\n```quote\nhi\n```\nWhat now?', timestamp=stamp
            ),
            "quoted tilde": event(5, "~~~quoted\nhi\n~~~", timestamp=stamp),
            "quote in braces": event(5, "``` {.quote}\nhi\n```", timestamp=stamp),
            "quote with header": event(5, "````QUOTE header\nhi\n````", timestamp=stamp),
            "indented quote": event(5, "Look:\n  ```quote\nhi\n  ```", timestamp=stamp),
            "tab-indented quote": event(5, "\t~~~ quoted\nhi\n~~~", timestamp=stamp),
            # Zulip drops U+0002 and U+0003 and reads CR as a line break and a tab as spaces.
            "quote split by U+0002": event(5, "Look:\n``" + chr(2) + "`quote\nhi\n```", timestamp=stamp),
            "quote after a CR": event(5, "Look:\r```quote\nhi\n```", timestamp=stamp),
            "tab before quote": event(5, "```\tquote\nhi\n```", timestamp=stamp),
            "upload split by U+0003": event(
                5, "[a.pdf](/user_" + chr(3) + "uploads/2/ab/a.pdf)", timestamp=stamp
            ),
            "own reply": event(5, "[Branespace] done", timestamp=stamp),
            "empty": event(5, "   ", timestamp=stamp),
            "nul": event(5, "a\0b", timestamp=stamp),
            "oversized": event(5, chr(0xE9) * 8_193, timestamp=stamp),
            "lone surrogate": event(5, "a" + chr(0xD800), timestamp=stamp),
            "no text": event(5, None, timestamp=stamp),
        }
        for name, value in cases.items():
            with self.subTest(name), self.assertRaises(InvalidEvidence):
                self.admit(value)

    def test_only_messages_from_the_live_tail_and_inside_the_window(self):
        live_at = now = datetime(2026, 12, 6, 12, 0, 0, 500_000, UTC)
        second = int(now.timestamp())  # 12:00:00, as Zulip floors message times.
        admitted = self.admit(event(5, timestamp=second + 1), live_at=live_at, now=now)
        self.assertEqual(admitted.text, "Hello")
        with self.assertRaises(InvalidEvidence):  # 12:00:00 may precede Core's start.
            self.admit(event(5, timestamp=second), live_at=live_at, now=now)
        early = now - timedelta(seconds=200)
        for offset in (-99, 30):
            with self.subTest(offset=offset):
                value = event(5, timestamp=int(now.timestamp()) + offset)
                self.assertEqual(self.admit(value, live_at=early, now=now).text, "Hello")
        for offset in (-101, 31):
            with self.subTest(offset=offset), self.assertRaises(InvalidEvidence):
                value = event(5, timestamp=int(now.timestamp()) + offset)
                self.admit(value, live_at=early, now=now)
        with self.assertRaises(InvalidEvidence):
            self.admit(event(5, timestamp=second + 1), live_at=datetime(2026, 12, 6), now=now)


class OutgoingTests(unittest.TestCase):
    def test_host_text_is_one_literal_plain_text_code_block(self):
        text = "[Branespace] *bold* @**all** <b>[link](https://evil.test)</b> :smile:"
        self.assertEqual(outgoing_message(text), "```text\n" + text + "\n```")

    def test_the_fence_is_longer_than_any_backtick_run_in_the_text(self):
        for text, fence in (
            ("[Branespace] ``` x", "````"),
            ("[Branespace] a\n`````\nb", "``````"),
            ("[Branespace] `code`", "```"),
            ("[Branespace] ```quote\nx\n```", "````"),
            ("[Branespace] a\t`\t`\t`\n  ```  ", "````"),
        ):
            with self.subTest(text=text):
                message_text = outgoing_message(text)
                self.assertEqual(message_text, fence + "text\n" + text + "\n" + fence)
                self.assertTrue(closes_only_at_its_last_line(message_text))

    def test_characters_zulip_drops_are_refused_and_carriage_returns_become_lf(self):
        # As Zulip reads them, these end a three-backtick block early: backticks
        # joined once U+0002 or U+0003 is dropped, and a fence a CR moves to its own line.
        for text in ("`" + chr(2) + "`" + chr(2) + "`", "``" + chr(3) + "`", "a\r```"):
            with self.subTest(text=ascii(text)):
                self.assertFalse(closes_only_at_its_last_line("```text\n" + text + "\n```"))
        for code in [*range(0, 9), 11, 12, *range(14, 32)]:
            with self.subTest(code=code), self.assertRaises(InvalidEvidence):
                outgoing_message("[Branespace] `" + chr(code) + "`" + chr(code) + "`")
        # Zulip shows CR LF and CR as line breaks; Core may split a reply between them.
        self.assertEqual(
            outgoing_message("[Branespace] a\r\nb\rc\r"), "```text\n[Branespace] a\nb\nc\n\n```"
        )
        self.assertEqual(outgoing_message("\n" + "`" * 3 + "\r"), "````text\n\n```\n\n````")
        for allowed in ("\t", "\n", chr(0x7F), chr(0x85), chr(0x2028)):
            with self.subTest(allowed=ascii(allowed)):
                built = outgoing_message("[Branespace] `" + allowed + "`" + allowed + "`")
                self.assertTrue(closes_only_at_its_last_line(built))

    def test_no_accepted_reply_ends_its_block_early(self):
        pieces = ("`", "``", "```", "~~~", " ", "\t", "\n", chr(2), chr(3), "\r", "a")
        generator = random.Random(20261206)
        accepted = 0
        for _ in range(4000):
            text = "[Branespace] " + "".join(generator.choices(pieces, k=generator.randint(1, 9)))
            try:
                built = outgoing_message(text)
            except InvalidEvidence:
                continue
            accepted += 1
            self.assertTrue(closes_only_at_its_last_line(built), ascii(text))
        self.assertGreater(accepted, 500)

    def test_the_limit_counts_code_points_and_refuses_instead_of_truncating(self):
        room = MAX_MESSAGE_CHARACTERS - len("```text\n\n```")
        self.assertEqual(len(outgoing_message("x" * room)), MAX_MESSAGE_CHARACTERS)
        self.assertEqual(len(outgoing_message(EMOJI * room)), MAX_MESSAGE_CHARACTERS)
        # Counted after CR LF became LF, as Zulip counts what it receives.
        self.assertEqual(len(outgoing_message("x" * (room - 1) + "\r\n")), MAX_MESSAGE_CHARACTERS)
        for text in ("x" * (room + 1), EMOJI * (room + 1), "", "a\0b", "a" + chr(0xDFFF), None):
            with self.subTest(text=ascii(text)[:20]), self.assertRaises(InvalidEvidence):
                outgoing_message(text)


class LabelTests(unittest.TestCase):
    def test_labels_name_the_owner_and_an_organization_unique_identifier(self):
        self.assertEqual(owner_label(user(), USER), "Ivan Fixture (ivan@zulip.example.test) - Zulip")
        mimic = user(full_name="Ivan (admin) " + chr(0x202E) + "x\n", email="user8@zulip.example.test")
        self.assertEqual(owner_label(mimic, USER), "Ivan admin x (user8@zulip.example.test) - Zulip")
        self.assertEqual(owner_label(user(email="no address"), USER), "Ivan Fixture (user 8) - Zulip")
        self.assertEqual(owner_label(user(full_name=""), USER), "Zulip user (ivan@zulip.example.test) - Zulip")
        long = owner_label(user(full_name="A" * 300), USER)
        self.assertEqual(len(long), len(" (ivan@zulip.example.test) - Zulip") + 64)

    def test_only_an_active_person_is_listed(self):
        for value in (
            user(is_bot=True),
            user(is_bot=None),
            user(is_active=False),
            user(is_active=None),
            user(is_imported_stub=True),
            user(is_deleted=True),
            user(user_id=OTHER),
            user(user_id=str(USER)),
            None,
        ):
            with self.subTest(value=str(value)[:60]), self.assertRaises(InvalidEvidence):
                owner_label(value, USER)


if __name__ == "__main__":
    unittest.main()
