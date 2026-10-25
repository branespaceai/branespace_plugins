"""Every document states the same exact forms, statements and body lines, and every documented
request is allowed."""

from __future__ import annotations

import json
import re
import shlex
import unittest

from tests.policy import check_body, classify
from tests.support import (
    AGENTS_MD,
    ALICE_REALM,
    ALICE_SANDBOX,
    COMMANDS_MD,
    CREATE_LINES,
    DOCUMENTS,
    ENTITIES,
    EXAMPLE_RID,
    FORMS,
    LINE_LINES,
    PREFIX,
    QUERY_ENTITIES,
    README_MD,
    READS,
    SAFETY_MD,
    SKILL_MD,
    STATEMENTS,
    TAILS,
    UPDATE_LINES,
    VERIFICATION_LINES,
    WRITES,
    fenced_blocks,
    json_blocks,
    normalized,
    read_text,
    request,
    requests_in,
    section,
    sh_lines,
)

_SPAN = re.compile(r"`([^`]+)`")
# Exact hosts, routes, options and keys SKILL.md's Forbidden section must name.
_FORBIDDEN = (
    "any URL that is not exactly one of the forms above", "`http://` URLs",
    "the other environment's host", "another realm ID", "Intuit's sign-in and token hosts",
    "Intuit's MCP server", "the Payments API, GraphQL", "any link from a reply (`InvoiceLink`, "
    "`TempDownloadUri`, `FileAccessUri`)", "`--url`, a second URL, and `-L` or `--location`",
    "sending (`/send`, `sendTo`), PDFs (`/pdf`), attachments (`/upload`, `/download`, "
    "`/attachable`), `/batch`, change data capture (`/cdc`), deletes and voids "
    "(`operation=delete`, `operation=void`)",
    "every write but UPDATE and CREATE (invoices, payments, bill payments, journal entries, "
    "deposits, transfers, purchases, sales receipts, credit memos, customers, vendors, items, "
    "accounts, preferences and company settings)",
    "reads of other entities, detail and aging reports, and any other route",
    "any statement not in Query statements", "any other `--url-query` key",
    "Intuit's `date_macro`, `include` and `qzurl`", "a report period over 184 days",
    "another `minorversion`", "any `-X`, such as `-X DELETE`; `-G` or `-I`",
    "a write to a production company or with a production config file",
    "`TxnStatus`, `EmailStatus`, `BillEmail`, `DocNumber`, `TaxCodeRef`, `TxnTaxDetail`, "
    "`CurrencyRef`, `ProjectRef`, `\"sparse\":false` or a second request ID",
    "a second `-K`", "any other `-H` (such as `Authorization` or `Content-Type`)",
    "`--json @FILE`", "a second `--json`",
    *(f"`{name}`" for name in ("-d", "--data", "--data-binary", "--data-raw", "--data-urlencode",
                               "-F", "-T", "--variable", "--expand-url", "-g", "-v", "--trace",
                               "--trace-ascii", "-D", "-i", "-w", "-o", "-O", "-c", "--libcurl",
                               "-k", "--insecure", "--cacert", "--capath", "-x", "--proxy",
                               "--noproxy", "--resolve", "--connect-to", "-:", "--next", "-Z",
                               "--parallel", "--retry", "--compressed")),
    "a `--url-query` value with `@` or `+` in place of its `NAME=`",
    "any option starting with `--no-`", "any prefix option given again",
    "the helper, `python3` or any other program", "`CURL_HOME=`", "a shell",
    "printing the environment",
    "any amount, quantity, date or text for a write that the user did not give",
)
# Words that would reach past the forms if the Allowed requests section named them.
_NOT_ALLOWED = (
    "PATCH", "PUT", "DELETE", "-G", "-g", "-v", "-o", "-L", "-k", "--data", "send", "pdf",
    "upload", "attachable", "batch", "cdc", "void", "invoice/", "payment/", "journalentry",
    "date_macro", "mcp", "GraphQL",
)


