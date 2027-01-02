# Branespace Simple CRM

`ai.branespace.crm.simple` is the official small CRM example for Branespace.
It demonstrates that a plugin can contribute a meaningful application domain
without placing CRM-specific behavior in Core or the Web Shell.

Version 0.7.5 owns five related business record types without adding CRM vocabulary to
Core: accounts, contacts, account-contact relationships, opportunities, and
activities. Each type has immutable version branes, a closed bounded document
schema, declared semantic fields, typed references, and four host-rendered CRUD
presentations. An additional saved-report type owns historical contact snapshots,
a contextual chart/table, and a logical-remove presentation. Remove is a logical
tombstone rather than physical erasure.

Core interprets those declarations through its generic activated-plugin domain
record contract. Every accepted local mutation, including each present record
reference, is committed atomically to canonical brane, content-object,
relation, and event truth. The Shell retains the closed declarative CRUD
presentation vocabulary alongside independently sandboxed plugin views; no
plugin code runs in the Shell realm.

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

## Interactive contextual view

An opportunity particle can open **Opportunity potential**, a plugin-owned
interface with synchronized probability slider and numeric controls, value,
pipeline stage, next step, and a live weighted-value estimate. Amounts retain
the existing integer-cent schema; currency is the opportunity's business
context, not a host assumption. Every unrelated field and reference is retained
in the proposed full document.

The view is an exact installed JS/CSS artifact using the contextual v3 bridge.
After the user authorizes its conversation scope, it receives only its bound
subject and explicitly read record. **Review & save** proposes the full document
and observed revision to the trusted host; Branespace owns review, permission,
action identity and the existing canonical CRUD replacement. No conversation
text, embeddings, raw transport or credentials are passed to the component.
Existing workspace views and all declarative CRUD forms remain available.

Cancellation and conflicts preserve the in-memory draft. A conflict requires an
explicit discard/reload; an uncertain save blocks repeat saves in that view and
must be reconciled in Branespace. Closing or refreshing the Shell discards
unsaved drafts. Source verification includes protocol-driven component tests;
it is R&D evidence, not release qualification.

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

## General Agent data operations

The plugin contributes one `crm_dml` function tool. Select it in a compatible
function-tool Agent profile after installing this release. Selection grants no
record access or effect: exact source/model disclosure and per-operation
reviews remain host-owned. Existing CRUD forms and plugin views stay available.

Its `statement_json` argument contains one bounded JSON logical-record statement;
it does not accept SQL. Start with `{"operation":"schema"}` to discover the
currently authorized record types, field schemas, references and operation syntax.
Use optional `record_type_id` to narrow schema discovery. For example:

```json
{"operation":"select","record_type_id":"crm.contact.v2","where":{"field":"primary_account_id.billing_city","op":"eq","value":"Havirov","text":"folded"},"fields":["full_name","primary_account_id.billing_city"],"limit":25}
```

`select` accepts `where`, `fields`, `order_by`, `limit`, `cursor`, `offset` and
`corpus_revision`. Predicates compose `{"and":[...]}`, `{"or":[...]}` and
`{"not":...}`; leaf predicates contain `field`, `op`, `value` and optional
`text` (`exact` or Unicode case/diacritic `folded`). Operators are `eq`, `ne`,
`lt`, `le`, `gt`, `ge`, `in`, `contains`, `starts_with` and `is_null`. Only
manifest-declared outgoing references may be traversed with dot paths, up to
three hops. This is not an arbitrary join or expression engine.

Selection reads active canonical records, at most 50 per window; reference
paths reduce the window to stay within 64 host service calls. Results disclose
`scanned`, `matched_in_window`, `scan_complete`, `corpus_revision`, and `next`.
Apply the returned `next` fields to the same statement until `next` is null
before claiming an exhaustive answer. `order_by` contains `field` and `direction`
(`asc` or `desc`) and sorts within each window, not across an unread corpus.
A corpus change rejects continuation and requires an explicit new selection.
Use `fields` and `limit` to keep the response within 64 KiB.

`insert` supplies a record type and full `document`; `update` supplies the type,
`record_id`, `expected_revision` and a complete replacement `document`; `delete`
supplies the type, id and expected revision and creates a logical tombstone.
There is no bulk mutation or automatic retry. Host schema/reference validation,
canonical events, authority fences, action identity and uncertain-effect
reconciliation remain shared with ordinary CRUD. The public SDK carries an
opaque service call and knows no plugin DML or business vocabulary.

