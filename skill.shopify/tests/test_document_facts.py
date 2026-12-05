"""Facts the documents state, checked against the scripts: fences, extras, scopes and limits."""

from __future__ import annotations

import ast
import json
import re
import unittest
from pathlib import Path

from tests.fakes import (
    COLLECTION,
    ERROR_EXTRAS,
    ORDER,
    PRODUCT,
    SHOP,
    VARIANT,
    ScriptTestCase,
    collection_data,
    connection,
    graphql,
    identity,
    inventory_data,
    order_data,
    product_data,
    sent,
    token_reply,
)
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    README_MD,
    RELEASE_STATUS,
    SAFETY_MD,
    SCRIPT,
    SETUP_MD,
    SKILL_MD,
    bullet_items,
    fence_tags,
    fenced_blocks,
    json_blocks,
    load_script,
    normalized,
    prose,
    read_text,
    requests_in,
    section,
)
from tests.test_script_source import selections

FENCE_TAGS = {
    README_MD: {"text", "sh"},
    SETUP_MD: {"sh"},
    SKILL_MD: {"json"},
    COMMANDS_MD: {"json", "text"},
    SAFETY_MD: set(),
    AGENTS_MD: {"sh"},
}
# The access scope each selected field needs, from Shopify's Admin API reference: products,
# collections and variants need read_products, also where an order's line item selects them,
# inventory levels read_inventory (a location accepts read_inventory), and orders read_orders.
FIELD_SCOPES = {
    ("Query", "products"): "read_products",
    ("Query", "product"): "read_products",
    ("Query", "collections"): "read_products",
    ("Query", "collection"): "read_products",
    ("Query", "productVariant"): "read_products",
    ("InventoryItem", "inventoryLevels"): "read_inventory",
    ("Query", "orders"): "read_orders",
    ("Query", "order"): "read_orders",
    ("LineItem", "variant"): "read_products",
    ("ProductVariant", "product"): "read_products",
}
# SKILL.md's sentences about exit codes, with the error codes each one stands for. A new code for
# one of these exits fails the test until its sentence has been reviewed.
SKILL_EXIT_SENTENCES = {
    "3": (
        "3 means the credential file is missing, unsafe, invalid or for another shop",
        {"credential_missing", "credential_unsafe", "credential_invalid"}
        | {"credential_shop_mismatch"},
    ),
    "4": (
        "4 means Shopify refused the credential, a scope or the data, or the shop is unavailable",
        {"credentials_refused", "unauthorized", "scope_missing", "scope_excess"}
        | {"access_denied", "order_data_refused"}
        | {"route_not_found", "shop_inactive", "shop_frozen", "shop_forbidden", "shop_locked"}
        | {"security_rejected"},
    ),
    "7": (
        "Exit code 7 means Shopify throttled or rate-limited the request",
        {"throttled", "rate_limited"},
    ),
    "8": (
        "On exit code 8, try once more only if the user agrees",
        {"network_error", "tls_failed", "deadline_exceeded", "shopify_unavailable"},
    ),
}


class FenceTests(unittest.TestCase):
    def test_every_fence_has_a_tag_the_checks_read(self):
        for path, allowed in FENCE_TAGS.items():
            text = read_text(path)
            tags = fence_tags(text)
            self.assertLessEqual(set(tags), allowed, path.name)
            parsed = sum(len(fenced_blocks(text, tag)) for tag in allowed)
            self.assertEqual(parsed, len(tags), path.name)

    def test_the_fence_reader_refuses_odd_fences(self):
        self.assertEqual(fence_tags("```jsonc\n{}\n```\n"), ["jsonc"])
        self.assertEqual(fence_tags("  ```sh\nx\n  ```\n"), ["sh"])
        self.assertEqual(fenced_blocks("  ```sh\nx\n  ```\n", "sh"), [])
        for text in ("```sh\nx\n", "```sh\nx\n````\n", "```sh\nx\n```sh\n"):
            with self.assertRaises(ValueError, msg=text):
                fence_tags(text)

    def test_every_json_block_in_commands_md_is_a_request(self):
        self.assertEqual(len(requests_in(COMMANDS_MD)), len(json_blocks(COMMANDS_MD)))


