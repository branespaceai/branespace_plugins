"""Every document states the same exact curl forms and nothing that reaches past them."""

from __future__ import annotations

import json
import re
import unittest
from collections import Counter

from tests.policy import classify
from tests.support import (
    AGENTS_MD,
    API,
    CATALOG_JSON,
    COMMANDS_MD,
    CURL_REFUSED_FOLDERS,
    DOCUMENTS,
    FIELDS_BODY,
    FORMS,
    PREFIX,
    QUERY_NAMES,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    TAILS,
    fence_languages,
    fence_markers,
    fenced_blocks,
    forbidden_mentions,
    json_blocks,
    normalized,
    read_text,
    request,
    requests_in,
    section,
)

# Each form's whole argument list, written out literally, with every optional query pair, so that
# a change to support.py, to policy.py or to any document that is not made in all of them fails
# the suite.
LITERAL = {
    "WHOAMI": [
        "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
        "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "READ_FILE",
        "https://api.airtable.com/v0/meta/whoami",
    ],
    "BASES": [
        "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
        "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "READ_FILE",
        "--url-query", "offset=OFFSET", "https://api.airtable.com/v0/meta/bases",
    ],
    "SCHEMA": [
        "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
        "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "READ_FILE",
        "https://api.airtable.com/v0/meta/bases/BASE_ID/tables",
    ],
    "RECORDS": [
        "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
        "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "READ_FILE",
        "--url-query", "view=VIEW_ID", "--url-query", "filterByFormula=FORMULA",
        "--url-query", "fields%5B%5D=FIELD_ID", "--url-query", "offset=OFFSET",
        "https://api.airtable.com/v0/BASE_ID/TABLE_ID?pageSize=25&returnFieldsByFieldId=true",
    ],
    "RECORD": [
        "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
        "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "READ_FILE",
        "https://api.airtable.com/v0/BASE_ID/TABLE_ID/RECORD_ID?returnFieldsByFieldId=true",
    ],
    "CREATE": [
        "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
        "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "WRITE_FILE",
        "--json", "FIELDS_BODY", "https://api.airtable.com/v0/BASE_ID/TABLE_ID",
    ],
    "UPDATE": [
        "CURL", "-q", "--proto", "=https", "--proto-redir", "=https", "--max-redirs", "0", "-sS",
        "--fail-with-body", "--max-time", "60", "--max-filesize", "700000", "-K", "WRITE_FILE",
        "-X", "PATCH", "--json", "FIELDS_BODY",
        "https://api.airtable.com/v0/BASE_ID/TABLE_ID/RECORD_ID",
    ],
}

# Real values for the filled-in checks below; the documents use the same ones.
CURL = "/usr/bin/curl"
READ = "/Users/alice/.config/brane-airtable/read.curl"
WRITE = "/Users/alice/.config/brane-airtable/write.curl"
IDS = {
    "BASE_ID": "appLkNDICXNqxSDhG", "TABLE_ID": "tbltp8DGLhqbUmjK1",
    "RECORD_ID": "rec560UJdUtocSouk",
}
FIELD = "fld1VnoyuotSTyxW1"
BODY = '{"fields":{"fld1VnoyuotSTyxW1":"Maple Court 12"},"returnFieldsByFieldId":true}'

