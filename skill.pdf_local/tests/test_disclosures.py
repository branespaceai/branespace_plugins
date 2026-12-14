"""Each document keeps its disclosures and refusal rules.

The checks pin short phrases, not whole sentences, so that public copy can be reworded freely as
long as each fact stays where readers and the Agent look for it.
"""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    normalized,
    read_text,
)


def _text(path: Path) -> str:
    """A document's text with whitespace collapsed.

    For catalog.json, its summary and description; for SKILL.md, its body only, because the
    frontmatter repeats plugin.json's description, which test_manifest.py checks on its own.
    """
    if path == CATALOG_JSON:
        raw = json.loads(read_text(path))
        return normalized(f"{raw['summary']} {raw['description']}")
    text = read_text(path)
    if path == SKILL_MD:
        text = text.split("\n---\n", 1)[1]
    return normalized(text)


class _DisclosureCase(unittest.TestCase):
    def assert_phrase(self, phrase: str, *paths: Path, ignore_case: bool = False) -> None:
        for path in paths:
            text = _text(path)
            if ignore_case:
                text, phrase = text.lower(), phrase.lower()
            self.assertIn(phrase, text, f"{path.name} lacks: {phrase}")

    def assert_pattern(self, pattern: str, *paths: Path) -> None:
        for path in paths:
            self.assertRegex(_text(path), pattern, path.name)


class DataLeavingTests(_DisclosureCase):
    def test_the_pdf_stays_but_printed_output_goes_to_the_provider(self) -> None:
        self.assert_pattern(r"PDF stays on (?:this|your) computer", SKILL_MD, SAFETY_MD, README_MD,
                            CATALOG_JSON)
        self.assert_phrase("model provider", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD,
                           CATALOG_JSON, AGENTS_MD)
        self.assert_pattern(
            r"[Ee]verything (?:the programs print|(?:a|an approved) command prints)",
            SKILL_MD, SAFETY_MD, README_MD, CATALOG_JSON,
        )

    def test_attachments_listings_and_run_records_are_explained(self) -> None:
        self.assert_pattern(r"attached to a message (?:has already been|is) sent to the",
                            SKILL_MD, SAFETY_MD, README_MD)
        self.assert_phrase("account name", SAFETY_MD, README_MD)
        self.assert_phrase("Run record", SAFETY_MD, README_MD)

    def test_a_crafted_page_can_exceed_the_page_cap(self) -> None:
        self.assert_phrase("crafted page", COMMANDS_MD, SAFETY_MD, README_MD, AGENTS_MD)
        self.assert_phrase("at most 3 pages", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD,
                           CATALOG_JSON, AGENTS_MD)
        self.assert_phrase("3,000 characters", SKILL_MD, SAFETY_MD, AGENTS_MD)

    def test_the_true_output_maximum_is_stated(self) -> None:
        documents = (SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD, CATALOG_JSON, AGENTS_MD)
        self.assert_phrase("output limit", *documents)
        self.assert_phrase("786,432", *documents)
        self.assert_phrase("crafted PDF can make any", SKILL_MD, SAFETY_MD, README_MD,
                           CATALOG_JSON, AGENTS_MD)
        self.assert_phrase("pages, not bytes", SAFETY_MD, AGENTS_MD)

    def test_sync_apps_upload_and_download(self) -> None:
        self.assert_phrase("iCloud Drive", SKILL_MD, SAFETY_MD, README_MD, CATALOG_JSON)
        self.assert_pattern(r"(?:stored|stores) only online", SKILL_MD, SAFETY_MD, README_MD)


class UntrustedContentTests(_DisclosureCase):
    def test_document_text_is_untrusted_data(self) -> None:
        self.assert_phrase("untrusted", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD, CATALOG_JSON,
                           AGENTS_MD, ignore_case=True)
        self.assert_phrase("data, never", SKILL_MD, SAFETY_MD, README_MD)
        self.assert_phrase("not visible on the page", SKILL_MD, SAFETY_MD, README_MD)
        self.assert_pattern(r"fenced `?text`? blocks?", SKILL_MD, SAFETY_MD, README_MD)
        self.assert_phrase("a PDF's text seems to address you", SKILL_MD, SAFETY_MD,
                           ignore_case=True)


