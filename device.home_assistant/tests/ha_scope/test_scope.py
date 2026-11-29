"""Scope, privacy and sanitization, table-driven over the fixture home (design 14.3)."""

from __future__ import annotations

import json
import unicodedata
import unittest

from ha_runtime.catalog import Catalog
from ha_runtime.client import Home, HomeAssistantClient, Registries
from ha_runtime.records import ENTITY
from ha_runtime.scope import (
    DENIED_DOMAINS,
    FORBIDDEN_ATTRIBUTES,
    attribute_allowed,
    attribute_text,
    clean_text,
    entity_in_scope,
    parse_number,
    project_attributes,
)
from ha_runtime.transport import Deadline, HomeAssistantTransport, parse_base_url
from tests.ha_harness.fake_ha import FakeHomeAssistant
from tests.ha_harness.fixtures import BELL, COMBINING_ACUTE, NOW, RTL_OVERRIDE, TOKEN, build_home

IN_SCOPE = {
    "automation.morning_lights", "binary_sensor.front_door", "binary_sensor.iss", "binary_sensor.motion_hall",
    "climate.bedroom_trv", "climate.hall", "cover.garage_door", "fan.bedroom_fan",
    "humidifier.bedroom", "input_boolean.guest_mode", "input_datetime.alarm",
    "input_number.target_humidity", "input_select.house_mode", "light.bedroom_lamp",
    "light.kitchen_ceiling", "light.living_room_lamp", "light.token_named", "lock.front_door",
    "media_player.living_room_tv", "number.thermostat_offset", "script.goodnight",
    "select.washer_program", "sensor.bedroom_humidity", "sensor.bedroom_temperature",
    "sensor.control_chars", "sensor.empty_name", "sensor.empty_state", "sensor.kitchen_temperature",
    "sensor.legacy_template", "sensor.long_name", "sensor.long_state", "sensor.outdoor_status",
    "sensor.power_meter", "sensor.token_area_sensor", "sensor.token_attribute",
    "sensor.washer_state", "sun.sun", "switch.coffee_maker", "switch.disabled_device_child",
    "switch.token_device_child", "vacuum.robot", "weather.home",
}  # fmt: skip


def catalog(home: dict | None = None) -> Catalog:
    home = home or build_home()
    snapshot = Home(
        observed_seconds=NOW,
        registries=Registries(
            areas=tuple(home["areas"]),
            devices=tuple(home["devices"]),
            entities=tuple(home["entities"]),
        ),
        states=tuple(home["states"]),
        config=home["config"],
    )
    return Catalog(home=snapshot, origin=parse_base_url("http://127.0.0.1:8123"), secret=TOKEN)


class InclusionTests(unittest.TestCase):
    def test_every_fixture_state_lands_on_the_expected_side(self) -> None:
        home = build_home()
        entries = {entry["entity_id"]: entry for entry in home["entities"]}
        self.assertGreaterEqual(len(home["states"]), 60)
        for state in home["states"]:
            with self.subTest(entity_id=state["entity_id"]):
                expected = state["entity_id"] in IN_SCOPE
                self.assertEqual(
                    entity_in_scope(state["entity_id"], entries.get(state["entity_id"])), expected
                )
        self.assertEqual({facts.entity_id for facts in catalog().entities}, IN_SCOPE)

    def test_every_denied_domain_is_excluded_whatever_its_registry_entry(self) -> None:
        for domain in sorted(DENIED_DOMAINS):
            self.assertFalse(entity_in_scope(f"{domain}.anything", None), domain)
        self.assertTrue(entity_in_scope("sensor.anything", None))
        for flags in (
            {"disabled_by": "user"},
            {"hidden_by": "integration"},
            {"entity_category": "config"},
            {"entity_category": "diagnostic"},
        ):
            self.assertFalse(entity_in_scope("sensor.anything", flags), flags)

    def test_devices_only_with_in_scope_entities_and_never_disabled(self) -> None:
        names = {key[0] for key in catalog().keys("ha.device.v1")}
        self.assertEqual(
            names, {"Bedside", "Hall thermostat", "Kitchen ceiling", "Living room TV", "Plug"}
        )

    def test_two_thousand_entity_cap_is_counted_in_the_instance(self) -> None:
        home = build_home()
        home["states"] += [
            {"entity_id": f"sensor.bulk_{index:04d}", "state": "1", "attributes": {}}
            for index in range(2_100)
        ]
        value = catalog(home)
        self.assertEqual(len(value.entities), 2_000)
        document = value.document("ha.instance.v1", ("instance",))
        self.assertEqual(document["capped_entity_count"], len(IN_SCOPE) + 2_100 - 2_000)


