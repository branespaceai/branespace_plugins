# NVIDIA NIM Provider Instructions

## Read for the task

Read `README.md`, `plugin.json` and the affected module and tests. For
architecture questions read Core's `docs/adr/README.md`, then the governing
Accepted ADRs: ADR-071, ADR-081, ADR-131, ADR-139 and ADR-167, plus ADR-159
for function tools. Core is read-only for plugin work.

## Invariants

- The only destinations are the two fixed `https://integrate.api.nvidia.com/v1`
  URLs in `nvidia_nim_provider/transport.py`, each paired with one method; the
  parent and the child hold their own copies. There is no base-URL setting:
  self-hosted NIM would send the NVIDIA key to a user-entered host and is a
  scope change for the owner.
- The API key is read by requirement name for each request and travels only
  through the child's stdin frame. Never place it in settings, argv,
  environment, logs, errors, fixtures or tests.
- Failures are closed `capability.provider_failure.v1` codes. Never pass a
  status, body, header, message, request ID or retry delay through, and never
  retry. A 202 (pending) is `timeout`: the plugin never polls. A 200 body cut
  short, or one that does not decode when only the connection's close ended
  it, is `transport_failed`; the child's frame says whether a length or
  chunked framing proved the end. One cut stays unseen: http.client reads a
  lone leading "0" left by a cut inside a zero-padded chunk size or
  Content-Length as a real zero, so that cut counts as proven; the plugin does
  not override http.client's private parsing for it.
- No request ends with an assistant message. A rejected proposal goes back as
  a labelled user-role data message, every replayed call is answered at once
  by its tool message, and the codec refuses an unsettled proposal.
- Preparation is local: it reads nothing from NVIDIA and does not use the key.
  The model list is undocumented and incomplete, so it never gates a request.
- Core's prepared request is consumed before the connection is resolved, so a
  refusal after it is a definite `access_denied` with nothing sent.
- No context limit, revision or capability is guessed from a model name or
  from an undocumented list field. The static tool claim covers only
  `nvidia/nemotron-3.5-super-vl-120b-a12b`;
  `nvidia/nemotron-3.5-bolt-e4b` receives Core's image notice. The only
  reported limits are those two models' documented `max_tokens` caps.
- Request bodies carry only documented fields: most reference schemas refuse
  unknown fields. Text-only content is one string.
- Tests never contact NVIDIA. Fixtures are synthetic and shaped like the
  documented API. Keep every file printable ASCII with LF, at most 1,000
  lines, and every directory at most 15 entries. Tests pin each disclosure,
  not whole sentences of public copy.

## Scope choices

Proposed 2026-12-05 for version 0.1.0, awaiting owner review.

1. Hosted API catalog only (`integrate.api.nvidia.com`). Self-hosted NIM is
   not supported (kept as proposed; an owner decision): NIM itself has no
   API-key authentication, so it would need a separate connection type with
   its own address rules and no NVIDIA key.
2. Function tools are claimed for `nvidia/nemotron-3.5-super-vl-120b-a12b`
   only, with tools v1, contextual v3 and v4: its reference documents tools,
   `tool_choice`, `parallel_tool_calls`, system and tool messages and images.
   `nvidia/nemotron-3.5-bolt-e4b` is not claimed (`stg/` model ID in its
   reference, `skip_special_tokens: false` needed for tool parsing).
3. Rounds send `parallel_tool_calls: false` and `tool_choice: auto`; replayed
   calls use Core's correlation UUID as the call ID and are answered at once.
4. Images: PNG and JPEG data URIs only (no formats are documented); others
   are `request_rejected` before dispatch. Bolt gets Core's notice; all other
   models receive the images. No post-dispatch fallback.
5. Structured results use a schema system instruction, plus
   `response_format: json_object` for object roots on super-vl and bolt, whose
   references document it. `json_schema` mode is not used.
6. No reasoning parameters are sent; `reasoning_content` is withheld.
7. No context window is reported; Core's fallback or the user's per-model
   override applies. The documented `max_tokens` caps are reported as output
   token limits, in preparation and in the catalog rows: 131,072 for
   `nvidia/nemotron-3.5-super-vl-120b-a12b` and 65,536 for
   `nvidia/nemotron-3.5-bolt-e4b`. Core's prepared requests never ask for
   more, but Core passes some callers' own `max_output_tokens` through
   unprepared (memory retention, for one). Dispatch therefore refuses a larger
   `max_tokens` for these models as `request_rejected`, after consuming any
   prepared request and before sending anything. Other models report none,
   even where their references state a cap.
8. HTTP 402 and 429 map to `rate_or_quota_limited`; 202, 408 and 504 to
   `timeout`; other 500-599 to `provider_unavailable`; other 2xx to
   `provider_failed`. No 400 body is interpreted. A 202 (result pending) is
   reported as `timeout` and never polled or resent (kept as proposed).
9. Accounting is estimate-only: native JSON bytes plus a per-image reserve,
   default 4,096 (a placeholder; NVIDIA documents no per-image cost).
10. Not provided: streaming, polling, embeddings (`/v1/embeddings` needs
    `input_type`), video and audio, reasoning controls.
11. Reply model (proposed, an owner decision): NVIDIA's ChatCompletion schema
    marks the reply's `model` optional and says it may differ from a requested
    alias. A reply without `model` is accepted; a reply that names a model must
    name exactly the requested ID, or it fails as `provider_failed`.
12. Account catalog (an owner decision): every row NVIDIA lists is offered.
    NVIDIA is expected to refuse an embedding model for chat (unverified: only
    the keyless list was read). Guard and translation models answer a chat
    request with a verdict or a translation, not a general answer (LLM APIs
    page, read 2026-12-05).

## Verification

From this folder:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

These are focused checks with synthetic responses, not release qualification.
Live-account behavior, schema enforcement, the reply's `model` field, exact
error bodies, creating a connection and native Windows are unverified.
