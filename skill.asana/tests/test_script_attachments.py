"""attachment-text: the native-text checks, the fail-closed credential-free download, the
re-reads before and after it, and the bounded text preview."""

from __future__ import annotations

import json
import socket
import unittest
from unittest import mock

from tests.fakes import (
    ATTACHMENT,
    DOWNLOAD_HOST,
    DOWNLOAD_URL,
    FAKE_PAT,
    GLOBAL_ADDRESS,
    OTHER_HOST,
    SUBTASK,
    TASK,
    DownloadResponse,
    DownloadServer,
    ScriptTestCase,
    attachment_node,
    downloads,
    query,
    resolver,
    single,
    task_node,
)
from tests.support import FETCH, load_module

ARGV = ["attachment-text", "--task=" + TASK, "--attachment=" + ATTACHMENT]
TEXT = b"Meeting notes\nline two\n"


def before(**fields):
    """The two reads before the download: the task, then the attachment with its address."""
    fields = dict({"download_url": DOWNLOAD_URL}, **fields)
    return [single(task_node(full=True)), single(attachment_node(**fields))]


def after(task=None, attachment=None):
    return [single(task or task_node(full=True)), single(attachment or attachment_node())]


class AttachmentTextTests(ScriptTestCase):
    def read(self, *steps, server=None, **settings):
        server = server or DownloadServer(DownloadResponse(TEXT))
        hooks = downloads(server, **settings)
        return self.execute(ARGV, *steps, download=hooks), server, hooks

    def test_a_listed_host_is_fetched_once_without_the_token_and_both_sources_rechecked(self):
        (code, envelope, opener, text), server, hooks = self.read(*before(), *after())
        self.assertEqual(code, 0)
        data = envelope["data"]
        self.assertEqual(data["text"], TEXT.decode())
        self.assertEqual((data["download_host"], data["text_truncated"]), (DOWNLOAD_HOST, False))
        self.assertEqual(
            sorted(data), ["attachment", "download_host", "task", "text", "text_truncated"]
        )
        self.assertEqual(data["attachment"]["bytes"], len(TEXT))
        self.assertRegex(data["attachment"]["sha256"], r"\A[0-9a-f]{64}\Z")
        self.assertEqual(
            sorted(data["attachment"]), ["bytes", "created_at", "gid", "name", "sha256"]
        )
        (connection,) = server.connections
        self.assertEqual(
            (connection["host"], connection["address"], connection["method"]),
            (DOWNLOAD_HOST, GLOBAL_ADDRESS, "GET"),
        )
        self.assertEqual(connection["target"], "/a/b/notes.txt?sig=fake-signature-for-tests")
        self.assertEqual(
            connection["headers"],
            {"Accept-Encoding": "identity", "User-Agent": "branespace-skill-asana/0.2.0"},
        )
        self.assertTrue(connection["closed"])
        self.assertNotIn(FAKE_PAT, json.dumps(connection))
        self.assertEqual(hooks["resolver"].seen, [(DOWNLOAD_HOST, 443, socket.SOCK_STREAM)])
        fields = [dict(query(request))["opt_fields"] for request in opener.requests]
        m = self.model
        self.assertEqual(
            fields, [m.TASK_FIELDS, m.DOWNLOAD_FIELDS, m.TASK_FIELDS, m.ATTACHMENT_FIELDS]
        )
        self.assertEqual(
            [call["endpoint"] for call in envelope["calls"]],
            [
                "GET /tasks/{task}",
                "GET /attachments/{attachment}",
                "GET download",
                "GET /tasks/{task}",
                "GET /attachments/{attachment}",
            ],
        )
        self.assertNotIn("fake-signature", text)
        self.assertNotIn("/a/b/", text)

    def test_the_shipped_host_list_is_empty_so_every_download_is_refused_by_name(self):
        fetch = load_module(FETCH)
        self.assertEqual(fetch.DOWNLOAD_HOSTS, frozenset())
        self.assertIsInstance(fetch.DOWNLOAD_HOSTS, frozenset)
        server = DownloadServer()
        hooks = {"resolver": resolver(GLOBAL_ADDRESS), "connection": server.connection}
        code, envelope, opener, _ = self.execute(ARGV, *before(), download=hooks)
        self.assertError((code, envelope, opener, ""), "download_refused", 9)
        self.assertEqual(envelope["error"]["host"], DOWNLOAD_HOST)
        self.assertEqual(
            (server.connections, hooks["resolver"].seen, len(opener.requests)), ([], [], 2)
        )

    def test_an_unlisted_host_is_refused_before_any_lookup(self):
        # The host must be exactly a listed one: no suffix, prefix or look-alike passes.
        for host in (
            OTHER_HOST,
            "evil-" + DOWNLOAD_HOST,
            "x." + DOWNLOAD_HOST,
            DOWNLOAD_HOST + ".evil.test",
            DOWNLOAD_HOST[1:],
            DOWNLOAD_HOST + ".",
        ):
            url = "https://" + host + "/x.txt"
            (code, envelope, _, _), server, hooks = self.read(*before(download_url=url))
            self.assertEqual(
                (code, envelope["error"]["code"], envelope["error"]["host"]),
                (9, "download_refused", None if host.endswith(".") else host),
            )
            self.assertEqual((server.connections, hooks["resolver"].seen), ([], []), host)
        upper = "https://" + DOWNLOAD_HOST.upper() + "/x.txt"
        self.assertEqual(self.read(*before(download_url=upper), *after())[0][0], 0)

    def test_only_native_text_files_within_5_mib_with_an_address_are_read(self):
        for fields, code in (
            ({"host": "dropbox", "resource_subtype": "dropbox"}, "attachment_not_native"),
            ({"host": "gdrive", "resource_subtype": "gdrive"}, "attachment_not_native"),
            ({"created_at": None}, "attachment_not_native"),
            ({"name": "report.pdf"}, "attachment_not_text"),
            ({"name": "txt"}, "attachment_not_text"),
            ({"name": ".txt"}, "attachment_not_text"),
            ({"name": "notes.txt.exe"}, "attachment_not_text"),
            ({"size": 5 * 1024 * 1024 + 1}, "attachment_too_large"),
            ({"download_url": None}, "attachment_unavailable"),
            ({"download_url": ""}, "attachment_unavailable"),
            ({"download_url": 7}, "attachment_unavailable"),
        ):
            (exit_code, envelope, opener, _), server, _ = self.read(*before(**fields))
            self.assertEqual((exit_code, envelope["error"]["code"]), (9, code), fields)
            self.assertEqual((server.connections, len(opener.requests)), ([], 2))
        for name in ("NOTES.TXT", "data.Json", "a.md", "b.csv", "c.log"):
            (exit_code, _, _, _), _, _ = self.read(
                *before(name=name), *after(attachment=attachment_node(name=name))
            )
            self.assertEqual(exit_code, 0, name)
        exact = 5 * 1024 * 1024
        steps = (*before(size=exact), *after(attachment=attachment_node(size=exact)))
        self.assertEqual(self.read(*steps)[0][0], 0)

    def test_identity_parent_and_allowlist_checks_come_before_the_download(self):
        for steps, code in (
            ([single(task_node(SUBTASK, full=True))], "bad_response"),
            ([single(task_node(full=True, memberships=[]))], "outside_allowlist"),
            (
                [
                    single(task_node(full=True)),
                    single(attachment_node("1400000000000099", download_url=DOWNLOAD_URL)),
                ],
                "bad_response",
            ),
            (
                [
                    single(task_node(full=True)),
                    single(attachment_node(parent=SUBTASK, download_url=DOWNLOAD_URL)),
                ],
                "bad_response",
            ),
        ):
            (exit_code, envelope, _, _), server, _ = self.read(*steps)
            self.assertEqual(envelope["error"]["code"], code)
            self.assertEqual(server.connections, [])

    def test_a_change_after_the_download_discards_the_bytes(self):
        renamed = attachment_node(name="other.txt")
        edited = task_node(full=True, notes="Edited.")
        moved = task_node(
            full=True,
            memberships=[{"project": {"gid": "1200000000000002", "name": "P"}, "section": None}],
        )
        field = dict(task_node(full=True)["custom_fields"][0], display_value="Low")
        revalued = task_node(full=True, custom_fields=[field])
        for steps in (
            after(task=edited),
            after(attachment=renamed),
            after(task=moved),
            after(task=revalued),
        ):
            (code, envelope, _, text), _, _ = self.read(*before(), *steps)
            self.assertError((code, envelope, None, text), "source_changed", 2)
            self.assertNotIn("Meeting notes", text)
        for steps, code in (
            ([single(task_node(SUBTASK, full=True))], "bad_response"),
            (
                [single(task_node(full=True)), single(attachment_node("1400000000000099"))],
                "bad_response",
            ),
        ):
            (exit_code, envelope, _, text), _, _ = self.read(*before(), *steps)
            self.assertEqual(envelope["error"]["code"], code)
            self.assertNotIn("Meeting notes", text)

    def test_redirects_are_refused_with_the_location_host_and_never_followed(self):
        for location, host in (
            ("https://" + OTHER_HOST + "/next.txt", OTHER_HOST),
            ("/relative.txt", DOWNLOAD_HOST),
            ("https://user:pw" + "@Evil.Example.TEST:8443/x", "evil.example.test"),
            ("", DOWNLOAD_HOST),
        ):
            server = DownloadServer(DownloadResponse(status=302, headers={"Location": location}))
            (code, envelope, opener, text), _, _ = self.read(*before(), server=server)
            self.assertEqual(
                (code, envelope["error"]["code"], envelope["error"].get("host")),
                (9, "download_refused", host),
            )
            self.assertEqual((len(server.connections), len(opener.requests)), (1, 2))
            self.assertNotIn("pw@", text)

    def test_every_dns_answer_must_be_public_and_at_most_32(self):
        for addresses in (
            ("127.0.0.1",),
            ("10.0.0.5",),
            ("169.254.169.254",),
            (GLOBAL_ADDRESS, "192.168.1.2"),
            ("100.64.0.1",),
            ("192.0.2.1",),
            ("2001:db8::1",),
            ("::1",),
            ("fe80::1",),
            (),
        ):
            (code, envelope, _, _), server, _ = self.read(*before(), addresses=addresses)
            self.assertEqual((code, envelope["error"]["code"]), (9, "download_refused"), addresses)
            self.assertEqual(server.connections, [])
        (code, envelope, _, _), server, _ = self.read(*before(), addresses=(GLOBAL_ADDRESS,) * 33)
        self.assertEqual((envelope["error"]["code"], server.connections), ("download_refused", []))
        for addresses in ((GLOBAL_ADDRESS,) * 32, ("2606:4700:4700::1111",)):
            self.assertEqual(self.read(*before(), *after(), addresses=addresses)[0][0], 0)

    def test_address_shape_rules(self):
        for url in (
            "http://" + DOWNLOAD_HOST + "/x.txt",
            "https://" + DOWNLOAD_HOST + ":8443/x.txt",
            "https://user@" + DOWNLOAD_HOST + "/x.txt",
            "https://" + DOWNLOAD_HOST + "/x.txt#frag",
            "https://" + DOWNLOAD_HOST + "/x y.txt",
            "https://" + DOWNLOAD_HOST + "/x\\y.txt",
            "https://" + DOWNLOAD_HOST + "/x\x01.txt",
            "https://" + DOWNLOAD_HOST + "/" + "a" * 16384,
            "ftp://" + DOWNLOAD_HOST + "/x.txt",
            "https:///x.txt",
        ):
            (code, envelope, _, text), server, hooks = self.read(*before(download_url=url))
            self.assertEqual((code, envelope["error"]["code"]), (9, "download_refused"), url)
            self.assertEqual((server.connections, hooks["resolver"].seen), ([], []))
        explicit = "https://" + DOWNLOAD_HOST + ":443/x.txt"
        self.assertEqual(self.read(*before(download_url=explicit), *after())[0][0], 0)

    def test_status_encoding_and_size_caps(self):
        cap = 5 * 1024 * 1024
        for response, code in (
            (DownloadResponse(status=404), "download_failed"),
            (DownloadResponse(status=500), "download_failed"),
            (DownloadResponse(TEXT, headers={"Content-Encoding": "gzip"}), "download_refused"),
            (
                DownloadResponse(TEXT, headers={"Content-Length": str(cap + 1)}),
                "attachment_too_large",
            ),
            (DownloadResponse(TEXT, headers={"Content-Length": "x"}), "download_failed"),
            (DownloadResponse(b"a" * (cap + 1), chunk=65536), "attachment_too_large"),
            (OSError("reset"), "download_failed"),
        ):
            (exit_code, envelope, opener, _), _, _ = self.read(
                *before(), server=DownloadServer(response)
            )
            self.assertEqual((exit_code, envelope["error"]["code"]), (9, code), code)
            self.assertEqual(len(opener.requests), 2, "no re-read after a failed download")
        (_, envelope, _, _), _, _ = self.read(
            *before(), server=DownloadServer(DownloadResponse(status=404))
        )
        self.assertEqual(
            (envelope["error"]["http_status"], envelope["error"]["host"]), (404, DOWNLOAD_HOST)
        )
        exact = DownloadResponse(b"a" * cap, headers={"Content-Length": str(cap)}, chunk=65536)
        self.assertEqual(self.read(*before(), *after(), server=DownloadServer(exact))[0][0], 0)

    def test_the_preview_is_16000_bytes_decoded_with_replacement(self):
        body = "\u00e9".encode() * 9000 + b"\xff\xfe"
        (code, envelope, _, text), _, _ = self.read(
            *before(), *after(), server=DownloadServer(DownloadResponse(body))
        )
        self.assertEqual(code, 0)
        data = envelope["data"]
        self.assertTrue(data["text_truncated"])
        self.assertEqual(data["text"], body[:16000].decode("utf-8", errors="replace"))
        self.assertEqual(data["attachment"]["bytes"], len(body))
        (code, envelope, _, _), _, _ = self.read(
            *before(), *after(), server=DownloadServer(DownloadResponse(b"ok\xff"))
        )
        self.assertEqual(envelope["data"]["text"], "ok\ufffd")

    def test_a_preview_too_large_for_the_output_is_shortened_and_says_so(self):
        body = b"\x01" * 16000
        (code, envelope, _, text), _, _ = self.read(
            *before(), *after(), server=DownloadServer(DownloadResponse(body))
        )
        self.assertEqual(code, 0)
        self.assertTrue(envelope["truncated"])
        self.assertGreater(envelope["data"]["omitted"]["text"], 0)
        self.assertLess(len(text), 65536)

    def test_the_deadline_stops_the_download(self):
        clock = iter([1000.0] + [1000.0] * 4 + [1100.0] * 50)
        (code, envelope, _, _), _, _ = (
            self.execute(ARGV, *before(), download=downloads(), clock=lambda: next(clock)),
            None,
            None,
        )
        self.assertEqual((code, envelope["error"]["code"]), (8, "deadline_exceeded"))


