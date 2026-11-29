"""A synthetic home of about sixty entity states for the fake Home Assistant.

It mixes in-scope entities with every denied domain, hidden, categorized and
disabled cases, entities without registry entries, hostile text, and records
whose names, places or values contain the fixture token.
"""

from __future__ import annotations

import copy
from datetime import UTC, datetime
from typing import Any

TOKEN = "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.ZmFrZS1ob21lLWFzc2lzdGFudA.fixture-signature-0123"
NOW = int(datetime(2026, 11, 28, 12, 0, tzinfo=UTC).timestamp())
HOUR = 3_600
DAY = 24 * HOUR
CREATED = 1_727_000_000.25
MODIFIED = 1_760_000_000.75
LATEST_MODIFIED = 1_761_000_000.5
BELL = chr(7)
RTL_OVERRIDE = chr(0x202E)
COMBINING_ACUTE = chr(0x301)


def iso(seconds: float) -> str:
    return datetime.fromtimestamp(seconds, UTC).isoformat()


def _state(entity_id: str, state: str, attributes: dict[str, Any] | None = None, age: int = 600):
    changed = NOW - age
    return {
        "entity_id": entity_id,
        "state": state,
        "attributes": attributes or {},
        "last_changed": iso(changed),
        "last_reported": iso(changed),
        "last_updated": iso(changed),
        "context": {"id": "01JFAKECONTEXT", "parent_id": None, "user_id": "user-1"},
    }


def _entry(index: int, entity_id: str, **values: Any) -> dict[str, Any]:
    entry = {
        "area_id": None,
        "categories": {},
        "config_entry_id": "config-entry",
        "created_at": CREATED,
        "device_id": None,
        "disabled_by": None,
        "entity_category": None,
        "entity_id": entity_id,
        "has_entity_name": False,
        "hidden_by": None,
        "icon": None,
        "id": f"{index:032x}",
        "labels": [],
        "modified_at": MODIFIED,
        "name": None,
        "options": {},
        "original_name": None,
        "platform": "demo",
        "translation_key": None,
        "unique_id": f"unique-{index}",
    }
    entry.update(values)
    return entry


def _area(area_id: str, name: str, floor_id: str | None = None, modified: float = MODIFIED):
    return {
        "aliases": [],
        "area_id": area_id,
        "created_at": CREATED,
        "floor_id": floor_id,
        "humidity_entity_id": None,
        "icon": None,
        "labels": [],
        "modified_at": modified,
        "name": name,
        "picture": None,
        "temperature_entity_id": None,
    }


def _device(device_id: str, name: str, area_id: str | None, **values: Any) -> dict[str, Any]:
    device = {
        "area_id": area_id,
        "config_entries": ["config-entry"],
        "configuration_url": "http://192.168.1.20/setup",
        "connections": [["mac", "aa:bb:cc:dd:ee:ff"]],
        "created_at": CREATED,
        "disabled_by": None,
        "entry_type": None,
        "hw_version": None,
        "id": device_id,
        "identifiers": [["demo", device_id]],
        "labels": [],
        "manufacturer": "Demo Works",
        "model": "Model 1",
        "modified_at": MODIFIED,
        "name": name,
        "name_by_user": None,
        "serial_number": "SN-0001",
        "sw_version": "1.0",
        "via_device_id": None,
    }
    device.update(values)
    return device


