"""The manifest's own shape: canonical bytes, declared artifacts and one version."""

from __future__ import annotations

import json
import re
import tomllib
import unittest
from pathlib import Path

from slack_channel import web_api, websocket

ROOT = Path(__file__).parents[1]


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
            f"slack_channel/{path.name}"
            for path in (ROOT / "slack_channel").iterdir()
            if path.suffix in (".py", ".json")
        )
        self.assertEqual(artifacts, package)

    def test_one_version_everywhere(self):
        version = self.manifest["version"]
        self.assertRegex(version, r"^\d+\.\d+\.\d+$")
        project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
        self.assertEqual(project["version"], version)
        agent = "Branespace-Slack-Channel/" + ".".join(version.split(".")[:2])
        self.assertEqual((web_api._USER_AGENT, websocket._USER_AGENT), (agent, agent))
        readme = (ROOT / "README.md").read_text("utf-8")
        pattern = r"`ai\.branespace\.channel\.slack` " + re.escape(version) + r"\b"
        self.assertIsNotNone(re.search(pattern, readme))


if __name__ == "__main__":
    unittest.main()