An account billing-city match identifies an associated organization, not a
person's hometown. Contacts have no separate city field in the current schema.

## Saved interactive contact reports

Ask a configured CRM Agent to **save an interactive contact report or chart**.
The explicit `report` operation creates one canonical `crm.query_report.v2`
record in the selected CRM authority. Ordinary `select` operations stay read-only.
For example:

```json
{"operation":"report","title":"Contacts associated with Havirov","query_description":"Contacts whose primary account is billed in Havirov","select":{"record_type_id":"crm.contact.v2","where":{"field":"primary_account_id.billing_city","op":"eq","value":"Havirov","text":"folded"},"limit":50}}
```

This first report supports contacts only. Its nested selection accepts
`record_type_id`, `where`, `order_by`, and `limit` (1–50, default 50). It captures
the first bounded scan window, without continuation cursors. Reference traversal
can reduce that window. Saved rows contain only names, lifecycle stages, optional
job titles, and source record IDs/revisions; the document also retains the query,
selected fields, corpus revision, scan/match/return counts, limit and coverage.
`complete` requires both an exhausted scan and no omitted matching rows. A result
limited to 2 of 3 matches remains partial even if its scan reached the end.

The report particle opens a plugin-owned UIKit donut and searchable, sortable
contact table. Stage and text filters update the chart and table locally. The
view displays capture time and partial coverage; it never reruns the query or
writes source contacts. The report is a historical snapshot: saving happens in a
later canonical transaction, not an atomic live-source query. Source changes do
not refresh it. The semantic summary participates in the existing CRM relevance
route when indexing is authorized and ready; appearance or rank in a particular
turn is not guaranteed.

Only `report` creates reports through this tool; direct report inserts and updates
are rejected. A report may be read, selected, or logically deleted using its exact
revision. The input query is limited to 4 KiB and the saved document to 24 KiB; an
oversized snapshot fails before create and can be requested with a smaller limit.
An uncertain save is never retried automatically. Existing business CRUD and the
opportunity editor are unchanged.

The current development report stores its query as bounded typed conditions,
scalar operands and ordered sort fields. It does not store `query_json`. Only
scalar operands can be captured in a saved report; ordinary selection syntax
is unchanged. `crm.contact.summary.v1` names the captured row projection. Each
row declares its exact contact ID and revision as a historical relationship.
The selected Core database stores that pair in a native child table with a
foreign key to the retained source version. Editing or tombstoning a contact
preserves existing reports; a missing source revision rejects a new capture.
The saved view validates this model and never executes its stored query.

## Record authority modes

Local mode remains the default. Core's generic local domain-record substrate is
canonical and the trusted Shell renders the inert CRUD descriptions.

Version 0.7.0 also admits one explicitly selected `supabase` mode. In that mode,
one already-provisioned Supabase database is the singular authority for all six
record types, including saved query reports. Branespace does not mirror, synchronize, cache, or fall back to
local CRM records. Switching modes simply exposes another dataset; it copies,
merges, or deletes nothing.

The plugin's external-authority adapter implements the public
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

**Current limit.** Conversation-based search for related Supabase records
is unavailable. Core supplies message references and this plugin expects
completed text. The request stops before any conversation text is sent.
Shared record reads and writes work separately through the Data API.

The same 23 text facets are declared for both authority modes. They use the
shared `semantic.text.field_utf8_nfkc.v1` representation recipe and bind every
presentable source to the record's exact `has_version` relation. Email, phone,
reference IDs, amounts, and dates are deliberately outside this first semantic
facet set.

In local mode, Core materializes those declarations into the selected local
relevance projection. In `supabase` mode, the route is `authority_query`: the
configured Supabase project remains responsible for document embeddings, query
embeddings, vector indexing, ranking, and freshness. The provider requires
a sealed `relevance.query.v1` request. It does not download or mirror the CRM corpus, and
it never substitutes host-side lexical or vector ranking when the remote route
is unavailable.

