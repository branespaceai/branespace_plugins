"""The external authority against the fake Home Assistant on loopback (design 14.2)."""

from __future__ import annotations

import copy
import json
import unittest
import uuid

from ha_runtime.records import (
    AREA,
    DEVICE,
    ENTITY,
    HISTORY_DAY,
    INSTANCE,
    history_day_key,
    instance_record_id,
    record_id,
)
from ha_runtime.transport import parse_base_url
from tests.ha_harness.fake_ha import FakeHomeAssistant
from tests.ha_harness.fixtures import LATEST_MODIFIED, MODIFIED, NOW, TOKEN, build_home, iso
from tests.ha_harness.support import (
    call,
    documents,
    handler_call,
    request,
)


class AuthorityTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.fake = FakeHomeAssistant(token=TOKEN, home=build_home())
        self.fake.__enter__()
        self.addCleanup(self.fake.__exit__)

    def query_all(self, record_type_id: str, limit: int = 50) -> list[dict]:
        rows, cursor = [], None
        while True:
            fields = {"limit": limit} | ({"cursor": cursor} if cursor else {})
            page = call(self.fake, request("query", record_type_id, **fields))
            rows += page["records"]
            cursor = page.get("cursor")
            if not cursor:
                return rows

    def entity_row(self, entity_id: str) -> dict:
        for row in self.query_all(ENTITY):
            if json.loads(row["document_json"])["entity_id"] == entity_id:
                return row
        raise AssertionError(entity_id)

    def read(self, record_type_id: str, identifier: str) -> dict:
        return call(self.fake, request("read", record_type_id, record_id=identifier))

    def instance_id(self) -> str:
        return instance_record_id(parse_base_url(self.fake.base_url).identity)


class QueryTests(AuthorityTestCase):
    def test_pages_cover_every_record_once_in_entity_id_order(self) -> None:
        whole = call(self.fake, request("query", ENTITY, limit=50))
        self.assertFalse(whole["truncated"])
        paged = self.query_all(ENTITY, limit=7)
        self.assertEqual(
            [row["record_id"] for row in paged], [r["record_id"] for r in whole["records"]]
        )
        ids = [json.loads(row["document_json"])["entity_id"] for row in paged]
        self.assertEqual(ids, sorted(ids))

    def test_cursor_pins_the_corpus_revision_and_fails_closed_on_configuration_change(self) -> None:
        page = call(self.fake, request("query", ENTITY, limit=5))
        self.assertTrue(page["truncated"])
        self.assertEqual(page["corpus_revision"], int(LATEST_MODIFIED))
        self.assertLessEqual(len(page["cursor"]), 4_096)
        follow = call(self.fake, request("query", ENTITY, limit=5, cursor=page["cursor"]))
        self.assertEqual(follow["corpus_revision"], page["corpus_revision"])
        self.fake.home["areas"][0]["modified_at"] = LATEST_MODIFIED + 100
        failure = handler_call(
            self.fake.base_url, request("query", ENTITY, limit=5, cursor=page["cursor"])
        )
        self.assertEqual(failure.code.value, "provider_unavailable")

    def test_cursor_for_another_type_or_forged_is_rejected(self) -> None:
        page = call(self.fake, request("query", ENTITY, limit=5))
        for cursor in (page["cursor"], "hac1.bm90LWpzb24", "forged"):
            failure = handler_call(
                self.fake.base_url, request("query", AREA, limit=5, cursor=cursor)
            )
            self.assertEqual(failure.code.value, "request_rejected")

    def test_areas_and_devices_by_name_instance_one_row_history_days_empty(self) -> None:
        areas = [json.loads(row["document_json"])["name"] for row in self.query_all(AREA)]
        self.assertEqual(areas, ["Bedroom", "Garage", "Hall", "Kitchen", "Living Room"])
        devices = [json.loads(row["document_json"])["name"] for row in self.query_all(DEVICE)]
        self.assertEqual(
            devices, ["Bedside", "Hall thermostat", "Kitchen ceiling", "Living room TV"]
        )
        instance = call(self.fake, request("query", INSTANCE, limit=50))
        self.assertEqual(len(instance["records"]), 1)
        days = call(self.fake, request("query", HISTORY_DAY, limit=50))
        self.assertEqual((days["records"], days["truncated"]), ([], False))
        self.assertEqual(self.fake.paths()[-1], "/api/websocket")

    def test_query_and_snapshot_documents_omit_the_recent_block(self) -> None:
        for document in documents(call(self.fake, request("query", ENTITY, limit=50))):
            self.assertNotIn("recent_24h", document)
        for document in documents(call(self.fake, request("semantic_snapshot", limit=257))):
            self.assertNotIn("recent_24h", document)
        self.assertNotIn("/api/history/period", "".join(self.fake.paths()))


