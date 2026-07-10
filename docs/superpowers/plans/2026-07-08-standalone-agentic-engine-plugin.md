# Standalone Agentic Engine Plugin Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Create the first standalone `ai.branespace.core.agentic_engine` plugin project and verify it through deployment-shaped Branespace source catalog tests.

**Architecture:** Keep the plugin project self-contained, with `plugin.json` at the project root for normal plugin development. Tests stage that project into a temporary catalog root as `plugins/agentic_engine/plugin.json`, matching Branespace discovery and future `~/.branespace-dev/plugins` deployments. The first slice remains source-only: no runtime entrypoints, adapter code, provider calls, migrations, or copied prototype runtime.

**Tech Stack:** Python `unittest`, JSON plugin manifest, Branespace public app services loaded from a configurable local host checkout.

---

## Scope

Build only the standalone source-only plugin package and tests:

```text
plugin.json
README.md
tests/test_agentic_engine_plugin.py
scripts/verify.py
```

Do not modify `/Users/ivansivak/dev/projects/branespace`.

Do not implement runtime entrypoints, composite `model.infer` provider registration, adapter code, context binding, tool/capability invocation, HTTP/Web Shell controls, migrations, or imports from `/Users/ivansivak/dev/scratch_pads/multi_agentic_engine`.

## File Map

- Create: `plugin.json`
  Root plugin manifest for the standalone project.
- Create: `README.md`
  Plugin boundary and local verification instructions.
- Create: `tests/test_agentic_engine_plugin.py`
  Manifest contract, deployment staging, source catalog, lifecycle, activation, and runtime inertness tests.
- Create: `scripts/verify.py`
  Local verification runner that points tests at a Branespace host checkout.

## Constants

Use these exact values:

```python
PLUGIN_ID = "ai.branespace.core.agentic_engine"
PLUGIN_NAME = "Core Agentic Engine"
PLUGIN_VERSION = "0.1.0"
PLUGIN_DIRNAME = "agentic_engine"
MODEL_INFER_CAPABILITY = "model.infer"
DEFAULT_BRANESPACE_REPO = "/Users/ivansivak/dev/projects/branespace"
```

## Task 1: Manifest Contract

**Files:**
- Create: `tests/test_agentic_engine_plugin.py`
- Create: `plugin.json`

- [x] **Step 1: Write the failing manifest tests**

Create `tests/test_agentic_engine_plugin.py` with a unittest class that:

```python
class AgenticEngineManifestTests(unittest.TestCase):
    def test_root_manifest_is_source_only_agentic_engine_contract(self) -> None:
        manifest = load_root_manifest()
        self.assertEqual(manifest["id"], PLUGIN_ID)
        self.assertEqual(manifest["name"], PLUGIN_NAME)
        self.assertEqual(manifest["version"], PLUGIN_VERSION)
        self.assertEqual(manifest["type"], "feature")
        self.assertEqual(manifest["entrypoints"], {})
        self.assertEqual(manifest["capabilities"]["provides"], [])
        self.assertEqual(manifest["capabilities"]["requires"], [MODEL_INFER_CAPABILITY])
        self.assertEqual(manifest["brane_types"], [])
        self.assertEqual(manifest["relation_types"], [])
        self.assertEqual(manifest["event_types"], [])
        self.assertEqual(manifest["projections"], [])
        self.assertEqual(manifest["streams"], [])
        self.assertEqual(manifest["migrations"], [])
        self.assertEqual(manifest["settings_schema"], {})
        self.assertNotIn("connection_types", manifest)
        self.assertNotIn("metadata_facet_schemas", manifest)

    def test_project_does_not_contain_runtime_entrypoint_files_yet(self) -> None:
        forbidden = {
            "runtime.py",
            "adapter.py",
            "agentic_provider.py",
            "inference.py",
            "loop.py",
        }
        present = {path.name for path in PROJECT_ROOT.iterdir() if path.is_file()}
        self.assertEqual(sorted(present & forbidden), [])
```

- [x] **Step 2: Run the tests and verify they fail**

Run:

