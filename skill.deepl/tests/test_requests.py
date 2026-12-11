"""classify() accepts the documented requests and refuses everything that reaches past them."""

from __future__ import annotations

import json
import re
import unittest

from tests.policy import check_body, classify, key_file_of
from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    CURL_REFUSED_FOLDERS,
    FORMALITY,
    HOSTS,
    MAX_ARGUMENT_BYTES,
    MAX_CHARACTERS,
    MAX_TEXTS,
    PREFIX,
    README_MD,
    SETUP_MD,
    SKILL_MD,
    compact,
    normalized,
    read_text,
)

CURL = "/usr/bin/curl"
FREE = "/Users/alice/.config/brane-deepl/free.curl"
PRO = "/home/bob/.config/brane-deepl/pro.curl"
FREE_API = HOSTS["free.curl"]
PRO_API = HOSTS["pro.curl"]


def request(config: str, *tail: str, curl: str = CURL) -> tuple[str, ...]:
    return (curl, *PREFIX[1:-1], config, *tail)


def body(texts: list[object] | None = None, **values: object) -> str:
    """A compact body with the documented keys in the documented order."""
    parsed: dict[str, object] = {"text": ["Hello"] if texts is None else texts}
    for key in ("source_lang", "target_lang", "formality", "show_billed_characters"):
        if key in values:
            parsed[key] = values.pop(key)
        elif key == "target_lang":
            parsed[key] = "de"
        elif key == "show_billed_characters":
            parsed[key] = True
    parsed.update(values)
    return compact(parsed)


def translate(config: str = FREE, value: str | None = None, host: str | None = None) -> tuple:
    host = host or (FREE_API if config.endswith("free.curl") else PRO_API)
    return request(config, "--json", body() if value is None else value, host + "v2/translate")


