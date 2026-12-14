"""Transport and network rules against real loopback sockets (design 14.5)."""

from __future__ import annotations

import os
import shutil
import socket
import ssl
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from ha_runtime.client import HomeAssistantClient
from ha_runtime.transport import (
    AuthenticationRejected,
    Deadline,
    DeadlineExceeded,
    HomeAssistantError,
    HomeAssistantTransport,
    ResourceMissing,
    ResponseRejected,
    SettingsRejected,
    TransportUnavailable,
    parse_base_url,
    plain_address_admitted,
)
from tests.ha_harness.fake_ha import FakeHomeAssistant
from tests.ha_harness.fixtures import TOKEN, build_home


def answers(*addresses: str):
    def resolver(host, port, **_kwargs):
        result = []
        for address in addresses:
            family = socket.AF_INET6 if ":" in address else socket.AF_INET
            sockaddr = (address, port, 0, 0) if family == socket.AF_INET6 else (address, port)
            result.append((family, socket.SOCK_STREAM, 6, "", sockaddr))
        return result

    return resolver


class UrlAndAddressRuleTests(unittest.TestCase):
    def test_base_url_rules(self) -> None:
        accepted = {
            "http://homeassistant.local:8123": ("http", "homeassistant.local", 8123),
            "http://homeassistant.local/": ("http", "homeassistant.local", 80),
            "https://example.ui.nabu.casa": ("https", "example.ui.nabu.casa", 443),
            "http://192.168.1.10:8123/": ("http", "192.168.1.10", 8123),
            "http://[fd00::10]:8123": ("http", "fd00::10", 8123),
            "HTTP://HomeAssistant.Local:8123": ("http", "homeassistant.local", 8123),
        }
        for value, expected in accepted.items():
            origin = parse_base_url(value)
            self.assertEqual((origin.scheme, origin.host, origin.port), expected, value)
        for value in (
            "ftp://host", "http://user:pass@host", "http://host/path", "http://host/?q=1",
            "http://host/#x", "http://host:0", "http://host:99999", "http://xn--bcher-kva.example",
            "http://b" + chr(0xFC) + "cher.example", "http://host name", "https://", "host:8123",
            "http://1234", " http://host", "http://host/api",
        ):  # fmt: skip
            with self.assertRaises(SettingsRejected, msg=value):
                parse_base_url(value)

    def test_plain_http_address_ranges(self) -> None:
        for address in (
            "127.0.0.1",
            "10.1.2.3",
            "172.16.0.9",
            "192.168.1.10",
            "169.254.10.1",
            "::1",
            "fd00::10",
            "fe80::1%en0",
            "::ffff:192.168.1.5",
        ):
            self.assertTrue(plain_address_admitted(address), address)
        for address in (
            "169.254.169.254",
            "fd00:ec2::254",
            "8.8.8.8",
            "100.64.0.1",
            "0.0.0.0",
            "2001:db8::1",
            "::ffff:8.8.8.8",
            "not-an-address",
        ):
            self.assertFalse(plain_address_admitted(address), address)


class FakeServerTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.fake = FakeHomeAssistant(token=TOKEN, home=build_home())
        self.fake.__enter__()
        self.addCleanup(self.fake.__exit__)

    def transport(self, base_url: str | None = None, *, deadline: float = 10, **options):
        return HomeAssistantTransport(
            origin=parse_base_url(base_url or self.fake.base_url),
            token=TOKEN,
            deadline=Deadline(deadline),
            **options,
        )


