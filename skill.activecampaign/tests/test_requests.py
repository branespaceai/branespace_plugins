"""classify() accepts the documented requests and refuses everything that reaches past them."""

from __future__ import annotations

import unittest

from tests.policy import check_api, classify
from tests.support import (
    MAX_SEARCH,
    OFFSETS,
    PREFIX,
    QUERY_NAMES,
    compact,
    request,
)

CURL = "/usr/bin/curl"
CONFIG = "/Users/alice/.config/brane-activecampaign/activecampaign.curl"
LINUX_CONFIG = "/home/bob/.config/brane-activecampaign/activecampaign.curl"
API = "https://example.api-us1.com"
MARKER = "[branespace-activecampaign:" + "3f9c2a7e5b1d4c8fa6e0b2d4c6e8f0a1" + "]"
NOTE = compact({"note": {"note": "Called.\n\n" + MARKER}})


def real(form: str, *, api: str = API, config: str = CONFIG, curl: str = CURL,
         value: str | None = None, offset: str | None = None, **ids: str) -> tuple[str, ...]:
    """A request with real values; a search or a write gets a simple valid value by default."""
    if value is None:
        value = {
            "SEARCH_CONTACTS": "search=Jane Doe",
            "SEARCH_DEALS": "filters%5Bsearch%5D=Website redesign",
            "CREATE_CONTACT": compact({"contact": {"email": "jane.doe@example.com"}}),
            "UPDATE_CONTACT": compact({"contact": {"phone": "+1 555 010 0199"}}),
            "CREATE_DEAL": compact({"deal": {
                "title": "Website redesign", "description": MARKER, "contact": "42",
                "value": 1250000, "currency": "usd", "group": "1", "stage": "2",
                "owner": "5"}}),
            "UPDATE_DEAL": compact({"deal": {"value": 1400000}}),
            "ADD_CONTACT_NOTE": NOTE,
            "ADD_DEAL_NOTE": NOTE,
        }.get(form)
    return request(form, curl=curl, config=config, api=api, value=value, offset=offset, **ids)


