# Branespace Simple CRM

`ai.branespace.crm.simple` is the official small CRM example for Branespace.
It demonstrates that a plugin can contribute a meaningful application domain
without placing CRM-specific behavior in Core or the Web Shell.

Version 0.4.0 owns five related record types without adding CRM vocabulary to
Core: accounts, contacts, account-contact relationships, opportunities, and
activities. Each type has immutable version branes, a closed bounded document
schema, declared semantic fields, typed references, and four host-rendered CRUD
presentations. Remove is a logical tombstone rather than physical erasure.

Core interprets those declarations through its generic activated-plugin domain
record contract. Every accepted local mutation, including each present record
reference, is committed atomically to canonical brane, content-object,
relation, and event truth. The Shell renders only the closed declarative
presentation vocabulary; this repository ships no frontend markup or
same-realm module.

The plugin also declares a **Simple CRM** application in the `+ View` picker.
Its self-contained JavaScript and CSS run in the host's fixed opaque-origin
sandbox. The app may query only this release's five declared record types and
may ask the Shell to open their create, update, or logical-remove forms.
It receives no bearer, generic transport, direct mutation values, or external
network access.

The application uses compact full-width record grids with page-local search,
type-specific summary columns, update times, revisions, and per-row actions. It
does not retain an empty detail pane: **Edit** opens the host-owned record editor
only when requested.

## CRM model

- Accounts represent organizations and carry lifecycle, industry, location,
  notes, and tags.
- Contacts represent people, with an optional primary account.
- Relationship records admit multiple account roles for one contact without a
  Core-level CRM join.
- Opportunities provide pipeline stage, integer amount-in-cents, probability,
  expected close date, next step, and optional primary contact.
- Activities record notes, communications, meetings, and tasks associated with
  any declared account, contact, or opportunity.

The manifest declares every reference target and relation type. Core validates
the generic graph; it does not know what an account, opportunity, or activity
means. Private contact channels such as email and phone remain available in an
explicit record read but are excluded from semantic projection.

## Record authority modes

Local mode remains the default. Core's generic local domain-record substrate is
canonical and the trusted Shell renders the inert CRUD descriptions.

Version 0.4.0 also admits one explicitly selected `supabase` mode. In that mode,
one already-provisioned Supabase database is the singular authority for all five
record types. Branespace does not mirror, synchronize, cache, or fall back to
local CRM records. Switching modes simply exposes another dataset; it copies,
merges, or deletes nothing.

The plugin's Python runtime implements only the public
`domain.records.external_authority.v1` capability. Its strict stdlib HTTPS
adapter can call six fixed functions in the fixed `branespace_crm_api` schema.
It receives the exact selected connection and `secret_key` only for one bounded
invocation. New `sb_secret_` keys are sent only in Supabase's `apikey` header;
legacy service-role JWTs remain a transitional compatibility path. URLs,
credentials, SQL, record content, and private diagnostics are never included in
provider errors.

Remote creates, replacements, and logical tombstones are atomic,
compare-and-swap, and action-idempotent. Because a timeout or malformed response
may occur after dispatch, the outcome is reported as unknown and is never
automatically retried. The exact read-only action inspection operation is the
only reconciliation path.

The sandbox and data-authority boundary remains unchanged: the CRM view receives
neither connection nor credential material, performs no direct networking, and
can access records only through the host's bounded record bridge.

## Semantic relevance

The same 22 text facets are declared for both authority modes. They use the
shared `semantic.text.field_utf8_nfkc.v1` representation recipe and bind every
presentable source to the record's exact `has_version` relation. Email, phone,
reference IDs, amounts, and dates are deliberately outside this first semantic
facet set.

In local mode, Core materializes those declarations into the selected local
relevance projection. In `supabase` mode, the route is `authority_query`: the
configured Supabase project remains responsible for document embeddings, query
embeddings, vector indexing, ranking, and freshness. Branespace sends only the
eligible completed-conversation query material admitted by the sealed
`relevance.query.v1` request. It does not download or mirror the CRM corpus, and
it never substitutes host-side lexical or vector ranking when the remote route
is unavailable.

