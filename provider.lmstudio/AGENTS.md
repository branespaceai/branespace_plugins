# LM Studio Provider Instructions

## Read for the task

Read `README.md`, `plugin.json` and the affected module and tests. For
architecture questions read Core's `docs/adr/README.md`, then the governing
Accepted ADRs: ADR-071, ADR-081, ADR-128, ADR-131, ADR-139, ADR-157 and
ADR-167, plus ADR-159 for function tools. Core is read-only for plugin work.

## Invariants

- Destinations are loopback only (`127.0.0.1`, `[::1]`) with three fixed
  routes in `transport.py`: `GET /api/v1/models`, `POST /v1/chat/completions`
  and `POST /v1/embeddings`. The parent and the child each hold their own copy.
  LM Studio's load, unload and download endpoints must stay unreachable.
- Only loaded instances are named in a request, and the model list is read
  again immediately before each disclosure. Never send `ttl`.
- The optional token is read by requirement name (`api_key`) for each request
  and travels only through the child's stdin frame. Never place it in settings,
  argv, environment, logs, errors, fixtures or tests.
- Failures are closed `capability.provider_failure.v1` codes. Never pass a
  status, body, header or message through, and never retry.
- No dimension, revision, capability or context limit is guessed from a model
  name. Tests never contact a real server. Keep every file printable ASCII with
  LF, at most 1,000 lines, and every directory at most 15 entries.

## Scope choices

Choices 1 to 9 were accepted by the owner on 2026-11-28. Choices 10 and 11 are
proposed 2026-11-28, awaiting owner confirmation.

1. Local process only, mirroring vLLM: a non-loopback LM Studio is rejected
   rather than offered, because ADR-081 requires distinct external-egress
   authority for remote endpoints.
2. Model identifiers are loaded instance identifiers from LM Studio's v1 REST
   list (`loaded_instances[].id`). `lms load` documents a loaded model's
   identifier as its API name; that this is the same `id` is inferred, not
   stated. Unloaded and decision models are not offered; an identifier equal to
   another model's key is withheld. A Just-in-Time reload can still race the
   pre-dispatch check; the README tells users to turn JIT off to exclude it.
3. Metadata comes from `GET /api/v1/models` (LM Studio 0.4.0 or newer). The
   OpenAI-compatible `GET /v1/models` is unused: its response shape is not
   documented.
4. No function tools; see the Core limitation below.
5. Images follow `capabilities.vision`: without it, text is sent with Core's
   notice and image-only requests are rejected unsent. LM Studio documents no
   image error, so there is no post-dispatch image fallback.
6. Input tokens are estimated (request UTF-8 bytes plus per-image reserve,
   default 4,096): LM Studio's HTTP APIs document no counter. Capacity is the
   loaded `context_length` within `max_context_length`; no model revision.
7. Embeddings use explicitly configured revision and dimensions with a
   `provider_managed` identity bound to the URL. Unlike vLLM, inference and
   embeddings share one server URL and one token, since LM Studio serves both.
8. Wire fields follow LM Studio's pages: `max_tokens` (vLLM sends
   `max_completion_tokens`) and documented `response_format`. Embeddings send
   OpenAI's `encoding_format: "float"`, which LM Studio does not document.
9. Not provided: streaming, reasoning effort, Responses, Decisions, native
   chat, Anthropic-compatible and MCP endpoints, and model management.
10. Availability before a request follows what can be read. Inference options
    list loaded instances only when no token is sent. With a token they read
    nothing, because Core resolves options without secrets, and accept a
    well-formed requested identifier unchecked; the scoped account catalog lists
    loaded instances. Embedding options offer configured identities as written,
    without a network call, as in vLLM. The pre-dispatch list read alone refuses
    an unloaded target.
11. Embedding inputs are sent whole in one request, without chunking. ADR-081
    allows provider chunking but forbids omitting text; LM Studio's handling of
    an input longer than the loaded context has not been checked, so server-side
    truncation cannot be ruled out, and the README says so. Chunking would need
    conservative sizing against the loaded `context_length`, committed to the
    preprocessing identity.

## Core limitation and proposal

Function tools: Core's `ModelToolContractCompatibility` requires an exact,
non-wildcard model ID declared at inert registration, and ADR-159 rules that
catalog presence cannot create tool support. LM Studio's models are whatever the
user has loaded, so no static ID can be declared honestly. Proposal for an
ADR-159/131 amendment: let a provider report tool-contract support per exact
target in its content-free options result (as ADR-071's 2026-11-25 clarification
does for `supports_image_input`), from live evidence such as LM Studio's
`capabilities.trained_for_tool_use`, re-checked before every dispatch and
without granting authority.

## Verification

From this folder:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

These are focused R&D checks, not release qualification. Behavior against a
real LM Studio server is unverified until the owner approves such a run.
