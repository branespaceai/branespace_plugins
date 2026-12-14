# AGENTS.md - Home Assistant

## Scope

These instructions apply to this plugin folder. The plugin is independent: it
is not made, endorsed or supported by the Home Assistant project. Version 0.2.0
is an R&D candidate that has never been run against a real Home Assistant.

## Boundaries

- Home Assistant is the record authority (ADR-154 external mode). Core and this
  plugin store, cache or mirror nothing; every call reads live and forgets.
- Read only. No service call, no POST, no write surface: `create`, `replace`
  and `tombstone` are refused before any request. Writes (design D11) need an
  owner decision; physical actuation needs stricter authority (SECURITY.md).
- One configured origin; GET plus the one WebSocket registry exchange;
  `http` only to private, loopback or link-local addresses after resolution;
  `https` with system trust, TLS 1.2 floor and hostname verification.
- The token comes only from `require_secret("access_token")` and never enters
  a record, log, error or output. Records whose text contains it are withheld.
- Use only public `branespace.plugin_api` facades at runtime; never import
  another plugin. Tests may import Core internals to check Core's own rules.
- Printable ASCII and LF, at most 15 entries per directory and 1,000 lines per
  file. `plugin.json` is generated: `scripts/build_manifest.py`.

## Design decisions applied (proposed 2026-11-28, awaiting owner confirmation)

The design (docs/design/2026-10-24-design.md, revision 3.1) marks D1 to D13 as
open. 0.1.0 applies every recommended default:

- D1 names: folder, id, display name as in the design; modes `local` and
  `home_assistant`; tool `ha_records`; tile `ha.device_tile.contextual.v1`.
- D2 the five record types; D3 `read` forms for instance, area and device only.
- D4 relevance through `semantic_snapshot` and Core's lexical ranker only.
- D5 and D12 `recent_24h` on entity reads of numeric states, 96 points; 200
  points per history day; 7 dates per tool call.
- D6 fixed scope policy; settings hold only `storage_mode`.
- D7 network rules of design section 10; D8 dedicated non-administrator user.
- D9 registry ids, UUIDv5 ids, revisions from registry `modified_at`.
- D10 Registry R&D; D13 empty local dataset with no create forms.
- D11 writes stay out.

## Deviations from the design, with reasons

1. Ids below the instance use the instance record id as UUIDv5 namespace
   (`uuid5(instance_id, "<type>|<key>")`); the instance id is the design's
   formula. Reason: the tool must compute history-day ids without the host.
2. `get` and `history` find entities on query pages (ordered by entity id)
   instead of computing entity ids: registry-keyed ids cannot be derived from
   an entity id, and the tool never learns the host.
3. The tool pages 32 entities per call, up to 32 pages (1,024 entities), so a
   worst-case page stays under Core's 64 KiB reply bound.
4. `digest` (undefined in revision 3.1; revision 2 is unavailable) is a JSON
   array of area, device and unit, so `list` can filter on query summaries.
5. History days also carry `name`, Core's required label. `entity_category` is
   declared but never emitted: in-scope entities have none.
6. A failed history request on an entity read omits `recent_24h` and keeps the
   live state; a failed history-day read fails closed.
7. The tile vendors only the ASCII files of the pinned UIKit snapshot (same
   commit and bytes as Simple CRM) and applies the appearance itself: four
   canonical files contain non-ASCII text and must not be patched.
8. Numeric means the current state parses as a number, for charts and days.

## Audit changes

- 2026-12-04: An entity with no friendly name and no registry name used its
  entity id as its name. Entity ids may hold 255 characters, but the record
  schemas cap a name at 160, so one such entity failed Core's record
  validation, which fails the whole page or snapshot that carries it.
  `Catalog.entity_name` now cuts the id to `MAX_NAME_BYTES`.
- 2026-12-05: `Catalog._area_name` had the same gap: an area with no name used
  its id, which `_text_key` keeps up to 255 bytes, as the area's name and as
  the `area_name` of its devices and entities, all capped at 160. It is now cut
  the same way. `tests/ha_authority/test_authority.py` checks both cases.

## Build notes

- `ui/package-lock.json` is Simple CRM's lock (identical dependency set) with
  the package name changed, written one package per line so it stays under
  the 1,000-line rule. `npm ci` reads the same JSON; `npm install` would
  rewrite it in npm's own layout, so re-compact it after any dependency change.
- `ui/metadata/licenses/runtime-dependencies.txt` lists exactly the packages
  inside `web/device_tile.js`: solid-js, @kobalte/core, @kobalte/utils,
  @solid-primitives/refs and @solid-primitives/utils, all MIT.
- Never let a build or test write into another tree: `build.mjs` and
  `vite.config.ts` keep caches in a temporary folder.

## Development

R&D only; never describe this as release qualification. From this folder:
`"$BRANESPACE_CORE/.venv/bin/python" -I -B scripts/verify.py` (manifest check,
unit tests against the fake Home Assistant, Ruff from PATH). UI:
`cd ui && npm ci && npm test && npm run build:check`. Never contact a real
Home Assistant from tests, and do not commit without the owner's approval.
