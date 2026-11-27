from __future__ import annotations

import re
import unittest

from tests.support import (
    PREVIEW_SCRIPT_PATH,
    ROOT,
    RUNTIME_ARTIFACTS,
    SCRIPT_PATH,
    WORKER_PATH,
    authored_sources,
)

# Core's activation text rules for scripts and workers (branespace/app/services/extensions/views/assets.py).
FORBIDDEN_SCRIPT_PATTERNS = (
    re.compile(r"(?m)^\s*(?:import(?:\s|[\"'{*])|export(?:\s|[{*]))"),
    re.compile(r"\b(?:import|importScripts|require)\s*\("),
    re.compile(r"[#@]\s*(?:sourceMappingURL|sourceURL)\s*="),
)
# ADR-153 v5 bounds, and this plugin's own tighter budget for the Studio bundle: an eighth of Core's script
# bound (raised from 1,536 KiB in 0.0.41, by the owner's choice, for the realistic rendering releases).
CORE_SCRIPT_LIMIT = 16 * 1024 * 1024
CORE_STYLE_LIMIT = 1024 * 1024
STUDIO_BUDGET = CORE_SCRIPT_LIMIT // 8
# A card loads only the preview, which keeps to a sixteenth of Core's bound (the 3D library and the geometry that
# evaluates scenes are most of it).
PREVIEW_BUDGET = CORE_SCRIPT_LIMIT // 16
FORBIDDEN_AUTHORED_TOKENS = (
    "fetch(",
    "xmlhttprequest",
    "websocket",
    "eventsource",
    "sendbeacon",
    "localstorage",
    "sessionstorage",
    "indexeddb",
    "serviceworker",
    "sharedworker",
    "importscripts",
    "eval(",
    "new function",
    "innerhtml",
    "bearer",
    "showsavefilepicker",
    "showopenfilepicker",
)


class AssetTests(unittest.TestCase):
    def test_scripts_satisfy_core_size_encoding_and_text_rules(self) -> None:
        for path in (path for path in RUNTIME_ARTIFACTS if path.endswith(".js")):
            bundle = (ROOT / path).read_bytes()
            self.assertLessEqual(len(bundle), CORE_SCRIPT_LIMIT, path)
            text = bundle.decode("utf-8", errors="strict")
            self.assertNotIn("\x00", text, path)
            for pattern in FORBIDDEN_SCRIPT_PATTERNS:
                self.assertIsNone(pattern.search(text), (path, pattern.pattern))
        self.assertLessEqual((ROOT / SCRIPT_PATH).stat().st_size, STUDIO_BUDGET)
        studio = (ROOT / SCRIPT_PATH).read_text(encoding="utf-8")
        worker = (ROOT / WORKER_PATH).read_text(encoding="utf-8")
        self.assertIn("compute.worker", studio)
        self.assertIn("braneView", studio)
        self.assertNotIn("branespace.sandbox_view", studio)
        for bundle in (studio, worker):
            self.assertIn("shumbark.compute.v1", bundle)
        self.assertIn("onmessage", worker)
        self.assertNotIn("braneView", worker)

    def test_card_preview_bundle_is_small_and_reads_only_its_card(self) -> None:
        bundle = (ROOT / PREVIEW_SCRIPT_PATH).read_bytes()
        self.assertLessEqual(len(bundle), PREVIEW_BUDGET)
        text = bundle.decode("utf-8", errors="strict")
        self.assertNotIn("\x00", text)
        for pattern in FORBIDDEN_SCRIPT_PATTERNS:
            self.assertIsNone(pattern.search(text), pattern.pattern)
        self.assertIn("braneView", text)
        self.assertIn("context.read", text)
        self.assertIn("branespace.sandbox_view.bridge.v4", text)
        # The preview has no Agent link and no file actions of its own.
        self.assertNotIn("openDocument", text)
        self.assertNotIn("Save As", text)

    def test_stylesheet_has_no_external_resources(self) -> None:
        for path in (path for path in RUNTIME_ARTIFACTS if path.endswith(".css")):
            style = (ROOT / path).read_bytes()
            self.assertLessEqual(len(style), CORE_STYLE_LIMIT, path)
            text = style.decode("utf-8", errors="strict")
            self.assertNotIn("@import", text)
            self.assertIsNone(re.search(r"url\(\s*[\"']?(?!data:|#)[^)]+\)", text), path)

    def test_authored_sources_use_only_their_declared_host_interfaces(self) -> None:
        sources = authored_sources()
        self.assertTrue(sources)
        authored = "\n".join(path.read_text(encoding="utf-8") for path in sources).casefold()
        for token in FORBIDDEN_AUTHORED_TOKENS:
            self.assertNotIn(token, authored, token)
        for required in (
            "files.open",
            "files.save",
            "files.export",
            "files.release",
            "createworker",
            "agent.opendocument",
        ):
            self.assertIn(required, authored)
        self.assertIn("@brane-uikit", authored)
        for path in sources:
            text = path.read_text(encoding="utf-8")
            expected = (
                ["branespace.sandbox_view.bridge.v4"]
                if path == ROOT / "ui/src/platform/host/resultCard.ts"
                else []
            )
            self.assertEqual(re.findall(r"branespace\.sandbox_view[\w.]*", text), expected, path)
            self.assertLessEqual(len(text.splitlines()), 1000, path)
            self.assertFalse(
                any(ord(char) < 32 and char not in "\n\t" for char in text),
                f"control char in {path}",
            )


if __name__ == "__main__":
    unittest.main()
