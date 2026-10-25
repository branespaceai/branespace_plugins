"""classify() accepts exactly the documented requests and rejects everything around them."""

from __future__ import annotations

import unittest

from tests.policy import check_body, classify
from tests.support import (
    API,
    CONFIG_INDEX,
    FORMS,
    MAX_ARGUMENTS,
    PREFIX,
    VERSION_HEADER,
    body,
    compact,
    request,
)

_CONFIG = "/Users/alice/.config/brane-monday/monday.curl"
_HEAD = ("/usr/bin/curl", *PREFIX[1:CONFIG_INDEX], _CONFIG, *PREFIX[CONFIG_INDEX + 1 :])
_BOARD = "1234567890"
_ITEM = "2345678901"
_ITEM_BODY = body("ITEM", item=[_ITEM])
_CHECK = body("CHECK")


def _request(*tail: str) -> tuple[str, ...]:
    return (*_HEAD, *tail)


class AcceptedTests(unittest.TestCase):
    def test_concrete_requests_are_accepted(self) -> None:
        good = {
            _request("--json", _CHECK, API): "CHECK",
            _request("--json", body("BOARDS", page=3), API): "BOARDS",
            _request("--json", body("BOARD", board=[_BOARD]), API): "BOARD",
            _request("--json", body("ITEMS", board=[_BOARD]), API): "ITEMS",
            _request("--json", body("NEXT_ITEMS", cursor="MSw5NzI4MDA5MDAs"), API): "NEXT_ITEMS",
            _request("--json", _ITEM_BODY, API): "ITEM",
            _request("--json", body("SUBITEMS", item=[_ITEM]), API): "SUBITEMS",
            _request("--json", body("UPDATES", item=[_ITEM], page=4), API): "UPDATES",
            _request("--json", body("ASSETS", item=[_ITEM]), API): "ASSETS",
            _request("--json", body("CHANGE", board=_BOARD, item=_ITEM,
                                    values=compact({"text": "Ready"})), API): "CHANGE",
            _request("--json", body("CREATE", board=_BOARD, group="topics", name="New",
                                    values=compact({"status": {"index": 1}})), API): "CREATE",
            _request("--json", body("CREATE_NAME", board=_BOARD, group="topics", name="New"),
                     API): "CREATE_NAME",
            _request("--json", body("POST_UPDATE", item=_ITEM, body="<p>Done.</p>"), API):
                "POST_UPDATE",
        }
        for arguments, label in good.items():
            self.assertEqual(classify(arguments), label, arguments)
        self.assertEqual(sorted(good.values()), sorted(FORMS))
        linux = request("CHECK", curl="/usr/bin/curl",
                        config="/home/alice/.config/brane-monday/monday.curl")
        self.assertEqual(classify(linux), "CHECK")
        homebrew = ("/opt/homebrew/opt/curl/bin/curl", *_HEAD[1:], "--json", _CHECK, API)
        self.assertEqual(classify(homebrew), "CHECK")
        # Folders whose names only start like a refused one are other folders.
        for program in ("/usr/local/bin/curl", "/home/linuxbrew/.linuxbrew/bin/curl",
                        "/snap/bin/curl", "/nix/var/nix/profiles/default/bin/curl",
                        "/devtools/bin/curl", "/Users/SharedTools/bin/curl",
                        "/mediatools/bin/curl", "/run/current-system/sw/bin/curl",
                        "/Library/Cachesx/curl"):
            self.assertEqual(classify((program, *_HEAD[1:], "--json", _CHECK, API)), "CHECK",
                             program)


