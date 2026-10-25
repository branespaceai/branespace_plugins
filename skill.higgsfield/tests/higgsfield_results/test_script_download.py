"""Downloads (design 8.4, 11.2): the URL rule of every hop; public() on all 40 vectors of
PROTO/public_check.py and with each explicit check holding on its own, as on an interpreter whose
is_global misses a range; every name-lookup answer checked; getaddrinfo's order with duplicates
removed and at most four addresses; the next address only after a connect failure, never after
a TLS failure; the five-second connect timeout; the socket pinned to the checked address while
TLS 1.2 or later verifies the host name; redirects; exactly three request headers; the caps; the
chunk deadline; encodings, types, lengths and statuses; and the extras of save's download errors.
"""

import contextlib
import ipaddress
import socket
import ssl
from unittest import mock

from higgsfield_harness import fakes_media as media, fakes_net as net, support as S

HOST, URL = "cdn.example.com", "https://cdn.example.com/out/1.png"
OTHER_HOST, OTHER_URL = "media.example.net", "https://media.example.net/b/2.png"
ADDRESS, SECOND, V6 = "93.184.215.14", "13.32.0.1", "2606:4700::6810:84e5"
MIB = 1024 * 1024
PNG, MP4 = media.png(64, 48), media.mp4()
REAL_CONTEXT = ssl.create_default_context
HEADERS = {
    "Accept": "image/jpeg,image/png,image/webp,video/mp4,video/quicktime,application/octet-stream",
    "Accept-Encoding": "identity",
    "User-Agent": "branespace-skill-higgsfield/0.1.0",
}
# PROTO/public_check.py's 40 vectors in its order, with public() as public_check_py39.txt prints.
VECTORS = [("8.8.8.8", True), ("1.1.1.1", True), ("13.32.0.1", True), ("10.0.0.1", False)]
VECTORS += [("127.0.0.1", False), ("169.254.169.254", False), ("100.64.1.1", False)]
VECTORS += [("192.88.99.1", False), ("198.18.0.1", False), ("224.0.0.1", False)]
VECTORS += [("239.255.255.250", False), ("255.255.255.255", False), ("0.0.0.0", False)]
VECTORS += [("192.0.0.170", False), ("::1", False), ("::", False), ("::ffff:127.0.0.1", False)]
VECTORS += [("::ffff:8.8.8.8", False), ("::127.0.0.1", False), ("2002:7f00:1::1", False)]
VECTORS += [("2002:a00:1::1", False), ("2002:808:808::1", False)]
VECTORS += [("2001:0:4136:e378:8000:63bf:3fff:fdd2", False), ("64:ff9b::7f00:1", False)]
VECTORS += [("64:ff9b::808:808", False), ("64:ff9b:1::a00:1", False), ("fe80::1", False)]
VECTORS += [("fc00::1", False), ("fd12::1", False), ("ff02::1", False), ("2001:db8::1", False)]
VECTORS += [("3fff::1", False), ("2606:4700::6810:84e5", True)]
VECTORS += [("2a00:1450:4001:80b::200e", True), ("2001:4860:4860::8888", True)]
VECTORS += [("2600:1f18::5efe:a00:1", False), ("2600:1f18::200:5efe:a00:1", False)]
VECTORS += [("5f00::1", False), ("2001:20::1", False), ("2001:10::1", False)]
PUBLIC = [text for text, public in VECTORS if public]
V4_RANGES = ("0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8", "169.254.0.0/16")
V4_RANGES += ("172.16.0.0/12", "192.0.0.0/24", "192.0.2.0/24", "192.88.99.0/24", "192.168.0.0/16")
V4_RANGES += ("198.18.0.0/15", "198.51.100.0/24", "203.0.113.0/24", "224.0.0.0/4", "240.0.0.0/4")
V6_RANGES = ("64:ff9b::/96", "64:ff9b:1::/48", "2001::/23", "2001:db8::/32", "2002::/16")
V6_RANGES += ("3fff::/20", "3ffe::/16")


def png_head(total, content_type="image/png"):
    return {"Content-Type": content_type, "Content-Length": str(total)}


class FakeSocket:
    """The raw or wrapped socket of a pinned connection: records timeouts and close."""

    def __init__(self):
        self.timeouts, self.closed = [], False

    def settimeout(self, seconds):
        self.timeouts.append(seconds)

    def close(self):
        self.closed = True


class ZeroBody(net.FakeResponse):
    """A 200 reply of total bytes: head first, then zero bytes made one chunk at a time, so that
    a body of many MiB is never held in memory."""

    def __init__(self, head, total, headers=None, pace=0.0):
        super().__init__(200, b"", headers, pace=pace)
        self.head, self.total = head, total

    def read1(self, size=-1):
        self.reads += 1
        clock = getattr(self.link, "clock", None)
        if clock is not None and self.pace:
            clock.now += self.pace
        count = min(self.total - self.position, size if size and size > 0 else self.total)
        if count <= 0:
            return b""
        start, self.position = self.position, self.position + count
        head = self.head[start : start + count]
        return head + bytes(count - len(head))

    read = read1


