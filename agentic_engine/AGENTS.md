# Agentic Engine Repository Instructions

## Read for the task

1. Read `README.md`, `plugin.json`, and the directly affected source and tests.
2. For product philosophy, read `../../branespace/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs and exact companions. Core currently owns the
   architecture authority; historical plugin plans do not.
4. Treat `plugin.json`, acceptance JSON, runtime source, and executable tests as
   implementation truth. Do not turn README prose into a substitute contract.

## Repository invariants

- The engine composes only host-bound roles supplied through narrow callbacks.
  It never imports or discovers a concrete model, Memory, computer,
  image-generation, or web-search provider.
- Core owns Jobs, Runs, Moves, authority, consent, lifecycle, and durable
  provenance. Strategy and semantic verification remain plugin behavior.
- Keep `agentic_engine_runtime/sequential.py` worker-only. The parent runtime
  must not import it.
- Requests must not smuggle provider identities, routing, or authority
  overrides.
- Preserve the distinction between composite model inference, bounded
  single-move profiles, generic sequential trusted-host profiles, and the
  conversation-sequential profiles with Core's exact metadata envelope.
- Do not add CLI, HTTP, Web Shell, provider discovery, fallback, or host policy
  to this repository.
- Keep prompts, goals, model output, computer bytes, and raw failures transient
  where the admitted contract requires content non-persistence.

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

Use the smallest relevant unit or runtime-provider module during R&D.
`scripts/verify.py` is release tooling, not the ordinary development loop. Its
default source/freeze tier declares the exact 255-test suite against the pinned
clean Core source. Its `--installed-core` tier runs the frozen 28-test
installed-compatible inventory, requires the exact closed four-manifest Core
contract catalog, and proves every loaded Core module comes from the selected
Python's installed package root. Report precisely which tier was and was not
run. Source development uses the exact Core revision in the acceptance file.
The release wrapper supplies its separately frozen Core revision. Focused source-layout regressions live in
`scripts/test_verify_project.py`, outside both runtime inventories.
