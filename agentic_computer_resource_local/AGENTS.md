# Local Computer Provider Repository Instructions

## Read for the task

1. Read `README.md`, the affected platform `plugin.json`, and the directly affected source
   and tests. `CORE_PIN` is retained only as historical source-rehearsal
   metadata; it is not a current compatibility coordinate or verifier input.
2. For product philosophy, read `../../branespace/VISION.md`.
3. For architecture changes, read the Core `docs/adr/README.md`, then only the
   governing Accepted ADRs, especially ADR-122, ADR-123, and their companions.
4. Treat manifests, source, fixtures, and executable conformance tests as
   implementation truth. Historical design diaries are not authority.

## Repository invariants

- Each platform provider performs trusted-host execution as the current user
  within its separately tested native envelope, with `containment=none`. Never
  describe it as a sandbox or infer another platform's readiness from tests.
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
  current provider architecture authority. Linux R&D tests under `tests/linux`
  are separate; the existing release verifier remains macOS-only.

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
`scripts/test_verify_project.py` checks standalone/shared source layout and
whole-repository Git custody without running the native release gate. Its
temporary repositories are independent clones or fixtures, not linked Git
worktrees; the verifier's existing Git redirection refusals remain in force.
`scripts/verify.py --installed-core` is the exhaustive installed-artifact
release gate. It requires the exact inert Core computer-contract catalog,
proves Core imports resolve from the selected interpreter's installed package,
and reports native readiness only after the fixed source, native-mechanics, and
Core-integration inventories pass under bounded child-process custody. A direct
verifier pass is provider conformance, not a production-readiness claim.
Production requires the exact compatibility lock, Core-owned wrapper, frozen
installed artifacts, and canonical receipt. The final compatibility lock owns
the exact Core coordinate. Report precisely what was and was not run.