class DownloadCase(S.ScriptTestCase):
    def setUp(self):
        super().setUp()
        self.deadline, self.counted = self.clock.now + 90, 0
        self.downloads, self.resolver = net.FakeDownloads(clock=self.clock), net.FakeResolver()
        self.hops, self.chunks, self.sniffed = [], [], []

    def left(self):
        return self.deadline - self.clock()

    def count(self, chunk):
        self.counted += len(chunk)

    def fetch(self, url, *replies, kind="image", failures=None, answers=None, left=None,
              sink=None, sniff=None):  # fmt: skip
        """hf_wire.fetch with fake downloads and lookups; sniff defaults to MODEL.media."""
        self.downloads = net.FakeDownloads(*replies, failures=failures, clock=self.clock)
        self.resolver, self.hops, self.chunks, self.sniffed = net.FakeResolver(answers), [], [], []

        def check(head, declared):
            self.sniffed.append((head, declared))
            if sniff is None:
                self.model.media(head, declared, kind)
            else:
                sniff(head, declared)

        sink = self.chunks.append if sink is None else sink
        connection, resolver = self.downloads, self.resolver
        return self.wire.fetch(
            url, kind, left or self.left, sink, check, resolver, connection, self.hops
        )

    def refused(self, code, url, *replies, **keywords):
        with self.assertRaises(self.wire.Refused) as caught:
            self.fetch(url, *replies, **keywords)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def addresses(self):
        return [entry["address"] for entry in self.downloads.connections]

    def url_refused(self, url, shown):
        with self.assertRaises(self.wire.Refused) as caught:
            self.wire.check_url(url)
        found = caught.exception
        self.assertEqual((found.code, found.host, found.status), ("download_refused", shown, None))


class UrlRuleTests(DownloadCase):
    """Every hop: https, a DNS name, port 443, no user information or fragment, a path."""

    def test_plain_https_urls_give_the_host_and_target(self):
        cases = [(URL, (HOST, "/out/1.png")), ("https://cdn.example.com:443/a", (HOST, "/a"))]
        cases += [("https://CDN.Example.COM/Out/1.PNG", (HOST, "/Out/1.PNG"))]
        cases += [("https://cdn.example.com/a.png?sig=Ab1&exp=9", (HOST, "/a.png?sig=Ab1&exp=9"))]
        cases += [("https://cdn.example.com/", (HOST, "/"))]
        cases += [("https://xn--bcher-kva.example/a", ("xn--bcher-kva.example", "/a"))]
        label = "a" * 63 + ".example.com"
        cases += [("https://" + label + "/x", (label, "/x"))]
        longest = "https://cdn.example.com/" + "a" * (16384 - len("https://cdn.example.com/"))
        cases += [(longest, (HOST, longest[len("https://cdn.example.com") :]))]
        for url, expected in cases:
            with self.subTest(url=url[:60]):
                self.assertEqual(self.wire.check_url(url), expected)

    def test_only_https_is_accepted(self):
        self.url_refused("http://cdn.example.com/out/1.png", HOST)
        self.url_refused("ftp://cdn.example.com/out/1.png", HOST)
        self.url_refused("//cdn.example.com/out/1.png", HOST)
        self.url_refused("wss://cdn.example.com/out/1.png", HOST)
        for url in ("file:///etc/hosts", "cdn.example.com/out/1.png", "data:image/png;base64,AA"):
            self.url_refused(url, None)

    def test_user_information_is_refused(self):
        for url in ("https://user@cdn.example.com/a", "https://user:pass@cdn.example.com/a"):
            self.url_refused(url, HOST)
        self.url_refused("https://:pass@cdn.example.com/a", HOST)
        self.url_refused("https://@cdn.example.com/a", HOST)

    def test_ip_literals_are_refused_and_never_named(self):
        literals = ("93.184.215.14", "[2606:4700::6810:84e5]", "[::ffff:8.8.8.8]", "1572395790")
        literals += ("0x5db8d70e", "127.1", "93.184.215.14:443", "[::1]:443")
        for literal in literals:
            self.url_refused("https://" + literal + "/out/1.png", None)

    def test_host_names_need_a_plain_dns_shape(self):
        names = ("cdn.example.com.", "cdn..example.com", "-cdn.example.com", "cdn-.example.com")
        names += ("cdn_1.example.com", "localhost", "cdn.example.c", "cdn.example.123")
        names += ("a" * 64 + ".example.com", "xn--.example.com", "cdn.exa mple.com")
        longest = ".".join(["a" * 63, "b" * 63, "c" * 63, "d" * 57]) + ".com"
        self.assertEqual(self.wire.check_url("https://" + longest + "/a"), (longest, "/a"))
        names += (longest.replace("d" * 57, "d" * 58), ".".join(["a" * 50] * 5) + ".com")
        for name in names:
            self.url_refused("https://" + name + "/a", None)

    def test_the_port_is_absent_or_443(self):
        for port in ("8443", "80", "0", "444", "99999", "x", "-443"):
            self.url_refused("https://cdn.example.com:" + port + "/a", HOST)

    def test_a_fragment_or_an_empty_path_is_refused(self):
        for url in ("https://cdn.example.com/a#part", "https://cdn.example.com/a?x=1#p"):
            self.url_refused(url, HOST)
        for url in ("https://cdn.example.com", "https://cdn.example.com?x=1"):
            self.url_refused(url, HOST)

    def test_length_and_characters(self):
        longest = "https://cdn.example.com/" + "a" * (16385 - len("https://cdn.example.com/"))
        bad = [longest, " " + URL, URL + " ", URL + "\t", URL + "\x7f", URL + chr(0xE9)]
        bad += [URL.replace("/out", "/o ut"), URL.replace("/out", "\\out")]
        bad += ["https://cdn.example.com\\@evil.example/a", None, URL.encode("ascii"), 7]
        for url in bad:
            self.url_refused(url, None)

    def test_a_refused_url_is_never_looked_up_or_contacted(self):
        for url in (
            "http://cdn.example.com/a",
            "https://10.0.0.1/a",
            "https://u@cdn.example.com/a",
        ):
            self.refused("download_refused", url, net.media_reply(PNG))
            self.assertEqual((self.resolver.asked, self.downloads.connections), ([], []))


