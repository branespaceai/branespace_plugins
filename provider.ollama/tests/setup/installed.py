"""Mount the approved Ollama provider for disposable setup tests."""

import asyncio
import hashlib
import inspect
from pathlib import Path

from branespace.app.runtime.storage.selection import initialize_selected_core, select_core_storage
from branespace.app.services.extensions.management.lifecycle.commands import (
    activate_plugin,
    enable_plugin,
    install_plugin,
)
from branespace.app.services.extensions.runtime import load_and_mount_plugin_runtime


def mount_provider(test, home, patches):
    # The standalone Core wheel contains no plugin source catalog. Use the actual
    # inert core.models manifest from branespace commit 305c0dd10090a21d03016312370e1cdb96f3f68b.
    manifest = (Path(__file__).parents[1] / "fixtures/core-models-manifest.json").read_bytes()
    test.assertEqual(
        hashlib.sha256(manifest).hexdigest(),
        "44e09ae498de85077b3c3b67b583c7fc7397f392d4dc6f0b3d4666d5e193f228",
    )
    catalog = home.parent / "catalog"
    steward = catalog / "core.models"
    steward.mkdir(parents=True)
    (steward / "plugin.json").write_bytes(manifest)
    roots = (catalog, Path(__file__).parents[3])
    initialize_selected_core(home)
    plugin_id = "ai.branespace.provider.ollama"
    args = dict(home=home, plugin_id=plugin_id, command_origin="local.cli")
    install_plugin(**args, plugin_source_roots=roots)
    enable_plugin(**args)
    test.assertIsNone(activate_plugin(**args, plugin_source_roots=roots).failure_code)
    storage = patches.enter_context(select_core_storage(home)).conversation_storage()
    mounted = load_and_mount_plugin_runtime(
        home=home, plugin_source_roots=roots, storage_provider=storage
    )
    patches.callback(lambda: asyncio.run(mounted.stop()))
    runtime = mounted.loading_result_for_host(app_home=home, source_roots=roots)
    handler = next(
        item.handler
        for item in runtime.provider_handlers
        if item.provider_id == plugin_id + ".setup"
    )
    native = inspect.unwrap(handler).__globals__
    return roots, storage, mounted, native
