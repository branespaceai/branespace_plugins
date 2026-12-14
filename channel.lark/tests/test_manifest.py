"""The manifest's own shape, one version everywhere, the README's disclosures and text hygiene."""

from __future__ import annotations

import json
import re
import tomllib
import unittest
from pathlib import Path

from lark_channel import api, events, native_setup, provider, routing, websocket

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
            f"lark_channel/{path.name}"
            for path in (ROOT / "lark_channel").iterdir()
            if path.suffix in (".py", ".json")
        )
        self.assertEqual(artifacts, package)

    def test_one_version_everywhere(self):
        version = self.manifest["version"]
        self.assertEqual(version, "0.1.0")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
        self.assertEqual(project["version"], version)
        agent = "Branespace-Lark-Channel/" + ".".join(version.split(".")[:2])
        self.assertEqual((api._USER_AGENT, websocket._USER_AGENT), (agent, agent))
        readme = (ROOT / "README.md").read_text("utf-8")
        pattern = r"`ai\.branespace\.channel\.lark` " + re.escape(version) + r"\b"
        self.assertIsNotNone(re.search(pattern, readme))
        self.assertIn(agent, readme)

    def test_the_connection_keeps_the_secret_secret_and_the_rest_plain(self):
        [connection] = self.manifest["connection_types"]
        self.assertEqual(
            connection["secret_requirements"],
            {"app_secret": {"kind": "api_key", "required": True, "display_name": "App Secret"}},
        )
        schema = connection["settings_schema"]
        self.assertEqual(schema["additionalProperties"], False)
        self.assertEqual(schema["properties"]["platform"]["enum"], sorted(routing.ORIGINS)[::-1])
        for name, value in schema["properties"].items():
            with self.subTest(name=name):
                self.assertEqual(value["type"], "string")
                self.assertNotIn("secret", name)

    def test_catalog_prose_names_this_plugin_within_core_bounds(self):
        catalog = json.loads((ROOT / "catalog.json").read_text("utf-8"))
        self.assertEqual(set(catalog), {"schema_version", "plugin_id", "summary", "description"})
        self.assertEqual(
            (catalog["schema_version"], catalog["plugin_id"]), (1, self.manifest["id"])
        )
        self.assertLessEqual(len(catalog["summary"]), 512)
        self.assertLessEqual(len(catalog["description"]), 4096)
        for claim in (
            "This plugin works with Lark and Feishu.",
            "It is not made or endorsed by Lark, Feishu or ByteDance.",
            "Not yet run against a live Lark or Feishu account.",
            "Windows",
        ):
            self.assertIn(claim, catalog["description"])
        self.assertTrue(
            catalog["description"].endswith("Not yet run against a live Lark or Feishu account.")
        )
        self.assertNotIn("R&D", catalog["summary"] + catalog["description"])


