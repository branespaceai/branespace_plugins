from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


JsonValue = None | bool | int | float | str | list["JsonValue"] | dict[str, "JsonValue"]


@dataclass(frozen=True, slots=True)
class ComputerResourceConfig:
    backend: str = "auto"
    allow_network: bool = False
    container_image: str = "python:3.14-slim"
    extra_reads: tuple[Path, ...] = ()
    extra_writes: tuple[Path, ...] = ()
    dangerously_allow_full_host_access: bool = False


@dataclass(frozen=True, slots=True)
class RunConfig:
    workspace: Path
    model: str
    max_steps: int = 20
    computer_resource: ComputerResourceConfig = field(
        default_factory=ComputerResourceConfig
    )


@dataclass(frozen=True, slots=True)
class ToolCapabilitySource:
    plugin_id: str | None = None
    provider_id: str | None = None
    pack_name: str | None = None


@dataclass(frozen=True, slots=True)
class InferenceToolCapability:
    name: str
    kind: str
    description: str
    source: ToolCapabilitySource
    required: bool = True
    input_schema: dict[str, Any] | None = None
    provider_options: Mapping[str, JsonValue] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class InferenceRequest:
    input_items: list[dict[str, Any]]
    config: RunConfig
    tool_capabilities: tuple[InferenceToolCapability, ...] = ()


@dataclass(frozen=True, slots=True)
class ModelTurn:
    output_text: str = ""
    warnings: list[str] = field(default_factory=list)
    usage: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AgenticRunInput:
    goal: str
    config: RunConfig
    context_items: tuple[dict[str, Any], ...] = ()
    memory_items: tuple[str, ...] = ()
    inference_tool_capabilities: tuple[InferenceToolCapability, ...] = ()
    cancellation_token: Any | None = None
    steering_mailbox: Any | None = None
    control_run_id: str | None = None
