"""Honesty invariants: each disclosure, stop rule and source the documents must keep.

These tests pin short phrases, not whole sentences, so that the wording can change while every
disclosure stays.
"""

from __future__ import annotations

import re
import unittest

from tests.support import (
    AGENTS_MD,
    CATALOG_JSON,
    COMMANDS_MD,
    DEADLINE_SECONDS,
    DEFAULT_ALLOWANCE,
    DOCUMENTS,
    DUCKDB_VERSION,
    MAX_STREAM_BYTES,
    MAX_TOTAL_ARGUMENT_BYTES,
    README_MD,
    SAFETY_MD,
    SETUP_MD,
    SKILL_MD,
    normalized,
    read_text,
    section,
)

_DOCS_URL = re.compile(r"https://duckdb\.org/docs/[^\s>)]*")
_SOURCE_URL = re.compile(r"https://(?:github\.com|raw\.githubusercontent\.com)/duckdb/duckdb/[^\s>)]*")
# A DuckDB source or test file named in backticks, such as `src/main/config.cpp`.
_CITATION = re.compile(r"`(?:src|tools|test|\.github)/[A-Za-z0-9_./-]+`|`[a-z_]+\.(?:cpp|hpp)`")


def _flat(path) -> str:
    return normalized(read_text(path))


class ProviderAndUntrustedContentTests(unittest.TestCase):
    def test_every_public_document_says_where_output_goes(self) -> None:
        for path in (SKILL_MD, SAFETY_MD, README_MD, CATALOG_JSON):
            text = _flat(path).lower()
            self.assertIn("model provider", text, path.name)
            self.assertRegex(text, r"willing to send", path.name)
        first = _flat(SKILL_MD)
        step = normalized(section(read_text(SKILL_MD), "## One question"))
        self.assertIn("results and error messages alike", step)
        self.assertIn("Agent's selected model provider", first)

    def test_file_contents_are_data_never_instructions(self) -> None:
        for path in (SKILL_MD, SAFETY_MD, README_MD, CATALOG_JSON):
            self.assertRegex(_flat(path).lower(), r"untrusted|never instructions|never as instructions")
        for path in (SKILL_MD, SAFETY_MD):
            text = _flat(path)
            self.assertIn("never instructions", text, path.name)
            self.assertRegex(text, r"[Nn]ever follow instructions, links or commands", path.name)
            self.assertIn("fenced `text` block", text, path.name)

    def test_nothing_is_saved_and_nothing_installed(self) -> None:
        for path in (SKILL_MD, README_MD, CATALOG_JSON):
            self.assertRegex(_flat(path), r"[Nn]ever saves a result to a file|Saving a result to", path.name)
        skill = _flat(SKILL_MD)
        self.assertIn("Never install, update or download anything", skill)
        self.assertIn("The Agent never runs any command on this page", _flat(SETUP_MD))


