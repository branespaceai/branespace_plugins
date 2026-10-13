# AGENTS.md — Local lexical spatial provider

## Scope

These instructions apply to this repository. Keep the plugin an independent,
deterministic fallback for `spatial.semantic_neighborhood.rank` and
`spatial.semantic_record_neighborhood.rank`. Its only production runtime
artifact is `local_lexical_provider.py`.

## Boundaries

- Production runtime code must perform no network, model, filesystem, process,
  secret, settings, or durable-state effects.
- Core owns candidate selection, contract stewardship, response validation,
  lifecycle, authority, and the disposable projection. Under v1, Core assigns
  final ranks. Under v2, the provider authors one diversified contiguous rank
  and Core validates and preserves it.
- The v2 runtime may retain only contract-bounded, process-local query state
  with explicit expiry and capacity bounds. It must not retain raw focus text,
  own durable state, or perform I/O.
- The runtime may register only the exact low-risk spatial-neighborhood and
  semantic-record-neighborhood contracts declared in both directions in
  `plugin.json`.
- Verifier-only code may use the installed Core activation manifest loader and
  governing contract constants. Do not import Core-private modules from the
  runtime artifact or widen a public API for verifier convenience.
- Do not discover Core from a sibling checkout, environment fallback, user
  directory, or machine-specific path.
- Repository qualification must retain literal authenticated system-Git
  custody, a closed environment, and fail-closed rejection of Git metadata or
  object/history redirection.

## Development and qualification

Use Python 3.14, stdlib `unittest`, and Ruff. During R&D, run the smallest
focused tests and source-interface rehearsal needed to understand a change; do
not describe that evidence as installed-artifact or release qualification.

The production verifier command is:

```console
<venv>/bin/python -I -B scripts/verify.py --installed-core
```

It intentionally fails unless the plugin is one canonical clean Git checkout
with no ignored material, Core is a real installation under the selected
venv's canonical `purelib/branespace`, and Ruff is beside that venv's Python.
Keep `scripts/verify.py`'s exact test file/module inventory and frozen count in
sync whenever tests change. Canonical qualification requires a committed,
clean candidate and explicit release-qualification approval.
