# AGENTS.md - provider.deepseek

Instructions for work inside this folder. Core's `AGENTS.md` and accepted ADRs
(ADR-071, ADR-081, ADR-131, ADR-139, ADR-167) govern; this file does not override them.

## Status

R&D candidate 0.2.0. Not activated outside a disposable rehearsal home, published,
release-qualified or run against a live DeepSeek account. Choices 1 to 11 were
proposed on 2026-11-27 and **accepted by the owner on 2026-11-28**. Choice 12 is
new in the 2026-11-28 fix round and is **proposed 2026-11-28, awaiting owner
confirmation**. Choice 13 was added on 2026-12-05 after the audit. On 2026-12-05
the owner said they have no DeepSeek API key, so no live run is possible.

## Scope

1. Contracts: `model.infer.v1`, `model.infer.contextual.v1`,
   `model.infer.structured.v1` and `model.infer.tools.v1`. The contextual
   function-tool contracts are not declared; adding them for `deepseek-flash` is a
   possible follow-up. Accepted by the owner on 2026-11-28.
2. Static tool compatibility is declared for the exact IDs `deepseek-flash` and
   `deepseek-v4-pro`, from DeepSeek's models page. A different ID, including a
   retired alias, can use this text-only contract after Core's reviewed synthetic
   check for the exact selection. The owner approved per-model checks on 2026-11-30.
3. Reasoning text (`reasoning_content`) is discarded: never returned, stored or
   sent back. Tool requests always disable thinking, because DeepSeek requires all
   earlier reasoning to be replayed in tool conversations and Core's exchange has
   no custody for it. Accepted by the owner on 2026-11-28.
4. Reasoning effort levels `low`, `high` and `max` are sent only when the live
   model list reports the level for the model. Accepted by the owner on
   2026-11-28. (How `none` is sent is choice 12.)
5. Image input follows the live listing's `input_modalities`. No error-based image
   fallback, because DeepSeek documents no definitive image-rejection signal.
   Accepted by the owner on 2026-11-28.
6. Structured results use a schema system instruction plus `json_object` mode for
   object-rooted schemas only. Accepted by the owner on 2026-11-28.
7. Input accounting is an explicit estimate (request bytes plus 1,024 tokens per
   image); there is no remote counter. Capacity comes from `GET /models`.
   Accepted by the owner on 2026-11-28.
8. HTTP 402 (insufficient balance) maps to `rate_or_quota_limited`;
   `insufficient_system_resource` maps to `provider_unavailable`. Accepted by the
   owner on 2026-11-28.
9. The transport is the Anthropic provider's custody design without the unused
   streaming relay, with exact method and URL pairs in parent and child. Accepted
   by the owner on 2026-11-28.
10. Inference deadline 600 seconds; model list 10 seconds. Accepted by the owner on
    2026-11-28.
11. Text beside a tool call is a `proposal_mixed_output` malformed result, as in
    the OpenAI provider, even though DeepSeek's thinking-mode sample shows such
    text. Accepted by the owner on 2026-11-28.
12. `none` sends `"thinking": {"type": "disabled"}` for `deepseek-flash` and
    `deepseek-v4-pro` even without listing evidence (DeepSeek's models page
    documents both thinking modes for them), and for any model whose listing row
    has an `effort` object. For other models it sends nothing and thinking stays
    on, because ADR-071 allows a native field only where evidence covers the exact
    model. Proposed 2026-11-28, awaiting owner confirmation.
13. A request never ends with an assistant message: when a rejected proposal's
    observation would come last, the fixed user turn `CONTINUE_AFTER_EXCHANGE`
    follows, as in `provider.openrouter`. Added 2026-12-05 after the audit:
    DeepSeek documents a last assistant message only as a prefix with `prefix` on
    its beta address, and no live run checked the other case. On 2026-12-05 the
    owner said they have no DeepSeek API key, so no live run is possible.

## Working rules

- Re-read DeepSeek's docs (links in README) before changing model IDs, fields or
  limits, and update the README source date.
- On the prepared path, take Core's prepared request before any connection access;
  Core records a refusal before that point as an uncertain outcome.
  `tests/test_membrane.py` checks this through Core's real invocation membrane.
- Never add a live-service test. Tests use synthetic responses and loopback peers.
  `tests/fixtures.py` prefixes the transport child with a loopback-only audit hook.
- Secrets only through the `api_key` requirement; never in settings, fixtures or
  messages. Keep all files printable ASCII with LF endings, at most 15 entries per
  directory and 1,000 lines per file.
- Do not import other plugins; copy and own what is needed.

## Checks

From this folder, with Core at `$BRANESPACE_CORE`:

```sh
PYTHONPATH=$BRANESPACE_CORE:.:tests $BRANESPACE_CORE/.venv/bin/python -B -m unittest discover -s tests
ruff check --no-cache . && ruff format --check --no-cache .
```
