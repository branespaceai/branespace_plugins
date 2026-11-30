"""Exercise the current Engine through Core's source-install CLI in a disposable home."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

ENGINE_ID = "ai.branespace.core.agentic_engine"


def check(core: Path, catalog: Path) -> None:
    engine = Path(__file__).resolve().parents[1]
    if (catalog / "agentic_engine").resolve() != engine:
        raise ValueError("The selected plugin catalog must contain this Agentic Engine project.")
    sys.path.insert(0, str(core))
    import branespace
    from branespace.app.cli.main import main as cli
    from branespace.app.services.extensions.runtime import load_plugin_runtime_providers

    if Path(branespace.__file__).resolve().parent != core / "branespace":
        raise ValueError("Core was imported from outside the selected checkout.")

    manifest = json.loads((engine / "plugin.json").read_text(encoding="utf-8"))
    roots = (core / "plugins", catalog)
    flags = [arg for root in roots for arg in ("--plugin-source-root", str(root))]
    with tempfile.TemporaryDirectory(prefix="engine-deployment-") as tmpdir:
        home = Path(tmpdir) / "node"

        def command(*arguments):
            output = StringIO()
            with redirect_stdout(output), redirect_stderr(output):
                result = cli([*arguments, "--home", str(home)])
            if result:
                raise AssertionError(f"{arguments}: {output.getvalue()}")
            return output.getvalue()

        command("init")
        for plugin_id in (
            "ai.branespace.provider.ollama",
            "ai.branespace.context.compaction",
            ENGINE_ID,
        ):
            command("plugins", "install", plugin_id, *flags)
            command("plugins", "enable", plugin_id)
            activated = command("plugins", "activate", plugin_id, *flags)
        revision = re.search(
            r"^runtime_artifact_revision: (sha256:[0-9a-f]{64})$", activated, re.MULTILINE
        )
        if revision is None:
            raise AssertionError("Core activated the Engine without a staged runtime revision.")

        # A fresh Core process must list the activated release from the new home.
        listing = subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "branespace",
                "plugins",
                "list",
                *flags,
                "--home",
                str(home),
            ],
            cwd=core,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        entry = re.search(rf"^{re.escape(ENGINE_ID)}\n((?:  [^\n]+\n)+)", listing, re.MULTILINE)
        expected_state = {
            "installed: yes",
            "enabled: yes",
            "activated: yes",
            f"version: {manifest['version']}",
        }
        if entry is None or not expected_state.issubset(
            line.strip() for line in entry.group(1).splitlines()
        ):
            raise AssertionError(
                "Restarted Core did not report the installed, enabled, and activated Engine release."
            )

        runtime = load_plugin_runtime_providers(home=home, plugin_source_roots=roots)
        loaded = next(item for item in runtime.plugin_results if item.plugin_id == ENGINE_ID)
        identity = next(
            item for item in runtime.activated_manifest_digests if item.plugin_id == ENGINE_ID
        )
        recorded_revision = identity.runtime_artifact_revision
        if loaded.state.value != "loaded" or recorded_revision != revision.group(1):
            raise AssertionError(f"Engine runtime did not load its staged revision: {loaded.state}")
        engine_handlers = tuple(
            handler
            for handler in runtime.provider_handlers
            if handler.provider_plugin_id == ENGINE_ID
        )
        handlers = {handler.provider_id for handler in engine_handlers}
        expected = {
            ENGINE_ID + suffix for suffix in (".default", ".agent_run", ".agent_run.memory_aware")
        }
        if (
            handlers != expected
            or len(engine_handlers) != len(expected)
            or not all(handler.accepts_context for handler in engine_handlers)
        ):
            raise AssertionError(f"Unexpected Engine handlers: {handlers}")
        profiles = {
            facet.runtime_requirement.execution_profile
            for facet in runtime.agent_run_sequential_worker_facets
            if facet.runtime_requirement.provider_plugin_id == ENGINE_ID
        }
        expected_profiles = {
            reference["contract_id"]
            for declaration in manifest["capabilities"]["provides"]
            if declaration["name"] == "agent.run"
            for reference in declaration["contract_references"]
            if reference["contract_id"].startswith("agent.run.sequential.")
        }
        if not expected_profiles or profiles != expected_profiles:
            raise AssertionError(
                f"Declared and loaded sequential profiles differ: {expected_profiles ^ profiles}"
            )
        print(
            f"Engine {manifest['version']}: {len(handlers)} handlers and {len(profiles)} sequential profiles loaded."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plugins", required=True, type=Path, help="Branespace Plugins checkout")
    args = parser.parse_args()
    core = os.environ.get("BRANESPACE_REPO")
    if not core:
        parser.error("BRANESPACE_REPO must name the current Core checkout")
    check(Path(core).resolve(strict=True), args.plugins.resolve(strict=True))
