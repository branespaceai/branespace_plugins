from __future__ import annotations

import re
import unittest

from tests.support import CONTEXTUAL_VIEWS, PLUGIN_ID, ROOT, manifest
from tests.test_assets import FORBIDDEN_AUTHORED_TOKENS, FORBIDDEN_SCRIPT_PATTERNS

V1_ONLY_METHODS = (
    "domain_records.query",
    "domain_records.read",
    "domain_records.present_create",
    "domain_records.present_update",
    "domain_records.present_delete",
    "plugin.operation",
)


def contextual_sources() -> tuple[tuple[str, str], ...]:
    folder = ROOT / "ui" / "src" / "contextual"
    return tuple(
        (path.name, path.read_text(encoding="utf-8"))
        for path in sorted(folder.iterdir())
        if path.suffix in {".ts", ".tsx"}
    )


class ContextualViewTests(unittest.TestCase):
    def test_each_mini_app_binds_one_same_plugin_record_with_matching_read_access(self) -> None:
        value = manifest()
        views = {view["view_type_id"]: view for view in value["view_types"][1:]}
        self.assertEqual(views.keys(), CONTEXTUAL_VIEWS.keys())
        record_types = {item["record_type_id"] for item in value["domain_record_types"]}
        for view_type_id, expected in CONTEXTUAL_VIEWS.items():
            view = views[view_type_id]
            self.assertRegex(view_type_id, r"^cutroom\.[a-z_]+\.contextual\.v1$")
            self.assertEqual(view["bridge_version"], 3)
            self.assertEqual(view["placement"], "contextual")
            self.assertNotIn("operation_access", view)
            self.assertIn(expected["record_type_id"], record_types)
            self.assertEqual(
                view["subject_access"],
                [{"kind": "domain_record", "record_type_id": expected["record_type_id"]}],
            )
            self.assertEqual(
                view["record_access"],
                [
                    {
                        "record_type_id": expected["record_type_id"],
                        "operations": expected["operations"],
                    }
                ],
            )
            self.assertIn("read", expected["operations"])
            self.assertTrue(set(expected["operations"]) <= {"read", "propose_update"})
            self.assertLessEqual(len(view["title"].encode()), 128)
            self.assertLessEqual(len(view["description"].encode()), 1024)
            for key in ("script_path", "style_path"):
                self.assertEqual(view[key], expected[key])
                self.assertIn(view[key], value["runtime_artifacts"])
                self.assertTrue((ROOT / view[key]).is_file(), view[key])
        # The project card is read-only; only the media player may propose a record change.
        self.assertEqual(
            CONTEXTUAL_VIEWS["cutroom.project_card.contextual.v1"]["operations"], ["read"]
        )
        # Both record types keep their host read form, so a particle opens the form and offers the
        # mini-app as a separate action; dropping the form is a separate owner decision.
        read_forms = {
            item["domain_record_type_id"]
            for item in value["domain_record_presentations"]
            if item["operation"] == "read"
        }
        self.assertEqual(read_forms, record_types)

    def test_contextual_bundles_speak_only_the_v3_protocol(self) -> None:
        for view_type_id, expected in CONTEXTUAL_VIEWS.items():
            bundle = (ROOT / expected["script_path"]).read_bytes()
            self.assertLessEqual(len(bundle), 4 * 1024 * 1024)
            text = bundle.decode("utf-8", errors="strict")
            for pattern in FORBIDDEN_SCRIPT_PATTERNS:
                self.assertIsNone(pattern.search(text), (view_type_id, pattern.pattern))
            self.assertIn(view_type_id, text)
            self.assertIn("branespace.sandbox_view.bridge.v3", text)
            self.assertIn("context.read", text)
            self.assertNotIn("branespace.sandbox_view.bridge.v1", text)
            for method in V1_ONLY_METHODS:
                self.assertNotIn(method, text, (view_type_id, method))
            # The shared bridge module ships in both bundles; the manifest grant, not the text,
            # decides whether the host answers a proposal (the card declares read only).

    def test_contextual_sources_never_reach_past_the_bound_record(self) -> None:
        sources = contextual_sources()
        self.assertTrue(sources)
        joined = "\n".join(text for _name, text in sources)
        for token in FORBIDDEN_AUTHORED_TOKENS:
            self.assertNotIn(token, joined.casefold(), token)
        for method in V1_ONLY_METHODS:
            self.assertNotIn(method, joined, method)
        self.assertIn('"context.read"', joined)
        self.assertIn('"domain_records.propose_update"', joined)
        by_name = dict(sources)
        self.assertNotIn("propose", by_name["ProjectCard.tsx"])
        self.assertNotIn("propose", by_name["cardEntry.tsx"])
        self.assertIn("expected_revision", by_name["bridge.ts"])
        # Relevance text is curated from user content; the fingerprint never enters it.
        model = by_name["mediaModel.ts"]
        self.assertIn("buildYieldText", model)
        self.assertRegex(model, r"buildYieldText\(name: string, tags: readonly string\[\], marks")
        yield_source = model[model.index("export function buildYieldText") :]
        self.assertNotIn("fingerprint", yield_source.split("export const clone")[0])
        for name, text in sources:
            self.assertLessEqual(len(text.splitlines()), 1000, name)

    def test_media_schema_admits_what_the_player_writes_and_nothing_more(self) -> None:
        value = manifest()
        media = next(
            item
            for item in value["domain_record_types"]
            if item["record_type_id"] == "cutroom.media.v1"
        )
        properties = media["record_schema"]["properties"]
        marks = properties["marks"]
        self.assertEqual(marks["maxItems"], 32)
        self.assertEqual(sorted(marks["items"]["properties"]), ["in_ms", "label", "out_ms"])
        self.assertFalse(marks["items"]["additionalProperties"])
        self.assertEqual(marks["items"]["properties"]["label"]["maxLength"], 80)
        for key in ("in_ms", "out_ms"):
            self.assertEqual(marks["items"]["properties"][key]["maximum"], 86_400_000)
        self.assertEqual(properties["duration_ms"]["maximum"], 86_400_000)
        for key in ("width", "height"):
            self.assertEqual(properties[key]["maximum"], 16_384)
        self.assertEqual(properties["fingerprint"]["maxLength"], 80)
        self.assertEqual(properties["yield_text"]["maxLength"], 2048)
        self.assertNotIn("path", " ".join(properties))
        self.assertTrue(
            re.fullmatch(r"[\x00-\x7f]*", (ROOT / "plugin.json").read_text(encoding="utf-8"))
        )
        self.assertEqual(value["id"], PLUGIN_ID)


if __name__ == "__main__":
    unittest.main()
