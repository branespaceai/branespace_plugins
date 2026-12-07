"""The manifest's own shape, one version everywhere, and the folder's text hygiene."""

from __future__ import annotations

import json
import re
import tomllib
import unittest
from pathlib import Path

from zulip_channel import api

ROOT = Path(__file__).parents[1]
_GENERATED = frozenset(("__pycache__", ".ruff_cache"))


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "plugin.json").read_text("utf-8")
        self.manifest = json.loads(self.text)

    def test_manifest_round_trips_canonically(self):
        self.assertEqual(json.dumps(self.manifest, indent=2, ensure_ascii=False) + "\n", self.text)

    def test_runtime_artifacts_are_sorted_and_exactly_the_package_files(self):
        artifacts = self.manifest["runtime_artifacts"]
        self.assertEqual(artifacts, sorted(set(artifacts)))
        package = sorted(
            f"zulip_channel/{path.name}"
            for path in (ROOT / "zulip_channel").iterdir()
            if path.suffix in (".py", ".json")
        )
        self.assertEqual(artifacts, package)

    def test_one_version_everywhere(self):
        version = self.manifest["version"]
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
        self.assertEqual(project["version"], version)
        agent = "Branespace-Zulip-Channel/" + ".".join(version.split(".")[:2])
        self.assertEqual(api._USER_AGENT, agent)
        readme = (ROOT / "README.md").read_text("utf-8")
        pattern = r"`ai\.branespace\.channel\.zulip` " + re.escape(version) + r"\b"
        self.assertIsNotNone(re.search(pattern, readme))

    def test_the_connection_keeps_the_key_secret_and_the_rest_plain(self):
        [connection] = self.manifest["connection_types"]
        self.assertEqual(connection["secret_requirements"]["api_key"]["kind"], "api_key")
        properties = connection["settings_schema"]["properties"]
        self.assertEqual(connection["settings_schema"]["additionalProperties"], False)
        for name, schema in properties.items():
            with self.subTest(name=name):
                self.assertEqual(schema["type"], "string")
                self.assertNotIn("key", name)

    def test_catalog_prose_names_this_plugin_within_core_bounds(self):
        catalog = json.loads((ROOT / "catalog.json").read_text("utf-8"))
        self.assertEqual(set(catalog), {"schema_version", "plugin_id", "summary", "description"})
        self.assertEqual((catalog["schema_version"], catalog["plugin_id"]), (1, self.manifest["id"]))
        self.assertLessEqual(len(catalog["summary"]), 512)
        self.assertLessEqual(len(catalog["description"]), 4096)
        for claim in (
            "This plugin works with Zulip.",
            "It is not made or endorsed by Zulip.",
            "Not yet run against a live Zulip account.",
            "Windows",
        ):
            self.assertIn(claim, catalog["description"])
        self.assertNotIn("R&D", catalog["summary"] + catalog["description"])


class DisclosureTests(unittest.TestCase):
    """Each disclosure the README owes is present; the wording itself may change."""

    def setUp(self):
        self.readme = " ".join((ROOT / "README.md").read_text("utf-8").split())

    def test_the_readme_states_what_leaves_and_what_has_not_run(self):
        for pattern in (
            r"not (yet )?(been )?run against a (live|real) Zulip",
            r"synthetic|fake",
            r"administrators?\b[^.]*(key|zuliprc)",
        ):
            with self.subTest(pattern=pattern):
                self.assertIsNotNone(re.search(pattern, self.readme, re.IGNORECASE))
        for fact in (
            "## What leaves this computer",
            "API key",
            "HTTP Basic",
            "notification",
            "not made or endorsed by Zulip",
            "https://registry.branespace.ai/plugins",
            "System > Settings > Plugins Manager",
            "System > Settings > Connections",
            "--secret-values-json-stdin",
            "Windows",
        ):
            with self.subTest(fact=fact):
                self.assertIn(fact, self.readme)
        for stale in ("R&D", "registry.branespace.ai)", "applies to that one command only"):
            with self.subTest(stale=stale):
                self.assertNotIn(stale, self.readme)

    def test_the_readme_states_each_risk_the_reviews_found(self):
        for phrase in (
            "email notifications can include message content",
            "Zulip Mobile Push Notification Service",
            "end-to-end encrypted",
            "receives each notification's content but does not store it",
            "Requests already under way when listening stops are not cut short",
            "a pending read ends when the server answers or sends nothing",
            "A read ends when the server answers or sends nothing for its poll timeout",
            "Each repeat asks the server to answer at once and gives up after five "
            "seconds without data",
            "Carriage returns become line breaks",
            "control character than tab and line feed is refused and not delivered",
            "stops at the first part that is not delivered",
            "a flood of direct messages to the bot can bring a 429",
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.readme)
        for unenforced in ("within about 25 seconds", "stay open for up to two minutes"):
            with self.subTest(unenforced=unenforced):
                self.assertNotIn(unenforced, self.readme)


class HygieneTests(unittest.TestCase):
    def test_every_file_is_printable_ascii_with_lf_and_small(self):
        for path in sorted(ROOT.rglob("*")):
            if _GENERATED.intersection(path.relative_to(ROOT).parts) or not path.is_file():
                continue
            data = path.read_bytes()
            with self.subTest(path=str(path.relative_to(ROOT))):
                self.assertEqual([b for b in data if not (32 <= b < 127 or b == 10)], [])
                self.assertTrue(data.endswith(b"\n") or not data)
                self.assertLessEqual(data.count(b"\n"), 1000)

    def test_no_directory_holds_more_than_fifteen_entries(self):
        for folder in [ROOT, *sorted(p for p in ROOT.rglob("*") if p.is_dir())]:
            if _GENERATED.intersection(folder.relative_to(ROOT).parts):
                continue
            entries = [p for p in folder.iterdir() if p.name not in _GENERATED]
            with self.subTest(folder=str(folder.relative_to(ROOT))):
                self.assertLessEqual(len(entries), 15)


if __name__ == "__main__":
    unittest.main()
