from __future__ import annotations

import ast
import unittest
import urllib.parse

import branespace_searxng_http_transport as transport
import searxng_search_provider
from searxng_search_provider import searxng_search_url

ACCEPTED = (
    ("http://127.0.0.1:8888", "http://127.0.0.1:8888/search"),
    ("http://127.0.0.1:8888/", "http://127.0.0.1:8888/search"),
    ("http://localhost:8888", "http://127.0.0.1:8888/search"),
    ("HTTP://LOCALHOST:8080/", "http://127.0.0.1:8080/search"),
    ("http://[::1]:8888", "http://[::1]:8888/search"),
    ("http://127.0.0.1", "http://127.0.0.1/search"),
    ("http://127.0.0.1:80/", "http://127.0.0.1/search"),
    ("http://127.0.0.1:8888/search", "http://127.0.0.1:8888/search"),
    ("http://127.0.0.1/searxng/", "http://127.0.0.1/searxng/search"),
    ("https://search.example.org", "https://search.example.org/search"),
    ("https://search.example.org:443/", "https://search.example.org/search"),
    ("https://Search.Example.ORG/searxng", "https://search.example.org/searxng/search"),
    ("https://search.example.org/searxng/search/", "https://search.example.org/searxng/search"),
    (
        "https://search.example.org:8443/a/b-c_d.e~f",
        "https://search.example.org:8443/a/b-c_d.e~f/search",
    ),
    ("https://searxng", "https://searxng/search"),
    ("https://xn--bcher-kva.example", "https://xn--bcher-kva.example/search"),
    ("https://203.0.113.7", "https://203.0.113.7/search"),
    ("https://127.0.0.1:8443", "https://127.0.0.1:8443/search"),
    ("https://[2001:db8::1]:8443", "https://[2001:db8::1]:8443/search"),
    # Over verified https, other loopback forms are ordinary hosts.
    ("https://127.0.0.2", "https://127.0.0.2/search"),
    ("https://localhost:8443", "https://localhost:8443/search"),
    ("https://[::ffff:127.0.0.1]:8443", "https://[::ffff:127.0.0.1]:8443/search"),
)

REJECTED = (
    # Plain HTTP is admitted only on this computer, as literal loopback.
    "http://192.168.1.10:8888",
    "http://10.0.0.2",
    "http://search.example.org",
    "http://127.0.0.2:8888",
    "http://127.1:8888",
    "http://2130706433:8888",
    "http://0x7f.0.0.1:8888",
    "http://[0:0:0:0:0:0:0:1]:8888",
    "http://[::ffff:127.0.0.1]:8888",
    # Numeric shorthand, malformed names and bracket misuse.
    "https://127.1",
    "https://2130706433",
    "https://0x7f000001",
    "https://010.0.0.1",
    "https://example.123",
    "https://exa_mple.org",
    "https://example.org.",
    "https://-example.org",
    "https://example-.org",
    "https://" + "a" * 64 + ".test",
    "https://" + ".".join(["a" * 63] * 4) + ".test",
    "https://[v1.fe]",
    "https://[127.0.0.1]",
    "https://[fe80::1%25en0]",
    "https://b" + chr(0xFC) + "cher.test",
    # Schemes, credentials, queries, fragments, escapes and paths.
    "ftp://127.0.0.1",
    "file:///etc/hosts",
    "127.0.0.1:8888",
    "//127.0.0.1:8888",
    "https://user:pass@search.example.org",
    "https://user@search.example.org",
    "https://search.example.org/?q=x",
    "https://search.example.org/?",
    "https://search.example.org/#top",
    "https://search.example.org/a%2Fb",
    "https://search.example.org/a b",
    "https://search.example.org/a\\b",
    "https://search.example.org/../x",
    "https://search.example.org/a/./b",
    "https://search.example.org//x",
    "https://search.example.org/a:b",
    "https://search.example.org/a+b",
    "https:///search",
    "https://",
    # Ports and padding.
    "http://localhost:0",
    "http://localhost:65536",
    "http://localhost:8888:1",
    "http://localhost:+80",
    " http://127.0.0.1:8888",
    "http://127.0.0.1:8888 ",
    "http://127.0.0.1:8888\n",
    "",
    "https://search.example.org/" + "a" * 2048,
)


def child_require_url():
    tree = ast.parse(transport._HTTP_TRANSPORT_CHILD_PROGRAM)
    wanted = {
        "LOOPBACK_HOSTS",
        "HOST_CHARACTERS",
        "PATH_CHARACTERS",
        "REJECTED_URL_CHARACTERS",
        "SEARCH_PATH_SUFFIX",
        "MAX_URL_CHARACTERS",
    }
    body = [
        node
        for node in tree.body
        if (isinstance(node, ast.Import))
        or (
            isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id in wanted for target in node.targets)
        )
        or (isinstance(node, ast.FunctionDef) and node.name == "require_url")
    ]
    namespace: dict[str, object] = {}
    exec(compile(ast.Module(body=body, type_ignores=[]), "<child-url>", "exec"), namespace)
    return namespace["require_url"]


class InstanceAddressTests(unittest.TestCase):
    def test_accepted_addresses_normalize_to_one_search_endpoint(self) -> None:
        for value, expected in ACCEPTED:
            with self.subTest(value=value):
                self.assertEqual(searxng_search_url({"base_url": value}), expected)

    def test_missing_setting_uses_the_local_default(self) -> None:
        self.assertEqual(searxng_search_url({}), "http://127.0.0.1:8888/search")
        self.assertEqual(searxng_search_provider.SEARXNG_DEFAULT_BASE_URL, "http://127.0.0.1:8888")

    def test_rejected_addresses_fail_closed(self) -> None:
        for value in REJECTED:
            with (
                self.subTest(value=value),
                self.assertRaises(searxng_search_provider._SearxngSearchOperationFailure),
            ):
                searxng_search_url({"base_url": value})

    def test_non_string_settings_fail_closed(self) -> None:
        for settings in (
            {"base_url": None},
            {"base_url": 8888},
            {"base_url": b"http://x"},
            [],
            None,
        ):
            with (
                self.subTest(settings=settings),
                self.assertRaises(searxng_search_provider._SearxngSearchOperationFailure),
            ):
                searxng_search_url(settings)

    def test_every_normalized_endpoint_passes_parent_and_child_transport_checks(self) -> None:
        require_url = child_require_url()
        for _value, expected in ACCEPTED:
            with self.subTest(endpoint=expected):
                transport._require_searxng_url(expected)
                require_url(expected)
                self.assertEqual(urllib.parse.urlsplit(expected).path.rsplit("/", 1)[1], "search")


if __name__ == "__main__":
    unittest.main()
