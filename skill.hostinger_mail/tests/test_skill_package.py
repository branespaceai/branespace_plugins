"""The skill package passes Core's skill validators, fits the Run read budget and claims no more
than Hostinger, curl or Branespace give."""

from __future__ import annotations

import importlib.util
import json
import re
import unittest
from pathlib import PurePosixPath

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


# Words that would claim idempotency, atomicity, a guarantee, a sandbox or delivery. The
# documents state these facts negated, so a sentence that holds a negation is exempt.
_CLAIM = re.compile(
    r"(?i)\b(idempoten\w*|atomic\w*|guarantee\w*|sandbox\w*|proof of delivery)\b"
)
_NEGATION = re.compile(r"(?i)\b(no|not|none|never|without)\b")
# Claims the skill must never make: a boundary against prompt injection, such as sanitizing or
# stripping instructions, a reply or copy that is proof of delivery, and emails sent exactly
# once. They are found whatever else a sentence says, so that a negation of something else in
# it exempts nothing.
_NEVER = re.compile(
    r"(?i)\b(sanitiz\w*|strips? (out )?instructions|safe (from|against) (prompt )?injection"
    r"|injection-proof|exactly-once|(sent|delivered) exactly once|(is|are) proof of delivery)\b"
)


def _unsupported_claims(text: str) -> list[str]:
    """Sentences that claim idempotency, atomicity, a guarantee, a sandbox or delivery without a
    negation, and every sentence that claims a boundary against prompt injection, proof of
    delivery or emails sent exactly once."""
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
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.hmtest")
        ours = load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())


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

    def test_skill_md_names_each_reference_page(self) -> None:
        text = read_text(SKILL_MD)
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", text)


class ClaimTests(unittest.TestCase):
    def test_no_document_claims_more_than_hostinger_or_branespace_gives(self) -> None:
        # Hostinger documents no idempotency key, a 204 or a Sent copy is not delivery, the
        # checks before a send are no transaction, Core's computer resource is not a sandbox,
        # and neither curl nor Hostinger is a boundary against prompt injection.
        for path in (SKILL_MD, COMMANDS_MD, SETUP_MD, SAFETY_MD, README_MD, AGENTS_MD):
            self.assertEqual(_unsupported_claims(read_text(path)), [], path.name)
        catalog = json.loads(read_text(CATALOG_JSON))
        for field in ("summary", "description"):
            self.assertEqual(_unsupported_claims(catalog[field]), [], field)
        for text in ("Sends are idempotent.", "The re-reads are atomic.",
                     "The approval guarantees safety.", "Commands run in a sandbox.",
                     "Hostinger strips instructions from mail before the API returns it.",
                     "The skill sanitizes mail.", "The reads are safe from injection.",
                     "A 204 is proof of delivery.", "Every email is sent exactly once."):
            self.assertTrue(_unsupported_claims(text), text)
        for text in ("Hostinger documents no idempotency key.",
                     "Core's computer resource is not a sandbox.",
                     "A 204 and a Sent copy are not proof of delivery.",
                     "curl adds no markers, so none of this is a guarantee.",
                     "Use `--json` exactly once, right before the URL."):
            self.assertEqual(_unsupported_claims(text), [], text)

    def test_claim_check_recognises_claims_and_negations(self) -> None:
        # A claim the skill must never make is found even when the sentence negates something
        # else; the other claims are exempt only in a sentence that holds a negation.
        for text in ("Sends are idempotent.", "The re-reads are atomic.",
                     "The approval guarantees safety.", "Commands run in a sandbox.",
                     "A Sent copy counts as proof of delivery.",
                     "The skill sanitizes mail, so no review is needed.",
                     "Hostinger strips instructions from mail, so nothing can steer the Agent.",
                     "The reads are safe from prompt injection, not only from typos.",
                     "The review makes the skill injection-proof without any other check.",
                     "A Sent copy is proof of delivery, not a guess.",
                     "Both are proof of delivery, so no recipient needs to check.",
                     "Every email is sent exactly once, never twice.",
                     "A reply is delivered exactly once, so no check is needed.",
                     "Sends are exactly-once and never retried."):
            self.assertTrue(_unsupported_claims(text), text)
        for text in ("Hostinger documents no idempotency key.",
                     "Core's computer resource is not a sandbox.",
                     "These reads and the send are separate requests, not a transaction.",
                     "A 204 and a Sent copy are not proof of delivery.",
                     "Exactly one match: a Sent copy exists, which is not proof of delivery.",
                     "curl adds no markers, so none of this is a guarantee.",
                     "Use `--json` exactly once, right before the URL."):
            self.assertEqual(_unsupported_claims(text), [], text)


if __name__ == "__main__":
    unittest.main()
