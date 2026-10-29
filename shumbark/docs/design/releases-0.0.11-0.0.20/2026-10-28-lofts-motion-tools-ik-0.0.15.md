# Shumbark Studio 3D 0.0.15: lofts, motion, tools and IK

Date: 2026-10-28. Mode: R&D. Status: built and verified as recorded below;
committed as `7a6ddf7` and merged into `main` as `35c48ae`.
Plugin version 0.0.15 (never released). Core `a7f9e3c59`
(ADR-153 bridge v5) as before; no Core change was needed. Built in the
worktree `branespace-shumbark-plugins-2026-10-26` on `codex/shumbark-rnd`
after 0.0.14 (`947c6b1`, merged into `main` as `f610ee0`).

The owner asked for four features in one release: Loft; paths and targets
(a path controller, Look At, target cameras and spots); a Tools menu with
instances (Clone Options, Mirror, Array, Align, Snapshot, the Spacing Tool,
Named Selection Sets); and bones with IK, rigid parts only. They were built
in that order, each tried in the harness before the next.

## What was built

- **Loft** (`geometry/shapes/loft.ts`, `geometry/shapes/paths.ts`,
  `document/compound.ts`, `panel/LoftPanel.tsx`, `dialogs/CurveWindow.tsx`):
  a `loft` node keeps copies of its path and section shapes, each section at
  a per cent along the path. Sections blend into the next (resampled when
  their point counts differ); Scale and Twist deformations follow curves
  edited in their own window. Skin Parameters: caps, Shape and Path Steps,
  Optimize, Adaptive Path, Contour, Banking, Constant Cross-Section, Flip
  Normals and smoothing by length and width. Get Path and Get Shape pick
  shapes; Move takes them away, Copy copies them and Instance copies them
  and follows their later edits (`keepDerived`, after every edit and
  gesture update).
- **Controllers** (`document/animation.ts`, `hierarchy/motion.ts`,
  `hierarchy/controllers.ts`, `panel/MotionPanel.tsx`): a node's `motion`
  holds a Path controller (position) and Look At (rotation), each naming the
  object it places by and its parameters, which key like any other through a
  new `motion` category of keys (Auto Key, Track View, the track bar, Delete
  Keys). Placement (`hierarchy/links.ts`) applies them over the transform and
  links, so viewports, renders, exports and children all follow. Path: %
  Along Path (keyed 0 to 100 over the active segment when assigned),
  segment by segment or Constant Velocity, closed paths wrapping, Follow
  (chosen axis along the path, upright) and Bank (Bank Amount, Smoothness).
  Look At: the chosen axis, or its other end with Flip, at the target's
  pivot, upright, turned by Roll. The Motion tab assigns them.
- **Targets** (`interaction/placing.ts`): Target Spot, Target Direct and
  Target Camera are made by a drag from where they stand (as free ones, ten
  grid squares off the plane) to a `target` node on the plane, looked at
  with Look At on Z with Flip. A camera sees out to its target. Deleting or
  cloning either takes both; the icons draw the target box and a line to it.
- **Instances** (`document/compound.ts`, `document/edits.ts`): a node's
  `instance` names its group; members share their base object (kind and
  parameters, mesh, splines or loft) with its parameter keys, and those that
  are no reference share the modifier stack too. Any change to what a member
  shares is copied to the others after every edit. Make Unique ends it.
  Clone Options follows a Shift-drag (Copy, Instance or Reference, and a
  number of copies a step apart) and Edit > Clone.
- **Tools** (`hierarchy/arrange.ts`, `dialogs/ToolDialogs.tsx`): Mirror,
  Array (1D, 2D, 3D, at most 2001 in all), Align (picked target; min,
  centre, pivot or max per world axis; orientation; scale), Snapshot
  (single or a range; Copy, Instance, Reference or Mesh) and the Spacing
  Tool (picked path; count; Follow). Each moves world matrices through the
  existing `rebase`, so keys come along. Mirror, Array, Align and Spacing
  preview through a session gesture that OK commits and Cancel drops. Named
  Selection Sets are kept in the scene file (`selection_sets`).
