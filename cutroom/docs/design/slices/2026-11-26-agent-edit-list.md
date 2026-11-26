# Cutroom Studio 0.8.0: the Agent edits the cut (a list of edits per preview)

Date: 2026-11-26 and 27. Mode: R&D. Implementation evidence for one
slice; not architecture authority.

## 1. Why

On the first day with 0.7.3 the owner asked the Studio's Agent to "Split
the first video track by 2 seconds intervals". After 3 minutes 41 seconds
and seven computer actions nothing had changed; the reply told him to
split V1 by hand. Three causes, all in Cutroom:

- The propose contract of 0.7.2 carried one title and nothing else, so no
  other edit could be staged at all.
- The page listed tracks top first with a zero-based index, so "the first
  video track" was read as track 0, the empty V2. Editors call V1 the
  first.
- Nothing told the model what the Agent could not do there, so it turned
  to its computer tool.

His words on the answer: build it, and "if we can't do it with AI and
it's complicated, then tell me what we can actually do."

## 2. What 0.8.0 does

- **One proposal is a list of edits**, staged as one preview and applied
  as one undo step. The ops: `split`, `trim`, `move`, `remove`,
  `add_title`, `add_shape`, `set_clip`, `set_title`, `set_shape`,
  `set_effect`, `remove_effect`, `set_track`. Up to 64 edits a proposal.
- **The Agent's units are the ones people say**: whole milliseconds on
  the timeline, percent, degrees, `#rrggbb`. The cut keeps microseconds
  and thousandths; `ui/src/agent/fields.ts` converts. A percent or a
  second sent in the cut's own unit would be a silent factor-of-ten or
  factor-of-a-million error that no refusal could catch.
- **Tracks go by name and are counted as editors count them.** The page
  lists V1 first as "video 1 of 2, the first video track, the bottom
  layer". Clips go by id, or by a name an earlier edit of the same list
  set with `as` (a split names its pieces `part1`, `part2`, ...).
- **An edit is honoured as asked, to within one frame, or refused with a
  correction.** The timeline's own operations move a clip to the nearest
  free spot and clamp a trim or a level without saying so; the engine
  (`ui/src/agent/edits.ts`) runs those same operations on a copy and
  refuses when the result differs from the request by a frame or more,
  naming what to send instead (the nearest free start, the clip's range,
  the length a fade may have). A number a correction gives is one that
  then passes. No cut, trim or range leaves a clip shorter than a frame.
- **Clip edges between frames are met exactly.** Media is rarely a whole
  number of frames long, and a clip placed after another starts where
  that one ends, so most edges of a real cut lie between frames. The page
  shows them rounded to a millisecond. A time that names an edge as the
  page shows it means that edge exactly; a range to remove takes an edge
  less than a frame away as its end; what is pulled left meets what stays
  exactly, and gaps under a frame among the pulled clips close. Otherwise
  a gap of a few hundred microseconds can hold one frame of the render,
  which then comes out empty.
- **Mistakes that do not depend on one another come back together**, each
  with its edit number, in at most 512 UTF-8 bytes (the host ends the
  attachment on a longer refusal, so the bound is by bytes, cut between
  characters, with a count of what did not fit). The first edit that
  cannot be honoured stops the list and says the earlier ones were fine.
  After each edit the cut must still validate, so a fault names its edit.
- **The page describes the cut as applied, never the preview.** A pending
  preview is described beside it: what each staged edit does (within a
  bound), and the edits as they were sent. So a proposal always carries
  the complete list and replaces the pending one, and every clip id the
  Agent reads is one it may use. "Make the title red instead" worked this
  way in the live run: the model sent both edits again with one colour
  changed.
- **The first page carries the guide**: how proposals work, one line per
  op, every range and choice, the effects with their parameters and the
  value each starts with, which way an offset and a rotation go, and what
  the Agent cannot do there (see or hear media, add files, change
  keyframes, masks, mattes or project settings, save, render, apply). It
  is generated from the same tables that check the edits.
- **`set_title` and `set_shape` change the clip they name.** The pieces of
  a cut title share one entry for their text and look; the named piece
  gets an entry of its own first.
- **While a preview waits, the person's own edits are held.** Toolbar,
  keyboard, inspector, track heads, drops, Undo and Redo answer "Apply or
  Discard the Agent's preview first" and change nothing; playing,
  scrubbing, zooming, New and Open stay free. An edit in flight when the
  hold begins (a slider being dragged) is recorded as it stands. Choosing
  a project in the Library waits too: the cut takes the project's frame
  once the person has decided. A preview of twenty edits that took the
  model minutes must not be lost to a stray key or click. A change the
  host itself makes (another cut loaded) still withdraws the preview, and
  Apply still needs the exact cut it was staged on.