class PublicAddressTests(DownloadCase):
    """public() is exactly PROTO/public_check.py, and each explicit check holds on its own."""

    @contextlib.contextmanager
    def lax(self, embedded=True, deny=True, allow=True):
        """ipaddress as on an interpreter whose is_global misses every special range; optionally
        without the embedded-IPv4 properties, the deny list or the 2000::/3 range."""
        with contextlib.ExitStack() as stack:
            names = [(ipaddress.IPv4Address, "is_global", True)]
            names += [(ipaddress.IPv6Address, "is_global", True)]
            names += [
                (ipaddress.IPv6Address, name, False) for name in ("is_multicast", "is_reserved")
            ]
            if not embedded:
                names += [(ipaddress.IPv6Address, name, None) for name in ("ipv4_mapped", "teredo")]
                names += [(ipaddress.IPv6Address, "sixtofour", None)]
            for owner, name, value in names:
                found = mock.PropertyMock(return_value=value)
                stack.enter_context(mock.patch.object(owner, name, new_callable=lambda f=found: f))
            if not deny:
                stack.enter_context(mock.patch.object(self.wire, "_V6", ()))
            if not allow:
                everything = ipaddress.ip_network("::/0")
                stack.enter_context(mock.patch.object(self.wire, "_V6_ALLOW", everything))
            yield

    def assertDecisions(self, texts, expected):
        for text in texts:
            with self.subTest(address=text):
                self.assertIs(self.wire.public(text), expected)

    def test_all_40_prototype_vectors(self):
        self.assertEqual(len(VECTORS), 40)
        for text, expected in VECTORS:
            with self.subTest(address=text):
                self.assertIs(self.wire.public(text), expected)

    def test_the_ipv4_deny_list_holds_without_is_global(self):
        self.assertEqual(self.wire.V4_DENY, V4_RANGES)
        with self.lax():
            for network in map(ipaddress.ip_network, V4_RANGES):
                inside = (network.network_address + 1, network.broadcast_address - 1)
                self.assertDecisions([str(address) for address in inside], False)
            self.assertDecisions([text for text, _ in VECTORS if "." in text and ":" not in text
                                  and text not in PUBLIC], False)  # fmt: skip
            self.assertDecisions(["8.8.8.8", "1.1.1.1", "192.88.98.255", "192.88.100.1"], True)

    def test_the_ipv6_deny_list_holds_on_its_own(self):
        self.assertEqual(self.wire.V6_DENY, V6_RANGES)
        with self.lax(embedded=False, allow=False):
            for network in map(ipaddress.ip_network, V6_RANGES):
                inside = (network.network_address + 1, network.broadcast_address - 1)
                self.assertDecisions([str(address) for address in inside], False)
            self.assertDecisions(["64:ff9b::808:808", "3fff::1", "2001:20::1", "3ffe::1"], False)
            self.assertDecisions([V6, "2a00:1450:4001:80b::200e", "4000::1"], True)

    def test_mapped_6to4_and_teredo_addresses_are_refused_on_their_own(self):
        embedded = ["::ffff:8.8.8.8", "::ffff:127.0.0.1", "2002:7f00:1::1", "2002:a00:1::1"]
        embedded += ["2002:808:808::1", "2001:0:4136:e378:8000:63bf:3fff:fdd2"]
        with self.lax(deny=False, allow=False):
            self.assertDecisions(embedded, False)
            self.assertDecisions([V6, "2001:4860:4860::8888"], True)

    def test_only_global_unicast_2000_3_is_allowed(self):
        outside = ["::1", "::", "::127.0.0.1", "fe80::1", "fc00::1", "fd12::1", "ff02::1"]
        outside += ["5f00::1", "64:ff9b::808:808", "4000::1", "1fff:ffff::1", "e000::1"]
        with self.lax(deny=False):
            self.assertDecisions(outside, False)
            self.assertDecisions(["2000::1", "3fff:ffff::1", V6], True)

    def test_isatap_interface_identifiers_are_refused(self):
        isatap = ["2600:1f18::5efe:a00:1", "2600:1f18::200:5efe:a00:1", "2a00:1::5efe:808:808"]
        self.assertDecisions(isatap, False)
        self.assertDecisions(["2600:1f18::5eff:a00:1", "2600:1f18::100:5efe:a00:1"], True)
        with self.lax(embedded=False, deny=False, allow=False):
            self.assertDecisions(isatap, False)

    def test_multicast_and_reserved_flags_refuse_on_their_own(self):
        for name in ("is_multicast", "is_reserved"):
            flag = mock.PropertyMock(return_value=True)
            with mock.patch.object(ipaddress.IPv6Address, name, new_callable=lambda f=flag: f):
                self.assertDecisions([V6, "2001:4860:4860::8888"], False)
        self.assertDecisions(PUBLIC, True)