class ErrorExtrasTests(unittest.TestCase):
    def test_documented_extras_are_the_ones_the_tests_allow(self):
        documented = {}
        for item in bullet_items(section(read_text(COMMANDS_MD), "## Output")):
            fields, separator, codes = item.partition(": ")
            self.assertEqual(separator, ": ", item)
            # Each item names one field first; later spans only describe its values.
            (field,) = re.match(r"`([a-z_]+)`", fields).groups()
            for code in re.findall(r"`([a-z_]+)`", codes):
                documented.setdefault(code, set()).add(field)
        self.assertEqual(documented, ERROR_EXTRAS)
        self.assertLessEqual(set(ERROR_EXTRAS), set(load_script().ERRORS))


class ScopeTableTests(ScriptTestCase):
    """Run every read command once and derive the scopes it needs from the documents it sends."""

    def needed_scopes(self):
        s = "--shop=" + SHOP
        runs = {
            "products": (["products", s], {"products": connection([])}),
            "product": (["product", s, "--product=" + PRODUCT], product_data()),
            "collections": (["collections", s], {"collections": connection([])}),
            "collection": (["collection", s, "--collection=" + COLLECTION], collection_data()),
            "inventory": (["inventory", s, "--variant=" + VARIANT], inventory_data()),
            "orders": (["orders", s], {"orders": connection([])}),
            "order": (["order", s, "--order=" + ORDER], order_data()),
        }
        self.assertEqual(set(runs), set(self.shopify.PAGING))
        needed = {}
        for command, (argv, data) in runs.items():
            code, _, opener, _ = self.execute(argv, token_reply(), identity(), graphql(data))
            self.assertEqual(code, 0, command)
            scopes = set()
            for operation in sent(opener)[1:]:
                for parent, field, _ in selections(self.model.DOCUMENTS[operation]):
                    scopes.add(FIELD_SCOPES.get((parent, field)))
            scopes.discard(None)
            self.assertEqual(scopes, set(self.shopify.REQUIRED[command]), command)
            for scope in scopes:
                needed.setdefault(scope, set()).add(command)
        return needed

    def documented_scopes(self, path):
        rows = re.findall(r"^\| `(read_[a-z]+)` \| (.*) \|$", read_text(path), re.MULTILINE)
        self.assertTrue(rows, path.name)
        return {scope: set(re.findall(r"`([a-z]+)`", commands)) for scope, commands in rows}

    def test_both_scope_tables_name_the_commands_that_need_each_scope(self):
        needed = self.needed_scopes()
        needed["read_locations"] = set()
        for path in (README_MD, SETUP_MD):
            self.assertEqual(self.documented_scopes(path), needed, path.name)
            self.assertEqual(set(self.documented_scopes(path)), set(self.shopify.ALLOWED_SCOPES))


class SkillExitSentenceTests(unittest.TestCase):
    def test_skill_md_names_exit_codes_as_the_script_does(self):
        errors, text = load_script().ERRORS, normalized(read_text(SKILL_MD))
        for exit_code, (sentence, codes) in SKILL_EXIT_SENTENCES.items():
            self.assertIn(sentence, text)
            script = {code for code, (number, _) in errors.items() if str(number) == exit_code}
            self.assertEqual(script, codes, exit_code)
        mentioned = set()
        for first, second in re.findall(r"[Ee]xit codes? ([0-9]+)(?: and ([0-9]+))?", text):
            mentioned.update(number for number in (first, second) if number)
        self.assertEqual(mentioned, set(SKILL_EXIT_SENTENCES))
        self.assertEqual(errors["order_data_refused"][0], 4)


def script_statuses():
    """Every next_status value the script can set, read from its source: assignments to status or
    to an envelope's next_status, and the status argument of _ok and _listing_envelope."""
    found = set()
    for node in ast.walk(ast.parse(SCRIPT.read_text(encoding="ascii"))):
        pairs = []
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Tuple) and isinstance(node.value, ast.Tuple):
                    pairs += list(zip(target.elts, node.value.elts, strict=True))
                else:
                    pairs.append((target, node.value))
        named = isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
        if named and node.func.id in ("_ok", "_listing_envelope") and len(node.args) > 5:
            pairs.append((ast.Name(id="status"), node.args[5]))
        for target, value in pairs:
            status = isinstance(target, ast.Name) and target.id == "status"
            slot = (
                isinstance(target, ast.Subscript) and ast.unparse(target.slice) == "'next_status'"
            )
            if (status or slot) and isinstance(value, ast.Constant):
                found.add(value.value)
    return found