- **The timeline shows the staged cut**, read-only, with new and changed
  clips dashed, an "Agent preview" chip in its header and a mark on a
  track head whose state the preview changes. The viewer plays it. The
  bar at the top of the viewer names the preview, then Apply and Discard,
  then the edits (three lines, then it scrolls). The AI menu has Apply
  Preview and Discard Preview as well.
- **A refusal shows in the Studio's status line too** ("Not staged. The
  Agent was told: ..."), so the person sees why no preview came.

Changed in the timeline's own operations, for the hand tools as well:

- A cut makes no new fade: the fade in and the transition stay with the
  head, the fade out with the tail. Before, both halves took all of them,
  and a short piece could end up with fades longer than itself, which is
  a cut that cannot be saved.
- A trim brings fades and the transition down with the clip.
- A trim within a frame of its limit (the media's end, a neighbour) meets
  the limit exactly instead of stopping a part of a frame short.
- A title, a shape or a still can be lengthened to the left: it has no
  source to run out of. A file still stops at its media.

Version 0.8.0, view `cutroom.studio.view.v5`, contracts
`cutroom.document.describe.v2` and `cutroom.document.propose.v2`. The
view id changes because `agent_access` names the contracts.

## 3. Decisions and their reasons

- **A structured request, not JSON in a string.** The schema lists every
  field, so a model that follows tool schemas needs no example. The
  OpenAI provider sends it in strict mode, where enum and type mistakes
  cannot happen.
- **The schema is looser than the Studio's checks.** Core answers a value
  outside the schema with a bare code (`proposal_malformed`) and no
  reason; the Studio answers with the range. So numbers are any 32-bit
  integer and texts are long in the schema, and the Studio does the
  checking. Enums stay in the schema: they are the vocabulary.
- **Replace, never add.** A proposal built on the applied cut is complete
  in itself, can always be corrected by sending it again, and never
  refers to a clip id that exists only in a preview.
- **Lock instead of withdraw.** 0.7.2 withdrew a preview when the person
  edited the cut. With one title that cost little; with a list it would
  throw away the model's work on a keypress. Shumbark holds edits during
  a review in the same way.
- **Staged cut on the timeline instead of a diff overlay.** Drawing what
  Apply would leave is general (any op) and exact. The cost: a removal
  shows only as absence, so the bar's lines name it.
- **Apply and Discard at the left of the bar.** The Shell's conversation
  window opens over the right 420 pixels of the app. In the first live
  run the buttons, then at the right end, lay under it.
- **`set_effect` goes by kind.** It adds the effect or changes the clip's
  first one of that kind; `remove_effect` removes every one of that kind.
  A second effect of the same kind, made by hand, cannot be addressed.

## 4. Verification

On the final bundle (`web/cutroom.js` sha256 `6f80c931...`); disposable
homes on a copy of Core's working tree of 26 November (HEAD 95db6d38d
plus its uncommitted work); the owner's node and the Oracle home were
not touched. Core moved on during the work: the gate, activation (fresh,
from 0.7.2 and from 0.7.3) and opening the Studio from "+ View" with its
conversation were repeated on a copy of Core 72b208247 of 27 November,
whose app-bridge files are the same.

- Gate: exit 0. 31 Python tests, none skipped, Ruff clean; 26 UI test
  files, 191 tests; the build check.
- The engine's randomized test: 1,500 rounds in the suite, and 90,000
  more with three other seeds by hand. No throw, the open cut never
  touched, no staged cut that fails validation or could not be saved, no
  clip under a frame, no frame dropped into a gap, every refusal within
  512 bytes, and no refusal of the "could not be kept" kind.
- Harness in headless Chrome, sandboxed frame: describe; the split; the
  hold on S, Title, track switches and Split; a revised list of five
  edits; two refusals that keep the preview and show in the status line;
  Apply; "stale" without a new read; one Undo; Discard from the AI menu;
  a range cut across two clips with the gap closed; a title cut in two
  with one half reworded.
- Activation by install, enable, activate from a fresh home and from
  0.7.0, 0.7.1, 0.7.2 and 0.7.3.
- Upgrade inside a Shell: a home with 0.7.3 open and its conversation.
  After the update the old Studio tab is gone and its conversation stays
  as a tab; "+ View" lists Cutroom Studio 0.8.0 with the same text; the
  consent card names 0.8.0 and view v5; the Studio mounts with File and
  AI; AI > Open Conversation opens a new conversation.
