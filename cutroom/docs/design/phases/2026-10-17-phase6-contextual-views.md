# Cutroom Studio: Phase 6, contextual mini-apps

Date: 2026-10-17. Mode: R&D. Status: built and verified as recorded below;
not committed. Plugin version 0.2.0. Companion to
`2026-10-16-semantic-yield.md` (sections 3 and 5) and `2026-10-16-analysis.md`.

## What was built

Two ADR-153 bridge v3 contextual views, each bound to one record type and
opened from that record's particle beside a conversation:

| View | Bound record | Access | Bundle |
| --- | --- | --- | --- |
| `cutroom.project_card.contextual.v1` "Cutroom project card" | `cutroom.project.v1` | `read` | `web/project_card.js` (41 KB), `.css` (60 KB) |
| `cutroom.media_player.contextual.v1` "Cutroom media player" | `cutroom.media.v1` | `read`, `propose_update` | `web/media_player.js` (280 KB), `.css` (60 KB) |

- `ui/src/contextual/bridge.ts`: a strict v3 client with the same discipline
  as the Studio's v1 client (exact envelope keys, nonce binding, error codes,
  16 in flight, the 1,024-request budget, 31 s read and 31 min proposal
  deadlines, close on any invalid reply). Its methods are
  `host.appearance.subscribe`, `context.read` and
  `domain_records.propose_update`; nothing else is reachable from the
  mini-apps, and the bundles never contain a v1 method name.
- `ui/src/contextual/context.ts`: validates the `context.read` result
  exactly (subject, record through the existing v1 read validator, host
  theme and display mode) and refuses a subject for another plugin, type or
  record, a record whose declaration digest differs from the subject's, and
  a null document. The subject's `observed_revision` is the host's binding
  revision; proposals use the record's current revision, which the host
  returns after each completed save.
- `ui/src/contextual/subject.ts`: one store per mount for the bound record:
  load on ready, explicit reload, reviewed save with the outcome rules of
  ERP's planner: `completed` re-reads the record, `conflict` keeps the draft
  and blocks saving until an explicit reload, `cancelled` and `unavailable`
  keep the draft, `outcome_unknown` or a missing reply lock saving for the
  rest of the mount; nothing is retried by the view.
- `ProjectCard.tsx`: read-only. Name, status badge, a format box with the
  project's aspect ratio, frame rate, status, tags, description and notes,
  revision and change time, "Reload latest". It changes nothing; the
  manifest grants it `read` only, so the host would refuse a proposal even
  if the shared bridge code asked for one.
- `MediaPlayer.tsx` with `mediaModel.ts`: starts offline and asks the user
  to re-open the file ("Open file…" or a drop onto the stage). The file is
  inspected with the existing `media/inspect.ts` (mp4box index, SHA-256
  fingerprint over size, head and tail mebibyte). Relink rules: a recorded
  fingerprint is authoritative (mismatch is refused with the reason); a
  record without one binds to the chosen file with visible warnings when the
  name or size differ, and the first save records the fingerprint. Playback
  reuses `media/player.ts` on the WebGL2 compositor (one playback per mount,
  created lazily). Transport, scrub bar with the in/out span, I and O keys,
  Set in / Set out / Clear / Play range, marks with Go to, Play (pauses at the
  out point) and Remove, a label field and Add mark. Facts show the record
  against the file with changed values highlighted. "Changes to save" lists
  every field a proposal would change.
- A proposal is the complete record document: the file's facts (kind,
  container, codecs, duration, dimensions, size, fingerprint; a fact the
  file lacks removes a stale field), the draft marks and a fresh
  `yield_text` built from name, tags, mark labels and notes (2 KiB cap,
  never a fingerprint or a path). Integers only; the 64 KiB canonical budget
  and the mark schema are checked before sending. Relevance text alone is
  never a reason to save: the "changed" test ignores it.
- `scripts/build_manifest.py` declares both views from one table and lists
  six runtime artifacts; `ui/build.mjs` builds three IIFE bundles with the
  same Core text rules; version 0.2.0 in the manifest, `pyproject.toml` and
  the README.
- Harness: `rd/harness/contextual.html` replays the v3 protocol (`?view=card`
  or `?view=player`, `frame=srcdoc|url|plain`). The fake host answers
  `context.read` from one in-memory record and `propose_update` with a
  confirm dialog that shows the field differences or with a forced outcome;
  "Edit record elsewhere" bumps the revision. `frame=plain` evaluates the
  bundle in the page so the harness can synthesize a 6 s MP4 with WebCodecs
  and drop it into the player; it is not the Shell frame.
