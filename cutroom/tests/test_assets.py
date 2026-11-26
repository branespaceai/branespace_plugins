from __future__ import annotations

import re
import unittest

from tests.support import (
    ROOT,
    RUNTIME_ARTIFACTS,
    SCRIPT_PATH,
    VIEW_TYPE_ID,
    WORKER_PATH,
    WORKER_RESOURCE_ID,
    authored_sources,
)

# Core's activation text rules (branespace/app/services/extensions/views/assets.py).
FORBIDDEN_SCRIPT_PATTERNS = (
    re.compile(r"^\s*(?:import|export)\b", re.MULTILINE),
    re.compile(r"\b(?:import|importScripts|require)\s*\("),
    re.compile(r"[#@]\s*source(?:MappingURL|URL)="),
)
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
    "eval(",
    "new function",
    "bearer",
    "action_id",
    "innerhtml",
    "mediabunny",
)


class AssetTests(unittest.TestCase):
    def test_bundles_satisfy_core_size_encoding_and_text_rules(self) -> None:
        for path in (path for path in RUNTIME_ARTIFACTS if path.endswith(".js")):
            bundle = (ROOT / path).read_bytes()
            self.assertLessEqual(len(bundle), 4 * 1024 * 1024, path)
            text = bundle.decode("utf-8", errors="strict")
            for pattern in FORBIDDEN_SCRIPT_PATTERNS:
                self.assertIsNone(pattern.search(text), (path, pattern.pattern))
            self.assertNotIn("mediabunny", text.casefold())
        studio = (ROOT / SCRIPT_PATH).read_text(encoding="utf-8")
        self.assertIn(VIEW_TYPE_ID, studio)
        # The application host supplies window.braneView; the bundle asks it for files and the
        # worker, not for a handshake.
        self.assertIn("braneView", studio)
        self.assertIn(WORKER_RESOURCE_ID, studio)
        self.assertNotIn("branespace.sandbox_view.bridge.v1", studio)
        worker = (ROOT / WORKER_PATH).read_text(encoding="utf-8")
        self.assertIn("postMessage", worker)
        self.assertNotIn("braneView", worker)

    def test_stylesheets_have_no_external_resources(self) -> None:
        for path in (path for path in RUNTIME_ARTIFACTS if path.endswith(".css")):
            style = (ROOT / path).read_bytes()
            self.assertLessEqual(len(style), 1024 * 1024, path)
            text = style.decode("utf-8", errors="strict")
            self.assertNotIn("@import", text)
            self.assertIsNone(re.search(r"url\(\s*[\"']?(?!data:|#)[^)]+\)", text), path)

    def test_authored_sources_never_reach_for_network_storage_or_authority(self) -> None:
        sources = authored_sources()
        self.assertTrue(sources)
        authored = "\n".join(path.read_text(encoding="utf-8") for path in sources).casefold()
        for token in FORBIDDEN_AUTHORED_TOKENS:
            self.assertNotIn(token, authored, token)
        for method in (
            "domain_records.query",
            "domain_records.read",
            "domain_records.present_create",
            "context.read",
            "agent.opendocument",
            "domain_records.propose_update",
        ):
            self.assertIn(method, authored)
        self.assertIn("@brane-uikit", authored)
        for path in sources:
            self.assertLessEqual(len(path.read_text(encoding="utf-8").splitlines()), 1000, path)


if __name__ == "__main__":
    unittest.main()
