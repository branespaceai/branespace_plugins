# AGENTS.md - OpenRouter provider

## Read for the task

1. Read `README.md`, `plugin.json`, the modules under `openrouter_provider/` and
   the directly affected tests.
2. For product philosophy, read Core's `docs/vision/VISION.md`. Before changing
   trust, credentials, egress, routing or failure handling, read Core's
   `.github/SECURITY.md` and the governing Accepted ADRs: ADR-071 (model
   inference contract), ADR-081 (provider runtime boundary), ADR-131 (account
   catalogue), ADR-139 (closed provider-failure codes) and ADR-167 (operational
   failures). ADR-148 applies only if image generation or Web search is added.
3. `provider.vllm` (Chat Completions translation, image input, structured
   results, tests) and `provider.anthropic` / `provider.openai` (cloud account
   connection, `api_key` secret, account catalogue, failure mapping, transport
   custody tests) are the templates. They are patterns, not authority, and this
   plugin never imports them.
4. Pin OpenRouter facts from its current official documentation and cite the
   page in `README.md`.

## Scope (accepted by the owner on 2026-11-28)

The owner approved building this plugin on 2026-11-27 and accepted this scope,
proposed on 2026-11-27, on 2026-11-28.

- One provider, `ai.branespace.provider.openrouter.default`, `cloud_api` /
  `external_provider`, for `model.infer.v1`, `model.infer.contextual.v1` (inline
  PNG/JPEG/WebP/GIF images) and `model.infer.structured.v1`, through
  `POST https://openrouter.ai/api/v1/chat/completions`, non-streaming.
- One account connection with one required `api_key` secret and no endpoint
  setting.
- Discovery: the scoped account catalogue `GET /models/user?limit=256` (at most
  256 records, 10 seconds, 4 MiB, one request, no retry) plus pure options that
  accept any exact routable model ID entered by hand. No bundled model list.
- One content-free model-card read, `GET /model/{author}/{slug}`, before
  preparation and before dispatch.
- The 2026-11-30 function-tool extension is specified below.
- Not in this version: `model.embed`, image generation, Web
  search, files, audio, video, streaming.

## Judgment calls

Each call was proposed on 2026-11-27 and accepted by the owner on 2026-11-28,
except the one marked "proposed 2026-11-28, awaiting owner confirmation".

- **Privacy default.** Every request sends `provider.data_collection: "deny"`
  and `provider.zdr: true` unless the connection relaxes them. This is the most
  restrictive documented routing and makes many models unavailable; per-request
  limits can only narrow account settings. Alternative: deny data collection
  only, with ZDR opt-in.
- **No app attribution.** `HTTP-Referer`, `X-OpenRouter-Title`, `X-Title` and
  `X-OpenRouter-Categories` are never sent, and neither are `user`,
  `session_id`, `metadata` or `trace`.
- **Prompt compression off.** OpenRouter compresses prompts by default on
  endpoints with 8,192 or fewer context tokens by removing middle messages.
  Every request sends `plugins: [{"id": "context-compression", "enabled": false}]`,
  so input is never silently truncated; an oversized prompt fails explicitly.
- **Refused model IDs.** Presets (`@preset`, `model@preset`), rolling `~`
  aliases, `:online` (Web search), `:batch`, unknown suffixes and the
  `openrouter/` namespace (routers and cloaked models) are refused by name;
  routers are also refused by catalogue evidence (`Router` tokenizer or `-1`
  price sentinel), and so are models without the Chat Completions endpoint.
  Evidence in an unexpected shape counts as unknown, not as a refusal.
  Allowed suffixes: `:free`, `:nitro`, `:floor`, `:exacto`, `:thinking`,
  `:extended`.
- **Models that always search the Web are refused by author: Perplexity
  (proposed 2026-11-28, awaiting owner confirmation).** Accepted with the
  scope: models whose ordinary inference sends the prompt on to a search
  service are refused. The evidence changed. The accepted card rule
  (`web_search_options` among the supported parameters, or a non-zero
  `pricing.web_search`) is withdrawn: the 2026-11-28 review showed it refuses
  flagship models such as `openai/gpt-4o` and `anthropic/claude-sonnet-4.5`.
  OpenRouter documents both fields as an optional, separately priced search
  that runs only with `:online`, the `web` plugin or the `openrouter:web_search`
  server tool, none of which this plugin sends; 198 of the 476 public models
  priced `web_search` on 2026-11-28. OpenRouter lists all Perplexity models as
  having search built into their API, so `perplexity/...` is refused by name,
  like the `openrouter/` namespace (`api.REFUSED_AUTHORS`). No card field marks
  a model that always searches, so such a model from another author is not
  detected; on 2026-11-28 the public list had none outside Perplexity's five
  Sonar models. Alternative: refuse no model for search beyond `:online`, and
  state in the README that Perplexity models search the web.
- **Response model names.** A response may name the requested ID, the card's
  ID, its `canonical_slug`, or those without a suffix; anything else fails. The
  canonical slug is reported as the model revision in the context facts.
- **Prepared request released first.** On the prepared path the handler takes
  the prepared request from Core before any network read, as every template
  does, and then reads the model card. Core turns a returned failure with an
  unreleased prepared request into `outcome_unknown`, so a card failure, a
  refusal or a dropped image modality must happen after release to stay a typed,
  known failure; nothing is sent in those cases. The consequence: an alias that
  OpenRouter retargets between preparation and dispatch is not detected (see the
  second Core limitation below).
- **Image support from the card only.** `architecture.input_modalities` decides.
  Text-only models get Core's "[Image input unavailable for this model.]" notice
  instead of the image before dispatch; image-only requests are refused. The
  templates' second send after a definitive image refusal is not used, because
  OpenRouter documents no such refusal and error text is never reinterpreted.