The remote projection uses Supabase Edge Runtime's built-in `gte-small` model
for both document and query embeddings with mean pooling and normalization. It
stores 384-dimensional vectors in a private pgvector table and searches the
immutable generation-1 HNSW cosine index (`m = 16`, `ef_construction = 64`,
`ef_search = 100`). Exact model, representation, algorithm, ranking-space,
rerank, and score-semantics digests fence the generation. A future recipe or
index change must create a new generation rather than silently changing these
facts.

Canonical record writes enqueue only durable identity coordinates. The worker
leases a bounded batch, reads current material through one fixed RPC, embeds it,
and advances the durable checkpoint. Query results are joined back to canonical
current records immediately before publication, so stale versions and
tombstones cannot be returned even while the derived projection is catching
up. A dedicated, content-free readiness call reports the exact corpus revision,
indexed-through revision, generation, and ranking facts before Core dispatches
a query through the same provider and connection.

Before query material reaches the embedding model, a server-side preflight
exactly validates the complete closed request and operation seal, the current
corpus, and the deadline. It returns a content-free, server-digested receipt;
the Edge function compares every receipt coordinate and rechecks the deadline
immediately before the one model call. The final ranking RPC recomputes the same
receipt and all currentness checks before it accepts the vector. Neither the
receipt nor its digests are persisted or logged. Query execution has no
automatic retry.

Before invoking the embedding model, the worker durably changes the leased job
to `effect_unresolved` under a fresh operation ID. Only an exact, first-time
acceptance authorizes the model call; an ambiguous or replayed begin receipt
does not. Once effect custody exists, the job is never lease-reaped or returned
to the retry queue. The exact same operation may still complete late, and a
server-computed digest of its canonical completion payload makes settlement
replay idempotent without retaining material or vectors in the identity-only
queue. Until that settlement is proven, readiness stays degraded and recovery
requires an explicit operator decision or a new generation.

## Provisioning Supabase

Connection configuration never runs remote SQL or deploys an Edge Function.
Provision the plugin-owned schemas separately by applying these migrations in
filename order with a Supabase database owner or migration role:

1. `supabase/migrations/20260831100001_create_remote_domain_record_authority_v1.sql`
2. `supabase/migrations/20260904000001_add_semantic_relevance_v1.sql`

Use a transactional migration runner such as `supabase db push` /
`supabase db reset`, or invoke `psql` with `-v ON_ERROR_STOP=1 -f`; never execute
the statements one by one. The baseline migration owns an explicit transaction,
temporarily relaxes its private-table RLS only inside that transaction while it
proves exact existing metadata, and rolls the entire change back on any
mismatch. The additive relevance migration does not relax canonical-table RLS;
its derived tables have RLS enabled and forced and are reachable only through
the fixed API functions. Expose exactly the `branespace_crm_api` schema in the
project's Data API settings.

Deploy the release-bound `crm-semantic-query`, `crm-semantic-worker`, and
`crm-semantic-readiness` functions from `supabase/functions/`. Their
`verify_jwt = false` setting delegates authentication to the pinned
`@supabase/server` secret-key validator inside the function; it does **not** make
the function public.

Maintenance is plugin-owned and Supabase-side. Enable the Supabase Cron
(`pg_cron`) and `pg_net` integrations, then create these two project-local Vault
secrets through the Dashboard (never as SQL literals):

- `branespace_crm_project_url`: the project root URL, with no trailing slash;
- `branespace_crm_semantic_worker_secret_key`: a Supabase secret key accepted
  by the deployed function.

After the functions are deployed and those Vault entries exist, install the
single one-minute worker schedule with the SQL editor:

```sql
select cron.unschedule(jobid)
from cron.job
where jobname = 'branespace-crm-semantic-worker-v1';

select cron.schedule(
  'branespace-crm-semantic-worker-v1',
  '* * * * *',
  $schedule$
  select net.http_post(
    url := (
      select decrypted_secret
      from vault.decrypted_secrets
      where name = 'branespace_crm_project_url'
      limit 1
    ) || '/functions/v1/crm-semantic-worker',
    headers := jsonb_build_object(
      'Content-Type', 'application/json',
      'apikey', (
        select decrypted_secret
        from vault.decrypted_secrets
        where name = 'branespace_crm_semantic_worker_secret_key'
        limit 1
      )
    ),
    body := '{}'::jsonb,
    timeout_milliseconds := 10000
  );
  $schedule$
);
```