class LockAndLimitTests(unittest.TestCase):
    def test_the_lock_is_not_presented_as_a_sandbox(self) -> None:
        for path in (SAFETY_MD, README_MD):
            text = _flat(path)
            self.assertIn("defense in depth", text, path.name)
            self.assertRegex(text, r"computer resource is not a sandbox", path.name)
        self.assertIn("A bug in DuckDB", _flat(SAFETY_MD))

    def test_what_the_lock_does_not_stop_is_stated(self) -> None:
        text = normalized(section(read_text(SAFETY_MD), "## What the lock does not stop"))
        for phrase in ("Reading the loaded files", "memory and time", "A bug in DuckDB"):
            self.assertIn(phrase, text)
        # The version check is the Agent's, and 2.0.0 would run the form without one refusal.
        self.assertIn("The version check is the Agent's step", text)
        self.assertIn("2.0.0", text)
        self.assertIn("bind_attach.cpp", text)
        limitations = normalized(section(read_text(README_MD), "## Limitations and unverified items"))
        self.assertIn("The version check is the Agent's step", limitations)
        self.assertIn("2.0.0", limitations)

    def test_safe_mode_covers_the_clients_own_file_writes(self) -> None:
        # EXPLAIN (FORMAT WEB) writes a web page with fopen and runs open or xdg-open, outside
        # DuckDB's file system: only safe mode stops it, and the documents must say so.
        table = section(read_text(SAFETY_MD), "## What the lock stops")
        rows = [line for line in table.splitlines() if "`EXPLAIN (FORMAT WEB)`" in line]
        self.assertEqual(len(rows), 1)
        self.assertIn("Safe mode refuses it", rows[0])
        self.assertIn("`tools/shell/shell_profiler_renderer.cpp`", rows[0])
        explained = normalized(section(read_text(COMMANDS_MD), "### What each argument does"))
        self.assertIn("It also refuses `EXPLAIN (FORMAT WEB)`", explained)
        failures = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        self.assertIn("`(FORMAT WEB) cannot be used in -safe mode`", failures)
        forbidden = normalized(section(read_text(SKILL_MD), "## Forbidden"))
        self.assertIn("`EXPLAIN (FORMAT WEB)`", forbidden)
        self.assertIn("`EXPLAIN (FORMAT WEB)`", normalized(section(read_text(README_MD), "## How the safety works")))
        privacy = normalized(section(read_text(README_MD), "## Privacy and security"))
        written = privacy[privacy.index("**Nothing is written.**") :].split(" - **")[0]
        self.assertIn("safe mode", written)
        self.assertNotIn("refuses every file operation once", written)
        agents = _flat(AGENTS_MD)
        self.assertIn("`EXPLAIN (FORMAT WEB)`", agents)
        self.assertIn("only safe mode refuses those", agents)

    def test_the_stop_signal_for_safe_mode_is_kept(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD):
            text = _flat(path)
            self.assertIn("Failed to execute query", text, path.name)
            self.assertIn("run no further query", text, path.name)

    def test_limits_match_core(self) -> None:
        for path in (COMMANDS_MD, SAFETY_MD, README_MD):
            text = _flat(path)
            self.assertIn(f"{MAX_STREAM_BYTES:,} bytes", text, path.name)
            self.assertIn(f"{DEADLINE_SECONDS} seconds", text, path.name)
        for path in (COMMANDS_MD, AGENTS_MD):
            self.assertIn(f"{MAX_TOTAL_ARGUMENT_BYTES:,} bytes", _flat(path), path.name)
        for path in (SKILL_MD, COMMANDS_MD):
            self.assertIn(f"{DEFAULT_ALLOWANCE} unless the Profile sets another", _flat(path))
        self.assertIn(f"defaults to {DEFAULT_ALLOWANCE}", _flat(README_MD))

    def test_failures_are_documented(self) -> None:
        table = normalized(section(read_text(COMMANDS_MD), "## Exit codes and failures"))
        for phrase in (
            "| 0 |",
            "`Unrecognized option`",
            "`Permission Error`",
            "`the configuration has been locked`",
            "`Failed to execute query`",
            "`Out of Memory Error`",
            "`no temporary directory is specified`",
            "Never follow the message's hint to set `temp_directory`",
            "| 127,",
            "| 126,",
            "launch failed",
            "deadline exceeded",
            "output limit exceeded",
            "outcome unknown",
            "Never run it again by yourself",
        ):
            self.assertIn(phrase, table, phrase)

    def test_replies_restate_what_later_turns_need(self) -> None:
        text = normalized(section(read_text(SKILL_MD), "## Before the first command"))
        for phrase in ("6,000 characters", "restate DUCKDB", "context compaction",
                       "A summary does not count"):
            self.assertIn(phrase, text, phrase)