class AddressTests(DownloadCase):
    """Every answer checked, getaddrinfo's order, at most four, the fallback rules."""

    def test_every_answer_must_be_public(self):
        for bad in ("10.0.0.1", "::1", "2002:7f00:1::1", "192.88.99.1", "fe80::1", "0.0.0.0"):
            for answers in ([ADDRESS, bad], [bad, ADDRESS], [V6, ADDRESS, SECOND, bad]):
                with self.subTest(answers=answers):
                    error = self.refused("download_refused", URL, answers={HOST: answers})
                    self.assertEqual((error.host, self.downloads.connections), (HOST, []))

    def test_one_to_32_answers(self):
        many = ["93.184.215." + str(number) for number in range(1, 34)]
        self.assertEqual(self.fetch(URL, net.media_reply(PNG), answers={HOST: many[:32]}), 68)
        self.assertEqual(self.addresses(), ["93.184.215.1"])
        self.refused("download_refused", URL, net.media_reply(PNG), answers={HOST: many})
        self.refused("download_refused", URL, net.media_reply(PNG), answers={HOST: []})
        self.assertEqual(self.downloads.connections, [])

    def test_lookup_failures_and_odd_answers_are_refused(self):
        for found in (socket.gaierror(8, "no name"), OSError("lookup"), ["fe80::1%en0"], ["x"]):
            with self.subTest(found=found):
                error = self.refused("download_refused", URL, answers={HOST: found})
                self.assertEqual((error.host, self.downloads.connections), (HOST, []))

    def test_the_lookup_asks_for_port_443_stream_sockets(self):
        self.fetch(URL, net.media_reply(PNG))
        self.assertEqual(self.resolver.asked, [(HOST, 443, socket.SOCK_STREAM)])

    def test_getaddrinfo_order_kept_duplicates_removed_at_most_four(self):
        answers = [ADDRESS, V6, ADDRESS, SECOND, V6, "8.8.8.8", "1.1.1.1"]
        first = [ADDRESS, V6, SECOND, "8.8.8.8"]
        self.assertEqual(self.wire.addresses(HOST, net.FakeResolver({HOST: answers})), first)
        failures = {(HOST, address): self.wire.ConnectFailed for address in answers}
        error = self.refused("download_failed", URL, failures=failures, answers={HOST: answers})
        self.assertEqual((self.addresses(), error.host, error.status), (first, HOST, None))
        self.fetch(URL, net.media_reply(PNG), answers={HOST: [ADDRESS, SECOND, V6]})
        self.assertEqual(self.addresses(), [ADDRESS])

    def test_the_next_address_after_a_connect_failure(self):
        failures = {(HOST, V6): self.wire.ConnectFailed, (HOST, ADDRESS): self.wire.ConnectFailed}
        size = self.fetch(URL, net.media_reply(PNG), failures=failures,
                          answers={HOST: [V6, ADDRESS, SECOND]})  # fmt: skip
        self.assertEqual((size, self.addresses()), (len(PNG), [V6, ADDRESS, SECOND]))
        self.assertEqual([entry.get("connected") for entry in self.downloads.connections],
                         [None, None, True])  # fmt: skip
        self.assertTrue(all(entry["closed"] for entry in self.downloads.connections))
        self.assertEqual(self.hops, [[HOST, 200]])

    def test_a_new_address_needs_15_seconds(self):
        clock = self.clock

        class Slow(self.wire.ConnectFailed):
            def __init__(self):
                super().__init__()
                clock.now += 5

        self.deadline = self.clock.now + 24
        failures = {(HOST, address): Slow for address in (ADDRESS, SECOND, V6)}
        self.refused(
            "download_failed", URL, failures=failures, answers={HOST: [ADDRESS, SECOND, V6]}
        )
        self.assertEqual(self.addresses(), [ADDRESS, SECOND])

    def test_a_tls_failure_is_never_retried(self):
        for failure in (ssl.SSLError(1, "handshake"), ssl.SSLCertVerificationError(1, "verify")):
            with self.subTest(failure=type(failure).__name__):
                error = self.refused("tls_failed", URL, net.media_reply(PNG),
                                     failures={(HOST, ADDRESS): failure},
                                     answers={HOST: [ADDRESS, SECOND]})  # fmt: skip
                self.assertEqual((error.host, self.addresses()), (HOST, [ADDRESS]))
                self.assertEqual((self.hops, len(self.downloads.replies)), ([], 1))

    def test_other_failures_after_the_tcp_connection_are_not_retried(self):
        error = self.refused("download_failed", URL, net.media_reply(PNG),
                             failures={(HOST, ADDRESS): TimeoutError("handshake timed out")},
                             answers={HOST: [ADDRESS, SECOND]})  # fmt: skip
        self.assertEqual((error.host, self.addresses()), (HOST, [ADDRESS]))

    def test_the_connect_timeout_is_five_seconds(self):
        self.assertEqual((self.wire.CONNECT_TIMEOUT, self.wire.SOCKET_TIMEOUT), (5, 15))
        self.fetch(URL, net.media_reply(PNG))
        entry = self.downloads.connections[0]
        self.assertEqual((entry["connect_timeout"], entry["timeout"]), (5, 15))
        self.deadline = self.clock.now + 16
        self.fetch(URL, net.media_reply(PNG))
        entry = self.downloads.connections[0]
        self.assertEqual((entry["connect_timeout"], entry["timeout"]), (5, 15))