class PlainHttpTests(FakeServerTestCase):
    def test_names_resolve_first_and_connect_with_the_original_host_header(self) -> None:
        url = f"http://homeassistant.local:{self.fake.port}"
        transport = self.transport(url, resolver=answers("127.0.0.1"))
        self.assertIsInstance(transport.get_json("/api/config"), dict)
        headers = self.fake.requests[-1]["headers"]
        self.assertEqual(headers["host"], f"homeassistant.local:{self.fake.port}")
        self.assertEqual(headers["authorization"], "Bearer " + TOKEN)
        self.assertEqual(headers["user-agent"], "branespace-device-home-assistant/0.2.0")
        self.assertNotIn("cookie", headers)

    def test_public_metadata_and_mixed_answers_are_refused_before_connecting(self) -> None:
        url = f"http://homeassistant.local:{self.fake.port}"
        for addresses in (
            ("8.8.8.8",),
            ("169.254.169.254",),
            ("127.0.0.1", "8.8.8.8"),
            ("fd00:ec2::254",),
            ("100.100.1.1",),
        ):
            with self.assertRaises(SettingsRejected, msg=addresses):
                self.transport(url, resolver=answers(*addresses)).get_json("/api/config")
        with self.assertRaises(TransportUnavailable):
            self.transport(url, resolver=answers()).get_json("/api/config")
        self.assertEqual(self.fake.requests, [])

    def test_redirects_are_failures(self) -> None:
        self.fake.behavior["config"] = {"redirect": True}
        with self.assertRaises(ResponseRejected) as caught:
            self.transport().get_json("/api/config")
        self.assertEqual(caught.exception.reason, "redirect_refused")
        self.assertEqual(len(self.fake.requests), 1)

    def test_status_mapping_and_no_second_attempt_after_401(self) -> None:
        bad = HomeAssistantTransport(
            origin=parse_base_url(self.fake.base_url), token="wrong-token", deadline=Deadline(10)
        )
        with self.assertRaises(AuthenticationRejected):
            HomeAssistantClient(bad).states()
        self.assertEqual(len(self.fake.requests), 1)
        for status, error in (
            (404, ResourceMissing),
            (500, TransportUnavailable),
            (403, AuthenticationRejected),
        ):
            self.fake.behavior["config"] = {"status": status}
            with self.assertRaises(error, msg=status):
                self.transport().get_json("/api/config")

    def test_oversized_bodies_fail_closed_with_and_without_a_length(self) -> None:
        for behavior in ({"pad": 2 * 1_024 * 1_024}, {"pad": 2 * 1_024 * 1_024, "chunked": True}):
            self.fake.behavior["config"] = behavior
            with self.assertRaises(ResponseRejected) as caught:
                self.transport().get_json("/api/config")
            self.assertEqual(caught.exception.reason, "body_too_large")
        self.fake.behavior["states"] = {"pad": 3 * 1_024 * 1_024}
        self.assertIsInstance(HomeAssistantClient(self.transport()).states(), tuple)

    def test_slow_responses_hit_the_call_deadline(self) -> None:
        self.fake.behavior["config"] = {"delay": 1.5}
        with self.assertRaises(DeadlineExceeded):
            self.transport(deadline=0.5).get_json("/api/config")

    def test_only_strict_json_is_accepted(self) -> None:
        for raw, content_type in (
            (b"{not json", None),
            (b'{"a": 1, "a": 2}', None),
            (b'{"a": NaN}', None),
            (b"\xff\xfe", None),
            (b"{}", "text/html"),
        ):
            self.fake.behavior["config"] = {"raw": raw, "type": content_type}
            with self.assertRaises(ResponseRejected, msg=raw):
                self.transport().get_json("/api/config")

    def test_proxies_are_never_used(self) -> None:
        with mock.patch.dict(
            os.environ, {"HTTP_PROXY": "http://127.0.0.1:9", "ALL_PROXY": "http://127.0.0.1:9"}
        ):
            self.assertIsInstance(self.transport().get_json("/api/config"), dict)

    def test_request_budget_is_seven_per_call(self) -> None:
        transport = self.transport()
        for _ in range(7):
            transport.get_json("/api/config")
        with self.assertRaises(SettingsRejected):
            transport.get_json("/api/config")
        self.assertEqual(len(self.fake.requests), 7)

    def test_failures_never_carry_the_token_or_home_assistant_text(self) -> None:
        self.fake.behavior["config"] = {"status": 500}
        try:
            self.transport().get_json("/api/config")
        except HomeAssistantError as failure:
            self.assertNotIn(TOKEN, str(failure) + repr(failure.args))
            self.assertNotIn("fake failure", str(failure))


