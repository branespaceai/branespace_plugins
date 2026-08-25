# Local Lexical Spatial Semantics

This first-party Branespace plugin provides the built-in, first-run fallback for
`spatial.semantic_neighborhood.rank`. It ranks the bounded message candidates
selected by Core using deterministic normalized token overlap.

The provider is deliberately small:

- no network, model, filesystem, secret, settings, or durable-state access;
- no routing, lifecycle, or authority decisions;
- no claim of embedding quality or semantic equivalence;
- zero-overlap candidates are omitted;
- scores use deterministic integer millionths at the provider boundary;
- ties follow the contract's stable Core ordering.

Core remains the contract steward, selects the bounded snapshot, validates the
response, assigns final ranks, and owns the resulting disposable spatial
projection. The executable plugin lives in this independent repository in
accordance with Branespace's first-party plugin ownership boundary.

Provider-owned conformance is deliberately Core-independent:

```console
python3.14 -B -m unittest discover -s tests -t . -v
ruff check --no-cache .
ruff format --check --no-cache .
```
