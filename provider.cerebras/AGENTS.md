# Cerebras Provider Instructions

## Read for the task

Read `README.md`, `plugin.json` and the affected module and tests. For
architecture questions read Core's `docs/adr/README.md`, then the governing
Accepted ADRs: ADR-071, ADR-081, ADR-131, ADR-139 and ADR-167, plus ADR-159
for function tools. Core is read-only for plugin work.

## Invariants

- The only destinations are the two fixed `https://api.cerebras.ai/v1` URLs in
  `cerebras_provider/transport.py`, each paired with one method; the parent
  and the child hold their own copies. Adding a destination (for example the
  keyless public model list) is a scope change.
- The API key is read by requirement name for each request and travels only
  through the child's stdin frame. Never place it in settings, argv,
  environment, logs, errors, fixtures or tests.
- Failures are closed `capability.provider_failure.v1` codes. Never pass a
  status, body, header, message or retry delay through, and never retry. A 200
  body cut short, or one that does not decode when only the connection's close
  ended it, is `transport_failed`; the child's frame says whether a length or
  chunked framing proved the end. One cut stays unseen: http.client reads a
  lone leading "0" left by a cut inside a zero-padded chunk size or
  Content-Length as a real zero, so that cut counts as proven; the plugin does
  not override http.client's private parsing for it.
- No request ends with an assistant message. A rejected proposal goes back as
  a labelled user-role data message, every replayed call is answered at once
  by its tool message, and the codec refuses an unsettled proposal.
- The model-list read before dispatch sends no content: a timeout, a network
  failure or a list that may have been cut is `provider_unavailable` there,
  never `timeout` or `transport_failed`.
- Core's prepared request is consumed before the connection is resolved, so a
  refusal after it is a definite `access_denied` with nothing sent.
- No context limit, revision or capability is guessed from a model name or
  from an undocumented list field. Static claims cover the two documented
  Shared Inference tool models; `gpt-oss-120b` receives Core's image notice.
- Tests never contact Cerebras. Fixtures are synthetic and shaped like the
  documented API. Keep every file printable ASCII with LF, at most 1,000
  lines, and every directory at most 15 entries. Tests pin each disclosure,
  not whole sentences of public copy.

## Scope choices

Proposed 2026-12-05 for version 0.1.0, awaiting owner review.

1. Function tools are claimed for `gpt-oss-120b` and `qwen-3.8-27b`, the
   Shared Inference models in Cerebras's tool calling guide, with tools v1,
   contextual v3 and v4. Contextual tools v1 is not declared, since it
   requires an artifact and `gpt-oss-120b` takes no images. Dedicated
   Inference endpoints (addressed by endpoint ID) are not claimed.
2. Rounds send `parallel_tool_calls: false` and `tool_choice: auto`; replayed
   calls use Core's correlation UUID as the call ID. Cerebras's API version 2
   requires each call to be followed at once by its tool result.
3. Images: PNG and JPEG data URIs only (Cerebras documents no other format);
   others are `request_rejected` before dispatch. `gpt-oss-120b` gets Core's
   notice; all other models receive the images. No post-dispatch fallback.
4. Structured results use a schema system instruction, plus
   `response_format: json_object` for object roots on the two models the
   structured outputs guide documents. Strict `json_schema` is not used.
5. No reasoning parameters are sent; the separate `reasoning` field is
   withheld.
6. Context facts are not reported. The authenticated list documents none, and
   the keyless public list's limits do not follow the account tier. Core's
   fallback or the user's per-model override applies.
7. HTTP 402 (payment required) and 429 map to `rate_or_quota_limited`; 408
   and 504 to `timeout`; 500-599 to `provider_unavailable`; a 2xx other than
   200 to `provider_failed`. No 400 body is interpreted.
8. Accounting is estimate-only: native JSON bytes plus a per-image reserve,
   default 2,304 (the documented `qwen-3.8-27b` maximum per image).
9. Not provided: streaming, embeddings (none documented), service tiers,
   reasoning effort, prompt-cache keys.

## Verification

From this folder:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

These are focused checks with synthetic responses, not release qualification.
Live-account behavior, the authenticated list's shape, Cerebras's exact error
bodies, creating a connection and native Windows are unverified.
