# Branespace Simple CRM

`ai.branespace.crm.simple` is the official small CRM example for Branespace.
It demonstrates that a plugin can contribute a meaningful application domain
without placing CRM-specific behavior in Core or the Web Shell.

Version 0.3.1 owns five related record types without adding CRM vocabulary to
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

Version 0.3.1 also admits one explicitly selected `supabase` mode. In that mode,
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

## Provisioning Supabase

Connection configuration never runs remote SQL. Provision the plugin-owned
schemas separately by applying
`supabase/migrations/20260831100001_create_remote_domain_record_authority_v1.sql`
with a Supabase database owner or migration role. Use a transactional migration
runner such as `supabase db push` / `supabase db reset`, or invoke `psql` with
`-v ON_ERROR_STOP=1 -f`; never execute the statements one by one. The migration
owns an explicit transaction, temporarily relaxes private-table RLS only inside
that transaction while it proves exact existing metadata, and rolls the entire
change back on any mismatch. Then expose exactly the `branespace_crm_api`
schema in the project's Data API settings.

Create a Supabase secret key for a trusted server-side Branespace installation.
Do not use an anon or publishable key and never place this key in the browser.
In Branespace, create the **Simple CRM Supabase** connection with the project
root URL (for example, `https://PROJECT_REF.supabase.co`) and the required
`secret_key`. Selecting the external mode is a separate high-risk authorization
ceremony; a working connection by itself grants no record egress or mutation.

The bootstrap is idempotent for the exact schema and declaration bundle and
fails closed on incompatible metadata. It is not a Core migration and is not an
automatic remote upgrade mechanism. The manifest lists the SQL as an inert
runtime artifact only so its exact bytes remain release-bound; Core never
executes it.

## Development verification

From this checkout, with Python 3.14 and Ruff available:

```console
python3.14 -I -B scripts/verify.py
```

The verifier covers source boundaries, strict transport, provider mapping,
uncertain outcomes, and the SQL migration contract without contacting a real
Supabase project. This is focused R&D evidence. Canonical release qualification additionally
requires a committed clean checkout, an exact Core compatibility coordinate,
immutable artifact digests, and explicit release-qualification approval.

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
