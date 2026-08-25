# Branespace OpenAI provider

Independent first-party Branespace plugin source for OpenAI inference and
embeddings. Secrets are supplied through Branespace connection and secret
references; they do not belong in this repository or ordinary plugin settings.

The inference options catalog recommends a bounded current set, while an
explicitly requested inference model id is accepted as supported by the
pass-through Responses API adapter. That does not claim the configured OpenAI
project is entitled to the model; OpenAI verifies project-level access when the
authorized invocation occurs. Embedding options remain closed because each
model must have a known vector-space contract before binding.

For local development, pass the parent `branespace_plugins` directory as an
explicit plugin source root. This checkout is not a publishable registry
release until an origin, immutable commit, license, CI, and publication
qualification are established.

## Provider-owned verification

The conformance suite imports Core only through `branespace.plugin_api` and
owns the OpenAI request, response, streaming, embedding, and child-process
transport behavior. During unpinned R&D, use one explicit Core checkout:

```text
BRANESPACE_CORE_ROOT=/absolute/path/to/branespace
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" -B -m unittest discover -s tests -v
"$BRANESPACE_CORE_ROOT/.venv/bin/ruff" check --no-cache .
"$BRANESPACE_CORE_ROOT/.venv/bin/ruff" format --check --no-cache .
```

After both repositories are clean immutable candidates, the canonical
provider gate is one of:

```text
python scripts/verify.py --core-root /absolute/path/to/branespace --core-commit 0123456789abcdef0123456789abcdef01234567
python scripts/verify.py --installed-core
```

Source mode requires the supplied exact Core commit and captures the clean
provider HEAD as its provider pin. Installed mode rejects Core source-path
environment and requires `branespace` to resolve beneath the selected Python's
prefix. Both modes require the exact 58-test provider-owned suite with zero
skips, expected failures, unexpected successes, failures, or errors; run Ruff
without a cache; and recheck repository currentness after the gate.
