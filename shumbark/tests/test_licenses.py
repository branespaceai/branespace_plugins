from __future__ import annotations

import hashlib
import json
import re
import unittest

from tests.support import ROOT

PERMISSIVE = {"MIT", "BSD-3-Clause", "BSD-2-Clause", "ISC", "Apache-2.0", "0BSD"}
LICENSE_TEXTS = {"AGPL-3.0-only.txt", "MIT.txt", "Apache-2.0.txt", "0BSD.txt", "DejaVu-Fonts.txt"}
SNAPSHOTS = {
    "uikit-snapshot.json": ROOT / "ui" / "vendor" / "brane_uikit",
    "app-api-snapshot.json": ROOT / "ui" / "vendor" / "branespace_app_api",
}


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
            "three",
            "solid-js",
            "@kobalte/core",
            "brane_uikit",
            "plugin-app-api.d.ts",
            "DejaVu Sans",
        ):
            self.assertIn(name, notice)

    def test_the_text_font_keeps_its_licence_and_another_name(self) -> None:
        licence = (ROOT / "LICENSES" / "DejaVu-Fonts.txt").read_text(encoding="utf-8")
        for part in (
            "Bitstream Vera Fonts Copyright",
            "Arev Fonts Copyright",
            "DejaVu changes are in public domain",
        ):
            self.assertIn(part, licence)
        data = (ROOT / "ui" / "src" / "geometry" / "shapes" / "fontData.ts").read_text(
            encoding="utf-8"
        )
        self.assertIn("LICENSES/DejaVu-Fonts.txt", data)
        # Modified fonts must not go by the Bitstream, Vera, Arev or Tavmjong Bah names.
        self.assertIn('FONT_NAME = "Shumbark Sans"', data)

    def test_every_bundled_runtime_dependency_is_permissive_and_recorded(self) -> None:
        dependencies = production_dependencies()
        self.assertIn("three", dependencies)
        recorded = (ROOT / "ui" / "metadata" / "licenses" / "runtime-dependencies.txt").read_text(
            encoding="utf-8"
        )
        for name, info in dependencies.items():
            self.assertIn(info.get("license"), PERMISSIVE, name)
            self.assertIn(f"{name} {info['version']} ({info['license']})", recorded)
        headers = re.findall(r"^(\S+) (\S+) \(([^)]+)\)$", recorded, flags=re.MULTILINE)
        self.assertEqual(len(headers), len(dependencies))
        package = json.loads((ROOT / "ui" / "package.json").read_text(encoding="utf-8"))
        for name, version in package["dependencies"].items():
            self.assertRegex(version, r"^\d+\.\d+\.\d+$", f"{name} must be pinned exactly")

    def test_vendored_snapshots_are_pinned_by_digest(self) -> None:
        for name, vendor in SNAPSHOTS.items():
            snapshot = json.loads(
                (ROOT / "ui" / "metadata" / "snapshots" / name).read_text(encoding="utf-8")
            )
            self.assertEqual(snapshot["license"], "AGPL-3.0-only")
            self.assertRegex(snapshot["source_commit"], r"^[0-9a-f]{40}$")
            present = {
                str(path.relative_to(vendor)) for path in vendor.rglob("*") if path.is_file()
            }
            self.assertEqual(present, set(snapshot["files_sha256"]), name)
            for relative, digest in snapshot["files_sha256"].items():
                actual = hashlib.sha256((vendor / relative).read_bytes()).hexdigest()
                self.assertEqual(actual, digest, relative)


if __name__ == "__main__":
    unittest.main()