The remote projection uses Supabase Edge Runtime's built-in `gte-small` model
for both document and query embeddings with mean pooling and normalization. It
stores 384-dimensional vectors in a private pgvector table and searches the
immutable generation-3 HNSW cosine index (`m = 16`, `ef_construction = 64`,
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
3. `supabase/migrations/20260925182810_contextual_views_release.sql`
4. `supabase/migrations/20260926221857_plugin_dml_release.sql`
5. `supabase/migrations/20260927095400_relevance_cosine_contract.sql`
6. `supabase/migrations/20260927234831_query_reports_generation_2.sql`
7. `supabase/migrations/20261018023713_typed_report_history_generation_3.sql`
8. `supabase/migrations/20261125221414_query_result_card_release.sql`
9. `supabase/migrations/20261126004106_query_result_search_release.sql`
10. `supabase/migrations/20261126012703_query_result_record_names.sql`
11. `supabase/migrations/20261126215159_query_result_display_names.sql`
12. `supabase/migrations/20261216000002_query_result_ui_release.sql`

Migrations eight through twelve update the two semantic request validators for
versions 0.7.1 through 0.7.5.
The seventh migration admits `crm.query_report.v2` and its new summary facet,
advances the fixed relevance functions to generation 3, and adds a private
child table with exact contact-version foreign keys. Its trigger runs in the
same remote transaction as the report write. Generation 3 uses the same
gte-small recipe and backfills the 23 active facets once. Prior generations
and their uncertain work keep their original identities. No local mirror is
created. The report's query and captured fields remain in this explicitly
selected external authority's existing canonical document format; Core's
native field-table layout is not imposed on this separate database.

This R&D schema has no legacy report importer. If the authority contains
`crm.query_report.v1` records, the new migration refuses the update; use a fresh
disposable authority for this development source. Connection setup never
performs this provisioning automatically. Apply only missing migrations in
filename order and only for the matching plugin source.

The upgrade compares the existing declarations, generation and function bodies
before changing them. Existing records, source revisions, model recipes,
policies, function ownership and grants are preserved. Reapplying the exact
upgrade does not reset checkpoints or enqueue a second backfill. Old source
versions and generation-1/2 query requests fail closed after the upgrade. Apply
this SQL only as explicit provisioning for the matching plugin source; source
verification alone does not establish compatibility of a deployed database.

Plugin installation, activation, and connection setup never apply remote
migrations or deploy Edge Functions. Until the matching remote migrations and
functions are explicitly provisioned, remote relevance fails closed. Local
source verification does not establish compatibility of a remote deployment.

Use separate Supabase projects for CRM and ERP because their migration
histories overlap. Run each file as a complete transaction and stop on the
first error. Stay with the same migration tool throughout the upgrade.

**Fresh sessions and upgrades.** Files 5–7 recreate a function with
`hnsw.ef_search = 100`. A new database session needs to load pgvector first.
For a manual installation, run files 1–4 in order. Use a verified direct or
session connection to your target database (shown here as a configured
PostgreSQL service named `crm_owner`). From the plugin directory,
use the following command for file 5 and repeat it for files 6 and 7 with
their respective paths. Then continue with files 8–12. Skip applied files.

```sh
psql -X -d service=crm_owner -v ON_ERROR_STOP=1 \
  -c "select '[1]'::extensions.vector" \
  -f supabase/migrations/20260927095400_relevance_cosine_contract.sql
```

**Supabase CLI.** In an empty private directory, copy only this plugin's
`supabase/config.toml` and `supabase/migrations/` unchanged. Run `supabase link`
for the intended project and check `supabase migration list`. Stop if the
recorded versions do not match the beginning of the list above. Use a
direct or session connection throughout.

For a fresh install or an upgrade with **file 2 still pending**,
run `supabase db push --dry-run`, check the pending files, then use
`supabase db push` in one session. The same commands work after
file 7 has been applied. Verify the result with `supabase migration list`.

If the last applied file is **one of files 2–6**, load pgvector in the
push session. Create a new `supabase/roles.sql` containing only this statement.

```sql
select '[1]'::extensions.vector;
```

The [CLI flag](https://supabase.com/docs/reference/cli/supabase-db-push)
runs the entire roles file. Never reuse an existing file here. Check that
the dry run lists exactly the expected pending migrations before continuing.

```sh
supabase db push --include-roles --dry-run
supabase db push --include-roles
supabase migration list
```

This procedure was tested locally with Supabase CLI 2.109.0. Other versions
and hosted deployments may handle sessions differently.

If you saw `permission denied to set parameter "hnsw.ef_search"`, confirm
the failed transaction rolled back and check the recorded history first.
Resume at the first missing file. Never reset a populated project, edit an
installed package, grant superuser access or mark failed migrations applied.

The baseline migration owns an explicit transaction,
temporarily relaxes its private-table RLS only inside that transaction while it
proves exact existing metadata, and rolls the entire change back on any
mismatch. The additive relevance migration does not relax canonical-table RLS;
its derived tables have RLS enabled and forced and are reachable only through
the fixed API functions. Expose exactly the `branespace_crm_api` schema in the
project's Data API settings.

### Optional semantic services

For shared records alone, skip to [Connect Branespace](#connect-branespace).
These services do not resolve the [current search limitation](#semantic-relevance).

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
    timeout_milliseconds := 60000
  );
  $schedule$
);
```

Each invocation claims eight leases at a time and drains up to 64 facets.
It stops admitting another batch after 20 seconds, an empty/short claim, or
any failed/uncertain batch. Already claimed work finishes under its existing
lease; the 20-second budget is not cancellation. This avoids waiting another
minute after each eight-facet batch. Deploy the updated worker and update the
existing schedule's HTTP timeout to apply these bounds.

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

### Connect Branespace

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
uncertain outcomes, the Edge Function recipe, and SQL migration contracts
without contacting a real Supabase project. This is focused R&D evidence.

`python3.14 -I -B scripts/rehearse_report_authority.py` exercises the real
PostgreSQL RPCs, historical foreign keys, replay, replacement, tombstones,
invalid-reference rollback and role boundaries. It requires Docker and the
already available `pgvector/pgvector:0.8.7-pg17` image. It creates and removes
only its randomly named container, exposes no host port, downloads no image
and contacts no Supabase project. This does not qualify hosted PostgREST or
Edge Function deployment.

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

### Building and checking this source release

Before the Python source verifier, install the pinned UI dependencies with
`npm --prefix ui ci`, then run `npm --prefix ui run build:check` and
`npm --prefix ui test`. The Python contextual-view test runs that UI suite too.
The shipped JS/CSS assets are built from local Solid/UIKit sources; runtime
iframes load no npm package or CDN.

For optional Supabase installations, follow the complete ordered migration list
under [Provisioning Supabase](#provisioning-supabase). Apply all missing
migrations explicitly before using shared records.


## Development: interactive results from ordinary SELECT

Version 0.7.5 uses `crm.records.dml.v4`. Typed reports require the new explicit
remote provisioning above when Supabase mode is selected. Exact manifest,
contract and runtime digests distinguish this revision; no release artifact or
remote migration is published by this change. Refresh the installed source and
saved Agent tool selection after updating Core.

To count all contacts, omit `where`. A lifecycle stage is a business field.
Active records are already selected. For example, this request returns stages
for the chart and keeps display names in the local card.

```json
{"operation":"select","record_type_id":"crm.contact.v2","fields":["lifecycle_stage"],"limit":50}
```

In local Core storage, each successful `select` may supply a bounded
`presentation_json` snapshot to the installed v4 query-result view. The Related
panel offers the actual returned rows as a chart and sortable table, independent
of fuzzy relevance or indexing readiness. One renderer/source/conversation
consent lets subsequent result cards open in that conversation. The chart title
names the CRM records and their grouping. Partial results are labeled at the top,
with coverage details below the controls. Typing in the search field opens the
sortable table and shows matching rows. The first column identifies each record
by its display name when available. New result cards retain the name from the
selected revision. Older cards can show the name from that same local record
revision, including after a rename. Linked accounts, contacts and opportunities
use their captured names in both the chart and table. A reference whose name
was omitted reads “Name unavailable.” Switching back to Chart keeps the filter.
All filtering, grouping and sorting use the saved rows.

The snapshot contains at most 50 rows, 12 scalar columns and 24 KiB. Long or
structured columns and unsafe integers are omitted explicitly; partial scan,
continuation and truncation facts remain visible. It is historical evidence, not
a live or whole-database count. Only the opted-in presentation field is retained
by Core after proved successful settlement, with invocation/conversation
provenance. The raw tool transcript remains ephemeral. Failed, uncertain,
schema, rejected and mutation responses offer no query chart. Existing explicit
saved reports and all CRUD dialogs remain available.

This v4 retention profile is local-only; it does not mirror Supabase results.
Earlier conversation turns have no retained SELECT payload and cannot produce
these charts retroactively. Run a fresh SELECT after updating the source/binding.
