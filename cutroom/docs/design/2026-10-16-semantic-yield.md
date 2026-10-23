# Cutroom Studio: what the plugin should semantically yield

Date: 2026-10-16. Mode: R&D. Companion to `2026-10-16-analysis.md`.
Status: analysis for owner review; nothing implemented, Core untouched.

## 1. Verdict in one paragraph

Yield in Branespace is not a feature a plugin adds; it falls out of the
record vocabulary a plugin declares. Every `domain_record_type` with
`semantic_fields` becomes a candidate particle in any conversation whose
text is relevant, and every contextual (bridge v3) view bound to that
record type becomes the "mini-app" a particle can open. The video plugin
should therefore yield two kinds of branes: **projects** and **media
assets** (the video files as metadata branes: name, duration, format,
fingerprint, notes, marks; never the bytes, which cannot enter Core).
On top of them it should offer three mini-apps: a **Project card**, a
**Media player / trimmer** and, later, the **Editor** itself bound to a
project. For "ask from any conversation" questions ("how many clips are
longer than two minutes?") the Branespace path is a plugin **Agent
function tool** over the same records, as `crm_dml` / `erp_dml` do,
optionally with a v4 tool-result view that charts the answer. Two facts
bound all of this: computed values can only reach a record through a
contextual view's reviewed `propose_update` or through the Agent tool,
and the mini-apps run in the same sandbox as the Studio, so a player
must ask the user to re-open the file before it can play.

## 2. How yield works today (verified in Core and the Shell)

1. **Vocabulary is the yield surface.** A record type declares
   `display.label_field`, `display.summary_fields` (host-derived label
   up to 160 and summary up to 512 scalar values) and `semantic_fields`
   (plugin-chosen text, at most 2 KiB per record). `semantic_facets`
   declare the same material for the relevance federation; the admitted
   material kinds are `text`, `raster_image` and `raster_region`. ADR-157
   states that audio and video material "remain unadmitted", so a video
   can never be embedded as media; only its text can.
   Sources: ADR-150, ADR-151 lines 94-147, ADR-157 lines 48-75,
   `kernel/domain/extensions/relevance_declarations.py:67-70`.
2. **Two relevance lanes.** ADR-151's bounded neighborhood ranks the
   newest 256 eligible records against the conversation's recent
   messages with the local lexical provider (at most 24 neighbors).
   ADR-156's federation ranks declared facets through authority-affine
   providers; in local mode the route is `host_local_projection`, so the
   host embeds the declared text with the user's configured embedding
   model. Projection output is replaceable evidence; it never becomes a
   relation and never feeds the model (ADR-151 lines 190-218).
3. **Particles.** The Shell renders validated targets as generic
   particles (label, summary, score, rank) beside the conversation with
   no plugin-specific branch. Selecting one emits a typed activation
   intent carrying only record type, id and revision.
4. **What opens from a particle** (`shell/web/src/modules/spatial/
   records/neighborhood.ts:138-184, 487-510`):
   - if the record type declares a `read` presentation, the host-owned
     read form (ADR-152) opens; an installed contextual view is offered
     as a separate interactive action;
   - if it declares no `read` presentation, the contextual view opens
     directly, and the Shell may **offer it automatically** for the
     top-ranked record when feedback eligibility allows.
   This is a plugin-side lever: declaring or omitting the `read` form
   decides whether a particle opens a form or a mini-app.
5. **Mini-app = contextual v3 view.** Bound to at most eight same-plugin
   record types (`subject_access`, kind `domain_record` only), it gets
   `context.read` (the full record document) and may call
   `domain_records.propose_update` with a complete document under host
   review; query, read of other records and `present_*` are denied. The
   user authorizes the view for the conversation once; the host owns
   the expand control, conflicts and uncertain outcomes. The frame is
   the same ADR-153 sandbox as the Studio: no media elements, no
   network, no storage, no downloads.
   Sources: ADR-153 lines 456-470, `sandboxViewProtocol.ts:78-90`.
6. **Questions from any conversation** are answered by the Agent through
   a plugin function tool, not by the projection. `crm_dml` accepts one
   bounded `logical_record_dml.v1` statement, runs it over the host
   service `domain.records.service.v1` with per-operation approval, and
   may return a `presentation_json` snapshot (at most 32 KiB) that a v4
   contextual view renders automatically in the conversation ("CRM query
   chart"). This path needs a Python entrypoint, a capability contract
   and a provider. Sources: `crm.simple/crm_dml/contracts.py`,
   `app/services/agents/tools/preparation/services.py:76-79`.
7. **Who can write computed values.** A workspace (v1) view cannot; host
   forms accept only typed values. A v3 mini-app can, for its bound
   record, via `propose_update`. The Agent tool can, via `create`,
   `replace` and `tombstone` with approvals. There is no
   `propose_create` and no relation from a record to a `core.artifact`.
8. **Caps that matter:** 64 KiB record document, no floats, 32 activated
   record types across all plugins (14 used), 16 view types per
   manifest, 8 subject types per v3 view, 2 KiB semantic text per record.

## 3. Candidate yields and verdicts

| Candidate | Verdict | Why |
| --- | --- | --- |
| Project branes (`cutroom.project.v1`) | Yes, from 0.1.0 | Name, description, tags, notes are natural relevance text ("the product trailer"). Already in the recommended 0.1.0 scope. |
| Media asset branes (`cutroom.media.v1`) | Yes, as metadata | File name, duration, dimensions, codec, fingerprint, notes, tags, marks. This is what "yielding a video file" can mean here: the brane that stands for the file, never its bytes. |
| Render receipts (`cutroom.render.v1`) | Defer | Without an export path a render receipt describes bytes nobody can open. Keep renders as entries inside the project document; promote to a type if export ever lands. |
| Project card mini-app | Yes | Read-only overview drawn from the project document: duration, format, track and clip summary, effects used, render history. Cheap, honest, works with `read` omitted so a particle opens it directly. |
| Media player mini-app | Yes | Opens on a media brane, asks to re-open the file (relink by fingerprint), then plays with WebCodecs on a canvas with a scrubber. Also shows marks. |
| Trimmer mini-app | Yes, merged with the player | In/out handles plus "Save marks" proposes an integer-only update of the media record. A small, meaningful demonstration of the reviewed write path. |
| Editor mini-app bound to a project | Phase 2 | The full Studio in contextual placement with `propose_update` as its save. Heavy frame, but the same bundle; the host expand control gives room. This is also the only durable-timeline path. |
| Agent tool `cutroom_dml` | Phase 3 | Lets any conversation ask about projects and media and lets the Agent create media records with computed facts after the user supplies them. Copy the `erp_dml` interpreter; add a `presentation_json` for a v4 "media list" view (table plus duration chart). |
| Player for a video attached to a conversation message | No | Contextual subjects are `domain_record` only; attachments cap at 16 MiB and the Shell cannot play media. Not reachable today. |
| Semantic yield of visual content (poster frames) | No | Only `raster_image` content objects can be facets, and a view cannot create content objects. Yield visual meaning as text instead (title texts, clip names, user notes). |

## 4. The "video file" question in detail

A media brane is honest only if its document says where truth lives:

```json
{
  "schema": "cutroom.media.v1",
  "name": "interview_take3.mp4",
  "size_bytes": 412_338_904,
  "fingerprint": "sha256:...",
  "duration_us": 312_450_000,
  "width": 3840, "height": 2160, "fps_milli": 29970,
  "video_codec": "avc1.640033", "audio_codec": "mp4a.40.2",
  "notes": "Second interview, good lighting from 1:20",
  "tags": ["interview", "b-roll"],
  "marks": [{"label": "best answer", "in_us": 80_000_000,
             "out_us": 95_000_000}],
  "yield_text": "interview_take3.mp4 interview b-roll best answer ..."
}
```

- No filesystem path. ADR-150 forbids paths used as authority, and an
  informational "last known folder" is unsettled; 0.1.0 omits paths and
  relinks by fingerprint, then by name plus size with a warning.
- `yield_text` is a plugin-curated, bounded (2 KiB) string that the
  mini-app regenerates on every save: name, tags, mark labels, notes.
  Pointing `semantic_fields` at one flat field avoids depending on
  array selectors and keeps the embedded text deliberate. The same
  pattern applies to projects: clip names and title-card texts are the
  most searchable thing about a cut, so the editor writes them into
  the project's `yield_text` when it saves.
- Privacy: everything in `semantic_fields` enters the local relevance
  projection and, with a cloud embedding model configured, that
  provider. File names and notes are user content; the README must say
  so, and `yield_text` must never include fingerprints or paths.

How a media brane gets its computed facts, given that the Studio cannot
write them: the user creates the media record with a host form (name,
notes, tags), opens its Player from the particle, re-opens the file, and
the Player proposes an update that fills duration, dimensions, codecs,
fingerprint and `yield_text`. Every computed write is reviewed, which is
the Branespace model, not a workaround. Phase 3's Agent tool adds the
second write path.

## 5. Mini-app design rules

- One view identity per purpose: `cutroom.project_card.contextual.v1`,
  `cutroom.media_player.contextual.v1`, later
  `cutroom.editor.contextual.v1`. Separate identities give the user
  a clear consent scope and let the card be auto-offered while the
  editor is explicit.
- Omit the `read` presentation for media so a particle opens the Player;
  keep `read` for projects in 0.1.0 (the card arrives with Phase 2), or
  omit it once the card exists. Verify in Phase 0 that Core accepts a
  record type without a `read` presentation (the Shell handles it; the
  manifest validator only requires create/update to carry required
  fields).
- Mini-apps reuse the Studio bundle's media, render and audio layers;
  only the bridge adapter differs (ERP already builds two entries).
- A mini-app says plainly when its media is offline and what it needs
  ("Re-open interview_take3.mp4 to play it"). It never claims the file
  is stored in Branespace.
- Saves are integer-only documents under 64 KiB, preserved on conflict,
  never retried after an uncertain outcome (ERP planner rules).

## 6. Phasing relative to the main plan

| Phase | Yield deliverable |
| --- | --- |
| 0.1.0 (option B, decided) | `cutroom.project.v1` and `cutroom.media.v1`, each with host forms and text facets on name, description, tags, notes. Both appear as particles; selecting one opens the host read form. Media branes are created and tagged by hand until Phase 2 fills their computed facts. |
| Phase 2 | Contextual views: Project card, Media player / trimmer with reviewed saves (fills computed facts, marks, `yield_text`), Editor bound to a project with durable timeline saves. Relink by fingerprint. |
| Phase 3 | `cutroom_dml` Agent tool (Python entrypoint, contract, provider, per-operation approvals) plus a v4 "media list" tool-result view. This is what makes "how many clips do we have longer than two minutes?" answerable from any conversation. |

Phase 2 costs roughly three to four days on top of the main plan (two
bridge adapters, two small apps, relink flow, tests). Phase 3 costs
roughly three days by adapting `erp_dml` (interpreter, contract digest
generation, tests) and one more for the v4 view.

## 7. Decisions needed from the owner

1. Decided 2026-10-16: yield both projects and media assets in 0.1.0
   (host forms only); mini-apps follow in Phase 2 as proposed.
2. Mini-app set for Phase 2: Project card, Media player / trimmer,
   Editor bound to a project (recommended all three, card first).
3. Whether media particles should open the Player directly (no `read`
   form) and be eligible for the Shell's automatic offer.
4. Whether Phase 3 (Agent tool plus v4 chart) belongs in this plugin's
   roadmap now; it is the only path for cross-conversation questions
   and the only second write path for computed facts.
5. Acceptance of the privacy posture: file names, tags, notes and mark
   labels become relevance text that follows the user's embedding
   configuration; fingerprints and paths never do.
