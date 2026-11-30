"""Check the public descriptions for all real plugin projects without importing them."""

import json
from pathlib import Path


def check_catalog(repository: Path) -> int:
    seen = set()
    roots = (repository, repository / "agentic_computer_resource_local" / "plugins")
    for root in roots:
        manifests = sorted(root.glob("*/plugin.json"))
        if not manifests:
            raise ValueError(f"No plugin manifests under {root}")
        for manifest_path in manifests:
            plugin_id = json.loads(manifest_path.read_text())["id"]
            if plugin_id in seen:
                raise ValueError(f"Duplicate plugin ID: {plugin_id}")
            seen.add(plugin_id)
            directory = manifest_path.parent
            path = directory / "catalog.json"
            if not path.exists():
                path = directory / "registry" / "catalog.json"
            metadata = json.loads(path.read_text())
            if metadata.get("plugin_id") != plugin_id:
                raise ValueError(f"Listing identifies a different plugin: {path}")
            for field in ("summary", "description"):
                value = metadata.get(field)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"Missing public {field}: {path}")
            if metadata.get("preview") and not (directory / metadata["preview"]["path"]).is_file():
                raise ValueError(f"Catalog image is missing: {path}")
    return len(seen)


if __name__ == "__main__":
    print(f"Verified descriptions for {check_catalog(Path(__file__).resolve().parents[1])} plugins.")
