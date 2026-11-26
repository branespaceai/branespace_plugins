# Cutroom Studio 0.7.2: the Agent link (bridge v6)

Date: 2026-11-25. Mode: R&D. Implementation evidence for one slice; not
architecture authority.

## 1. Why

Core's ADR-153 gained a v6 workspace profile: an installed app may offer
its open, unsaved document to the Shell's Agent through two app-owned
contracts, `describe` and `propose`, and keep Apply, Discard and Save to
itself. Codex connected Cutroom to it in plugins commit `00321df` as
0.7.1. That commit's Cutroom half never reached `main`, which stayed at
0.7.0 (bridge 5, view `cutroom.studio.view.v2`).

This slice puts that work on `main` as 0.7.2 with the fixes that the
first run in a real Shell and an upgrade test asked for.

## 2. What 0.7.2 does

- The manifest declares two capability contract packages
  (`scripts/agent_contracts.json`): `cutroom.document.describe.v1`
  (request `{offset}`, response `{page}` of at most 12,000 characters)
  and `cutroom.document.propose.v1` (a title's `text`, zero-based
  `track`, `start_us`, `duration_us`; response `{status: "previewed"}`).
  The workspace view names them in `agent_access` and uses
  `bridge_version: 6`. The three contextual views stay on bridge 3,
  byte for byte as 0.7.0 declared them.
- `ui/src/app/agentPreview.ts` registers the open cut with
  `window.braneView.agent.openDocument` once per opened cut.
  - `describe` returns one JSON page: project settings, total length,
    tracks (index, kind, name), the selection, the playhead, twelve
    clips (id, track, start, length, in, out, kind, name), `next` for
    the following page and the pending preview. Times are whole
    microseconds. Nothing about a media file beyond its name leaves the
    frame: no bytes, paths, sizes or fingerprints.
  - `propose` builds the title with the timeline's own `addTitle` and
    `validateTimeline`. It stages the result beside the cut; the cut and
    its history are untouched. A proposal that cannot be staged gets a
    correction of at most 300 characters.
  - Apply records the staged cut as one undo step, and only on the cut
    the preview was staged on. Discard drops it. Both tell the host.
- The person sees a pending preview in three places: the Program monitor
  plays the staged cut, the timeline draws a dashed, non-interactive
  clip where the title would land, and a bar between the viewer's head
  and its picture names it ("Title ... on V2 at 3.00 s for 2.00 s") with
  Discard and Apply. The status bar says what happened at each step.
- The way in is the Studio's own **AI** menu, beside File. "Open
  Conversation" calls `braneView.agent.openConversation()` straight
  from the menu action; the Shell honours it only during a person's
  action and opens the conversation that belongs to this window. The
  item is disabled on a Shell without the call. The owner decided on
  2026-11-26 that an app's AI entry lives in the app's own menu and
  that no Shell row sits above an app.
- A title may be staged after the cut's end ("add a closing title").
  While it is pending, the playhead may go as far as the staged cut
  does and the timeline is drawn wide enough for the dashed clip, so
  the title can be scrubbed and played before it is applied. When the
  preview ends without Apply, a playhead left beyond the cut returns to
  the cut's end.

## 3. What changed from the unpublished 0.7.1, and why

1. **View id `cutroom.studio.view.v3`, version 0.7.2.** Core fixes a
   view id's declaration digest for a home's whole history. The digest
   covers the title, description, paths, bridge version and every access
   list. 0.7.1 changed the bridge version and added `agent_access` under
   the v2 id, so every home that had activated 0.7.0 refused it with
   `activation_declaration_identity_drift`. The version is 0.7.2 because
   some home may have activated 0.7.1 while a local branch held it, and
   Core refuses changed files under an unchanged version.
   `tests/test_manifest.py` now pins every view's declaration to its id.
2. **The preview bar left the toolbar.** In 0.7.1 it was the first child
   of the toolbar's three-column grid. That pushed File, Undo, Redo,
   Title, Shape and Render into a second row that could not be clicked
   while a preview was pending. The bar now sits in the viewer, in the
   layout rather than over the picture, so a title placed at the top of
   the frame is never hidden by the bar that asks about it.
