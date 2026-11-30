from __future__ import annotations

import json
import sys
from pathlib import Path

PLUGIN_ID = "ai.branespace.core.agentic_engine"
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tests.core_runtime_mode import assert_loaded_core_origins, prepare_core_import  # noqa: E402


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: provider_contract_restart_probe.py APP_HOME SOURCE_ROOT")

    app_home = Path(sys.argv[1])
    source_root = Path(sys.argv[2])
    prepare_core_import()

    from branespace.app.runtime.storage.selection import conversation_storage_scope
    from branespace.app.services.extensions.management.contract_inspection.queries import (
        list_plugin_contracts,
    )
    from branespace.app.services.extensions.runtime import (
        inspect_plugin_runtime_loading,
        load_plugin_runtime_providers,
    )

    with conversation_storage_scope(app_home) as storage:
        inspection = inspect_plugin_runtime_loading(
            home=app_home,
            plugin_source_roots=(source_root,),
            storage_provider=storage,
        )
        with load_plugin_runtime_providers(
            home=app_home,
            plugin_source_roots=(source_root,),
            storage_provider=storage,
        ) as runtime:
            memory_aware_requirements = tuple(
                item
                for item in runtime.agent_run_memory_aware_requirements
                if item.provider_plugin_id == PLUGIN_ID
            )
    identity = next(item for item in inspection.activated_plugins if item.plugin_id == PLUGIN_ID)
    sidecars = tuple(
        item
        for item in inspection.provider_contract_sidecars
        if item.provider_plugin_id == PLUGIN_ID
    )
    active_providers = tuple(
        item.provider_id
        for item in inspection.active_providers
        if item.provider_plugin_id == PLUGIN_ID
    )
    contracts = list_plugin_contracts(plugin_source_roots=(source_root,))
    contract_requirements = tuple(
        item
        for item in contracts.capability_contract_references
        if item.declaring_plugin_id == PLUGIN_ID and item.direction == "requires"
    )

    print(
        json.dumps(
            {
                "active_provider_ids": active_providers,
                "manifest_digest": identity.manifest_digest,
                "runtime_artifact_revision": identity.runtime_artifact_revision,
                "sidecars": [
                    {
                        "provider_id": item.provider_id,
                        "provider_plugin_id": item.provider_plugin_id,
                        "capability_name": item.capability_name,
                        "activated_manifest_digest": item.activated_manifest_digest,
                        "runtime_artifact_revision": item.runtime_artifact_revision,
                        "steward_plugin_id": item.steward_plugin_id,
                        "contract_id": item.contract_id,
                        "contract_digest": item.contract_digest,
                    }
                    for item in sidecars
                ],
                "contract_requirements": [
                    {
                        "capability_name": item.capability_name,
                        "steward_plugin_id": item.declared_steward_plugin_id,
                        "contract_id": item.contract_id,
                        "declared_contract_digest": item.declared_contract_digest,
                        "available_contract_digest": item.available_contract_digest,
                        "reference_resolved": item.reference_resolved,
                        "failure_codes": item.failure_codes,
                    }
                    for item in contract_requirements
                ],
                "memory_aware_requirements": [
                    {
                        "provider_id": item.provider_id,
                        "provider_plugin_id": item.provider_plugin_id,
                        "execution_profile": item.execution_profile,
                        "digest": item.digest,
                        "accepted_base_block_registration_attempts": (
                            item.accepted_base_block_registration_attempts
                        ),
                        "accepted_bound_recall_callback_attempts": (
                            item.accepted_bound_recall_callback_attempts
                        ),
                        "accepted_bound_model_callback_attempts": (
                            item.accepted_bound_model_callback_attempts
                        ),
                    }
                    for item in memory_aware_requirements
                ],
            },
            sort_keys=True,
        )
    )
    assert_loaded_core_origins()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
