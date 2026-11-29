"""Home Assistant reads: GET requests and the one short WebSocket registry exchange.

The client issues no service call and no other write; its whole surface is
``/api/states``, ``/api/config``, ``/api/history/period`` and the three
registry ``list`` commands. Values are shape-checked here and sanitized where
records are built; malformed items are skipped, never repaired into prose.
"""

from __future__ import annotations

import urllib.parse
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from ha_runtime.records import parse_utc_seconds
from ha_runtime.scope import INSTANCE_CONFIG_FIELDS, valid_entity_id
from ha_runtime.transport import (
    DEFAULT_BODY_BYTES,
    REGISTRY_FRAME_BYTES,
    STATES_BODY_BYTES,
    AuthenticationRejected,
    HomeAssistantTransport,
    ResponseRejected,
)
from ha_runtime.websocket import WebSocketConnection

REGISTRY_COMMANDS = (
    "config/area_registry/list",
    "config/device_registry/list",
    "config/entity_registry/list",
)
_AUTH_FRAME_BYTES = 64 * 1_024
_MAX_UNEXPECTED_MESSAGES = 8


@dataclass(frozen=True, slots=True)
class Registries:
    areas: tuple[Mapping[str, Any], ...]
    devices: tuple[Mapping[str, Any], ...]
    entities: tuple[Mapping[str, Any], ...]


@dataclass(frozen=True, slots=True)
class Home:
    """Everything one authority call fetched. It lives only for that call."""

    observed_seconds: int
    registries: Registries
    states: tuple[Mapping[str, Any], ...] = ()
    config: Mapping[str, Any] = field(default_factory=dict)


class HomeAssistantClient:
    def __init__(self, transport: HomeAssistantTransport) -> None:
        self._transport = transport

    def states(self) -> tuple[Mapping[str, Any], ...]:
        value = self._transport.get_json("/api/states", maximum_bytes=STATES_BODY_BYTES)
        if not isinstance(value, list):
            raise ResponseRejected("states_invalid")
        states = []
        seen: set[str] = set()
        for item in value:
            if (
                not isinstance(item, dict)
                or not valid_entity_id(item.get("entity_id"))
                or type(item.get("state")) is not str
                or not isinstance(item.get("attributes", {}), dict)
                or item["entity_id"] in seen
            ):
                continue
            seen.add(item["entity_id"])
            states.append(item)
        return tuple(states)

    def config(self) -> Mapping[str, Any]:
        value = self._transport.get_json("/api/config", maximum_bytes=DEFAULT_BODY_BYTES)
        if not isinstance(value, dict):
            raise ResponseRejected("config_invalid")
        # Only these four fields are read; coordinates and paths are discarded.
        return {name: value.get(name) for name in INSTANCE_CONFIG_FIELDS}

    def registries(self) -> Registries:
        connection = WebSocketConnection(self._transport)
        try:
            greeting = connection.receive_json(_AUTH_FRAME_BYTES)
            if not isinstance(greeting, dict) or greeting.get("type") != "auth_required":
                raise ResponseRejected("websocket_greeting_invalid")
            connection.send_json({"type": "auth", "access_token": self._transport.token})
            answer = connection.receive_json(_AUTH_FRAME_BYTES)
            if not isinstance(answer, dict) or answer.get("type") != "auth_ok":
                if isinstance(answer, dict) and answer.get("type") == "auth_invalid":
                    raise AuthenticationRejected("authentication_rejected")
                raise ResponseRejected("websocket_auth_invalid")
            for identifier, command in enumerate(REGISTRY_COMMANDS, start=1):
                connection.send_json({"id": identifier, "type": command})
            results: dict[int, list[Mapping[str, Any]]] = {}
            unexpected = 0
            while len(results) < len(REGISTRY_COMMANDS):
                message = connection.receive_json(REGISTRY_FRAME_BYTES)
                identifier = message.get("id") if isinstance(message, dict) else None
                if (
                    not isinstance(message, dict)
                    or message.get("type") != "result"
                    or type(identifier) is not int
                    or not 1 <= identifier <= len(REGISTRY_COMMANDS)
                    or identifier in results
                ):
                    unexpected += 1
                    if unexpected > _MAX_UNEXPECTED_MESSAGES:
                        raise ResponseRejected("websocket_result_invalid")
                    continue
                if message.get("success") is not True:
                    error = message.get("error")
                    if isinstance(error, dict) and error.get("code") == "unauthorized":
                        raise AuthenticationRejected("registry_unauthorized")
                    raise ResponseRejected("registry_unavailable")
                result = message.get("result")
                if not isinstance(result, list):
                    raise ResponseRejected("registry_invalid")
                results[identifier] = [item for item in result if isinstance(item, dict)]
        finally:
            connection.close()
        return Registries(
            areas=tuple(results[1]), devices=tuple(results[2]), entities=tuple(results[3])
        )

    def history(
        self, entity_id: str, *, start_seconds: int, end_seconds: int
    ) -> list[tuple[float, str]]:
        """State changes of one entity in a window, attributes discarded from every row.

        ``no_attributes`` is ignored by Home Assistant for some domains, so only
        the time and state of each row are kept here, whatever else arrives.
        """
        if not valid_entity_id(entity_id) or not 0 <= start_seconds < end_seconds:
            raise ResponseRejected("history_request_invalid")
        start = urllib.parse.quote(_iso(start_seconds), safe="")
        value = self._transport.get_json(
            "/api/history/period/" + start,
            query={
                "end_time": _iso(end_seconds),
                "filter_entity_id": entity_id,
                "minimal_response": "",
                "no_attributes": "",
            },
            maximum_bytes=DEFAULT_BODY_BYTES,
        )
        if not isinstance(value, list) or len(value) > 1:
            raise ResponseRejected("history_invalid")
        rows: Sequence[Any] = value[0] if value else []
        if not isinstance(rows, list):
            raise ResponseRejected("history_invalid")
        points: list[tuple[float, str]] = []
        for row in rows:
            if not isinstance(row, dict) or type(row.get("state")) is not str:
                continue
            if "entity_id" in row and row["entity_id"] != entity_id:
                raise ResponseRejected("history_invalid")
            seconds = parse_utc_seconds(row.get("last_changed", row.get("last_updated")))
            if seconds is None:
                continue
            points.append((min(max(seconds, start_seconds), end_seconds), row["state"]))
        points.sort(key=lambda point: point[0])
        return points


def _iso(seconds: int) -> str:
    return datetime.fromtimestamp(seconds, UTC).isoformat()


__all__ = ("REGISTRY_COMMANDS", "Home", "HomeAssistantClient", "Registries")