def documented_statuses(path):
    (item,) = [
        item
        for item in bullet_items(section(read_text(path), "## Paging"))
        if item.startswith("`next_status`")
    ]
    return {
        name for name in re.findall(r"`([a-z_]+)`", item) if name not in ("next_status", "next")
    }


class NextStatusTests(unittest.TestCase):
    def test_both_status_lists_name_exactly_the_statuses_the_script_sets(self):
        statuses = script_statuses()
        self.assertEqual(
            statuses,
            {
                "more",
                "none",
                "window_end",
                "repeated",
                "too_long",
                "budget",
                "deadline",
                "truncated",
            },
        )
        for path in (SKILL_MD, COMMANDS_MD):
            self.assertEqual(documented_statuses(path), statuses, path.name)


def documented_data_keys():
    """Each command's top-level data keys, as the "Output `data`:" sentence of its section in
    commands.md lists them, without the nested keys in parentheses."""
    keys = {}
    for part in read_text(COMMANDS_MD).split("\n## ")[1:]:
        words = {json.loads(block)["arguments"][5] for block in fenced_blocks(part, "json")}
        match = re.search(r"Output `data`: (.*?)\.(?:\s|$)", normalized(prose(part)))
        if not words or match is None:
            continue
        body, previous = match.group(1), None
        while body != previous:
            body, previous = re.sub(r"\([^()]*\)", "", body), body
        for word in words:
            keys[word] = sorted(re.findall(r"`([a-z0-9_]+)`", body))
    return keys


class DataKeyTests(ScriptTestCase):
    """Every command prints exactly the top-level data keys commands.md lists for it."""

    def test_every_command_prints_its_documented_data_keys(self):
        s = "--shop=" + SHOP
        runs = {
            "check": (["check", s], ()),
            "whoami": (["whoami", s], (token_reply(), identity())),
            "products": (["products", s], {"products": connection([])}),
            "product": (["product", s, "--product=" + PRODUCT], product_data()),
            "collections": (["collections", s], {"collections": connection([])}),
            "collection": (["collection", s, "--collection=" + COLLECTION], collection_data()),
            "inventory": (["inventory", s, "--variant=" + VARIANT], inventory_data()),
            "orders": (["orders", s], {"orders": connection([])}),
            "order": (["order", s, "--order=" + ORDER], order_data()),
        }
        documented = documented_data_keys()
        self.assertEqual(set(documented), set(runs))
        for command, (argv, data) in runs.items():
            steps = data if isinstance(data, tuple) else (token_reply(), identity(), graphql(data))
            code, envelope, _, _ = self.execute(argv, *steps)
            self.assertEqual((code, sorted(envelope["data"])), (0, documented[command]), command)