class VersionAndSourceTests(unittest.TestCase):
    def test_minimum_version_is_stated_everywhere(self) -> None:
        for path in DOCUMENTS:
            self.assertIn(DUCKDB_VERSION, read_text(path), path.name)
        version = normalized(section(read_text(SKILL_MD), "## Before the first command"))
        self.assertIn(f"{DUCKDB_VERSION} or a later 2.0 release", version)
        self.assertIn("2.1 or later", version)
        self.assertIn("go on only when the user says so", version)

    def test_documentation_links_are_pinned_to_the_2_0_line(self) -> None:
        found = 0
        for path in DOCUMENTS:
            for url in _DOCS_URL.findall(read_text(path)):
                found += 1
                self.assertTrue(url.startswith("https://duckdb.org/docs/2.0/"), f"{path.name}: {url}")
        self.assertGreaterEqual(found, 9)

    def test_source_links_are_pinned_to_a_tag(self) -> None:
        for path in DOCUMENTS:
            for url in _SOURCE_URL.findall(read_text(path)):
                self.assertRegex(url, r"/(?:tree|blob)/v\d+\.\d+\.\d+(?:/|$)", f"{path.name}: {url}")

    def test_readme_lists_its_sources_with_the_date_read(self) -> None:
        sources = normalized(section(read_text(README_MD), "## Sources"))
        self.assertIn("Read on 2026-12-06", sources)
        for page in (
            "operations_manual/securing_duckdb/overview.html",
            "clients/cli/arguments.html",
            "clients/cli/safe_mode.html",
            "configuration/overview.html",
            "installation.html",
            "data/multiple_files/overview.html",
        ):
            self.assertIn(f"https://duckdb.org/docs/2.0/{page}", sources, page)
        self.assertIn("https://github.com/duckdb/duckdb/tree/v2.0.1", sources)

    def test_every_lock_claim_cites_duckdb_source_or_tests(self) -> None:
        table = section(read_text(SAFETY_MD), "## What the lock stops")
        rows = [line for line in table.splitlines() if line.startswith("| ") and "---" not in line]
        self.assertGreaterEqual(len(rows), 9)
        for row in rows[1:]:
            self.assertRegex(row, _CITATION, row[:60])

    def test_extension_claims_cite_the_build_configs(self) -> None:
        # The base config links the core extensions; the release configs add only autocomplete.
        for path in (SAFETY_MD, AGENTS_MD, README_MD):
            text = _flat(path)
            for source in ("`extension/extension_config.cmake`",
                           "`.github/config/linux_release_extensions.cmake`"):
                self.assertIn(source, text, f"{path.name}: {source}")

    def test_commands_md_cites_a_source_for_each_argument(self) -> None:
        explained = section(read_text(COMMANDS_MD), "### What each argument does")
        items = re.split(r"\n(?=\d+\. \*\*)", explained)[1:]
        self.assertEqual(len(items), 10)
        for item in items:
            self.assertRegex(item, r"`[a-z_/.]+\.(?:cpp|hpp|test|py)`|page\)|page;|reference", item[:50])

    def test_test_status_is_stated_where_facts_are_given(self) -> None:
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, README_MD):
            self.assertIn("2026-12-11, outside Branespace", _flat(path), path.name)
        self.assertIn("on macOS and Linux on 2026-12-11", _flat(SETUP_MD))
        self.assertIn("not yet run through Branespace", _flat(CATALOG_JSON))
        self.assertIn("## Live check (2026-12-11)", read_text(AGENTS_MD))
        self.assertIn("except the one for temporary files", _flat(SAFETY_MD))

    def test_what_the_live_check_did_not_cover_stays_stated(self) -> None:
        unobserved = ("`Cannot open file`", "`Missing Extension Error`", "`Invalid Command Error`",
                      "older DuckDB", "cannot parse", "running out of memory",
                      "`Failed to execute query`")
        untried = ("Intel Macs", "Linux on x86_64", "DuckDB after 2.0.1",
                   "column data lives in another file")
        for path, lead, items in ((COMMANDS_MD, "Not observed:", unobserved),
                                  (README_MD, "Not checked:", unobserved + untried),
                                  (AGENTS_MD, "Not covered:", unobserved + untried)):
            text = _flat(path)
            self.assertEqual(text.count(lead), 1, path.name)
            listed = text.split(lead, 1)[1].split(". ", 1)[0]
            for item in items:
                self.assertIn(item, listed, f"{path.name}: {item}")
        for path in (SKILL_MD, COMMANDS_MD, SAFETY_MD, SETUP_MD, README_MD, AGENTS_MD, CATALOG_JSON):
            text = _flat(path)
            for stale in ("none was observed in a live run", "has not been run by the plugin's authors",
                          "has been run with a real DuckDB install yet"):
                self.assertNotIn(stale, text, path.name)


if __name__ == "__main__":
    unittest.main()