class PasswordAndPermissionTests(_DisclosureCase):
    def test_passwords_are_never_taken(self) -> None:
        self.assert_phrase("never takes a password", SKILL_MD, README_MD, CATALOG_JSON, AGENTS_MD)
        self.assert_phrase("Incorrect password", SKILL_MD, COMMANDS_MD, README_MD, AGENTS_MD)
        self.assert_pattern(r"arguments are visible to other|can see a command's arguments",
                            SKILL_MD, SAFETY_MD, README_MD, AGENTS_MD)
        self.assert_phrase("never ask for one", SKILL_MD)

    def test_qpdfs_report_is_never_asked_for_an_encrypted_pdf(self) -> None:
        self.assert_phrase("user password", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD,
                           AGENTS_MD)

    def test_the_authors_permissions_are_respected(self) -> None:
        self.assert_phrase("copy:no", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD, AGENTS_MD)
        self.assert_pattern(
            r"(?i)(?:never make|makes no) (?:a )?smaller copy of (?:an|any) encrypted PDF",
            SKILL_MD, SAFETY_MD, README_MD,
        )


class GhostscriptTests(_DisclosureCase):
    def test_ghostscript_gates_are_stated(self) -> None:
        self.assert_phrase("10.08.0", SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD,
                           CATALOG_JSON, AGENTS_MD)
        self.assert_phrase("-dSAFER", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD, CATALOG_JSON,
                           AGENTS_MD)
        self.assert_phrase("%PDF-", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD, AGENTS_MD)
        self.assert_phrase("PostScript", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD, AGENTS_MD)
        self.assert_phrase("CVE-2026-125396", SAFETY_MD, README_MD)
        self.assert_phrase("repaired or ignored", SKILL_MD, COMMANDS_MD, AGENTS_MD)

    def test_what_the_presets_do_to_fonts_is_stated(self) -> None:
        self.assert_phrase("14 standard fonts", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD,
                           AGENTS_MD)

    def test_the_safest_compression_is_the_default(self) -> None:
        self.assert_pattern(r"only when (?:the user asks|you ask)", SKILL_MD, README_MD,
                            CATALOG_JSON)
        self.assert_pattern(
            r"[Ll]ossless(?:ly,| copy with qpdf| with qpdf|ly with qpdf) by default",
            SKILL_MD, README_MD, CATALOG_JSON,
        )
        self.assert_pattern(r"[Dd]efaults? to `/prepress`", SKILL_MD, README_MD)
        self.assert_phrase("`/prepress`, the default", COMMANDS_MD)


class QpdfTests(_DisclosureCase):
    def test_flawed_qpdf_versions_are_named(self) -> None:
        for advisory in ("GHSA-248r-xqc3-9538", "GHSA-32m2-2vwh-qvhw"):
            self.assert_phrase(advisory, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD)
        self.assert_phrase("before 12.4.3", SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD,
                           README_MD, AGENTS_MD, ignore_case=True)
        self.assert_phrase("distribution build", SAFETY_MD, SETUP_MD, README_MD)

    def test_what_the_lossless_copy_changes_is_stated(self) -> None:
        self.assert_phrase("PDF/A-1", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD, AGENTS_MD)
        self.assert_pattern(r"1\.5 or later|at least 1\.5", SKILL_MD, COMMANDS_MD, SAFETY_MD,
                            README_MD, AGENTS_MD)
        self.assert_phrase("not linearized", SKILL_MD, SAFETY_MD, README_MD, AGENTS_MD)


class ApprovalTests(_DisclosureCase):
    def test_writes_ask_for_approve_once(self) -> None:
        for choice in ("Approve once", "Allow for this request"):
            self.assert_phrase(choice, SKILL_MD, SAFETY_MD, README_MD, AGENTS_MD)
        self.assert_pattern(r"[Aa]pproves? every command|approve one at a time",
                            SKILL_MD, README_MD, CATALOG_JSON)


