from __future__ import annotations

import json
import re
import unittest

from tests.support import ROOT

PERMISSIVE = {"MIT", "BSD-3-Clause", "BSD-2-Clause", "ISC", "Apache-2.0", "0BSD"}
LICENSE_TEXTS = {"AGPL-3.0-only.txt", "MIT.txt", "BSD-3-Clause.txt", "Apache-2.0.txt", "0BSD.txt"}


def production_dependencies() -> dict[str, dict]:
    lock = json.loads((ROOT / "ui" / "package-lock.json").read_text(encoding="utf-8"))
    found = {}
    for path, info in lock["packages"].items():
        if not path or info.get("dev"):
            continue
        name = path[path.rfind("node_modules/") + len("node_modules/") :]
        found[name] = info
    return found


class LicenseTests(unittest.TestCase):
    def test_first_party_licence_files_are_present(self) -> None:
        self.assertIn(
            "GNU AFFERO GENERAL PUBLIC LICENSE", (ROOT / "LICENSE").read_text(encoding="utf-8")
        )
        self.assertEqual({path.name for path in (ROOT / "LICENSES").iterdir()}, LICENSE_TEXTS)
        notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
        for name in (
            "mp4box",
            "mp4-muxer",
            "webm-muxer",
            "solid-js",
            "@kobalte/core",
            "brane_uikit",
        ):
            self.assertIn(name, notice)

    def test_every_bundled_runtime_dependency_is_permissive_and_recorded(self) -> None:
        dependencies = production_dependencies()
        self.assertTrue(dependencies)
        recorded = (ROOT / "ui" / "metadata" / "licenses" / "runtime-dependencies.txt").read_text(
            encoding="utf-8"
        )
        for name, info in dependencies.items():
            self.assertIn(info.get("license"), PERMISSIVE, name)
            self.assertIn(f"{name} {info['version']} ({info['license']})", recorded)
        package = json.loads((ROOT / "ui" / "package.json").read_text(encoding="utf-8"))
        self.assertNotIn("mediabunny", package["dependencies"])
        self.assertNotIn("mediabunny", dependencies)
        headers = re.findall(r"^(\S+) (\S+) \(([^)]+)\)$", recorded, flags=re.MULTILINE)
        self.assertEqual(len(headers), len(dependencies))
        for _name, _version, licence in headers:
            self.assertIn(licence, PERMISSIVE)

    def test_uikit_snapshot_is_pinned_by_digest(self) -> None:
        import hashlib

        snapshot = json.loads(
            (ROOT / "ui" / "metadata" / "uikit-snapshot.json").read_text(encoding="utf-8")
        )
        self.assertEqual(snapshot["license"], "AGPL-3.0-only")
        self.assertRegex(snapshot["source_commit"], r"^[0-9a-f]{40}$")
        vendor = ROOT / "ui" / "vendor" / "brane_uikit"
        present = {str(path.relative_to(vendor)) for path in vendor.rglob("*") if path.is_file()}
        self.assertEqual(present, set(snapshot["files_sha256"]))
        for relative, digest in snapshot["files_sha256"].items():
            self.assertEqual(
                hashlib.sha256((vendor / relative).read_bytes()).hexdigest(), digest, relative
            )


if __name__ == "__main__":
    unittest.main()
