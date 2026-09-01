# AGENTS.md — Simple ERP

## Scope

These instructions apply to this independent official Branespace plugin repository.
The plugin owns every ERP identity, record schema, reference, label, semantic
selector, presentation, remote schema, and application-view behavior.

## Architecture boundaries

- Core and the Web Shell must remain unaware of ERP vocabulary. Communicate only
  through public generic Branespace plugin, domain-record, presentation, view,
  connection, secret-reference, capability, and event contracts.
- In default `local` mode, Core's generic domain-record graph is canonical. Do
  not create a second local ERP database or plugin-private record truth.
- In optional `supabase` mode, the exact provisioned remote schema is singularly
  authoritative. Never mirror, synchronize, cache, queue, merge, or silently
  fall back to local records. Changing authority exposes a different dataset
  and copies or deletes nothing.
- The manifest is inert data. Its presentations contain only the admitted closed
  declarative vocabulary, never HTML, CSS, JavaScript, URLs, import paths, or
  executable expressions.
- Python runtime code implements only the manifest-declared high-risk external
  record authority using public `branespace.plugin_api` contracts. It receives
  only the selected same-plugin connection and exact named secret for one
  operation. It receives no generic vault, SQL surface, database handle, Core
  store, event writer, provider selector, or cross-plugin capability invoker.
- Browser code stays in the exact verified opaque-origin iframe and uses only
  `branespace.sandbox_view.bridge.v1`. It receives no connection, credential,
  action id, SQL, generic transport, or direct mutation values; it performs no
  browser networking. Mutations are host-presented declarative forms.
- Do not import another plugin or any Core-private module.

## Persistence and effect discipline

- Remote mutations are atomic, compare-and-swap, and action-idempotent. Preserve
  `outcome_unknown` after dispatch may have occurred; never retry automatically.
  Reconciliation uses only the exact serialized read-only action-inspection RPC.
- Remote provisioning remains an explicit plugin-owned transaction under
  `supabase/migrations/`. Connection configuration never executes it, and Core
  never owns or runs it.
- A Supabase secret API key is an elevated server credential. Keep it behind a
  Branespace secret reference, send new `sb_secret_` keys only as `apikey`, and
  never log, serialize, expose, or place it in a URL. Legacy service-role JWTs
  are transitional only.
- Supabase mode represents one trusted shared dataset/service identity, not
  per-user or per-tenant authorization. Prefer a dedicated Supabase project and
  independently rotatable secret key.
- Logical remove is a tombstone. Disable, uninstall, disconnect, or mode switch
  does not physically erase local or remote history.
- This first release is a CRUD/reference ERP demonstration. Do not claim atomic
  order posting, inventory accounting, invoice settlement, general ledger,
  tax, MRP, tenant isolation, uniqueness of business keys, reporting accuracy,
  backup, restore, or regulatory compliance.
- Raw PostgreSQL support is not present. Do not depend on an incidental Core
  environment driver, shell out to `psql`, vendor an unaudited driver, or label
  Supabase/PostgREST transport as arbitrary `postgres://` support.

## Registry and releases

- `registry/development-listing.sql` is local-D1 catalog metadata only. It must
  not claim a downloadable package, signature, source URL, or production release.
- Any changed manifest or runtime-artifact byte requires a new numeric immutable
  plugin version after publication. Do not silently replace an existing release.
- Official source licensing is `AGPL-3.0-only`; preserve exact legal files.

## Development

Use Python 3.14, stdlib `unittest`, and Ruff. Default to R&D mode and run focused
verification; never describe it as canonical release qualification.

```console
python3.14 -I -B scripts/verify.py
```