class RejectedShapeTests(unittest.TestCase):
    def test_rejected_shapes_stay_rejected(self) -> None:
        prefix = _HEAD
        item = ("--json", _ITEM_BODY, API)
        bad = (
            # Shells, environment assignments and other programs.
            ("/bin/sh", "-c", "command -v curl"),
            ("CURL_HOME=/tmp", *prefix, *item),
            ("/usr/bin/curl", "NAME=value", *prefix[1:], *item),
            ("curl", *prefix[1:], *item),
            ("/usr/bin/wget", *prefix[1:], *item),
            ("~/bin/curl", *prefix[1:], *item),
            ("/usr/local/../tmp/curl", *prefix[1:], *item),
            ("/usr/bin/./curl", *prefix[1:], *item),
            # curl from a folder that other accounts or removable disks can fill, in any case.
            *((program, *prefix[1:], *item) for program in (
                "/Users/Shared/curl", "/users/shared/bin/curl", "/tmp/curl", "/TMP/curl",
                "/private/tmp/curl", "/var/tmp/curl", "/dev/shm/curl", "/Volumes/Installer/curl",
                "/System/Volumes/Data/private/tmp/curl", "/System/Volumes/Data/Users/Shared/curl",
                "/media/alice/usb/curl", "/run/media/alice/usb/curl", "/Library/Caches/curl",
                "/library/appstore/curl", "/.vol/16777229/116681245/curl",
                "/.nofollow/private/tmp/curl", "/.resolve/1/2/curl", "/run/lock/curl",
                "/run/shm/curl")),
            # A missing, moved or changed prefix, version header or key file.
            ("/usr/bin/curl", *prefix[2:], *item),
            ("/usr/bin/curl", "--proto", "=https", "-q", *prefix[4:], *item),
            ("/usr/bin/curl", "--disable", *prefix[2:], *item),
            (*prefix[:3], "=https,file", *prefix[4:], *item),
            (*prefix[:7], "5", *prefix[8:], *item),
            (*prefix[:11], "600", *prefix[12:], *item),
            (*prefix[:11], "60", *prefix[12:], *item),
            (*prefix[:13], "70000000", *prefix[14:], *item),
            (*prefix[:15], "/Users/alice/.netrc", *prefix[16:], *item),
            (*prefix[:15], "~/.config/brane-monday/monday.curl", *prefix[16:], *item),
            (*prefix[:15], "/Users/alice/.config/brane-monday/../x/monday.curl", *prefix[16:],
             *item),
            (*prefix[:15], "/Users/alice/../bob/.config/brane-monday/monday.curl", *prefix[16:],
             *item),
            (*prefix[:15], "/Users/./alice/.config/brane-monday/monday.curl", *prefix[16:], *item),
            (*prefix[:15], "/Users/alice/.config/brane-notion/monday.curl", *prefix[16:], *item),
            (*prefix[:15], "/Users/alice/.config/brane-monday/monday.curl.bak", *prefix[16:],
             *item),
            (*prefix[:16], *item),
            (*prefix[:16], "-H", "API-Version: 2026-10", *item),
            (*prefix[:16], "-H", "API-Version: 2026-04", *item),
            (*prefix[:16], "-H", "API-Version:2026-07", *item),
            (*prefix[:16], "-H", "api-version: 2026-07", *item),
            (*prefix[:16], "--header", VERSION_HEADER, *item),
            (*prefix[:16], "-H" + VERSION_HEADER, *item),
            (*prefix[:14], *prefix[16:], "-K", _CONFIG, *item),
            (*prefix, "--max-time", "600", *item),
            (*prefix, "--proto", "=all", *item),
            (*prefix, "-q", *item),
            # A second -K, headers, other bodies, output and local files.
            (*prefix, "-K", "/Users/alice/.netrc", *item),
            (*prefix, "-H", "Idempotency-Key: 3f9c2a7e-5b1d-4c8f-a6e0-b2d4c6e8f0a1", *item),
            (*prefix, "-H", VERSION_HEADER, *item),
            (*prefix, "-H", "API-Version: 2026-10", *item),
            (*prefix, "-H", "Authorization: x", *item),
            (*prefix, "-H", "@" + _CONFIG, *item),
            (*prefix, "--json", "@" + _CONFIG, API),
            (*prefix, "--json", "@-", API),
            (*prefix, "--json", _ITEM_BODY, "--json", _ITEM_BODY, API),
            (*prefix, "-d", _ITEM_BODY, API),
            (*prefix, "--data-raw", _ITEM_BODY, API),
            (*prefix, "--data-binary", "@" + _CONFIG, API),
            (*prefix, "-F", "file=@" + _CONFIG, API + "/file"),
            (*prefix, "-T", _CONFIG, API),
            (*prefix, "--variable", "%HOME", *item),
            (*prefix, "--variable", "token@" + _CONFIG, "--expand-json", _ITEM_BODY, API),
            (*prefix, "-o", "/tmp/out", *item),
            (*prefix, "-O", *item),
            (*prefix, "-v", *item),
            (*prefix, "--trace-ascii", "-", *item),
            (*prefix, "-D", "-", *item),
            (*prefix, "-i", *item),
            (*prefix, "-w", "%{header_json}", *item),
            (*prefix, *item[:2], "-v", API),
            # Redirects, TLS, proxies, retries and parallel transfers.
            (*prefix, "-L", *item),
            (*prefix, "--location-trusted", *item),
            (*prefix, "-k", *item),
            (*prefix, "--cacert", "/tmp/ca.pem", *item),
            (*prefix, "-x", "http://127.0.0.1:8080", *item),
            (*prefix, "--resolve", "api.monday.com:443:203.0.113.5", *item),
            (*prefix, "--connect-to", "::evil.example:443", *item),
            (*prefix, "--retry", "3", *item),
            (*prefix, "-Z", *item),
            (*prefix, *item, "--next", *prefix[1:], *item),
            # Methods and other ways of sending.
            (*prefix, "-X", "POST", *item),
            (*prefix, "-X", "GET", *item),
            (*prefix, "-G", *item),
            (*prefix, "--url-query", "query=x", *item),
            (*prefix, *item[:2]),
            (*prefix, API),
            (*prefix, "--json", "BODY", API),
            # Other hosts, schemes, paths and a second URL.
            (*prefix, "--json", _ITEM_BODY, "https://evil.example.com/v2"),
            (*prefix, "--json", _ITEM_BODY, "http://api.monday.com/v2"),
            (*prefix, "--json", _ITEM_BODY, "https://api.monday.com.evil.example/v2"),
            (*prefix, "--json", _ITEM_BODY, "https://user@api.monday.com/v2"),
            (*prefix, "--json", _ITEM_BODY, "https://api.monday.com:8443/v2"),
            (*prefix, "--json", _ITEM_BODY, "https://API.monday.com/v2"),
            (*prefix, "--json", _ITEM_BODY, "https://api.monday.com/v2/"),
            (*prefix, "--json", _ITEM_BODY, "https://api.monday.com/v2/file"),
            (*prefix, "--json", _ITEM_BODY, "https://api.monday.com/v2/get_schema"),
            (*prefix, "--json", _ITEM_BODY, "https://api.monday.com/v2?x=1"),
            (*prefix, "--json", _ITEM_BODY, "https://api.monday.com/v2#x"),
            (*prefix, "--json", _ITEM_BODY, "https://api.monday.com/v1"),
            (*prefix, "--json", _ITEM_BODY, "https://api.monday.com/v2/../v1"),
            (*prefix, "--json", _ITEM_BODY, "https://auth.monday.com/oauth2/token"),
            (*prefix, "--json", _ITEM_BODY, "https://mcp.monday.com/mcp"),
            (*prefix, "--json", _ITEM_BODY, "https://files-monday-com.s3.amazonaws.com/x/y.png"),
            (*prefix, "--json", _ITEM_BODY, "file:///etc/passwd"),
            (*prefix, "--url", "https://evil.example.com/", *item),
            (*prefix, *item, API),
            (*prefix, "--json", _ITEM_BODY, API, "https://evil.example.com/v2"),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_key_files_outside_the_home_folder_are_rejected(self) -> None:
        for config in (
            "~/.config/brane-monday/monday.curl", ".config/brane-monday/monday.curl",
            "/Users/alice/.config/brane-monday/../x/monday.curl",
            "/Users/alice/../bob/.config/brane-monday/monday.curl",
            "/Users/./alice/.config/brane-monday/monday.curl",
            "/Users/alice/.config/brane-notion/monday.curl",
            "/Users/alice/.config/brane-monday/monday.curl.bak",
            "/Users/alice/x/.config/brane-monday/monday.curl",
            "/Users/Shared/.config/brane-monday/monday.curl",
            "/Users/shared/.config/brane-monday/monday.curl",
            "/tmp/.config/brane-monday/monday.curl", "/root/.config/brane-monday/monday.curl",
            "/Volumes/usb/.config/brane-monday/monday.curl",
            "/Users/al\u0456ce/.config/brane-monday/monday.curl",
            "/Users/alice\n/.config/brane-monday/monday.curl", "/Users/alice/.netrc", "",
        ):
            with self.assertRaises(AssertionError, msg=config):
                classify(request("CHECK", curl="/usr/bin/curl", config=config))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        # On a disk that ignores case, /usr/bin/env would run curl for CURL, which must not read
        # a real key file; a real curl never reads a file named CONFIG in the working folder.
        for arguments in (request("CHECK", config=_CONFIG), request("CHECK", curl="/usr/bin/curl"),
                          ("CURL", *_HEAD[1:], "--json", _CHECK, API)):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # A real command carries no placeholder in its body.
        real = {"curl": "/usr/bin/curl", "config": _CONFIG}
        values = compact({"text": "Ready"})
        for arguments in (
            request("BOARD", **real), request("ITEMS", **real), request("NEXT_ITEMS", **real),
            request("ITEM", **real), request("SUBITEMS", **real),
            request("UPDATES", **real), request("ASSETS", **real),
            request("CHANGE", **real), request("CHANGE", board=_BOARD, item=_ITEM, **real),
            request("CHANGE", item=_ITEM, values=values, **real),
            request("CHANGE", board=_BOARD, item=_ITEM, values=compact({"name": "NAME"}), **real),
            request("CREATE", board=_BOARD, name="New", values=values, **real),
            request("CREATE", board=_BOARD, group="topics", values=values, **real),
            request("CREATE", board=_BOARD, group="topics", name="New", **real),
            request("CREATE_NAME", board=_BOARD, group="topics", **real),
            request("POST_UPDATE", **real), request("POST_UPDATE", item=_ITEM, **real),
        ):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # The documents' placeholders stay accepted together, and real values in a real command.
        self.assertEqual(classify(request("CHANGE")), "CHANGE")
        self.assertEqual(classify(request("CHANGE", board=_BOARD, item=_ITEM, values=values,
                                          **real)), "CHANGE")
        self.assertEqual(classify(request("CHECK", **real)), "CHECK")

    def test_argument_limits(self) -> None:
        with self.assertRaises(AssertionError):
            classify(_request(*(["-q"] * 120), "--json", _CHECK, API))
        with self.assertRaises(AssertionError):
            classify(_request("--json", "{" + " " * 8192 + "}", API))
        # The home folder's name is free text, so only the per-argument cap bounds that path.
        prefix, suffix = "/Users/", "/.config/brane-monday/monday.curl"
        for size, accepted in ((8192, True), (8193, False)):
            config = prefix + "a" * (size - len(prefix) - len(suffix)) + suffix
            self.assertEqual(len(config), size)
            arguments = request("CHECK", curl="/usr/bin/curl", config=config)
            if accepted:
                self.assertEqual(classify(arguments), "CHECK")
            else:
                with self.assertRaises(AssertionError):
                    classify(arguments)

    def test_each_layer_refuses_on_its_own(self) -> None:
        # The body cap holds without the argument cap that classify() applies first: a change of
        # three long texts of three-byte characters passes every value rule, the cap of 3,000
        # characters too, but is over 8,192 bytes.
        values = compact({f"long{n}": {"text": "\u4e00" * 1000} for n in range(3)})
        text = body("CHANGE", board=_BOARD, item=_ITEM, values=values)
        self.assertGreater(len(text.encode("utf-8")), 8192)
        with self.assertRaisesRegex(AssertionError, "at most 8192 bytes"):
            check_body(text)
        shorter = body("CHANGE", board=_BOARD, item=_ITEM,
                       values=compact({f"long{n}": {"text": "\u00e9" * 1000} for n in range(3)}))
        self.assertEqual(check_body(shorter), "CHANGE")
        # The argument count cap is a margin: every form has exactly 21 arguments.
        for form in FORMS:
            self.assertEqual(len(request(form)), 21)
        self.assertLess(21, MAX_ARGUMENTS)
        # The tail is checked before the body, and the body before nothing else.
        with self.assertRaisesRegex(AssertionError, "tail"):
            classify(_request("--json", _ITEM_BODY, API + "/"))
        with self.assertRaisesRegex(AssertionError, "not one of the documents"):
            classify(_request("--json", _ITEM_BODY.replace("exclude_nonactive: true", "x: 1"), API))
        # The program, the key file and the placeholders each refuse on their own.
        for arguments, message in (
            (("/tmp/curl", *_HEAD[1:], "--json", _ITEM_BODY, API),
             "other accounts or removable disks"),
            (("/usr/local/../tmp/curl", *_HEAD[1:], "--json", _ITEM_BODY, API), "absolute path"),
            (request("CHECK", curl="/usr/bin/curl",
                     config="/tmp/.config/brane-monday/monday.curl"), "home folder"),
            (request("CHECK", config=_CONFIG), "CURL is a placeholder"),
            (request("CHECK", curl="/usr/bin/curl"), "CONFIG is a placeholder"),
            (_request("--json", body("ITEM"), API), "no placeholder in its body"),
            (_request("--json", body("POST_UPDATE", item=_ITEM), API),
             "no placeholder in its body"),
        ):
            with self.assertRaisesRegex(AssertionError, message, msg=arguments):
                classify(arguments)


if __name__ == "__main__":
    unittest.main()