3. **The document is named after the cut.** 0.7.1 named it after the
   Library selection, so selecting a project re-registered the document
   and the Shell asked for consent again under that project's name,
   although the open cut had not changed. The name is now the project
   file's, or "Untitled cut", read when a cut opens. New and Open change
   the cut and its name in one batch, so the Agent never sees a new cut
   under the old name.
4. **The revision counts the cut alone.** 0.7.1 also counted the
   playhead and the selection. The host answers `stale` when the
   revision moved between the Agent's read and its proposal, and the
   model must then read and propose again. Scrubbing, selecting a clip
   or playing the cut while the Agent worked therefore cost a round
   each, and playback made a proposal impossible. A proposal names its
   own track and times, so neither the playhead nor the selection can
   invalidate it. Shumbark 0.0.48 made the same change.
5. **Corrections the Agent can act on.** A blank title, one over 400
   characters, a track that is not a video track and an occupied start
   are refused with the reason. `addTitle` moves a title to the nearest
   free start; staging that silently would let the Agent report a time
   the preview does not have, so a move of a frame or more is refused
   with the free start named.
6. **An edit by the person withdraws the preview.** In 0.7.1 the bar
   stayed and Apply then failed. Now any change to the cut drops the
   preview, tells the host, and the status bar says why, after the
   edit's own message.
7. **Wording.** The notice shown outside the application host and the
   comments said bridge v5.

The view description gained one sentence about the Agent. A new id was
the only moment to change it.

## 4. Verification

Focused conformance evidence, not release qualification.

- Gate: `python3.14 -I -B scripts/verify.py --ruff <ruff 0.15.20>` with
  `BRANESPACE_CORE_ROOT` at a git archive of Core `e96f4b5d7`: 29 tests,
  none skipped, Ruff clean. `npm test`: 24 files, 149 tests. New tests:
  `ui/tests/app/agentPreview.test.ts` (9), `agentBar.test.tsx` (3),
  `aiMenu.test.tsx` (2) and one in `fileActions.test.tsx`. Each of
  twelve fixes was removed in turn and a test failed every time.
- Harness: `rd/harness/studio.html` speaks v6 and has an Agent bar that
  plays Core's part. Checked there: read, stage, read back, refine,
  Apply, a stale proposal after an edit, Undo, Discard, a hand edit
  against a pending preview, scrub and select between read and proposal,
  the four refusals, detach, a Library selection, File > New, and the
  bar's place above the picture at 1,680 and 1,010 pixels.
- Activation, Core `e96f4b5d7` command line, fresh disposable homes,
  each ending with install, enable and activate of 0.7.2 succeeding:
  0.7.0 active; 0.7.1 active; 0.7.0 active with 0.7.1 tried and refused;
  0.7.1 active with 0.7.0 tried and refused; no Cutroom at all.
- Shell after the upgrade, same Core. From 0.7.0 with the Studio open:
  the old tab reads "This installed view release is no longer current";
  "+ View" > Cutroom Studio asks to authorize 0.7.2 and opens it. From
  0.7.1: the old tab is gone; "+ View" does the same.
- Live Agent, same Core, local `qwen3.8:27b-mxfp8` through Ollama, the
  Shell's "Open conversation", its profile picker and its consent. The
  consent names "Untitled cut", also with a Library project selected.
  "Amber Table" for two seconds at the playhead staged in 28 s; a rename
  to "Evening Table" in chat replaced the preview in 18 s; Apply added
  exactly one title and one Undo restored the cut; a second title was
  discarded with the cut and its history unchanged; moving a clip by
  hand withdrew a pending preview, and the next request staged on the
  new cut; the project card opened from the record's particle.
  Seven turns: five completed, one failed in the model's final reply
  after the preview was staged (`provider_failed`), one ended when a
  computer command the model proposed was denied.
- The bar moved into the viewer's layout after that run. That bundle
  was checked again: gate, the activation matrix, and one live turn in
  the Shell (staged, bar above the picture, Apply, Undo).
