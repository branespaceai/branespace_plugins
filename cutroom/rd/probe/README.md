# Phase 0 sandbox probe (disposable)

`ai.branespace.cutroom.probe` measured what the ADR-153 sandbox allows
(WebCodecs, WebGL2, Web Audio, file input, storage, workers) before the
product was designed; the results are in
`docs/design/2026-10-16-phase0-results.md`. It bundles Mediabunny
(MPL-2.0) as throwaway tooling only, so its compiled `web/` output is not
committed. Rebuild it with `cd ui && npm ci && node build.mjs`. Nothing
here is a runtime artifact of Cutroom Studio.
