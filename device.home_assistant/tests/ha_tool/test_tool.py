"""The ha_records tool end to end: tool, fake record service, authority, fake HA (design 14.4)."""

from __future__ import annotations

import json
import unittest

from branespace.plugin_api.runtime.domain_records.service_v1 import DomainRecordServiceV1

from ha_runtime.tool import RESULT_BUDGET_BYTES, handle, parse_entity_summary, run
from tests.ha_harness.fake_ha import FakeHomeAssistant
from tests.ha_harness.fixtures import TOKEN, build_home
from tests.ha_harness.support import FakeRecordService, ToolRequest


class ToolTestCase(unittest.TestCase):
    home = staticmethod(build_home)

    def setUp(self) -> None:
        self.fake = FakeHomeAssistant(token=TOKEN, home=self.home())
        self.fake.__enter__()
        self.addCleanup(self.fake.__exit__)
        self.service = FakeRecordService(self.fake)

    def ask(self, request: dict) -> dict:
        response = handle(ToolRequest(json.dumps(request)), self.service)
        self.assertEqual(set(response), {"schema_version", "result_json"})
        self.assertLessEqual(len(response["result_json"].encode()), RESULT_BUDGET_BYTES + 1_024)
        self.assertLessEqual(len(self.service.calls), 64)
        self.assertLessEqual(self.service.largest_reply, 65_536)
        self.assertEqual(self.service.receipt["effect_certainty"], "no_effect")
        result = json.loads(response["result_json"])
        self.assertEqual(
            set(result), {"coverage", "data", "notes", "observed_at", "ok", "operation"}
        )
        self.assertNotIn(TOKEN, response["result_json"])
        return result


class SchemaAndListTests(ToolTestCase):
    def test_schema_lists_the_five_record_types(self) -> None:
        result = self.ask({"operation": "schema"})
        types = {item["record_type_id"] for item in result["data"]["record_types"]}
        self.assertEqual(
            types,
            {"ha.area.v1", "ha.device.v1", "ha.entity.v1", "ha.history_day.v1", "ha.instance.v1"},
        )
        self.assertEqual(self.service.calls, [{"operation": "describe"}])

    def test_list_filters_by_domain_area_and_text(self) -> None:
        lights = self.ask({"operation": "list", "domain": "light"})
        self.assertTrue(lights["ok"] and lights["coverage"]["complete"])
        self.assertEqual(
            [row["entity_id"] for row in lights["data"]["entities"]],
            ["light.bedroom_lamp", "light.kitchen_ceiling", "light.living_room_lamp"],
        )
        kitchen = self.ask({"operation": "list", "area": "kitchen"})
        rows = {row["entity_id"]: row for row in kitchen["data"]["entities"]}
        self.assertEqual(
            set(rows),
            {"light.kitchen_ceiling", "sensor.kitchen_temperature", "switch.coffee_maker"},
        )
        self.assertEqual(rows["light.kitchen_ceiling"]["state"], "on")
        self.assertEqual(rows["light.kitchen_ceiling"]["device"], "Kitchen ceiling")
        self.assertEqual(
            (
                rows["sensor.kitchen_temperature"]["state"],
                rows["sensor.kitchen_temperature"]["unit"],
            ),
            ("21.5", "C"),
        )
        lamp = self.ask({"operation": "list", "query": "LAMP", "domain": "light"})
        self.assertEqual(len(lamp["data"]["entities"]), 2)
        self.assertEqual(lamp["observed_at"], "2026-11-28T12:00:00Z")

    def test_list_marks_partial_coverage_when_the_limit_is_reached(self) -> None:
        result = self.ask({"operation": "list", "limit": 3})
        self.assertEqual(result["data"]["returned"], 3)
        self.assertFalse(result["coverage"]["complete"])
        self.assertIn("partial", " ".join(result["notes"]))

    def test_summaries_parse_exactly_including_empty_states_and_units(self) -> None:
        rows = {
            row["entity_id"]: row
            for row in self.ask({"operation": "list", "limit": 200})["data"]["entities"]
        }
        self.assertEqual(
            (rows["sensor.empty_state"]["state"], rows["sensor.empty_state"]["unit"]), ("", "kWh")
        )
        self.assertEqual(
            (rows["sensor.washer_state"]["state"], rows["sensor.washer_state"]["unit"]),
            ("Idle", ""),
        )
        self.assertEqual(rows["sensor.outdoor_status"]["availability"], "unavailable")
        self.assertIsNone(parse_entity_summary({"label": "x", "summary": "too\nshort"}))

    def test_invalid_requests_make_no_service_call(self) -> None:
        for request in (
            {"operation": "delete"},
            {"operation": "list", "limit": 0},
            {"operation": "list", "domain": "Light Bulbs"},
            {"operation": "get", "entity_ids": []},
            {"operation": "get", "entity_ids": ["not an id"]},
            {"operation": "history", "entity_id": "sensor.x", "dates": ["yesterday"]},
            {"operation": "history", "entity_id": "sensor.x", "dates": ["2026-11-27"] * 8},
            {"operation": "schema", "extra": 1},
        ):
            result = self.ask(request)
            self.assertFalse(result["ok"], request)
        self.assertEqual(self.service.calls, [])
        result = json.loads(handle(ToolRequest("{not json"), self.service)["result_json"])
        self.assertFalse(result["ok"])