# How often each document may name a forbidden option, route, host, query or scheme outside its
# fences: each is named only in a list of what is forbidden or never sent, and a new mention has
# to be counted here on purpose.
MENTIONS = {
    SKILL_MD: {
        "--url": 1, "-L": 1, "--location": 1, "-X": 5, "-H": 1, "-d": 1, "--data": 1,
        "--data-binary": 1, "--data-raw": 1, "--data-urlencode": 1, "-F": 1, "-T": 1,
        "--variable": 1, "--expand-url": 1, "-G": 1, "-g": 1, "-v": 1, "--trace": 1,
        "--trace-ascii": 1, "-D": 1, "-i": 1, "-w": 1, "-o": 1, "-O": 1, "-c": 1,
        "--libcurl": 1, "-k": 1, "--insecure": 1, "--cacert": 1, "--capath": 1, "-x": 1,
        "--proxy": 1, "--noproxy": 1, "--resolve": 1, "--connect-to": 1, "--next": 1, "-Z": 1,
        "--parallel": 1, "--retry": 1, "--no-": 1, "listRecords": 1, "uploadAttachment": 1,
        "content.airtable.com": 1, "http://": 1, "api_key=": 2, "`typecast`": 2,
        "`records`": 2, "`cellFormat`": 1, "`timeZone`": 1, "`userLocale`": 1, "`sort`": 1,
        "`maxRecords`": 1, "`recordMetadata`": 1, "`include`": 1, "`performUpsert`": 1,
        "`fieldsToMergeOn`": 1, "@file": 1,
    },
    COMMANDS_MD: {"-k": 1, "--insecure": 1, "--cacert": 1, "`records`": 2, "`typecast`": 1},
    SAFETY_MD: {
        "-H": 1, "-d": 1, "--data-binary": 1, "-F": 1, "-T": 1, "-G": 1, "-o": 2, "-O": 2,
        "-v": 1, "--trace": 1, "-D": 2, "-i": 1, "-w": 1, "-L": 1, "-k": 1, "-x": 1,
        "--url": 1, "--next": 1, "-X": 1, "-c": 1, "meta/workspaces": 1, "`webhooks`": 1,
        "content.airtable.com": 1, "`typecast`": 2, "`records`": 1,
    },
    SETUP_MD: {},
    README_MD: {
        "-H": 1, "-d": 1, "--data-binary": 1, "-F": 1, "-T": 1, "-G": 1, "-o": 1, "-O": 1,
        "-v": 1, "--trace": 1, "-D": 1, "-i": 1, "-w": 1, "-L": 1, "-k": 1, "-x": 1,
        "--url": 1, "--next": 1, "-X": 1, "meta/workspaces": 1, "`webhooks`": 1,
        "content.airtable.com": 1, "`typecast`": 2, "`records`": 1,
    },
    AGENTS_MD: {
        "--data-urlencode": 1, "-v": 1, "--trace": 1, "-H": 1, "listRecords": 1, "http://": 2,
        "`sort`": 3, "`records`": 2, "`typecast`": 3, "`maxRecords`": 2,
    },
    CATALOG_JSON: {},
}
# The fence languages each document may use, and how many blocks of each.
FENCES = {
    SKILL_MD: Counter({"json": 3}),
    COMMANDS_MD: Counter({"json": 19}),
    SAFETY_MD: Counter(),
    SETUP_MD: Counter({"sh": 10, "toml": 2, "text": 1}),
    README_MD: Counter({"sh": 11, "toml": 2, "text": 2}),
    AGENTS_MD: Counter({"sh": 1}),
    CATALOG_JSON: Counter(),
}