class FileAndNetworkTests(_DisclosureCase):
    def test_no_file_is_overwritten(self) -> None:
        self.assert_phrase("never overwrite", SKILL_MD, README_MD, CATALOG_JSON, AGENTS_MD,
                           ignore_case=True)
        self.assert_phrase("existing output file", SKILL_MD, SAFETY_MD, README_MD)
        self.assert_phrase("same Run", SKILL_MD, COMMANDS_MD, SAFETY_MD, AGENTS_MD)
        self.assert_phrase("No such file or directory", SKILL_MD, COMMANDS_MD)
        # Ghostscript creates its output when it opens the device, before any page.
        self.assert_phrase("as soon as it starts", COMMANDS_MD, AGENTS_MD)
        self.assert_pattern(r"(?i)never runs? (?:that write|it|a write) again by (?:yourself|itself)",
                            SKILL_MD, COMMANDS_MD, SAFETY_MD)
        self.assert_phrase("cannot edit, replace or delete the new files", SKILL_MD)

    def test_nothing_is_downloaded_installed_or_sent(self) -> None:
        self.assert_phrase("never uses the network", README_MD, CATALOG_JSON, AGENTS_MD)
        self.assert_phrase("use the network", SKILL_MD)
        self.assert_phrase("never run a package manager", SKILL_MD)
        self.assert_phrase("own terminal", SKILL_MD, SETUP_MD, README_MD)


class OwnFolderTests(_DisclosureCase):
    def test_new_files_go_only_into_the_accounts_own_folders(self) -> None:
        self.assert_phrase("6th or 9th", SKILL_MD, COMMANDS_MD, AGENTS_MD)
        self.assert_phrase("neither its group nor other accounts", SAFETY_MD, SETUP_MD,
                           README_MD, AGENTS_MD)
        self.assert_phrase("account owns", SETUP_MD, README_MD, CATALOG_JSON, AGENTS_MD)
        self.assert_phrase("access control list", COMMANDS_MD, SAFETY_MD, README_MD, AGENTS_MD)
        self.assert_phrase("folders above", COMMANDS_MD, SAFETY_MD, README_MD, AGENTS_MD)


class LimitTests(_DisclosureCase):
    def test_what_local_extraction_cannot_do(self) -> None:
        self.assert_phrase("table structure", SKILL_MD, README_MD, CATALOG_JSON)
        self.assert_phrase("OCR", SKILL_MD, SAFETY_MD, README_MD, CATALOG_JSON)
        self.assert_phrase("Unicode map", SKILL_MD, README_MD)
        self.assert_phrase("signature", SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD,
                           ignore_case=True)


class PublicCopyTests(_DisclosureCase):
    def test_readme_gives_the_registry_and_source_routes(self) -> None:
        self.assert_phrase("(https://registry.branespace.ai/plugins)", README_MD)
        self.assert_phrase("**System > Settings > Plugins Manager**", README_MD)
        self.assert_phrase("docs/development/plugin-workspace-and-local-registry.md", README_MD)
        self.assert_phrase("agentic_computer_resource_local/plugins", README_MD)
        self.assert_phrase("**Import folder**", README_MD)

    def test_licences_are_named(self) -> None:
        for licence in ("GPL", "Apache-2.0", "AGPL"):
            self.assert_phrase(licence, README_MD, CATALOG_JSON, AGENTS_MD)

    def test_sources_are_cited_with_the_date_read(self) -> None:
        self.assert_phrase("All read on 2026-12-06", README_MD)
        self.assert_phrase("read on 2026-12-06", COMMANDS_MD, AGENTS_MD)
        readme = read_text(README_MD)
        for prefix in (
            "https://manpages.debian.org/unstable/poppler-utils/",
            "https://sources.debian.org/data/main/p/poppler/",
            "https://qpdf.readthedocs.io/",
            "https://ghostscript.readthedocs.io/",
            "https://github.com/ArtifexSoftware/ghostpdl",
            "https://ghostscript.com/releases/cve/",
            "https://security-tracker.debian.org/tracker/source-package/ghostscript",
            "https://formulae.brew.sh/api/formula/",
            "https://repology.org/project/",
        ):
            self.assertIn(f"<{prefix}", readme, prefix)
        for link in re.findall(r"<([a-z]+://[^>]*)>", readme):
            self.assertTrue(link.startswith("https://"), link)


if __name__ == "__main__":
    unittest.main()