class LimitTests(unittest.TestCase):
    def test_documented_limits_are_the_script_constants(self):
        s = load_script()
        m = s.MODEL
        rows = m.PAGE_SIZE * s.MAX_PAGE
        expected = {
            README_MD: (
                f"larger than {s.MAX_CREDENTIAL_BYTES // 1024} KiB",
                f"at most {s.MAX_PAGE} pages of {m.PAGE_SIZE} rows",
                f"Output over {s.STDOUT_BUDGET // 1024} KiB",
                f"up to {s.STDOUT_BUDGET // 1024} KiB of JSON per command",
                f"at most {m.DESCRIPTION_SLACK} characters more",
                f"cuts descriptions at {m.MAX_DESCRIPTION:,} characters",
                f"can return up to {rows} rows",
                f"stop after about {s.COMMAND_DEADLINE} seconds",
                f"orders created in the last {s.ORDER_WINDOW_DAYS} days",
            ),
            SETUP_MD: (f"larger than {s.MAX_CREDENTIAL_BYTES // 1024} KiB",),
            SKILL_MD: (
                f"1 to {s.MAX_SEARCH} characters",
                f"expires after {s.NEXT_LIFETIME // 60} minutes",
                f"at most {s.MAX_PAGE} pages of {m.PAGE_SIZE}",
                f"N from 2 to {s.MAX_PAGE}",
                f"created in the last {s.ORDER_WINDOW_DAYS} days",
            ),
            COMMANDS_MD: (
                f"the script itself prints less than {s.STDOUT_BUDGET:,}",
                f"stop after about {s.COMMAND_DEADLINE} seconds",
                f"with less than {s.MIN_SECONDS_FOR_REQUEST} seconds left",
                f"makes at most {s.MAX_REQUESTS} requests",
                f"1 to {s.MAX_SEARCH} characters in NFC",
                f"at most {s.MAX_NEXT_ARGUMENT:,} bytes",
                f"fits in {s.MAX_NEXT_ARGUMENT:,} bytes",
                f"up to {m.MAX_DESCRIPTION:,} characters",
                f"plus a {m.DESCRIPTION_SLACK}-character margin",
                f"variant titles and location names allow {m.MAX_TITLE:,} characters, handles and"
                f" SKUs {m.MAX_HANDLE:,},"
                f" statuses {m.MAX_STATUS}, order names {m.MAX_ORDER_NAME} and order statuses"
                f" {m.MAX_ORDER_STATUS}",
                f"at most {s.MAX_PAGE} pages of {m.PAGE_SIZE} rows",
                f"only for {s.NEXT_LIFETIME // 60} minutes",
                "followed by 1 to 20 digits without a leading zero",
                f"at most {s.MAX_EXCESS_SCOPES} scope handles",
                f"at most {s.MAX_CODES} enum-shaped",
                f"clock minus {s.ORDER_WINDOW_DAYS} days",
            ),
            SAFETY_MD: (
                f"descriptions of up to {m.MAX_DESCRIPTION:,} characters (plus a"
                f" {m.DESCRIPTION_SLACK}-character margin)",
            ),
        }
        for path, phrases in expected.items():
            text = normalized(read_text(path))
            for phrase in phrases:
                self.assertIn(phrase, text, path.name)
        self.assertEqual(
            (m.MAX_WAIT_SECONDS, s.MIN_TOKEN_SECONDS, s.MAX_TOKEN_SECONDS), (60, 60, 86400)
        )


class EgressFactTests(unittest.TestCase):
    def test_the_readme_lists_exactly_the_hosts_and_paths_the_script_contacts(self):
        s = load_script()
        hosts = section(read_text(README_MD), "## Hosts the script contacts")
        urls = re.findall(r"`(https://[^`]+)`", hosts)
        expected = [
            "https://<shop>.myshopify.com" + path for path in (s.TOKEN_PATH, s.GRAPHQL_PATH)
        ]
        self.assertEqual(urls, expected)
        self.assertIn("The script contacts no other host.", normalized(hosts))

    def test_the_release_status_is_one_sentence_in_the_readme(self):
        # Since the owner's catalog rewrite of 2026-11-30 the README's install sentence is the
        # one place that names the Registry, and no "Release status" remains.
        text = normalized(read_text(README_MD))
        self.assertEqual(text.count(RELEASE_STATUS), 1)
        self.assertNotIn("Release status", text)
        self.assertEqual(text.count("Registry"), RELEASE_STATUS.count("Registry"))

    def test_the_other_recipients_and_the_profile_are_named_everywhere(self):
        catalog = json.loads(read_text(CATALOG_JSON))["description"]
        for name, text in (
            ("SKILL.md", read_text(SKILL_MD)),
            ("README.md", read_text(README_MD)),
            ("safety.md", read_text(SAFETY_MD)),
            ("catalog.json", catalog),
        ):
            text = normalized(text).lower().replace("-", " ")
            for phrase in (
                "web search",
                "image generation",
                "profile",
                "mcp" if name != "catalog.json" else "tool",
            ):
                self.assertIn(phrase, text, (name, phrase))
            if name != "SKILL.md":
                self.assertIn("memory", text, name)
            self.assertIn("other tool" if name == "SKILL.md" else "without", text, name)