class FormTests(unittest.TestCase):
    def test_literal_lists_match_the_shared_facts(self) -> None:
        self.assertEqual(tuple(LITERAL), FORMS)
        for form, arguments in LITERAL.items():
            file = "WRITE_FILE" if form in ("CREATE", "UPDATE") else "READ_FILE"
            self.assertEqual(arguments[: len(PREFIX)], [*PREFIX[:-1], file], form)
            self.assertEqual(arguments[len(PREFIX) :], list(TAILS[form]), form)
            self.assertEqual(classify(arguments), form)

    def test_skill_md_states_the_prefix_and_the_tails(self) -> None:
        blocks = json_blocks(SKILL_MD)
        self.assertEqual(blocks[0], list(PREFIX))
        self.assertEqual(blocks[1], {form: list(tail) for form, tail in TAILS.items()})
        self.assertEqual(blocks[2], {"FIELDS_BODY": FIELDS_BODY})
        self.assertEqual(len(blocks), 3)

    def test_commands_md_states_each_form_with_its_placeholders(self) -> None:
        blocks = json_blocks(COMMANDS_MD)
        self.assertEqual(blocks[0], list(PREFIX))
        requests = requests_in(COMMANDS_MD)
        self.assertEqual(len(blocks), 1 + len(requests))
        placeholders = [r["arguments"] for r in requests if r["arguments"][0] == "CURL"]
        expected = [list(LITERAL[form]) for form in FORMS]
        # The documents' write forms show the placeholder body as JSON, as a filled one would be.
        for arguments in expected:
            if "FIELDS_BODY" in arguments:
                arguments[arguments.index("FIELDS_BODY")] = json.dumps(
                    FIELDS_BODY, separators=(",", ":"))
        self.assertEqual(placeholders, expected)

    def test_every_documented_request_is_one_allowed_form(self) -> None:
        seen = Counter()
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD):
            for item in requests_in(path):
                self.assertEqual(item["executable"], "/usr/bin/env")
                self.assertEqual(item["cwd"], "WORK_DIR")
                self.assertEqual(set(item), {"executable", "arguments", "cwd"})
                seen[classify(item["arguments"])] += 1
        # Each form is shown with placeholders and filled in at least once.
        self.assertEqual(set(seen), set(FORMS))
        self.assertTrue(all(count >= 2 for count in seen.values()), seen)

    def test_readme_dialog_example_is_an_allowed_form(self) -> None:
        lines = [block for block in fenced_blocks(read_text(README_MD), "text")
                 if block.startswith('"/usr/bin/env"')]
        self.assertEqual(len(lines), 1)
        shown = json.loads("[" + lines[0].strip().replace('" "', '", "') + "]")
        self.assertEqual(shown[0], "/usr/bin/env")
        self.assertEqual(classify(shown[1:]), "RECORDS")

    def test_filled_requests_use_the_real_shapes(self) -> None:
        for form in FORMS:
            values = {name: value for name, value in IDS.items() if name in TAILS[form][-1]}
            token = WRITE if form in ("CREATE", "UPDATE") else READ
            payload = BODY if form in ("CREATE", "UPDATE") else None
            self.assertEqual(
                classify(request(form, curl=CURL, token=token, payload=payload, **values)), form)
        self.assertEqual(classify(request("WHOAMI", curl=CURL, token=WRITE)), "WHOAMI")