class AllowlistTests(unittest.TestCase):
    def test_forms_are_the_documented_ten(self) -> None:
        self.assertEqual(FORMS, ("COMPANY", "PREFS", "READ", "QUERY", "PROFIT_LOSS",
                                 "BALANCE_SHEET", "TRIAL_BALANCE", "CASH_FLOW", "UPDATE",
                                 "CREATE"))
        self.assertEqual(READS + WRITES, FORMS)
        for form, tail in TAILS.items():
            self.assertEqual(classify((*PREFIX, *tail)), form)
            self.assertTrue(tail[-1].startswith("https://"), form)
            self.assertEqual(tail[-2 if form in READS else -4], "minorversion=75", form)
            if form in WRITES:
                self.assertEqual(tail[:2], ("--url-query", "requestid=RID"))
                self.assertIn("sandbox-quickbooks.api.intuit.com", tail[-1])

    def test_readme_and_agents_list_exactly_the_allowed_forms(self) -> None:
        sentences = {
            README_MD: r"The allowed forms are (.*?)\.\s",
            AGENTS_MD: r"exactly these forms:(.*?),\s+in the exact",
        }
        for path, pattern in sentences.items():
            (listed,) = re.findall(pattern, read_text(path), re.DOTALL)
            self.assertEqual(_SPAN.findall(listed), list(FORMS), path.name)

    def test_prefix_is_stated_identically(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD):
            lists = [block for block in json_blocks(path) if isinstance(block, list)]
            self.assertEqual(lists, [list(PREFIX)], path.name)
        agents = normalized(read_text(AGENTS_MD))
        self.assertIn("`" + " ".join(PREFIX[1:]) + "`", agents)
        self.assertIn("Then come exactly the form's `--url-query` pairs, `minorversion=75` last, "
                      "then for a write exactly `--json` and one body, and then one URL.", agents)

    def test_every_fenced_block_has_a_pinned_shape(self) -> None:
        blocks = json_blocks(COMMANDS_MD)
        for block in blocks:
            self.assertTrue(
                block == list(PREFIX)
                or (isinstance(block, dict) and set(block) == {"executable", "arguments", "cwd"}),
                block,
            )
        self.assertEqual(len(blocks), 1 + len(requests_in(COMMANDS_MD)))
        self.assertEqual([type(block) for block in json_blocks(SKILL_MD)], [list, dict])
        self.assertEqual(
            fenced_blocks(read_text(SKILL_MD), "text"),
            ["\n".join(lines) + "\n" for lines in (tuple(STATEMENTS), UPDATE_LINES, CREATE_LINES,
                                                   LINE_LINES)],
        )
        self.assertEqual(sh_lines(AGENTS_MD), list(VERIFICATION_LINES))


