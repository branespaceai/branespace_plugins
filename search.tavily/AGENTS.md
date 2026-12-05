# AGENTS.md - Tavily Search provider

## Read for the task

1. Read `README.md`, `plugin.json`, `catalog.json`, both runtime modules and
   the directly affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. This provider implements Core's exact `web.search.v1` contract under
   Accepted ADR-148. Read the Core `.github/SECURITY.md` before changing
   anything about credentials, egress, external effects or the HTTP child
   process.
4. Treat `plugin.json`, the runtime modules and the executable tests as the
   implementation truth. `search.brave` is the template this plugin mirrors;
   it is a pattern, not authority for this plugin. Plugins never import each
   other.

## Scope (accepted by the owner on 2026-11-28)

The owner approved building this plugin on 2026-11-27. Each choice below was
proposed on 2026-11-27 and accepted by the owner on 2026-11-28. A later choice
is marked "proposed <date>, awaiting owner confirmation" until the owner
confirms it here. Version 0.1.0 is an R&D candidate and has not been run
against a live Tavily account.

- One exact service target, `tavily-search-basic-v1`: Tavily's Search
  endpoint at the basic depth, 1 API credit per search. No advanced, fast or
  ultra-fast target, and none of Tavily's Extract, Crawl, Map or Research
  endpoints. (Accepted by the owner on 2026-11-28.)
- The contract answer is built from each result's `content` passages, title
  first, in Tavily's rank order (the `search.brave` layout). Tavily's
  generated answer is never requested (`include_answer: false`) and is
  ignored if present. Reason: it is model output with no per-source
  attribution, while every passage belongs to exactly one listed source, and
  the plugin then depends on no second model. (Accepted by the owner on
  2026-11-28.)
- Raw page content is never requested (`include_raw_content: false`) and
  never read. Images and favicons are not requested. (Accepted by the owner
  on 2026-11-28.)
- `search_depth: "basic"` and `auto_parameters: false` are pinned so Tavily
  cannot raise the cost to 2 credits. `chunks_per_source: 3` and
  `topic: "general"` are pinned (both are Tavily's defaults) so a changed
  default cannot change the answer's shape. (Accepted by the owner on
  2026-11-28.)
- `max_results` equals the contract's requested source limit (1 to 8), with
  no over-fetching. A result dropped for an invalid URL (including any URL
  with a fragment, as in `search.brave`), an empty title or an empty passage
  leaves fewer sources, never a second request. (Accepted by the owner on
  2026-11-28.)
- Queries of 1,500 characters or more are refused before the key is read,
  following Tavily's best-practices guidance; Tavily documents no hard limit
  and no word limit, so the plugin sets none. (Accepted by the owner on
  2026-11-28.)
- The stored key must be an RFC 6750 Bearer token (b64token characters).
  Otherwise the call fails as `authentication_failed` before any network
  request; the key is never trimmed. Core already refuses to save an empty or
  padded key, so in practice the check catches interior characters; the
  leading and trailing whitespace cases stay as defensive tests. (Accepted by
  the owner on 2026-11-28.)
- HTTP 432, 433 and 434 (Tavily's key or plan, pay-as-you-go and flex-tier
  limits) map to `rate_or_quota_limited`. The plugin never sends
  `max_age_hours`, the option behind 434, so 434 is not expected. (Accepted
  by the owner on 2026-11-28.)

## Repository invariants

- The runtime imports only Core's public `branespace.plugin_api` web-search
  contract and provider-failure modules: no other plugin and no inference
  provider.
- One HTTP child per search. One allowed URL, pinned in both parent and
  child; POST only; no redirects; no ambient proxy; one 30-second absolute
  deadline; a 1 MiB response limit; error bodies never read; no automatic
  retry.
- Secrets come only through the connection's `api_key` requirement and Core's
  vault, never in settings, logs, errors, fixtures or tests. Tests never
  contact Tavily.
- Printable ASCII and LF only, at most 15 entries per directory and 1,000
  lines per file, enforced by `tests/test_repository_contract.py`.
- With two or more ready independent Web-search providers, Core's onboarding
  leaves Web search out of the default Agent profile, as ADR-148 describes
  (Core e93ea2777, 2026-11-30; it used to stop with
  `runtime_composition_unavailable`). The plugin never works around Core's
  tool selection.