class AcceptedTests(unittest.TestCase):
    def test_each_form_with_real_values(self) -> None:
        for form, ids in (
            ("ME", {}), ("USERS", {}), ("PIPELINES", {}), ("SEARCH_CONTACTS", {}),
            ("CONTACT", {"CONTACT_ID": "42"}), ("CONTACT_NOTES", {"CONTACT_ID": "42"}),
            ("SEARCH_DEALS", {}), ("DEAL", {"DEAL_ID": "7"}), ("DEAL_NOTES", {"DEAL_ID": "7"}),
            ("CREATE_CONTACT", {}), ("UPDATE_CONTACT", {"CONTACT_ID": "42"}), ("CREATE_DEAL", {}),
            ("UPDATE_DEAL", {"DEAL_ID": "7"}), ("ADD_CONTACT_NOTE", {"CONTACT_ID": "42"}),
            ("ADD_DEAL_NOTE", {"DEAL_ID": "7"}),
        ):
            self.assertEqual(classify(real(form, **ids)), form)
            self.assertEqual(classify(real(form, config=LINUX_CONFIG, **ids)), form)

    def test_account_addresses(self) -> None:
        for api in (
            "https://example.api-us1.com", "https://acme-corp.api-us1.com",
            "https://a.api-us1.com", "https://123.api-us1.com", "https://a1-b2-c3.api-us1.com",
            "https://" + "a" * 63 + ".api-us1.com",
        ):
            self.assertEqual(classify(real("ME", api=api)), "ME", api)
            self.assertEqual(check_api(api), api[len("https://") : -len(".api-us1.com")])

    def test_later_pages(self) -> None:
        for form, offsets in OFFSETS.items():
            for offset in offsets:
                self.assertEqual(classify(real(form, offset=offset)), form)
        self.assertEqual(OFFSETS, {"USERS": ("100", "200", "300"),
                                   "SEARCH_CONTACTS": ("20", "40", "60"),
                                   "SEARCH_DEALS": ("20", "40", "60")})

    def test_ids(self) -> None:
        for value in ("1", "42", "9999999999", "1000000000"):
            self.assertEqual(classify(real("CONTACT", CONTACT_ID=value)), "CONTACT")
            self.assertEqual(classify(real("DEAL_NOTES", DEAL_ID=value)), "DEAL_NOTES")

    def test_searches(self) -> None:
        for form, name in QUERY_NAMES.items():
            for text in (
                "Jane", "jane.doe@example.com", "+44 20 7946 0000", "O'Brien & Sons",
                "Gr\xfc\xdfe K\xf6ln", "x" * MAX_SEARCH, "a=b", "100%", "C:\\Users",
                "[branespace-activecampaign:", "@example.com",
            ):
                self.assertEqual(classify(real(form, value=name + text)), form, text)

    def test_curl_paths_and_homes(self) -> None:
        for curl in ("/usr/bin/curl", "/opt/homebrew/bin/curl", "/usr/local/bin/curl",
                     "/home/linuxbrew/.linuxbrew/bin/curl", "/Users/alice/bin/curl"):
            self.assertEqual(classify(real("ME", curl=curl)), "ME")
        # A folder whose name only begins like a refused one is not refused.
        for curl in ("/mntdata/bin/curl", "/networks/curl", "/Networking/curl", "/netbsd/curl", "/procfs/curl",
                     "/proc2/curl", "/tmpfs/curl", "/media2/curl", "/devices/curl", "/variable/curl",
                     "/privatebin/curl", "/Volumes2/curl"):
            self.assertEqual(classify(real("ME", curl=curl)), "ME", curl)
        for config in ("/Users/a.b-c_d/.config/brane-activecampaign/activecampaign.curl",
                       "/home/x/.config/brane-activecampaign/activecampaign.curl"):
            self.assertEqual(classify(real("ME", config=config)), "ME")

    def test_placeholders_go_together(self) -> None:
        for form, ids in (("ME", {}), ("CONTACT", {"CONTACT_ID": "CONTACT_ID"}),
                          ("SEARCH_DEALS", {}), ("UPDATE_DEAL", {"DEAL_ID": "DEAL_ID"}),
                          ("ADD_CONTACT_NOTE", {"CONTACT_ID": "CONTACT_ID"})):
            self.assertEqual(classify(request(form, **ids)), form)