def build_home() -> dict[str, Any]:
    areas = [
        _area("kitchen", "Kitchen", "ground"),
        _area("living_room", "Living Room", "ground"),
        _area("bedroom", "Bedroom", "first", modified=LATEST_MODIFIED),
        _area("hall", "Hall"),
        _area("garage", "Garage"),
        _area("token_place", "Den " + TOKEN),
    ]
    devices = [
        _device("dev_kitchen_light", "Kitchen ceiling", "kitchen", manufacturer="Signify"),
        _device("dev_thermostat", "Hall thermostat", "hall", manufacturer="Ecobee"),
        _device("dev_bedroom_sensor", "Bedroom sensor", "bedroom", name_by_user="Bedside"),
        _device("dev_phone", "Alice phone", None, manufacturer="Apple"),
        _device("dev_token", "Plug", "garage", manufacturer="Maker " + TOKEN),
        _device("dev_disabled", "Old plug", "garage", disabled_by="user"),
        _device("dev_tv", "Living room TV", "living_room", model="TV 55"),
    ]
    picture = "/api/media_player_proxy/media_player.living_room_tv?token=abc"
    states = [
        _state(
            "light.kitchen_ceiling",
            "on",
            {
                "friendly_name": "Kitchen ceiling",
                "brightness": 204,
                "color_mode": "color_temp",
                "supported_features": 44,
                "entity_picture": "/api/image/light",
            },
            age=120,
        ),
        _state("light.living_room_lamp", "off", {"friendly_name": "Living room lamp"}),
        _state("light.bedroom_lamp", "on", {"friendly_name": "Bedroom lamp"}, age=60),
        _state("switch.coffee_maker", "off", {"friendly_name": "Coffee maker"}),
        _state(
            "sensor.kitchen_temperature",
            "21.5",
            {
                "friendly_name": "Kitchen temperature",
                "unit_of_measurement": "C",
                "device_class": "temperature",
                "state_class": "measurement",
            },
            age=30,
        ),
        _state(
            "sensor.bedroom_temperature",
            "19.25",
            {
                "friendly_name": "Bedroom temperature",
                "unit_of_measurement": "C",
                "device_class": "temperature",
                "state_class": "measurement",
            },
            age=10,
        ),
        _state(
            "sensor.bedroom_humidity",
            "48",
            {"friendly_name": "Bedroom humidity", "unit_of_measurement": "%"},
        ),
        _state(
            "sensor.power_meter",
            "1534.2",
            {"friendly_name": "Power", "unit_of_measurement": "W", "state_class": "measurement"},
            age=5,
        ),
        _state("sensor.outdoor_status", "unavailable", {"friendly_name": "Outdoor"}),
        _state("sensor.washer_state", "Idle", {"friendly_name": "Washer"}),
        _state("binary_sensor.front_door", "off", {"device_class": "door"}),
        _state("binary_sensor.motion_hall", "on", {"device_class": "motion"}),
        _state(
            "binary_sensor.iss",
            "off",
            {"latitude": 51.5, "longitude": -0.1, "people_in_space": 7},
        ),
        _state(
            "climate.hall",
            "heat",
            {
                "friendly_name": "Hall thermostat",
                "current_temperature": 20.5,
                "temperature": 21,
                "hvac_action": "heating",
                "preset_mode": "home",
                "hvac_modes": ["off", "heat"],
            },
        ),
        _state("cover.garage_door", "closed", {"current_position": 0}),
        _state("fan.bedroom_fan", "on", {"percentage": 33, "preset_modes": None}),
        _state(
            "media_player.living_room_tv",
            "playing",
            {
                "friendly_name": "Living room TV",
                "source": "HDMI 1",
                "volume_level": 0.25,
                "media_title": "A private show",
                "entity_picture": picture,
                "access_token": "abc",
            },
        ),
        _state("vacuum.robot", "docked", {"battery_level": 100}),
        _state("humidifier.bedroom", "on", {"humidity": 45, "current_humidity": 50}),
        _state(
            "weather.home",
            "sunny",
            {
                "temperature": 7.0,
                "humidity": 80,
                "temperature_unit": "C",
                "forecast": [{"condition": "rainy"}],
                "attribution": "Data from a weather service",
            },
        ),
        _state(
            "automation.morning_lights",
            "on",
            {"last_triggered": iso(NOW - DAY), "mode": "single", "id": "1700000000"},
        ),
        _state("script.goodnight", "off", {"last_triggered": None, "mode": "single"}),
        _state(
            "sun.sun",
            "above_horizon",
            {"next_rising": iso(NOW + 10 * HOUR), "elevation": 12.3, "azimuth": 180.1},
        ),
        _state("number.thermostat_offset", "0.5", {"min": -5, "max": 5, "step": 0.5}),
        _state("select.washer_program", "eco", {"options": ["eco", "quick", "cotton"]}),
        _state("input_number.target_humidity", "45", {"min": 30, "max": 60, "step": 1}),
        _state("input_select.house_mode", "home", {"options": ["home", "away"]}),
        _state("input_boolean.guest_mode", "off"),
        _state("input_datetime.alarm", "07:00:00", {"has_date": False, "has_time": True}),
        _state("lock.front_door", "locked"),
        _state("person.alice", "home", {"latitude": 52.1, "longitude": 4.3}),
        _state(
            "device_tracker.alice_phone",
            "home",
            {"latitude": 52.1, "longitude": 4.3, "gps_accuracy": 5, "source_type": "gps"},
        ),
        _state("zone.home", "1", {"latitude": 52.1, "longitude": 4.3, "radius": 100}),
        _state("camera.porch", "idle", {"access_token": "camera-token", "entity_picture": "x"}),
        _state("image.doorbell", "2026-11-28T11:00:00+00:00", {"access_token": "image-token"}),
        _state("calendar.family", "off", {"message": "Dentist appointment"}),
        _state("conversation.home_assistant", "unknown"),
        _state("persistent_notification.config", "notifying", {"message": "Hello"}),
        _state("notify.mobile_app_alice", "unknown"),
        _state("tts.speech", "unknown"),
        _state("stt.speech", "unknown"),
        _state("tag.front_door_card", "unknown", {"last_scanned_by_device_id": "x"}),
        _state("text.note", "remember the code 1234"),
        _state("input_text.wifi_password", "hunter2", {"mode": "password"}),
        _state("update.core", "off", {"release_summary": "Release notes"}),
        _state("assist_satellite.kitchen", "idle"),
        _state("geo_location.quake", "120", {"latitude": 1, "longitude": 2}),
        _state("sensor.alice_phone_battery", "88", {"unit_of_measurement": "%"}),
        _state("switch.hidden_switch", "off"),
        _state("sensor.config_entity", "on"),
        _state("sensor.legacy_template", "3", {"friendly_name": "Legacy template"}),
        _state("light.token_named", "on", {"friendly_name": "Lamp " + TOKEN}),
        _state("sensor.token_attribute", "1", {"unit_of_measurement": "u" + TOKEN}),
        _state("sensor.token_area_sensor", "2", {"friendly_name": "Den sensor"}),
        _state("switch.token_device_child", "on", {"friendly_name": "Garage plug"}),
        _state(
            "sensor.control_chars",
            "ok" + BELL,
            {"friendly_name": "Bad" + BELL + "name" + RTL_OVERRIDE + " Cafe" + COMBINING_ACUTE},
        ),
        _state("sensor.long_name", "1", {"friendly_name": "N" * 300}),
        _state("sensor.empty_name", "4", {"friendly_name": ""}),
        _state("switch.disabled_device_child", "off", {"friendly_name": "Old plug switch"}),
        _state("sensor.empty_state", "", {"friendly_name": "Empty", "unit_of_measurement": "kWh"}),
        _state("sensor.long_state", "x" * 300, {"friendly_name": "Long state"}),
        _state("climate.bedroom_trv", "heat", {"friendly_name": "Bedroom TRV", "temperature": 18}),
    ]
    registry = [
        ("light.kitchen_ceiling", {"device_id": "dev_kitchen_light"}),
        ("light.living_room_lamp", {"area_id": "living_room"}),
        ("light.bedroom_lamp", {"device_id": "dev_bedroom_sensor"}),
        ("switch.coffee_maker", {"area_id": "kitchen"}),
        ("sensor.kitchen_temperature", {"area_id": "kitchen", "platform": "zha"}),
        ("sensor.bedroom_temperature", {"device_id": "dev_bedroom_sensor"}),
        ("sensor.bedroom_humidity", {"device_id": "dev_bedroom_sensor"}),
        ("sensor.power_meter", {"created_at": 0.0, "modified_at": 0.0}),
        ("climate.hall", {"device_id": "dev_thermostat", "modified_at": LATEST_MODIFIED}),
        ("media_player.living_room_tv", {"device_id": "dev_tv"}),
        ("device_tracker.alice_phone", {"device_id": "dev_phone"}),
        ("sensor.alice_phone_battery", {"device_id": "dev_phone", "entity_category": "diagnostic"}),
        ("switch.hidden_switch", {"hidden_by": "user"}),
        ("sensor.config_entity", {"entity_category": "config"}),
        ("sensor.disabled_entity", {"disabled_by": "integration"}),
        ("sensor.token_area_sensor", {"area_id": "token_place"}),
        ("switch.token_device_child", {"device_id": "dev_token"}),
        ("switch.disabled_device_child", {"device_id": "dev_disabled"}),
        ("sensor.empty_name", {"name": None, "original_name": None}),
        ("climate.bedroom_trv", {"area_id": "bedroom"}),
        ("lock.front_door", {"area_id": "hall", "name": "Front door lock"}),
    ]
    entities = [
        _entry(index + 1, entity_id, **values) for index, (entity_id, values) in enumerate(registry)
    ]
    registered = {entry["entity_id"] for entry in entities}
    for index, state in enumerate(states):
        if state["entity_id"] not in registered and state["entity_id"] != "sensor.legacy_template":
            entities.append(_entry(500 + index, state["entity_id"]))
    history = {
        "sensor.kitchen_temperature": [
            (NOW - offset * HOUR, f"{20 + (offset % 5) * 0.5:.1f}", {"friendly_name": "x"})
            for offset in range(48, -1, -1)
        ],
        # 250 readings early on 2026-11-27 UTC, then 300 over the last 24 hours.
        "sensor.bedroom_temperature": [
            (NOW - DAY - DAY // 2 + index * 120, str(17 + index % 3), None) for index in range(250)
        ]
        + [
            (NOW - DAY + index * 288, f"{18 + (index % 7) * 0.25:.2f}", None)
            for index in range(300)
        ],
        "sensor.power_meter": [
            (NOW - 3 * HOUR, "1200.5", None),
            (NOW - 2 * HOUR, "unavailable", None),
            (NOW - HOUR, "1600", None),
        ],
        "climate.hall": [
            (NOW - HOUR, "heat", {"current_temperature": 20.1, "hvac_action": "idle"})
        ],
    }
    config = {
        "location_name": "Fixture Home",
        "version": "2026.10.3",
        "time_zone": "Europe/Amsterdam",
        "latitude": 52.1,
        "longitude": 4.3,
        "elevation": 2,
        "config_dir": "/config",
        "unit_system": {
            "length": "km",
            "mass": "g",
            "temperature": "C",
            "volume": "L",
            "pressure": "Pa",
            "wind_speed": "m/s",
        },
        "external_url": "https://example.ui.nabu.casa",
        "internal_url": "http://192.168.1.10:8123",
    }
    return copy.deepcopy(
        {
            "areas": areas,
            "config": config,
            "devices": devices,
            "entities": entities,
            "history": history,
            "states": states,
        }
    )


__all__ = ("DAY", "HOUR", "LATEST_MODIFIED", "MODIFIED", "NOW", "TOKEN", "build_home", "iso")
