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


def ui_source(*parts: str) -> str:
    return (ROOT / "ui" / "src").joinpath(*parts).read_text(encoding="utf-8")


def ts_integer(text: str) -> int:
    return int(text.replace("_", ""))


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

    def test_editor_binds_the_project_and_the_timeline_schema_mirrors_the_studio_vocabulary(
        self,
    ) -> None:
        value = manifest()
        self.assertEqual(
            CONTEXTUAL_VIEWS["cutroom.editor.contextual.v1"]["operations"],
            ["read", "propose_update"],
        )
        project = next(
            item
            for item in value["domain_record_types"]
            if item["record_type_id"] == "cutroom.project.v1"
        )
        schema = project["record_schema"]
        self.assertNotIn("timeline", schema["required"])
        # The host forms hide the cut; only the editor's reviewed proposal writes it.
        for item in value["domain_record_presentations"]:
            self.assertNotIn("timeline", [field["name"] for field in item.get("fields", [])])
        timeline = schema["properties"]["timeline"]
        model = ui_source("timeline", "model.ts")
        self.assertEqual(
            timeline["properties"]["schema"]["enum"],
            [re.search(r'export const TIMELINE_SCHEMA = "([^"]+)"', model).group(1)],
        )
        media = timeline["properties"]["media"]["items"]["properties"]
        kinds = re.search(r"export const MEDIA_KINDS: readonly MediaKind\[\] = \[([^\]]+)\]", model)
        self.assertEqual(media["kind"]["enum"], re.findall(r'"(\w+)"', kinds.group(1)))
        effects = ui_source("timeline", "effects.ts")
        clip = timeline["properties"]["clips"]["items"]["properties"]
        effect = clip["effects"]["items"]["properties"]
        catalogue = effects[effects.index("EFFECT_CATALOG") : effects.index("EFFECT_TYPES")]
        self.assertEqual(
            effect["type"]["enum"], re.findall(r"^  (\w+): \{ label:", catalogue, re.M)
        )
        ranges: dict[str, list[int]] = {}
        for key, low, high in re.findall(
            r'key: "(\w+)", label: "[^"]*", min: (-?[\d_]+), max: (-?[\d_]+)', catalogue
        ):
            known = ranges.setdefault(key, [ts_integer(low), ts_integer(high)])
            known[0] = min(known[0], ts_integer(low))
            known[1] = max(known[1], ts_integer(high))
        self.assertEqual(
            {
                name: (item["minimum"], item["maximum"])
                for name, item in effect["params"]["properties"].items()
            },
            {name: tuple(bounds) for name, bounds in ranges.items()},
        )
        labels = effects[effects.index("TRANSITION_LABELS") : effects.index("TRANSITION_TYPES")]
        self.assertEqual(
            clip["transition_in"]["properties"]["type"]["enum"], re.findall(r'(\w+): "', labels)
        )
        keyframes = ui_source("timeline", "keyframes.ts")
        property_ranges = {
            name: (ts_integer(low), ts_integer(high))
            for name, low, high in re.findall(r"(\w+): \[(-?[\d_]+), (-?[\d_]+)\]", keyframes)
        }
        animation = clip["animation"]["properties"]
        self.assertEqual(set(animation), set(property_ranges))
        max_keyframes = int(re.search(r"export const MAX_KEYFRAMES = (\d+)", keyframes).group(1))
        easings = re.search(r"export type Easing = ([^;]+);", keyframes).group(1)
        for name, (low, high) in property_ranges.items():
            self.assertEqual(animation[name]["maxItems"], max_keyframes)
            keyframe = animation[name]["items"]["properties"]
            self.assertEqual(
                (keyframe["value"]["minimum"], keyframe["value"]["maximum"]), (low, high)
            )
            self.assertEqual(keyframe["ease"]["enum"], re.findall(r'"(\w+)"', easings))
            if name.startswith("mask_"):
                static = clip["mask"]["properties"][name.removeprefix("mask_")]
            else:
                static = clip["transform"]["properties"].get(name, clip.get(name))
            self.assertEqual((static["minimum"], static["maximum"]), (low, high), name)

    def test_timeline_schema_limits_match_the_stored_form(self) -> None:
        value = manifest()
        timeline = next(
            item
            for item in value["domain_record_types"]
            if item["record_type_id"] == "cutroom.project.v1"
        )["record_schema"]["properties"]["timeline"]
        storage = ui_source("timeline", "storage.ts")
        line = re.search(r"export const STORAGE_LIMITS = \{([^}]+)\}", storage).group(1)
        limits = {name: ts_integer(text) for name, text in re.findall(r"(\w+): ([\d_]+)", line)}
        media = timeline["properties"]["media"]
        track = timeline["properties"]["tracks"]
        clip = timeline["properties"]["clips"]
        self.assertEqual(media["maxItems"], limits["media"])
        self.assertEqual(track["maxItems"], limits["tracks"])
        self.assertEqual(clip["maxItems"], limits["clips"])
        self.assertEqual(clip["items"]["properties"]["effects"]["maxItems"], limits["effects"])
        self.assertEqual(clip["items"]["properties"]["track"]["maximum"], limits["tracks"] - 1)
        self.assertEqual(media["items"]["properties"]["id"]["maxLength"], limits["id"])
        self.assertEqual(media["items"]["properties"]["name"]["maxLength"], limits["name"])
        self.assertEqual(
            media["items"]["properties"]["fingerprint"]["maxLength"], limits["fingerprint"]
        )
        self.assertEqual(
            media["items"]["properties"]["title"]["properties"]["text"]["maxLength"],
            limits["title_text"],
        )
        self.assertEqual(track["items"]["properties"]["id"]["maxLength"], limits["track_id"])
        self.assertEqual(track["items"]["properties"]["name"]["maxLength"], limits["track_name"])
        for key in ("start_us", "in_us", "out_us", "fade_in_us", "fade_out_us"):
            self.assertEqual(clip["items"]["properties"][key]["maximum"], limits["day_us"])
        for name in ("timeline", "width", "height", "fps_num", "fps_den", "sample_rate"):
            self.assertNotIn("path", name)
        self.assertEqual(
            sorted(timeline["properties"]), ["clips", "media", "schema", "settings", "tracks"]
        )

        # Shapes, masks and mattes: closed objects and enums the TypeScript vocabulary defines.
        effects = ui_source("timeline", "effects.ts")
        shape = media["items"]["properties"]["shape"]["properties"]
        enum_of = lambda name: re.findall(  # noqa: E731
            r'"(\w+)"', re.search(rf"export const {name}[^=]*= \[([^\]]+)\]", effects).group(1)
        )
        self.assertEqual(shape["type"]["enum"], enum_of("SHAPE_TYPES"))
        limits = effects[effects.index("SHAPE_LIMITS") : effects.index("MaskShape")]
        for key, low, high in re.findall(r"(\w+): \[(-?\d+), (-?\d+)\]", limits):
            self.assertEqual(
                (shape[key]["minimum"], shape[key]["maximum"]), (int(low), int(high)), key
            )
        mask = clip["items"]["properties"]["mask"]
        self.assertEqual(mask["properties"]["shape"]["enum"], enum_of("MASK_SHAPES"))
        self.assertEqual(clip["items"]["properties"]["matte"]["enum"], enum_of("MATTE_MODES"))
        self.assertNotIn("mask", clip["items"]["required"])
        self.assertNotIn("matte", clip["items"]["required"])

    def test_project_schema_offers_presets_and_a_custom_frame(self) -> None:
        value = manifest()
        project = next(
            item
            for item in value["domain_record_types"]
            if item["record_type_id"] == "cutroom.project.v1"
        )
        properties = project["record_schema"]["properties"]
        self.assertIn("custom", properties["format"]["enum"])
        for key in ("custom_width", "custom_height"):
            self.assertEqual((properties[key]["minimum"], properties[key]["maximum"]), (16, 8192))
            self.assertNotIn(key, project["record_schema"]["required"])
        forms = {
            (item["domain_record_type_id"], item["operation"]): [
                field["name"] for field in item.get("fields", [])
            ]
            for item in value["domain_record_presentations"]
        }
        for operation in ("create", "update"):
            self.assertIn("custom_width", forms[("cutroom.project.v1", operation)])
            self.assertIn("custom_height", forms[("cutroom.project.v1", operation)])
        config = ui_source("app", "config.ts")
        self.assertIn('export const customFormat = "custom"', config)
        self.assertIn("CUSTOM_SIZE = { minimum: 16, maximum: 8192 }", config)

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
