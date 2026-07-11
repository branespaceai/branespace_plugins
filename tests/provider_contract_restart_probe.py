from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PLUGIN_ID = "ai.branespace.core.agentic_engine"


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit(
            "usage: provider_contract_restart_probe.py APP_HOME SOURCE_ROOT"
        )

    app_home = Path(sys.argv[1])
    source_root = Path(sys.argv[2])
    branespace_repo = Path(
        os.environ.get("BRANESPACE_REPO", "/Users/ivansivak/dev/projects/branespace")
    ).resolve()
    sys.path.insert(0, str(branespace_repo))

    from branespace.app.services.plugin_runtime import inspect_plugin_runtime_loading

    inspection = inspect_plugin_runtime_loading(
        home=app_home,
        plugin_source_roots=(source_root,),
    )
    identity = next(
        item for item in inspection.activated_plugins if item.plugin_id == PLUGIN_ID
    )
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
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
