"""classify() accepts the documented requests and refuses everything that reaches past them."""

from __future__ import annotations

import unittest

from tests.policy import check_query, check_url, classify
from tests.support import (
    EXPORT_FORMATS,
    FORMS,
    LOCAL_API,
    LOCAL_PREFIX,
    MAX_ARGUMENT_BYTES,
    PAGE_SIZES,
    ROUTE_NAMES,
    WEB_API,
    WEB_PREFIX,
    request,
    url,
)

CURL = "/usr/bin/curl"
CONFIG = "/Users/alice/.config/brane-zotero/zotero.curl"
LINUX_CONFIG = "/home/bob/.config/brane-zotero/zotero.curl"
ITEM = "ABCD2345"
OTHER = "WXYZ6789"
COLLECTION = "QRST2345"
LIBRARIES = {"LOCAL": "users/0", "WEB": "users/1234567"}
# A fake API key in Zotero's shape, built from pieces so that no file holds a key-shaped run.
FAKE_KEY = "AbCdEfGhIjKl" + "MnOpQrStUvWx"
# The values each form's URL takes, filled in with real values.
VALUES = {
    "GROUPS": {},
    "SEARCH": {"QUERY": "climate%20adaptation", "QMODE": "titleCreatorYear", "START": "0"},
    "ITEM": {"ITEM_KEY": ITEM},
    "COLLECTIONS": {"START": "0"},
    "SUBCOLLECTIONS": {"COLLECTION_KEY": COLLECTION, "START": "0"},
    "COLLECTION_ITEMS": {"COLLECTION_KEY": COLLECTION, "START": "0"},
    "CITE": {"ITEM_KEYS": f"{ITEM},{OTHER}", "STYLE": "apa", "LOCALE": "en-US"},
    "BIB": {"ITEM_KEYS": ITEM, "STYLE": "modern-language-association", "LOCALE": "de-DE"},
    "EXPORT": {"ITEM_KEYS": ITEM, "EXPORT_FORMAT": "bibtex"},
}


def real(route: str, form: str, *, config: str = CONFIG, curl: str = CURL,
         **values: str) -> tuple[str, ...]:
    """A filled-in request for one form on one route, with real values everywhere."""
    filled = dict(VALUES[form], **values)
    if form == "GROUPS":
        if route == "WEB":
            filled.setdefault("USER_ID", "1234567")
    else:
        filled.setdefault("LIBRARY", LIBRARIES[route])
    return request(route, form, config=config, curl=curl, **filled)


def web_url(form: str, **values: str) -> str:
    return real("WEB", form, **values)[-1]


def local_url(form: str, **values: str) -> str:
    return real("LOCAL", form, **values)[-1]