class PinnedConnectionTests(DownloadCase):
    """PinnedHTTPS: the TCP socket to the checked address, TLS 1.2+ verifying the host name."""

    def pinned(self):
        made = []

        def weak(*arguments, **keywords):
            context = REAL_CONTEXT(*arguments, **keywords)
            context.minimum_version = ssl.TLSVersion.MINIMUM_SUPPORTED
            made.append(context)
            return context

        weaker = mock.patch.object(ssl, "_create_default_https_context", weak)
        with mock.patch.object(ssl, "create_default_context", weak), weaker:
            link = self.wire.PinnedHTTPS(HOST, ADDRESS, 5, 15)
        return link, made

    def connect(self, link, create=None, wrap=None):
        raw, wrapped, opened, calls = FakeSocket(), FakeSocket(), [], []

        def create_connection(address, timeout=None, *rest, **keywords):
            opened.append((address, timeout))
            if create is not None:
                raise create
            return raw

        def wrap_socket(sock, server_hostname=None, **keywords):
            calls.append((sock, server_hostname, keywords))
            if wrap is not None:
                raise wrap
            return wrapped

        link._context.wrap_socket = wrap_socket
        with mock.patch.object(socket, "create_connection", create_connection):
            link.connect()
        return raw, wrapped, opened, calls

    def test_the_socket_goes_to_the_checked_address_and_tls_names_the_host(self):
        link, _ = self.pinned()
        raw, wrapped, opened, calls = self.connect(link)
        self.assertEqual(opened, [((ADDRESS, 443), 5)])
        self.assertEqual(calls, [(raw, HOST, {})])
        self.assertEqual(
            (raw.timeouts, link.sock, link.host, link.port), ([15], wrapped, HOST, 443)
        )
        link.settimeout(-3)
        link.settimeout(7)
        self.assertEqual(wrapped.timeouts, [0.001, 7])

    def test_the_tls_context_requires_tls_1_2_and_verifies(self):
        link, made = self.pinned()
        self.assertEqual(link._context.minimum_version, ssl.TLSVersion.TLSv1_2)
        self.assertEqual(link._context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(link._context.check_hostname)
        self.assertIn(link._context, made)

    def test_tcp_failures_are_connect_failures_and_tls_failures_are_not(self):
        for failure in (ConnectionRefusedError(61, "refused"), socket.timeout("timed out"),
                        OSError(65, "unreachable")):  # fmt: skip
            with self.subTest(failure=failure), self.assertRaises(self.wire.ConnectFailed):
                self.connect(self.pinned()[0], create=failure)
        link = self.pinned()[0]
        raw = FakeSocket()
        with mock.patch.object(socket, "create_connection", lambda *a, **k: raw):
            link._context.wrap_socket = mock.Mock(side_effect=ssl.SSLCertVerificationError(1, "x"))
            with self.assertRaises(ssl.SSLError):
                link.connect()
        self.assertTrue(raw.closed)

    def test_fetch_defaults_to_getaddrinfo_and_the_pinned_connection(self):
        resolver, downloads = net.FakeResolver(), net.FakeDownloads(net.media_reply(PNG))
        lookup = mock.patch.object(socket, "getaddrinfo", resolver)
        with lookup, mock.patch.object(self.wire, "PinnedHTTPS", downloads):
            size = self.wire.fetch(URL, "image", self.left, self.chunks.append, lambda h, d: None)
        self.assertEqual((size, resolver.asked), (len(PNG), [(HOST, 443, socket.SOCK_STREAM)]))
        self.assertEqual([entry["address"] for entry in downloads.connections], [ADDRESS])


class RedirectTests(DownloadCase):
    """301, 302, 303, 307 and 308 with one Location, each hop checked again, at most three."""

    def test_the_five_redirect_statuses_are_followed(self):
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status=status):
                size = self.fetch(URL, net.redirect_reply(OTHER_URL, status), net.media_reply(PNG))
                self.assertEqual((size, self.hops), (len(PNG), [[HOST, status], [OTHER_HOST, 200]]))
                self.assertEqual(self.resolver.asked, [(HOST, 443, 1), (OTHER_HOST, 443, 1)])
                targets = [(c["host"], c["target"]) for c in self.downloads.connections]
                self.assertEqual(targets, [(HOST, "/out/1.png"), (OTHER_HOST, "/b/2.png")])

    def test_relative_locations_are_joined(self):
        cases = (("/other/2.png", HOST, "/other/2.png"), ("2.png", HOST, "/out/2.png"))
        cases += (("?v=2", HOST, "/out/1.png?v=2"), ("//media.example.net/c", OTHER_HOST, "/c"))
        cases += (("HTTPS://Media.Example.NET/d", OTHER_HOST, "/d"),)
        for location, host, target in cases:
            with self.subTest(location=location):
                self.fetch(URL, net.redirect_reply(location), net.media_reply(PNG))
                last = self.downloads.connections[-1]
                self.assertEqual((last["host"], last["target"]), (host, target))

    def test_every_redirect_target_is_checked_again_before_any_connection(self):
        cases = [
            ("http://media.example.net/x", OTHER_HOST),
            ("http://cdn.example.com/out/1.png", HOST),
        ]
        cases += [
            ("https://10.0.0.1/x", None),
            ("https://[::1]/x", None),
            ("//u@media.example.net/x", OTHER_HOST),
        ]
        cases += [
            ("https://media.example.net:8443/x", OTHER_HOST),
            ("https://media.example.net/x#f", OTHER_HOST),
        ]
        cases += [("https://media.example.net", OTHER_HOST), ("https://cdn_1.example.com/x", None)]
        for location, shown in cases:
            with self.subTest(location=location):
                error = self.refused("download_refused", URL, net.redirect_reply(location),
                                     net.media_reply(PNG))  # fmt: skip
                self.assertEqual((error.host, len(self.downloads.connections)), (shown, 1))
                self.assertEqual(self.resolver.asked, [(HOST, 443, socket.SOCK_STREAM)])

    def test_the_addresses_of_a_redirect_target_are_checked_again(self):
        answers = {OTHER_HOST: [ADDRESS, "10.0.0.1"]}
        error = self.refused("download_refused", URL, net.redirect_reply(OTHER_URL),
                             net.media_reply(PNG), answers=answers)  # fmt: skip
        self.assertEqual((error.host, self.addresses()), (OTHER_HOST, [ADDRESS]))

    def test_three_redirects_are_followed_and_a_fourth_fails(self):
        hops = [net.redirect_reply("https://hop" + str(n) + ".example.com/x") for n in (1, 2, 3)]
        self.assertEqual(self.fetch(URL, *hops, net.media_reply(PNG)), len(PNG))
        self.assertEqual([hop[1] for hop in self.hops], [302, 302, 302, 200])
        hops = [net.redirect_reply("https://hop" + str(n) + ".example.com/x") for n in (1, 2, 3, 4)]
        error = self.refused("download_failed", URL, *hops, net.media_reply(PNG))
        self.assertEqual((error.host, len(self.downloads.connections)), ("hop3.example.com", 4))
        self.assertEqual(len(self.downloads.replies), 1, "the fifth hop is never contacted")

    def test_a_redirect_needs_exactly_one_location(self):
        twice = net.FakeResponse(302, b"", [("Location", OTHER_URL), ("Location", OTHER_URL)])
        for reply in (net.redirect_reply(None, 301), twice):
            with self.subTest(status=reply.status):
                error = self.refused("download_failed", URL, reply, net.media_reply(PNG))
                self.assertEqual((error.host, error.status), (HOST, reply.status))
                self.assertEqual(len(self.downloads.connections), 1)

    def test_at_most_64_kib_of_a_redirect_body_is_drained(self):
        moved = net.FakeResponse(302, b"m" * 300000, {"Location": OTHER_URL})
        self.fetch(URL, moved, net.media_reply(PNG))
        self.assertLessEqual(moved.position, 65536)
        self.assertEqual(self.wire.REDIRECT_DRAIN, 65536)

    def test_a_hop_needs_15_seconds(self):
        error = self.refused("deadline_exceeded", URL, net.media_reply(PNG), left=lambda: 14.9)
        self.assertEqual((self.resolver.asked, self.downloads.connections), ([], []))
        slow = net.FakeResponse(302, b"moved", {"Location": OTHER_URL}, pace=10)
        self.deadline = self.clock.now + 24
        error = self.refused("deadline_exceeded", URL, slow, net.media_reply(PNG))
        self.assertEqual((error.host, len(self.downloads.connections)), (None, 1))


