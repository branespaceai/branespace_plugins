"""classify() accepts exactly the documented requests and rejects everything around them."""

from __future__ import annotations

import unittest

from tests.policy import _ID, _ROUTES, check_body, check_cursor, check_property_id, classify
from tests.support import API, BODIES, PREFIX, TAILS, VERSION_HEADER, compact, paragraph, split_note

_CONFIG = "/Users/alice/.config/brane-notion/notion.curl"
_HEAD = ("CURL", *PREFIX[1:15], _CONFIG, *PREFIX[16:])
_PAGE = "59833787-2cf9-4fdf-8782-e53db20768a5"
_SOURCE = "1f2e3d4c-5b6a-4798-8a7b-6c5d4e3f2a1b"
_CURSOR = "c02fc1d3-db8b-45c5-a222-27595b15aea7"
_SEARCH = compact(BODIES["SEARCH_BODY"]).replace('"TEXT"', '"Project plan"')
_PAGING = ("--url-query", "page_size=50")


def _request(*tail: str) -> tuple[str, ...]:
    return (*_HEAD, *tail)


class AcceptedTests(unittest.TestCase):
    def test_concrete_requests_are_accepted(self) -> None:
        good = {
            _request(API + "users/me"): "whoami",
            _request("--json", _SEARCH, API + "search"): "search",
            _request(API + f"pages/{_PAGE}"): "read page",
            _request(API + f"pages/{_PAGE}/markdown"): "read markdown",
            _request(API + f"databases/{_PAGE}"): "read database",
            _request(API + f"data_sources/{_SOURCE}"): "read data source",
            _request(API + f"blocks/{_PAGE}"): "read block",
            _request(*_PAGING, API + f"blocks/{_PAGE}/children"): "read children",
            _request(*_PAGING, "--url-query", f"start_cursor={_CURSOR}",
                     API + f"blocks/{_PAGE}/children"): "read children",
            _request(*_PAGING, API + f"pages/{_PAGE}/properties/title"): "read property",
            _request(*_PAGING, API + f"pages/{_PAGE}/properties/f%5C%5C%3Ap"): "read property",
            _request(*_PAGING, API + f"pages/{_PAGE}/properties/{_CURSOR}"): "read property",
            _request(*_PAGING, "--url-query", "start_cursor=" + "a" * 2048,
                     API + f"pages/{_PAGE}/properties/%3BKmA"): "read property",
            _request("--json", compact(BODIES["QUERY_BODY"]),
                     API + f"data_sources/{_SOURCE}/query"): "query rows",
            _request("-X", "PATCH", "--json", "NOTE_BODY", API + f"blocks/{_PAGE}/children"):
                "append note",
            _request("--json", "CHILD_PAGE_BODY", API + "pages"): "create child page",
        }
        for arguments, label in good.items():
            self.assertEqual(classify(arguments), label, arguments)
        linux = ("/usr/bin/curl", *PREFIX[1:15], "/home/alice/.config/brane-notion/notion.curl",
                 *PREFIX[16:], API + "users/me")
        self.assertEqual(classify(linux), "whoami")
        homebrew = ("/opt/homebrew/opt/curl/bin/curl", *_HEAD[1:], API + "users/me")
        self.assertEqual(classify(homebrew), "whoami")

    def test_cursor_and_property_id_rules(self) -> None:
        for cursor in ("CURSOR", _CURSOR, "a", "a" * 2048, "eyJhIjoxfQ==", "a+b/c=d:e~f!#$%&'()*,.;<>?@[]^_`{|}"):
            check_cursor(cursor)
        for cursor in ("", "a" * 2049, "a b", 'a"b', "a\\b", "a\nb", "caf\u00e9", None, 5):
            with self.assertRaises(AssertionError, msg=cursor):
                check_cursor(cursor)
        for value in ("PROPERTY_ID", "title", "f%5C%5C%3Ap", "%3BKmA", "a.b", "(x)!*~'_-", "a" * 100):
            check_property_id(value)
        for value in ("", ".", "..", "%2E", "%2e%2E", "a%2Fb", "a%2fb", "a%0Ab", "a%7f", "a%zz",
                      "a%4", "a%", "a b", "a?b", "a#b", "a[b]", "a{b}", "a\\b", "a" * 101):
            with self.assertRaises(AssertionError, msg=value):
                check_property_id(value)


