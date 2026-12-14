# Fireworks AI Provider Instructions

## Read for the task

Read `README.md`, `plugin.json` and the affected module and tests. For
architecture questions read Core's `docs/adr/README.md`, then the governing
Accepted ADRs: ADR-071, ADR-081, ADR-131, ADR-139 and ADR-167, plus ADR-159
for function tools. Core is read-only for plugin work.

## Invariants

- The only destinations are on `api.fireworks.ai`, pinned in
  `fireworks_provider/transport.py`: the chat URL for POST, the serverless List
  Models URL for GET, and Get Model for GET with a path that is exactly one
  `accounts/<account>/models/<model>` resource name. The parent and the child
  hold their own literal copies. Adding a destination (for example
  `us.api.fireworks.ai`, embeddings or routers) is a scope change.
- `api.valid_model_id` accepts only that resource-name form. Nexus `auto`,
  closed-model IDs, routers, deployments, `#` suffixes and short IDs never
  reach the network; closed-model IDs could leave Fireworks for Anthropic,
  OpenAI or Bedrock.
- Every request carries the fixed `User-Agent` in `fireworks_provider/api.py`.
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
  http.client's private parsing for it. An unanswered or cut Get Model read
  before dispatch is `provider_unavailable`.
- Image bytes are sent only when the model's own card sets
  `supportsImageInput`; tool rounds need `supportsTools`. An omitted flag is
  not a claim.
- No request ends with an assistant message; `tools.chat_payload` refuses to
  build one and the tests pin every exchange shape.
- No context limit, revision or capability is guessed from a model name.
  Static claims cover the four tool-use models Fireworks' recommended-models
  guide names. Model records are read for the fields listed in `README.md`
  only; creator e-mail addresses are never kept or shown.
- Tests never contact Fireworks. Fixtures are synthetic and shaped like the
  documented API. Keep every file printable ASCII with LF, at most 1,000 lines,
  and every directory at most 15 entries.

## Scope choices

Proposed 2026-12-05, awaiting owner confirmation. Vendor facts come from the
pages listed in `README.md`, read 2026-12-05.

1. Function tools are claimed for `accounts/fireworks/models/kimi-k3p1-pro`,
   `deepseek-v4p1-flash-1017`, `glm-5p3` and `minimax-m3` with tools v1,
   contextual v3 and v4. Contextual tools v1 is not declared. Other exact
   models can use a registered contract after Core's reviewed synthetic check.
2. Rounds send `tool_choice: auto` and `parallel_tool_calls: false`; a batch is
   `proposal_batch_unsupported`. Replayed calls use Core's correlation UUID with
   `content: null` and no `index`; a rejected proposal goes back as a labelled
   user-role data message.
3. Images follow the card's `supportsImageInput`: inline PNG, JPEG or GIF data
   URLs; other models get Core's notice; image-only requests to them are
   refused before dispatch.
4. Structured results: schema system instruction plus `json_schema` response
   format for every root type.
5. No reasoning parameters are sent; `reasoning_content` is withheld and not
   replayed.
6. Status map from Fireworks' error-code page: 400, 405, 413 and 422 rejected,
   402 and 429 rate or quota, 403 and 412 access denied, 408 and 504 timeout,
   other 5xx unavailable. 524, which the page does not list, is a CDN origin
   timeout after which the request may have run, so it is `timeout` too, as in
   the Together, Hugging Face and OpenRouter providers.
7. Accounting is estimate-only: native JSON bytes plus a per-image reserve,
   default 10,549 (the largest count in Fireworks' tokens-per-image FAQ).
8. Prepared requests are dispatched without a second card read; direct calls
   read the card before dispatch. The catalog is the first List Models page of
   serverless models with a chat configuration. A malformed row, or a name
   listed more than once, is left out of the catalog (`catalog.catalog_cards`);
   the page's shape and its 200-row bound still apply to the whole page
   (`catalog.catalog_page`), and so does the strict parse (`api.parse_json`):
   one row with a repeated member name, `NaN` or an unreadable integer makes
   the whole page invalid and the catalog unavailable until Fireworks fixes it.
   Keep the parse strict; it also guards every reply. This differs on purpose
   from the Groq template, whose `model_cards` refuses the whole list on any
   bad row: inference never reads the list, only the selected model's own Get
   Model card, checked strictly in `catalog.model_card`, so one unexpected row
   must not hide every model (changed 2026-12-05 after review).
9. Replies must name the requested resource, or for `accounts/fireworks`
   models its short ID, which Fireworks' Nexus docs show in replies.
10. Not provided: streaming, embeddings (other ID forms; follow-up), Nexus,
    routers, deployments, US-only and regional endpoints, service tiers,
    Completions, Responses, Messages, batch and files APIs.

## Verification

From this folder:

```sh
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check .
```

Live-account behavior, the real Get Model and List Models bodies, the reply
`model` value, Fireworks' exact error bodies beyond the captured 401, creating
a connection and native Windows are unverified.
