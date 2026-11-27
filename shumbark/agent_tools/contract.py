"""The scene tool's plugin-stewarded contract and its read-only Agent policy."""

from __future__ import annotations

PLUGIN_ID = "ai.branespace.shumbark"
CAPABILITY = "shumbark.scene.show"
CONTRACT_ID = CAPABILITY + ".v1"
PROVIDER_ID = PLUGIN_ID + ".scene_show"
# Core's digest of package() for this steward; tests/test_scene_tool.py recomputes it with Core.
CONTRACT_DIGEST = "sha256:c64555764ff09a984525a5f3ad248ab7ecbfb590f51f59fc0b0e8e3e2bcbed3e"
PUBLIC_NAME = "shumbark_show_scene"
MAX_SCENE_JSON = 24_576
MAX_RESULT_JSON = 16_384
MAX_PRESENTATION_JSON = 32_768
# Read-only and local: it changes nothing, sends nothing anywhere and reads no file. Once a Profile grants it, a
# Run may call it without a review per call, as Core allows run-delegated approval only for read-only tools.
POLICY = {
    "effect_floor": "read_only",
    "data_egress_floor": "none",
    "result_custody_class": "typed_private",
    "result_limit_class": "bounded_closed_json",
    "settlement_evidence_class": "contract_typed",
    "retry_class": "none",
    "network_policy_class": "none",
    "approval_class": "persistent_exact_tool",
    "operation_approval_class": "run_delegated",
}
DESCRIPTION = (
    "Show a new 3D scene in a card beside this conversation, made with Shumbark Studio 3D from a change set on "
    "an empty scene. Read-only: nothing is saved and no file changes. Pass scene_json as "
    '{"format":"shumbark.changes","version":1,"title":"...","groups":[{"title":"...","ops":[...]}]}. '
    "Operations: create {node, as, name, position [x,y,z], rotation [x,y,z] in degrees, scale [x,y,z], params, "
    'colour "#rrggbb", aim [x,y,z] for spot, directional, area and camera}; node is box, sphere, geosphere, '
    "cylinder, cone, tube, torus, pyramid, teapot or plane, a light (omni, spot, directional, area, sun) or "
    "camera. material.new {as, preset, name, params} with presets such as Gold, Chrome, Clear Glass, Glossy "
    'Plastic, Varnished Wood, Polished Marble, or params such as diffuse "#rrggbb", glossiness, metalness, '
    "opacity (0 to 100); a new material must be worn in its own group: material.assign {targets: [as names], "
    "material: as name}. modifier.add {target, kind (bend, taper, twist, noise, spherify, meshsmooth...), params}. "
    'environment {background "#rrggbb", ambient, sky {zenith, horizon, ground, light}}. Z is up; lengths are '
    "scene units (a box is 50 a side by default); objects sit on their base at the position, except sphere, "
    "geosphere, torus and plane, which are centred. A rejected scene lists every problem with the valid keys; "
    "fix them all and call again."
)


def package() -> dict:
    def schema(role: str, version: int, properties: dict, required: list[str]) -> dict:
        return {
            "schema_id": f"{CAPABILITY}.{role}.v{version}",
            "schema_language": "branespace.closed_json_schema.v1",
            "schema": {
                "type": "object",
                "properties": {"schema_version": {"type": "integer", "const": 1}} | properties,
                "required": ["schema_version", *required],
                "additionalProperties": False,
            },
        }

    return {
        "contract_id": CONTRACT_ID,
        "capability_name": CAPABILITY,
        "semantic_profile": {
            "profile_id": CAPABILITY + ".semantics.v1",
            "media_type": "text/markdown;charset=utf-8",
            "document": (
                "One bounded Shumbark change set (shumbark.changes version 1) applied to an empty scene: "
                "objects, lights and cameras created, materials made and worn, modifiers added and the "
                "environment set. The provider checks it with the kinds, parameters and ranges of the "
                "Shumbark release that declared this contract and has no effect: no file, record or "
                "setting is read or written, and nothing leaves this computer. A scene that passes returns a "
                "summary in result_json and the change set in presentation_json, a bounded snapshot for the "
                "same plugin's opt-in tool-result view, which builds the scene with the Studio's own "
                "operations and shows it read-only. A rejected scene returns every problem found together "
                "and an empty presentation_json."
            ),
        },
        "request_schema": schema(
            "request",
            1,
            {"scene_json": {"type": "string", "minLength": 1, "maxLength": MAX_SCENE_JSON}},
            ["scene_json"],
        ),
        "response_schema": schema(
            "response",
            1,
            {
                "result_json": {"type": "string", "minLength": 1, "maxLength": MAX_RESULT_JSON},
                "presentation_json": {"type": "string", "maxLength": MAX_PRESENTATION_JSON},
            },
            ["result_json", "presentation_json"],
        ),
    }


def declaration() -> dict:
    return {
        "package": package(),
        "model_authorable_fields": ["scene_json"],
        "model_disclosable_fields": ["result_json"],
        "policy": POLICY,
        # No host service: the tool needs nothing from Core beyond its arguments.
        "execution_context": {
            "schema_id": "agent.tool.execution_context.v1",
            "schema_version": 1,
            "host_services": [],
        },
    }


def register(context, handler) -> None:
    from branespace.plugin_api.runtime.agent_tool_contributions_v1 import AgentToolContractFamily

    family = AgentToolContractFamily.from_declaration(declaration(), steward_plugin_id=PLUGIN_ID)
    coordinates = {
        name: family.policy.payload[name]
        for name in (
            "capability_name",
            "contract_steward_plugin_id",
            "contract_id",
            "contract_digest",
        )
    }
    context.declare_agent_tool_contract(family=family)
    context.provide_capability(
        provider_id=PROVIDER_ID, capability_name=CAPABILITY, risk_class="low", handler=handler
    )
    context.declare_provider_contract(
        provider_id=PROVIDER_ID,
        steward_plugin_id=PLUGIN_ID,
        contract_id=coordinates["contract_id"],
        contract_digest=coordinates["contract_digest"],
    )
    context.declare_agent_tool_policy(
        declaration=dict(POLICY)
        | coordinates
        | {
            "schema_id": "agent.tool.policy.v1",
            "schema_version": 1,
            "provider_id": PROVIDER_ID,
            "provider_plugin_id": PLUGIN_ID,
            "source_class": "typed_capability",
            "risk_floor": "low",
            "contract_policy_digest": family.policy.digest,
        }
    )
    context.declare_agent_tool_projection(
        declaration=coordinates
        | {
            "projection_id": PROVIDER_ID + ".agent_tool",
            "provider_id": PROVIDER_ID,
            "public_name": PUBLIC_NAME,
            "public_description": DESCRIPTION,
            "request_projection_digest": family.request_projection.digest,
            "response_projection_digest": family.response_projection.digest,
            "agent_tool_contract_policy_digest": family.policy.digest,
        }
    )
