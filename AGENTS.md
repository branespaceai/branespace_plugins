# AGENTS.md — Simple CRM

## Scope

These instructions apply to this independent official plugin repository. The
plugin owns the `crm.contact` vocabulary, the contact document schema, contact
labels and semantic fields, and its four declarative CRUD presentations.

## Boundaries

- Contact state is shared Branespace state. Core owns the canonical atomic
  brane, object, relation, event, and projection transaction; this plugin must
  not create a competing private contact database.
- The manifest is inert data. Presentation declarations may contain only the
  admitted closed declarative vocabulary; do not add HTML, CSS, JavaScript,
  URLs, import paths, or executable expressions.
- This release has no Python/backend runtime. Its browser runtime is exactly
  the declared verified JS/CSS pair and runs only in the ADR-153 opaque-origin
  iframe. Do not add a backend handler, normalizer, ranker, or pseudo-authority.
- Browser code must use only `branespace.sandbox_view.bridge.v1`. It receives
  no raw transport or bearer, performs no direct fetch, and asks the trusted
  host to present create/update/delete forms rather than sending mutations.
- Do not import another plugin or a Core-private module. Add a public plugin API
  import only when an Accepted Core contract explicitly requires it.
- Deletion is a logical tombstone in Core's canonical event history, not a
  promise that append-only historical evidence is physically erased.
- `registry/development-listing.sql` is local-D1 browsing metadata only. It
  must not claim a remote source, downloadable package, Registry acquisition,
  signature, immutable release, or production publication. Core installation
  remains an explicit source-root lifecycle operation.

## Development

Use Python 3.14, stdlib `unittest`, and Ruff. During R&D, run the focused tests
and the source verifier; do not describe that evidence as release
qualification. Do not commit or publish a candidate without explicit approval.

Focused source verification:

```console
python3.14 -I -B scripts/verify.py
```
