# Branespace Simple ERP

`ai.branespace.erp.simple` is the official small ERP application example for
Branespace. Version 0.2.0 demonstrates a coherent business register without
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

## Semantic relevance

The plugin declares 47 mode-independent text facets across all eight record
types. Every facet uses the shared `semantic.text.field_utf8_nfkc.v1`
representation recipe and binds its presentable source to the record type's
exact `has_version` relation. Reference identifiers and integer amounts remain
outside this first semantic slice.

In `local` mode, Core owns the rebuildable local semantic projection. In
`supabase` mode, relevance uses the declared `authority_query` route: the
sealed eligible completed-conversation query material goes to the configured
ERP Supabase authority, which owns document embedding, query embedding,
ranking, checkpointing, and immediate canonical current/tombstone filtering.
The plugin neither downloads nor mirrors the remote ERP corpus, and the host
does not silently fall back to local FTS or a local vector index.

Both document and query embeddings use the Supabase Edge Runtime's built-in
`gte-small` model with mean pooling and normalization. The private projection
stores 384-dimensional vectors and searches a generation-1 pgvector HNSW cosine
index (`m = 16`, `ef_construction = 64`, `ef_search = 100`). Exact model,
representation, algorithm, ranking-space, rerank, and score-semantics digests
fence the generation. Changing any recipe or index fact requires a new
immutable generation.

Canonical record writes enqueue only durable identity coordinates plus
content-free effect-custody and completion-receipt evidence. A bounded worker
lease reads current material through one fixed RPC, then durably records a
fresh operation before it may call the embedding model. An unresolved effect is
never lease-reaped or automatically embedded again; it degrades readiness until
the exact same operation settles or an operator starts an explicit replacement
generation. Completion is replay-safe only for the exact server-digested
payload. Query results are joined back to canonical current records immediately
before publication, so stale versions and tombstones cannot be returned. A
dedicated content-free readiness call reports the corpus revision,
indexed-through revision, generation, and ranking facts through the same
provider and connection before Core dispatches query content. The query Edge
Function may invoke the model only after the database returns an exact,
content-free receipt for the complete sealed request; it rechecks the deadline
immediately before dispatch, and the final query recomputes the receipt and
current corpus without persisting either receipt digest.

## Provisioning Supabase

Connection setup does not run remote SQL or deploy Edge Functions. Apply these
plugin-owned transactions in filename order:

1. `supabase/migrations/20260901100001_create_remote_domain_record_authority_v1.sql`
2. `supabase/migrations/20260904000001_add_semantic_relevance_v1.sql`

Use a transactional migration runner such as `supabase db push` / `supabase db
reset`, or `psql -v ON_ERROR_STOP=1 -f ...`; do not execute statements one by
one. Then add exactly `branespace_erp_api` to the project's exposed Data API
schemas.

The additive relevance migration preserves canonical-table RLS. Its derived
tables have RLS enabled and forced, and service traffic reaches them only
through the fixed explicitly granted API functions.

Deploy the release-bound `erp-semantic-query`, `erp-semantic-worker`, and
`erp-semantic-readiness` functions from `supabase/functions/`. Their
`verify_jwt = false` setting delegates authentication to the pinned
`@supabase/server` secret-key validator inside the function; it does **not** make
the function public.

Maintenance is plugin-owned and Supabase-side. Enable Supabase Cron (`pg_cron`)
and `pg_net`, then create these project-local Vault secrets through the
Dashboard, never as SQL literals:

- `branespace_erp_project_url`: the project root URL, with no trailing slash;
- `branespace_erp_semantic_worker_secret_key`: a Supabase secret key accepted
  by the deployed function.

After deploying the functions and creating those Vault entries, install the
single one-minute worker schedule in the SQL editor:

```sql
select cron.unschedule(jobid)
from cron.job
where jobname = 'branespace-erp-semantic-worker-v1';

select cron.schedule(
  'branespace-erp-semantic-worker-v1',
  '* * * * *',
  $schedule$
  select net.http_post(
    url := (
      select decrypted_secret
      from vault.decrypted_secrets
      where name = 'branespace_erp_project_url'
      limit 1
    ) || '/functions/v1/erp-semantic-worker',
    headers := jsonb_build_object(
      'Content-Type', 'application/json',
      'apikey', (
        select decrypted_secret
        from vault.decrypted_secrets
        where name = 'branespace_erp_semantic_worker_secret_key'
        limit 1
      )
    ),
    body := '{}'::jsonb,
    timeout_milliseconds := 10000
  );
  $schedule$
);
```

Query handling never invokes the worker. Each scheduled call refreshes an
authority-local heartbeat even when the queue is empty; readiness and query
return unavailable after five minutes without that heartbeat. A missing,
disabled, or broken schedule is therefore a visible readiness blocker. Worker
runs are bounded to eight leases and overlap safely via `FOR UPDATE SKIP
LOCKED`; exact completion settlement is idempotent, while an unresolved model
effect remains durably non-retryable.

Keep the secret key only in Vault and send it only in the `apikey` header. Do
not paste it into migration SQL, cron SQL, source, logs, or browser
configuration. Use the Cron UI or query `cron.job` by the exact job name to
inspect or remove the schedule.

In Branespace, create the **Simple ERP Supabase** connection with the project
root URL and a `secret_key` secret reference. Selecting `supabase` authority is
a separate high-risk authorization ceremony. A working connection alone grants
no record egress or mutation.

The baseline and additive migrations are idempotent only for their exact
contract, declaration, facet, and generation bundles and fail closed on
incompatible metadata. They are release-bound inert source; Core never executes
them.

## PostgreSQL on a LAN

Version 0.2.0 does not claim arbitrary `postgres://` support. Current plugin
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
transport, provider mapping, uncertain outcomes, sandbox-view contracts, Edge
Function recipes, and both SQL migration contracts. It does not contact a real
Supabase project and is R&D evidence, not release qualification.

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
