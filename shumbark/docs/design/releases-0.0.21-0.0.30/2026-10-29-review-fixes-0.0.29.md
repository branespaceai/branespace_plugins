# Shumbark Studio 3D 0.0.29: fixes from a review of 0.0.26-0.0.28

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.29-0.0.32 as one commit on `codex/shumbark-rnd` after 0.0.28
(`2bdaf9b`). Plugin version 0.0.32 carries it (0.0.29 was never released on its
own). Core `a7f9e3c59` as before; no Core change was needed.

The first of four points the owner agreed to ("All four"): a review of
0.0.26-0.0.28, then joined letter outlines (0.0.30), painting textures on
unwrapped models (0.0.31) and Morph with glTF morph targets (0.0.32).

## How it was reviewed

Two read-only reviews ran on a frozen copy of `2bdaf9b` in the scratchpad, one
on glTF animation, skins and skin weights (15 findings), one on the geometry,
document, Edit UVWs and bar changes (9 findings). Each finding came with a probe
test; the probes ran again on the worktree afterwards, and the fixes below each
have a regression test of their own that fails on `2bdaf9b`.

## glTF animation and skins

- A channel holding one value that is not the rest pose was left out, so the
  object stood at its rest pose; a clip of one moment posed nothing. What holds
  still is now set on the transform, and a clip of one moment poses.
- A joint node whose only part was a skinned mesh was bound to that mesh, which
  stands at the top; the skin then named its own object as a bone and the scene
  would not open again after a save. A skinned part never stands for its node
  now: a dummy does where anything hangs from the node or bends with it. A skin
  whose bones are not all in the scene leaves its mesh where its node stands.
- STEP keys came a frame late, as 32-bit key times fall a little after the
  frame; a moment within a millionth of a second of a key has reached it.
- Removing one bone dropped the file's weights of every vertex. They stay now;
  a vertex left with no bone follows the envelopes, which an import sizes to
  the model (Inner a fiftieth, Outer a twelfth of its diagonal) instead of 10
  and 30 units.
- Motion was keyed from frame 0, so a round trip through a segment starting at
  20 shifted it; keys now start at the segment's start.
- Import took time growing with the square of the clip: keys are found by halves,
  each node's place is worked out once a moment, and the frames go one by one
  across all objects (a 20-node chain: 92, 130 and 264 ms for 2,400, 4,800 and
  9,600 keys, where it took 0.9, 2.5 and 8.4 s).
- An animation channel or skin the reader could not read refused the whole file;
  it is left out with a note now. Sparse accessors are read.
- The 10,000-frame limits cut motion silently; export and import now sample
  every few frames past them, to the end.
- A skinned mesh did not change when a child bone outside the skin moved the
  end of a bone in it (cache key).
- A moving child was keyed against its parent as the file places it, not as the
  Studio does (a camera drops its scale): now against the parent as placed.
- Exported time bounds were not the 32-bit values the file stores, and vertices
  with fewer than four bones named bones with no share: both fixed.
- Animated `matrix` nodes and bones past a vertex's first four are noted; saved
  weights are brought to a sum of 1 per vertex; the undo memory budget counts
  skin weights, Unwrap coordinates and Morph channels.

## Edit UVWs, documents and the bars

- Unfold scaled an island by its signed area, so a folded or mirrored layout
  (a Torus's own mapping, say) shrank to a dot; areas now add up face by face.
- Unfold wrote into the corners of other islands touching it at a point (a
  Box's own mapping); only the island's own corners move now.
- Faces with corners along a straight edge (as Booleans leave them) were split
  into triangles with no area, which left those corners loose: the faces came
  out misshapen by up to 105% and reported as folded. Such a face is now split
  from a corner off that edge; a corner still in triangles with no area goes
  where it stands along its edge. The worst face of a box less a post: 1.05 out
  before, 1.6e-7 after.
- Unfold had no limit of work: it has a budget of a few seconds now, and an
  island it cannot settle within it is left as it was, with a message to Break
  it into smaller ones (a 200 by 200 plane: stops after about 5 s instead of
  13 s).
- Break parted nothing on a layout folded over itself yet recorded an undo
  step; each later fan moves a gap further, and Break says so when nothing
  parts.
- Pressing a bar button while typing in a spinner kept the field from
  committing, so Save wrote the old value; the field is left first now.
- Detach gave the new object the keys of modifiers it does not have, which the
  next modifier given that id inherited; it keeps only where it stands.
- Deleting a group's last member removed the empty head but left its id in
  named selection sets; they let go of it too.
- A shelf modifier pressed during a creation step went to the object selected
  before; the creation is dropped and the Studio asks for an object instead.

## Recorded, not fixed

Skin weights and Morph channels go into the scene's JSON (base64), which a
scene file holds up to 64 MiB of: dozens of large skinned or morphed imports
can fail to save. Binary chunks for them, as editable meshes have, would be a
file format change. Unfold still solves on the main thread; the compute worker
could take it.

## Verification

`cd ui && npm test`: 68 files, 442 tests at 0.0.32, among them the regression
tests above (glTF in `tests/files/gltfImport.test.ts`; skins, Unfold and Break,
Detach, groups and the bars in their own files). The shelf-modifier refusal is
covered by the harness check, as jsdom has no viewports to create in. Build,
manifest `--check`, and `BRANESPACE_CORE_ROOT=... python3.14 -I -B
scripts/verify.py --ruff ...` (19 checks, Ruff): all passed, exit 0.

In the harness (1,280 by 760, real pointer and key events): Bend pressed on the
shelf while a Box waited for its height dropped the Box and said so, Bend going
nowhere; a Morph amount typed as 30, then Save on the status line without
leaving the field: the saved file, decoded in the page, holds 30.
