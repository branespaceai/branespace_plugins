"""The Core facts the documents rely on, read from Core itself.

If one of these fails, Core changed: review the documents that state the fact before changing
the test.
"""

from __future__ import annotations

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from tests.support import (
    AGENTS_MD,
    COMMANDS_MD,
    MAX_ARGUMENT_BYTES,
    MAX_ARGUMENTS,
    MAX_READ_BYTES,
    PREFIX,
    READ_SIZE,
    README_MD,
    SAFETY_MD,
    SKILL_MD,
    normalized,
    read_text,
)

import branespace
from branespace.app.services.computer_executions.approvals.shell_selection import (
    ConversationComputerPlan,
    ShellSelectionUnavailable,
    ShellSelectionView,
    conversation_computer_plan,
    requires_individual_command_review,
)
from branespace.app.services.models.context import tool_retention
from branespace.kernel.domain.agents.sessions.history_contracts import (
    CONVERSATION_HISTORY_SELECTION_CONTRACT,
)
from branespace.kernel.domain.computer.resources.computer_resources import (
    COMPUTER_EXECUTE_MAX_ARGUMENT_COUNT,
    COMPUTER_EXECUTE_MAX_ARGUMENT_UTF8_BYTES,
    COMPUTER_EXECUTE_MAX_STREAM_BYTES,
    COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID,
)
from branespace.kernel.domain.computer.resources.resource_primitives import (
    COMPUTER_EXECUTION_MAX_DEADLINE_MILLISECONDS,
)
from branespace.kernel.domain.governance.computer_delegation_policy import (
    DEFAULT_COMPUTER_ALLOWANCE,
)

_VIEW_TS = Path("shell/web/src/modules/agentic/workspace/view.ts")
_APPROVAL_TS = Path("shell/web/src/modules/agentic/sessions/computerApproval.ts")
_MARKDOWN_TS = Path("shell/web/src/modules/agentic/workspace/markdown.ts")


def _core_root() -> Path:
    return Path(branespace.__file__).resolve().parents[1]


def _web_source(relative: Path) -> str | None:
    path = _core_root() / relative
    return path.read_text(encoding="utf-8") if path.is_file() else None


class ComputerPlanTests(unittest.TestCase):
    def test_macos_and_linux_conversations_admit_exactly_usr_bin_env(self) -> None:
        # SKILL.md item 1 and commands.md: one exact executable, every command approved.
        for platform in ("macos", "linux"):
            plan = conversation_computer_plan(None, SimpleNamespace(platform_family=platform), None)
            self.assertEqual(
                plan.predicate,
                {
                    "schema_id": "computer.execute.predicate.run_delegated.v1",
                    "schema_version": 1,
                    "predicate_ordinal": 1,
                    "approval_requirement": "per_operation",
                    "predicate_kind": "exact_executable",
                    "executable": "/usr/bin/env",
                },
            )

    def test_windows_conversations_admit_only_the_reviewed_powershell(self) -> None:
        # Every document says that on Windows a conversation may run only Windows PowerShell
        # commands, each approved on its own, so this skill's /usr/bin/env forms cannot run.
        view = ShellSelectionView(
            state="selected", computer_selection_id="selection", selection_revision=1,
            review_token="sha256:" + "0" * 64, shell_profile_id="shell.windows.powershell.desktop.v1",
            dialect_id="shell.powershell.desktop.v1",
            executable="C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe",
            executable_revision="sha256:" + "1" * 64,
        )
        predicate = ConversationComputerPlan(view).predicate
        self.assertEqual(predicate["predicate_kind"], "advertised_shell")
        self.assertIs(predicate["arbitrary_shell_script"], True)
        self.assertNotEqual(predicate["executable"], "/usr/bin/env")
        self.assertTrue(
            requires_individual_command_review(
                COMPUTER_EXECUTE_TRUSTED_HOST_WINDOWS_CREATE_PROCESS_CONTRACT_ID, predicate
            )
        )
        other = SimpleNamespace(platform_family="windows", contract_id="another.contract")
        with self.assertRaises(ShellSelectionUnavailable):
            conversation_computer_plan(None, other, None)


