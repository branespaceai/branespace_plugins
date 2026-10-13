"""transcript (6.10) and its downloader (section 7): hosts, addresses, redirects, bounds, parser."""

from __future__ import annotations

import hashlib
import json
import ssl
from unittest import mock

from tests.fakes import (
    FAKE_ACCESS,
    FILE_ID,
    OTHER,
    READ_A,
    SESSION,
    WALL,
    FakeClock,
    FakeNetwork,
    FakeResolver,
    FakeResponse,
    Phase,
    ScriptTestCase,
    Turn,
    recording_file,
    reply,
    session_raw,
    token,
    tree_state,
    user,
    vtt,
)

ARGV = ["transcript", "--session=" + SESSION, "--file=" + FILE_ID]
URL = "https://us06web.zoom.us/rec/download/fake-" + FILE_ID
MIB = 1024 * 1024
TRANSCRIPT_KEYS = [
    "cues",
    "download",
    "file",
    "notice",
    "parse_truncated",
    "session",
    "skipped_blocks",
]
TRANSCRIPT_KEYS = sorted(TRANSCRIPT_KEYS + ["total_cues", "window"])


def text_reply(body, **headers):
    return FakeResponse(200, body, dict({"Content-Type": "text/vtt"}, **headers))


def moved(location, status=302, **headers):
    return FakeResponse(
        status,
        b"<html>moved</html>",
        dict({"Location": location}, **headers) if location else headers,
    )


def with_url(url, **fields):
    return session_raw(files=[recording_file(download_url=url, **fields)])


