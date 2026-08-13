# Local Computer Provider Repository Instructions

## Read for the task

1. Read `README.md`, `CORE_PIN`, the macOS `plugin.json`, and the directly
   affected source and tests.
2. For product philosophy, read `../../branespace/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-122, ADR-123, and their companions.
4. Treat manifests, source, fixtures, and executable conformance tests as
   implementation truth. Historical design diaries are not authority.

## Repository invariants

- This provider performs trusted-host execution as the current macOS user with
  `containment=none`. Never describe it as a sandbox.
- Core owns binding, consent, authority, supervision, intent-before-effect
  provenance, terminal facts, and public surfaces. The provider owns only its
  native one-attempt mechanics and bounded observations.
- Preserve literal argv transport, sealed environment, exact-child custody,
  bounded drains, cancellation/deadline handling, and fail-closed registration.
- Custody loss or an ambiguous dispatched effect remains `outcome_unknown`.
  Never substitute, fall back, or automatically retry it.
- Installation, activation, or sole provider availability grants no execution
  authority. Generic capability invocation remains closed.
- macOS, Linux, and Windows providers have separate identities and native gates.
  Do not create a universal runtime or cross-platform fallback.
- Keep the Debian `NO_GO` fixtures as executable safety regressions, not as
  current macOS architecture authority.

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

Use the smallest source, native-mechanics, or Core-integration test during R&D.
`scripts/verify.py` is the exhaustive exact-Core release gate and must
distinguish source-only success from native readiness. Report precisely what was
and was not run.