- **Bones and IK** (`hierarchy/ik.ts`, `interaction/placing.ts`,
  `panel/HierarchyPanel.tsx`): a `bone` node (Length, Width) drawn as a
  diamond fin to its first child bone, made a joint per click under Create
  > Systems > Bones, each bone linked to the one before, the chain ending in
  a nub. Any object's `ik` holds Terminator, the X, Y and Z joint axes
  (Active, Limited, From, To) and the object it follows when IK is applied.
  The solver is cyclic coordinate descent over the chain from the end's
  parent up to a terminator or the top, 40 passes at most, each joint kept
  to its active axes and limits. The toolbar's IK button makes Move drag a
  chain's end; Apply IK keys the chain at every frame of a range.

## Choices worth a look

- **Scene version 3** is written only when a node has controllers or is a
  target: 0.0.14 would otherwise show those objects in the wrong place, so
  it refuses such files, as version 2 did for links. Lofts, bones, IK
  settings, instances and selection sets keep the version: older releases
  keep them as unknown nodes or fields and write them back.
- **Controllers outrank keys without deleting them.** Position and rotation
  keys stay under a controller and come back when it goes. Taking one away,
  or deleting what it places by, bakes where the object stood at the shown
  frame; a camera keeps the distance it saw as its Target Distance. Changing
  what controllers place by never keys, as links never do.
- **Loops are refused everywhere**: Pick Path, Pick Target and Select and
  Link check `dependsOn` through links and controllers, files check
  `motionProblem`, and placement stops at the links' depth limit if an edit
  ever made one.
- **Instances are kept by copying**, not by sharing objects, so files and
  undo stay plain: each member is stored whole with its `instance` field,
  and the first member an edit changed wins.
- **Rigid IK, Euler joints**: limits apply to the joint's own X, Y and Z
  rotation angles. Moving a joint with IK off still moves it.
- **Fixes on the way**: a spinner the panel removes while it is focused no
  longer commits its stale text on blur, and shapes' rollouts no longer
  rebuild on every edit (both seen first as a radius that would not change).
  The Command Panel's four tabs were narrowed to fit.

## Verification

- `cd ui && npm test`: 56 files, 345 tests, all passing (Vitest 4.1, jsdom),
  new suites for loft geometry and editing, controllers, instances, the Tools
  edits and IK, with panel, menu, creation and IK-drag tests.
- `npx tsc --noEmit -p ui` clean; `npm run build` rebuilt the bundle (1,255,704
  bytes), `python3.14 -I -B scripts/build_manifest.py` and `--check` agree.
- `BRANESPACE_CORE_ROOT=… PYTHONDONTWRITEBYTECODE=1 python3.14 -I -B
  scripts/verify.py --ruff …/ruff`: 18 checks OK, Ruff clean, exit 0.
- Harness (`rd/harness/studio.html`, built-in browser): a loft along a line
  followed its circle's radius (Instance) and took a Scale curve; Get Shape
  kept the Create panel's Loft rollouts; a target camera made by a drag
  aimed at its target, turned after it when moved, and looked through it in
  a viewport; a sphere followed a line by % Along Path and kept it through
  Save and Open; Shift-drag with Clone Options made three instances that all
  took a Bend; Array, Mirror and a Named Selection Set worked from the Tools
  menu; a four-bone chain was made by clicks and posed by an IK drag.
- Not tried in the harness: Align, Snapshot and the Spacing Tool (unit
  tested), Apply IK (unit tested), target spots and directs (unit tested),
  and the real Branespace Shell, unverified since 0.0.6.

## Next

Commit 0.0.15 and merge it into `main` once the owner agrees. Candidates
after it: a Path's Allow Upside Down, sliding joints and IK through
controllers; Align Normals and the Spacing Tool's spacing and offsets;
skinning bones to meshes.
