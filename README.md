# Branespace Simple ERP

`ai.branespace.erp.simple` is the official small ERP application example for
Branespace. Version 0.1.0 demonstrates a coherent business register without
placing a single ERP-specific branch in Core or the Web Shell.

The plugin declares eight related record types:

- business partners (customers, suppliers, or both);
- items (stocked products or services);
- warehouses;
- inventory positions;
- purchase and sales orders;
- order lines;
- invoices; and
- payments.

Each type has a closed bounded schema, stable and immutable-version branes,
typed references, explicit display and semantic selectors, and four host-owned
CRUD presentations. The installed **Simple ERP** view provides compact,
searchable, paginated record grids plus create, edit, and logical-remove
actions. It runs in Branespace's fixed opaque-origin sandbox and uses only the
closed host bridge; it performs no direct network or mutation request.

## What “working ERP demo” means

Every declared record can be created, listed, revision-safely replaced, and
logically removed. References must point to active same-plugin records. State
survives refresh and Core restart, and records can appear through Branespace's
generic semantic/spatial projection.

This release is deliberately not a posting or accounting engine. Generic
single-record CRUD cannot atomically post an order and its lines, derive stock,
settle an invoice, enforce unique business numbers, or maintain a general
ledger. Totals and quantities are explicit record fields, not calculated or
certified results. Tax, payroll, manufacturing, MRP, forecasting, tenant/user
roles, compliance, backup, and restore are outside this first demo.

## Record authority modes

### Local (default)

Core's generic local domain-record graph is canonical. The plugin creates no
separate SQLite database and Core still knows nothing about ERP concepts.

### Supabase (optional, remote-authoritative)

One explicitly configured and authorized Supabase schema becomes the only
canonical record store for this plugin release. There is no local mirror,
synchronization, offline queue, merge, or fallback. Switching modes exposes a
different dataset; it copies and deletes nothing.

The trusted Python provider uses only the public
`domain.records.external_authority.v1` contract and six fixed RPCs in the
`branespace_erp_api` schema. Creates, replacements, and tombstones are atomic,
compare-and-swap, and action-idempotent. A failure after possible dispatch is
reported as `outcome_unknown` and is never automatically retried; the exact
read-only action inspection operation is the reconciliation path.

The Supabase key is resolved from Branespace's secret vault only for one
operation. New `sb_secret_` keys are sent only in `apikey`; a legacy
service-role JWT is transitional. The sandboxed browser receives neither the
project URL nor the key.

Supabase secret keys are elevated service credentials and bypass RLS. Use a
dedicated Supabase project for this trusted shared ERP dataset when practical,
create a separately rotatable key for Branespace, and never treat this mode as
per-user or per-tenant authorization.

## Provisioning Supabase

Connection setup does not run remote SQL. Apply the single plugin-owned
transaction first:

```console
supabase/migrations/20260901100001_create_remote_domain_record_authority_v1.sql
```

Use a transactional migration runner such as `supabase db push` / `supabase db
reset`, or `psql -v ON_ERROR_STOP=1 -f ...`; do not execute statements one by
one. Then add exactly `branespace_erp_api` to the project's exposed Data API
schemas.

In Branespace, create the **Simple ERP Supabase** connection with the project
root URL and a `secret_key` secret reference. Selecting `supabase` authority is
a separate high-risk authorization ceremony. A working connection alone grants
no record egress or mutation.

The migration is idempotent only for its exact contract and declaration bundle
and fails closed on incompatible metadata. It is release-bound inert source;
Core never executes it.

## PostgreSQL on a LAN

Version 0.1.0 does not claim arbitrary `postgres://` support. Current plugin
packaging has no proven cross-platform PostgreSQL-driver dependency lifecycle,
and relying on a host `psql`, an incidental Core virtualenv package, or an
unattested native wheel would make installation fragile. A later plugin release
can add a distinct direct-PostgreSQL provider without changing Core's generic
record-authority contract once driver delivery, TLS, timeouts, pooling, least
privilege, and disposable real-Postgres tests are fixed. A separately deployed
HTTPS PostgREST service is another possible provider, but is not advertised by
this release.

## Focused development verification

From this checkout, with Python 3.14 and Ruff available:

```console
python3.14 -I -B scripts/verify.py
```

This validates source boundaries, generated-manifest consistency, strict
transport, provider mapping, uncertain outcomes, sandbox-view contracts, and
the SQL migration shape. It does not contact a real Supabase project and is R&D
evidence, not release qualification.

## Local Registry and source installation

The development Registry is metadata-only; Core does not acquire a package
from it. Import the local listing from the public Web workspace:

```console
cd /Users/ivansivak/dev/projects/branespace_web
npm run registry:db:prepare:local
npm run registry:db:import:local -- \
  /Users/ivansivak/dev/projects/branespace_plugins/erp.simple/registry/development-listing.sql
npm run dev:registry
```

Install the implementation from the explicit sibling source root into a
stopped development home, then enable and activate it:

```console
cd /Users/ivansivak/dev/projects/branespace
source .venv/bin/activate
export BRANESPACE_ERP_TEST_HOME=/tmp/branespace-erp-test

branespace init --home "$BRANESPACE_ERP_TEST_HOME"
branespace plugins install ai.branespace.erp.simple \
  --home "$BRANESPACE_ERP_TEST_HOME" \
  --plugin-source-root /Users/ivansivak/dev/projects/branespace_plugins
branespace plugins enable ai.branespace.erp.simple \
  --home "$BRANESPACE_ERP_TEST_HOME"
branespace plugins activate ai.branespace.erp.simple \
  --home "$BRANESPACE_ERP_TEST_HOME" \
  --plugin-source-root /Users/ivansivak/dev/projects/branespace_plugins
```

A public Registry release still requires an immutable source coordinate,
qualified artifacts, signatures, and explicit publication approval.

## License

The source is licensed under `AGPL-3.0-only`. See `LICENSE`, `COPYRIGHT`,
`LICENSING.md`, and `NOTICE`.
