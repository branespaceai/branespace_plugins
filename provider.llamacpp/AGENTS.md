# llama.cpp Provider Instructions

## Read for the task

Read `README.md`, `plugin.json` and the affected module and tests. For
architecture questions read Core's `docs/adr/README.md`, then the governing
Accepted ADRs: ADR-071, ADR-081, ADR-128, ADR-131, ADR-139, ADR-157 and
ADR-167, plus ADR-159 for function tools. Core is read-only for plugin work.

## Invariants

- Destinations are loopback only (`127.0.0.1`, `[::1]`) with four fixed routes
  in `transport.py`: `GET /v1/models`, `GET /props`,
  `POST /v1/chat/completions` and `POST /v1/embeddings`. The parent and the
  child each hold their own copy. Model management, `POST /props`, `/slots`,
  `/tools` and every other llama-server endpoint must stay unreachable, and no
  query string is ever sent.
- Only a single-model server is used, and the plugin never calls a model load,
  unload or download endpoint. The model list and `/props` are read again
  immediately before each disclosure; the requested model must be the one
  listed model. Router mode (a `status` field, or not exactly one model)
  offers nothing and sends nothing. A server that restarts in router mode just
  before a request can still load and unload models (scope choice 11).
- Each server has its own URL, token switch and token (`api_key`,
  `embedding_api_key`), read by requirement name for each request and carried
  only through the child's stdin frame. The embedding server never inherits
  the chat server's address or token. Never place a token in settings, argv,
  environment, logs, errors, fixtures or tests.
- Failures are closed `capability.provider_failure.v1` codes. Never pass a
  status, body, header or message through, and never retry. A 200 body cut
  short, or one that does not decode when only the connection's close ended
  it, is `transport_failed`; the child's frame says whether a length or
  chunked framing proved the end. One cut stays unseen: http.client reads a
  lone leading "0" left by a cut inside a zero-padded chunk size or
  Content-Length as a real zero, so that cut counts as proven; the plugin does
  not override http.client's private parsing for it. A metadata read that
  times out, cannot connect or gets a body that may have been cut is
  `provider_unavailable` instead. A connection Core cannot resolve, settings
  that name no usable loopback server, or a missing, revoked or malformed key
  while authentication is required is `access_denied`, with nothing read or
  sent.
- Core's prepared request is released before the connection is resolved.
- No request ends with an assistant message: after a rejected proposal's
  observation the fixed user turn `CONTINUE_AFTER_EXCHANGE` follows.
- No dimension, revision, capability or context limit is guessed from a model
  name. Tests never contact a real server. Keep every file printable ASCII
  with LF, at most 1,000 lines, and every directory at most 15 entries. Tests
  pin each disclosure, not whole sentences of public copy.

## Scope choices

Proposed 2026-12-05 for version 0.1.0, awaiting owner review.

1. Local process only, as in provider.lmstudio: a non-loopback server is
   rejected, because ADR-081 requires distinct external-egress authority for
   remote endpoints. Default `http://127.0.0.1:9931`, llama-server's
   documented listener.
2. Single-model servers only. Router mode loads a named model on demand
   (autoload is on by default), which this plugin must never trigger.
3. Metadata comes from `GET /v1/models` (identifier, `architecture`,
   `meta.n_ctx_train`) and `GET /props` (`default_generation_settings.n_ctx`,
   `modalities.vision`). Capacity is the slot context within the training
   context; no model revision.
4. Images: PNG, JPEG and GIF only (stb_image has no WebP). They are sent only
   when every present report agrees the model reads images; otherwise Core's
   notice. No post-dispatch image fallback.
5. Function tools: no static model claims; Core's synthetic check decides.
   llama.cpp documents function calling for all models (native or generic
   handlers) and no per-model flag, so no gate like LM Studio's
   `trained_for_tool_use`. Rounds send `parallel_tool_calls: false`.
6. Structured results use the documented OpenAI `json_schema` wrapper.
7. Input tokens are estimated (request UTF-8 bytes plus a per-image reserve,
   default 4,096). The documented `POST /v1/chat/completions/input_tokens`
   counter is not used yet.
8. Embeddings use a separate server (`embedding_base_url`, default
   `http://127.0.0.1:9932`, this plugin's choice) because a llama-server
   serves one model and Core keeps one default connection per type. Identity
   is explicitly configured revision and dimensions, `provider_managed`, bound
   to the embedding URL. Inputs are sent whole.
9. HTTP 408 and 504 are `timeout`; 400, 409, 413 and 422 `request_rejected`;
   other 5xx `provider_unavailable`; any status other than 200, including
   other 2xx, `provider_failed` unless mapped above.
10. Not provided: router mode, streaming, the token counter, reasoning and
    template controls, other endpoints, audio and video, HTTPS and UNIX
    sockets. The transport carries one framed result per request; there is
    no streaming path.
11. Chat bodies keep sending `model`, as llama-server's OpenAI-compatible API
    expects. A server started with `--sleep-idle-seconds` reloads its own
    model when a request wakes it; that is the server's doing, not a switch.
    Known race (kept as proposed): if a server restarts in router mode between
    the fresh read and the `POST`, the router may load the named model
    (autoload is on by default) and, already holding `--models-max` models,
    unload its least recently used one. This version does not close the gap,
    because the plugin sends no query string. llama-server documents a
    per-request `?autoload=false` for routed requests that could close it;
    adding it is an owner decision.
12. Context facts keep `requires_runtime_allocation=True` (kept as proposed):
    the slot context `n_ctx` is the runtime allocation. The facts are read at
    preparation; at dispatch only the served model is checked again, so a
    server restarted with a smaller context in between keeps the prepared
    budget and may refuse the request (kept as proposed).
13. Tool replay (kept as proposed): a rejected proposal's observation is an
    assistant-role message, so after it two assistant messages can be
    adjacent (the observation and the next call). Chat templates that require
    strict role alternation refuse such a round.

## Verification

From this folder:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

These are focused checks with synthetic responses, not release qualification.
Behavior against a live llama.cpp server is unverified.
