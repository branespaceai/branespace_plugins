# Shumbark Studio 3D 0.0.46: change sets

Date: 2026-11-09. Mode: R&D. Status: built and verified as recorded below;
committed on `codex/shumbark-rnd`. Plugin version 0.0.46 (never released). Core
`747e1ea60`; no Core change was needed. Built after 0.0.45 (`d241d35`).

The first release of the AI plan (`foundations/2026-11-09-ai-plan.md`, whose
D1 to D16 the owner accepted as recommended): the agent proposes, the editor
applies.

## What it does

- **File > Apply Changes…** opens a floating, resizable window. Copy Scene
  Description puts the scene's description on the clipboard for the agent; a
  change set comes back by paste (the whole answer will do, as the fenced block
  is found) or Choose File….
- **Review** lists each group in plain words from comparing the scene before
  and after it (`changes/review.ts`), so what follows from a change shows too.
  Groups have ticks, flags (a value the agent did not read, one limited to its
  range, a hidden object, an id with no name) and, when they cannot apply, the
  reason. Show Result shows the scene with and without what is ticked, in every
  viewport, Path Traced too.
- **While a change set is under review** the session refuses every change
  (`apply`, `gesture`, `select`, Undo, Redo, Hold, Fetch, New, file actions),
  the pointer tools are idle, the keys only move the views and time, and the
  menus, tool box, Command Panel and other windows take no pointer. Navigation
  and the time slider still work. This is a state of the session, not an open
  gesture, so no missed control can record the preview.
- **Apply** records what is ticked as one undo step, labelled Apply Changes:
  and the title, and sets no keys, even with Auto Key on. Back, or closing the
  window, puts the scene back.
- **The description** (`changes/description.ts`, at most 256 KiB, Copy or File >
  Export Scene Description, a text file now) gives each object's id, name,
  kind, parent, transform, bounds in world space after its modifiers, chosen
  parameters, modifiers, material and what limits an edit (instance, pivot,
  controllers, keyed channels), with materials, environment, Render Setup, the
  frame, units and a revision. It takes the place of the raw JSON export.
- **The format** (`changes/format.ts`, `changes/operations.ts`): 23 operations
  on objects, modifiers, materials, the environment, Render Setup and
  selections, each built on an edit the editor already has. The rules are the
  plan's, with its reader's findings: a head stands for its members, frozen
  objects refuse, keyed and controller-driven values refuse, derived data is
  kept up after each operation (a second instance's change would otherwise be
  lost), materials are held by value (two objects can swap), `units` goes first,
  `render` and `environment` merge and pass the file reader's checks, ids are
  guarded by the name they had. Every group's result must be something the file
  reader accepts.
- **The skill** is a plugin of its own, `skill.shumbark`, beside this one and
  at its version: `SKILL.md`, the format, the physical values, and
  `parameters.md`, which this plugin's UI build generates from its `ParamSpec`
  tables and its gate compares.
- **A fault mended on the way**: deleting the parent of an object from a newer
  release left a file that would not open again; `relink` now carries such an
  object over to the new parent, where it stands, its other raw fields as they
  were.

## Choices worth a look

- D6 was accepted as "in this plugin", and Core refuses that as it stands:
  `allows_empty_entrypoints` admits a view application or a skill-only plugin,
  not one that is both. A Python entrypoint that does nothing was the other way
  round it, and a separate plugin is the honest one, so the skill took D6's
  alternative. If Core comes to admit `skills` on a view application, it can move
  in here.
- Copy Scene Description is in the window and not in the File menu, as the plan
  had it: `execCommand("copy")` needs the click, and a closing menu takes the
  focus away.
- `revision` covers the scene's JSON and every mesh's bytes, with each mesh's
  digest kept for as long as the mesh lives.
- An id missing from `basis.objects` is flagged, not refused: the review names
  the real object, so a person can catch it.
- Snake case throughout, as scene files and parameters are (`physical_camera`),
  where the plan's first example said `physicalCamera`.
- Files of at most 768 KiB, 64 groups and 5,000 operations.

## Not done

- Notes, preflight, the log (0.0.47); the description in the file and the
  agent's script (0.0.48); variants and contact sheets (0.0.49).
- No real Run through Core, and the real Shell has not seen this: an ordinary
  paste into the sandboxed frame is still to be tried there.
- Copy Scene Description was tested with a stand-in for the clipboard command,
  so as not to overwrite the owner's clipboard.

## Verification

`npx tsc --noEmit`; `cd ui && npm test`: 95 files, 661 tests (`tests/changes/`:
the reader, every operation and rule above, the description, the window;
the session's lock in `session.test.ts`; the fault above in `linking.test.ts`).
Build, manifest and `scripts/verify.py` (19 checks, Ruff): all passed, the
generated `parameters.md` among what it compares. `skill.shumbark`'s own
`tests/test_package.py` (7 checks, Core's validators among them) passed. The
bundle is 1,690,722 bytes, 36,639 more than 0.0.45, inside the plan's 40 KB,
and 406,430 under the budget.

Harness, on a scene the feature built for itself: a typed change set, a whole
chat answer with a fenced block, and a chosen file each opened the review.
The list, the flags, a stale id (refused, with the names), a group using a
missing object (refused) and a group's tick all behaved as above. Show Result
restarted the live Path Traced viewport both ways; zooming worked during the
review; Delete and Undo did nothing; Apply made one undo step, and closing and
Back put the scene back.

**The fixed requests** of the plan, with its two that need later releases (notes,
a photo) replaced by a spiral stair and a change of materials. An agent on a
smaller model, given only the skill's text and a description of a furnished
room, wrote five change sets: a warm October afternoon, a coffee table with a
lamp, a final render setup, a spiral stair of 20 steps, copper and green velvet.
**All five applied at the first attempt, 9 of 9 groups**, with sensible placing:
the table on the rug, 45 cm before the sofa, its legs under its corners. What it
said it had to guess went into the skill: which way a box's width runs, what
`array` turns about without a `center`, that real-unit lights fall off by
themselves, how to work out an exposure, how the sun's north turns, what each
material preset sets, and what to do about a figure the description does not
give. It also showed one fault, now mended: a `was` compared with what the change
set had already done, not with the scene the agent read, gave a false flag after
a first Daylight.

Not tried: the real Shell (and an ordinary paste into its sandboxed frame), a
real Run through Core, a phone, other models, Safari and Firefox.
