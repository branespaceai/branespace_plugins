"""The skill package passes Core's skill validators and fits the Run read budget."""

from __future__ import annotations

import importlib.util
import json
import re
import unittest
from pathlib import PurePosixPath

from tests.support import (
    IGNORED_NAMES,
    README_MD,
    ROOT,
    SKILL_DIR,
    SKILL_MD,
    SKILL_NAME,
    check_arguments,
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
# The rule SKILL.md states for INTENT and QUERY, matching _check_text in tests/support.py.
TEXT_RULE = (
    "Never a link or part of one (nothing containing `://`), and no control, invisible, format, "
    "bidirectional or private-use characters (such as U+200B to U+200F, U+202A to U+202E, U+2060 "
    "to U+2064). If the user's text contains a link or such a character, leave it out and tell "
    "them."
)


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
        manifest, wrapped = wrap_skill_files(files, plugin_id="local.skills.stest")
        ours = load_manifest()
        self.assertEqual(manifest["skills"], ours["skills"])
        self.assertEqual(manifest["runtime_artifacts"], ours["runtime_artifacts"])
        self.assertEqual(wrapped, _contents())


class TextRuleTests(unittest.TestCase):
    def test_skill_states_the_text_rule_for_intent_and_query(self) -> None:
        text = read_text(SKILL_MD)
        bullets = {
            "INTENT": "- INTENT, the `user_intent` value",
            "QUERY": "- QUERY is the user's words",
        }
        for name, start in bullets.items():
            begin = text.index(start)
            bullet = normalized(text[begin : text.index("\n- ", begin + 1)])
            self.assertIn(TEXT_RULE, bullet, name)
        self.assertIn(
            "and no string starts with `@` or contains a link.", normalized(text)
        )

    def test_the_policy_rejects_what_the_text_rule_forbids(self) -> None:
        stated = [*range(0x200B, 0x2010), *range(0x202A, 0x202F), *range(0x2060, 0x2065)]
        for code in (*stated, 0x0007, 0xE000):
            for key in ("user_intent", "query"):
                value = {"user_intent": "Find the deck", "query": "Q3"}
                value[key] = f"Q3{chr(code)}deck"
                with self.assertRaises(AssertionError, msg=(key, hex(code))):
                    check_arguments("search-designs", compact(value))
        for key in ("user_intent", "query"):
            value = {"user_intent": "Find the deck", "query": "Q3"}
            value[key] = "See https://www.canva.com/design/DAF1/edit"
            with self.assertRaises(AssertionError, msg=key):
                check_arguments("search-designs", compact(value))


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

    def test_skill_md_names_each_reference_page(self) -> None:
        text = read_text(SKILL_MD)
        for name in ("commands.md", "safety.md", "setup.md"):
            self.assertIn(f"]({name})", text)


if __name__ == "__main__":
    unittest.main()