class RefusedTests(unittest.TestCase):
    def assertRefused(self, arguments: tuple) -> None:  # noqa: N802
        with self.assertRaises(AssertionError, msg=repr(arguments)):
            classify(arguments)

    def test_api_addresses(self) -> None:
        # The address comes from the user: every scheme, host, user name, port, path and
        # look-alike trick is refused, so that the key goes only to the account's own address.
        refused = (
            "http://example.api-us1.com", "HTTPS://example.api-us1.com",
            "https:/example.api-us1.com", "https:///example.api-us1.com",
            "ftp://example.api-us1.com", "file://example.api-us1.com",
            "https://Example.api-us1.com", "https://EXAMPLE.api-us1.com",
            "https://example.API-US1.com", "https://example.api-us1.COM",
            "https://user@example.api-us1.com", "https://user:pass@example.api-us1.com",
            "https://example.api-us1.com@evil.example", "https://evil.example@example.api-us1.com",
            "https://example.api-us1.com:443", "https://example.api-us1.com:8443",
            "https://example.api-us1.com:", "https://example.api-us1.com/",
            "https://example.api-us1.com/api/3", "https://example.api-us1.com/x",
            "https://example.api-us1.com.", "https://example.api-us1.com..",
            "https://example.api-us1.com.evil.example", "https://evil.example/.api-us1.com",
            "https://evil.example#.api-us1.com", "https://evil.example?.api-us1.com",
            "https://evil.example\\.api-us1.com", "https://evil.example%2f.api-us1.com",
            "https://example%2eapi-us1.com", "https://example.api-us1.com%00",
            "https://example-.api-us1.com", "https://-example.api-us1.com",
            "https://ex--ample.api-us1.com", "https://xn--exmple-cua.api-us1.com",
            "https://a.b.api-us1.com", "https://.api-us1.com", "https://api-us1.com",
            "https://exam_ple.api-us1.com", "https://exa mple.api-us1.com",
            "https://example.api-us1.com ", " https://example.api-us1.com",
            "https://ex\tample.api-us1.com", "https://example\n.api-us1.com",
            "https://*.api-us1.com", "https://" + "a" * 64 + ".api-us1.com",
            "https://example.api-usl.com", "https://example.api-us2.com",
            "https://example.api-eu1.com", "https://example.api-us1.co",
            "https://example.api-us1.com.co", "https://example.activehosted.com",
            "https://example.api-us1.net", "https://example-api-us1.com",
            "https://1.2.3.4", "https://[::1]", "https://localhost",
            # Look-alike and invisible characters, which the approval dialog shows as they are:
            # a Cyrillic a, the Kelvin sign, a zero-width space, a non-breaking hyphen, a
            # full-width full stop and a full-width digit one.
            "https://ex\U00000430mple.api-us1.com", "https://\U0000212aitchen.api-us1.com",
            "https://example\U0000200b.api-us1.com", "https://example.api\U00002011us1.com",
            "https://example\U0000ff0eapi-us1.com", "https://example.api-us\U0000ff11.com",
            "https://ex\N{LATIN SMALL LETTER A WITH ACUTE}mple.api-us1.com",
        )
        for api in refused:
            with self.assertRaises(AssertionError, msg=repr(api)):
                check_api(api)
            self.assertRefused(real("ME", api=api))
            self.assertRefused(real("ADD_CONTACT_NOTE", api=api, CONTACT_ID="42"))

    def test_other_routes(self) -> None:
        for route in (
            "users/me/", "users", "users?limit=50", "users/1", "users?limit=100&offset=400",
            "users?limit=100&offset=20", "users?limit=100&offset=", "dealGroups",
            "dealGroups?limit=100&offset=100", "dealGroups/1", "dealStages", "contacts",
            "contacts?limit=100", "contacts?limit=20&offset=80", "contacts?limit=20&offset=100",
            "contacts?limit=20&include=contactLists", "contacts?email=a%40b.c&limit=20",
            "contacts/42?include=deals", "contacts/042", "contacts/0", "contacts/12345678901",
            "contacts/42/", "contacts/42/contactTags", "contacts/42/contactLists",
            "contacts/42/fieldValues", "contacts/42/notes/1", "contacts/-1", "contacts/4 2",
            "contacts/\U00000664\U00000662", "deals", "deals?limit=20",
            "deals?filters%5Bsearch_field%5D=title&limit=20",
            "deals?filters%5Bsearch_field%5D=all&limit=100",
            "deals?filters%5Bsearch_field%5D=all&limit=20&filters%5Bstage%5D=1",
            "deals?filters[search_field]=all&limit=20", "deals/7/dealTasks", "deals/7/notes/1",
            "notes", "notes/1", "contactTags", "contactLists", "contactAutomations",
            "campaigns", "messages", "automations", "lists", "tags", "fieldValues", "fields",
            "dealCustomFieldMeta", "accounts", "accountContacts", "dealTasks", "webhooks",
            "groups", "settings/developer", "contact/sync", "import/bulk_import", "",
            "Users/me", "users/ME", "users/me#x", "users/me?x=1", "users//me", "users/./me",
            "users/../users/me", "users/me%00",
        ):
            self.assertRefused((*real("ME")[:-1], API + "/api/3/" + route))
        for path in ("/api/1/contacts", "/api/2/contacts", "/admin/api.php",
                     "/api/3/../1/contacts", "/API/3/users/me", "/api/3//users/me"):
            self.assertRefused((*real("ME")[:-1], API + path))

    def test_forms_never_trade_their_tails(self) -> None:
        url = API + "/api/3/"
        body = compact({"contact": {"firstName": "Jane"}})
        for tail in (
            # A read with a body or a search value, and a search or write without its option.
            ("--json", NOTE, url + "users/me"),
            ("--url-query", "search=Jane", url + "contacts/42"),
            ("--url-query", "search=Jane", url + "deals?filters%5Bsearch_field%5D=all&limit=20"),
            ("--url-query", "filters%5Bsearch%5D=Jane", url + "contacts?limit=20"),
            (url + "contacts",), (url + "deals",),
            # A create sent as an update, or an update sent as a create.
            ("-X", "PUT", "--json", body, url + "contacts"),
            ("--json", body, url + "contacts/42"),
            ("--json", compact({"deal": {"value": 1}}), url + "deals/7"),
            ("-X", "PUT", "--json", NOTE, url + "contacts/42/notes"),
            # Other methods and orders.
            ("-X", "DELETE", url + "contacts/42"), ("-X", "PATCH", "--json", body,
                                                     url + "contacts/42"),
            ("-X", "POST", "--json", body, url + "contacts/42"),
            ("-XPUT", "--json", body, url + "contacts/42"),
            ("--request", "PUT", "--json", body, url + "contacts/42"),
            ("--json", body, "-X", "PUT", url + "contacts/42"),
            ("-X", "put", "--json", body, url + "contacts/42"),
            ("-X", "GET", url + "users/me"),
        ):
            self.assertRefused((*real("ME")[:-1], *tail))

    def test_extra_or_changed_options(self) -> None:
        me = API + "/api/3/users/me"
        for tail in (
            ("-H", "Api-Token: ...", me), ("-v", me), ("-L", me), ("-K", CONFIG, me),
            ("--url", me, me), (me, me), ("-o", "/Users/alice/out", me), ("-k", me),
            ("--next", me), ("-G", me), ("-g", me), ("-i", me), ("--trace", "-", me),
            ("--url-query", "search=Jane", "--url-query", "search=Doe",
             API + "/api/3/contacts?limit=20"),
            ("--url-query", "@/etc/passwd", API + "/api/3/contacts?limit=20"),
            ("--json", "@/etc/passwd", API + "/api/3/contacts/42/notes"),
            ("--json", NOTE, "--json", NOTE, API + "/api/3/contacts/42/notes"),
            ("--json", NOTE, "-v", API + "/api/3/contacts/42/notes"),
            ("-d", NOTE, API + "/api/3/contacts/42/notes"),
            ("--data-binary", NOTE, API + "/api/3/contacts/42/notes"),
            ("-F", "note=@/etc/passwd", API + "/api/3/contacts/42/notes"),
        ):
            self.assertRefused((*real("ME")[:-1], *tail))

    def test_the_prefix_is_exact(self) -> None:
        base = list(real("ME"))
        changes = (
            lambda a: a.pop(1),  # no -q
            lambda a: a.insert(3, "-q"),  # -q not first
            lambda a: a.__setitem__(11, "600"),  # a longer --max-time
            lambda a: a.__setitem__(13, "70000000"),  # a larger --max-filesize
            lambda a: a.__setitem__(3, "=https,file"),  # another scheme
            lambda a: a.__setitem__(5, "+file"),  # another redirect scheme
            lambda a: a.__setitem__(7, "5"),  # redirects
            lambda a: a.__setitem__(slice(16, 16), ["--max-time", "600"]),  # given again
            lambda a: a.__setitem__(slice(16, 16), ["--proto", "+file"]),  # added to
            lambda a: a.__setitem__(8, "-s"),  # errors hidden
            lambda a: a.__setitem__(9, "--fail"),  # error bodies hidden
            lambda a: a.__setitem__(14, "--config"),  # the long name
        )
        for change in changes:
            arguments = list(base)
            change(arguments)
            self.assertRefused(tuple(arguments))
        self.assertRefused(("CURL_HOME=/tmp", *base))
        self.assertRefused(("/usr/bin/env", *base))
        self.assertEqual(base[1 : len(PREFIX) - 1], list(PREFIX[1:-1]))

    def test_curl_path(self) -> None:
        for curl in (
            "curl", "./curl", "bin/curl", "~/bin/curl", "/tmp/curl", "/private/tmp/curl",
            "/var/folders/x/curl", "/Volumes/USB/curl", "/System/Volumes/Data/Users/x/curl",
            "/media/usb/curl", "/run/media/u/usb/curl", "/run/shm/curl",
            "/proc/self/root/tmp/curl", "/proc/1/cwd/curl", "/mnt/usb/curl", "/mnt/c/curl",
            "/Network/Servers/x/curl", "/net/host/curl", "/Users/Shared/curl",
            "/users/shared/curl", "/Library/Caches/curl", "/Library/AppStore/curl", "/.vol/1/curl",
            "/usr/bin/../../tmp/curl", "/usr/bin/./curl", "/usr/bin/curl.exe", "/usr/bin/wget",
            "/bin/sh", "/usr/bin/curl ", "/usr/bin/cur\U0000217c",
        ):
            self.assertRefused(real("ME", curl=curl))

    def test_key_file_path(self) -> None:
        for config in (
            "~/.config/brane-activecampaign/activecampaign.curl",
            ".config/brane-activecampaign/activecampaign.curl",
            "/Users/Shared/.config/brane-activecampaign/activecampaign.curl",
            "/Users/shared/.config/brane-activecampaign/activecampaign.curl",
            "/tmp/.config/brane-activecampaign/activecampaign.curl",
            "/root/.config/brane-activecampaign/activecampaign.curl",
            "/Users/alice/.config/brane-activecampaign/ActiveCampaign.curl",
            "/Users/alice/.config/brane-activecampaign/key.curl",
            "/Users/alice/.config/brane-deepl/free.curl",
            "/Users/alice/.config/brane-activecampaign/../brane-activecampaign/activecampaign.curl",
            "/Users/../alice/.config/brane-activecampaign/activecampaign.curl",
            "/Users/alice/x/.config/brane-activecampaign/activecampaign.curl",
            "/Users/alice/.curlrc", "/Users/al ice/.config/brane-activecampaign/activecampaign.curl",
            "/Users/../.config/brane-activecampaign/activecampaign.curl",
            "/home/./.config/brane-activecampaign/activecampaign.curl",
        ):
            self.assertRefused(real("ME", config=config))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        self.assertRefused(request("ME", config=CONFIG))
        self.assertRefused(request("ME", curl=CURL))
        self.assertRefused(request("ME", api=API))
        self.assertRefused(request("ME", curl=CURL, config=CONFIG))
        self.assertRefused(real("CONTACT", CONTACT_ID="CONTACT_ID"))
        self.assertRefused(real("SEARCH_CONTACTS", value="search=TEXT"))
        self.assertRefused(real("SEARCH_DEALS", value="filters%5Bsearch%5D=TEXT"))
        self.assertRefused(real("ADD_CONTACT_NOTE", value="NOTE_BODY", CONTACT_ID="42"))
        self.assertRefused(real("UPDATE_DEAL", value="DEAL_UPDATE_BODY", DEAL_ID="7"))
        self.assertRefused(request("ADD_DEAL_NOTE", value="CONTACT_BODY", DEAL_ID="DEAL_ID"))

    def test_search_values(self) -> None:
        for form, name in QUERY_NAMES.items():
            other = next(value for key, value in QUERY_NAMES.items() if key != form)
            for value in (
                other + "Jane", "Jane", "@/etc/passwd", "+search=Jane", "search", "=Jane",
                "search =Jane", "Search=Jane", "filters[search]=Jane",
                "filters%5bsearch%5d=Jane", name, name + " Jane", name + "Jane ",
                name + 'Jane "Doe"', name + "Jane\nDoe", name + "Jane\tDoe",
                name + "Jane\U0000200bDoe", name + "x" * (MAX_SEARCH + 1),
                name + "Jane\U0000202eeoD", name + "\U00003164", name + "TEXT",
            ):
                self.assertRefused(real(form, value=value))

    def test_argument_limits(self) -> None:
        me = real("ME")
        self.assertRefused((*me[:-1], *(["-q"] * 120), me[-1]))
        long_note = compact({"note": {"note": "x" * 8200 + "\n\n" + MARKER}})
        self.assertRefused(real("ADD_CONTACT_NOTE", value=long_note, CONTACT_ID="42"))


if __name__ == "__main__":
    unittest.main()
