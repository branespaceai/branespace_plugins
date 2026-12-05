# AGENTS.md - Perplexity Search provider

## Read for the task

1. Read `README.md`, `plugin.json`, the two runtime modules and the directly
   affected tests.
2. For product philosophy, read the Core `docs/vision/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only
   the governing Accepted ADR-148 (`web.search.v1`) and its current
   amendments. Read the Core `.github/SECURITY.md` before changing trust,
   secrets, networking or egress.
4. Treat `plugin.json`, runtime source and executable tests as implementation
   truth. `search.brave` is the template this plugin mirrors; it is a pattern,
   not authority for this plugin.

## Scope (accepted by the owner on 2026-11-28)

The owner approved building this plugin on 2026-11-27 and accepted each
choice below on 2026-11-28. A later choice is marked "proposed <date>,
awaiting owner confirmation" until the owner accepts it here.

- One exact service target, `perplexity-search-web-v1`: Perplexity's Search
  API, `POST https://api.perplexity.ai/search`, with `search_type: "web"`
  pinned. Fast Search and People Search are not offered. A second target
  would make Core's standard Agent tool selection ambiguous. ADR-148 says the
  ambiguous role is then left out, but Core currently stops onboarding with
  `runtime_composition_unavailable` instead, and a second ready independent
  provider, such as Brave Search, causes the same failure (README, known
  limitation). That is a Core issue; do not work around it here.
- 2026-12-05 correction to the record above: since Core e93ea2777
  (2026-11-30), onboarding leaves the ambiguous role out, as ADR-148 says,
  instead of stopping with `runtime_composition_unavailable`. The README's
  known limitation is gone. A second target would still make the selection
  ambiguous, so the plugin keeps one.
- `max_results` equals the request's source limit (one to eight), following
  Perplexity's advice to request only the results you use. There is no
  larger candidate pool, so a skipped result can leave fewer sources.
- One query string per request: no query arrays, filters, country, language,
  snapshot or server-time options.
- The answer holds only returned text: each kept result's title and snippet,
  in Perplexity's order. `date`, `last_updated` and the request `id` are not
  used.
- HTTP 402 (out of credits) maps to `rate_or_quota_limited`, in addition to
  the template's status mapping.
- A key outside visible ASCII (empty, or with a space, line break or control
  character) is refused as `authentication_failed` before any request.
- Results with a URL the contract cannot accept, including one with a
  fragment, are skipped, not repaired.
- No Sonar or Agent API and no Perplexity SDK (its clients retry 429s by
  default). No retries of any kind.

## Repository invariants

- Import only public `branespace.plugin_api` contracts and the standard
  library. Never import another plugin or a Core-private module.
- Registration and import are inert: no network, process, credential or state.
- The transport pins exactly `https://api.perplexity.ai/search` in the parent
  and in the child program. Never make it configurable, follow redirects or
  use ambient proxies.
- The API key comes only from the connection's `api_key` secret through
  Core's vault. It never appears in settings, logs, errors, fixtures or tests.
- Never retry a failed or uncertain call.
- Any changed manifest or runtime-artifact byte requires a new plugin version.
- Files are printable ASCII with LF line endings, at most 1,000 lines each and
  at most 15 entries per directory; `tests/test_repository_contract.py`
  checks this.

## R&D and release qualification

Default to R&D mode: define one narrow observable outcome, use the closest
real interface, preserve failure evidence, make the smallest change, rerun
the exact scenario and the smallest relevant tests. Before any command
expected to exceed 10 minutes, explain why and obtain explicit approval.
Enter release qualification only with the user's explicit approval of its
scope and duration.

## Verification

```sh
PYTHONPATH="$BRANESPACE_CORE_ROOT" "$BRANESPACE_CORE_ROOT/.venv/bin/python" \
  -B -m unittest discover -s tests -t . -v
ruff check --no-cache .
ruff format --check --no-cache .
```

Tests use synthetic responses shaped like Perplexity's documented ones; none
may contact Perplexity or use a real key. Live account checks are manual, on
the user's own Perplexity account. Report exactly what was and was not run.