class SkillShapeTests(unittest.TestCase):
    def test_skill_states_exactly_the_tails(self) -> None:
        (tails,) = [block for block in json_blocks(SKILL_MD) if isinstance(block, dict)]
        self.assertEqual(list(tails), list(FORMS))
        self.assertEqual(tails, {form: list(tail) for form, tail in TAILS.items()})

    def test_documented_bodies_and_lines_fit_together(self) -> None:
        for form, lines in (("UPDATE", UPDATE_LINES), ("CREATE", CREATE_LINES)):
            for body in lines:
                self.assertEqual(check_body(form, body), form, body)
                self.assertEqual(classify(request(form, body=body)), form, body)
        # Each line parses as JSON once its placeholders are values, and a create line with
        # concrete LINES is a valid body.
        for body in (*UPDATE_LINES, *CREATE_LINES, *LINE_LINES):
            concrete = re.sub(r"\b(?:AMOUNT|PRICE)\b", "1.00", re.sub(r"\bQTY\b", "1", body))
            concrete = concrete.replace("[LINES]", "[" + LINE_LINES[0] + "]")
            concrete = re.sub(r"\b(?:AMOUNT|PRICE)\b", "1.00", re.sub(r"\bQTY\b", "1", concrete))
            self.assertIsInstance(json.loads(concrete), dict, body)
        for create in CREATE_LINES:
            body = create.replace("[LINES]", "[" + LINE_LINES[1] + "]")
            for name, value in (("CUSTOMER_ID", "58"), ("ITEM_ID", "19"),
                                ("NOTE", f"[brane {EXAMPLE_RID}] Survey"), ("TEXT", "Note"),
                                ("QTY", "2"), ("PRICE", "125.00"), ("AMOUNT", "250.00")):
                body = body.replace(name, value)
            body = body.replace('"DATE"', '"2026-10-15"')
            self.assertEqual(check_body("CREATE", body, EXAMPLE_RID, False), "CREATE", body)

    def test_allowed_section_mentions_nothing_that_reaches_past_the_forms(self) -> None:
        allowed = section(read_text(SKILL_MD), "## Allowed requests")
        for word in _NOT_ALLOWED:
            self.assertNotRegex(allowed, rf"(?<![\w-]){re.escape(word)}(?![\w-])", word)

    def test_forbidden_section_names_the_dangerous_forms(self) -> None:
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        for phrase in _FORBIDDEN:
            self.assertIn(phrase, forbidden)

    def test_prose_lists_name_what_the_policy_accepts(self) -> None:
        allowed = normalized(section(read_text(SKILL_MD), "## Allowed requests"))
        (read,) = re.findall(r"ENTITY is (.*?), in lower case\.", allowed)
        self.assertEqual(_SPAN.findall(read), list(ENTITIES))
        statements = normalized(section(read_text(SKILL_MD), "## Query statements"))
        (listed,) = re.findall(r"- ENTITY is (.*?)\. TXN is", statements)
        self.assertEqual(_SPAN.findall(listed), list(QUERY_ENTITIES))
        (txn,) = re.findall(r"TXN is (.*?), which lists the open ones\.", statements)
        fields = {}
        for part in re.split(r"; (?:and )?", txn):
            names, field = part.rsplit(" with ", 1)
            fields[field.strip("`")] = tuple(_SPAN.findall(names))
        self.assertEqual(fields, {template.split(" WHERE ")[1].split()[0]: entities
                                  for template, entities in STATEMENTS.items()
                                  if " TXN " in template})
        reports = normalized(section(read_text(SKILL_MD), "## Reports"))
        (method,) = re.findall(r"METHOD is (.*?), as the user chooses", reports)
        self.assertEqual(_SPAN.findall(method), ["Accrual", "Cash"])

    def test_write_steps_keep_their_order(self) -> None:
        for heading, order in (
            ("## Editing an estimate", (
                "Edit only when the user asks for that change in this conversation",
                "Run READ for the estimate in this Run.", "Write the new text with the user",
                "Show the user, in the conversation:", "Wait for the user's explicit agreement",
                "If anything changes, show it again.",
                "Right before the write, in the same Run, run READ for the estimate again.",
                "Send exactly one UPDATE with the agreed values.", "**Success.**",
                "**Not applied.**", "**Unknown outcome.**")),
            ("## Creating an estimate", (
                "Create only when the user asks for that estimate in this conversation",
                "In this Run, run COMPANY, PREFS, READ for the customer and QUERY",
                "Write the lines and texts with the user", "Show the user, in the conversation:",
                "Wait for the user's explicit agreement", "If anything changes, show it again.",
                "Right before the write, in the same Run, repeat the reads of step 2.",
                "Send exactly one CREATE with the agreed values.", "**Success.**",
                "**Not applied.**", "**Unknown outcome.**", "You cannot undo a create")),
        ):
            text = section(read_text(SKILL_MD), heading)
            steps = normalized(text)
            positions = [steps.find(step) for step in order]
            self.assertNotIn(-1, positions, heading)
            self.assertEqual(positions, sorted(positions), heading)
            numbers = re.findall(r"(?m)^([0-9]+)\. ", text)
            self.assertEqual(numbers, [str(n) for n in range(1, len(numbers) + 1)], heading)


