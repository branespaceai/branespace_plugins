# Hugging Face Inference Providers Instructions

## Read for the task

Read `README.md`, `plugin.json` and the affected module and tests. For
architecture questions read Core's `docs/adr/README.md`, then the governing
Accepted ADRs: ADR-071, ADR-081, ADR-131, ADR-139 and ADR-167, plus ADR-159
for function tools. Core is read-only for plugin work.

## Invariants

- The only destinations are the two fixed `https://router.huggingface.co/v1`
  URLs in `huggingface_provider/transport.py`: chat completions for POST and
  the model list for GET. The parent and the child hold their own literal
  copies. Adding a destination (for example the single-model list path,
  embeddings, Responses, a provider's own route or Hugging Face's MCP server)
  is a scope change.
- Every request carries the fixed `User-Agent` in `huggingface_provider/api.py`.
  The plugin never sends `X-HF-Bill-To` or any other routing header.
- The token is read by requirement name for each request and travels only
  through the child's stdin frame. Never place it in settings, argv,
  environment, logs, errors, fixtures or tests.
- Failures are closed `capability.provider_failure.v1` codes. Never pass a
  status, body, header, message or retry delay through, and never retry. A 2xx
  body cut short, or one that does not decode when only the connection's close
  ended it, is `transport_failed`; the child's frame says whether a length or
  chunked framing proved the end. One cut stays unseen: http.client reads a lone
  leading "0" left by a cut inside a zero-padded chunk size or Content-Length as
  a real zero, so that cut counts as proven; the plugin does not override
  http.client's private parsing for it. An unanswered or cut model-list read
  before dispatch is `provider_unavailable`.
- Nothing is sent until the router's list has been checked: the model is
  listed; a provider suffix names a provider the list shows for it, spelled as
  the list spells it, with status `live`; image bytes go only to a model whose
  `input_modalities` include `image`; a tool round needs `supports_tools: true`
  from every provider in the route; `response_format` stays only with
  `supports_structured_output: true` from every provider in the route. An
  omitted field is never a claim.
- Only the selected model's own row is evidence for a request, and it is checked
  strictly in `catalog.selected_row`: a malformed row for it, or the model
  listed twice, fails closed before anything is sent. A malformed or duplicated
  row for another model is left out of the account catalog
  (`catalog.catalog_rows`) and does not block a request, as long as the whole
  response is valid JSON. The strict parse (`api.parse_json`), the list's
  envelope and its 4,096-row bound apply to the whole list, so one row anywhere
  with a repeated member name, `NaN` or an unreadable integer fails every
  request, and the catalog, until Hugging Face fixes it. Keep the parse strict;
  it also guards every reply. This differs on purpose from the Groq template,
  whose `model_cards` refuses the whole list on any bad row: Groq's list holds
  only models Groq serves itself, while the router's list spans many third-party
  providers and changes often, so one unexpected row for another model must not
  disable every model (changed 2026-12-05 after review).
- The route comes from `catalog.route`, which the catalog, preparation and
  direct calls share. For an ID without a suffix or with a policy suffix it is
  every provider listed for the model, whatever its status, because the router
  may pick or fail over to a provider that recovers after preparation; at least
  one must be live. A pinned provider, which must be live, is its own route.
  Limits and features are judged over the route only: context facts
  (`catalog.context_facts`) are the smallest limit any provider in it reports,
  where omitted, null or 0 is not counted and a limit is unknown only when no
  provider in the route reports it, and a feature counts only with an explicit
  true from every provider in it (`catalog.route_supports`). Never use one
  provider's larger limit or feature when another provider in the route reports
  less.
- No request ends with an assistant message; `tools.chat_payload` refuses to
  build one and the tests pin every exchange shape, including image removal.
- No context limit, revision or capability is guessed from a model name. The
  static claim covers `deepseek-ai/DeepSeek-V4.1-Flash` only. The list is read
  for the fields listed in `README.md` only; prices, latency and uptime are
  never kept or shown.
- Tests never contact Hugging Face. Fixtures are synthetic or come from the
  captured list excerpt, values unchanged. Keep every file printable ASCII
  with LF, at most 1,000 lines, and every directory at most 15 entries.

## Scope choices

Proposed 2026-12-05, awaiting owner confirmation. Vendor facts come from the
pages listed in `README.md`, read 2026-12-05.

1. Function tools are claimed for `deepseek-ai/DeepSeek-V4.1-Flash`, the model
   every example in Hugging Face's function-calling guide uses, with tools v1,
   contextual v3 and v4. Contextual tools v1 is not declared. Other exact model
   IDs, suffixed forms included, can use a registered contract after Core's
   reviewed synthetic check.
2. Model IDs: `namespace/model`, `:fastest`, `:cheapest` and `:<provider>`
   with the list's provider spelling. The providers page's shorter spellings
   (`:fireworks`, `:featherless`) and OpenRouter words such as `:online` are
   refused before dispatch.
3. Routes: no suffix or a policy suffix may reach every listed provider,
   whatever its status, and needs at least one live; a provider suffix reaches
   that provider only, which must be live. Limits follow the smallest value any
   provider in the route reports (reviewed 2026-12-05: a provider without a
   value is not counted), and tool support and structured output count only when
   every provider in the route reports them (changed 2026-12-06 after review,
   for limits and then for features, so that a status change never moves either
   and a request fits a provider that recovers after preparation). The catalog
   offers each well-formed unpinned ID with at least one live provider as
   `account_available`, with the same route and facts its preparation reports.
   The list is read at every preparation, so a provider added, dropped or
   reporting new limits between discovery and preparation can make Core refuse
   that preparation; the README says so.
4. Tool rounds send `tool_choice: auto` and no `parallel_tool_calls` (absent
   from Hugging Face's specification); a batch is `proposal_batch_unsupported`.
   A route with any provider lacking tool support is `request_rejected`.
   Replayed calls use Core's correlation UUID with no `index`; tool results
   carry no `name`; a rejected proposal goes back as a labelled user-role data
   message.
5. Images: inline PNG or JPEG data URLs only, to models the list marks as
   taking images. Other models get Core's notice before dispatch; image-only
   requests to them are refused.
6. Structured results: schema system instruction plus non-strict
   `json_schema` for object roots when the whole route reports structured
   output; instruction only otherwise. `json_object` is never used.
7. No reasoning parameters are sent; reasoning fields are withheld and not
   replayed.
8. Status map (Hugging Face documents none; unverified): 400, 413 and 422
   rejected, 402 and 429 rate or quota, 408, 504 and 524 timeout, other 5xx
   unavailable.
9. Accounting is estimate-only: native JSON bytes plus a per-image reserve,
   default 10,549 (the largest count in Fireworks' tokens-per-image FAQ, a
   provider the router uses).
10. The reply `model` is not compared with the request, because Hugging Face
    documents no rule for routed replies; it must be text if present. Prepared
    requests are dispatched without a second list read; direct calls read the
    list before dispatch.
11. Not provided: streaming, embeddings (no dimensions or revisions per model;
    follow-up), Hugging Face's MCP server, Responses and Messages APIs,
    organization billing, media generation, reasoning and sampling controls.

## Verification

From this folder:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

Live-account behavior, whether the list differs when a token is sent, the
suffix spellings the router accepts, inline image data URLs, real error
statuses and bodies, the reply `model` value, tool and structured-output
behavior through the router, creating a connection and native Windows are
unverified.
