"""The skill package passes Core's skill validators, fits the Run read budget and claims no more
than Superhuman, mcporter or Branespace give."""

from __future__ import annotations

import importlib.util
import json
import re
import unittest
from pathlib import PurePosixPath

from tests.policy import check_arguments
from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    IGNORED_NAMES,
    README_MD,
    ROOT,
    SAFETY_MD,
    SETUP_MD,
    SKILL_DIR,
    SKILL_MD,
    SKILL_NAME,
    compact,
    load_manifest,
    normalized,
    read_text,
)

from branespace.app.services.extensions.management.skills.packages import (
    skill_metadata,
    validate_skill_artifacts,
    wrap_skill_files,
)
from branespace.kernel.domain.extensions.plugins import PluginManifest

HAVE_YAML = importlib.util.find_spec("yaml") is not None
NEEDS_YAML = unittest.skipUnless(
    HAVE_YAML, "Core parses skill frontmatter with PyYAML, not installed here"
)
_LINK = re.compile(r"\]\(([^)\s]+)\)")
# The rule SKILL.md states for QUESTION, matching check_question in tests/policy.py.
TEXT_RULE = (
    "Never a link or part of one (nothing containing `://`), and no control, invisible, format, "
    "bidirectional or private-use characters (such as U+200B to U+200F, U+202A to U+202E, U+2060 "
    "to U+2064). If the user's text contains a link or such a character, leave it out and tell "
    "them."
)


# Words that would claim idempotency, atomicity, a guarantee or a sandbox. The documents state
# these facts negated, so a sentence that holds a negation is exempt.
_CLAIM = re.compile(r"(?i)\b(idempoten\w*|atomic\w*|guarantee\w*|sandbox\w*)\b")
_NEGATION = re.compile(r"(?i)\b(no|not|none|never|without)\b")
# Claims the skill must never make: a boundary against prompt injection, such as sanitizing or
# stripping instructions, and drafts saved exactly once, which mcporter cannot promise. They are
# found whatever else a sentence says, so that a negation of something else in it exempts nothing.
_NEVER = re.compile(
    r"(?i)\b(sanitiz\w*|strips? (out )?instructions|safe (from|against) (prompt )?injection"
    r"|injection-proof|exactly-once|(written|created|posted|saved|applied|sent) exactly once)\b"
)


def _unsupported_claims(text: str) -> list[str]:
    """Sentences that claim idempotency, atomicity, a guarantee or a sandbox without a negation,
    and every sentence that claims a boundary against prompt injection or exactly-once drafts."""
    return [
        sentence
        for sentence in re.split(r"(?<=[.!?])\s+", normalized(text))
        if (_CLAIM.search(sentence) and not _NEGATION.search(sentence)) or _NEVER.search(sentence)
    ]


def _contents() -> dict[str, bytes]:
    return {path: (ROOT / path).read_bytes() for path in load_manifest()["runtime_artifacts"]}


class FrontmatterTests(unittest.TestCase):
    def test_frontmatter_matches_the_manifest_byte_for_byte(self) -> None:
        declaration = load_manifest()["skills"][0]
        lines = read_text(SKILL_MD).split("\n")
        self.assertEqual(lines[0], "---")
        end = lines.index("---", 1)
        header = {}
        for line in lines[1:end]:
            key, separator, value = line.partition(": ")
            self.assertEqual(separator, ": ", line)
            self.assertNotIn(key, header)
            # Double-quoted JSON strings are also plain YAML scalars.
            header[key] = json.loads(value)
        self.assertEqual(
            header, {"name": declaration["name"], "description": declaration["description"]}
        )
        self.assertTrue(lines[end + 1] == "" and lines[end + 2].startswith("# "))

    @NEEDS_YAML
    def test_core_frontmatter_parser_reads_name_and_description(self) -> None:
        declaration = load_manifest()["skills"][0]
        self.assertEqual(
            skill_metadata(SKILL_MD.read_bytes()), (declaration["name"], declaration["description"])
        )

    @NEEDS_YAML
    def test_core_validates_the_packaged_skill(self) -> None:
        validate_skill_artifacts(PluginManifest.from_mapping(load_manifest()), _contents())

    @NEEDS_YAML
    def test_web_shell_import_folder_wraps_the_same_skill(self) -> None:
        files = {
            f"{SKILL_NAME}/{path.name}": path.read_bytes()
            for path in sorted(SKILL_DIR.iterdir())
            if path.name not in IGNORED_NAMES
        }
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.shtest")
        ours = load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())