class DisclosureTests(unittest.TestCase):
    """Each disclosure and rule the README owes is present; the wording itself may change."""

    def setUp(self):
        self.readme = " ".join((ROOT / "README.md").read_text("utf-8").split())

    def section(self, heading: str) -> str:
        """One README section, from its heading to the next one, on one line."""
        start = self.readme.index(f"## {heading} ")
        end = self.readme.find(" ## ", start + 1)
        return self.readme[start : end if end != -1 else None]

    def test_the_readme_states_what_leaves_and_what_has_not_run(self):
        for pattern in (
            r"not (yet )?(been )?run against a (live|real) Lark",
            r"synthetic|fake",
            r"push service[^.]*Apple[^.]*Google",
            r"approval codes? included",
            r"anyone who can message the bot",
            r"availability to yourself",
            r"plugin itself has not run on Linux or on Windows",
            # Listening that stops while it starts: no new request a quarter second later.
            r"within \d+ seconds, the plugin notices within a quarter of a second and starts "
            r"no new request after that",
            # Where each platform stores what the bot sends, approval codes included.
            r"Agent's output and approval codes are stored",
            r"Feishu keeps[^.]*inside mainland China",
            r"Lark keeps an organization's data in its data residency location",
            r"Singapore, Japan and the United States",
            # Which rate-limit answers fail and which leave the outcome unknown.
            r"230020[^.]*fails",
            r"HTTP 429 with code 99991400[^.]*outcome_unknown",
            # An acknowledged message is only queued in Core, and can be lost there.
            r"once Core has queued any message",
            r"still queued when Core pauses, stops or crashes is lost",
            # What the self_manage scope allows, as far as Lark documents it.
            r"no documented writes",
            r"how Lark's apps show a code block is unverified",
        ):
            with self.subTest(pattern=pattern):
                self.assertIsNotNone(re.search(pattern, self.readme, re.IGNORECASE))
        for fact in (
            "## What leaves this computer",
            "App Secret",
            "`Authorization` header",
            "POST /open-apis/auth/v3/tenant_access_token/internal",
            "POST /callback/ws/endpoint",
            "GET /open-apis/bot/v3/info",
            "GET /open-apis/application/v6/applications/me?lang=en_us",
            "POST /open-apis/im/v1/messages",
            "not made or endorsed by Lark",
            "https://registry.branespace.ai/plugins",
            "System > Settings > Plugins Manager",
            "System > Settings > Connections",
            "--secret-values-json-stdin",
            "outcome_unknown",
            "never resent",
            "never reconnects",
            "random",
            "096eb92a220ce1a42a4c558887f2024a4889abf0",
            "2bff3fbf434a9b6514fc882f7e4bc36ade355bcf",
            "2026-12-06",
            "2026-12-09",
            "https://www.feishu.cn/privacy",
            "https://www.larksuite.com/en_us/privacy-policy",
            "https://open.larksuite.com/document/ukTMukTMukTM/uUzN04SN3QjL1cDN",
        ):
            with self.subTest(fact=fact):
                self.assertIn(fact, self.readme)
        for stale in (
            "R&D",
            "registry.branespace.ai)",
            "applies to that one command only",
            "10 earlier turns",
            "cannot yet install",
        ):
            with self.subTest(stale=stale):
                self.assertNotIn(stale, self.readme)

    def test_the_readme_names_exactly_the_calls_scopes_and_refusals_the_code_uses(self):
        for method, path in api.CALLS.values():
            self.assertIn(f"{method} {path}", self.readme)
        for scope in re.split(r", | and ", native_setup.SCOPES):
            self.assertIn(f"`{scope}`", self.readme)
        # Setup names self_manage as Lark's English pages label it, for whoever approves it.
        self.assertIn("Manage app's own resources", self.section("Setup"))
        listed = re.search(r"\(230001, (.*?)\) dispatched nothing", self.readme)
        codes = {int(code) for code in re.findall(r"\d{6}", "230001, " + listed.group(1))}
        self.assertEqual(codes, provider.REFUSED)
        self.assertNotIn(230049, provider.REFUSED)
        self.assertIn("230049", self.readme)
        self.assertNotIn(232009, provider.REFUSED)

    def test_the_readme_numbers_match_the_code(self):
        worst = 2 * events.MAX_PING_SECONDS + events.GRACE_SECONDS
        self.assertIn(f"at most {worst} seconds", self.readme)
        self.assertIn(
            f"{events.MIN_PING_SECONDS} to {events.MAX_PING_SECONDS} seconds", self.readme
        )
        self.assertIn(f"{routing.MAX_AGE_SECONDS} seconds old", self.readme)
        self.assertIn(f"{routing.MAX_BODY_BYTES:,} bytes", self.readme)
        self.assertIn(f"for at most {events.PART_SECONDS:g} seconds", self.readme)
        self.assertIn(f"more than {events.MAX_PENDING} split events", self.readme)
        self.assertEqual(events.MAX_EVENT_BYTES, 1_048_576)
        for heading in ("What leaves this computer", "Ownership and failure behavior"):
            with self.subTest(section=heading):  # Both name all three split-event limits.
                section = self.section(heading)
                self.assertIn(f"more than {events.MAX_PENDING} ", section)
                self.assertIn(f"more than {events.MAX_PARTS} parts", section)
                self.assertIn("more than 1 MiB", section)
        self.assertIn(f"within {provider._START_SECONDS} seconds", self.readme)
        self.assertIn("fails closed", self.readme)
        self.assertIn("up to 50 connections", self.readme)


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