class LimitTests(unittest.TestCase):
    def test_argument_and_output_limits(self) -> None:
        self.assertEqual(COMPUTER_EXECUTE_MAX_ARGUMENT_COUNT, MAX_ARGUMENTS)
        self.assertEqual(COMPUTER_EXECUTE_MAX_ARGUMENT_UTF8_BYTES, MAX_ARGUMENT_BYTES)
        self.assertEqual(COMPUTER_EXECUTE_MAX_STREAM_BYTES, 786_432)
        self.assertEqual(COMPUTER_EXECUTION_MAX_DEADLINE_MILLISECONDS, 120_000)
        self.assertEqual(DEFAULT_COMPUTER_ALLOWANCE, 16)
        # curl stops below Branespace's limits, so its own exit codes report them first.
        max_filesize = int(PREFIX[PREFIX.index("--max-filesize") + 1])
        max_time = int(PREFIX[PREFIX.index("--max-time") + 1])
        self.assertLess(max_filesize, COMPUTER_EXECUTE_MAX_STREAM_BYTES)
        self.assertLess(int(READ_SIZE), max_filesize)
        self.assertEqual(int(READ_SIZE), MAX_READ_BYTES)
        self.assertLess(max_time * 1000, COMPUTER_EXECUTION_MAX_DEADLINE_MILLISECONDS)

    def test_documents_state_the_same_limits(self) -> None:
        commands = normalized(read_text(COMMANDS_MD))
        for phrase in ("at most 128 arguments and 8,192 bytes per argument", "786,432 bytes",
                       "120 seconds", "(often 16)", "below Branespace's 786,432-byte output limit",
                       "well before Branespace stops a command after 120 seconds"):
            self.assertIn(phrase, commands)
        self.assertIn("(often 16)", normalized(read_text(SKILL_MD)))
        readme = normalized(read_text(README_MD))
        for phrase in ("768 KiB and 120 seconds", "defaults to 16", "8,192-byte argument limit",
                       "a save takes two"):
            self.assertIn(phrase, readme)


class HistoryTests(unittest.TestCase):
    def test_history_is_compacted_to_the_model_budget(self) -> None:
        # SKILL.md item 4 says that earlier turns may reach a later turn only as a summary, and
        # Saving a text file step 10 that a turn that did not complete passes on no reply.
        contract = CONVERSATION_HISTORY_SELECTION_CONTRACT
        self.assertEqual(
            contract["selection_policy"], "complete_terminal_coverage_model_budget_compaction_v1"
        )
        self.assertEqual(contract["generated_text_states"], ["completed"])
        before = normalized(read_text(SKILL_MD))
        for phrase in ("older turns are summarized by the compactor that the Profile selects",
                       "Branespace keeps no reply of such a turn"):
            self.assertIn(phrase, before)
        self.assertIn("CONVERSATION_HISTORY_SELECTION_CONTRACT", read_text(AGENTS_MD))

    def test_a_compacted_run_keeps_its_command_output(self) -> None:
        # safety.md, Data leaving the computer: a long Run's completed command results can stay
        # in Branespace's database as private context.
        doc = normalized(tool_retention.__doc__ or "")
        self.assertIn("Retain only complete exchanges", doc)
        self.assertIn("Each source is immutable private structured content in the selected "
                      "database", doc)
        self.assertIn("it can keep that Run's completed command results, output included, as "
                      "private context in its database", normalized(read_text(SAFETY_MD)))
        self.assertIn("tool_retention.py", read_text(AGENTS_MD))


class WebShellTests(unittest.TestCase):
    def test_the_dialog_offers_the_documented_choices(self) -> None:
        text = _web_source(_VIEW_TS)
        if text is None:
            self.skipTest("this Core checkout has no Web Shell sources")
        for label in ("Allow this computer operation?", "Approve once", "Allow for this request",
                      "Deny"):
            self.assertIn(f'"{label}"', text)

    def test_the_dialog_shows_each_argument_in_json_quoting(self) -> None:
        # README.md and safety.md: JSON quoting escapes quotes, backslashes and characters below
        # the space, and shows look-alike letters as they are; "Allow for this request" lets the
        # exact command run again until the prompt finishes.
        text = _web_source(_APPROVAL_TS)
        if text is None:
            self.skipTest("this Core checkout has no Web Shell sources")
        self.assertIn(".map((value) => JSON.stringify(value))", text)
        self.assertIn('.join(" ")', text)
        self.assertIn("elements.operationApprovalCommand.textContent =", text)
        self.assertIn('"Allow this exact command here until the prompt finishes"', text)
        for path in (README_MD, SAFETY_MD, SKILL_MD):
            self.assertRegex(normalized(read_text(path)),
                             r"run again without asking until the (current )?prompt finishes",
                             path.name)

    def test_the_conversation_keeps_links_and_drops_images(self) -> None:
        # SKILL.md shows Dropbox values as code because the conversation renders Markdown: links
        # stay clickable and open in a new tab, and images are dropped (AGENTS.md cites the
        # lines).
        text = _web_source(_MARKDOWN_TS)
        if text is None:
            self.skipTest("this Core checkout has no Web Shell sources")
        lines = text.split("\n")
        self.assertEqual(lines[10], "const ALLOWED_MARKDOWN_TAGS = [")
        self.assertEqual(lines[54], "] as const;")
        tags = re.findall(r'"([a-z0-9]+)"', "\n".join(lines[11:54]))
        self.assertIn("a", tags)
        self.assertNotIn("img", tags)
        self.assertIn("a[href]", lines[167])
        self.assertEqual(lines[168].strip(), 'link.target = "_blank";')
        self.assertEqual(lines[169].strip(), 'link.rel = "noopener noreferrer";')
        self.assertIn("lines 11 to 55 and 168 to 170", normalized(read_text(AGENTS_MD)))
        self.assertIn("it drops images but keeps links clickable",
                      normalized(read_text(SAFETY_MD)))


if __name__ == "__main__":
    unittest.main()
