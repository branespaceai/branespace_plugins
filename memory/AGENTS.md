# Local Vector Memory Repository Instructions

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read `../../branespace/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-121 and its current amendments.
4. Treat `plugin.json`, acceptance JSON, migrations, runtime source, and
   executable tests as implementation truth. Historical feasibility evidence is
   not production authority.

## Repository invariants

- Memory owns its private corpus, extraction, retrieval, ranking, vector
  generations, and revectorization strategy.
- Never import Core application services or a concrete model provider. Use only
  host-mediated capability contexts.
- Private Memory state is not automatically Core truth or another plugin's
  storage.
- Keep observation replay idempotent and retention commits atomic.
- Recall operates inside one exact active vector space and fails closed outside
  admitted bounds; do not add an implicit lexical or provider fallback.
- Changing desired embedding settings must not silently change the active
  generation. Promotion occurs only through the revectorization lifecycle.
- Preserve Job fencing, restart recovery, cancellation reconciliation, and
  content-minimizing failure behavior.
- Do not claim export, deletion, forensic erasure, sandboxing, or cloud-egress
  safety that the plugin does not implement.

## R&D and Release Qualification

Default to R&D mode for features, fixes, refactors, and investigations.

1. Define one narrow observable outcome.
2. Exercise the closest real interface.
3. Inspect actual behavior and preserve useful failure evidence.
4. Make the smallest responsible change.
5. Rerun the exact scenario and smallest relevant tests.
6. Add focused regression and adversarial coverage.
7. Run a disposable integrated rehearsal only after the slices work.

Do not use exhaustive suites, cross-repository repins, artifact rebuilds,
compatibility locks, or canonical evidence as a debugging loop. Before any
command expected to exceed 10 minutes, explain the need, duration, and why a
cheaper diagnostic is insufficient, then obtain explicit user approval unless
that exact gate was requested.

Enter release qualification only after focused real-interface checks,
regressions, architecture checks, and the disposable integrated workflow pass;
no further source changes are expected; and the user approves the scope and
duration. Freeze coordinates once, run each exhaustive verifier once, repin
once, and build canonical evidence once. If a source defect appears, preserve
the evidence and return to R&D mode.

## Verification

Use the smallest relevant Memory strategy or lifecycle test during R&D.
`scripts/verify_candidate.py` is an integrated unpinned check.
`scripts/verify.py --installed-core` is the canonical installed-artifact
release gate. Candidate mode is the only source regression and cannot
substitute for installed-artifact classification. Report precisely what was
and was not run.