class AcceptedTests(unittest.TestCase):
    def test_each_form_on_each_route_with_real_values(self) -> None:
        for route in ROUTE_NAMES:
            for form in FORMS:
                self.assertEqual(classify(real(route, form)), (route, form))
        for form in FORMS:
            self.assertEqual(classify(real("WEB", form, config=LINUX_CONFIG)), ("WEB", form))

    def test_placeholders_go_together(self) -> None:
        for route in ROUTE_NAMES:
            for form in FORMS:
                self.assertEqual(classify(request(route, form)), (route, form))

    def test_group_libraries(self) -> None:
        for route in ROUTE_NAMES:
            for form in FORMS:
                if form != "GROUPS":
                    self.assertEqual(classify(real(route, form, LIBRARY="groups/2829873")),
                                     (route, form))
        self.assertEqual(classify(real("WEB", "ITEM", LIBRARY="groups/1")), ("WEB", "ITEM"))
        self.assertEqual(classify(real("WEB", "ITEM", LIBRARY="users/9999999999")),
                         ("WEB", "ITEM"))

    def test_every_documented_value(self) -> None:
        for route in ROUTE_NAMES:
            for qmode in ("titleCreatorYear", "everything"):
                self.assertEqual(classify(real(route, "SEARCH", QMODE=qmode))[1], "SEARCH")
            for export in EXPORT_FORMATS:
                self.assertEqual(classify(real(route, "EXPORT", EXPORT_FORMAT=export))[1],
                                 "EXPORT")
            for form, size in PAGE_SIZES.items():
                for start in (0, size, 4 * size, 9900 if size == 100 else 9975):
                    self.assertEqual(classify(real(route, form, START=str(start)))[1], form)
            keys = ",".join(f"{letter}BCD2345" for letter in "ABCDEFGHJKMNPQRSTUVWXYZ23")
            self.assertEqual(classify(real(route, "CITE", ITEM_KEYS=keys))[1], "CITE")
            for style in ("apa", "chicago-author-date", "ieee", "iso690-author-date-en",
                          "a" * 100):
                self.assertEqual(classify(real(route, "BIB", STYLE=style))[1], "BIB")
            for locale in ("en-US", "en-GB", "de-DE", "pt-BR"):
                self.assertEqual(classify(real(route, "CITE", LOCALE=locale))[1], "CITE")

    def test_search_words_in_the_one_canonical_encoding(self) -> None:
        for words, encoded in (
            ("climate", "climate"), ("climate adaptation", "climate%20adaptation"),
            ("M\u00fcller 2021", "M%C3%BCller%202021"), ("R&D", "R%26D"),
            ("C++", "C%2B%2B"), ("a.b_c-d~e", "a.b_c-d~e"), ("\u6587\u732e", "%E6%96%87%E7%8C%AE"),
            ("x" * 100, "x" * 100),
        ):
            self.assertEqual(check_query(encoded), words)
            self.assertEqual(classify(real("LOCAL", "SEARCH", QUERY=encoded))[1], "SEARCH")

    def test_curl_paths_and_homes(self) -> None:
        for curl in ("/usr/bin/curl", "/opt/homebrew/opt/curl/bin/curl", "/usr/local/bin/curl",
                     "/home/linuxbrew/.linuxbrew/bin/curl", "/nix/store/x-curl-8.7.1/bin/curl"):
            self.assertEqual(classify(real("LOCAL", "ITEM", curl=curl)), ("LOCAL", "ITEM"))
            self.assertEqual(classify(real("WEB", "ITEM", curl=curl)), ("WEB", "ITEM"))
        for config in ("/Users/a.b-c_d/.config/brane-zotero/zotero.curl",
                       "/home/x/.config/brane-zotero/zotero.curl"):
            self.assertEqual(classify(real("WEB", "ITEM", config=config)), ("WEB", "ITEM"))


