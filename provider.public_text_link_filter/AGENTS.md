# AGENTS.md — Public-text link-filter provider

## Scope

These instructions apply to this repository. Keep the plugin an independent,
deterministic response-transform provider. Its only production runtime artifact
is `public_text_link_filter_provider.py`.

## Boundaries

- Production runtime code must remain Core-independent and perform no network,
  filesystem, process, secret, settings, or durable-state effects.
- The runtime may register only the exact high-risk public-text construction
  contract declared in `plugin.json`.
- Verifier-only code may use the installed Core activation manifest loader and
  governing contract constants. Do not widen `branespace.plugin_api` for the
  verifier and do not import Core-private modules from the runtime artifact.
- Do not discover Core from a sibling checkout, environment fallback, user
  directory, or machine-specific path.
- Repository conformance must retain literal authenticated system-Git custody,
  a closed environment, one verifier-owned private temporary root, descendant-
  safe bounded phase execution, and fail-closed rejection of Git metadata or
  object/history redirection.

## Development and qualification

Use Python 3.14, stdlib `unittest`, and Ruff. During R&D, run the smallest
focused tests and source-interface rehearsal needed to understand a change; do
not describe that evidence as installed-artifact or release qualification.

The installed-Core conformance verifier command is:

```console
<venv>/bin/python -I -B scripts/verify.py --installed-core
```

It intentionally fails unless the plugin is one canonical clean Git checkout
with no ignored material, Core is a real installation under the selected
venv's canonical `purelib/branespace`, and Ruff is beside that venv's Python.
Keep `scripts/verify.py`'s exact test file/module inventory and frozen count in
sync whenever tests change. Passing it does not by itself establish production
release evidence: the Core release procedure also owns exact Core/provider
coordinates, installed-artifact currentness, and the canonical compatibility
lock. Canonical qualification requires a committed, clean candidate and
explicit release-qualification approval.