```bash
python3 -m unittest tests.test_agentic_engine_plugin.AgenticEngineManifestTests -v
```

Expected: fail because `plugin.json` is missing.

- [x] **Step 3: Add the source-only root manifest**

Create `plugin.json`:

```json
{
  "id": "ai.branespace.core.agentic_engine",
  "name": "Core Agentic Engine",
  "version": "0.1.0",
  "type": "feature",
  "entrypoints": {},
  "capabilities": {
    "provides": [],
    "requires": ["model.infer"]
  },
  "brane_types": [],
  "relation_types": [],
  "event_types": [],
  "projections": [],
  "streams": [],
  "migrations": [],
  "settings_schema": {}
}
```

- [x] **Step 4: Run the manifest tests and verify they pass**

Run:

```bash
python3 -m unittest tests.test_agentic_engine_plugin.AgenticEngineManifestTests -v
```

Expected: pass.

## Task 2: Deployment-Shaped Branespace Integration

**Files:**
- Modify: `tests/test_agentic_engine_plugin.py`

- [x] **Step 1: Add failing deployment-shaped tests**

Extend `tests/test_agentic_engine_plugin.py` with helpers that:

```python
def stage_plugin(source_root: Path) -> Path:
    plugin_dir = source_root / PLUGIN_DIRNAME
    plugin_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(PROJECT_ROOT / "plugin.json", plugin_dir / "plugin.json")
    return plugin_dir
```

Add integration tests that import Branespace from `BRANESPACE_REPO` or `DEFAULT_BRANESPACE_REPO`, then verify:

- `discover_source_plugins([source_root])` finds exactly `PLUGIN_ID` from `source_root / PLUGIN_DIRNAME / "plugin.json"`.
- `install_plugin` and `enable_plugin` succeed against a temporary initialized home.
- `activate_plugin` records a failed activation with `failure_code == "required_capability_unavailable"` when no downstream `model.infer` provider is active.
- `load_plugin_runtime_providers` reports `SKIPPED_NOT_ACTIVATED` and contributes no handlers, authorities, lifecycle hooks, or provided capabilities.
- the Branespace CLI entrypoint can `plugins install`, `plugins enable`, and attempt `plugins activate` against the staged catalog root with `--plugin-source-root`.

- [x] **Step 2: Run integration tests and verify they pass**

Run:

```bash
BRANESPACE_REPO=/Users/ivansivak/dev/projects/branespace python3 -m unittest tests.test_agentic_engine_plugin -v
```

Expected: all tests pass.

## Task 3: Local Developer Verification

**Files:**
- Create: `scripts/verify.py`
- Create: `README.md`

- [x] **Step 1: Add the verification runner**

Create `scripts/verify.py` that resolves the plugin project root, sets `BRANESPACE_REPO` to `/Users/ivansivak/dev/projects/branespace` unless already set, and runs:

```python
python3 -m unittest discover -s tests -v
```

- [x] **Step 2: Add README instructions**

Create `README.md` documenting:

- the plugin is standalone;
- `plugin.json` is source-only and inert;
- Branespace discovery expects a catalog root containing plugin directories;
- deployment-shaped tests stage this repo as `plugins/agentic_engine`;
- future local smoke deployments should target `/Users/ivansivak/.branespace-dev/plugins/agentic_engine` through a CLI or deploy step, not by editing the host repo.

- [x] **Step 3: Run verification**

Run:

```bash
python3 scripts/verify.py
```

Expected: unittest discovery passes.

## Task 4: Final Checks

**Files:**
- All files in this plugin project.

- [x] **Step 1: Check placeholder text**

Run:

```bash
rg -- "TO""DO|TB""D|FIX""ME|PLACE""HOLDER" .
```

Expected: no matches.

- [x] **Step 2: Check host repo remains clean**

Run:

```bash
git status --short --branch
```

from `/Users/ivansivak/dev/projects/branespace`.

Expected:

```text
## main
```

- [x] **Step 3: Review plugin project file list**

Run:

```bash
find . -maxdepth 3 -type f -print | sort
```

Expected: only the plan, README, manifest, script, and tests for this first standalone slice.