class PinnedConnectionTests(unittest.TestCase):
    def test_the_socket_goes_to_the_checked_address_while_tls_checks_the_host_name(self):
        fetch = load_module(FETCH)
        raw = mock.Mock()
        with mock.patch.object(fetch.socket, "create_connection", return_value=raw) as connect:
            link = fetch.PinnedHTTPS(DOWNLOAD_HOST, GLOBAL_ADDRESS, 5)
            with mock.patch.object(link._context, "wrap_socket", return_value="tls") as wrap:
                link.connect()
        connect.assert_called_once_with((GLOBAL_ADDRESS, 443), 5)
        wrap.assert_called_once_with(raw, server_hostname=DOWNLOAD_HOST)
        self.assertEqual(link.sock, "tls")
        self.assertTrue(link._context.check_hostname)
        self.assertEqual(link._context.minimum_version.name, "TLSv1_2")
        self.assertEqual((link.host, link.port), (DOWNLOAD_HOST, 443))

    def test_a_failed_handshake_closes_the_raw_socket(self):
        fetch = load_module(FETCH)
        raw = mock.Mock()
        with mock.patch.object(fetch.socket, "create_connection", return_value=raw):
            link = fetch.PinnedHTTPS(DOWNLOAD_HOST, GLOBAL_ADDRESS, 5)
            failing = mock.patch.object(
                link._context, "wrap_socket", side_effect=OSError("handshake")
            )
            with failing, self.assertRaises(OSError):
                link.connect()
        raw.close.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
