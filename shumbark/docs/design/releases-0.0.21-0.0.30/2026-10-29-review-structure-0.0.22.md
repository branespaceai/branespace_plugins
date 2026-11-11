# Shumbark Studio 3D 0.0.22: review fixes and room to grow

Date: 2026-10-29. Mode: R&D. Status: built and verified as recorded below;
committed with 0.0.22-0.0.24 as one commit on `codex/shumbark-rnd`. Plugin
version 0.0.24 carries it (0.0.22 was never released on its own). Core
`a7f9e3c59` (ADR-153 bridge v5) as before; no Core change was needed. Built
in the worktree on `codex/shumbark-rnd` after 0.0.21 (`1f7288b`, on `main`).

The owner agreed to the four points recommended after 0.0.21: review the
0.0.16-0.0.21 code that went to `main` unreviewed, make room in the full
folders, finish Unwrap UVW (0.0.24) and write a real-Shell checklist.

## The review

Two independent read-only reviews of `1f7288b`, one of the geometry and
file code, one of the document model and UI, gave 24 findings, three of
them found by both. Each was checked against the code before anything
changed. Twenty were fixed, two are recorded below as limitations, and the
two efficiency findings about Booleans were partly addressed.

Correctness fixes:

- **Booleans could recurse forever.** A face more than 1e-5 off its own
  plane (a MeshSmooth or Noise operand, a Teapot, an edited mesh, or only
  float rounding on a large curved one) was sent on as the next node's first
  polygon, with the same plane, without end. Now the polygons that give a
  node its plane always stay at it. Faces bent out of their plane go in as
  their triangles, and the tolerance grows with how far the operands reach.
- **Mirrored operands cut inside out** (Tools > Mirror, or a mirrored A):
  a transform with a negative determinant now turns each face round.
- **An empty operand** (an inner boolean that came out empty or was refused)
  made Intersection return the other operand and empty-minus-B an inside-out
  B; empty operands are handled first now.
- **Particle systems never rendered or exported.** Renders and exports
  skipped them before the scene acted on them. `shownMesh` (`hierarchy/world.ts`)
  now gives both what the scene makes of every object. Viewport brackets of
  skinned meshes and particle systems go round what is drawn.
- **Unwrap UVW replaced the mapping it received with box mapping**: a
  sphere's or a UVW Map's coordinates were lost as soon as Unwrap was added.
  Asking for the stack's input also replaced the cached chain, so modifiers
  above Unwrap were worked out again on every change while Edit UVWs was open.
- **Unwrap coordinates could land on the wrong corners** when the faces
  below changed but kept their corner count (Text "AB" to "BA", a flipped
  polygon, swapped segment counts). The modifier now stores a fingerprint of
  the faces it was made for (`uvs_topology`, `topologyKey`), checked as well
  as the corner count; files from 0.0.21 are checked by corner count alone.
- **Pasting a tab into the Text box made the scene unopenable**: what is
  typed or pasted is cleaned (`cleanText`) before it is stored.
- **A draft Multi/Sub-Object could come to name itself**, and the reader then
  refused the scene. Materials joining the scene take an id nothing in the
  scene or the slots uses (sub-materials included), a draft Multi/Sub-Object
  brings along the sub-materials only the slots still hold, and a file whose
  Multi/Sub-Object names itself reads that sub-material as none.
- **Convert to Editable Mesh emptied particle systems** and dropped skin and
  Ripple or Wave bends. Collapsing now bakes what the viewports show, and
  Convert leaves particle systems as they are (Snapshot with Mesh keeps their
  particles, at the snapshot's own frame). Collapsing keeps controllers and
  IK settings, which belong to where an object stands.
- **Changing an object's kind at a frame dropped keys**: a Boolean (or
  Convert) made where A is animated lost its out-of-range types (Loop on
  position), its controllers' keys and tracks from newer releases. Instances
  also share the out-of-range types of the tracks they share now.
- **Deleted bones, warps and loft sources kept their ids in skins, bindings
  and lofts**, and ids are given out again, so a later object reached them.
  Deleting now clears those references.
- **Boolean operand ids** could pass 40 characters and repeat in nested
  booleans; they are now unique in the tree and within the limit. An operand
  that its placing skews (turned inside an unevenly scaled A) has no
  transform, so it is baked into a mesh in A's space.
- **The Edit UVWs background was upside down**, and it decoded its picture
  again on every edit without closing the old one.
- **A drop at rest fell through a Deflector** (Bounce 0 at once, any Bounce
  after eight bounces): a drop that can no longer leave it now rests on it,
  sliding as the forces along it push.

Efficiency: caches that copies share (booleans by operands, particles by
parameters, ripples and skins by mesh) are now kept per object, so clones no
longer evict each other on every viewport sync. Snowflakes are six convex
kites a side, not one concave 12-gon (no ear clipping per flake per frame).
Booleans skip what lies beyond the box round the other solid, walk their
trees without recursion, and stop with a note past 20 million polygon splits
instead of holding the page.

Recorded, not fixed:

- Composite glyphs whose parts overlap (Ç ç ę Ş ş Ų) give overlapping
  regions: filled text overlaps itself there and extruded walls cross.
- A boolean saved here and re-saved by 0.0.16 or older loses its operand
  meshes, as that release keeps the node as foreign but writes only its own
  MESH records.
- Booleans still take time in proportion to the product of the operands'
  faces where they overlap; the face cap stays at 5,000 each.

## Room to grow

Every folder had to stay within 15 entries, and four of `ui/src`'s were
full. Files were moved by responsibility (with `git mv`, every import
re-pointed by a script from the old tree):

| Before | After |
| --- | --- |
| `format/` and `exchange/` | `files/scene/` and `files/exchange/` |
| `host/` and `compute/` | `platform/host/` and `platform/compute/` |
| `app/MenuBar.tsx`, `StatusBar.tsx`, `menus.ts` | `chrome/` (with the new bars) |
| `document/session.ts` | `app/session.ts` (the open document's state) |
| `document/tracks.ts` | `animation/tracks.ts` (Track View's tracks) |
| `viewports/lighting.ts` | `render/lighting.ts` (viewports and renders) |
| `geometry/mesh/unwrap.ts` | `geometry/uv/` (with 0.0.24's tools) |

`document/nodes.ts` (948 lines) is split into the node types (`nodes.ts`)
and their reading and writing (`nodeJson.ts`), 490 lines each.
`transformMesh` moved from `exchange/model.ts` to `geometry/mesh/polymesh.ts`
so booleans can use it. `ui/src` now has 14 entries, `app` 13, `document`
14, `viewports` 14; tests follow the same folders.

## Verification

See the 0.0.24 note for the full runs. New tests for this release: booleans
of a bent face, a mirrored operand, empty operands and the work budget;
skewed operands, long ids and keys kept at a frame; a sphere keeping its own
mapping under Unwrap; the chain staying in place; the fingerprint catching
a segment swap; resting drops, particles in exports and kite flakes;
deleting a bone or a warp; collapsing a skinned mesh; a self-naming
sub-material; a draft Multi/Sub-Object assigned after its sub-materials left
the scene; cleaned text; and instances sharing out-of-range types.