class RejectedShapeTests(unittest.TestCase):
    def test_rejected_shapes_stay_rejected(self) -> None:
        prefix = _HEAD
        page = API + f"pages/{_PAGE}"
        search = ("--json", _SEARCH, API + "search")
        children = API + f"blocks/{_PAGE}/children"
        bad = (
            # Shells, environment assignments and other programs.
            ("/bin/sh", "-c", "command -v curl"),
            ("CURL_HOME=/tmp", *prefix, page),
            ("CURL", "NAME=value", *prefix[1:], page),
            ("curl", *prefix[1:], page),
            ("/usr/bin/wget", *prefix[1:], page),
            ("~/bin/curl", *prefix[1:], page),
            # A missing, moved or changed prefix, version header or key file.
            ("CURL", *prefix[2:], page),
            ("CURL", "--proto", "=https", "-q", *prefix[4:], page),
            ("CURL", "--disable", *prefix[2:], page),
            (*prefix[:3], "=https,file", *prefix[4:], page),
            (*prefix[:7], "5", *prefix[8:], page),
            (*prefix[:11], "600", *prefix[12:], page),
            (*prefix[:11], "60", *prefix[12:], page),
            (*prefix[:13], "70000000", *prefix[14:], page),
            (*prefix[:15], "/Users/alice/.netrc", *prefix[16:], page),
            (*prefix[:15], "~/.config/brane-notion/notion.curl", *prefix[16:], page),
            (*prefix[:15], "/Users/alice/.config/brane-notion/../x/notion.curl", *prefix[16:], page),
            (*prefix[:15], "/Users/alice/.config/brane-firecrawl/notion.curl", *prefix[16:], page),
            (*prefix[:16], page),
            (*prefix[:16], "-H", "Notion-Version: 2022-06-28", page),
            (*prefix[:16], "-H", "Notion-Version: 2025-09-03", page),
            (*prefix[:16], "-H", "Notion-Version:2026-03-11", page),
            (*prefix[:16], "--header", VERSION_HEADER, page),
            (*prefix[:16], "-H" + VERSION_HEADER, page),
            (*prefix[:14], *prefix[16:], "-K", _CONFIG, page),
            (*prefix, "--max-time", "600", page),
            (*prefix, "--proto", "=all", page),
            (*prefix, "-q", page),
            # A second -K, headers, other bodies, output and local files.
            (*prefix, "-K", "/Users/alice/.netrc", page),
            (*prefix, "-H", "Notion-Beta: views=2026-03-11", page),
            (*prefix, "-H", VERSION_HEADER, page),
            (*prefix, "-H", "Notion-Version: 2022-06-28", page),
            (*prefix, "-H", "Authorization: Bearer x", page),
            (*prefix, "-H", "@" + _CONFIG, page),
            (*prefix, "-H", "Idempotency-Key: x", "-X", "PATCH", "--json", "NOTE_BODY", children),
            (*prefix, "--json", "@" + _CONFIG, API + "search"),
            (*prefix, "--json", "@-", API + "search"),
            (*prefix, "--json", _SEARCH, "--json", _SEARCH, API + "search"),
            (*prefix, "-d", _SEARCH, API + "search"),
            (*prefix, "--data-raw", _SEARCH, API + "search"),
            (*prefix, "--data-binary", "@" + _CONFIG, API + "search"),
            (*prefix, "-F", "file=@" + _CONFIG, API + "pages"),
            (*prefix, "-T", _CONFIG, API + "pages"),
            (*prefix, "--variable", "%HOME", page),
            (*prefix, "-o", "/tmp/out", page),
            (*prefix, "-O", page),
            (*prefix, "-v", page),
            (*prefix, "--trace-ascii", "-", page),
            (*prefix, "-D", "-", page),
            (*prefix, "-i", page),
            (*prefix, "-w", "%{header_json}", page),
            # Redirects, TLS, proxies, retries and parallel transfers.
            (*prefix, "-L", page),
            (*prefix, "--location-trusted", page),
            (*prefix, "-k", page),
            (*prefix, "--cacert", "/tmp/ca.pem", page),
            (*prefix, "-x", "http://127.0.0.1:8080", page),
            (*prefix, "--resolve", "api.notion.com:443:203.0.113.5", page),
            (*prefix, "--connect-to", "::evil.example:443", page),
            (*prefix, "--retry", "3", page),
            (*prefix, "-Z", page),
            (*prefix, page, "--next", *prefix[1:], page),
            # Other hosts, schemes, versions and a second URL.
            (*prefix, "https://evil.example.com/v1/users/me"),
            (*prefix, "http://api.notion.com/v1/users/me"),
            (*prefix, "https://api.notion.com.evil.example/v1/users/me"),
            (*prefix, "https://user@api.notion.com/v1/users/me"),
            (*prefix, "https://api.notion.com:8443/v1/users/me"),
            (*prefix, "https://API.notion.com/v1/users/me"),
            (*prefix, "https://api.notion.com/v2/users/me"),
            (*prefix, "https://api.notion.com/admin/v1/users"),
            (*prefix, "https://api.notion.com/v1/../admin/users"),
            (*prefix, "https://mcp.notion.com/mcp"),
            (*prefix, f"https://app.notion.com/p/{_PAGE.replace('-', '')}"),
            (*prefix, "https://prod-files-secure.s3.us-west-2.amazonaws.com/x/y.png"),
            (*prefix, "file:///etc/passwd"),
            (*prefix, "--url", "https://evil.example.com/", page),
            (*prefix, page, page),
            (*prefix, API + "users/me", API + "search"),
            # Routes the skill never calls.
            (*prefix, API + "users"),
            (*prefix, API + f"users/{_PAGE}"),
            (*prefix, API + "comments"),
            (*prefix, "--json", '{"parent":{"page_id":"' + _PAGE + '"}}', API + "comments"),
            (*prefix, API + "file_uploads"),
            (*prefix, "--json", "{}", API + "file_uploads"),
            (*prefix, API + "oauth/token"),
            (*prefix, "--json", "{}", API + "oauth/introspect"),
            (*prefix, API + "views"),
            (*prefix, API + f"views/{_PAGE}"),
            (*prefix, "--json", compact(BODIES["QUERY_BODY"]), API + f"databases/{_PAGE}/query"),
            (*prefix, "--json", "{}", API + f"pages/{_PAGE}/move"),
            (*prefix, API + f"pages/{_PAGE}/markdown?include_transcript=true"),
            (*prefix, API + f"pages/{_PAGE}?filter_properties=title"),
            (*prefix, API + f"blocks/{_PAGE}/children?page_size=100"),
            (*prefix, API + f"data_sources/{_SOURCE}/templates"),
            (*prefix, API + f"data_sources/{_SOURCE}/query"),
            (*prefix, API + "search"),
            (*prefix, API + "pages"),
            (*prefix, API + "pages/"),
            (*prefix, API + f"blocks/{_PAGE}/children"),
            (*prefix, API + f"pages/{_PAGE}/properties"),
            (*prefix, API + f"pages/{_PAGE}/properties/title"),
            (*prefix, API + f"pages/{_PAGE}/properties/a/b"),
            # IDs of other shapes.
            (*prefix, API + f"pages/{_PAGE.replace('-', '')}"),
            (*prefix, API + f"pages/{_PAGE.upper()}"),
            (*prefix, API + f"pages/{_PAGE}x"),
            (*prefix, API + "pages/Project-plan"),
            (*prefix, API + "pages/123-456-789"),
            (*prefix, API + f"pages/{{{_PAGE},x}}"),
            (*prefix, API + f"pages/[{_PAGE}]"),
            # Methods: only PATCH, and only on the append form with a body.
            (*prefix, "-X", "PATCH", "--json", "{}", page),
            (*prefix, "-X", "PATCH", "--json", '{"in_trash":true}', page),
            (*prefix, "-X", "PATCH", "--json", '{"is_archived":true}', page),
            (*prefix, "-X", "PATCH", "--json", "{}", API + f"blocks/{_PAGE}"),
            (*prefix, "-X", "PATCH", "--json", '{"type":"insert_content"}',
             API + f"pages/{_PAGE}/markdown"),
            (*prefix, "-X", "PATCH", "--json", "{}", API + f"databases/{_PAGE}"),
            (*prefix, "-X", "PATCH", "--json", "{}", API + f"data_sources/{_SOURCE}"),
            (*prefix, "-X", "DELETE", API + f"blocks/{_PAGE}"),
            (*prefix, "-X", "DELETE", page),
            (*prefix, "-X", "GET", page),
            (*prefix, "-X", "PUT", "--json", "NOTE_BODY", children),
            (*prefix, "-X", "POST", "--json", "NOTE_BODY", children),
            (*prefix, "-X", "PATCH", children),
            (*prefix, "-X", "PATCH", "--json", "NOTE_BODY", API + "pages"),
            (*prefix, "-XPATCH", "--json", "NOTE_BODY", children),
            (*prefix, "--request", "PATCH", "--json", "NOTE_BODY", children),
            (*prefix, "--json", "NOTE_BODY", "-X", "PATCH", children),
            (*prefix, "-X", "PATCH", "-X", "PATCH", "--json", "NOTE_BODY", children),
            (*prefix, "--json", "NOTE_BODY", children),
            (*prefix, "--json", "{}", page),
            (*prefix, "--json", "{}", API + f"databases/{_PAGE}"),
            (*prefix, "--json", "{}", API + f"data_sources/{_SOURCE}"),
            (*prefix, "--json", "{}", API + "databases"),
            (*prefix, "--json", "{}", API + "data_sources"),
            # Paging: only page_size=50, then at most one start_cursor.
            (*prefix, "--url-query", "page_size=100", children),
            (*prefix, "--url-query", "page_size=20", children),
            (*prefix, "--url-query", "start_cursor=" + _CURSOR, children),
            (*prefix, *_PAGING, *_PAGING, children),
            (*prefix, *_PAGING, "--url-query", "start_cursor=", children),
            (*prefix, *_PAGING, "--url-query", "start_cursor=a b", children),
            (*prefix, *_PAGING, "--url-query", "start_cursor=" + "a" * 2049, children),
            (*prefix, *_PAGING, "--url-query", "@" + _CONFIG, children),
            (*prefix, *_PAGING, "--url-query", "start_cursor@" + _CONFIG, children),
            (*prefix, *_PAGING, "--url-query", "+start_cursor=x", children),
            (*prefix, *_PAGING, "--url-query", "include_transcript=true",
             API + f"pages/{_PAGE}/markdown"),
            (*prefix, *_PAGING, "--url-query", "filter_properties=title", page),
            (*prefix, *_PAGING, page),
            (*prefix, *_PAGING, API + f"pages/{_PAGE}/markdown"),
            (*prefix, "--url-query", "block_id=" + _PAGE, *_PAGING, API + "comments"),
            (*prefix, "-G", *_PAGING, children),
            (*prefix, "-G", *search),
            # Bodies on reads and on the wrong route.
            (*prefix, "--json", _SEARCH, page),
            (*prefix, "--json", _SEARCH, API + "users/me"),
            (*prefix, "--json", "QUERY_BODY", API + "search"),
            (*prefix, "--json", "SEARCH_BODY", API + f"data_sources/{_SOURCE}/query"),
            (*prefix, "--json", "CHILD_PAGE_BODY", API + "search"),
            (*prefix, "-X", "PATCH", "--json", "CHILD_PAGE_BODY", children),
            (*prefix, "--json", "BODY", API + "search"),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_argument_limits(self) -> None:
        with self.assertRaises(AssertionError):
            classify(_request(*(["-q"] * 120), API + "users/me"))
        with self.assertRaises(AssertionError):
            classify(_request("--json", "{" + " " * 8192 + "}", API + "search"))
        # The key file's folders are free text, so only the per-argument cap bounds that path.
        for size, accepted in ((8192, True), (8193, False)):
            config = "/" + "a" * (size - len("//.config/brane-notion/notion.curl")) + "/"
            config += ".config/brane-notion/notion.curl"
            self.assertEqual(len(config), size)
            request = ("CURL", *PREFIX[1:15], config, *PREFIX[16:], API + "users/me")
            if accepted:
                self.assertEqual(classify(request), "whoami")
            else:
                with self.assertRaises(AssertionError):
                    classify(request)

    def test_each_layer_refuses_on_its_own(self) -> None:
        # The body cap holds without the argument cap that classify() applies first: a note of
        # 2,801 three-byte characters passes every text rule but is over 8,192 bytes.
        text = "\u4e2d" * 2800 + "x\n\n[branespace-notion:" + "0" * 32 + "]"
        body = compact({"children": [paragraph(*split_note(text))], "position": {"type": "end"}})
        self.assertGreater(len(body.encode("utf-8")), 8192)
        with self.assertRaises(AssertionError):
            check_body("append note", body)
        shorter = body.replace("\u4e2d" * 200, "", 1)
        self.assertEqual(check_body("append note", shorter), "append note")
        # The argument count cap is a margin: the longest form is far shorter.
        longest = max(len(tail) for tail in TAILS.values()) + 2
        self.assertLess(len(PREFIX) + longest, 128)
        # The route's character set refuses a query string before any route pattern is tried,
        # and no route pattern would accept one either.
        for route in ("pages/ID/markdown?include_transcript=true", "blocks/ID/children?page_size=100",
                      "users/me#x", "pages/ID/properties/a b"):
            with self.assertRaisesRegex(AssertionError, "characters outside", msg=route):
                classify((*PREFIX, API + route))
        for pattern, _, name in _ROUTES:
            for suffix in ("?include_transcript=true", "?x", "#x", "/"):
                sample = {"read property": "pages/ID/properties/title"}.get(
                    name, pattern.pattern.replace(_ID, "ID"))
                self.assertIsNone(pattern.fullmatch(sample + suffix), (name, suffix))
                self.assertIsNotNone(pattern.fullmatch(sample), name)


if __name__ == "__main__":
    unittest.main()
