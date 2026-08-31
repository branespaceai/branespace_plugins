# Branespace Simple CRM

`ai.branespace.crm.simple` is the official small CRM example for Branespace.
It demonstrates that a plugin can contribute a meaningful application domain
without placing CRM-specific behavior in Core or the Web Shell.

Version 0.2.0 owns five related record types without adding CRM vocabulary to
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
sandbox. The app may query and read only this release's five declared record
types and may ask the trusted Shell to open their create, update, or
logical-remove forms.
It receives no bearer, generic transport, direct mutation values, or external
network access.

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

## Runtime boundary

Version 0.2.0 has no Python/backend runtime. The activated declarations are
interpreted by Core's generic domain-record substrate, and the trusted Shell
renders the inert CRUD descriptions. The plugin does not register a backend
handler, duplicate Core's transaction, or ship an unused CRM-specific ranker.
The generic spatial semantic provider ranks the host-selected bounded semantic
text declared here. The only executable artifacts are the verified local
`web/simple_crm.js` and `web/simple_crm.css` sandbox assets.

## Development verification

From this checkout, with Python 3.14 and Ruff available:

```console
python3.14 -I -B scripts/verify.py
```

This is focused R&D evidence. Canonical release qualification additionally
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