class ReadTests(AuthorityTestCase):
    def test_every_type_reads_by_id_and_unknown_ids_are_not_found(self) -> None:
        for record_type_id in (ENTITY, AREA, DEVICE, INSTANCE):
            row = self.query_all(record_type_id)[0]
            found = self.read(record_type_id, row["record_id"])
            self.assertTrue(found["found"])
            self.assertEqual(found["record"]["record_id"], row["record_id"])
            self.assertEqual(found["record"]["revision"], row["revision"])
            self.assertEqual(found["record"]["version_brane_id"], row["version_brane_id"])
            missing = self.read(record_type_id, str(uuid.uuid4()))
            self.assertEqual((missing["found"], "record" in missing), (False, False))

    def test_id_inversion_matches_the_published_identity_formula(self) -> None:
        instance = self.instance_id()
        self.assertEqual(self.query_all(INSTANCE)[0]["record_id"], instance)
        area = self.read(AREA, record_id(instance, AREA, "kitchen"))
        self.assertEqual(json.loads(area["record"]["document_json"])["name"], "Kitchen")
        device = self.read(DEVICE, record_id(instance, DEVICE, "dev_thermostat"))
        self.assertEqual(json.loads(device["record"]["document_json"])["name"], "Hall thermostat")
        registered = self.read(ENTITY, record_id(instance, ENTITY, f"{9:032x}"))
        self.assertEqual(
            json.loads(registered["record"]["document_json"])["entity_id"], "climate.hall"
        )
        legacy = self.read(ENTITY, record_id(instance, ENTITY, "sensor.legacy_template"))
        self.assertTrue(legacy["found"])

    def test_out_of_scope_entities_are_unreadable_whatever_id_is_supplied(self) -> None:
        instance = self.instance_id()
        entries = {e["entity_id"]: e["id"] for e in self.fake.home["entities"]}
        for entity_id in (
            "person.alice",
            "device_tracker.alice_phone",
            "switch.hidden_switch",
            "sensor.config_entity",
            "sensor.alice_phone_battery",
            "camera.porch",
        ):
            for key in (entries.get(entity_id, entity_id), entity_id):
                result = self.read(ENTITY, record_id(instance, ENTITY, key))
                self.assertFalse(result["found"], entity_id)
        self.assertNotIn("/api/history/period", "".join(self.fake.paths()))

    def test_recent_block_only_on_reads_of_numeric_entities(self) -> None:
        numeric = self.read(ENTITY, self.entity_row("sensor.bedroom_temperature")["record_id"])
        block = json.loads(numeric["record"]["document_json"])["recent_24h"]
        self.assertEqual(len(block["points"]), 96)
        self.assertTrue(block["truncated"])
        self.assertEqual(block["unit"], "C")
        self.assertEqual(block["summary"]["count"], "300")
        self.assertEqual((block["summary"]["min"], block["summary"]["max"]), ("18.00", "19.50"))
        self.assertTrue(all(len(point) == 2 for point in block["points"]))
        before = len(self.fake.requests)
        plain = self.read(ENTITY, self.entity_row("light.kitchen_ceiling")["record_id"])
        self.assertNotIn("recent_24h", json.loads(plain["record"]["document_json"]))
        self.assertNotIn("/api/history/period", "".join(self.fake.paths()[before:]))

    def test_history_rows_are_reduced_to_time_and_state(self) -> None:
        result = self.read(ENTITY, self.entity_row("sensor.kitchen_temperature")["record_id"])
        block = json.loads(result["record"]["document_json"])["recent_24h"]
        self.assertEqual(block["summary"]["count"], "24")
        self.assertEqual(set(block), {"points", "summary", "truncated", "unit"})
        for point in block["points"]:
            self.assertEqual([type(part) for part in point], [str, str])
        power = self.read(ENTITY, self.entity_row("sensor.power_meter")["record_id"])
        points = json.loads(power["record"]["document_json"])["recent_24h"]["points"]
        self.assertEqual([state for _time, state in points], ["1200.5", "1600"])

    def test_history_failure_keeps_the_live_state_without_a_chart(self) -> None:
        self.fake.behavior["history"] = {"status": 404}
        result = self.read(ENTITY, self.entity_row("sensor.kitchen_temperature")["record_id"])
        document = json.loads(result["record"]["document_json"])
        self.assertEqual(document["state"], "21.5")
        self.assertNotIn("recent_24h", document)

    def test_history_days_for_numeric_entities_over_the_last_seven_utc_dates(self) -> None:
        instance = self.instance_id()
        key = f"{6:032x}"
        day = self.read(
            HISTORY_DAY, record_id(instance, HISTORY_DAY, history_day_key(key, "2026-11-27"))
        )
        self.assertTrue(day["found"])
        document = json.loads(day["record"]["document_json"])
        self.assertEqual(
            (document["entity_id"], document["date"]), ("sensor.bedroom_temperature", "2026-11-27")
        )
        self.assertEqual(len(document["points"]), 200)
        self.assertTrue(document["truncated"])
        self.assertEqual(document["summary"]["count"], "400")
        self.assertEqual(day["record"]["revision"], 1)
        for date in ("2026-11-20", "2026-11-29"):
            outside = self.read(
                HISTORY_DAY, record_id(instance, HISTORY_DAY, history_day_key(key, date))
            )
            self.assertFalse(outside["found"], date)
        light = self.read(
            HISTORY_DAY,
            record_id(instance, HISTORY_DAY, history_day_key(f"{1:032x}", "2026-11-27")),
        )
        self.assertFalse(light["found"])


