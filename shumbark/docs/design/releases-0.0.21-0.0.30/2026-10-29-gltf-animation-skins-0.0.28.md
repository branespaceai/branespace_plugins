# Shumbark Studio 3D 0.0.28: glTF animation and skins, out and in

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.26-0.0.28 as one commit on `codex/shumbark-rnd`. Plugin
version 0.0.28 (never released), carrying 0.0.26 and 0.0.27. Core
`a7f9e3c59` as before; no Core change was needed.

The fourth point: "Export and import keys, bones and skin weights, so animated
characters still move when opened in other tools."

## What was built

- **Animation out** (`files/exchange/formats.ts` `exportAnimation`, written by
  `gltfWrite.ts`): when anything in the stored scene has keys, every frame of
  the time segment is sampled, and each exported object that moves gets linear
  translation, rotation and scale channels of its transform under its exported
  parent. Sampling catches whatever moves it: keys, Path and Look At
  controllers, IK keys, links. Rotations stay on the side of the last quaternion,
  so playback turns the short way; a camera's scale stays out.
- **Skins out** (`exportSkins`): a skinned mesh whose bones are all exported
  goes as a node of its own at the top of the scene, with no transform: its mesh
  as the stack makes it, its vertices where the skin bound them (in glTF's
  world), the bones as joints with inverse bind matrices, and each vertex's four
  strongest weights (`JOINTS_0`, `WEIGHTS_0`). Viewers that ignore a skinned
  node's own transform, as glTF asks, and those that apply it then show the
  same. The object's own node keeps its place in the tree for what hangs from
  it. A skin split by a Multi/Sub-Object material, or with a bone left out of
  the export, goes as the mesh its bones bend now. OBJ and STL are unchanged.
- **Animation in** (`gltf.ts`): the first animation's samplers (linear, step
  and cubic-spline; rotations by slerp) give every object below a moving node
  where it stands at any moment; placing the model keys it at each frame of the
  scene's rate, under its parent as that stands then, keeps the keys a straight
  line would miss (by a ten-thousandth), and lengthens the time segment to hold
  it. Other animations, morph-target weights and animated `matrix` nodes are
  left out with a note.
- **Skins in**: a skinned mesh comes in at the top where its bones place it
  (its own node's transform ignored, as glTF says), its joints as bones (nodes
  with nothing else to show become dummies), each bound where the inverse of
  its inverse bind matrix stood, and the file's weights.
- **File weights in skins** (`document/nodes.ts` `SkinWeights`,
  `hierarchy/skin.ts`): four bones and shares a vertex, used in place of the
  envelopes while the mesh has as many vertices; removing a bone gives its share
  to each vertex's others (envelopes take over where a vertex is left with
  none); the Skin rollout says so and has Use Envelopes. The scene file keeps
  them as an optional `weights` field of the skin (base64, little-endian);
  older releases read the skin and drop the weights, so the envelopes weigh
  the mesh there. No scene version change.

## Choices worth a look

- Animation is sampled at every frame, not translated key by key: the glTF
  matches what the viewports show however it moves, at the cost of size (ten
  floats a frame per moving object).
- Mesh deformation by modifiers (Bend keyed, Ripple, particles) is not exported
  as animation; glTF would need morph targets.
- Exported weights are each vertex's four strongest, normalized; a mesh bent by
  more bones at once moves a little differently elsewhere.

## Verification

`cd ui && npm test`: 66 files, 415 tests, all passing. New: a box keyed to move
and turn and a bar skinned to two bones, the second turning, exported as glb
(translation and rotation channels, 11 samples, the skin at the top with both
joints, `JOINTS_0` and `WEIGHTS_0`), read back with no notes, the box at 50 and
100 at frames 5 and 10, the bar with both bones and the file's weights, bending
at frame 10 as the original does (its world bounds to 0.05 units); file weights
through a save and an open, a removed bone's weights given to the other, and Use
Envelopes. Build, manifest `--check`, and `BRANESPACE_CORE_ROOT=... python3.14
-I -B scripts/verify.py --ruff ...` (19 checks, Ruff): all passed, exit 0.