class RefusalTests(unittest.TestCase):
    """Commands that reach past the forms, each refused by the policy."""

    def assert_refused(self, arguments: list[str] | tuple[str, ...]) -> None:
        with self.assertRaises(AssertionError, msg=repr(arguments)):
            classify(arguments)

    def records(self, *queries: str, **values: str) -> tuple[str, ...]:
        ids = {"BASE_ID": IDS["BASE_ID"], "TABLE_ID": IDS["TABLE_ID"], **values}
        return request("RECORDS", curl=CURL, token=READ, queries=queries, **ids)

    def test_other_programs_and_paths_are_refused(self) -> None:
        good = list(request("WHOAMI", curl=CURL, token=READ))
        for curl in ("curl", "/tmp/curl", "/private/tmp/curl", "/Users/Shared/bin/curl",
                     "/usr/local/../../tmp/curl", "/Volumes/usb/curl", "/.vol/1/2/curl",
                     "/usr/bin/curl2", "/bin/sh", "/usr/bin/env", "/opt/./curl",
                     "/SYSTEM/VOLUMES/Data/curl", "/run/media/u/curl", "/usr/bin/cur l",
                     "/proc/self/root/tmp/curl", "/proc/1/cwd/curl", "/mnt/usb/curl",
                     "/mnt/c/curl", "/Network/Servers/x/curl", "/net/host/curl"):
            self.assert_refused([curl, *good[1:]])
        for token in ("~/.config/brane-airtable/read.curl", "/Users/Shared/.config/brane-airtable/"
                      "read.curl", "/Users/alice/.config/brane-airtable/other.curl",
                      "/Users/alice/../bob/.config/brane-airtable/read.curl",
                      "/home/alice/x/.config/brane-airtable/read.curl", "/etc/passwd",
                      "READ_FILE", "/Users/al ice/.config/brane-airtable/read.curl"):
            arguments = list(good)
            arguments[len(PREFIX) - 1] = token
            self.assert_refused(arguments)
        # A placeholder never mixes with real values.
        self.assert_refused(["CURL", *good[1:]])

    def test_every_document_names_the_refused_folders(self) -> None:
        # SKILL.md, commands.md, setup.md, README.md and AGENTS.md list the folders that CURL is
        # never under, in the same order; the policy refuses each of them in any case.
        pattern = re.compile(r"under (`/tmp`.*?) or a top-level folder whose name starts with a dot")
        for path in (SKILL_MD, COMMANDS_MD, SETUP_MD, README_MD, AGENTS_MD):
            text = normalized(read_text(path))
            (listed,) = pattern.findall(text)
            self.assertEqual(tuple(re.findall(r"`([^`]+)`", listed)), CURL_REFUSED_FOLDERS,
                             path.name)
            self.assertIn("`/Library/AppStore`, in any letter case, or a top-level folder whose "
                          "name starts with a dot", text, path.name)
        good = list(request("WHOAMI", curl=CURL, token=READ))
        for folder in (*CURL_REFUSED_FOLDERS, "/.vol", "/.nofollow"):
            for spelled in (folder, folder.lower(), folder.upper()):
                self.assert_refused([spelled + "/bin/curl", *good[1:]])

    def test_folders_that_only_look_alike_are_accepted(self) -> None:
        # A listed folder is refused only as a whole folder name, in any letter case.
        good = list(request("WHOAMI", curl=CURL, token=READ))
        for curl in ("/mntdata/bin/curl", "/networks/curl", "/procfs/curl", "/netbsd/curl",
                     "/tmpfs/curl", "/mnt2/curl", "/proc2/curl", "/Networking/curl",
                     "/media2/curl", "/devices/curl", "/variable/curl", "/privately/curl",
                     "/Volumes2/curl", "/run/medias/curl", "/run/locks/curl", "/run/shmem/curl",
                     "/run/curl", "/System/VolumesX/curl", "/Users/SharedX/curl",
                     "/Library/CachesX/curl", "/Library/AppStoreX/curl", "/x/tmp/curl"):
            self.assertEqual(classify([curl, *good[1:]]), "WHOAMI", curl)
        for folder in CURL_REFUSED_FOLDERS:
            self.assert_refused([folder.upper() + "/curl", *good[1:]])

    def test_the_prefix_is_exact(self) -> None:
        good = list(request("WHOAMI", curl=CURL, token=READ))
        for index in range(1, len(PREFIX) - 1):
            self.assert_refused(good[:index] + good[index + 1 :])
        for extra in (["-H", "X: y"], ["-K", WRITE], ["-v"], ["--proto", "+file"],
                      ["--max-time", "600"], ["-L"], ["-k"], ["-o", "/tmp/out"],
                      ["--next"], ["-x", "http://127.0.0.1:8080"], ["-G"], ["--url", API]):
            self.assert_refused(good[:-1] + extra + good[-1:])
            self.assert_refused(good[:1] + extra + good[1:])
        swapped = list(good)
        swapped[1], swapped[2] = swapped[2], swapped[1]
        self.assert_refused(swapped)

    def test_the_token_file_fits_the_form(self) -> None:
        self.assert_refused(request("CREATE", curl=CURL, token=READ, payload=BODY,
                                    BASE_ID=IDS["BASE_ID"], TABLE_ID=IDS["TABLE_ID"]))
        self.assert_refused(request("SCHEMA", curl=CURL, token=WRITE, BASE_ID=IDS["BASE_ID"]))
        self.assert_refused(request("RECORDS", curl=CURL, token=WRITE, BASE_ID=IDS["BASE_ID"],
                                    TABLE_ID=IDS["TABLE_ID"]))

    def test_other_urls_are_refused(self) -> None:
        good = list(request("WHOAMI", curl=CURL, token=READ))
        for url in (
            "http://api.airtable.com/v0/meta/whoami", "https://airtable.com/v0/meta/whoami",
            "https://api.airtable.com.evil.example/v0/meta/whoami",
            "https://api.airtable.com/v1/meta/whoami", "https://content.airtable.com/v0/x",
            "https://api.airtable.com/v0/meta/whoami?api_key=x",
            "https://api.airtable.com/v0/meta/workspaces/wspAAAAAAAAAAAAAA",
            "https://api.airtable.com/v0/meta/bases/appLkNDICXNqxSDhG",
            "https://api.airtable.com/v0/appLkNDICXNqxSDhG/tbltp8DGLhqbUmjK1"
            "?pageSize=100&returnFieldsByFieldId=true",
            "https://api.airtable.com/v0/appLkNDICXNqxSDhG/tbltp8DGLhqbUmjK1"
            "?pageSize=25&returnFieldsByFieldId=true&maxRecords=1",
            "https://api.airtable.com/v0/appLkNDICXNqxSDhG/Table%20Name"
            "?pageSize=25&returnFieldsByFieldId=true",
            "https://api.airtable.com/v0/appLkNDICXNqxSDhG/tbltp8DGLhqbUmjK1/listRecords",
            "https://api.airtable.com/v0/appLkNDICXNqxSDhG/tbltp8DGLhqbUmjK1/rec560UJdUtocSouk"
            "/comments",
            "https://api.airtable.com/v0/bases/appLkNDICXNqxSDhG/webhooks",
            "https://api.airtable.com/v0/app{A,B}/tbltp8DGLhqbUmjK1",
            "https://api.airtable.com/v0/appLkNDICXNqxSDhG/tbltp8DGLhqbUmjK1/rec[1-9]",
            "https://user@api.airtable.com/v0/meta/whoami",
            "https://api.airtable.com:8443/v0/meta/whoami",
            "https://api.airtable.com/v0/meta/whoami#x",
            "https://api.airtable.com/v0/meta/whoami/",
        ):
            self.assert_refused(good[:-1] + [url])
        for record in ("recLkNDICXNqxSDh", "recLkNDICXNqxSDhGG", "tblLkNDICXNqxSDhG",
                       "rec560UJdUtocSou-", "RECORD_ID"):
            self.assert_refused(request("RECORD", curl=CURL, token=READ, BASE_ID=IDS["BASE_ID"],
                                        TABLE_ID=IDS["TABLE_ID"], RECORD_ID=record))
        # Two URLs, or no URL at the end.
        self.assert_refused([*good, "https://api.airtable.com/v0/meta/bases"])
        self.assert_refused(good[:-1])

    def test_query_values_have_the_documented_names_and_order(self) -> None:
        self.assertEqual(classify(self.records()), "RECORDS")
        self.assertEqual(
            classify(self.records("view=viwQpsuEDqHFqegkp", "fields%5B%5D=" + FIELD,
                                  "fields%5B%5D=fldK2mPq7RtX9vB4a")), "RECORDS")
        for queries in (
            ("+filterByFormula=1",), ("filterByFormula@/etc/passwd",), ("@/etc/passwd",),
            ("maxRecords=1",), ("sort%5B0%5D%5Bfield%5D=" + FIELD,), ("pageSize=100",),
            ("fields[]=" + FIELD,), ("view=Grid view",), ("view=viwQpsuEDqHFqegkp",) * 2,
            ("offset=OFFSET",), ("offset=itr/../x?y",), ("offset=" + "a" * 101,),
            ("fields%5B%5D=" + FIELD, "view=viwQpsuEDqHFqegkp"),
            ("offset=itrUq0TQ5HS6fBtX5", "fields%5B%5D=" + FIELD),
            ("fields%5B%5D=" + FIELD, "fields%5B%5D=" + FIELD),
            ("fields%5B%5D=Name",), ("filterByFormula=",), ("cellFormat=string",),
            ("filterByFormula=TRUE()", "filterByFormula=TRUE()"), ("=x",), ("view",),
        ):
            self.assert_refused(self.records(*queries))
        self.assert_refused(self.records(*["fields%5B%5D=fld" + f"{n:014d}" for n in range(21)]))
        self.assertEqual(
            classify(self.records(*["fields%5B%5D=fld" + f"{n:014d}" for n in range(20)])),
            "RECORDS")
        bases = request("BASES", curl=CURL, token=READ)
        self.assertEqual(classify(bases), "BASES")
        self.assertEqual(classify(request("BASES", curl=CURL, token=READ,
                                          queries=("offset=itrUq0TQ5HS6fBtX5",))), "BASES")
        self.assert_refused(request("BASES", curl=CURL, token=READ, queries=("view=x",)))
        # A pair without its option, or a lone option.
        self.assert_refused((*bases[:-1], "offset=x", bases[-1]))
        self.assert_refused((*bases[:-1], "--url-query", bases[-1]))
        # Query pairs only in BASES and RECORDS.
        schema = request("SCHEMA", curl=CURL, token=READ, BASE_ID=IDS["BASE_ID"])
        self.assert_refused((*schema[:-1], "--url-query", "offset=x", schema[-1]))

    def test_writes_are_exact(self) -> None:
        ids = {"BASE_ID": IDS["BASE_ID"], "TABLE_ID": IDS["TABLE_ID"]}
        create = list(request("CREATE", curl=CURL, token=WRITE, payload=BODY, **ids))
        update = list(request("UPDATE", curl=CURL, token=WRITE, payload=BODY, **ids,
                              RECORD_ID=IDS["RECORD_ID"]))
        head = create[: len(PREFIX)]
        record_url = update[-1]
        for tail in (
            ["-X", "PUT", "--json", BODY, record_url],
            ["-X", "DELETE", record_url],
            ["-X", "PATCH", "--json", BODY, create[-1]],
            ["--json", BODY, record_url],
            ["--json", "@/Users/alice/body.json", create[-1]],
            ["--json", BODY, "--json", BODY, create[-1]],
            ["-X", "PATCH", "-X", "PATCH", "--json", BODY, record_url],
            ["-d", BODY, create[-1]],
            ["--json", BODY, create[-1] + "?typecast=true"],
            ["-X", "PATCH", "--json", BODY, record_url, record_url],
            ["--url-query", "typecast=true", "--json", BODY, create[-1]],
            ["-X", "POST", "--json", BODY, create[-1]],
        ):
            self.assert_refused(head + tail)
        self.assertEqual(classify(create), "CREATE")
        self.assertEqual(classify(update), "UPDATE")


