# Together AI Provider Instructions

## Read for the task

Read `README.md`, `plugin.json` and the affected module and tests. For
architecture questions read Core's `docs/adr/README.md`, then the governing
Accepted ADRs: ADR-071, ADR-081, ADR-131, ADR-139 and ADR-167, plus ADR-159
for function tools. Core is read-only for plugin work.

## Invariants

- The only destinations are the two fixed `https://api.together.ai/v1` URLs in
  `together_provider/transport.py`, each paired with one method; the parent and
  the child hold their own copies. Adding a destination (for example
  `us-api.together.ai` or embeddings) is a scope change.
- Every request carries the fixed `User-Agent` in `together_provider/api.py`.
  Together's edge refused Python's default urllib agent (HTTP 403, Cloudflare
  error 1010) on 2026-12-05.
- The API key is read by requirement name for each request and travels only
  through the child's stdin frame. Never place it in settings, argv,
  environment, logs, errors, fixtures or tests.
- Failures are closed `capability.provider_failure.v1` codes. Never pass a
  status, body, header, message or retry delay through, and never retry. A 2xx
  body cut short, or one that does not decode when only the connection's close
  ended it, is `transport_failed`; the child's frame says whether a length or
  chunked framing proved the end. One cut stays unseen: http.client reads a lone
  leading "0" left by a cut inside a zero-padded chunk size or Content-Length as
  a real zero, so that cut counts as proven; the plugin does not override
  http.client's private parsing for it. An unanswered or cut model list during
  preparation is `provider_unavailable`.
- Only the selected model's own row in the model list is evidence for
  preparation, and it is checked strictly in `catalog.require_model`: a
  malformed row for it, or the model listed twice, fails closed before anything
  is sent. A malformed or duplicated row for another model is left out of the
  account catalog (`catalog.catalog_cards`) and does not block a request, as
  long as the whole response is valid JSON. The strict parse (`api.parse_json`),
  the list's shape and its 4,096-row bound apply to the whole list, so one row
  anywhere with a repeated member name, `NaN` or an unreadable integer fails
  preparation, and so every prepared request, and the catalog, until Together
  fixes it. Only preparation and the catalog read the list; a request dispatched
  without preparation does not. Keep the parse strict; it also guards every
  reply. This differs on purpose from the Groq template, whose `model_cards`
  refuses the whole list on any bad row: Groq's list holds only models Groq
  serves itself, while Together's covers every model type (its legacy SDK names
  chat, language, code, image, embedding, moderation, rerank, audio, transcribe
  and video) and changes as models are added and deprecated, so one unexpected
  row for another model must not disable every model (changed 2026-12-05 after
  review).
- No request ends with an assistant message; `tools.chat_payload` refuses to
  build one and the tests pin every exchange shape.
- No context limit, revision or capability is guessed from a model name. Static
  claims cover the four models Together's function-calling guidance names (its
  serverless table marks every chat model as function-calling; those qualify
  through Core's check); the three outside the vision-model table on Together's
  serverless models page receive Core's image notice.
- Tests never contact Together. Fixtures are synthetic and shaped like the
  documented API. Keep every file printable ASCII with LF, at most 1,000 lines,
  and every directory at most 15 entries.

## Scope choices

Proposed 2026-12-05, awaiting owner confirmation. Vendor facts come from the
pages listed in `README.md`, read 2026-12-05.

1. Function tools are claimed for `zai-org/GLM-5.3`, `zai-org/GLM-5.3-Flash`,
   `deepseek-ai/DeepSeek-V4.1-Flash-1017` and `Qwen/Qwen3.5-9B` with tools v1,
   contextual v3 and v4: the models the function-calling guidance names, not
   every chat model the serverless table marks as function-calling. Contextual
   tools v1 is not declared. Other exact model IDs can use a registered
   contract after Core's reviewed synthetic check.
2. Rounds send `tool_choice: auto` and no `parallel_tool_calls` (documented for
   the Responses API only); a batch is `proposal_batch_unsupported`. Replayed
   calls use Core's correlation UUID and `index: 0`; a rejected proposal goes
   back as a labelled user-role data message.
3. Images: inline PNG or JPEG data URLs only. The three claimed models outside
   the vision-model table on Together's serverless models page get Core's
   notice before dispatch; image-only requests to them are refused.
4. Structured results: schema system instruction plus non-strict
   `json_schema` for object roots; instruction only for other roots.
5. No reasoning parameters are sent; `reasoning` and `reasoning_content` are
   withheld and not replayed.
6. Status map from Together's error-code page: 400 and 413 rejected, 402 and
   429 rate or quota, 408, 504 and 524 timeout, other 5xx unavailable.
7. Accounting is estimate-only: native JSON bytes plus a per-image reserve,
   default 6,404 (Together's largest documented image bill).
8. The model list is read as a bare array (legacy SDK) or a list envelope; the
   catalog offers rows typed `chat`; any listed ID passes preparation.
9. Replies must echo the requested model exactly, including after Together's
   documented redirects of deprecated IDs.
10. Not provided: streaming and passthrough models, embeddings (dedicated
    only), dedicated and US-only endpoints, Responses, batch and media APIs.

## Verification

From this folder:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

Live-account behavior, the model list's real shape, Together's exact error
bodies, creating a connection and native Windows are unverified.