The exact job name, cadence, header, and empty JSON body are part of the
deployment recipe. Query handling never invokes the worker. Each scheduled
worker call refreshes an authority-local heartbeat even when the queue is
empty; both readiness and query RPCs return unavailable after five minutes
without that heartbeat. This makes a missing, disabled, or broken schedule a
visible readiness blocker instead of silently serving an unmaintained index.
Worker runs are idempotent and bounded to eight leases; overlapping runs
coordinate with `FOR UPDATE SKIP LOCKED`.

Keep the secret key only in Vault and send it only in the `apikey` header. Do
not paste the credential into migration SQL, cron SQL, source, logs, or browser
configuration. To inspect or remove the schedule, use the Supabase Cron UI or
query `cron.job` by the exact job name above.

Create a Supabase secret key for a trusted server-side Branespace installation.
Do not use an anon or publishable key and never place this key in the browser.
In Branespace, create the **Simple CRM Supabase** connection with the project
root URL (for example, `https://PROJECT_REF.supabase.co`) and the required
`secret_key`. Selecting the external mode is a separate high-risk authorization
ceremony; a working connection by itself grants no record egress or mutation.

The baseline and additive projection migrations are idempotent for their exact
schema and declaration bundles and fail closed on incompatible metadata. They
are not Core migrations and are not an
automatic remote upgrade mechanism. The manifest lists the SQL as an inert
runtime artifact only so its exact bytes remain release-bound; Core never
executes it.

## Development verification

From this checkout, with Python 3.14 and Ruff available:

```console
python3.14 -I -B scripts/verify.py
```

The verifier covers source boundaries, strict transport, provider mapping,
uncertain outcomes, the Edge Function recipe, and both SQL migration contracts
without contacting a real Supabase project. This is focused R&D evidence.
Canonical release qualification additionally requires a committed clean
checkout, an exact Core compatibility coordinate, immutable artifact digests,
and explicit release-qualification approval.

## Local Registry and source installation

The local Registry on `127.0.0.1:5179` is a metadata browser. Current Core
deliberately does not acquire plugin packages from it. The reviewed
`registry/development-listing.sql` file adds this plugin to that local D1
catalog without claiming a remote repository or downloadable release.

Prepare and import the local-only listing from the public Web workspace:

```console
cd /Users/ivansivak/dev/projects/branespace_web
npm run registry:db:prepare:local
npm run registry:db:import:local -- /Users/ivansivak/dev/projects/branespace_plugins/crm.simple/registry/development-listing.sql
npm run dev:registry
```

Install the implementation into a stopped, freshly initialized development
home from the explicit sibling source root, then enable and activate the exact
plugin identity:

```console
cd /Users/ivansivak/dev/projects/branespace
source .venv/bin/activate
export BRANESPACE_CRM_TEST_HOME=/tmp/branespace-crm-test

branespace init --home "$BRANESPACE_CRM_TEST_HOME"
branespace plugins install \
  --home "$BRANESPACE_CRM_TEST_HOME" \
  --plugin-source-root /Users/ivansivak/dev/projects/branespace_plugins \
  ai.branespace.crm.simple
branespace plugins enable \
  --home "$BRANESPACE_CRM_TEST_HOME" \
  ai.branespace.crm.simple
branespace plugins activate \
  --home "$BRANESPACE_CRM_TEST_HOME" \
  --plugin-source-root /Users/ivansivak/dev/projects/branespace_plugins \
  ai.branespace.crm.simple
branespace plugins preflight \
  --home "$BRANESPACE_CRM_TEST_HOME" \
  --plugin-source-root /Users/ivansivak/dev/projects/branespace_plugins
```

Do not import this development listing with a remote Wrangler command. A
public Registry release needs a committed immutable source coordinate,
qualified artifacts, and the separately approved publication workflow.

## License

The source is licensed under `AGPL-3.0-only`. See `LICENSE`.