class RequestTests(unittest.TestCase):
    def test_every_documented_request_is_allowed(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD):
            for documented in requests_in(path):
                self.assertEqual(documented["executable"], "/usr/bin/env", path.name)
                self.assertEqual(set(documented), {"executable", "arguments", "cwd"})
                self.assertEqual(documented["cwd"], "WORK_DIR")
                classify(documented["arguments"])

    def test_command_reference_covers_each_form_in_order(self) -> None:
        text = read_text(COMMANDS_MD)
        headings = re.findall(r"^## [0-9]+\. (.+)$", text, re.MULTILINE)
        self.assertEqual(headings, ["Read the company", "Read the preferences",
                                    "Read one record", "Query records", "Run a summary report",
                                    "Edit an estimate", "Create an estimate",
                                    "After an unclear write"])
        requests = [documented["arguments"] for documented in requests_in(COMMANDS_MD)]
        self.assertEqual(
            [classify(arguments) for arguments in requests],
            ["COMPANY", "COMPANY", "PREFS", "PREFS", "READ", "READ", "QUERY", "QUERY", "QUERY",
             "PROFIT_LOSS", "BALANCE_SHEET", "TRIAL_BALANCE", "CASH_FLOW", "PROFIT_LOSS",
             "UPDATE", "UPDATE", "CREATE", "CREATE"],
        )
        placeholders = [arguments for arguments in requests if arguments[0] == "CURL"]
        self.assertEqual(placeholders, [list(request(form)) for form in FORMS])
        examples = [arguments for arguments in requests if arguments[0] != "CURL"]
        self.assertEqual(len(examples), 8)
        for arguments in examples:
            self.assertEqual(arguments[0], "/usr/bin/curl")
            self.assertEqual(arguments[15], ALICE_SANDBOX)
            self.assertIn(f"/v3/company/{ALICE_REALM}/", arguments[-1])
            self.assertIsNone(re.search(r"\b(?:HOST|REALM|ENTITY|STATEMENT|START|END|METHOD|"
                                        r"RID|UPDATE_BODY|CREATE_BODY)\b",
                                        " ".join(arguments[15:])), arguments[-1])
        # The write examples use the documents' one example request ID, and the create's marker
        # carries it.
        writes = [arguments for arguments in examples if classify(arguments) in WRITES]
        for arguments in writes:
            self.assertIn("requestid=" + EXAMPLE_RID, arguments)
        create = json.loads(writes[-1][-2])
        self.assertTrue(create["PrivateNote"].startswith(f"[brane {EXAMPLE_RID}]"))
        self.assertEqual([item["Amount"] for item in create["Line"]], [250.0, 120.0])

    def test_no_request_uses_a_shell(self) -> None:
        self.assertEqual(requests_in(SKILL_MD), [])
        for path in DOCUMENTS:
            text = read_text(path)
            self.assertNotIn('"/bin/sh"', text, path.name)
            self.assertNotRegex(text, r"\bsh -c\b", path.name)

    def test_readme_example_line_is_an_allowed_request(self) -> None:
        (block,) = [block for block in fenced_blocks(read_text(README_MD), "text")
                    if block.startswith("/usr/bin/env ")]
        self.assertEqual(block.count("\n"), 1)
        executable, curl, *arguments = shlex.split(block)
        self.assertEqual((executable, curl), ("/usr/bin/env", "/usr/bin/curl"))
        self.assertEqual(classify((curl, *arguments)), "READ")
        self.assertEqual(arguments[14], ALICE_SANDBOX)
        self.assertTrue(arguments[-1].endswith("/estimate/177"))


if __name__ == "__main__":
    unittest.main()
