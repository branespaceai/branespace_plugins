# provider.xai working notes

Plugin rules come from Core's `AGENTS.md` (R&D mode by default). Never import
another plugin or change Core. Test command: see `README.md`.

## Scope choices (accepted by the owner on 2026-11-28)

These choices were made while building 0.1.0 and accepted by the owner on
2026-11-28.

1. **Responses API, not Chat Completions.** The brief named the Chat
   Completions protocol (vLLM template), but xAI's current docs mark Chat
   Completions deprecated and document new work on `POST /v1/responses`. The
   adapter therefore follows the OpenAI template's Responses translation, with
   `store: false` on every request and no `previous_response_id`.
2. **Exact tool compatibility.** Five canonical IDs with documented function
   calling are declared in `xai_provider/model_cards.json`. Other language
   models and aliases can use a registered contract after Core's reviewed
   synthetic check for the exact selection, approved by the owner on 2026-11-30.
   Image generators and their aliases cannot serve a function-tool round.
3. **Reasoning-model tool history as data.** Reasoning models would need their
   private reasoning items replayed, which Core's closed exchange does not keep.
   Their settled exchange is sent as data at assistant priority (OpenAI template
   pattern). Unknown reasoning modes use this same representation. Only a
   documented exact non-reasoning model gets native function items.
4. **Structured results by instruction.** The exact schema is the request
   instruction and Core validates the complete result; xAI's native
   `text.format` is not used.
5. **Image generation.** `image.generate.v2` with `n: 1`, `b64_json`,
   `aspect_ratio: "1:1"` and `resolution: "1k"`. The two documented image models
   are `adapter_supported` catalog entries (no extra account request) and stay
   unverified until Core's explicit synthetic check.
6. **Accounting.** No remote counting: a local UTF-8 size estimate plus an
   explicit per-image reserve, labelled as an estimate. Context length comes
   from `GET /v1/models/{id}` or stays unknown.
7. **Images.** JPEG, PNG and WebP only. A text alternative is used only when
   account metadata lists no image input; xAI documents no image-rejection
   error, so there is no rejection-based fallback.
8. **Failures.** HTTP 413 is added to `request_rejected`. A provider `error`
   or unfinished status in a tool response is a provider failure, not a
   malformed proposal. An unusable connection or key maps to `access_denied`
   (Anthropic template). The echoed response `model` is checked for format only.
9. **Out of scope.** Chat Completions, streaming, server-side tools (web/X
   search, code execution), reasoning-effort settings, the US regional endpoint,
   image editing, video, voice, files, batch, deferred requests and embeddings.

## Review-round choices (proposed 2026-11-28, awaiting owner confirmation)

10. **Prepared request before the connection.** On a prepared request the
    handler takes Core's prepared request right after parsing and before it
    reads the connection, as `provider.vllm` and `provider.openrouter` do,
    because Core accepts a typed result only after that custody. A failure to
    take it maps to `provider_failed` (the code it had before; OpenRouter uses
    `access_denied`), and Core then reports its own custody or authority result.
    The unprepared path keeps its image-support read after the connection.

## Audit changes

- 2026-12-04: HTTP 408 and 504 map to `timeout`, as in the DeepSeek, Groq,
  Mistral and OpenRouter providers, because xAI may already have run and billed
  the request. Before, 408 was `provider_failed` and 504
  `provider_unavailable`, both definite failures.
- 2026-12-05: A request never ends with an assistant item: when the data or a
  rejected proposal's observation would come last, the fixed user turn
  `CONTINUE_AFTER_EXCHANGE` follows, as in `provider.openrouter`. xAI documents
  no rule for a last assistant item, and no live run checked it. On 2026-12-05
  the owner said they have no xAI API key, so no live run is possible.