class GetAndHistoryTests(ToolTestCase):
    def test_get_reads_documents_with_the_recent_block_for_numeric_entities(self) -> None:
        result = self.ask(
            {
                "operation": "get",
                "entity_ids": ["sensor.bedroom_temperature", "climate.hall", "person.alice"],
            }
        )
        entities = {item["entity_id"]: item for item in result["data"]["entities"]}
        self.assertEqual(set(entities), {"sensor.bedroom_temperature", "climate.hall"})
        self.assertEqual(result["data"]["not_found"], ["person.alice"])
        self.assertEqual(len(entities["sensor.bedroom_temperature"]["recent_24h"]["points"]), 96)
        self.assertNotIn("recent_24h", entities["climate.hall"])
        attributes = {
            pair["name"]: pair["value"] for pair in entities["climate.hall"]["attributes"]
        }
        self.assertEqual(attributes["hvac_action"], "heating")
        for dropped in ("identity_key", "instance_record_id", "digest"):
            self.assertNotIn(dropped, entities["climate.hall"])

    def test_get_of_twenty_entities_stays_inside_the_budgets(self) -> None:
        ids = [
            row["entity_id"]
            for row in self.ask({"operation": "list", "limit": 20})["data"]["entities"]
        ]
        self.service.calls.clear()
        result = self.ask({"operation": "get", "entity_ids": ids})
        self.assertEqual(len(result["data"]["entities"]) + len(result["data"]["not_found"]), 20)
        self.assertLessEqual(len(self.service.calls), 22)

    def test_history_reads_history_day_records_by_computed_id(self) -> None:
        result = self.ask(
            {
                "operation": "history",
                "entity_id": "sensor.bedroom_temperature",
                "dates": ["2026-11-27", "2026-11-28", "2026-11-01"],
            }
        )
        days = {day["date"]: day for day in result["data"]["days"]}
        self.assertEqual(set(days), {"2026-11-27", "2026-11-28"})
        self.assertEqual(days["2026-11-27"]["summary"]["count"], "400")
        self.assertEqual(len(days["2026-11-27"]["points"]), 200)
        self.assertEqual(result["data"]["not_found"], ["2026-11-01"])
        reads = [call for call in self.service.calls if call["operation"] == "read"]
        self.assertEqual(len(reads), 3)
        self.assertTrue(all(call["record_type_id"] == "ha.history_day.v1" for call in reads))

    def test_history_of_a_non_numeric_entity_finds_nothing(self) -> None:
        result = self.ask(
            {"operation": "history", "entity_id": "light.kitchen_ceiling", "dates": ["2026-11-27"]}
        )
        self.assertEqual(
            (result["data"]["days"], result["data"]["not_found"]), ([], ["2026-11-27"])
        )

    def test_unavailable_home_assistant_is_reported_without_its_text(self) -> None:
        self.fake.behavior["states"] = {"status": 500}
        result = self.ask({"operation": "list"})
        self.assertFalse(result["ok"])
        self.assertIn("unavailable", result["notes"][0])


def big_home() -> dict:
    home = build_home()
    home["states"] += [
        {"entity_id": f"sensor.bulk_{index:04d}", "state": str(index), "attributes": {}}
        for index in range(1_200)
    ]
    return home


class BudgetTests(ToolTestCase):
    home = staticmethod(big_home)

    def test_scans_stop_inside_the_call_budget_with_explicit_partial_coverage(self) -> None:
        result = self.ask({"operation": "list", "domain": "light"})
        self.assertFalse(result["coverage"]["complete"])
        self.assertEqual(result["coverage"]["pages"], 32)
        self.assertEqual(result["coverage"]["entities_scanned"], 1_024)
        self.assertLessEqual(result["coverage"]["service_calls"], 64)

    def test_a_service_wrapper_over_the_context_is_what_the_tool_uses(self) -> None:
        result = run(json.dumps({"operation": "schema"}), DomainRecordServiceV1(self.service))
        self.assertTrue(result["ok"])


if __name__ == "__main__":
    unittest.main()