class RevisionTests(AuthorityTestCase):
    def test_revisions_carry_configuration_not_readings(self) -> None:
        row = self.entity_row("sensor.kitchen_temperature")
        self.assertEqual(row["revision"], int(MODIFIED))
        self.assertEqual(row["created_sequence"], 1_727_000_000)
        self.assertEqual(row["changed_sequence"], int(MODIFIED))
        self.fake.home["states"][4]["state"] = "23.0"
        changed = self.entity_row("sensor.kitchen_temperature")
        self.assertEqual(
            (changed["revision"], changed["version_brane_id"]),
            (row["revision"], row["version_brane_id"]),
        )
        self.assertNotEqual(changed["content_digest"], row["content_digest"])
        for entry in self.fake.home["entities"]:
            if entry["entity_id"] == "sensor.kitchen_temperature":
                entry["modified_at"] = MODIFIED + 50
        configured = self.entity_row("sensor.kitchen_temperature")
        self.assertEqual(configured["revision"], int(MODIFIED) + 50)
        self.assertNotEqual(configured["version_brane_id"], row["version_brane_id"])
        self.assertEqual(configured["record_id"], row["record_id"])

    def test_records_without_registry_timestamps_use_revision_one(self) -> None:
        for entity_id in ("sensor.legacy_template", "sensor.power_meter"):
            row = self.entity_row(entity_id)
            self.assertEqual(
                (row["revision"], row["created_sequence"], row["changed_sequence"]), (1, 1, 1)
            )
        legacy = json.loads(self.entity_row("sensor.legacy_template")["document_json"])
        self.assertEqual(legacy["identity_key"], "sensor.legacy_template")
        self.assertNotIn("registry_id", legacy)
        instance = self.query_all(INSTANCE)[0]
        self.assertEqual(instance["created_at"], "2026-11-28T12:00:00Z")
        self.assertEqual(instance["revision"], 1)

    def test_entity_ids_survive_renames_because_registry_ids_key_them(self) -> None:
        before = self.entity_row("climate.hall")["record_id"]
        home = copy.deepcopy(self.fake.home)
        for item in home["states"]:
            if item["entity_id"] == "climate.hall":
                item["entity_id"] = "climate.hallway"
        for entry in home["entities"]:
            if entry["entity_id"] == "climate.hall":
                entry["entity_id"] = "climate.hallway"
        self.fake.home = home
        self.assertEqual(self.entity_row("climate.hallway")["record_id"], before)

    def test_unnamed_entity_with_a_long_id_gets_a_bounded_name(self) -> None:
        # Home Assistant allows 255-character ids; the record schemas cap a name at 160.
        long_id = "sensor." + "garage_door_battery_" * 10
        home = copy.deepcopy(self.fake.home)
        home["states"].append(
            {
                "entity_id": long_id,
                "state": "87",
                "attributes": {"unit_of_measurement": "%"},
                "last_changed": iso(NOW - 60),
                "last_updated": iso(NOW - 60),
                "last_reported": iso(NOW - 60),
                "context": {"id": "01J", "parent_id": None, "user_id": None},
            }
        )
        self.fake.home = home
        document = json.loads(self.entity_row(long_id)["document_json"])
        self.assertEqual((document["entity_id"], document["name"]), (long_id, long_id[:160]))
        snapshot = call(self.fake, request("semantic_snapshot", limit=257))
        ids = [json.loads(row["document_json"]).get("entity_id") for row in snapshot["records"]]
        self.assertIn(long_id, ids)

    def test_unnamed_area_with_a_long_id_gets_a_bounded_name(self) -> None:
        # Area keys may hold 255 bytes; the record schemas cap a name at 160, also as the
        # area_name of a device or entity in that area.
        long_area = "garage_annex_" * 15
        home = copy.deepcopy(self.fake.home)
        home["areas"].append({**home["areas"][0], "area_id": long_area, "name": ""})
        for device in home["devices"]:
            if device["id"] == "dev_kitchen_light":
                device["area_id"] = long_area
        for entry in home["entities"]:
            if entry["entity_id"] == "switch.coffee_maker":
                entry["area_id"] = long_area
        self.fake.home = home
        names = {
            document["identity_key"]: document["name"]
            for document in (json.loads(row["document_json"]) for row in self.query_all(AREA))
        }
        self.assertEqual(names[long_area], long_area[:160])
        devices = {
            document["identity_key"]: document.get("area_name")
            for document in (json.loads(row["document_json"]) for row in self.query_all(DEVICE))
        }
        self.assertEqual(devices["dev_kitchen_light"], long_area[:160])
        for entity_id in ("switch.coffee_maker", "light.kitchen_ceiling"):
            document = json.loads(self.entity_row(entity_id)["document_json"])
            self.assertEqual(document["area_name"], long_area[:160])
        snapshot = call(self.fake, request("semantic_snapshot", limit=257))
        self.assertIn(long_area[:160], [document.get("name") for document in documents(snapshot)])