- Tests: 66 vitest tests (21 new: v3 bridge and context validation, media
  model, project card, media player with a real synthetic MP4 through the
  demuxer and fingerprint and a playback double) and 23 Python tests (4 new
  in `tests/test_contextual.py`: manifest binding, bundle protocol surface,
  source discipline, media schema), all through `scripts/verify.py` with
  Ruff.

## Verified

- `PYTHONDONTWRITEBYTECODE=1 python3.14 -I -B scripts/verify.py --ruff
  /Users/ivansivak/dev/projects/branespace/.venv/bin/ruff`: 23 tests, the
  build check and the browser suite (66) pass; Ruff check and format pass.
- Core (read-only checkout, `.venv/bin/python -I -B`) in a disposable home
  under the session scratchpad: `init`, `plugins install`, `plugins enable`
  and `plugins activate ai.branespace.cutroom` from the monorepo root all
  succeeded on 0.2.0 (manifest digest `sha256:ccddb3b0…`, runtime artifact
  revision `sha256:e76536…`). Core's manifest validator therefore accepts
  both v3 declarations (subject and record access match, `read` plus
  optional `propose_update`, contextual placement) and all six artifacts
  pass the activation text and size rules.
- Harness, desktop pane (Chromium), served from the plugin folder:
  - Project card in the exact frame protocol (`srcdoc` sandbox, handshake,
    appearance, `context.read`): name, status badge, format box
    (1080 × 1920, 25 fps), facts, tags, description and multi-line notes;
    "Edit record elsewhere" then "Reload latest" showed revision 2 and the
    appended note. Single column at 360 px, two columns at 780 px.
  - Media player in the exact frame at 360 px: handshake and the offline
    state with the "Open file…" action and the mark list (the pane cannot
    drive a file chooser inside the sandbox).
  - Media player in plain mode: a 6 s 1280 × 720 H.264 + AAC clip synthesized
    with WebCodecs (4.5 MB) and dropped onto the stage was inspected and
    linked ("not verified", the no-fingerprint warning), the first frame drew
    on the WebGL2 canvas, playback ran with the burnt-in frame counter, pause,
    Set in at the paused time, scrub to 4 s, Set out, a labelled mark added
    ("1 new mark" in the changes), facts listed as changes, and "Review &
    save" with a forced `completed` outcome produced a 593-byte proposal at
    revision 1 (facts, two marks, `yield_text` without the fingerprint),
    after which the re-read showed revision 2, "Linked · verified by
    fingerprint" and "No unsaved changes". "Play best answer" played from the
    in point and paused itself (at 4.77 s rather than 4.00 s: the pane runs
    animation frames at about two per second, so the stop lands on the next
    frame tick; a real browser ticks at the display rate). "Edit record
    elsewhere" plus a removed mark gave `conflict` from the host review path,
    the draft stayed and saving was blocked until "Reload latest" restored
    the stored marks at revision 3; a forced `outcome_unknown` locked saving
    with the uncertain message. Sound could not be heard in the pane.

## Decisions taken

- The project card is read-only; a status change belongs to the host form
  or a later decision.
- One proposal carries facts, marks and yield text together; the host's
  review shows the whole before and after document, so partial saves would
  only add paths without adding review.
- A recorded fingerprint cannot be overridden from the player. Rebinding a
  record to a different file means clearing the fingerprint in the host form
  first, which keeps that decision reviewable.
- Both record types keep their host `read` forms (owner decision 3 of the
  yield note stays open). A particle therefore opens the form and offers the
  mini-app as a separate action; the Shell's automatic offer only applies
  to types without a read form. Removing the media `read` presentation is a
  one-line manifest change plus the test that asserts the four forms.
- The v1 and v3 clients stay separate modules (as in ERP) rather than
  sharing a transport, so the verified Studio client is untouched.

## Not done or not verified

- The sandboxed frame's file chooser and drops were not exercised by hand;
  the player's media flow was driven in the harness's plain mode (no
  sandbox) with a synthesized clip, and in jsdom with a synthetic MP4. The
  same input and drop handlers are used in all modes.
- The views were not opened inside the real Shell beside a conversation
  (consent pane, particle action, expand control); Core's acceptance is
  proven by activation only. Phase 0 recorded that the desktop pane cannot
  load the Shell's URL-sourced sandboxed frames.
- Sound output could not be heard in the pane.
- No contextual editor bound to a project (durable timelines) and no Phase 3
  Agent tool; both remain as planned.
- `web/cutroom.js` was rebuilt from the shared checkout and therefore carries
  the real-browser verification session's integer-microsecond fix to the
  Studio players (`2026-10-17-real-browser-verification.md`); the build check
  matches the current sources and both sessions kept version 0.2.0.
- Nothing is committed.