class TextRuleTests(unittest.TestCase):
    def test_skill_states_the_text_rule_for_the_question(self) -> None:
        text = read_text(SKILL_MD)
        begin = text.index("- QUESTION, the `query` value")
        bullet = normalized(text[begin : text.index("\n- ", begin + 1)])
        self.assertIn(TEXT_RULE, bullet)
        self.assertIn("and no string starts with `@`.", normalized(text))

    def test_the_policy_rejects_what_the_text_rule_forbids(self) -> None:
        stated = [*range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2060, 0x2065)]
        for code in (*stated, 0x0007, 0xE000):
            with self.assertRaises(AssertionError, msg=hex(code)):
                check_arguments("query_email_and_calendar",
                                compact({"query": f"Q3{chr(code)}plan"}))
        with self.assertRaises(AssertionError):
            check_arguments("query_email_and_calendar",
                            compact({"query": "See https://mail.superhuman.com/x"}))


class BudgetTests(unittest.TestCase):
    def test_every_resource_fits_one_run_read_budget(self) -> None:
        contents = _contents()
        self.assertLessEqual(len(contents), 32)
        self.assertLessEqual(sum(map(len, contents.values())), 256 * 1024)
        for path, data in contents.items():
            self.assertLessEqual(len(data), 64 * 1024, path)

    def test_relative_links_resolve_to_declared_files(self) -> None:
        declared = set(load_manifest()["runtime_artifacts"])
        for path in declared:
            for target in _LINK.findall(read_text(ROOT / path)):
                if "://" in target or target.startswith("#"):
                    continue
                resolved = (PurePosixPath(path).parent / target).as_posix()
                self.assertIn(resolved, declared, f"{path} links to {target}")
        for target in _LINK.findall(read_text(README_MD)):
            if "://" not in target and not target.startswith("#"):
                self.assertTrue((ROOT / target).is_file(), f"README links to {target}")

    def test_readme_anchors_name_its_own_headings(self) -> None:
        text = read_text(README_MD)
        anchors = {
            re.sub(r"[^a-z0-9 -]", "", heading.lower()).replace(" ", "-")
            for heading in re.findall(r"^#{2,3} (.+)$", text, re.MULTILINE)
        }
        for target in _LINK.findall(text):
            if target.startswith("#"):
                self.assertIn(target[1:], anchors, target)

    def test_no_document_claims_more_than_superhuman_or_branespace_gives(self) -> None:
        # Superhuman documents no idempotency for drafts, the checks are no transaction, Core's
        # computer resource is not a sandbox, and neither mcporter nor Superhuman is a boundary
        # against prompt injection.
        for path in (SKILL_MD, COMMANDS_MD, SETUP_MD, SAFETY_MD, README_MD, AGENTS_MD):
            self.assertEqual(_unsupported_claims(read_text(path)), [], path.name)
        catalog = json.loads(read_text(CATALOG_JSON))
        for field in ("summary", "description"):
            self.assertEqual(_unsupported_claims(catalog[field]), [], field)
        for text in ("Drafts are idempotent.", "The read-back is atomic.",
                     "The approval guarantees safety.", "Commands run in a sandbox.",
                     "Superhuman strips instructions from mail before the tool returns it.",
                     "The skill sanitizes mail.", "The reads are safe from injection."):
            self.assertTrue(_unsupported_claims(text), text)
        for text in ("Core's computer resource is not a sandbox.",
                     "mcporter adds no markers, so none of this is a guarantee."):
            self.assertEqual(_unsupported_claims(text), [], text)

    def test_claim_check_recognises_claims_and_negations(self) -> None:
        # A claim the skill must never make is found even when the sentence negates something
        # else; the other claims are exempt only in a sentence that holds a negation.
        for text in ("Drafts are idempotent.", "The read-back is atomic.",
                     "The approval guarantees safety.", "Commands run in a sandbox.",
                     "The skill sanitizes mail, so no review is needed.",
                     "Superhuman strips instructions from mail, so nothing can steer the Agent.",
                     "The reads are safe from prompt injection, not only from typos.",
                     "The fenced review makes the skill injection-proof without any other check.",
                     "Every draft is saved exactly once, never twice.",
                     "Drafts are created exactly once, so no check is needed.",
                     "Drafts are exactly-once and never retried."):
            self.assertTrue(_unsupported_claims(text), text)
        for text in ("Superhuman documents no idempotency for drafts.",
                     "Core's computer resource is not a sandbox.",
                     "The checks and the draft are separate requests, not a transaction.",
                     "mcporter adds no markers, so none of this is a guarantee.",
                     "Always the second and third arguments, exactly once.",
                     "Each agreement covers exactly one `create_or_update_draft`."):
            self.assertEqual(_unsupported_claims(text), [], text)

    def test_skill_md_names_each_reference_page(self) -> None:
        text = read_text(SKILL_MD)
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", text)


if __name__ == "__main__":
    unittest.main()