class RequestAndBodyTests(DownloadCase):
    """Three headers, the caps, the chunk deadline, encodings, types, lengths and statuses."""

    def test_every_hop_sends_exactly_three_headers_and_no_credential(self):
        self.fetch(URL, net.redirect_reply(OTHER_URL), net.media_reply(PNG))
        for entry in self.downloads.connections:
            self.assertEqual(
                (entry["method"], entry["headers"], entry["body"]), ("GET", HEADERS, None)
            )
        for name in ("Authorization", "Cookie", "Referer", "Proxy-Authorization"):
            self.assertFalse(any(name in entry["headers"] for entry in self.downloads.connections))

    def test_the_image_cap_is_24_mib_by_declared_length(self):
        cap = 24 * MIB
        self.assertEqual(self.wire.MAX_IMAGE_BYTES, cap)
        error = self.refused("download_too_large", URL, ZeroBody(PNG, cap + 1, png_head(cap + 1)),
                             sink=self.count)  # fmt: skip
        self.assertEqual((error.host, self.counted), (HOST, 0))
        self.assertEqual(self.fetch(URL, ZeroBody(PNG, cap, png_head(cap)), sink=self.count), cap)

    def test_the_image_cap_holds_on_the_bytes_read(self):
        cap = 24 * MIB
        body = ZeroBody(PNG, cap + 1, {"Content-Type": "image/png"})
        self.refused("download_too_large", URL, body, sink=self.count)
        self.assertLessEqual(self.counted, cap)
        self.counted = 0
        body = ZeroBody(PNG, cap, {"Content-Type": "image/png"})
        self.assertEqual((self.fetch(URL, body, sink=self.count), self.counted), (cap, cap))

    def test_the_video_cap_is_80_mib(self):
        cap = 80 * MIB
        self.assertEqual(self.wire.MAX_VIDEO_BYTES, cap)
        head = {"Content-Type": "video/mp4", "Content-Length": str(cap + 1)}
        self.refused("download_too_large", URL, ZeroBody(MP4, cap + 1, head), kind="video",
                     sink=self.count)  # fmt: skip
        self.assertEqual(self.counted, 0)
        body = ZeroBody(MP4, cap + 1, {"Content-Type": "video/mp4"})
        self.refused("download_too_large", URL, body, kind="video", sink=self.count)
        self.assertLessEqual(self.counted, cap)

    def test_the_kind_decides_the_cap(self):
        size = 30 * MIB
        head = {"Content-Type": "video/mp4", "Content-Length": str(size)}
        self.assertEqual(
            self.fetch(URL, ZeroBody(MP4, size, head), kind="video", sink=self.count), size
        )
        self.refused(
            "download_too_large", URL, ZeroBody(PNG, size, png_head(size)), sink=self.count
        )

    def test_the_deadline_is_checked_before_every_chunk(self):
        body = media.sized(PNG, 400)
        slow = net.FakeResponse(200, body, png_head(len(body)), chunk=40, pace=20)
        error = self.refused("deadline_exceeded", URL, slow)
        self.assertLess(slow.position, len(body))
        self.assertEqual(error.host, None)
        self.deadline = self.clock.now + 90
        quick = net.FakeResponse(200, body, png_head(len(body)), chunk=40, pace=8)
        self.assertEqual(self.fetch(URL, quick), len(body))

    def test_only_the_identity_encoding_is_accepted(self):
        for encodings in (["gzip"], ["br"], ["deflate"], ["identity, gzip"], ["identity", "gzip"]):
            reply = net.media_reply(PNG, headers=[("Content-Encoding", e) for e in encodings])
            with self.subTest(encodings=encodings):
                error = self.refused("download_failed", URL, reply)
                self.assertEqual((error.host, error.status, self.chunks), (HOST, 200, []))
        for encoding in ("identity", "Identity"):
            self.assertEqual(
                self.fetch(URL, net.media_reply(PNG, headers={"Content-Encoding": encoding})), 68
            )

    def test_a_web_page_is_unexpected_content(self):
        for declared in ("text/html", "text/html; charset=utf-8", "TEXT/HTML"):
            with self.subTest(declared=declared):
                error = self.refused("unexpected_content", URL, net.media_reply(PNG, declared))
                self.assertEqual((error.host, self.chunks, self.sniffed), (HOST, [], []))

    def test_a_length_that_differs_from_content_length_fails(self):
        for declared in (len(PNG) + 10, len(PNG) - 10):
            reply = net.media_reply(PNG, headers={"Content-Length": str(declared)})
            with self.subTest(declared=declared):
                error = self.refused("download_failed", URL, reply)
                self.assertEqual((error.host, error.status), (HOST, 200))

    def test_content_length_must_be_one_value_of_digits(self):
        twice = net.FakeResponse(200, PNG, [("Content-Type", "image/png"), ("Content-Length", "68"),
                                            ("Content-Length", "68")])  # fmt: skip
        for reply in [
            net.media_reply(PNG, headers={"Content-Length": v}) for v in ("6x", "-68", "")
        ] + [twice]:
            error = self.refused("download_failed", URL, reply)
            self.assertEqual((error.host, error.status), (HOST, 200))
        self.assertEqual(self.fetch(URL, net.media_reply(PNG, length=False)), len(PNG))

    def test_any_other_status_fails_with_host_and_status(self):
        for status in (204, 206, 300, 304, 400, 401, 403, 404, 410, 429, 500, 503):
            with self.subTest(status=status):
                error = self.refused("download_failed", URL, net.media_reply(PNG, status=status))
                self.assertEqual((error.host, error.status, self.chunks), (HOST, status, []))
                self.assertEqual(self.hops, [[HOST, status]])

    def test_the_first_32_bytes_are_sniffed_once_with_the_declared_type(self):
        body = media.sized(PNG, 200)
        self.assertEqual(self.fetch(URL, net.media_reply(body, "IMAGE/PNG; q=1", chunk=7)), 200)
        self.assertEqual((self.sniffed, b"".join(self.chunks)), ([(body[:32], "image/png")], body))
        self.fetch(URL, net.media_reply(PNG[:20], None), sniff=lambda head, declared: None)
        self.assertEqual(self.sniffed, [(PNG[:20], None)])
        both = net.FakeResponse(
            200, PNG, [("Content-Type", "image/png"), ("Content-Type", "image/png")]
        )
        self.fetch(URL, both, sniff=lambda head, declared: None)
        self.assertEqual(self.sniffed, [(PNG[:32], "multiple")])

    def test_a_refused_sniff_is_unexpected_content(self):
        for body, declared in (
            (media.DECOYS["html"], "application/octet-stream"),
            (PNG, "image/jpeg"),
        ):
            with self.subTest(declared=declared):
                error = self.refused("unexpected_content", URL, net.media_reply(body, declared))
                self.assertEqual(error.host, HOST)


