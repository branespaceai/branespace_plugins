# Core Connection Authorization

Independent first-party implementation of the fixed OAuth effect providers in
ADR-160. The stable ID remains `ai.branespace.core.connections`: its name denotes
contract stewardship, not ownership of source files by the Core repository.

The plugin declares the standard OAuth authorization profile and provides
metadata retrieval, browser launch, code exchange, token refresh and client
setup. Each effect receives the host's sealed operation context. The plugin
owns protocol handling; Core owns approval, dispatch evidence, credential
custody and durable settlement. Provider failures carry a fixed public error;
the host determines whether an effect's outcome remains unknown.

Registration publishes declarations only. Installation, activation, profile
selection, connection setup and effect approval remain explicit. No credential
is stored in plugin settings, and no other plugin implementation is imported.

## Source checkout and activation

This independent repository keeps its existing plugin ID, version, contracts and
runtime artifacts. Place the checkout at `branespace_plugins/core.connections` and supply
that parent directory explicitly alongside Core's `plugins` source root.
Discovery never installs or activates it automatically.

For a new installation or replacement of the old Core-local source, stop Core
using the home, then run these normal lifecycle commands with absolute paths:

```sh
export BRANESPACE_CORE=/absolute/path/to/branespace
export BRANESPACE_PLUGINS=/absolute/path/to/branespace_plugins
export BRANESPACE_HOME=/absolute/path/to/existing-home

"$BRANESPACE_CORE/.venv/bin/branespace" plugins install ai.branespace.core.connections --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins enable ai.branespace.core.connections --home "$BRANESPACE_HOME"
"$BRANESPACE_CORE/.venv/bin/branespace" plugins activate ai.branespace.core.connections --home "$BRANESPACE_HOME" --plugin-source-root "$BRANESPACE_CORE/plugins" --plugin-source-root "$BRANESPACE_PLUGINS"
```

Restart Core with the same home and both explicit source roots. Existing
connections remain durable. A path change replaces the installed release
identity, so follow any fresh selection or permission review requested by Core.
Restarting alone cannot rebind the saved manifest path or grant authority.

## Development checks

Use Python 3.14 and Core's development environment, with `BRANESPACE_CORE` set as
above. From this repository root:

```sh
PYTHONPATH="$BRANESPACE_CORE" "$BRANESPACE_CORE/.venv/bin/python" -B -m unittest discover -s . -p 'test_*.py'
"$BRANESPACE_CORE/.venv/bin/ruff" check --no-cache .
```

Tests use only the public plugin API and disposable fixtures. Core retains
byte-exact test-only snapshots for staged interoperability checks; implementation
changes and provider conformance tests belong here. No live service or account
is required. These checks are R&D evidence, not release qualification.