class WebSocketTests(FakeServerTestCase):
    def test_registry_exchange_authenticates_then_lists_three_registries(self) -> None:
        registries = HomeAssistantClient(self.transport()).registries()
        self.assertEqual(len(registries.areas), 6)
        self.assertEqual(len(registries.devices), 7)
        types = [message["type"] for message in self.fake.websocket_messages]
        self.assertEqual(
            types,
            [
                "auth",
                "config/area_registry/list",
                "config/device_registry/list",
                "config/entity_registry/list",
            ],
        )
        upgrade = self.fake.requests[-1]["headers"]
        self.assertNotIn("authorization", upgrade)

    def test_fragmented_messages_pings_and_unrelated_messages_are_handled(self) -> None:
        self.fake.behavior["websocket"] = {"fragment": True, "ping": True, "noise": True}
        registries = HomeAssistantClient(self.transport()).registries()
        self.assertEqual(len(registries.entities), len(build_home()["entities"]))

    def test_handshake_and_authentication_failures(self) -> None:
        for behavior, error in (
            ({"bad_accept": True}, ResponseRejected),
            ({"refuse": True}, ResponseRejected),
            ({"error": "config/device_registry/list"}, ResponseRejected),
            (
                {"error": "config/area_registry/list", "error_code": "unauthorized"},
                AuthenticationRejected,
            ),
        ):
            self.fake.behavior["websocket"] = behavior
            with self.assertRaises(error, msg=behavior):
                HomeAssistantClient(self.transport()).registries()
        self.fake.behavior["websocket"] = {}
        wrong = HomeAssistantTransport(
            origin=parse_base_url(self.fake.base_url), token="wrong-token", deadline=Deadline(10)
        )
        with self.assertRaises(AuthenticationRejected):
            HomeAssistantClient(wrong).registries()

    def test_oversized_registry_frames_and_slow_exchanges_fail_closed(self) -> None:
        self.fake.behavior["websocket"] = {"pad": 9 * 1_024 * 1_024}
        with self.assertRaises(ResponseRejected) as caught:
            HomeAssistantClient(self.transport()).registries()
        self.assertEqual(caught.exception.reason, "websocket_message_too_large")
        self.fake.behavior["websocket"] = {"delay": 1.5}
        with self.assertRaises(DeadlineExceeded):
            HomeAssistantClient(self.transport(deadline=0.5)).registries()


@unittest.skipUnless(shutil.which("openssl"), "openssl is needed to make a throwaway certificate")
class TlsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.directory = tempfile.TemporaryDirectory()
        folder = Path(cls.directory.name)
        cls.certificate, cls.key = folder / "cert.pem", folder / "key.pem"
        subprocess.run(
            ("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
             "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1",
             "-keyout", str(cls.key), "-out", str(cls.certificate)),
            check=True, capture_output=True, timeout=60,
        )  # fmt: skip

    @classmethod
    def tearDownClass(cls) -> None:
        cls.directory.cleanup()

    def serve(self) -> FakeHomeAssistant:
        server = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        server.load_cert_chain(self.certificate, self.key)
        fake = FakeHomeAssistant(token=TOKEN, home=build_home(), tls_context=server)
        fake.__enter__()
        self.addCleanup(fake.__exit__)
        return fake

    def test_untrusted_certificates_fail_before_the_token_is_sent(self) -> None:
        fake = self.serve()
        transport = HomeAssistantTransport(
            origin=parse_base_url(fake.base_url), token=TOKEN, deadline=Deadline(10)
        )
        with self.assertRaises(TransportUnavailable) as caught:
            transport.get_json("/api/config")
        self.assertEqual(caught.exception.reason, "certificate_rejected")
        self.assertEqual(fake.requests, [])

    def test_trusted_certificates_work_and_hostname_mismatch_fails(self) -> None:
        fake = self.serve()
        trusted = ssl.create_default_context(cafile=str(self.certificate))
        transport = HomeAssistantTransport(
            origin=parse_base_url(fake.base_url),
            token=TOKEN,
            deadline=Deadline(10),
            tls_context=trusted,
        )
        self.assertIsInstance(transport.get_json("/api/config"), dict)
        self.assertEqual(len(HomeAssistantClient(transport).registries().areas), 6)
        mismatch = HomeAssistantTransport(
            origin=parse_base_url(f"https://localhost:{fake.port}"),
            token=TOKEN,
            deadline=Deadline(10),
            tls_context=ssl.create_default_context(cafile=str(self.certificate)),
        )
        with self.assertRaises(TransportUnavailable):
            mismatch.get_json("/api/config")
        self.assertEqual(len(fake.requests), 2)

    def test_weakened_tls_contexts_are_refused_and_the_floor_is_tls_1_2(self) -> None:
        fake = self.serve()
        weak = ssl.create_default_context(cafile=str(self.certificate))
        weak.check_hostname = False
        transport = HomeAssistantTransport(
            origin=parse_base_url(fake.base_url),
            token=TOKEN,
            deadline=Deadline(10),
            tls_context=weak,
        )
        with self.assertRaises(SettingsRejected):
            transport.get_json("/api/config")
        old = ssl.create_default_context(cafile=str(self.certificate))
        old.minimum_version = ssl.TLSVersion.MINIMUM_SUPPORTED
        HomeAssistantTransport(
            origin=parse_base_url(fake.base_url),
            token=TOKEN,
            deadline=Deadline(10),
            tls_context=old,
        ).get_json("/api/config")
        self.assertEqual(old.minimum_version, ssl.TLSVersion.TLSv1_2)


if __name__ == "__main__":
    unittest.main()