- **Estimated accounting.** OpenRouter documents no token counter: serialized
  UTF-8 bytes plus a configured per-image reserve (default 4,096, exact-model
  JSON overrides), labelled estimated. The card's `context_length` is the
  context window; no output limit is claimed, because `top_provider` describes
  one endpoint, not the route.
- **Structured results by instruction only.** The schema goes in a system
  message and Core validates the result. `response_format` is not sent: it is a
  soft routing preference unless `require_parameters` is set, which would also
  filter on every other parameter, and strict-schema handling differs by
  upstream provider.
- **Reasoning effort.** A connection setting (overridable per profile) sent as
  `reasoning: {effort}` only when the card's `reasoning.supported_efforts`
  lists that exact level. Reasoning text and details are discarded.
- **Failure mapping.** 402 (insufficient credits) is `rate_or_quota_limited`;
  524 (edge timeout) is `timeout`; 503, which OpenRouter also uses when no
  provider meets the routing limits, stays `provider_unavailable` because the
  status alone cannot tell it from an outage. Errors inside HTTP 200 bodies are
  classified by their numeric `code` only.
- **No embeddings yet**, although OpenRouter documents `POST /embeddings`: one
  embedding model may be served by several upstream providers with different
  quantization, so an honest vector-space identity needs a pinned provider
  (`provider.only` with `allow_fallbacks: false`) and an explicit
  revision/dimensions setting, as `provider.vllm` does. Proposed as a follow-up.
- **Transport input ceiling.** 104 MiB per framed request, as in
  `provider.vllm`, so the largest admitted images (16 MiB in total) and long
  text fit after double base64 framing.

## Reviewed function tools

Register only the implemented exact tool contracts. Core owns the operator's
synthetic check and the exact-model compatibility receipt. A current card must
list `tools` and the request must set `provider.require_parameters` at the
privacy level selected for the connection. Keep each tool round stateless.
Core's settled exchange may enter a fresh request as untrusted data at
assistant priority. Preserve the separation between Engine instructions and
exchange data. End every tool round with the fixed user turn
`CONTINUE_AFTER_EXCHANGE`: OpenRouter treats a last assistant message as a
prefill, which Claude 4.6 and later reject with HTTP 400 (found 2026-12-04).
Return at most one native client-function proposal to Core.

## Core limitation and proposal: refusing a changed model before release

Core's prepared-request custody checks a model revision only inside the release
call (`consume_prepared_model_request(..., model_revision=...)`). A mismatch
raises and leaves the request unreleased, and the membrane then reports the
invocation as `outcome_unknown`, although nothing was sent. A provider therefore
cannot use that check to refuse a retargeted alias with a typed result, and this
plugin does not pass a revision when it releases the request. Proposal for a
Core decision: treat a revision refusal inside custody like the existing
authority refusal, as a known pre-release refusal with a typed code such as
`resource_unavailable`, or expose the prepared facts' revision so a provider can
compare it after release.

## Repository invariants

- **Fixed destinations.** Only the three URLs above, each with its own method,
  are reachable; the parent and the child each check an exact allowlist.
  Redirects are rejected and ambient proxies ignored. Adding a host, path,
  query, header, OpenRouter plugin, provider-routing field or request field needs
  an owner decision recorded here, with tests and documents updated together.
- **Secrets.** The key comes only from the connection's `api_key` requirement
  and travels through the child's stdin frame. It never appears in settings,
  argv, environment, logs, errors, fixtures or tests.
- **Failures.** Only `capability.provider_failure.v1` codes leave the plugin;
  no status, message, body, header or provider code. No automatic retry, model
  substitution or provider fallback beyond OpenRouter's own routing.
- **No cross-plugin imports.** Copy what is needed from a template; never import
  another plugin.
- **Files.** Printable ASCII and LF only; at most 15 entries per directory and
  1,000 lines per file. `runtime_artifacts` lists exactly the package modules.
- **Versioning.** Any changed manifest or runtime-artifact byte requires a new
  plugin version.
- **Boundaries.** Never change Core, its ADRs, docs or onboarding list, or
  another plugin, from here. The native app installs only its bundled starter
  plugins (Core `branespace/app/runtime/desktop/catalog.py`), so this plugin is
  installed from a Registry once published (ADR-176), or for local development
  with `branespace plugins` and this repository as an explicit
  `--plugin-source-root` (see README). First-run setup offers OpenRouter when
  the package is installed or an explicit source root contains it. The Web Shell
  also supports configuring its connection in Settings.

## Audit changes

- 2026-12-04: When the content-free model-card read (`catalog.model_card`)
  that comes before preparation and dispatch timed out or could not connect,
  the failure was the uncertain `timeout` or `transport_failed`, although
  nothing had been sent. It is now `provider_unavailable`; other failures of
  that read keep their codes. `tests/test_runtime.py` checks both cases.

## R&D and release qualification

Default to R&D mode: one narrow observable outcome, the closest real interface,
the smallest change and the smallest relevant tests. Before a command expected to
exceed 10 minutes, explain why and get explicit approval. Release qualification
needs the owner's explicit approval of its scope and duration.

## Verification

```sh
BRANESPACE_CORE=/path/to/branespace BRANESPACE_CORE_ROOT=/path/to/branespace \
PYTHONPATH=/path/to/branespace:.:tests /path/to/branespace/.venv/bin/python -B -m unittest discover -s tests
ruff check --no-cache .
```

Core's virtual environment has no `ruff`; use one on `PATH`. Tests never contact
OpenRouter: they use synthetic responses and a loopback server behind an audit
hook that refuses other connections. Live checks are manual, with the owner's
own OpenRouter key and an explicit, small spend. Report exactly what was and was
not run.