- An independent read of the code then confirmed the guarantees (only
  the cut counts in the revision, no off-by-one in paging, the preview
  id stays in step with the host through edit, Apply, Discard,
  refinement, detach and reopen, one undo step, nothing changes before
  Apply, no path, size or fingerprint in the description) and found
  what section 5 lists. The fixes were checked in the harness in a real
  browser (scrub into and play through a title staged after the cut's
  end, Space and Enter on Apply and Discard, a dashed clip at 45 s,
  File > New with a preview pending), and the final bundle again passed
  the gate, the activation matrix and opening in the Shell from
  "+ View". No model turn was run on that last bundle: for ordinary
  content it exchanges the same bytes with Core as the one before.
- The AI menu came last, on 2026-11-26, and was checked against a copy
  of Core's working tree of that day, which holds the conversation call
  and the bridge 6 file fix but is not committed there: the gate, the
  upgrade from 0.7.0, "+ View", then AI > Open Conversation with real
  clicks. The Shell opened a movable window titled "Cutroom Studio .
  Untitled cut" with a new conversation of this window's own, and no
  row sat above the Studio. File > Save reached the Shell's "Choose
  destination" dialog and was cancelled there. No model turn was run:
  that home had no tool profile.

## 5. Found by the independent read and fixed

- The viewer played the staged cut while the playhead was still bound
  to the applied cut. A title staged after the cut's end could not be
  scrubbed, and playing into it made the monitor seek against itself.
  The dashed clip was missing when the title lay beyond the drawn
  thirty seconds. (Also true of 0.7.1.)
- Space on Apply or Discard toggled playback, because the monitor takes
  Space for everything inside it and the bar now sits inside it.
- New or Open with a preview pending reported "The Agent withdrew its
  preview" for an instant. The preview now goes with its cut silently
  and New's or Open's own message stands.
- A name cut inside an emoji left a lone surrogate in the document's
  label, which the Shell's sharing review refuses. Labels and refusal
  reasons are now well formed.
- A page was bounded only by arithmetic. It now holds fewer clips when
  twelve would pass 12,000 characters, and control characters in names
  become spaces.
- Apply now changes the cut and ends the preview in one batch.

## 6. Limits

- One title at a time, on a video track. The contract offers nothing
  else; clips, effects and transitions stay with the person.
- The playhead does not move to a staged title. Outside the title's
  time the monitor shows no change; the bar and the dashed clip say
  where it is.
- The toolbar's project name clips at the docked width. It did before;
  the dock makes it more visible.
- After an update Branespace asks again for what it binds to the exact
  release: the view's authorization, and conversation relevance and
  semantic indexing for Cutroom. The README says so.
- 0.7.2 needs a Shell that admits file actions for bridge 6. Core
  `e96f4b5d7` as committed admits only bridge 5 there
  (`pluginFileHost.tsx`), so File > Open, Save and the Render sheet's
  Export are refused before any dialog. The fix is in Core's working
  tree of 2026-11-26. The live runs on the committed Core did not use
  the File menu, so they did not show this.
- After Undo of New or Open the Studio still names the file opened
  last, and so does the Agent's document, although the cut on screen is
  the earlier one. The file name does not follow the undo history; that
  is older than this slice and needs its own change.
- Apply records the preview that is pending when it is pressed. If the
  Agent replaces the preview in the instant before the click, the newer
  title is recorded. The status line names what was added and one Undo
  removes it.

## 7. Observed in Core and the Shell, not changed here

- A profile for the Agent link needs "Unified tools" and at least one
  catalog tool, so a fresh install cannot make one without an unrelated
  plugin.
- When the profile cannot be used, the composer says "The message could
  not be prepared locally ... Refresh the Shell", not what to do.
- The consent is the browser's own confirm box with raw provider ids.
- A run can fail after the app staged a preview; the conversation then
  says the request stopped while a valid preview waits in the Studio.
- With the conversation docked at 1,680 pixels, the approval card for a
  computer command put Deny outside the visible width.
- The local model's final answers repeat a paragraph and can include
  its `</think>` marker.