# Core's approval dialog and earlier turns as they are today. Since Core commit 73677b440
# (2026-11-25) the dialog also offers "Allow for this request", which lets the identical
# command run again without asking until the prompt finishes. Since Core commit 305c0dd10
# (2026-10-25) Core keeps no fixed window of earlier turns: it replaces them with a summary
# when a conversation outgrows the model's context budget.
_CORE_PLUGIN = Path(__file__).resolve().parents[1]
_CORE_DOCUMENTS = sorted(
    path
    for path in _CORE_PLUGIN.rglob("*.md")
    if "tests" not in path.relative_to(_CORE_PLUGIN).parts
)
# Statements about Core that were true before those commits and are not any more.
_CORE_STALE = (
    "each approval applies to that one command only",
    "10 earlier turns",
    "within 12,000 characters",
    "next turn fails",
    "next turn does not start",
    "refuses to start a turn",
    "newest turns",
    "no longer passed on",
)


# The disclosures, in any letter case: the dialog's three choices, what "Allow for this request"
# repeats, and the request to choose "Approve once" for every command that changes something.
_CORE_CHOICES = ('"approve once"', '"allow for this request"', '"deny"')
_CORE_REPEAT = (
    "identical command", "run again without asking", "until the current prompt finishes",
)


def _core_normalized(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def _core_lacks(path: Path, fragments: tuple[str, ...]) -> list[str]:
    """Return the fragments a document lacks, ignoring letter case and line breaks."""
    text = _core_normalized(path).lower()
    return [fragment for fragment in fragments if fragment.lower() not in text]


class CoreApprovalChoiceTests(unittest.TestCase):
    def test_readme_names_both_choices(self) -> None:
        readme = _CORE_PLUGIN / "README.md"
        self.assertEqual(_core_lacks(readme, _CORE_CHOICES + _CORE_REPEAT), [])

    def test_fragments_ignore_case_and_line_breaks(self) -> None:
        self.assertTrue(_core_lacks(_CORE_PLUGIN / "README.md", ("not in any readme 7f3a",)))
        self.assertFalse(
            _core_lacks(_CORE_PLUGIN / "README.md", tuple(f.upper() for f in _CORE_CHOICES))
        )


# AGENTS.md keeps its records of Core as it was, dated or pinned to a commit, as history. A record
# that names a removed Core rule may stay only when a dated correction follows it right away; the
# removed rules may appear nowhere else.
_CORE_AGENTS = _CORE_PLUGIN / "AGENTS.md"
_CORE_FIX = re.compile(r"\n- \d{4}-\d{2}-\d{2} correction to the record above: ")


def _core_corrected_records(text: str) -> list[str]:
    """Return each record that names a removed Core rule and that a dated correction follows."""
    return [
        record
        for record in re.findall(r"^- .*(?:\n  .+)*", text, re.MULTILINE)
        if any(phrase in " ".join(record.split()) for phrase in _CORE_STALE)
        and _CORE_FIX.match(text.split(record, 1)[1])
    ]


class CoreEarlierTurnsTests(unittest.TestCase):
    def test_no_document_keeps_a_removed_core_rule(self) -> None:
        for path in _CORE_DOCUMENTS:
            text = path.read_text(encoding="utf-8")
            if path == _CORE_AGENTS:
                for record in _core_corrected_records(text):
                    text = text.replace(record, "")
            text = " ".join(text.split())
            for phrase in _CORE_STALE:
                with self.subTest(document=path.name, phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_only_a_record_with_a_dated_correction_is_kept(self) -> None:
        record = "- 2026-10-01: Core passes on at most\n  10 earlier turns within 12,000 characters."
        fix = "\n- 2026-12-05 correction to the record above: Core compacts them now.\n"
        self.assertEqual(_core_corrected_records(record + fix), [record])
        for text in (
            record + "\n",
            record + "\n- 2026-12-05: Core compacts them now.\n",
            record + "\n\n- 2026-12-05 correction to the record above: later.\n",
            "- 2026-10-01: Core reads files.\n" + fix,
        ):
            self.assertEqual(_core_corrected_records(text), [], text)

    def test_agents_md_holds_no_record_of_a_removed_rule_today(self) -> None:
        text = _CORE_AGENTS.read_text(encoding="utf-8")
        self.assertEqual(_core_corrected_records(text), [])


if __name__ == "__main__":
    unittest.main()