- Live, real Shell, local `qwen3.8:27b-mxfp8`, the Studio's own
  conversation. On the final bundle: the owner's exact prompt staged
  "Split ... on V1 into 4 clips at 2.00 s, 4.00 s, 6.00 s" and was applied
  with a click on the bar's Apply; "Remove the second clip and close the
  gap. Also fade the first clip in over half a second." staged both. On
  the two bundles before it (same contracts; before the review's fixes):
  a remove plus a styled title; "Make the title red instead"; black and
  white, a fade and a mute after two refusals, with the model saying why
  the fade was shorter than asked; a trim plus a red star "in the top
  right corner"; "Hide the second video track and lock the first one";
  "Render this cut to an MP4" answered in 27 seconds with what the Agent
  cannot do and no computer action.

Not verified: the owner's node; an OpenAI model (no key of the owner's
is used); the hold and the read-only timeline by hand in the real Shell
(harness and tests only: the headless page stopped taking input after a
stray click put it in the background).

## 5. Found by the independent read and fixed

A second agent read the change cold, ran about 110,000 randomized and
hostile requests against the first engine (no throw, no change to the
open cut, no invalid staged cut, no refusal over 512 bytes) and reported
nine things to fix. One cause sat behind five of them: clip edges between
frames, compared exactly in some places and with a frame of slack in
others.

1. A range removed with the gap closed left a hole of a few hundred
   microseconds that held one frame (4 to 5 % of ranges between clip
   edges), or was refused as an overlap (5 to 6 %), or was not pulled, or
   changed the clips' order. Section 2, "Clip edges".
2. The limit a correction gave for a fade or a transition was refused
   again, because the limit was compared in microseconds and printed in
   milliseconds.
3. Cutting a clip that carried a fade ended in a refusal with no edit
   number and an id the Agent had never seen, or copied the fade to every
   piece. Fixed in the timeline's cut and trims.
4. A slider being dragged when the proposal arrived made Apply fail with
   "the cut changed" and scrambled the history afterwards.
5. A page passed 16,000 characters when a preview of sixty styled titles
   waited.
6. A title right after a default-length one, with no track named, was
   refused with a correction that contradicted itself.
7. A clip edge sent back as the page shows it moved the edge by part of
   a frame.
8. `set_title` and `set_shape` named one clip and changed every piece
   that shared its entry.
9. One click on a project in the Library withdrew the preview.

Smaller: a trim by length could leave a sliver; a rotation of two turns
was printed as asked and stored as none; a correction offered names
whose clips were gone; a null inside `params` was read as a wrong
parameter; the guide gave no starting value for an effect; the contract
pin did not compare number bounds or the description's fields; turning
on an effect that was on said "turned on"; a trim whose new start lay
past the old end was refused; the automatic track choice took hidden
tracks; the contract's description promised a V1.

Tests it found missing, now there: a refusal with real surrogate pairs
and a lone surrogate; Apply after an edit in flight; the page bound with
a preview waiting; every case above.

## 6. Limits

- The Agent cannot see or hear the media, so nothing content-aware
  ("cut at the scene changes", "remove the silences"). Cutroom decodes
  frames and audio itself and could measure such things and hand the
  Agent numbers; that is a later slice.
- No keyframes, masks or mattes; a property that is animated on a clip
  is refused. No clip from the bin and no copy of a clip.
- Closing a gap pulls the later clips of that one track only.
- Two tracks with the same name cannot be addressed by `set_track`. The
  Studio's own tracks have distinct names; a cut file could differ.
- The inspector still changes every piece of a cut title at once; only
  the Agent's `set_title` gives the named piece its own entry.
- A cut is bounded by the timeline's 64 KiB budget (about 170 clips) even
  in a project file, which may hold 1 MiB. Splitting a ten-minute clip
  every two seconds is refused for that reason. The budget is the record
  schema's and predates this slice.

## 7. Observed in Core and the providers, not changed here

- The Ollama and OpenAI providers reject a response that carries text
  together with a tool call (`proposal_mixed_output`), and Core ends the
  run after repeated rejections. The local model does this often: of
  twelve live turns two failed outright (three and six rejections) and
  three succeeded after one, two and six. Each failed prompt worked when
  sent again.
- The Shell's conversation window opens over the right 420 pixels of the
  app and stays above it. Cutroom's Redo, Title, Shape and Render buttons
  are under it until the person moves the window.
- An app's describe and propose calls are not tool-receipt items, and a
  refusal's reason is stored nowhere in Core.
- An Agent profile needs a computer resource, so an app conversation
  always carries the computer tool.