class TranscriptTests(ScriptTestCase):
    def transcript(self, *downloads, first=None, again=None, argv=ARGV, **hooks):
        first = session_raw() if first is None else first
        steps = (token(), user(), reply(first)) + downloads
        steps += (reply(first if again is None else again),) if again is not False else ()
        return self.run_rest(argv, *steps, **hooks)

    def test_one_window_of_a_transcript(self):
        body = vtt(3)
        code, envelope, network, text = self.transcript(text_reply(body))
        self.assertEqual(code, 0, text)
        hosts = [(r["host"], r.get("method"), r.get("target")) for r in network.requests]
        self.assertEqual(
            hosts[2],
            ("api.zoom.us", "GET", "/v2/meetings/%252FajXp112QmuoKj4854875%253D%253D/recordings"),
        )
        self.assertEqual(hosts[3], ("us06web.zoom.us", "GET", "/rec/download/fake-" + FILE_ID))
        self.assertEqual(hosts[4], hosts[2], "the metadata is read again after the download")
        download = network.requests[3]
        self.assertEqual(
            download["headers"],
            {
                "Accept-Encoding": "identity",
                "User-Agent": "branespace-skill-zoom/0.1.0",
                "Authorization": "Bearer " + FAKE_ACCESS,
            },
        )
        self.assertEqual(download["address"], "8.8.8.8")
        data = envelope["data"]
        self.assertEqual(sorted(data), TRANSCRIPT_KEYS)
        self.assertEqual(
            sorted(data["session"]), ["cut", "meeting_id", "redacted", "topic", "uuid"]
        )
        self.assertEqual(
            data["file"],
            {
                "id": FILE_ID,
                "bytes": len(body),
                "sha256": hashlib.sha256(body).hexdigest(),
                "metadata_size": 4096,
                "size_matches": False,
            },
        )
        self.assertEqual(data["download"], {"hosts": ["us06web.zoom.us"], "redirects": 0})
        self.assertEqual(
            data["cues"][0],
            {
                "n": 1,
                "start": "00:00:01.000",
                "end": "00:00:01.500",
                "text": "Speaker 1: line 1.",
                "cut": False,
                "redacted": False,
            },
        )
        self.assertEqual(
            (data["window"], data["total_cues"], data["skipped_blocks"], data["parse_truncated"]),
            ({"first": 1, "last": 3}, 3, 0, False),
        )
        self.assertTrue(data["notice"].startswith("Cue text may begin with a speaker label"))
        self.assertEqual(
            (envelope["next"], envelope["next_status"], envelope["untrusted"]), (None, "none", True)
        )
        self.assertEqual(
            envelope["calls"][3],
            {"endpoint": "GET download", "host": "us06web.zoom.us", "status": 200},
        )
        self.assertNotIn("/rec/", text)
        self.assertEqual(
            self.transcript(text_reply(body), first=with_url(URL, file_size=len(body)))[1]["data"][
                "file"
            ]["size_matches"],
            True,
        )

    def test_nothing_is_written_in_the_turn_or_anywhere(self):
        turn = Turn(self.temp)
        before = tree_state(turn.root)
        result = self.transcript(text_reply(vtt(5)), cwd=str(turn.work))
        self.assertEqual(result[0], 0)
        self.assertEqual(tree_state(turn.root), before)
        self.assertEqual(list(turn.work.iterdir()) + list((turn.root / "outputs").iterdir()), [])

    def test_the_first_hop_rule(self):
        for url in (
            "https://hawaii.zoom.us/rec/x",
            "https://US06WEB.zoom.us/rec/x",
            "https://us06web.zoom.us:443/rec/download/a?x=1",
        ):
            self.assertEqual(self.transcript(text_reply(vtt(1)), first=with_url(url))[0], 0, url)
        for url, host in (
            ("https://zoom.us/rec/x", "zoom.us"),
            ("https://a.b.zoom.us/rec/x", "a.b.zoom.us"),
            ("https://zoom.us.example.com/rec/x", "zoom.us.example.com"),
            ("https://us06web.zoom.us.evil.example/rec/x", "us06web.zoom.us.evil.example"),
            ("https://us06web.zoom.usx/rec/x", "us06web.zoom.usx"),
            ("https://evilzoom.us/rec/x", "evilzoom.us"),
            ("http://us06web.zoom.us/rec/x", "us06web.zoom.us"),
            ("https://us06web.zoom.us:8443/rec/x", "us06web.zoom.us"),
            ("https://user:pw@us06web.zoom.us/rec/x", "us06web.zoom.us"),
            ("https://us06web.zoom.us/x/rec/y", "us06web.zoom.us"),
            ("https://us06web.zoom.us/rec/x?access_token=abc", "us06web.zoom.us"),
            ("https://us06web.zoom.us/rec/x?ZAK=abc", "us06web.zoom.us"),
            ("https://us06web.zoom.us/rec/x?token=abc", "us06web.zoom.us"),
            ("https://us06web.zoom.us/rec/x#part", "us06web.zoom.us"),
            ("https://us06web.zoom.us/rec/a b", None),
            ("https://us06web.zoom.us\\@example.com/rec/x", None),
            ("ftp://us06web.zoom.us/rec/x", "us06web.zoom.us"),
        ):
            resolver = FakeResolver()
            result = self.transcript(first=with_url(url), again=False, resolver=resolver)
            self.assertError(result, "download_refused", 9)
            self.assertEqual(result[1]["error"].get("host"), host, url)
            self.assertEqual(len(result[2].requests), 3, "no connection to a refused host")
            self.assertEqual(resolver.asked, [], "a refused host is not even resolved")

    def test_redirects(self):
        for location, host in (
            ("/rec/elsewhere", "us06web.zoom.us"),
            ("https://us06web.zoom.us/rec/other", "us06web.zoom.us"),
            ("https://eu01web.zoom.us/any/path", "eu01web.zoom.us"),
            ("https://ssrweb.zoom.us/file", "ssrweb.zoom.us"),
        ):
            code, envelope, network, text = self.transcript(moved(location), text_reply(vtt(2)))
            self.assertEqual(code, 0, text)
            self.assertEqual(network.requests[4]["host"], host)
            self.assertEqual(
                network.requests[4]["headers"]["Authorization"], "Bearer " + FAKE_ACCESS
            )
            self.assertEqual(
                envelope["data"]["download"], {"hosts": ["us06web.zoom.us", host], "redirects": 1}
            )
        for location, host in (
            ("https://devforum.zoom.us/t/1", "devforum.zoom.us"),
            ("https://example.com/file.vtt", "example.com"),
            ("http://us06web.zoom.us/rec/x", "us06web.zoom.us"),
            ("https://ssrweb.zoom.us.example.com/x", "ssrweb.zoom.us.example.com"),
            ("https://eu01web.zoom.us.evil.example/x", "eu01web.zoom.us.evil.example"),
            ("https://xeu01web.zoom.us/x", "xeu01web.zoom.us"),
            ("https://us06web.zoom.us/rec/x?access_token=" + FAKE_ACCESS, "us06web.zoom.us"),
        ):
            resolver = FakeResolver()
            result = self.transcript(moved(location), again=False, resolver=resolver)
            self.assertError(result, "download_refused", 9)
            self.assertEqual(result[1]["error"]["host"], host)
            self.assertEqual([r["host"] for r in result[2].requests][3:], ["us06web.zoom.us"])
            self.assertEqual(resolver.asked, ["us06web.zoom.us"], "the refused hop is not resolved")
        chain = [moved(f"/rec/{n}") for n in range(4)]
        result = self.transcript(*chain, again=False)
        self.assertError(result, "download_failed", 9)
        self.assertEqual(len(result[2].requests), 7, "at most 4 download requests")
        self.assertEqual(
            self.transcript(*chain[:3], text_reply(vtt(1)))[0], 0, "three redirects pass"
        )
        for response in (
            moved(None),
            FakeResponse(302, b"", [("Location", "/rec/a"), ("Location", "/rec/b")]),
        ):
            result = self.transcript(response, again=False)
            self.assertError(result, "download_failed", 9)
            self.assertEqual(result[1]["error"]["http_status"], 302)

    def test_other_statuses_and_transport_failures(self):
        for status in (401, 403, 404, 500):
            result = self.transcript(
                FakeResponse(status, b"<html>No Permission.</html>", {"Content-Type": "text/html"}),
                again=False,
            )
            self.assertError(result, "download_failed", 9)
            self.assertEqual(
                (result[1]["error"]["http_status"], result[1]["error"]["host"]),
                (status, "us06web.zoom.us"),
            )
        result = self.transcript(Phase("connect", OSError("refused")), again=False)
        self.assertError(result, "download_failed", 9)
        self.assertEqual(result[1]["error"], dict(result[1]["error"], host="us06web.zoom.us"))
        self.assertError(
            self.transcript(Phase("connect", ssl.SSLCertVerificationError("bad")), again=False),
            "tls_failed",
            8,
        )
        self.assertError(
            self.transcript(Phase("getresponse", TimeoutError("slow")), again=False),
            "download_failed",
            9,
        )

    def test_addresses_must_all_be_public(self):
        special = (
            "127.0.0.1",
            "10.1.2.3",
            "172.16.0.1",
            "192.168.1.1",
            "169.254.1.1",
            "100.64.0.1",
            "192.88.99.1",
            "224.0.0.1",
            "239.255.255.250",
            "0.0.0.0",
            "240.0.0.1",
            "255.255.255.255",
            "192.0.2.1",
            "::1",
            "::",
            "fe80::1",
            "fc00::1",
            "ff0e::1",
            "::ffff:8.8.8.8",
            "2002:808:808::1",
            "2001:0:4136:e378::1",
            "64:ff9b::808:808",
            "64:ff9b:1::1",
            "2001:db8::1",
            "100::1",
        )
        for address in special:
            resolver = FakeResolver({"us06web.zoom.us": [address]})
            result = self.transcript(resolver=resolver, again=False)
            self.assertError(result, "download_refused", 9)
            self.assertEqual(len(result[2].requests), 3, address)
        for answers in (
            [],
            ["8.8.8.8", "10.0.0.1"],
            [f"8.8.8.{n}" for n in range(33)],
            OSError("no name"),
            ["not an address"],
        ):
            result = self.transcript(
                resolver=FakeResolver({"us06web.zoom.us": answers}), again=False
            )
            self.assertError(result, "download_refused", 9)
        resolver = FakeResolver({"us06web.zoom.us": ["8.8.4.4", "2606:4700::1111", "1.1.1.1"]})
        code, envelope, network, text = self.transcript(text_reply(vtt(1)), resolver=resolver)
        self.assertEqual(
            (code, network.requests[3]["address"]),
            (0, "1.1.1.1"),
            "the first checked address in sorted order",
        )
        self.assertEqual(resolver.asked, ["us06web.zoom.us"])
        resolver = FakeResolver({"us06web.zoom.us": [f"8.8.8.{n}" for n in range(32)]})
        self.assertEqual(self.transcript(text_reply(vtt(1)), resolver=resolver)[0], 0)

    def test_the_pinned_connection_uses_the_checked_address(self):
        fetch = self.rest.module(self.rest.FETCH_SPEC)
        link = fetch.PinnedHTTPS("us06web.zoom.us", 25, "8.8.8.8")
        self.assertEqual(link._context.minimum_version, ssl.TLSVersion.TLSv1_2)
        weak = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        weak.minimum_version = ssl.TLSVersion.MINIMUM_SUPPORTED
        with mock.patch.object(ssl, "create_default_context", return_value=weak):
            pinned = fetch.PinnedHTTPS("us06web.zoom.us", 25, "8.8.8.8")
        self.assertEqual(pinned._context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertTrue(link._context.check_hostname)
        raw = mock.Mock()
        connect = mock.patch.object(fetch.socket, "create_connection", return_value=raw)
        tls = mock.patch.object(link._context, "wrap_socket", return_value="tls")
        with connect as create, tls as wrap:
            link.connect()
        create.assert_called_once_with(("8.8.8.8", 443), 25)
        wrap.assert_called_once_with(raw, server_hostname="us06web.zoom.us")
        self.assertEqual(link.sock, "tls")
        failing = fetch.PinnedHTTPS("us06web.zoom.us", 25, "8.8.8.8")
        connect = mock.patch.object(fetch.socket, "create_connection", return_value=raw)
        tls = mock.patch.object(failing._context, "wrap_socket", side_effect=ssl.SSLError("x"))
        with connect, tls, self.assertRaises(ssl.SSLError):
            failing.connect()
        raw.close.assert_called_once_with()

    def test_the_final_reply(self):
        html = text_reply(
            b"<html>Only the host can download</html>",
            **{"Content-Type": "text/html; charset=UTF-8"},
        )
        result = self.transcript(html, again=False)
        self.assertError(result, "download_html", 9)
        self.assertEqual(result[1]["error"]["host"], "us06web.zoom.us")
        self.assertError(self.transcript(text_reply(b"<html>not vtt</html>")), "vtt_invalid", 9)
        self.assertError(self.transcript(text_reply(b"WEBVTTX\n\n")), "vtt_invalid", 9)
        big = text_reply(b"WEBVTT\n", **{"Content-Length": str(5 * MIB + 1)})
        result = self.transcript(big, again=False)
        self.assertError(result, "file_too_large", 9)
        self.assertEqual(big.reads, 0, "refused unread")
        stream = b"WEBVTT\n\n" + b"x" * (5 * MIB - 7)
        self.assertError(self.transcript(text_reply(stream), again=False), "download_failed", 9)
        exact = b"WEBVTT\n\n" + b"x" * (5 * MIB - 8)
        self.assertEqual(self.transcript(text_reply(exact))[0], 0, "exactly 5 MiB passes")
        self.assertError(
            self.transcript(text_reply(vtt(2), **{"Content-Length": "9999"}), again=False),
            "download_failed",
            9,
        )
        self.assertError(
            self.transcript(text_reply(vtt(2), **{"Content-Encoding": "gzip"}), again=False),
            "download_failed",
            9,
        )
        self.assertError(
            self.transcript(text_reply(vtt(2), **{"Content-Length": "1e3"}), again=False),
            "download_failed",
            9,
        )

    def test_the_metadata_checks_before_and_after(self):
        for files, code in (
            ([], "file_not_found"),
            ([recording_file(), recording_file()], "file_not_found"),
            ([recording_file(kind="MP4", extension="MP4")], "file_not_transcript"),
            ([recording_file(kind="CHAT", extension="TXT")], "file_not_transcript"),
            ([recording_file(kind="TRANSCRIPT", extension="TXT")], "file_not_transcript"),
            ([recording_file(status="processing")], "file_not_ready"),
            ([recording_file(download_url="")], "file_unavailable"),
            ([recording_file(download_url=None)], "file_unavailable"),
            ([recording_file(file_size=5 * MIB + 1)], "file_too_large"),
            ([recording_file(file_size="big")], "bad_response"),
        ):
            result = self.transcript(first=session_raw(files=files), again=False)
            self.assertError(result, code)
            self.assertEqual(len(result[2].requests), 3, code)
        for change in (
            {"file_size": 4097},
            {"status": "processing"},
            {"recording_end": "2026-09-20T10:31:00Z"},
        ):
            again = session_raw(files=[recording_file(**change)])
            result = self.transcript(text_reply(vtt(2)), again=again)
            self.assertError(
                result,
                "source_changed" if change != {"status": "processing"} else "file_not_ready",
                2 if change != {"status": "processing"} else 9,
            )
        result = self.transcript(text_reply(vtt(2)), again=session_raw(files=[]))
        self.assertError(result, "file_not_found", 6)
        self.assertError(
            self.transcript(first=session_raw(host_id=OTHER), again=False), "outside_host", 6
        )

    def test_scrubbed_cues_and_windows(self):
        text = "Speaker {n}: join https://us06web.zoom.us/j/1?pwd=SECRET{n} or dial *123456#"
        code, envelope, network, out = self.transcript(text_reply(vtt(2, text=text)))
        cue = envelope["data"]["cues"][0]
        self.assertEqual(
            (cue["text"], cue["redacted"]),
            ("Speaker 1: join [zoom address removed] or dial *[removed]#", True),
        )
        self.assertNotIn("SECRET", out)
        split = "x" * 1980 + " 89999999999.654321@zoomcrc.com"
        code, envelope, network, out = self.transcript(text_reply(vtt(1, text=split)))
        cue = envelope["data"]["cues"][0]
        self.assertEqual(
            (cue["text"][1980:], cue["cut"], cue["redacted"]), (" [zoom address remov", True, True)
        )
        self.assertNotIn("89999999999", out)
        topic = "Sync https://us06web.zoom.us/j/81234567890?pwd=AbC1 now"
        first = session_raw(topic=topic)
        session = self.transcript(text_reply(vtt(1)), first=first)[1]["data"]["session"]
        self.assertEqual(
            (session["topic"], session["redacted"]), ("Sync [zoom address removed] now", ["topic"])
        )
        body = vtt(250)
        code, envelope, network, out = self.transcript(text_reply(body))
        self.assertEqual(
            (len(envelope["data"]["cues"]), envelope["data"]["window"], envelope["next_status"]),
            (200, {"first": 1, "last": 200}, "more"),
        )
        self.assertRegex(envelope["next"], r"^transcript-w\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]{22}$")
        later = self.run_rest(
            ["transcript", "--next=" + envelope["next"]],
            token(),
            user(),
            reply(session_raw()),
            text_reply(body),
            reply(session_raw()),
            wall=lambda: WALL + 600,
        )
        self.assertEqual(
            (later[0], later[1]["data"]["window"], later[1]["next"], later[1]["next_status"]),
            (0, {"first": 201, "last": 250}, None, "none"),
        )
        self.assertEqual(later[2].requests[3]["target"], "/rec/download/fake-" + FILE_ID)
        changed = self.run_rest(
            ["transcript", "--next=" + envelope["next"]],
            token(),
            user(),
            reply(session_raw()),
            text_reply(vtt(251)),
            reply(session_raw()),
        )
        self.assertError(changed, "source_changed", 2)
        self.assertError(
            self.run_rest(["transcript", "--next=" + envelope["next"]], wall=lambda: WALL + 721),
            "next_expired",
            2,
        )
        self.write_file("read.json", dict(READ_A, user_id=OTHER))
        self.assertError(
            self.run_rest(
                ["transcript", "--next=" + envelope["next"]], token(), user(identifier=OTHER)
            ),
            "next_invalid",
            2,
        )

    def test_cue_ranges_and_the_budget(self):
        body = vtt(250)
        argv = ARGV + ["--cues=5-7"]
        code, envelope, network, out = self.transcript(text_reply(body), argv=argv)
        self.assertEqual(
            ([c["n"] for c in envelope["data"]["cues"]], envelope["next_status"]),
            ([5, 6, 7], "more"),
        )
        argv = ARGV + ["--cues=300-310"]
        code, envelope, network, out = self.transcript(text_reply(body), argv=argv)
        self.assertEqual(
            (envelope["data"]["cues"], envelope["data"]["window"], envelope["next"]),
            ([], {"first": None, "last": None}, None),
        )
        wide = vtt(200, text="{n} " + chr(0x4E2D) * 1990)
        code, envelope, network, out = self.transcript(text_reply(wide))
        printed = len(envelope["data"]["cues"])
        self.assertTrue(0 < printed < 200)
        self.assertEqual(envelope["next_status"], "budget")
        self.assertLess(len(out), 65536)
        self.assertEqual(json.loads(out.splitlines()[-1])["data"]["window"]["last"], printed)

    def test_too_little_time_for_a_hop(self):
        clock = FakeClock()

        def slow(entry):
            if entry.get("target", "").endswith("/recordings"):
                clock.now += 61.0

        network = FakeNetwork(token(), user(), reply(session_raw()), hooks={"request": slow})
        result = self.run_rest(ARGV, network=network, clock=clock)
        self.assertError(result, "deadline_exceeded", 8)
        self.assertEqual(len(network.requests), 3)


class ParserTests(ScriptTestCase):
    def parse(self, text, encoding="utf-8"):
        return self.rest.MODEL.parse_vtt(text.encode(encoding) if isinstance(text, str) else text)

    def test_headers_line_endings_and_skipped_blocks(self):
        cue = "1\n00:00:01.000 --> 00:00:02.000 align:start\nHello\n"
        self.assertEqual(self.parse("WEBVTT\n\n" + cue)["cues"], [(1000, 2000, "Hello")])
        self.assertEqual(
            self.parse(chr(0xFEFF) + "WEBVTT - title\n\n" + cue)["cues"][0][2], "Hello"
        )
        self.assertEqual(
            self.parse(("WEBVTT\n\n" + cue).replace("\n", "\r\n"))["cues"][0][2], "Hello"
        )
        self.assertEqual(
            self.parse(("WEBVTT\n\n" + cue).replace("\n", "\r"))["cues"][0][2], "Hello"
        )
        blocks = "WEBVTT\n\nNOTE a note\n\nSTYLE\n::cue {}\n\nREGION\nid:x\n\n" + cue
        parsed = self.parse(blocks)
        self.assertEqual((len(parsed["cues"]), parsed["skipped"]), (1, 0))
        for bad in ("WEBVTTX\n\n" + cue, "<html>", "", "webvtt\n\n" + cue, "\n" + "WEBVTT\n"):
            with self.assertRaises(ValueError):
                self.parse(bad)
        for raw in (
            b"WEBVTT\n\n1\n00:00:01.000 --> 00:00:02.000\nHi\0there\n",
            b"WEBVTT\n\n\xff\xfe\n",
            b"WEBVTT\n" + b"x" * (5 * 1024 * 1024),
        ):
            with self.assertRaises(ValueError):
                self.parse(raw)

    def test_cues_identifiers_and_bounds(self):
        timing = "00:00:01.000 --> 00:00:02.000"
        cases = (
            ("00:00:02.000 --> 00:00:01.000\nreversed", 0, 1),
            ("00:00:01.000 -> 00:00:02.000\nmalformed", 0, 1),
            ("00:61:01.000 --> 00:62:02.000\nminutes", 0, 1),
            ("x" * 200 + "\n" + timing + "\nid ok", 1, 0),
            ("x" * 201 + "\n" + timing + "\nid too long", 0, 1),
            (timing + "\n" + "\n".join(["l"] * 20), 1, 0),
            (timing + "\n" + "\n".join(["l"] * 21), 0, 1),
            ("123:59:59.999 --> 124:00:00.000\nlong hours", 1, 0),
            ("1234:00:00.000 --> 1234:00:01.000\ntoo many digits", 0, 1),
            ("only an identifier", 0, 1),
        )
        for block, cues, skipped in cases:
            parsed = self.parse("WEBVTT\n\n" + block + "\n")
            self.assertEqual((len(parsed["cues"]), parsed["skipped"]), (cues, skipped), block[:40])
        long = self.parse("WEBVTT\n\n" + timing + "\n" + "y" * 2001 + "\n")["cues"][0]
        self.assertEqual(len(long[2]), 2001, "kept whole; the printed row cuts it")
        row = self.rest.MODEL.cue_row(1, long)
        self.assertEqual((len(row["text"]), row["cut"], row["redacted"]), (2000, True, False))
        literal = self.parse("WEBVTT\n\n" + timing + "\n<b>bold</b> &amp; <v Ann>hi\n")["cues"][0][
            2
        ]
        self.assertEqual(literal, "<b>bold</b> &amp; <v Ann>hi")

    def test_cue_and_block_counts(self):
        many = "WEBVTT\n\n" + "".join("00:00:01.000 --> 00:00:02.000\nc\n\n" for _ in range(20001))
        parsed = self.parse(many)
        self.assertEqual((len(parsed["cues"]), parsed["truncated"]), (20000, True))
        exact = self.parse(
            "WEBVTT\n\n" + "".join("00:00:01.000 --> 00:00:02.000\nc\n\n" for _ in range(20000))
        )
        self.assertEqual((len(exact["cues"]), exact["truncated"]), (20000, False))
        blocks = self.parse("WEBVTT\n\n" + "".join("NOTE\n\n" for _ in range(40001)))
        self.assertTrue(blocks["truncated"])

    def test_printed_times_and_rows(self):
        row = self.rest.MODEL.cue_row(7, (3723004, 3724005, "Hi"))
        self.assertEqual(
            row,
            {
                "n": 7,
                "start": "01:02:03.004",
                "end": "01:02:04.005",
                "text": "Hi",
                "cut": False,
                "redacted": False,
            },
        )

    def test_cue_text_is_scrubbed_before_it_is_cut(self):
        row = self.rest.MODEL.cue_row
        for body, text in (
            ("x" * 1980 + " 81234567890.123456@zoomcrc.com", "x" * 1980 + " [zoom address remov"),
            ("x" * 1995 + "*123456#", "x" * 1995 + "*[rem"),
            ("x" * 1990 + " Passcode: 987654", "x" * 1990 + " Passcode:"),
        ):
            printed = row(1, (0, 1000, body))
            self.assertEqual(
                (printed["text"], printed["cut"], printed["redacted"]), (text, True, True)
            )
        self.assertEqual(row(2, (0, 1000, "*123456#"))["text"], "*[removed]#")
