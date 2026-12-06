# Mistral AI Provider Instructions

## Read for the task

Read `README.md`, `plugin.json` and the affected module and tests. For
architecture questions read Core's `docs/adr/README.md`, then the governing
Accepted ADRs: ADR-071, ADR-081, ADR-128, ADR-131, ADR-139, ADR-157 and
ADR-167, plus ADR-159 for function tools. Core is read-only for plugin work.

## Invariants

- The only destinations are the three fixed `https://api.mistral.ai/v1` URLs
  in `transport.py`; the parent and the child each hold their own copy. Adding
  a destination, including a Mistral regional endpoint, is a scope change.
- The API key is read by requirement name for each request and travels only
  through the child's stdin frame. Never place it in settings, argv,
  environment, logs, errors, fixtures or tests.
- Failures are closed `capability.provider_failure.v1` codes. Never pass a
  status, body, header, message or retry hint through, and never retry.
- Take Core's prepared request before resolving the connection or reading the
  network. Core accepts a typed failure only after the handler has taken it;
  otherwise a known failure becomes `outcome_unknown` (`tests/test_membrane.py`).
- No dimension, revision, capability or context limit is guessed from a model
  name. Current account card flags gate dispatch. Static claims name exact
  tool models and the supported embedding space.
- Tests never contact Mistral. Fixtures are synthetic and shaped like the
  documented API. Keep every file printable ASCII with LF, at most 1,000
  lines, and every directory at most 15 entries.

## Scope choices (accepted by the owner on 2026-11-28)

1. Global endpoint only. Mistral documents no location commitment for
   `api.mistral.ai`; EU and US regional endpoints exist at a 10% premium.
   Adding a region stays a separate decision: a closed connection setting or
   distinct provider identities under ADR-081's locality rule.
2. Function tools claimed for six general-purpose `-latest` aliases from
   Mistral's function-calling guide, each round also gated by the live
   `function_calling` flag. Other exact IDs can use a registered contract after
   Core's reviewed synthetic check, approved by the owner on 2026-11-30. The
   account flags also apply to these IDs. Contracts mirror Ollama: tools v1, contextual v1,
   v3 and v4; contextual v2 is not declared.
3. A rejected-proposal observation is sent as a user-role data message,
   because Mistral requires a user or tool message last and a rejected
   proposal has no call to replay.
4. Replayed tool calls use 9-character alphanumeric IDs derived from Core's
   correlation IDs (format from Mistral's open-source `mistral-common`
   validator; the documentation states no format).
5. Structured results use a schema system instruction, plus JSON mode only
   for object roots. Native `json_schema` mode is not used: its supported
   keywords are undocumented, and its field is named `schema` in the guide's
   example but `schema_definition` in the API reference.
6. `finish_reason: model_length` maps to `max_output_tokens`; `error` is a
   provider failure. Reasoning (`thinking`) chunks are withheld.
7. Embeddings offer only `mistral-embed` (1024 dimensions, documented), with a
   `provider_managed` revision named for the global endpoint. No chunking;
   `codestral-embed` and configurable dimensions are not offered.
8. No Mistral token-count operation is documented, so accounting counts
   request bytes plus a per-image reserve (default 4,096, the largest
   per-image cost in the vision guide).
9. Models without the `vision` flag receive the text with an explicit notice;
   no post-dispatch image fallback, since Mistral documents no image error.
10. Not provided: streaming, reasoning effort, Agents or Conversations APIs,
    OCR, audio, documents, image generation and built-in Mistral tools.

## Audit changes

- 2026-12-04: When the model list read (`catalog.model_cards`) that comes before
  every inference request timed out or could not connect, the failure was the
  uncertain `timeout` or `transport_failed`, although nothing had been sent. It
  is now `provider_unavailable`; other failures of that read keep their codes.
  Embeddings never read the list. `tests/test_runtime.py` checks both cases.

## Verification

From this folder:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

These are focused R&D checks, not release qualification. Live-account
behavior is unverified until the owner approves a run with a real key.