class MentionTests(unittest.TestCase):
    def test_forbidden_mentions_outside_fences_are_counted(self) -> None:
        for path, expected in MENTIONS.items():
            text = read_text(path)
            if path == CATALOG_JSON:
                catalog = json.loads(text)
                text = catalog["summary"] + "\n" + catalog["description"]
            found = dict(forbidden_mentions(text))
            wanted = {key: count for key, count in expected.items() if count}
            self.assertEqual(found, wanted, path.name)

    def test_the_mention_scanner_finds_what_it_must(self) -> None:
        for text, key in (
            ("run curl -v to see headers", "-v"), ("add `-H` and a header", "-H"),
            ("use --insecure", "--insecure"), ("send `-X DELETE`", "-X"),
            ("`--json @body.json`", "@file"), ("open http://example.com", "http://"),
            ("the content.airtable.com host", "content.airtable.com"),
            ("set `typecast`", "`typecast`"), ("route /webhooks", "/webhooks"),
            ("query `maxRecords`", "`maxRecords`"), ("?api_key=x", "api_key="),
        ):
            self.assertIn(key, forbidden_mentions(text), text)
        for text in ("`-X PATCH` of UPDATE", "`-X`, `PATCH`", "-rw-------", "drwx------",
                     "`--url-query` and `--json`", "http://127.0.0.1:8766/callback",
                     "run `command -v curl`", "`ls -lL`", "`rm -f`", "`ortie -a`",
                     "`set -e`"):
            self.assertEqual(forbidden_mentions(text), Counter(), text)


class FenceTests(unittest.TestCase):
    def test_each_document_uses_only_its_fence_languages(self) -> None:
        for path, expected in FENCES.items():
            text = read_text(path)
            languages = fence_languages(text)
            self.assertEqual(Counter(languages), expected, path.name)
            self.assertNotIn("", languages, path.name)
            # Every fence marker belongs to a block that the parser recognises.
            self.assertEqual(fence_markers(text), 2 * len(languages), path.name)
        self.assertEqual(set(DOCUMENTS), set(FENCES))

    def test_query_names_are_stated_where_the_values_are_explained(self) -> None:
        query = normalized(section(read_text(SKILL_MD), "## Query values"))
        for name in QUERY_NAMES:
            self.assertIn(f"`{name}=`", query)
        for path in (COMMANDS_MD, SAFETY_MD, README_MD):
            text = normalized(read_text(path))
            self.assertIn("`view=`, `filterByFormula=`, `fields%5B%5D=` or `offset=`", text,
                          path.name)


if __name__ == "__main__":
    unittest.main()
