# Local Lexical Spatial Semantics

This first-party Branespace plugin provides the built-in, first-run fallback for
`spatial.semantic_neighborhood.rank` and
`spatial.semantic_record_neighborhood.rank`. It supports the frozen one-shot v1
contracts and the additive whole-conversation v2 snapshot contracts. Core
selects bounded message or active plugin-authored domain-record candidates; the
provider ranks them using deterministic normalized token overlap.

The provider is deliberately small:

- no network, model, filesystem, secret, settings, or durable-state access;
- no routing, lifecycle, or authority decisions;
- no claim of embedding quality or semantic equivalence;
- zero-overlap candidates are omitted;
- automatic conversation focus keeps each bounded message distinct, weighting
  the strongest lexical match with reinforcement from the best recurring
  matches, while an explicitly selected turn retains exact per-message scoring;
- v2 streams the complete eligible focus through a bounded, text-free lexical
  topic sketch, retaining only keyed evidence in 4,096 fixed hashed slots in at
  most 16 process-local snapshots with a five-minute expiry;
- v2 keeps only the latest append acknowledgement for immediate uncertain
  response replay, never an unbounded message or batch history;
- scores use deterministic integer millionths at the provider boundary;
- v1 ties follow the contract's stable Core ordering; v2 authors the
  diversified contiguous rank that Core validates and preserves.

Core remains the contract steward, selects and streams the bounded inputs,
validates every response, and owns the resulting disposable spatial projection.
The executable plugin lives in this independent repository in accordance with
Branespace's first-party plugin ownership boundary.

Provider-owned conformance runs against the current public Core plugin API:

```console
<core-venv>/bin/python -B -m unittest discover -s tests -t . -v
ruff check --no-cache .
ruff format --check --no-cache .
```

The installed-Core conformance gate is repository-owned and accepts only a
non-editable Core installation under the selected Python 3.14 virtual environment:

```console
<venv>/bin/python -I -B scripts/verify.py --installed-core
```

The gate requires one exact clean Git checkout with no untracked or ignored
material. It validates the manifest with the installed Core activation schema,
binds the manifest and runtime artifact to their exact bytes and registration,
checks the exact provided and required contract directions, fences every loaded
`branespace` module to the canonical `purelib/branespace` package, runs the
frozen 27-test inventory with no skipped or expected outcomes, and runs the
sibling Ruff executable with caches disabled. Repository inspection uses
authenticated literal `/usr/bin/git`, a closed Git environment, and rejects Git
metadata redirection, alternate object stores, grafts, and replacement refs.
`BRANESPACE_CORE_ROOT`, `BRANESPACE_REPO`, `PYTHONPATH`, and `PYTHONHOME` are
forbidden; credentials, proxies, loader injection, ambient Git configuration,
and ambient command paths are not forwarded to verifier children. Its
worst-case subprocess budget is 220 seconds (11 Git calls at 5 seconds, 90
seconds for tests, 30 seconds for each Ruff phase, and bounded process-group
cleanup), within its 225-second composite-gate allocation. Verifier children
share one verifier-owned private temporary root, and each phase is rejected if
it leaves descendant processes.

A passing standalone command is repository-owned conformance evidence, not by
itself compatibility-lock or installed-artifact production evidence. Canonical
Core qualification must separately bind the exact repository coordinates and
installed Core artifact. A source-checkout rehearsal is development evidence
only and cannot satisfy that canonical production gate.
