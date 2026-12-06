"""Entry-point, manifest and public-copy conformance through public registration methods only."""

import importlib
import json
import os
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "plugin.json").read_text(encoding="utf-8"))
CATALOG = json.loads((HERE / "catalog.json").read_text(encoding="utf-8"))
VENDOR = "PayPal"
ADAPTER = "ai.branespace.integration.paypal.oauth.public_metadata"
SERVERS = (
    "https://mcp.sandbox.paypal.com/http",
    "https://mcp.paypal.com/http",
)
# Short disclosures, each required somewhere in its text in any case or wrapping. Never
# whole sentences: the copy may be reworded freely while every disclosure stays.
DESCRIPTION_DISCLOSURES = (
    *SERVERS,
    "register a native client",
    "/sse",
    "undocumented /mcp",
    "sandbox server first",
    "pay_order",
    "create_refund",
    "accept_dispute_claim",
    "schedule invoices",
    "record payments or refunds",
    "permanently delete",
    "allow once",
    "never retried",
    "unverified",
)
README_DISCLOSURES = (
    *SERVERS,
    ADAPTER,
    # Core alone admits longer paths as the Server URL; the adapter admits only the URL.
    "longer path",
    "register a native client",
    "https://mcp.sandbox.paypal.com/register",
    "/sse",
    "does not document",
    "connect the sandbox server first",
    "pay_order",
    "create_refund",
    "accept_dispute_claim",
    # The toolkit's 43 tools: those that schedule invoices, record payments or
    # refunds, delete permanently, and the gift-card purchase.
    "43 tools",
    "create_recurring_series",
    "activate_recurring_series",
    "record_payment_for_invoice",
    "record_refund_for_invoice",
    "delete_invoice",
    "permanently deletes",
    "checkout_cart",
    "dedicated typed contract",
    "x-feature-flags",
    "allow once",
    "never retried",
    # A refused or lost registration blocks the connection until it is re-added.
    "start over",
    # What stays unverified, and the evidence the checks rest on.
    "not yet verified",
    "captured",
    "mcp 2026-07-28",
    "initialize",
    "expires_in",
    "86400",
    "refresh",
    "cannot represent",
)

# Local and generated files that .gitignore keeps out of the plugin.
UNSHIPPED = {"__pycache__", ".ruff_cache", ".pytest_cache", ".venv", ".idea", ".DS_Store"}
PRINTABLE = set(range(0x20, 0x7F)) | {0x0A}


def folded(text):
    """Case, line breaks and spacing do not matter; only that a disclosure is present."""
    return " ".join(text.split()).casefold()


class RegistrationTests(unittest.TestCase):
    def test_import_and_registration_declare_only_the_metadata_adapter_without_io(self):
        module, function = MANIFEST["entrypoints"]["python"].split(":")
        recorded = []

        def record(**values):
            recorded.append(values)

        context = SimpleNamespace(declare_oauth_public_metadata_adapter=record)
        sys.modules.pop(module, None)  # Import afresh so import time is observed too.
        with (
            patch("socket.getaddrinfo", side_effect=AssertionError("registration did DNS")),
            patch("socket.create_connection", side_effect=AssertionError("registration connected")),
            patch("subprocess.Popen", side_effect=AssertionError("registration ran a process")),
        ):
            getattr(importlib.import_module(module), function)(context)
        [declaration] = recorded
        self.assertEqual(set(declaration), {"descriptor", "normalizer"})
        self.assertTrue(callable(declaration["normalizer"]))
        descriptor = declaration["descriptor"].payload
        self.assertEqual(descriptor["adapter_id"], ADAPTER)
        # The adapter is this plugin's own, for MCP Connections' generic OAuth type.
        self.assertEqual(descriptor["adapter_plugin_id"], MANIFEST["id"])
        self.assertEqual(
            descriptor["connection_type_owner_plugin_id"], "ai.branespace.integration.mcp"
        )
        self.assertEqual(descriptor["connection_type_id"], "ai.branespace.integration.mcp.oauth")

    def test_the_manifest_declares_no_connection_type_or_capability(self):
        self.assertEqual(MANIFEST["id"], "ai.branespace.integration.paypal")
        self.assertEqual(MANIFEST["name"], "PayPal")
        self.assertEqual(MANIFEST["version"], "0.1.0")
        self.assertEqual(MANIFEST["type"], "integration")
        self.assertEqual(MANIFEST["capabilities"], {"provides": [], "requires": []})
        self.assertEqual(MANIFEST["runtime_artifacts"], ["paypal_mcp.py"])
        for empty in (
            "connection_types",
            "brane_types",
            "relation_types",
            "event_types",
            "projections",
            "streams",
            "migrations",
        ):
            self.assertEqual(MANIFEST[empty], [])
        self.assertEqual(MANIFEST["settings_schema"], {})

    def test_core_reads_the_catalog_listing_unchanged(self):
        """Core's own reader and size limits; it yields nothing for a listing it refuses."""
        if not all(getattr(os, flag, 0) for flag in ("O_DIRECTORY", "O_NOFOLLOW", "O_NONBLOCK")):
            self.skipTest("Core reads catalog listings only where these open flags exist")
        from branespace.app.runtime.plugins.catalog_metadata import read_plugin_catalog_metadata

        self.assertEqual(
            read_plugin_catalog_metadata(HERE / "plugin.json", MANIFEST["id"]),
            {"summary": CATALOG["summary"].strip(), "description": CATALOG["description"].strip()},
        )

    def test_public_copy_keeps_its_disclosures(self):
        """Honesty invariants, not sentences: each disclosure must appear somewhere."""
        summary, description = folded(CATALOG["summary"]), folded(CATALOG["description"])
        readme = folded((HERE / "README.md").read_text(encoding="utf-8"))
        vendor = VENDOR.casefold()
        not_run = r"not (yet )?(been )?run against a live " + re.escape(vendor) + " account"
        for name, text in (("summary", summary), ("description", description), ("readme", readme)):
            with self.subTest(text=name):
                self.assertNotIn("r&d", text)
        for name, text in (("description", description), ("readme", readme)):
            with self.subTest(text=name):
                self.assertIn("works with " + vendor, text)
                self.assertIn("not made or endorsed by " + vendor, text)
                self.assertRegex(text, not_run)
        self.assertIn("version " + MANIFEST["version"], readme)
        for phrase in DESCRIPTION_DISCLOSURES:
            with self.subTest(description=phrase):
                self.assertIn(phrase.casefold(), description)
        for phrase in README_DISCLOSURES:
            with self.subTest(readme=phrase):
                self.assertIn(phrase.casefold(), readme)

    def test_every_shipped_text_file_is_printable_ascii_with_lf_endings(self):
        shipped = [
            path
            for path in sorted(HERE.rglob("*"))
            if path.is_file()
            and path.suffix not in {".pyc", ".pyo", ".pyd"}
            and not path.name.startswith(".env")
            and not UNSHIPPED.intersection(path.relative_to(HERE).parts)
        ]
        self.assertIn(HERE / "README.md", shipped)
        for path in shipped:
            with self.subTest(path=path.relative_to(HERE).as_posix()):
                data = path.read_bytes()
                bad = next((at for at, byte in enumerate(data) if byte not in PRINTABLE), None)
                line = None if bad is None else data.count(b"\n", 0, bad) + 1
                self.assertIsNone(line, "a byte on this line is not printable ASCII or LF")
                if data:
                    self.assertTrue(data.endswith(b"\n"))


if __name__ == "__main__":
    unittest.main()