class SnapshotInspectionAndWriteTests(AuthorityTestCase):
    def test_snapshot_offers_instance_areas_devices_then_recent_entities(self) -> None:
        snapshot = call(self.fake, request("semantic_snapshot", limit=257))
        kinds = [row["record_type_id"] for row in snapshot["records"]]
        self.assertEqual(kinds[0], INSTANCE)
        self.assertEqual(kinds[1:6], [AREA] * 5)
        self.assertEqual(kinds[6:10], [DEVICE] * 4)
        entity_docs = [json.loads(r["document_json"]) for r in snapshot["records"][10:]]
        self.assertEqual(entity_docs[0]["entity_id"], "sensor.power_meter")
        self.assertFalse(snapshot["truncated"])
        small = call(self.fake, request("semantic_snapshot", limit=3))
        self.assertEqual((len(small["records"]), small["truncated"]), (3, True))

    def test_inspection_always_answers_missing(self) -> None:
        action = str(uuid.uuid4())
        result = call(
            self.fake,
            request("inspect_action", action_id=action, request_digest="sha256:" + "b" * 64),
        )
        self.assertEqual(result["inspection_state"], "missing")
        self.assertEqual(result["action_id"], action)

    def test_mutations_are_refused_before_any_request(self) -> None:
        document = json.dumps({"name": "x"}, separators=(",", ":"))
        base = {"action_id": str(uuid.uuid4()), "request_digest": "sha256:" + "c" * 64}
        for operation, fields in (
            ("create", {"document_json": document}),
            (
                "replace",
                {"document_json": document, "record_id": str(uuid.uuid4()), "expected_revision": 1},
            ),
            ("tombstone", {"record_id": str(uuid.uuid4()), "expected_revision": 1}),
        ):
            failure = handler_call(self.fake.base_url, request(operation, AREA, **base, **fields))
            self.assertEqual(failure.code.value, "request_rejected", operation)
        self.assertEqual(self.fake.requests, [])

    def test_no_call_exceeds_seven_requests(self) -> None:
        for payload in (
            request("semantic_snapshot", limit=257),
            request("query", INSTANCE, limit=1),
            request("read", ENTITY, record_id=self.entity_row("sensor.power_meter")["record_id"]),
        ):
            before = len(self.fake.requests)
            call(self.fake, payload)
            self.assertLessEqual(len(self.fake.requests) - before, 4)


class TokenScanTests(AuthorityTestCase):
    def test_records_containing_the_token_never_reach_any_response(self) -> None:
        responses = [
            call(self.fake, request("semantic_snapshot", limit=257)),
            *(call(self.fake, request("query", t, limit=50)) for t in (ENTITY, AREA, DEVICE)),
        ]
        for response in responses:
            self.assertNotIn(TOKEN, json.dumps(response))
        entity_ids = {d["entity_id"] for d in documents(responses[1])}
        for withheld in ("light.token_named", "sensor.token_attribute", "sensor.token_area_sensor"):
            self.assertNotIn(withheld, entity_ids)
        self.assertIn("switch.token_device_child", entity_ids)
        self.assertNotIn("Den", json.dumps(documents(responses[2])))
        self.assertNotIn("Plug", [d["name"] for d in documents(responses[3])])
        instance = documents(call(self.fake, request("query", INSTANCE, limit=1)))[0]
        self.assertEqual(instance["withheld_record_count"], 5)

    def test_withheld_records_are_unreadable_by_id(self) -> None:
        instance = self.instance_id()
        for record_type_id, key in ((AREA, "token_place"), (DEVICE, "dev_token")):
            result = self.read(record_type_id, record_id(instance, record_type_id, key))
            self.assertFalse(result["found"])
        name = next(
            e["id"] for e in self.fake.home["entities"] if e["entity_id"] == "light.token_named"
        )
        self.assertFalse(self.read(ENTITY, record_id(instance, ENTITY, name))["found"])


if __name__ == "__main__":
    unittest.main()