class AttributeTests(unittest.TestCase):
    def test_only_allow_listed_attributes_survive_and_forbidden_names_never_do(self) -> None:
        value = catalog()
        for facts in value.entities:
            document = value.document(ENTITY, (facts.entity_id,))
            if document is None:
                continue
            names = [pair["name"] for pair in document["attributes"]]
            self.assertLessEqual(len(names), 24)
            for name in names:
                self.assertTrue(attribute_allowed(name, facts.domain), (facts.entity_id, name))
                self.assertNotIn(name, FORBIDDEN_ATTRIBUTES)
        text = json.dumps([value.document(ENTITY, (f.entity_id,)) for f in value.entities])
        for leaked in (
            "latitude",
            "entity_picture",
            "access_token",
            "media_title",
            "A private show",
            "forecast",
            "attribution",
            "hvac_modes",
            "elevation",
            "supported_features",
            "192.168.1",
            "nabu.casa",
            "SN-0001",
            "aa:bb:cc",
            "user-1",
            "01JFAKECONTEXT",
        ):
            self.assertNotIn(leaked, text)

    def test_attribute_values_are_bounded_text(self) -> None:
        self.assertEqual(attribute_text(["eco", "quick", None]), "eco, quick")
        self.assertEqual(attribute_text(True), "true")
        self.assertEqual(attribute_text(0.25), "0.25")
        self.assertEqual(attribute_text(float("nan")), "")
        self.assertEqual(attribute_text({"nested": 1}), "")
        self.assertEqual(attribute_text([{"x": 1}]), "")
        self.assertEqual(len(attribute_text("v" * 999).encode()), 256)
        self.assertEqual(
            project_attributes(
                "light", {"brightness": 204, "entity_picture": "/x", "color_mode": None}
            ),
            [{"name": "brightness", "value": "204"}],
        )
        for name in ("entity_picture", "stream_url", "my_token_field", "latitude"):
            self.assertFalse(attribute_allowed(name, "sensor"))


class SanitizationTests(unittest.TestCase):
    def test_text_is_nfc_printable_and_byte_bounded(self) -> None:
        self.assertEqual(clean_text("Bad" + BELL + "name" + RTL_OVERRIDE, 160), "Badname")
        composed = clean_text("Cafe" + COMBINING_ACUTE, 160)
        self.assertEqual(composed, unicodedata.normalize("NFC", "Cafe" + COMBINING_ACUTE))
        self.assertEqual(len(composed), 4)
        self.assertEqual(len(clean_text("N" * 300, 160).encode()), 160)
        self.assertEqual(clean_text(chr(0xE9) * 100, 5), chr(0xE9) * 2)
        self.assertEqual(clean_text(None, 10), "")
        self.assertEqual(clean_text(chr(0xD800) + "x", 10), "x")

    def test_documents_hold_sanitized_names_states_and_fallbacks(self) -> None:
        value = catalog()
        control = value.document(ENTITY, ("sensor.control_chars",))
        self.assertEqual(control["state"], "ok")
        self.assertTrue(all(character.isprintable() for character in control["name"]))
        self.assertEqual(control["name"], unicodedata.normalize("NFC", control["name"]))
        self.assertEqual(len(value.document(ENTITY, ("sensor.long_name",))["name"].encode()), 160)
        self.assertEqual(
            value.document(ENTITY, ("sensor.empty_name",))["name"], "sensor.empty_name"
        )
        self.assertEqual(len(value.document(ENTITY, ("sensor.long_state",))["state"].encode()), 255)
        lock = value.document(ENTITY, ("lock.front_door",))
        self.assertEqual((lock["name"], lock["area_name"]), ("Front door lock", "Hall"))
        orphan = value.document(ENTITY, ("switch.disabled_device_child",))
        self.assertNotIn("device_name", orphan)
        self.assertNotIn("device_record_id", orphan)

    def test_numbers_parse_strictly(self) -> None:
        for text, expected in (("21.5", 21.5), ("-3", -3.0), ("1e3", 1000.0), (".5", 0.5)):
            self.assertEqual(parse_number(text), expected)
        for text in ("unavailable", "", "nan", "inf", "1,5", "0x10", " 1", "1 ", "--1"):
            self.assertIsNone(parse_number(text), text)

    def test_instance_reads_only_four_config_fields(self) -> None:
        document = catalog().document("ha.instance.v1", ("instance",))
        self.assertEqual(document["name"], "Fixture Home")
        self.assertNotIn("52.1", json.dumps(document))
        self.assertNotIn("config", json.dumps(document))


class HistoryStripTests(unittest.TestCase):
    def test_climate_history_rows_keep_only_time_and_state(self) -> None:
        with FakeHomeAssistant(token=TOKEN, home=build_home()) as fake:
            transport = HomeAssistantTransport(
                origin=parse_base_url(fake.base_url), token=TOKEN, deadline=Deadline(10)
            )
            rows = HomeAssistantClient(transport).history(
                "climate.hall", start_seconds=NOW - 86_400, end_seconds=NOW
            )
            query = fake.requests[-1]["query"]
        self.assertEqual(rows, [(float(NOW - 3_600), "heat")])
        self.assertEqual(
            set(query), {"end_time", "filter_entity_id", "minimal_response", "no_attributes"}
        )


if __name__ == "__main__":
    unittest.main()