class RefusedTests(unittest.TestCase):
    def assertRefused(self, arguments: tuple[str, ...] | list[str]) -> None:  # noqa: N802
        with self.assertRaises(AssertionError, msg=repr(arguments)):
            classify(arguments)

    def test_other_hosts_ports_and_schemes_on_the_local_route(self) -> None:
        good = local_url("ITEM")
        rest = good.removeprefix(LOCAL_API)
        for base in (
            "http://localhost:23119/api/", "http://[::1]:23119/api/", "http://127.0.0.2:23119/api/",
            "http://127.0.0.1:23120/api/", "http://127.0.0.1/api/", "http://127.0.0.1:80/api/",
            "https://127.0.0.1:23119/api/", "http://127.1:23119/api/",
            "http://2130706433:23119/api/", "http://0x7f000001:23119/api/",
            "http://0.0.0.0:23119/api/", "http://127.0.0.1:023119/api/",
            "http://user@127.0.0.1:23119/api/", "http://127.0.0.1:23119@evil.example/api/",
            "HTTP://127.0.0.1:23119/api/", "http://127.0.0.1:23119/API/",
            "http://127.0.0.1:23119/api//", "http://127.0.0.1:23119/connector/",
            "http://127.0.0.1:23119/api/../api/", "file:///api/", WEB_API,
        ):
            self.assertRefused((CURL, *LOCAL_PREFIX[1:], base + rest))

    def test_other_hosts_and_schemes_on_the_web_route(self) -> None:
        good = web_url("ITEM")
        rest = good.removeprefix(WEB_API)
        for base in (
            "http://api.zotero.org/", "https://api.zotero.org:443/", "https://api.zotero.org./",
            "https://API.zotero.org/", "https://www.zotero.org/", "https://zotero.org/",
            "https://api.zotero.org.evil.example/", "https://api.zotero.org@evil.example/",
            "https://user@api.zotero.org/", "https://evil.example/api.zotero.org/",
            "https://api.zotero.org//", "https://api.zotero.org/api/", LOCAL_API,
            "https://api.zotero.org/../", "ftp://api.zotero.org/",
        ):
            self.assertRefused((CURL, *WEB_PREFIX[1:-1], CONFIG, base + rest))

    def test_the_key_file_never_goes_with_a_local_url(self) -> None:
        local = local_url("ITEM")
        web = web_url("ITEM")
        self.assertRefused((CURL, *WEB_PREFIX[1:-1], CONFIG, local))
        self.assertRefused((CURL, *LOCAL_PREFIX[1:], "-K", CONFIG, local))
        self.assertRefused((CURL, *LOCAL_PREFIX[1:], web))
        self.assertRefused((CURL, *LOCAL_PREFIX[1:], local, "-K", CONFIG))
        with self.assertRaises(AssertionError):
            check_url("WEB", local)
        with self.assertRaises(AssertionError):
            check_url("LOCAL", web)

    def test_other_routes(self) -> None:
        for route in ROUTE_NAMES:
            library = LIBRARIES[route]
            base = LOCAL_API if route == "LOCAL" else WEB_API
            for path in (
                "keys/current?v=3", f"keys/{FAKE_KEY}?v=3",
                f"{library}/items/{ITEM}/file?v=3", f"{library}/items/{ITEM}/file/view?v=3",
                f"{library}/items/{ITEM}/fulltext?v=3", f"{library}/fulltext?v=3&since=0",
                f"{library}/items/{ITEM}/children?v=3&format=json",
                f"{library}/items/trash?v=3&format=json", f"{library}/searches?v=3",
                f"{library}/searches/{ITEM}/items?v=3&format=json", f"{library}/tags?v=3",
                f"{library}/items/tags?v=3", f"{library}/settings?v=3", f"{library}/deleted?v=3",
                f"{library}/publications/items?v=3", "local/authorize", "schema?v=3",
                "itemTypes?v=3", f"{library}/items?v=3&format=json&limit=25",
                f"{library}/collections?v=3&format=json&limit=100&start=0",
                f"{library}/collections/{COLLECTION}?v=3&format=json",
                f"{library}/items/{ITEM}?v=3&format=json&include=data,bib",
                "groups/1/groups?v=3&format=json&limit=100",
            ):
                prefix = LOCAL_PREFIX[1:] if route == "LOCAL" else (*WEB_PREFIX[1:-1], CONFIG)
                self.assertRefused((CURL, *prefix, base + path))

    def test_other_queries(self) -> None:
        for route in ROUTE_NAMES:
            builder = local_url if route == "LOCAL" else web_url
            prefix = LOCAL_PREFIX[1:] if route == "LOCAL" else (*WEB_PREFIX[1:-1], CONFIG)
            item = builder("ITEM")
            search = builder("SEARCH")
            for target in (
                item + "&key=" + FAKE_KEY, item + "&since=0",
                item.replace("format=json", "format=atom"), item.replace("v=3", "v=2"),
                item.replace("?v=3&", "?"), item.replace("&format=json", ""),
                item.replace("v=3&format=json", "format=json&v=3"), item + "&v=3",
                item.replace("format=json", "format=json&include=data"),
                search + "&includeTrashed=1", search + "&sort=title", search + "&tag=x",
                search.replace("limit=25", "limit=100"), search.replace("limit=25", "limit=26"),
                search.replace("itemType=-note", "itemType=-attachment"),
                search.replace("&itemType=-note", ""), search + "#x", search + "&",
                search.replace("qmode=titleCreatorYear", "qmode=contains"),
                search.replace("qmode=titleCreatorYear", "qmode=TitleCreatorYear"),
                builder("COLLECTIONS").replace("limit=100", "limit=25"),
                builder("EXPORT").replace("format=bibtex", "format=csv"),
                builder("EXPORT").replace("format=bibtex", "format=keys"),
                builder("EXPORT").replace("format=bibtex", "format=versions"),
                builder("EXPORT").replace("format=bibtex", "format=rdf_zotero"),
                builder("EXPORT") + "&limit=25", builder("BIB") + "&linkwrap=1",
                builder("CITE").replace("include=citation", "include=bib"),
                builder("CITE").replace("include=citation", "include=citation,data"),
                builder("CITE").replace("&locale=en-US", ""),
                builder("CITE").replace("style=apa&locale=en-US", "locale=en-US&style=apa"),
                item.replace("?", "?{v}=3&"), item.replace(ITEM, "[ABCD2345]"),
            ):
                self.assertRefused((CURL, *prefix, target))

    def test_libraries_of_the_wrong_shape(self) -> None:
        for library in ("users/1234567", "users/1", "users/00", "groups/0", "groups/01",
                        "groups/12345678901", "groups/-1", "groups/abc", "users", "groups",
                        "users/0/", "LIBRARY/users/0"):
            self.assertRefused(real("LOCAL", "ITEM", LIBRARY=library))
        for library in ("users/0", "users/01", "users/12345678901", "groups/0", "groups/1a",
                        "users/USER_ID1", "users/-5", "users/1234567/groups/1"):
            self.assertRefused(real("WEB", "ITEM", LIBRARY=library))
        self.assertRefused(real("WEB", "GROUPS", USER_ID="0"))
        self.assertRefused(real("WEB", "GROUPS", USER_ID="12345678901"))

    def test_keys_of_the_wrong_shape(self) -> None:
        for key in ("abcd2345", "ABCD234", "ABCD23456", "ABCD2340", "ABCD2341", "ABCDO345",
                    "ABCD 345", "ABCD-345", "ABCD%345", "\uff21BCD2345", "ABCD234\u0665"):
            for route in ROUTE_NAMES:
                self.assertRefused(real(route, "ITEM", ITEM_KEY=key))
                self.assertRefused(real(route, "SUBCOLLECTIONS", COLLECTION_KEY=key))
                self.assertRefused(real(route, "CITE", ITEM_KEYS=key))
        many = ",".join(f"{letter}BCD2345" for letter in "ABCDEFGHJKMNPQRSTUVWXYZ234")
        for keys in (many, f"{ITEM},{ITEM}", f"{ITEM},", f",{ITEM}", f"{ITEM},,{OTHER}",
                     f"{ITEM}, {OTHER}", f"{ITEM}%2C{OTHER}"):
            self.assertRefused(real("WEB", "CITE", ITEM_KEYS=keys))

    def test_pages_out_of_range_or_step(self) -> None:
        for form, size in PAGE_SIZES.items():
            for start in ("1", str(size + 1), str(size // 5), "-25", "00", "025", "+25",
                          "10000", str(9900 + size) if size == 100 else "10000", "9976", "1e2",
                          " 0", "START0"):
                self.assertRefused(real("LOCAL", form, START=start))

    def test_search_words_in_any_other_encoding(self) -> None:
        for encoded in ("climate adaptation", "climate+adaptation", "R&D", "a%2b", "%c3%bc",
                        "%41", "%7E", "%FF", "%C3", "%E2%80%8B", "%0A", "%00", "%20climate",
                        "climate%20", "%09x", "x" * 101, "", "%", "%2", "a%2Gb", "%E2%80%AE",
                        "%EF%BB%BF", "%C2%A0", "#", "QUERY%20x?"):
            self.assertRefused(real("LOCAL", "SEARCH", QUERY=encoded))
            self.assertRefused(real("WEB", "SEARCH", QUERY=encoded))
            with self.assertRaises(AssertionError, msg=encoded):
                check_query(encoded)

    def test_styles_and_locales_of_the_wrong_shape(self) -> None:
        for style in ("APA", "apa.csl", "https%3A%2F%2Fevil.example%2Fs.csl", "-apa", "apa-",
                      "a--b", "a_b", "a/b", "a:b", "", "a" * 101, "http://evil.example/x",
                      "..%2Fapa", "ap\u0430"):
            for route in ROUTE_NAMES:
                self.assertRefused(real(route, "CITE", STYLE=style))
                self.assertRefused(real(route, "BIB", STYLE=style))
        for locale in ("en_US", "EN-us", "en", "en-us", "eng-USA", "en-US-x", "", "en%2DUS"):
            self.assertRefused(real("WEB", "CITE", LOCALE=locale))

    def test_other_methods_and_extra_options(self) -> None:
        for route in ROUTE_NAMES:
            arguments = list(real(route, "ITEM"))
            target = arguments[-1]
            head = arguments[:-1]
            for extra in (["-X", "POST"], ["-X", "DELETE"], ["-X", "PUT"], ["-X", "PATCH"],
                          ["-I"], ["--head"], ["-H", "Zotero-API-Key: x"],
                          ["-H", "If-Unmodified-Since-Version: 1"], ["--json", "{}"], ["-d", "x"],
                          ["-o", "/tmp/x"], ["-O"], ["-D", "-"], ["-i"], ["-v"], ["-L"], ["-k"],
                          ["--url", target], ["--next"], ["-K", CONFIG], ["-w", "%{json}"],
                          ["--proto", "+file"], ["--max-time", "600"], ["-q"], ["-G"],
                          ["--url-query", "key=x"], ["-x", "http://proxy:8080"]):
                self.assertRefused([*head, *extra, target])
                self.assertRefused([*head, target, *extra])
            self.assertRefused([*head, target, target])
            self.assertRefused(head)
            self.assertRefused(["CURL_HOME=/tmp", *arguments])
            self.assertRefused(["/usr/bin/env", *arguments])

    def test_the_prefix_is_exact(self) -> None:
        for route, prefix in (("LOCAL", LOCAL_PREFIX), ("WEB", WEB_PREFIX)):
            arguments = list(real(route, "ITEM"))
            target = arguments[-1]
            body = arguments[1:-1]
            for index in range(len(body)):
                self.assertRefused([CURL, *body[:index], *body[index + 1 :], target])
                for other in ("--proto", "=https" if body[index] == "=http" else "=http",
                              "61", "700001", "-s", "1", "--max-redirs"):
                    if other != body[index]:
                        changed = [*body[:index], other, *body[index + 1 :]]
                        if not (route == "WEB" and index == len(body) - 1):
                            self.assertRefused([CURL, *changed, target])
            self.assertRefused([CURL, *reversed(body), target])
            self.assertEqual(len(prefix) - 1, len(body))

    def test_curl_path(self) -> None:
        for curl in ("curl", "./curl", "usr/bin/curl", "/tmp/curl", "/private/tmp/curl",
                     "/var/tmp/curl", "/dev/shm/curl", "/proc/self/root/tmp/curl",
                     "/proc/1/cwd/curl", "/mnt/usb/curl", "/mnt/c/curl", "/Network/Servers/x/curl",
                     "/net/host/curl", "/Volumes/USB/curl",
                     "/System/Volumes/Data/private/tmp/curl", "/media/usb/curl",
                     "/run/media/alice/usb/curl", "/run/lock/curl", "/run/shm/curl",
                     "/Users/Shared/curl", "/users/shared/curl", "/Library/Caches/curl",
                     "/Library/AppStore/curl", "/.vol/1/2/curl", "/.nofollow/usr/bin/curl",
                     "/usr/local/../../tmp/curl", "/usr/bin/./curl", "/usr/bin//curl",
                     "/usr/bin/curl/", "/usr/bin/curl.exe", "/usr/bin/wget", "/usr/bin/cur l",
                     "/usr/bin/c\u0443rl", "/usr/bin/curl\n", "~/bin/curl", "$HOME/bin/curl"):
            self.assertRefused(real("LOCAL", "ITEM", curl=curl))
            self.assertRefused(real("WEB", "ITEM", curl=curl))

    def test_key_file_path(self) -> None:
        for config in ("~/.config/brane-zotero/zotero.curl", ".config/brane-zotero/zotero.curl",
                       "/Users/Shared/.config/brane-zotero/zotero.curl",
                       "/Users/shared/.config/brane-zotero/zotero.curl",
                       "/Users/alice/.config/brane-zotero/other.curl",
                       "/Users/alice/.config/brane-trello/trello.curl",
                       "/Users/alice/../bob/.config/brane-zotero/zotero.curl",
                       "/Users/../.config/brane-zotero/zotero.curl",
                       "/home/./.config/brane-zotero/zotero.curl",
                       "/Users/alice/x/.config/brane-zotero/zotero.curl",
                       "/root/.config/brane-zotero/zotero.curl",
                       "/tmp/.config/brane-zotero/zotero.curl",
                       "/Users/alice/.config/brane-zotero/zotero.curl/",
                       "/Users/al ice/.config/brane-zotero/zotero.curl",
                       "/Users/alice/.config/brane-zotero/zotero.curl\n", "-", "CONFIG2"):
            self.assertRefused(real("WEB", "ITEM", config=config))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        self.assertRefused(real("WEB", "ITEM", config="CONFIG"))
        self.assertRefused(request("WEB", "ITEM", config=CONFIG))
        self.assertRefused(request("WEB", "ITEM", curl=CURL, config=CONFIG))
        self.assertRefused(request("LOCAL", "ITEM", curl=CURL))
        for route in ROUTE_NAMES:
            for form in FORMS:
                if form != "GROUPS":
                    self.assertRefused(real(route, form, LIBRARY="LIBRARY"))
            self.assertRefused(real(route, "ITEM", ITEM_KEY="ITEM_KEY"))
            self.assertRefused(real(route, "SEARCH", START="START"))
            self.assertRefused(real(route, "SEARCH", QUERY="QUERY"))
            self.assertRefused(real(route, "CITE", STYLE="STYLE"))
            self.assertRefused(real(route, "EXPORT", EXPORT_FORMAT="EXPORT_FORMAT"))
            self.assertRefused(real(route, "ITEM", LIBRARY="groups/GROUP_ID"))
        self.assertRefused(real("WEB", "ITEM", LIBRARY="users/USER_ID"))
        self.assertRefused(real("WEB", "GROUPS", USER_ID="USER_ID"))

    def test_argument_limits(self) -> None:
        arguments = list(real("LOCAL", "SEARCH"))
        self.assertRefused([*arguments[:-1], arguments[-1] + "x" * MAX_ARGUMENT_BYTES])
        self.assertRefused([*arguments, *["-q"] * 130])
        self.assertRefused([*arguments[:-1], 7])  # type: ignore[list-item]

    def test_check_url_takes_only_the_route_asked_for(self) -> None:
        self.assertEqual(check_url("WEB", url("WEB", "GROUPS")), "GROUPS")
        self.assertEqual(check_url("LOCAL", url("LOCAL", "GROUPS")), "GROUPS")
        self.assertEqual(
            check_url("WEB", url("WEB", "ITEM", LIBRARY="users/1", ITEM_KEY=ITEM),
                      placeholder=False), "ITEM")
        with self.assertRaises(AssertionError):
            check_url("LOCAL", url("WEB", "ITEM", LIBRARY="users/1", ITEM_KEY=ITEM))
        with self.assertRaises(AssertionError):
            check_url("LOCAL", url("LOCAL", "ITEM"), placeholder=False)


if __name__ == "__main__":
    unittest.main()