class AcceptedTests(unittest.TestCase):
    def test_each_form_at_the_host_of_its_key_file(self) -> None:
        for config, host in ((FREE, FREE_API), (PRO, PRO_API)):
            self.assertEqual(classify(request(config, host + "v2/usage")), "check usage")
            self.assertEqual(
                classify(request(config, host + "v3/languages?resource=translate_text")),
                "list languages",
            )
            self.assertEqual(classify(translate(config)), "translate")
        self.assertEqual(key_file_of(request(FREE, FREE_API + "v2/usage")), "free.curl")
        self.assertEqual(key_file_of(request(PRO, PRO_API + "v2/usage")), "pro.curl")

    def test_placeholders_go_together(self) -> None:
        for host in (FREE_API, PRO_API):
            placeholder = ("CURL", *PREFIX[1:])
            self.assertEqual(classify((*placeholder, host + "v2/usage")), "check usage")
            for value in ("TRANSLATE_BODY", body(["TEXT"], target_lang="TARGET"),
                          body(["TEXT"], source_lang="SOURCE", target_lang="TARGET")):
                self.assertEqual(
                    classify((*placeholder, "--json", value, host + "v2/translate")), "translate"
                )

    def test_curl_paths_and_homes(self) -> None:
        for curl in ("/usr/bin/curl", "/opt/homebrew/bin/curl", "/usr/local/bin/curl",
                     "/home/linuxbrew/.linuxbrew/bin/curl", "/Users/alice/bin/curl"):
            self.assertEqual(classify(request(FREE, FREE_API + "v2/usage", curl=curl)),
                             "check usage")
        # A folder whose name only begins like a refused one is not refused.
        for curl in ("/mntdata/bin/curl", "/networks/curl", "/Networking/curl", "/netbsd/curl", "/procfs/curl",
                     "/proc2/curl", "/tmpfs/curl", "/media2/curl", "/devices/curl", "/variable/curl",
                     "/privatebin/curl", "/Volumes2/curl"):
            self.assertEqual(classify(request(FREE, FREE_API + "v2/usage", curl=curl)),
                             "check usage", curl)
        for config in ("/Users/a.b-c_d/.config/brane-deepl/free.curl",
                       "/home/x/.config/brane-deepl/free.curl"):
            self.assertEqual(classify(request(config, FREE_API + "v2/usage")), "check usage")

    def test_body_options(self) -> None:
        accepted = (
            body(["Hello", "World"]),
            body([f"Label {number}" for number in range(MAX_TEXTS)], target_lang="ja"),
            body(["Hello"], source_lang="en", target_lang="fr"),
            body(["Hello"], target_lang="en-GB", formality="prefer_less"),
            body(["Hello"], source_lang="EN", target_lang="PT-br", formality="prefer_more"),
            body(["Hola"], target_lang="es-419"),
            body(["Hello"], target_lang="zh-Hans"),
            body(["First line.\nSecond line."]),
            body(["C:\\Users is a folder."]),
            body(["Gr\u00fc\u00dfe aus K\u00f6ln, \u201cso\u201d"]),
            body(["\u0915\u094d\u200d\u0937", "\U0001f468\u200d\U0001f469"]),
            body(["x" * MAX_CHARACTERS]),
            body(["\U0001f600" * (MAX_CHARACTERS // 2), "\u00e9" * (MAX_CHARACTERS // 2)]),
            body(["it's 'quoted'"]),
            body(["Order 2026-12-06-0042 ships on Friday."]),
        )
        for value in accepted:
            self.assertEqual(classify(translate(FREE, value)), "translate", value)
            self.assertEqual(classify(translate(PRO, value)), "translate", value)

    def test_largest_body_fits_one_argument(self) -> None:
        # 2,000 characters of four bytes each, 10 texts, the longest codes and a formality.
        texts = ["\U0001f600" * (MAX_CHARACTERS // MAX_TEXTS)] * MAX_TEXTS
        value = body(texts, source_lang="abc-Defg", target_lang="abc-Defg", formality="prefer_more")
        self.assertLessEqual(len(value.encode("utf-8")), MAX_ARGUMENT_BYTES)
        self.assertEqual(check_body(value, placeholder=False), MAX_TEXTS)
        self.assertEqual(classify(translate(PRO, value)), "translate")


class RefusedTests(unittest.TestCase):
    def assertRefused(self, arguments: tuple) -> None:  # noqa: N802
        with self.assertRaises(AssertionError, msg=repr(arguments)):
            classify(arguments)

    def test_a_key_never_goes_to_the_other_host(self) -> None:
        for config, host in ((FREE, PRO_API), (PRO, FREE_API)):
            self.assertRefused(request(config, host + "v2/usage"))
            self.assertRefused(request(config, host + "v3/languages?resource=translate_text"))
            self.assertRefused(translate(config, host=host))

    def test_other_hosts_and_schemes(self) -> None:
        for url in (
            "https://api-us.deepl.com/v2/usage",
            "https://api-jp.deepl.com/v2/usage",
            "https://mcp-api.deepl.com/v2/usage",
            "https://www.deepl.com/v2/usage",
            "http://api-free.deepl.com/v2/usage",
            "https://api-free.deepl.com.example.com/v2/usage",
            "https://api-free.deepl.com:443/v2/usage",
            "https://user@api-free.deepl.com/v2/usage",
            "HTTPS://api-free.deepl.com/v2/usage",
            "https://API-FREE.deepl.com/v2/usage",
            "file:///etc/passwd",
            "https://example.com/v2/usage",
        ):
            self.assertRefused(request(FREE, url))

    def test_other_routes(self) -> None:
        for route in (
            "v2/languages", "v2/languages?type=target", "v3/languages",
            "v3/languages?resource=translate_text&include=beta",
            "v3/languages?resource=glossary", "v3/languages/resources", "v2/document",
            "v2/document/ID", "v2/glossaries", "v3/glossaries", "v2/write/rephrase",
            "v2/write/correct", "v2/admin/developer-keys", "v1/translate", "v2/usage/",
            "v2/usage?x=1", "v2/usage#x", "v2/translate?auth_key=x", "v2//usage",
            "v2/../v2/usage", "", "v2/Usage",
        ):
            self.assertRefused(request(FREE, FREE_API + route))
        # A translation's route without its body, and a body on another route.
        self.assertRefused(request(FREE, FREE_API + "v2/translate"))
        self.assertRefused(request(FREE, "--json", body(), FREE_API + "v2/usage"))

    def test_extra_or_changed_options(self) -> None:
        usage = FREE_API + "v2/usage"
        for tail in (
            ("-H", "Authorization: x", usage), ("-v", usage), ("-L", usage), ("-X", "POST", usage),
            ("-X", "GET", usage), ("-K", FREE, usage), ("--url", usage, usage), (usage, usage),
            ("-o", "/Users/alice/out", usage), ("-k", usage), ("--next", usage),
            ("--json", "@/etc/passwd", FREE_API + "v2/translate"),
            ("--json", body(), "--json", body(), FREE_API + "v2/translate"),
            ("--json", body(), "-v", FREE_API + "v2/translate"),
            ("-d", body(), FREE_API + "v2/translate"),
            ("--data-binary", body(), FREE_API + "v2/translate"),
            ("-G", "--json", body(), FREE_API + "v2/translate"),
        ):
            self.assertRefused(request(FREE, *tail))

    def test_the_prefix_is_exact(self) -> None:
        usage = FREE_API + "v2/usage"
        base = list(request(FREE, usage))
        changes = (
            lambda a: a.pop(1),  # no -q
            lambda a: a.insert(3, "-q"),  # -q not first
            lambda a: a.__setitem__(11, "600"),  # a longer --max-time
            lambda a: a.__setitem__(13, "70000000"),  # a larger --max-filesize
            lambda a: a.__setitem__(3, "=https,file"),  # another scheme
            lambda a: a.__setitem__(7, "5"),  # redirects
            lambda a: a.__setitem__(slice(16, 16), ["--max-time", "600"]),  # given again
            lambda a: a.__setitem__(8, "-s"),  # errors hidden
        )
        for change in changes:
            arguments = list(base)
            change(arguments)
            self.assertRefused(tuple(arguments))
        self.assertRefused(("CURL_HOME=/tmp", *base))
        self.assertRefused(("/usr/bin/env", *base))

    def test_every_document_names_the_refused_folders(self) -> None:
        # SKILL.md, commands.md, setup.md, README.md and AGENTS.md list the folders that CURL is
        # never under, in the same order and in any letter case, as the policy refuses them: macOS's
        # disks usually ignore letter case, so `/TMP` is `/tmp`.
        pattern = re.compile(
            r"under (`/tmp`.*?), in any letter case, or a top-level folder whose name starts with a dot"
        )
        for path in (SKILL_MD, COMMANDS_MD, SETUP_MD, README_MD, AGENTS_MD):
            (listed,) = pattern.findall(normalized(read_text(path)))
            self.assertEqual(tuple(re.findall(r"`([^`]+)`", listed)), CURL_REFUSED_FOLDERS,
                             path.name)
        for folder in (*CURL_REFUSED_FOLDERS, "/.vol", "/.nofollow"):
            for spelled in (folder, folder.lower(), folder.upper()):
                self.assertRefused(request(FREE, FREE_API + "v2/usage", curl=spelled + "/bin/curl"))

    def test_curl_path(self) -> None:
        for curl in (
            "curl", "./curl", "bin/curl", "~/bin/curl", "/tmp/curl", "/private/tmp/curl",
            "/var/folders/x/curl", "/Volumes/USB/curl", "/System/Volumes/Data/Users/x/curl",
            "/media/usb/curl", "/run/media/u/usb/curl", "/run/shm/curl",
            "/proc/self/root/tmp/curl", "/proc/1/cwd/curl", "/mnt/usb/curl", "/mnt/c/curl",
            "/Network/Servers/x/curl", "/net/host/curl", "/Users/Shared/curl",
            "/users/shared/curl", "/Library/Caches/curl", "/Library/AppStore/curl", "/.vol/1/curl",
            "/usr/bin/../../tmp/curl", "/usr/bin/./curl", "/usr/bin/curl.exe", "/usr/bin/wget",
            "/bin/sh", "/usr/bin/curl ",
        ):
            self.assertRefused(request(FREE, FREE_API + "v2/usage", curl=curl))

    def test_key_file_path(self) -> None:
        for config in (
            "~/.config/brane-deepl/free.curl", ".config/brane-deepl/free.curl",
            "/Users/Shared/.config/brane-deepl/free.curl",
            "/Users/shared/.config/brane-deepl/free.curl",
            "/tmp/.config/brane-deepl/free.curl", "/root/.config/brane-deepl/free.curl",
            "/Users/alice/.config/brane-deepl/deepl.curl",
            "/Users/alice/.config/brane-deepl/Free.curl",
            "/Users/alice/.config/brane-firecrawl/firecrawl.curl",
            "/Users/alice/.config/brane-deepl/../brane-deepl/free.curl",
            "/Users/../alice/.config/brane-deepl/free.curl",
            "/Users/alice/x/.config/brane-deepl/free.curl", "/Users/alice/.curlrc",
            "/Users/al ice/.config/brane-deepl/free.curl",
            "/Users/../.config/brane-deepl/free.curl", "/home/./.config/brane-deepl/pro.curl",
        ):
            self.assertRefused(request(config, FREE_API + "v2/usage"))

    def test_placeholders_never_mix_with_real_values(self) -> None:
        usage = FREE_API + "v2/usage"
        self.assertRefused(("CURL", *PREFIX[1:-1], FREE, usage))
        self.assertRefused((CURL, *PREFIX[1:], usage))
        self.assertRefused(translate(FREE, "TRANSLATE_BODY"))
        for value in (body(["TEXT"]), body(["Hello"], target_lang="TARGET"),
                      body(["Hello"], source_lang="SOURCE", target_lang="fr")):
            self.assertRefused(translate(FREE, value))

    def test_body_shape(self) -> None:
        refused = (
            '{"text": ["Hello"], "target_lang": "de", "show_billed_characters": true}',
            ' {"text":["Hello"],"target_lang":"de","show_billed_characters":true}',
            '[{"text":["Hello"],"target_lang":"de","show_billed_characters":true}]',
            '{"target_lang":"de","text":["Hello"],"show_billed_characters":true}',
            '{"text":["Hello"],"target_lang":"de"}',
            '{"text":["Hello"],"show_billed_characters":true}',
            '{"text":["Hello"],"target_lang":"de","formality":"prefer_more","source_lang":"en",'
            '"show_billed_characters":true}',
            '{"text":["Hello"],"target_lang":"de","show_billed_characters":true,"text":["x"]}',
            '{"text":["Hello"],"target_lang":"de","show_billed_characters":true',
            '{"text":["Gr\\u00fc\\u00dfe"],"target_lang":"de","show_billed_characters":true}',
            '{"text":["\\u0048i"],"target_lang":"de","show_billed_characters":true}',
            '{"text":["Hello"],"target_lang":"de","show_billed_characters":NaN}',
            "@body.json",
            "",
        )
        for value in refused:
            self.assertRefused(translate(FREE, value))

    def test_body_keys_and_values(self) -> None:
        refused = [
            body(show_billed_characters=False),
            body(show_billed_characters=1),
            body(show_billed_characters="true"),
            *(body(formality=value) for value in ("more", "less", "default", "", None)),
            *(
                body(**{key: value})
                for key, value in (
                    ("auth_key", "x"), ("context", "Earlier text."), ("glossary_id", "x"),
                    ("glossary_ids", ["x"]), ("style_id", "x"), ("custom_instructions", ["x"]),
                    ("tag_handling", "html"), ("model_type", "quality_optimized"),
                    ("split_sentences", "0"), ("preserve_formatting", True),
                    ("translation_memory_id", "x"), ("ignore_tags", ["x"]),
                    ("outline_detection", False),
                )
            ),
        ]
        for value in refused:
            self.assertRefused(translate(FREE, value))
        self.assertEqual(FORMALITY, ("prefer_more", "prefer_less"))

    def test_texts(self) -> None:
        refused = (
            [], [f"Label {number}" for number in range(MAX_TEXTS + 1)], [""], ["   "],
            ["\n"], ["\u200d"], ["x" * (MAX_CHARACTERS + 1)],
            ["x" * (MAX_CHARACTERS // 2), "y" * (MAX_CHARACTERS // 2 + 1)],
            ['Say "hello"'], ['Hi","target_lang":"fr'], ["Tab\there"], ["Carriage\rreturn"],
            ["Nul\x00"], ["Delete\x7f"], ["Right\u202eleft"], ["Bom\ufeff"], ["Soft\u00adhyphen"],
            ["Zero\u200bwidth"], ["Line\u2028separator"], ["Private\ue000use"],
            ["Tag\U000e0041"], ["Unassigned\U000e0080"], [1], [None], [["nested"]],
            ["0" * 8 + "-0000-0000-0000-" + "0" * 12 + ":f" + "x"],
            # Anything shaped like a DeepL key: a paid key is a bare UUID, an admin key has
            # another suffix. Built from fragments, like the hygiene scan's shapes.
            ["Key " + "1a2b3c4d" + "-1a2b" * 3 + "-1a2b3c4d5e6f."],
            ["1A2B3C4D" + "-1A2B" * 3 + "-1A2B3C4D5E6F:a" + "dm"],
            ["Authorization: " + "DeepL" + "-Auth-Key x"],
        )
        for texts in refused:
            self.assertRefused(translate(FREE, body(texts)))
        self.assertRefused(translate(FREE, compact({"text": "Hello", "target_lang": "de",
                                                    "show_billed_characters": True})))

    def test_language_codes(self) -> None:
        for code in ("", "d", "deutsch", "de_DE", "de-", "-de", "en-US-x", "en-1", "en-USA1",
                     "auto", "de de", "en-12", "zh-Hans-CN", 1, None, ["de"]):
            self.assertRefused(translate(FREE, body(target_lang=code)))
            self.assertRefused(translate(FREE, body(source_lang=code, target_lang="fr")))

    def test_argument_limits(self) -> None:
        big = body(["x" * MAX_CHARACTERS])
        self.assertLessEqual(len(big.encode("utf-8")), MAX_ARGUMENT_BYTES)
        too_long = body(["\U0001f600" * (MAX_CHARACTERS + 100)])
        self.assertGreater(len(too_long.encode("utf-8")), MAX_ARGUMENT_BYTES)
        self.assertRefused(translate(FREE, too_long))
        usage = FREE_API + "v2/usage"
        self.assertRefused((*request(FREE, usage)[:-1], *(["-q"] * 120), usage))

    def test_strict_json_reports_policy_errors(self) -> None:
        with self.assertRaises(AssertionError):
            check_body('{"text":["a"],"target_lang":"de","show_billed_characters":true}x')
        with self.assertRaises(AssertionError):
            check_body(json.dumps({"text": ["a"]}))


if __name__ == "__main__":
    unittest.main()