class SaveDownloadTests(DownloadCase):
    """The download rules as save reports them: refusals first, extras host and http_status."""

    def save(self, urls, *replies, failures=None, answers=None, prompt=S.PROMPT):
        data, tail = self.estimated("recraft", prompt=prompt)
        steps = (net.estimate_reply("0.035"), net.submit_reply(S.REQUEST_ID))
        receipt = self.receipt(self.assertOk(self.run_generate(tail, *steps))["receipt"])
        self.downloads = net.FakeDownloads(*replies, failures=failures, clock=self.clock)
        self.resolver = net.FakeResolver(answers)
        step = net.status_reply(S.REQUEST_ID, "completed", images=list(urls))
        argv = ["save", "--receipt=" + receipt["receipt"]]
        result = self.run_script(
            "rest", argv, step, download=self.downloads, resolver=self.resolver
        )
        return result, self.root / "results" / receipt["receipt"]

    def test_a_bad_first_url_is_refused_before_any_lookup_or_connection(self):
        cases = (("http://cdn.example.com/out/1.png", HOST, S.PROMPT),)
        cases += (("https://10.0.0.1/a.png", None, "A grey heron by a quiet pond"),)
        for url, shown, prompt in cases:
            with self.subTest(url=url):
                result, folder = self.save([url], net.media_reply(PNG), prompt=prompt)
                self.assertError(result, "download_refused", 9)
                self.assertEqual(result[1]["error"].get("host"), shown)
                self.assertEqual((self.resolver.asked, self.downloads.connections), ([], []))
                self.assertEqual([call["endpoint"] for call in result[1]["calls"]],
                                 ["GET /requests/{id}/status"])  # fmt: skip
                self.assertEqual(sorted(p.name for p in folder.iterdir()), [])
                self.assertEqual(self.receipt(folder.name)["results"], [])

    def test_a_failed_download_names_the_host_and_status(self):
        result, folder = self.save([URL], net.media_reply(PNG, status=404))
        self.assertError(result, "download_failed", 9)
        error = result[1]["error"]
        self.assertEqual(
            (error["host"], error["http_status"], result[1]["untrusted"]), (HOST, 404, True)
        )
        self.assertEqual(result[1]["calls"][-1], {"endpoint": "GET download", "host": HOST,
                                                  "status": 404, "prompt": None})  # fmt: skip
        self.assertEqual(list(folder.iterdir()), [])

    def test_a_tls_failure_names_the_host_and_tries_no_other_address(self):
        failures = {(HOST, ADDRESS): ssl.SSLCertVerificationError(1, "certificate verify failed")}
        result, folder = self.save([URL], net.media_reply(PNG), failures=failures,
                                   answers={HOST: [ADDRESS, SECOND]})  # fmt: skip
        self.assertError(result, "tls_failed", 8)
        self.assertEqual((result[1]["error"]["host"], result[1]["untrusted"]), (HOST, True))
        self.assertEqual(self.addresses(), [ADDRESS])
        self.assertEqual(list(folder.iterdir()), [])

    def test_save_sends_no_credential_to_the_output_host(self):
        result, _ = self.save([URL, OTHER_URL], net.redirect_reply(OTHER_URL), net.media_reply(PNG),
                              net.media_reply(media.png(32, 32)))  # fmt: skip
        self.assertOk(result)
        for entry in self.downloads.connections:
            self.assertEqual(entry["headers"], HEADERS)
            values = " ".join(entry["headers"].values())
            self.assertNotIn(S.FAKE_KEY_ID, values)
            self.assertNotIn(S.FAKE_SECRET, values)
        self.assertEqual(
            result[1]["data"]["download"], {"hosts": [HOST, OTHER_HOST], "redirects": 1}
        )
