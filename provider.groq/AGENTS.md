# Groq Provider Instructions

## Read for the task

Read `README.md`, `plugin.json` and the affected module and tests. For
architecture questions read Core's `docs/adr/README.md`, then the governing
Accepted ADRs: ADR-071, ADR-081, ADR-131, ADR-139 and ADR-167, plus ADR-159
for function tools. Core is read-only for plugin work.

## Invariants

- The only destinations are the two fixed `https://api.groq.com/openai/v1`
  URLs in `groq_provider/transport.py`, each paired with one method; the
  parent and the child hold their own copies. Adding a destination is a scope
  change.
- The API key is read by requirement name for each request and travels only
  through the child's stdin frame. Never place it in settings, argv,
  environment, logs, errors, fixtures or tests.
- Failures are closed `capability.provider_failure.v1` codes. Never pass a
  status, body, header, message or retry delay through, and never retry.
- No context limit, revision or capability is guessed from a model name.
  Static claims cover four documented tool models, and
  the same four documented text models receive Core's image notice.
- Tests never contact Groq. Fixtures are synthetic and shaped like the
  documented API. Keep every file printable ASCII with LF, at most 1,000
  lines, and every directory at most 15 entries.

## Scope choices

Choices 1 to 9 were accepted by the owner on 2026-11-28.

1. Function tools are claimed for the four production models in Groq's
   tool-use guide (`llama-3.1-8b-instant`, `llama-3.3-70b-versatile`,
   `openai/gpt-oss-120b`, `openai/gpt-oss-20b`) with tools v1, contextual v3
   and v4. Contextual tools v1 is not declared, since it requires an artifact
   and these are text models. Other exact model IDs can use a registered
   contract after Core's reviewed synthetic check, approved by the owner on
   2026-11-30. The two Compound systems with provider-hosted tools are refused.
2. Rounds send `parallel_tool_calls: false`; replayed calls use Core's
   correlation UUID as the call ID; a rejected proposal goes back as a
   labelled user-role data message; tool messages carry no `name` field,
   because Groq's compatibility page says `messages[].name` returns 400.
3. Images: inline data URLs for all models except the four claimed text
   models, which get Core's notice before dispatch. No post-dispatch image
   fallback, because Groq documents no definitive image-refusal error.
4. Structured results use a schema system instruction plus JSON Object Mode
   for object roots. Strict `json_schema` mode is not used (model-limited, and
   it requires all properties to be required).
5. No reasoning parameters are sent and no reasoning-effort setting exists;
   a separate `reasoning` field is withheld, `<think>` text in content is left
   unchanged.
6. HTTP 498 (flex tier capacity) maps to `provider_unavailable`; 413 and 422
   to `request_rejected`; rate-limit headers are not read.
7. Accounting is estimate-only: native JSON bytes plus a per-image reserve,
   default 2,048 (Groq's documented qwen/qwen3.8-27b image cost).
8. The model list skips entries with `active: false`; a missing or inactive
   selected model is `resource_unavailable` during preparation.
9. Not provided: streaming, embeddings (none documented), speech (no Core
   contract), Responses/batch/files/fine-tuning, built-in tools, service tiers.

Choice 10 was proposed 2026-11-28, awaiting owner confirmation.

10. Groq's refusal of a model's own invalid tool call or JSON is classified
    in the transport child from one closed shape only: HTTP 400 on the chat
    POST, `error.type` `invalid_request_error`, a string
    `error.failed_generation`, and `error.code` absent, `tool_use_failed` or
    `json_validate_failed`, within the response size cap. A tool round then
    returns `malformed_proposal` (`proposal_malformed`) so the model can
    repair it; structured and text requests fail as `provider_failed`. The
    body never leaves the child. Every other 400 stays `request_rejected`.

## Verification

From this folder:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

These are focused R&D checks, not release qualification. A disposable Core
home installs, enables and activates the plugin and selects its route.
Live-account behavior, Groq's exact error bodies, creating a connection and
native Windows are unverified.
